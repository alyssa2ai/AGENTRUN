"""Score a v2 run log.

    python scripts/score_v2.py runs/X.jsonl [--tasks dev|legacy|PATH] [--out scores.json]

Benchmark v2 logs are scored by agentrun_v2.scorer_v2 (R2, R0-rule,
compliance, call accounting, failure modes). Legacy logs are scored by the
frozen eval/harness.py (R0).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from agentrun_v2.benchmark.seal import load_jsonl  # noqa: E402
from agentrun_v2.legacy import score_legacy  # noqa: E402
from agentrun_v2.parser import PARSER_VERSION  # noqa: E402
from agentrun_v2.runner import read_log  # noqa: E402
from agentrun_v2.scorer_v2 import score_log, summarize  # noqa: E402

REPO = Path(__file__).resolve().parent.parent


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("log", type=Path)
    p.add_argument("--tasks", default="dev")
    p.add_argument("--out", type=Path)
    p.add_argument("--force", action="store_true", help="score even if hashes/versions differ")
    a = p.parse_args(argv)
    manifest, recs = read_log(a.log)
    if a.tasks == "legacy":
        scores = score_legacy(recs)
        summary = {"scorer": "eval/harness.py (frozen)", "n": len(scores), "r0_pass": sum(s["r0"] for s in scores)}
    else:
        path = REPO / "benchmark_v2" / "dev.jsonl" if a.tasks == "dev" else Path(a.tasks)
        file_hash = hashlib.sha256(path.read_bytes()).hexdigest()
        if manifest.get("benchmark_sha256") != file_hash and not a.force:
            raise SystemExit(f"log was produced on benchmark {manifest.get('benchmark_sha256', '?')[:12]}, "
                             f"but {path.name} hashes to {file_hash[:12]}; pass --force to score anyway")
        if manifest.get("parser_version") != PARSER_VERSION and not a.force:
            raise SystemExit(f"log parser {manifest.get('parser_version')} != current {PARSER_VERSION}")
        scores = score_log(load_jsonl(path), recs)
        summary = summarize(scores)
    result = {"run_id": manifest["run_id"], "condition": manifest["condition"], "seed": manifest["seed"],
              "max_steps": manifest["max_steps"], "summary": summary, "per_task": scores}
    text = json.dumps(result, indent=1)
    if a.out:
        a.out.write_text(text, encoding="utf-8")
    print(json.dumps(summary, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
