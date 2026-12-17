"""Run one condition on benchmark v2 (or the legacy 23 tasks) with full logging.

    python scripts/run_v2_eval.py --server-url $COLAB_SERVER_URL --condition D35_F11 --seed 1 \
        --tasks dev --max-steps 6 --out runs/D35_F11_s1_dev_b6.jsonl --record runs/cassettes/...jsonl

--tasks: dev (benchmark_v2/dev.jsonl), legacy (the frozen 23 tasks, R0), or a
path to a task JSONL (e.g. the sealed test file, only for the confirmatory
run). --replay CASSETTE re-runs from a recording instead of a server.
"""

from __future__ import annotations

import argparse
import hashlib
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from agentrun_v2.benchmark.seal import load_jsonl  # noqa: E402
from agentrun_v2.clients import HttpRawClient, RecordingClient, ReplayClient  # noqa: E402
from agentrun_v2.legacy import legacy_tasks  # noqa: E402
from agentrun_v2.runner import RunConfig, run_benchmark  # noqa: E402

REPO = Path(__file__).resolve().parent.parent


def _git_commit() -> str | None:
    try:
        return subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=REPO, text=True).strip()
    except Exception:
        return None


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    src = p.add_mutually_exclusive_group(required=True)
    src.add_argument("--server-url")
    src.add_argument("--replay", type=Path)
    p.add_argument("--condition", required=True)
    p.add_argument("--seed", type=int)
    p.add_argument("--adapter", help="adapter name/path as served")
    p.add_argument("--tasks", default="dev")
    p.add_argument("--max-steps", type=int, required=True, choices=[3, 6])
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--record", type=Path, help="cassette path to record model responses")
    p.add_argument("--notes", default="")
    a = p.parse_args(argv)

    if a.tasks == "legacy":
        tasks, bench_id = legacy_tasks(), "legacy-23"
        bench_hash = hashlib.sha256((REPO / "eval" / "tasks.py").read_bytes()).hexdigest()
    else:
        path = REPO / "benchmark_v2" / "dev.jsonl" if a.tasks == "dev" else Path(a.tasks)
        tasks, bench_id = load_jsonl(path), f"bench-v2:{path.name}"
        bench_hash = hashlib.sha256(path.read_bytes()).hexdigest()

    if a.replay:
        client = ReplayClient(a.replay)
    else:
        client = HttpRawClient(a.server_url)
        if a.record:
            client = RecordingClient(client, a.record)
    adapter_sha = None
    if not a.replay:
        adapter_sha = client.describe().get("server", {}).get("adapter_sha256")
    cfg = RunConfig(run_id=a.out.stem, condition=a.condition, max_steps=a.max_steps, benchmark_id=bench_id,
                    benchmark_sha256=bench_hash, seed=a.seed, adapter=a.adapter, adapter_sha256=adapter_sha,
                    git_commit=_git_commit(), notes=a.notes)
    out = run_benchmark(client, tasks, cfg, a.out)
    if a.replay and client.unused():
        raise SystemExit(f"replay left {client.unused()} recorded responses unused: the run diverged")
    print(f"wrote {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
