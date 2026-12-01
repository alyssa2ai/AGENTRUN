"""
train_controlled.py -- matched-configuration QLoRA training for the controlled
V1/V2 comparison (ANTIC 2026 revision, Experiment D).

Both arms (D35 = training_data.jsonl, D46 = training_data_augmented.jsonl, which
is D35 unchanged and in order plus 11 appended trajectories) are trained with
the SAME recipe, taken from training/colab_train_7b_v2.py (the V2 recipe):

  base Qwen/Qwen2.5-7B-Instruct, 4-bit NF4, fp16 compute
  LoRA r=16 alpha=16 dropout=0.05, q/k/v/o_proj, CAUSAL_LM
  use_cache=False, gradient checkpointing (use_reentrant=False),
  enable_input_require_grads()
  bitsandbytes PagedAdamW8bit(lr=2e-4, weight_decay=0.0), linear schedule, no warmup
  3 epochs, per-device batch 2 x grad-accum 4, fp16=True, max length 1024
  text = tokenizer.apply_chat_template(messages, tools=TOOLS_SCHEMA, tokenize=False)
  loss masked up to the end of the FIRST "<|im_start|>assistant\n" (the
  behaviour of TRL's DataCollatorForCompletionOnlyLM with only a response
  template; re-implemented here and, when TRL provides that class, checked
  label-for-label against it).

Deviations from the historical scripts (applied identically to both arms):
  * transformers.Trainer on pre-tokenised data instead of TRL's SFTTrainer
    wrapper, to remove the TRL-version dependence the reviewers raised;
  * seeds fixed for python/numpy/torch/CUDA BEFORE LoRA initialisation, and
    TrainingArguments(seed=seed, data_seed=seed). (Historical V2 used the
    Trainer default seed=42 only, which is applied after LoRA init.)
  * only the final adapter is saved (no per-epoch checkpoints).
Unavoidable difference between arms: D35 gives 15 optimiser steps, D46 gives
18 (same epoch protocol as V1/V2), and the sampler permutation differs because
the datasets differ in length.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import random
import sys
import time

TOOLS_SCHEMA = [  # verbatim from training/colab_train_7b_v2.py (and colab_train_7b.py)
    {"type": "function", "function": {
        "name": "calculator",
        "description": "Evaluate a basic arithmetic expression, e.g. '12 * (3 + 4)'.",
        "parameters": {"type": "object", "properties": {
            "expression": {"type": "string", "description": "A math expression to evaluate"}},
            "required": ["expression"]},
    }},
    {"type": "function", "function": {
        "name": "word_count",
        "description": "Count the number of words in a piece of text.",
        "parameters": {"type": "object", "properties": {
            "text": {"type": "string", "description": "The text to count words in"}},
            "required": ["text"]},
    }},
    {"type": "function", "function": {
        "name": "web_search",
        "description": "Search the live web for current information. Returns structured JSON "
                        "results with title, url, snippet, and source for each hit.",
        "parameters": {"type": "object", "properties": {
            "query": {"type": "string", "description": "The search query"}},
            "required": ["query"]},
    }},
    {"type": "function", "function": {
        "name": "get_weather",
        "description": "Get current real-time weather for a city (temperature in Celsius, condition).",
        "parameters": {"type": "object", "properties": {
            "city": {"type": "string", "description": "City name"}},
            "required": ["city"]},
    }},
]
RESPONSE_TEMPLATE = "<|im_start|>assistant\n"
MAX_LEN = 1024


def sha256_file(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()


def mask_labels(input_ids, response_ids, ignore=-100):
    """Replica of TRL DataCollatorForCompletionOnlyLM (response template only):
    everything before the end of the first occurrence of the template is ignored."""
    labels = list(input_ids)
    start = None
    for i in range(len(input_ids) - len(response_ids) + 1):
        if input_ids[i:i + len(response_ids)] == response_ids:
            start = i
            break
    if start is None:
        return [ignore] * len(labels), False
    end = start + len(response_ids)
    for i in range(end):
        labels[i] = ignore
    return labels, True


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", required=True)
    ap.add_argument("--arm", required=True, choices=["D35", "D46"])
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--base-model", default="Qwen/Qwen2.5-7B-Instruct")
    ap.add_argument("--expect-n", type=int, required=True)
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)

    import numpy as np
    import torch
    import transformers
    import peft
    import bitsandbytes as bnb
    from transformers import (AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig,
                              Trainer, TrainingArguments, set_seed)
    from peft import LoraConfig, get_peft_model

    # ---- seeds, before anything random happens ----
    random.seed(args.seed)
    np.random.seed(args.seed)
    torch.manual_seed(args.seed)
    torch.cuda.manual_seed_all(args.seed)
    set_seed(args.seed)

    raw = [json.loads(l) for l in open(args.data, encoding="utf-8") if l.strip()]
    assert len(raw) == args.expect_n, (len(raw), args.expect_n)

    tokenizer = AutoTokenizer.from_pretrained(args.base_model)
    if tokenizer.pad_token is None:
        tokenizer.pad_token = tokenizer.eos_token

    texts = [tokenizer.apply_chat_template(ex["messages"], tools=TOOLS_SCHEMA, tokenize=False) for ex in raw]
    response_ids = tokenizer.encode(RESPONSE_TEMPLATE, add_special_tokens=False)
    feats, lengths, truncated, unmasked = [], [], 0, 0
    for t in texts:
        enc = tokenizer(t, truncation=True, max_length=MAX_LEN)
        full_len = len(tokenizer(t)["input_ids"])
        truncated += int(full_len > MAX_LEN)
        labels, ok = mask_labels(enc["input_ids"], response_ids)
        unmasked += int(not ok)
        feats.append({"input_ids": enc["input_ids"], "attention_mask": enc["attention_mask"], "labels": labels})
        lengths.append(full_len)

    # Cross-check against TRL's own collator when available (any version that has it).
    trl_check = "trl collator not available"
    try:
        try:
            from trl import DataCollatorForCompletionOnlyLM
        except ImportError:
            from trl.trainer.utils import DataCollatorForCompletionOnlyLM
        coll = DataCollatorForCompletionOnlyLM(RESPONSE_TEMPLATE, tokenizer=tokenizer)
        mism = 0
        for f in feats:
            b = coll([{"input_ids": f["input_ids"], "attention_mask": f["attention_mask"]}])
            if b["labels"][0].tolist() != f["labels"]:
                mism += 1
        trl_check = f"labels identical to TRL DataCollatorForCompletionOnlyLM for {len(feats) - mism}/{len(feats)} examples"
    except Exception as exc:  # noqa: BLE001
        trl_check = f"trl collator not available: {type(exc).__name__}: {exc}"

    def collate(batch):
        m = max(len(x["input_ids"]) for x in batch)
        pad = tokenizer.pad_token_id
        ids = [x["input_ids"] + [pad] * (m - len(x["input_ids"])) for x in batch]
        att = [x["attention_mask"] + [0] * (m - len(x["attention_mask"])) for x in batch]
        lab = [x["labels"] + [-100] * (m - len(x["labels"])) for x in batch]
        return {"input_ids": torch.tensor(ids), "attention_mask": torch.tensor(att), "labels": torch.tensor(lab)}

    class ListDS(torch.utils.data.Dataset):
        def __len__(self):
            return len(feats)

        def __getitem__(self, i):
            return feats[i]

    quant_config = BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_compute_dtype=torch.float16,
                                      bnb_4bit_quant_type="nf4")
    base_model = AutoModelForCausalLM.from_pretrained(args.base_model, quantization_config=quant_config,
                                                      device_map="auto")
    lora_config = LoraConfig(r=16, lora_alpha=16, lora_dropout=0.05,
                             target_modules=["q_proj", "k_proj", "v_proj", "o_proj"], task_type="CAUSAL_LM")
    model = get_peft_model(base_model, lora_config)
    model.config.use_cache = False
    model.gradient_checkpointing_enable()
    model.enable_input_require_grads()
    optim = bnb.optim.PagedAdamW8bit(model.parameters(), lr=2e-4, weight_decay=0.0)

    # Hash of the LoRA initialisation, to show both arms start from the same weights per seed.
    h = hashlib.sha256()
    for n, p in sorted(model.named_parameters()):
        if p.requires_grad:
            h.update(n.encode())
            h.update(p.detach().float().cpu().numpy().tobytes())
    lora_init_sha = h.hexdigest()

    targs = TrainingArguments(
        output_dir=os.path.join(args.out, "trainer_tmp"),
        num_train_epochs=3,
        per_device_train_batch_size=2,
        gradient_accumulation_steps=4,
        learning_rate=2e-4,
        lr_scheduler_type="linear",
        warmup_steps=0,
        weight_decay=0.0,
        logging_steps=1,
        save_strategy="no",
        fp16=True,
        report_to=[],
        gradient_checkpointing=True,
        gradient_checkpointing_kwargs={"use_reentrant": False},
        seed=args.seed,
        data_seed=args.seed,
        remove_unused_columns=False,
    )
    trainer = Trainer(model=model, args=targs, train_dataset=ListDS(), data_collator=collate,
                      optimizers=(optim, None))
    t0 = time.time()
    trainer.train()
    elapsed = time.time() - t0
    trainer.save_model(args.out)
    tokenizer.save_pretrained(args.out)

    manifest = {
        "arm": args.arm, "seed": args.seed, "data": os.path.abspath(args.data),
        "data_sha256": sha256_file(args.data), "n_examples": len(raw),
        "token_lengths": {"min": min(lengths), "max": max(lengths), "truncated_over_1024": truncated},
        "examples_without_assistant_turn": unmasked,
        "trl_collator_check": trl_check,
        "lora_init_sha256": lora_init_sha,
        "optimizer_steps": trainer.state.global_step,
        "log_history": trainer.state.log_history,
        "train_seconds": round(elapsed, 1),
        "adapter_sha256": sha256_file(os.path.join(args.out, "adapter_model.safetensors")),
        "versions": {"python": sys.version, "torch": torch.__version__, "cuda": torch.version.cuda,
                     "transformers": transformers.__version__, "peft": peft.__version__,
                     "bitsandbytes": bnb.__version__, "numpy": np.__version__},
        "gpu": torch.cuda.get_device_name(0), "host": platform.node(),
        "finished_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "recipe": "V2 recipe (colab_train_7b_v2.py) on transformers.Trainer; see module docstring",
    }
    with open(os.path.join(args.out, "train_manifest.json"), "w", encoding="utf-8") as fh:
        json.dump(manifest, fh, indent=2, default=str)
    print(json.dumps({k: manifest[k] for k in ["arm", "seed", "optimizer_steps", "adapter_sha256",
                                                "trl_collator_check", "train_seconds"]}))


if __name__ == "__main__":
    main()
