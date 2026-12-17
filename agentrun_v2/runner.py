"""v2 agent loop with full logging.

Loop semantics match ft_agent.QwenRemoteClient.run(): each step sends the
conversation and tool schemas to the model; if the parsed output contains
tool calls, every call is executed and an assistant <tool_call> message plus
a tool message are appended per call; otherwise the text is the final answer.
After max_steps without a final answer the answer is the fixed timeout
message and hit_max_steps is set.

Differences from ft_agent.py (all logged): the raw generation is kept, the
parser runs client-side and is versioned, tools run in the deterministic
ToolEnv (not live services), every observation is stored in full, and each
tool call carries an outcome class (OK / VALIDATION_ERROR / TOOL_ERROR).
"""

from __future__ import annotations

import hashlib
import json
import platform
import time
from dataclasses import dataclass
from pathlib import Path

from agentrun_v2 import __version__
from agentrun_v2.clients import ModelClient, canonical, request_hash
from agentrun_v2.env.toolenv import ENV_VERSION, TOOL_SCHEMAS, ToolEnv
from agentrun_v2.parser import PARSER_VERSION, parse_model_output

# Must match training (training/generate_dataset.py) and ft_agent.SYSTEM_PROMPT.
SYSTEM_PROMPT = (
    "You are a helpful AI agent with access to tools: calculator, word_count, "
    "web_search, and get_weather. Use tools when you need real information or "
    "exact computation. Respond directly when you already know the answer."
)
TIMEOUT_MESSAGE = "Max steps reached without a final answer."
TC_OPEN, TC_CLOSE = "<" + "tool_call" + ">", "</" + "tool_call" + ">"


@dataclass
class RunConfig:
    run_id: str
    condition: str
    max_steps: int
    benchmark_id: str
    benchmark_sha256: str
    seed: int | None = None
    adapter: str | None = None
    adapter_sha256: str | None = None
    base_model: str = "Qwen/Qwen2.5-7B-Instruct"
    git_commit: str | None = None
    notes: str = ""


def run_task(client: ModelClient, env: ToolEnv, prompt: str, max_steps: int) -> dict:
    conversation = [{"role": "system", "content": SYSTEM_PROMPT}, {"role": "user", "content": prompt}]
    steps, final_answer, hit_max = [], None, False
    t0 = time.monotonic()
    for step in range(1, max_steps + 1):
        req_hash = request_hash(conversation, TOOL_SCHEMAS)
        g0 = time.monotonic()
        resp = client.generate(conversation, TOOL_SCHEMAS)
        gen_s = time.monotonic() - g0
        raw = resp["raw_text"]
        parsed = parse_model_output(raw)
        rec = {"step": step, "request_sha256": req_hash, "raw_text": raw, "generation_meta": resp.get("meta", {}),
               "parse": parsed, "tool_outcomes": [], "timing": {"generate_s": round(gen_s, 4)}}
        steps.append(rec)
        if not parsed["tool_calls"]:
            final_answer = (parsed["text"] or "").strip()
            break
        for tc in parsed["tool_calls"]:
            out = env.call(tc.get("name"), tc.get("arguments", {}))
            rec["tool_outcomes"].append({"tool_name": out.tool_name, "arguments": out.arguments,
                                         "status": out.status, "detail": out.detail,
                                         "observation": out.observation})
            conversation.append({"role": "assistant", "content": TC_OPEN + json.dumps(
                {"name": tc.get("name"), "arguments": tc.get("arguments", {})}) + TC_CLOSE})
            conversation.append({"role": "tool", "name": out.tool_name, "content": out.observation})
    else:
        final_answer, hit_max = TIMEOUT_MESSAGE, True
    return {"steps": steps, "final_answer": final_answer, "hit_max_steps": hit_max, "n_steps": len(steps),
            "timing": {"total_s": round(time.monotonic() - t0, 4)}}


def manifest(cfg: RunConfig, client: ModelClient, env: ToolEnv) -> dict:
    return {
        "record_type": "manifest", "agentrun_v2_version": __version__, "run_id": cfg.run_id,
        "condition": cfg.condition, "base_model": cfg.base_model, "adapter": cfg.adapter,
        "adapter_sha256": cfg.adapter_sha256, "seed": cfg.seed, "max_steps": cfg.max_steps,
        "parser_version": PARSER_VERSION, "env_version": ENV_VERSION, "env_data_sha256": env.data_hash,
        "benchmark_id": cfg.benchmark_id, "benchmark_sha256": cfg.benchmark_sha256,
        "system_prompt_sha256": hashlib.sha256(SYSTEM_PROMPT.encode()).hexdigest(),
        "tool_schemas_sha256": hashlib.sha256(canonical(TOOL_SCHEMAS).encode()).hexdigest(),
        "client": client.describe(), "git_commit": cfg.git_commit, "python": platform.python_version(),
        "started_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "notes": cfg.notes,
    }


def run_benchmark(client: ModelClient, tasks: list[dict], cfg: RunConfig, out_path: Path,
                  env: ToolEnv | None = None) -> Path:
    """Run every task and write a JSONL log: one manifest line, then one
    record per task. Each task starts from a fresh conversation."""
    env = env or ToolEnv()
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(canonical(manifest(cfg, client, env)) + "\n")
        for task in tasks:
            res = run_task(client, env, task["prompt"], cfg.max_steps)
            f.write(canonical({"record_type": "task", "task_id": task["task_id"], "prompt": task["prompt"],
                               **res}) + "\n")
    return out_path


def read_log(path: Path) -> tuple[dict, list[dict]]:
    lines = [json.loads(x) for x in Path(path).read_text(encoding="utf-8").splitlines() if x.strip()]
    if not lines or lines[0].get("record_type") != "manifest":
        raise ValueError(f"{path}: first line is not a manifest")
    return lines[0], lines[1:]


def strip_timing(obj):
    """Copy of a log record without wall-clock fields (for replay comparison)."""
    if isinstance(obj, dict):
        return {k: strip_timing(v) for k, v in obj.items() if k not in ("timing", "started_utc", "client")}
    if isinstance(obj, list):
        return [strip_timing(v) for v in obj]
    return obj
