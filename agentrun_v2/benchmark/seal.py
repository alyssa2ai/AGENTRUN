"""Build, check, split and seal benchmark v2 (protocol §5.6).

    python -m agentrun_v2.benchmark.seal build --sealed-dir <outside the repo>
    python -m agentrun_v2.benchmark.seal verify --sealed-dir <dir>

`build` draws a secret task seed, generates the pool, runs the gates (oracle
solves every task; no exact-match leakage), splits ~30% dev / ~70% test
stratified by family, writes the dev split to benchmark_v2/dev.jsonl and the
test split plus the secret seed to the sealed directory, and writes
benchmark_v2/SEAL.json with SHA-256 hashes and aggregate counts only.

`verify` re-hashes the sealed test file and regenerates it from the secret
seed, confirming both match SEAL.json.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import platform
import random
import secrets
import sys
import tempfile
import time
from collections import Counter
from pathlib import Path

from agentrun_v2.benchmark import leakage
from agentrun_v2.benchmark.generate import FAMILY_PLAN, GENERATOR_VERSION, build_pool
from agentrun_v2.benchmark.oracle import TRIVIAL_AGENTS, oracle_client
from agentrun_v2.env.toolenv import ToolEnv
from agentrun_v2.runner import RunConfig, read_log, run_benchmark
from agentrun_v2.scorer_v2 import score_log, summarize

REPO = Path(__file__).resolve().parents[2]
BENCH_DIR = REPO / "benchmark_v2"
DEV_FRACTION = 0.30
# Code whose behaviour determines the tasks or their scores. Hashed into
# SEAL.json; verify() reports any change.
SEALED_CODE = [
    "agentrun_v2/benchmark/generate.py", "agentrun_v2/benchmark/oracle.py", "agentrun_v2/benchmark/seal.py",
    "agentrun_v2/checkers.py", "agentrun_v2/scorer_v2.py", "agentrun_v2/parser.py", "agentrun_v2/runner.py",
    "agentrun_v2/env/toolenv.py", "agentrun_v2/env/world.py", "agentrun_v2/clients.py", "agentrun_v2/legacy.py",
    "scripts/score_v2.py", "scripts/run_v2_eval.py", "tools.py",
]


def code_hashes() -> dict[str, str]:
    return {p: hashlib.sha256((REPO / p).read_bytes().replace(b"\r\n", b"\n")).hexdigest() for p in SEALED_CODE}


def dumps_jsonl(tasks: list[dict]) -> bytes:
    return "".join(json.dumps(t, sort_keys=True, ensure_ascii=False) + "\n" for t in tasks).encode("utf-8")


def sha256(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def load_jsonl(path: Path) -> list[dict]:
    return [json.loads(x) for x in Path(path).read_text(encoding="utf-8").splitlines() if x.strip()]


def split(pool: list[dict], seed: int) -> tuple[list[dict], list[dict]]:
    rng = random.Random(f"{seed}|split")
    dev, test = [], []
    for fam in FAMILY_PLAN:
        items = [t for t in pool if t["family"] == fam]
        rng.shuffle(items)
        k = max(1, round(DEV_FRACTION * len(items)))
        dev += items[:k]
        test += items[k:]
    for t in dev:
        t["split"] = "dev"
    for t in test:
        t["split"] = "test"
    return dev, test


def counts(tasks: list[dict]) -> dict:
    return {"n": len(tasks), "by_necessity": dict(Counter(t["necessity"] for t in tasks)),
            "by_family": dict(Counter(t["family"] for t in tasks)),
            "fi_family": sum(t["fi_family"] for t in tasks)}


def run_gates(pool: list[dict]) -> dict:
    env = ToolEnv()
    tmp = Path(tempfile.mkdtemp(prefix="agentrun_gate_"))
    res = {}
    for name, client in [("oracle", oracle_client(pool))] + list(TRIVIAL_AGENTS.items()):
        cfg = RunConfig(run_id=f"gate-{name}", condition=name, max_steps=3, benchmark_id="pool",
                        benchmark_sha256="n/a")
        _, recs = read_log(run_benchmark(client, pool, cfg, tmp / f"{name}.jsonl", env))
        sc = score_log(pool, recs)
        s = summarize(sc)
        res[name] = {"r2_correct": s["r2_correct"], "r0_rule": s["r0_rule"],
                     "failures": [x["task_id"] for x in sc if not x["correct"]] if name == "oracle" else None,
                     "arg_check_failures": [x["task_id"] for x in sc if x["arg_correct"] is False]
                     if name == "oracle" else None}
    if res["oracle"]["failures"] or res["oracle"]["arg_check_failures"] or res["oracle"]["r0_rule"] != 1.0:
        raise RuntimeError(f"oracle gate failed: {res['oracle']}")
    res["env_data_sha256"] = env.data_hash
    return res


def build(sealed_dir: Path, seed: int | None = None, bench_dir: Path = BENCH_DIR) -> dict:
    sealed_dir = Path(sealed_dir).resolve()
    if REPO in sealed_dir.parents or sealed_dir == REPO:
        print("WARNING: sealed dir is inside the repository; make sure it is git-ignored and move it out.",
              file=sys.stderr)
    seed = seed if seed is not None else secrets.randbits(62)
    pool = build_pool(seed)
    gates = run_gates(pool)
    leak = leakage.check(pool)
    if leak["exact_matches"]:
        raise RuntimeError(f"exact-match leakage: {leak['exact_matches']}")
    flagged = set(leak["template_matches"]) | set(leak["tfidf_flagged"])
    by_id = {r["task_id"]: r for r in leak["per_task"]}
    for t in pool:
        t["leakage"] = {"template_overlap": bool(by_id[t["task_id"]]["template_matches"]),
                        "tfidf_max": by_id[t["task_id"]]["tfidf_max"], "flagged": t["task_id"] in flagged}
    dev, test = split(pool, seed)
    dev_b, test_b = dumps_jsonl(dev), dumps_jsonl(test)

    sealed_dir.mkdir(parents=True, exist_ok=True)
    (sealed_dir / "test.jsonl").write_bytes(test_b)
    (sealed_dir / "SECRET_seed.json").write_text(json.dumps(
        {"task_seed": seed, "generator_version": GENERATOR_VERSION,
         "warning": "Anyone with this seed can regenerate the test split. Keep it with the sealed file."},
        indent=1) + "\n", encoding="utf-8")
    test_leak = [r for r in leak["per_task"] if r["task_id"] in {t["task_id"] for t in test}]
    (sealed_dir / "test_leakage_detail.json").write_text(json.dumps(test_leak, indent=1, ensure_ascii=False),
                                                         encoding="utf-8")

    bench_dir.mkdir(parents=True, exist_ok=True)
    (bench_dir / "dev.jsonl").write_bytes(dev_b)
    seal = {
        "benchmark_id": "agentrun-bench-v2", "generator_version": GENERATOR_VERSION,
        "sealed_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "env_data_sha256": gates["env_data_sha256"],
        "code_sha256": code_hashes(),
        "python": platform.python_version(),
        "dev": {"sha256": sha256(dev_b), **counts(dev)},
        "test": {"sha256": sha256(test_b), **counts(test)},
        "gates": {
            "oracle_solves_all": True, "oracle_r2": gates["oracle"]["r2_correct"],
            "trivial_agents_r2": {k: gates[k]["r2_correct"] for k in TRIVIAL_AGENTS},
            "leakage_exact_matches": 0, "leakage_template_matches": len(leak["template_matches"]),
            "leakage_tfidf_flagged": len(leak["tfidf_flagged"]), "leakage_tfidf_max": leak["tfidf_max_overall"],
            "leakage_embedding_check": leak["embedding_check"],
        },
        "custody": "Generated and sealed by an AI assistant (Claude) on behalf of the researcher. The researcher "
                   "has not inspected test items. Move the sealed directory outside the repository and do not "
                   "open test.jsonl until the confirmatory evaluation (protocol §5.6).",
    }
    (bench_dir / "SEAL.json").write_text(json.dumps(seal, indent=1) + "\n", encoding="utf-8")
    return seal


def verify(sealed_dir: Path, bench_dir: Path = BENCH_DIR) -> dict:
    seal = json.loads((bench_dir / "SEAL.json").read_text(encoding="utf-8"))
    test_b = (Path(sealed_dir) / "test.jsonl").read_bytes()
    dev_b = (bench_dir / "dev.jsonl").read_bytes()
    seed = json.loads((Path(sealed_dir) / "SECRET_seed.json").read_text(encoding="utf-8"))["task_seed"]
    out = {"test_hash_ok": sha256(test_b) == seal["test"]["sha256"],
           "dev_hash_ok": sha256(dev_b) == seal["dev"]["sha256"],
           "env_hash_ok": ToolEnv().data_hash == seal["env_data_sha256"]}
    out["code_unchanged"] = code_hashes() == seal.get("code_sha256")
    pool = build_pool(seed)
    dev, test = split(pool, seed)

    def strip(ts):
        return [{k: v for k, v in t.items() if k != "leakage"} for t in ts]

    out["regenerates_test"] = strip(load_jsonl(Path(sealed_dir) / "test.jsonl")) == strip(test)
    out["regenerates_dev"] = strip(load_jsonl(bench_dir / "dev.jsonl")) == strip(dev)
    return out


def python_matches(bench_dir: Path = BENCH_DIR) -> bool:
    """Informational: seeded `random` is stable across CPython 3.x for the
    calls used here, so a different Python version is reported, not failed."""
    seal = json.loads((bench_dir / "SEAL.json").read_text(encoding="utf-8"))
    return seal.get("python") == platform.python_version()


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("command", choices=["build", "verify"])
    p.add_argument("--sealed-dir", type=Path, required=True)
    a = p.parse_args(argv)
    if a.command == "build":
        seal = build(a.sealed_dir)
        print(json.dumps({k: seal[k] for k in ("dev", "test", "gates")}, indent=1))
        return 0
    out = verify(a.sealed_dir)
    print(json.dumps({**out, "python_version_matches_seal (info)": python_matches()}, indent=1))
    return 0 if all(out.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())
