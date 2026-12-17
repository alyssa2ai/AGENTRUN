"""scorer_v2 — versioned scorer for benchmark v2 run logs.

The original scorer (eval/harness.py) is untouched and remains the R0 scorer
for the legacy 23 tasks. scorer_v2 reports, per task:

  correct (R2)       programmatic answer correctness against ground truth
  called_expected    every conventionally expected tool was attempted
  r0_rule            the original pass rule applied to a v2 task: expected
                     tools attempted, tool-error rule, no budget exhaustion,
                     and a correct answer. The tool-error rule uses the
                     legacy definition (observation starts with "ERROR", as in
                     ft_agent.py), not the v2 outcome classes, which are
                     reported separately.
  call accounting    OK / VALIDATION_ERROR / TOOL_ERROR counts, extra tools,
                     any call on tool-unnecessary or tool-optional tasks
  arg_correct        expected tools called at least once with correct
                     arguments (None when the task defines no argument check)
  failure_mode       one label from a fixed taxonomy (protocol §5.5)
"""

from __future__ import annotations

from collections import defaultdict

from agentrun_v2.checkers import check, is_pattern_graded
from agentrun_v2.env.toolenv import OK, TOOL_ERROR, VALIDATION_ERROR, normalize
from tools import calculator, word_count

SCORER_VERSION = "scorer_v2.0"

FAILURE_MODES = (
    "none",  # correct
    "budget_exhausted",
    "validation_error",  # a malformed call, answer wrong
    "skipped_necessary_tool",  # necessary tool never attempted, answer wrong
    "wrong_after_tool_use",  # tools ran, answer still wrong (grounding / reasoning)
    "wrong_without_tools",  # no tools attempted on an optional / unnecessary task, answer wrong
    "missed_expected_error",  # expected a tool error that never happened, answer wrong
)


def _all_outcomes(rec: dict) -> list[dict]:
    return [o for s in rec["steps"] for o in s["tool_outcomes"]]


def _arg_ok(check_spec: dict, outcome: dict) -> bool:
    args = outcome.get("arguments")
    if not isinstance(args, dict):
        return False
    kind = check_spec["kind"]
    try:
        if kind == "evaluates_to":
            got = float(calculator(str(args.get("expression", ""))))
            return abs(got - float(check_spec["value"])) <= float(check_spec.get("abs_tol", 0.01))
        if kind == "word_count_is":
            return int(word_count(str(args.get("text", "")))) == int(check_spec["value"])
        if kind == "contains":
            return normalize(check_spec["value"]) in normalize(str(args.get(check_spec["field"], "")))
        if kind == "equals_norm":
            v = normalize(str(args.get(check_spec["field"], ""))).split(",")[0].strip()
            return v == normalize(check_spec["value"])
    except Exception:
        return False
    raise ValueError(f"unknown arg check kind {kind}")


def score_record(task: dict, rec: dict) -> dict:
    outs = _all_outcomes(rec)
    attempted = {o["tool_name"] for o in outs}
    status_count = defaultdict(int)
    for o in outs:
        status_count[o["status"]] += 1
    expected = set(task["expected_tools"])
    necessary = set(task.get("necessary_tools", []))
    answer = rec["final_answer"] or ""
    exhausted = bool(rec["hit_max_steps"])

    correct, why = (False, "budget exhausted") if exhausted else check(task["answer"], answer, task["prompt"])
    called_expected = expected <= attempted
    legacy_error = any(str(o["observation"]).startswith("ERROR") for o in outs)
    error_rule_ok = legacy_error if task.get("expect_tool_error") else not legacy_error
    r0_rule = called_expected and error_rule_ok and not exhausted and correct

    arg_correct = None
    if task.get("arg_checks"):
        arg_correct = all(
            any(o["tool_name"] == c["tool"] and o["status"] != VALIDATION_ERROR and _arg_ok(c, o) for o in outs)
            for c in task["arg_checks"])

    if correct:
        mode = "none"
    elif exhausted:
        mode = "budget_exhausted"
    elif necessary - attempted:
        mode = "skipped_necessary_tool"
    elif status_count[VALIDATION_ERROR]:
        mode = "validation_error"
    elif task.get("expect_tool_error") and not legacy_error and outs:
        mode = "missed_expected_error"
    elif outs:
        mode = "wrong_after_tool_use"
    else:
        mode = "wrong_without_tools"

    return {
        "task_id": task["task_id"], "necessity": task["necessity"], "family": task["family"],
        "fi_family": task.get("fi_family", False), "correct": correct, "correct_reason": why,
        "pattern_graded": is_pattern_graded(task["answer"]), "called_expected": called_expected,
        "r0_rule": r0_rule, "exhausted": exhausted, "n_steps": rec["n_steps"], "n_calls": len(outs),
        "n_ok": status_count[OK], "n_validation_errors": status_count[VALIDATION_ERROR],
        "n_tool_errors": status_count[TOOL_ERROR], "legacy_error": legacy_error, "any_call": bool(outs),
        "extra_tools": sorted(attempted - expected), "arg_correct": arg_correct, "failure_mode": mode,
    }


def score_log(tasks: list[dict], records: list[dict]) -> list[dict]:
    by_id = {t["task_id"]: t for t in tasks}
    ids = [r["task_id"] for r in records]
    if len(set(ids)) != len(ids):
        raise ValueError("log contains duplicate task records")
    unknown = set(ids) - set(by_id)
    if unknown:
        raise ValueError(f"log contains {len(unknown)} task(s) not in the task file, e.g. {sorted(unknown)[:3]}")
    missing = set(by_id) - set(ids)
    if missing:
        raise ValueError(f"log is missing {len(missing)} task(s), e.g. {sorted(missing)[:3]}")
    return [score_record(by_id[r["task_id"]], r) for r in records]


def summarize(scores: list[dict]) -> dict:
    def rate(rows, key):
        return (sum(bool(r[key]) for r in rows) / len(rows)) if rows else None

    out = {"scorer_version": SCORER_VERSION, "n": len(scores), "r2_correct": rate(scores, "correct"),
           "r0_rule": rate(scores, "r0_rule"), "called_expected": rate(scores, "called_expected"),
           "exhausted": rate(scores, "exhausted"), "by_necessity": {}, "two_by_two": {}, "failure_modes": {}}
    for nec in ("necessary", "optional", "unnecessary"):
        rows = [s for s in scores if s["necessity"] == nec]
        out["by_necessity"][nec] = {"n": len(rows), "r2_correct": rate(rows, "correct"),
                                    "r0_rule": rate(rows, "r0_rule"), "any_call": rate(rows, "any_call")}
    for c in (True, False):
        for t in (True, False):
            out["two_by_two"][f"correct={c}|called_expected={t}"] = sum(
                s["correct"] == c and s["called_expected"] == t for s in scores)
    for m in FAILURE_MODES:
        out["failure_modes"][m] = sum(s["failure_mode"] == m for s in scores)
    return out
