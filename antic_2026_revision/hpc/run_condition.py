"""
run_condition.py -- one evaluation run of one condition, through the historical
client (ft_agent.QwenRemoteClient, commit f9e6c60) and the historical MCP tool
server (mcp_server.py, run unchanged behind the fixture cassette).

ANTIC 2026 revision. Behavioural settings are those of
evaluation/run_eval_finetuned.py / run_eval_v2.py / run_eval_base.py:
max_steps=3, pace_delay=1.0 s, sequential tasks, reset_memory() per task,
scoring with eval.harness.score_task (via run_benchmark).

Instrumentation only (no behaviour change):
  * a subclass of QwenRemoteClient records, per model turn, the step index,
    the server's parsed text / tool_calls and the number of messages sent;
  * full (untruncated) tool observations are saved, in addition to the
    historical 200-character `result_preview` field.

Usage (inside the Slurm job, after serve.py is listening):
  python run_condition.py --condition V1 --run-id r1 --server http://127.0.0.1:8000 \
      --stack-dir ../stack_f9e6c60 --out-dir <run dir> --cassette <cassette.jsonl> \
      --fixture-mode replay [--tasks legacy23|heldout]
"""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import os
import platform
import sys
import time


def sha256_file(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--condition", required=True)
    ap.add_argument("--run-id", required=True)
    ap.add_argument("--server", default="http://127.0.0.1:8000")
    ap.add_argument("--stack-dir", required=True)
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--cassette", required=True)
    ap.add_argument("--fixture-mode", choices=["replay", "record"], default="replay")
    ap.add_argument("--tasks", choices=["legacy23", "heldout"], default="legacy23")
    ap.add_argument("--heldout-file", default=None)
    ap.add_argument("--max-steps", type=int, default=3)
    ap.add_argument("--pace-delay", type=float, default=1.0)
    args = ap.parse_args()

    stack = os.path.abspath(args.stack_dir)
    out = os.path.abspath(args.out_dir)
    # resolve every path BEFORE chdir (a relative cassette path once silently broke the tools)
    args.cassette = os.path.abspath(args.cassette)
    if args.heldout_file:
        args.heldout_file = os.path.abspath(args.heldout_file)
    if not os.path.isfile(args.cassette):
        raise SystemExit(f"cassette not found: {args.cassette}")
    os.makedirs(out, exist_ok=True)
    sys.path.insert(0, stack)
    os.chdir(stack)  # ft_agent launches "mcp_server.py"-style scripts relative to cwd

    # MCP subprocess inherits os.environ (ft_agent passes env=dict(os.environ)).
    os.environ["FIXTURE_CASSETTE"] = os.path.abspath(args.cassette)
    os.environ["FIXTURE_MODE"] = args.fixture_mode
    os.environ["FIXTURE_HIT_LOG"] = os.path.join(out, "fixture_hits.jsonl")
    os.environ["FIXTURE_MISS_LOG"] = os.path.join(out, "fixture_misses.jsonl")

    from ft_agent import QwenRemoteClient  # historical client, unchanged
    from eval.harness import run_benchmark

    if args.tasks == "legacy23":
        from eval.tasks import TASKS
        task_file = os.path.join(stack, "eval", "tasks.py")
    else:
        import importlib.util
        spec = importlib.util.spec_from_file_location("heldout_tasks", args.heldout_file)
        m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(m)
        TASKS = m.TASKS
        task_file = args.heldout_file

    turns: list[dict] = []
    current = {"task_id": None}

    class InstrumentedClient(QwenRemoteClient):
        async def _query_remote_model(self, messages, verbose=True, step=1):
            resp = await super()._query_remote_model(messages, verbose=verbose, step=step)
            turns.append({
                "task_id": current["task_id"],
                "step": step,
                "n_messages_sent": len(messages),
                "server_text": resp.text,
                "tool_calls": [{"name": c.tool_name, "arguments": c.arguments} for c in resp.tool_calls],
                "t_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            })
            return resp

        def reset_memory(self):
            super().reset_memory()

    agent = InstrumentedClient(
        colab_server_url=args.server,
        mcp_server_script="mcp_server_frozen.py",
        max_steps=args.max_steps,
    )

    # Track which task is running, for the per-turn log, without touching the harness.
    orig_run = agent.run

    async def run_with_tag(prompt, verbose=True):
        current["task_id"] = next(t.id for t in TASKS if t.prompt == prompt)
        return await orig_run(prompt, verbose=verbose)

    agent.run = run_with_tag

    started = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())

    async def go():
        await agent.connect(verbose=False)
        try:
            return await run_benchmark(agent, TASKS, verbose=False, pace_delay_seconds=args.pace_delay), \
                agent.tools_schema
        finally:
            await agent.close()

    results, tools_schema = asyncio.run(go())
    finished = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())

    misses_path = os.environ["FIXTURE_MISS_LOG"]
    n_miss = sum(1 for _ in open(misses_path, encoding="utf-8")) if os.path.exists(misses_path) else 0
    hits_path = os.environ["FIXTURE_HIT_LOG"]
    hit_events = [json.loads(l) for l in open(hits_path, encoding="utf-8")] if os.path.exists(hits_path) else []
    n_live = sum(1 for e in hit_events if e["result"] == "recorded")
    n_replayed = sum(1 for e in hit_events if e["result"] == "hit")

    # Sanity: every web_search call makes >=1 cassette event, every get_weather call >=1
    # (geocode). Fewer events than calls means the tools failed outside the cassette.
    n_provider_calls = sum(1 for r in results for tc in r.trace.tool_calls
                           if tc.tool_name in ("web_search", "get_weather"))
    fixture_events_ok = (n_live + n_replayed) >= n_provider_calls

    recs = []
    for r in results:
        recs.append({
            "task_id": r.task.id,
            "category": r.task.category,
            "success": r.success,
            "failure_reasons": r.failure_reasons,
            "steps_taken": r.trace.steps_taken,
            "tool_calls": [
                {
                    "tool_name": tc.tool_name,
                    "arguments": tc.arguments,
                    "is_error": tc.is_error,
                    "result_preview": tc.result[:200] if len(tc.result) > 200 else tc.result,
                    "result_full": tc.result,
                }
                for tc in r.trace.tool_calls
            ],
            "final_answer": r.trace.final_answer,
            "latency_seconds": r.trace.latency_seconds,
            "hit_max_steps": r.trace.hit_max_steps,
            "turns": [t for t in turns if t["task_id"] == r.task.id],
        })

    payload = {
        "condition": args.condition,
        "run_id": args.run_id,
        "task_set": args.tasks,
        "task_file": task_file,
        "task_file_sha256": sha256_file(task_file),
        "started_utc": started,
        "finished_utc": finished,
        "host": platform.node(),
        "client": "ft_agent.QwenRemoteClient (snapshot f9e6c60) + per-turn instrumentation subclass",
        "client_sha256": sha256_file(os.path.join(stack, "ft_agent.py")),
        "harness_sha256": sha256_file(os.path.join(stack, "eval", "harness.py")),
        "mcp_server_sha256": sha256_file(os.path.join(stack, "mcp_server.py")),
        "tools_sha256": sha256_file(os.path.join(stack, "tools.py")),
        "tools_schema_sent_to_server": tools_schema,
        "tools_schema_sha256": hashlib.sha256(json.dumps(tools_schema, sort_keys=True).encode()).hexdigest(),
        "max_steps": args.max_steps,
        "pace_delay_seconds": args.pace_delay,
        "fixture_mode": args.fixture_mode,
        "cassette": os.path.abspath(args.cassette),
        "cassette_sha256_at_end": sha256_file(args.cassette) if os.path.exists(args.cassette) else None,
        "fixture_misses": n_miss,
        "fixture_live_captures_in_this_run": n_live,
        "fixture_replays_in_this_run": n_replayed,
        "provider_tool_calls": n_provider_calls,
        "valid": (n_miss == 0 and fixture_events_ok),
        "total_tasks": len(recs),
        "passed": sum(1 for x in recs if x["success"]),
        "results": recs,
    }
    with open(os.path.join(out, "results.json"), "w", encoding="utf-8", newline="\n") as fh:
        json.dump(payload, fh, indent=2, ensure_ascii=False)
    print(f"[{args.condition}/{args.run_id}] passed {payload['passed']}/{payload['total_tasks']} "
          f"fixture_misses={n_miss} live_captures={n_live} replays={n_replayed} provider_calls={n_provider_calls} valid={payload['valid']}")


if __name__ == "__main__":
    main()
