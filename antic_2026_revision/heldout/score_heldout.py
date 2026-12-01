"""
score_heldout.py -- pre-registered scoring for heldout-v1 (ANTIC 2026 revision, Exp. E).

score = static check (eval.harness.score_task semantics, recomputed from the
saved trace) AND grounded weather check (GROUNDED in tasks_heldout.py).
Reads results.json files written by hpc/run_condition.py (which store full tool
observations). Prints and writes per-task and per-run results.
"""

from __future__ import annotations

import glob
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from tasks_heldout import GROUNDED, TASKS  # noqa: E402

NUM = re.compile(r"-?\d[\d,]*\.?\d*")


def numbers(text):
    out = []
    for m in NUM.findall(text or ""):
        try:
            out.append(float(m.replace(",", "")))
        except ValueError:
            pass
    return out


def weather_obs(rec):
    """city(lower) -> temperature_c from the frozen get_weather observations in this trace."""
    obs = {}
    for tc in rec["tool_calls"]:
        if tc["tool_name"] != "get_weather":
            continue
        try:
            d = json.loads(tc.get("result_full") or tc["result_preview"])
        except Exception:
            continue
        if "temperature_c" in d and d["temperature_c"] is not None:
            obs[str(tc["arguments"].get("city", "")).lower()] = float(d["temperature_c"])
    return obs


def lookup(obs, city):
    for k, v in obs.items():
        if city in k:
            return v
    return None


def grounded_ok(task_id, rec):
    g = GROUNDED.get(task_id)
    if g is None:
        return True, "no grounded check"
    obs = weather_obs(rec)
    temps = [lookup(obs, c) for c in g["cities"]]
    if any(t is None for t in temps):
        return False, f"no weather observation for {g['cities']} (got {sorted(obs)})"
    ans = rec["final_answer"] or ""
    nums = numbers(ans)
    if g["type"] in ("temp_reported",):
        ok = any(abs(n - temps[0]) <= 0.5 for n in nums)
        return ok, f"T={temps[0]} nums={nums}"
    if g["type"] == "difference":
        diff = abs(temps[0] - temps[1])
        ok = any(abs(n - diff) <= 0.15 for n in nums)
        return ok, f"diff={diff:.2f} nums={nums}"
    if g["type"] == "warmer_named":
        a, b = g["cities"]
        low = ans.lower()
        if temps[0] == temps[1]:
            return (a in low or b in low), "tie"
        warm, cold = (a, b) if temps[0] > temps[1] else (b, a)
        # must name the warmer city; if both named, the warmer must come first in a
        # "<warm> is warmer" style answer -- conservative: require warmer named and
        # the sentence containing 'warmer' to mention it.
        sent = [s for s in re.split(r"[.!?\n]", low) if "warm" in s]
        ok = warm in low and (not sent or any(warm in s for s in sent))
        return ok, f"{a}={temps[0]} {b}={temps[1]} warmer={warm}"
    if g["type"] == "observed":
        return True, f"observed T={temps[0]}"
    raise ValueError(g)


def static_ok(task, rec):
    called = {tc["tool_name"] for tc in rec["tool_calls"]}
    had_err = any(tc["is_error"] for tc in rec["tool_calls"])
    reasons = []
    if task.required_tools - called:
        reasons.append("missing_tools")
    if task.expect_tool_error != had_err and (task.expect_tool_error or had_err):
        reasons.append("tool_error_rule")
    if rec["hit_max_steps"]:
        reasons.append("hit_max_steps")
    low = (rec["final_answer"] or "").lower()
    if any(s.lower() not in low for s in task.answer_contains):
        reasons.append("contains")
    if task.answer_contains_any and not any(s.lower() in low for s in task.answer_contains_any):
        reasons.append("contains_any")
    if task.numeric_check is not None:
        v, tol = task.numeric_check
        if not any(abs(n - v) <= tol for n in numbers(rec["final_answer"] or "")):
            reasons.append("numeric")
    return not reasons, reasons


def score_file(path):
    d = json.load(open(path, encoding="utf-8"))
    by_id = {t.id: t for t in TASKS}
    rows = []
    for rec in d["results"]:
        t = by_id[rec["task_id"]]
        s_ok, s_reasons = static_ok(t, rec)
        g_ok, g_note = grounded_ok(t.id, rec)
        rows.append({"task_id": t.id, "category": t.category, "static_pass": s_ok,
                     "static_reasons": s_reasons, "harness_success": rec["success"],
                     "grounded_pass": g_ok, "grounded_note": g_note,
                     "heldout_pass": s_ok and g_ok})
    return {"condition": d["condition"], "run_id": d["run_id"], "valid": d["valid"],
            "n": len(rows), "passed": sum(r["heldout_pass"] for r in rows), "rows": rows}


if __name__ == "__main__":
    root = sys.argv[1]
    out = []
    for p in sorted(glob.glob(os.path.join(root, "*", "r*", "results.json"))):
        if ".attempt_" in p:
            continue
        s = score_file(p)
        if not s["valid"]:
            print(f"EXCLUDED invalid run {s['condition']} {s['run_id']}")
            continue
        out.append(s)
        print(f"{s['condition']:>20} {s['run_id']}: {s['passed']}/{s['n']} valid={s['valid']}")
    json.dump(out, open(os.path.join(root, "heldout_scores.json"), "w", encoding="utf-8"), indent=2)
