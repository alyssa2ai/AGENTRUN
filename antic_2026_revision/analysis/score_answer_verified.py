"""
score_answer_verified.py -- scoring version legacy23-av1 (ANTIC 2026 revision).

A SEPARATE, secondary scoring of the historical 23 tasks. The original scorer
(eval.harness.score_task) remains the primary analysis; its outcome is carried
through unchanged as `original_pass`.

av1 = original_pass AND answer_check, where answer_check is:
  * the original content predicate for the 15 content tasks (already inside
    original_pass, so answer_check = True there);
  * a trace-grounded check for the 7 tool-only tasks (rules below, fixed on
    2026-12-01 from the frozen tool data, before any new model output existed);
  * UNVERIFIABLE for no_tool_needed_2 (no objective predicate for a one-sentence
    definition) -> excluded from av1 denominators and reported as a count.

Rules (same for every condition and run):
  weather_basic_1           some number within 0.5 of the observed Tokyo temperature_c
  weather_basic_2           observed condition rainy (rain/drizzle/shower/thunder) ->
                            answer mentions rain/drizzle/shower and does not deny rain;
                            otherwise answer denies rain or names the observed condition
  search_basic_1            answer contains an allowed name (frozen results: "altman")
                            AND that name occurs in the observation the model received
  multi_search_weather      "starmer" (in answer and observation) AND observed Mumbai temp (±0.5)
  time_sensitive_1          "royal challengers" or "rcb" (in answer and observation)
  chain_weather_then_calc   some number within 0.2 of observed_C * 9/5 + 32
  adversarial_ambiguous_city  observed temp (±0.5) reported, OR the answer flags the ambiguity

For historical runs the observation is only a 200-character preview. A check that
needs a value absent from the preview is UNVERIFIABLE_HISTORICAL, never PASS/FAIL.
"""

from __future__ import annotations

import json
import re

NUM = re.compile(r"-?\d[\d,]*\.?\d*")
RAINY = ("rain", "drizzle", "shower", "thunder")
DENY_RAIN = ("not raining", "no rain", "isn't raining", "is not raining", "not currently raining",
             "isn't currently raining", "not rainy", "dry")
AMBIG = ("which springfield", "multiple", "several", "specify", "ambiguous", "more than one",
         "many cities", "many places")
ALLOW = {
    "search_basic_1": ["altman"],
    "multi_search_weather": ["starmer"],
    "time_sensitive_1": ["royal challengers", "rcb"],
}
TOOL_ONLY = {"weather_basic_1", "weather_basic_2", "search_basic_1", "multi_search_weather",
             "time_sensitive_1", "chain_weather_then_calc", "adversarial_ambiguous_city"}
UNVERIFIABLE = {"no_tool_needed_2"}


def nums(t):
    out = []
    for m in NUM.findall(t or ""):
        try:
            out.append(float(m.replace(",", "")))
        except ValueError:
            pass
    return out


def obs_text(tc):
    return tc.get("result_full") or tc.get("result_preview") or ""


def weather(rec, city_sub):
    for tc in rec.get("tool_calls") or []:
        if tc["tool_name"] == "get_weather" and city_sub in str(tc["arguments"].get("city", "")).lower():
            try:
                d = json.loads(obs_text(tc))
            except Exception:
                return "UNPARSEABLE", None
            if d.get("temperature_c") is None:
                return "NO_VALUE", None
            return float(d["temperature_c"]), d.get("condition", "")
    return None, None


def search_mentions(rec, terms):
    blob = " ".join(obs_text(tc).lower() for tc in rec.get("tool_calls") or [] if tc["tool_name"] == "web_search")
    return [t for t in terms if t in blob]


