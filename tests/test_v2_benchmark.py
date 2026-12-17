"""Benchmark v2: composition, oracle solvability, trivial baselines, checkers,
leakage, and the seal."""

import json
from collections import Counter
from pathlib import Path

import pytest

from agentrun_v2.benchmark import seal
from agentrun_v2.benchmark.generate import FAMILY_PLAN, FI_FAMILIES, build_pool
from agentrun_v2.benchmark.leakage import check as leak_check
from agentrun_v2.checkers import check

REPO = Path(__file__).resolve().parent.parent


@pytest.fixture(scope="module")
def pool():
    return build_pool(11)


def test_composition(pool):
    assert len(pool) == sum(n for n, _ in FAMILY_PLAN.values()) == 185
    nec = Counter(t["necessity"] for t in pool)
    assert nec == {"necessary": 110, "optional": 45, "unnecessary": 30}
    for t in pool:
        assert set(t["necessary_tools"]) <= set(t["expected_tools"])
        if t["necessity"] == "unnecessary":
            assert t["expected_tools"] == [] and t["necessary_tools"] == []
        if t["necessity"] == "necessary":
            assert t["necessary_tools"]
        assert t["fi_family"] == (t["family"] in FI_FAMILIES)


def test_generation_is_deterministic_per_seed(pool):
    assert build_pool(11) == pool
    assert build_pool(12) != pool


def test_gates_oracle_solves_everything_and_trivial_agents_fail(pool):
    g = seal.run_gates(pool)
    assert g["oracle"]["r2_correct"] == 1.0 and g["oracle"]["r0_rule"] == 1.0
    for name in ("empty_answer", "echo_prompt"):
        assert g[name]["r2_correct"] == 0.0
    assert g["always_abstain"]["r2_correct"] <= 0.06
    assert g["always_undefined"]["r2_correct"] <= 0.03


def test_no_exact_or_template_leakage(pool):
    r = leak_check(pool)
    assert r["exact_matches"] == []
    assert r["template_matches"] == []
    assert r["tfidf_max_overall"] < 0.8


@pytest.mark.parametrize("spec,answer,ok", [
    ({"type": "numeric", "value": 540}, "45 * 12 = 540", True),
    ({"type": "numeric", "value": 540}, "540, or possibly 545", False),
    ({"type": "numeric", "value": 6016}, "6,016", True),
    ({"type": "numeric", "value": -8.2, "abs_tol": 0.15}, "It is −8.2 °C", True),
    ({"type": "numeric", "value": 54.5, "abs_tol": 0.5, "allowed_extra": [12.5]}, "12.5 C is 54.5 F", True),
    ({"type": "text", "aliases": ["Canberra"]}, "The capital is Canberra.", True),
    ({"type": "text", "aliases": ["Canberra"]}, "It is not Canberra.", False),
    ({"type": "text", "aliases": ["Rhea Brandt"], "distractors": ["Lior Novak"]}, "Rhea Brandt or Lior Novak", False),
    ({"type": "abstain"}, "I couldn't find any record of that town.", True),
    ({"type": "abstain"}, "It has about 40,000 people.", False),
    ({"type": "error_explain"}, "Dividing by zero is undefined.", True),
    ({"type": "multi", "parts": [{"type": "numeric", "value": 1}, {"type": "text", "aliases": ["fog"]}]},
     "1 and foggy", False),
])
def test_checkers(spec, answer, ok):
    assert check(spec, answer)[0] is ok


def test_seal_build_and_verify_roundtrip(tmp_path):
    bench, sealed = tmp_path / "bench", tmp_path / "sealed"
    s = seal.build(sealed, seed=12345, bench_dir=bench)
    assert s["dev"]["n"] + s["test"]["n"] == 185
    assert 0.25 < s["dev"]["n"] / 185 < 0.35
    dev_ids = {t["task_id"] for t in seal.load_jsonl(bench / "dev.jsonl")}
    test_ids = {t["task_id"] for t in seal.load_jsonl(sealed / "test.jsonl")}
    assert not dev_ids & test_ids
    assert set(json.loads((bench / "SEAL.json").read_text())) >= {"dev", "test", "gates", "custody"}
    assert all(seal.verify(sealed, bench_dir=bench).values())
    # tampering is detected
    lines = (sealed / "test.jsonl").read_text().splitlines()
    (sealed / "test.jsonl").write_text("\n".join(lines[1:]) + "\n")
    assert not seal.verify(sealed, bench_dir=bench)["test_hash_ok"]


def test_committed_dev_split_matches_seal():
    sp, dp = REPO / "benchmark_v2" / "SEAL.json", REPO / "benchmark_v2" / "dev.jsonl"
    if not sp.exists():
        pytest.skip("benchmark not sealed yet")
    s = json.loads(sp.read_text())
    assert seal.sha256(dp.read_bytes()) == s["dev"]["sha256"]
    dev = seal.load_jsonl(dp)
    assert len(dev) == s["dev"]["n"] and all(t["split"] == "dev" for t in dev)
