"""Phase 2 gate: replaying a recorded run reproduces its log and scores exactly."""

import json

import pytest

from agentrun_v2.benchmark.generate import build_pool
from agentrun_v2.benchmark.oracle import oracle_client
from agentrun_v2.clients import RecordingClient, ReplayClient, ReplayMiss, ScriptedClient
from agentrun_v2.legacy import legacy_tasks, score_legacy
from agentrun_v2.runner import TIMEOUT_MESSAGE, RunConfig, read_log, run_benchmark, strip_timing
from agentrun_v2.scorer_v2 import score_log, summarize


@pytest.fixture(scope="module")
def pool():
    return build_pool(7)


def _cfg(name, steps=3):
    return RunConfig(run_id=name, condition=name, max_steps=steps, benchmark_id="pool-7", benchmark_sha256="x")


def test_record_then_replay_is_identical(pool, tmp_path):
    cassette = tmp_path / "cassette.jsonl"
    rec_log = run_benchmark(RecordingClient(oracle_client(pool), cassette), pool, _cfg("rec"), tmp_path / "a.jsonl")
    replay = ReplayClient(cassette)
    rep_log = run_benchmark(replay, pool, _cfg("rec"), tmp_path / "b.jsonl")
    assert replay.unused() == 0
    (ma, ra), (mb, rb) = read_log(rec_log), read_log(rep_log)
    assert strip_timing(ra) == strip_timing(rb)
    assert strip_timing(ma) == strip_timing(mb)
    sa, sb = score_log(pool, ra), score_log(pool, rb)
    assert sa == sb
    assert summarize(sa)["r2_correct"] == 1.0


def test_replay_refuses_unseen_request(pool, tmp_path):
    cassette = tmp_path / "c.jsonl"
    run_benchmark(RecordingClient(oracle_client(pool[:3]), cassette), pool[:3], _cfg("r"), tmp_path / "a.jsonl")
    changed = [dict(pool[0], prompt=pool[0]["prompt"] + " Thanks!")]
    with pytest.raises(ReplayMiss):
        run_benchmark(ReplayClient(cassette), changed, _cfg("r"), tmp_path / "b.jsonl")


def test_log_keeps_raw_generation_and_full_observations(pool, tmp_path):
    task = next(t for t in pool if t["family"] == "long_wordcount")
    _, recs = read_log(run_benchmark(oracle_client([task]), [task], _cfg("x"), tmp_path / "l.jsonl"))
    step = recs[0]["steps"][0]
    assert "<tool_call>" in step["raw_text"]
    assert step["parse"]["parse_path"] == "closed"
    out = step["tool_outcomes"][0]
    assert out["status"] == "OK" and out["observation"] == str(task["answer"]["value"])


def test_budget_exhaustion_and_manifest(tmp_path, pool):
    looping = ScriptedClient(lambda m: '<tool_call>{"name": "calculator", "arguments": {"expression": "1+1"}}'
                                       '</tool_call>')
    man, recs = read_log(run_benchmark(looping, pool[:1], _cfg("loop", steps=3), tmp_path / "l.jsonl"))
    assert recs[0]["hit_max_steps"] and recs[0]["final_answer"] == TIMEOUT_MESSAGE and recs[0]["n_steps"] == 3
    for k in ("parser_version", "env_data_sha256", "benchmark_sha256", "system_prompt_sha256",
              "tool_schemas_sha256", "max_steps"):
        assert man[k] is not None
    assert score_log(pool[:1], recs)[0]["failure_mode"] == "budget_exhausted"


def test_legacy_tasks_run_and_score_with_frozen_harness(tmp_path):
    tasks = legacy_tasks()
    assert len(tasks) == 23
    answer = ScriptedClient(lambda m: "Au")
    _, recs = read_log(run_benchmark(answer, tasks, _cfg("legacy"), tmp_path / "l.jsonl"))
    scored = {s["task_id"]: s for s in score_legacy(recs)}
    assert scored["no_tool_needed_1"]["r0"] is True  # 'au' substring, no tools needed
    assert scored["no_tool_needed_2"]["r0"] is True  # no positive check (documented weakness)
    assert scored["calc_basic_1"]["r0"] is False


def test_validation_error_is_classified_in_scores(pool, tmp_path):
    task = next(t for t in pool if t["family"] == "big_arith")
    bad = ScriptedClient(lambda m: ('<tool_call>{"name": "calculator", "arguments": {"expr": "1"}}</tool_call>'
                                    if not any(x["role"] == "tool" for x in m) else "I am not sure."))
    _, recs = read_log(run_benchmark(bad, [task], _cfg("v"), tmp_path / "l.jsonl"))
    s = score_log([task], recs)[0]
    assert s["n_validation_errors"] == 1 and s["failure_mode"] == "validation_error"
    assert json.loads(json.dumps(s))  # serialisable


def test_r0_rule_uses_legacy_error_definition(pool, tmp_path):
    """'Invalid characters' is a v2 TOOL_ERROR but not a legacy error, so a
    comma-formatted retry must not fail R0-rule."""
    task = next(t for t in pool if t["family"] == "big_arith")
    expr = task["oracle"]["steps"][0][0]["arguments"]["expression"]
    a = expr.split(" * ")[0]
    seq = iter([
        '<tool_call>{"name": "calculator", "arguments": {"expression": "%s,0 * 1"}}</tool_call>' % a,
        '<tool_call>{"name": "calculator", "arguments": {"expression": "%s"}}</tool_call>' % expr,
    ])

    def policy(m):
        obs = [x["content"] for x in m if x["role"] == "tool"]
        return next(seq) if len(obs) < 2 else f"The result is {obs[-1]}."

    _, recs = read_log(run_benchmark(ScriptedClient(policy), [task], _cfg("c", steps=6), tmp_path / "l.jsonl"))
    s = score_log([task], recs)[0]
    assert s["n_tool_errors"] == 1 and s["legacy_error"] is False
    assert s["correct"] and s["r0_rule"]


def test_score_log_rejects_duplicates_and_unknown_ids(pool):
    rec = {"task_id": pool[0]["task_id"], "steps": [], "final_answer": "", "hit_max_steps": False, "n_steps": 1}
    with pytest.raises(ValueError):
        score_log(pool[:1], [rec, rec])
    with pytest.raises(ValueError):
        score_log(pool[:1], [rec, dict(rec, task_id="nope")])


def test_recording_refuses_existing_cassette(tmp_path):
    c = tmp_path / "c.jsonl"
    c.write_text("")
    with pytest.raises(FileExistsError):
        RecordingClient(ScriptedClient(lambda m: ""), c)