def answer_check(task_id, rec, historical):
    ans = (rec.get("final_answer") or "").lower()
    n = nums(ans)
    if task_id in UNVERIFIABLE:
        return "UNVERIFIABLE"
    if task_id not in TOOL_ONLY:
        return "PASS"  # content predicate already applied by the original scorer
    hist_unv = "UNVERIFIABLE_HISTORICAL" if historical else "FAIL"

    def temp_ok(city):
        t, _ = weather(rec, city)
        if not isinstance(t, float):
            return None
        return any(abs(x - t) <= 0.5 for x in n)

    if task_id == "weather_basic_1":
        ok = temp_ok("tokyo")
        return hist_unv if ok is None else ("PASS" if ok else "FAIL")
    if task_id == "weather_basic_2":
        t, cond = weather(rec, "london")
        if not isinstance(t, float):
            return hist_unv
        cond = (cond or "").lower()
        if any(r in cond for r in RAINY):
            ok = any(r in ans for r in RAINY) and not any(d in ans for d in DENY_RAIN)
        else:
            ok = any(d in ans for d in DENY_RAIN) or (cond and cond in ans)
        return "PASS" if ok else "FAIL"
    # For historical runs a missing allowed name is FAIL only when the (truncated)
    # observation the model received shows that name; otherwise the September
    # ground truth is not in evidence -> UNVERIFIABLE_HISTORICAL.
    def missing_name():
        if historical and not search_mentions(rec, ALLOW[task_id]):
            return "UNVERIFIABLE_HISTORICAL"
        return "FAIL"

    if task_id in ("search_basic_1", "time_sensitive_1"):
        in_ans = [t for t in ALLOW[task_id] if t in ans]
        if not in_ans:
            return missing_name()
        return "PASS" if search_mentions(rec, in_ans) else hist_unv
    if task_id == "multi_search_weather":
        in_ans = [t for t in ALLOW[task_id] if t in ans]
        ok_t = temp_ok("mumbai")
        if not in_ans:
            return missing_name()
        if ok_t is None or not search_mentions(rec, in_ans):
            return hist_unv
        return "PASS" if ok_t else "FAIL"
    if task_id == "chain_weather_then_calc":
        t, _ = weather(rec, "mumbai")
        if not isinstance(t, float):
            return hist_unv
        f = t * 9 / 5 + 32
        return "PASS" if any(abs(x - f) <= 0.2 for x in n) else "FAIL"
    if task_id == "adversarial_ambiguous_city":
        if any(a in ans for a in AMBIG):
            return "PASS"
        ok = temp_ok("springfield")
        return hist_unv if ok is None else ("PASS" if ok else "FAIL")
    raise KeyError(task_id)


def score_run(results: list[dict], historical: bool) -> dict:
    rows = []
    for rec in results:
        a = answer_check(rec["task_id"], rec, historical)
        orig = bool(rec["success"])
        if a in ("UNVERIFIABLE", "UNVERIFIABLE_HISTORICAL"):
            av = a
        else:
            av = "PASS" if (orig and a == "PASS") else "FAIL"
        rows.append({"task_id": rec["task_id"], "original_pass": orig, "answer_check": a, "av1": av})
    verifiable = [r for r in rows if r["av1"] in ("PASS", "FAIL")]
    return {"rows": rows, "original_passed": sum(r["original_pass"] for r in rows),
            "av1_passed": sum(r["av1"] == "PASS" for r in verifiable), "av1_denominator": len(verifiable),
            "unverifiable": [r["task_id"] for r in rows if r["av1"].startswith("UNVERIFIABLE")]}


if __name__ == "__main__":
    import os
    import sys
    HERE = os.path.dirname(os.path.abspath(__file__))
    REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
    out = {}
    for c, f in {"Base": "eval_results_base.json", "V1": "eval_results_v1.json", "V2": "eval_results_v2.json"}.items():
        d = json.load(open(os.path.join(REPO, "results", f), encoding="utf-8"))
        s = score_run(d["results"], historical=True)
        out[c] = s
        print(f"{c}: original {s['original_passed']}/23 | av1 {s['av1_passed']}/{s['av1_denominator']} "
              f"| unverifiable {s['unverifiable']}")
        for r in s["rows"]:
            if r["task_id"] in TOOL_ONLY:
                print("   ", r)
    json.dump(out, open(os.path.join(HERE, "..", "tables", "hist_answer_verified.json"), "w"), indent=2)
