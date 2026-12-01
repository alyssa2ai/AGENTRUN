"""
serve.py -- HPC (offline, localhost) re-host of the historical Colab servers.

ANTIC 2026 revision. Reproduces serving/colab_server*.py without the Colab-only
lines (!pip, ngrok, nest_asyncio). What is kept identical:
  * base model id, 4-bit NF4 quantisation with fp16 compute, device_map="auto";
  * PeftModel.from_pretrained(adapter) + model.eval() (or no adapter for Base);
  * tokenizer.apply_chat_template(messages, tools=tools or None,
    add_generation_prompt=True, tokenize=False);
  * model.generate(max_new_tokens=512, do_sample=False,
    pad_token_id=tokenizer.eos_token_id), decode(skip_special_tokens=True);
  * the /chat response = parse_model_output(raw_text), where the parser and its
    regexes are extracted VERBATIM (via AST) from the condition's own historical
    server file, and the SHA-256 of that file is reported;
  * /health returns 200.
What is added (does not change the /chat response): every request is appended
to --raw-log with the full prompt hash, raw generated text, token counts,
parser output and timing, so raw model outputs are recorded.

Hardware differs from the historical runs (L40 vs Colab T4). That is recorded
in the run manifest and stated as a limitation; it is not hidden.
"""

from __future__ import annotations

import argparse
import ast
import hashlib
import json
import os
import platform
import random
import re
import sys
import time

PARSER_SOURCES = {
    # condition-specific historical server files (snapshot f9e6c60 / a4a6976)
    "single_pass_base": "colab_server_base.py",
    "single_pass_v1": "colab_server.py",
    "two_pass_e4": "colab_server_e4.py",
    "two_pass_v2": "colab_server_v2.py",
}


def sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load_parser(server_file: str):
    """Exec only the module-level regex assignments and parse_model_output()
    from a historical server file (which also contains Colab shell magics, so
    it cannot be imported whole)."""
    src = open(server_file, encoding="utf-8").read()
    # Colab '!pip' lines are not Python; blank them before parsing.
    clean = "\n".join("" if ln.lstrip().startswith("!") else ln for ln in src.splitlines())
    tree = ast.parse(clean)
    keep = []
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(
            isinstance(t, ast.Name) and t.id.startswith("TOOL_CALL") for t in node.targets
        ):
            keep.append(node)
        elif isinstance(node, ast.FunctionDef) and node.name == "parse_model_output":
            keep.append(node)
    names = sorted(
        [t.id for n in keep if isinstance(n, ast.Assign) for t in n.targets]
        + [n.name for n in keep if isinstance(n, ast.FunctionDef)]
    )
    mod = ast.Module(body=keep, type_ignores=[])
    ns: dict = {"re": re, "json": json}
    exec(compile(mod, server_file, "exec"), ns)
    extracted_src = "\n\n".join(ast.get_source_segment(clean, n) for n in keep)
    return ns["parse_model_output"], names, hashlib.sha256(extracted_src.encode()).hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base-model", default="Qwen/Qwen2.5-7B-Instruct")
    ap.add_argument("--adapter", default="none", help="adapter dir or 'none'")
    ap.add_argument("--parser", required=True, choices=sorted(PARSER_SOURCES))
    ap.add_argument("--serving-dir", required=True, help="dir holding historical colab_server*.py")
    ap.add_argument("--port", type=int, default=8000)
    ap.add_argument("--raw-log", required=True)
    ap.add_argument("--manifest-out", required=True)
    ap.add_argument("--seed", type=int, default=0,
                    help="recorded and applied to python/numpy/torch; greedy decoding does not use it")
    args = ap.parse_args()

    server_file = os.path.join(args.serving_dir, PARSER_SOURCES[args.parser])
    parse_model_output, parser_names, parser_src_sha = load_parser(server_file)

    import numpy as np
    import torch
    import transformers
    import peft
    from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig

    random.seed(args.seed)
    np.random.seed(args.seed)
    torch.manual_seed(args.seed)
    torch.cuda.manual_seed_all(args.seed)

    tokenizer = AutoTokenizer.from_pretrained(args.base_model)
    quant_config = BitsAndBytesConfig(
        load_in_4bit=True,
        bnb_4bit_compute_dtype=torch.float16,
        bnb_4bit_quant_type="nf4",
    )
    base_model = AutoModelForCausalLM.from_pretrained(
        args.base_model, quantization_config=quant_config, device_map="auto"
    )
    adapter_sha = None
    if args.adapter and args.adapter.lower() != "none":
        from peft import PeftModel
        model = PeftModel.from_pretrained(base_model, args.adapter)
        adapter_sha = sha256_file(os.path.join(args.adapter, "adapter_model.safetensors"))
    else:
        model = base_model
    model.eval()

    import bitsandbytes
    gen_cfg = model.generation_config.to_dict() if hasattr(model, "generation_config") else {}
    manifest = {
        "started_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "host": platform.node(),
        "python": sys.version,
        "torch": torch.__version__,
        "cuda": torch.version.cuda,
        "cudnn": torch.backends.cudnn.version(),
        "gpu": torch.cuda.get_device_name(0) if torch.cuda.is_available() else None,
        "transformers": transformers.__version__,
        "peft": peft.__version__,
        "bitsandbytes": bitsandbytes.__version__,
        "base_model": args.base_model,
        "base_model_resolved": getattr(base_model.config, "_name_or_path", None),
        "adapter": args.adapter,
        "adapter_sha256": adapter_sha,
        "parser": args.parser,
        "parser_source_file": server_file,
        "parser_source_file_sha256": sha256_file(server_file),
        "parser_extracted_names": parser_names,
        "parser_extracted_source_sha256": parser_src_sha,
        "generate_kwargs": {"max_new_tokens": 512, "do_sample": False, "pad_token_id": "tokenizer.eos_token_id"},
        "model_generation_config": gen_cfg,
        "seed": args.seed,
        "deterministic_algorithms": False,
        "note": "greedy decoding; seed recorded but does not enter greedy argmax",
    }
    with open(args.manifest_out, "w", encoding="utf-8") as fh:
        json.dump(manifest, fh, indent=2, default=str)

    from fastapi import FastAPI, Request
    import uvicorn

    app = FastAPI()
    counter = {"n": 0}

    @app.post("/chat")
    async def chat(request: Request):
        body = await request.json()
        messages = body.get("messages", [])
        tools = body.get("tools", [])
        prompt = tokenizer.apply_chat_template(
            messages, tools=tools if tools else None,
            add_generation_prompt=True, tokenize=False,
        )
        inputs = tokenizer(prompt, return_tensors="pt").to(model.device)
        t0 = time.time()
        with torch.no_grad():
            output_ids = model.generate(
                **inputs,
                max_new_tokens=512,
                do_sample=False,
                pad_token_id=tokenizer.eos_token_id,
            )
        generated = output_ids[0][inputs["input_ids"].shape[1]:]
        raw_text = tokenizer.decode(generated, skip_special_tokens=True)
        raw_text_with_special = tokenizer.decode(generated, skip_special_tokens=False)
        parsed = parse_model_output(raw_text)
        counter["n"] += 1
        rec = {
            "request_index": counter["n"],
            "t_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "n_messages": len(messages),
            "messages": messages,
            "tools_sha256": hashlib.sha256(json.dumps(tools, sort_keys=True).encode()).hexdigest(),
            "prompt_sha256": hashlib.sha256(prompt.encode("utf-8")).hexdigest(),
            "prompt_tokens": int(inputs["input_ids"].shape[1]),
            "generated_tokens": int(generated.shape[0]),
            "hit_max_new_tokens": int(generated.shape[0]) >= 512,
            "raw_text": raw_text,
            "raw_text_with_special_tokens": raw_text_with_special,
            "parser_output": parsed,
            "gen_seconds": round(time.time() - t0, 3),
        }
        with open(args.raw_log, "a", encoding="utf-8", newline="\n") as fh:
            fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
        return parsed

    @app.get("/health")
    async def health():
        return {"status": "ok", "adapter": args.adapter, "adapter_sha256": adapter_sha,
                "parser": args.parser}

    uvicorn.run(app, host="127.0.0.1", port=args.port, log_level="warning")


if __name__ == "__main__":
    main()
