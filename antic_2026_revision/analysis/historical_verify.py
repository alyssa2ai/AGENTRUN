"""
historical_verify.py -- recompute every historical number from the committed
per-task records (ANTIC 2026 revision). Read-only on results/.

Outputs (written to ../tables and ../reports):
  hist_counts.csv, hist_transitions.csv, hist_stats.json,
  tool_usage_census.csv (which tasks require / actually call web_search etc.),
  predicate_audit.csv, per_turn_reconstruction.csv, search_flip_audit.md
"""

from __future__ import annotations

import csv
import itertools
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
REV = os.path.abspath(os.path.join(HERE, ".."))
sys.path.insert(0, os.path.join(REV, "stack_f9e6c60"))
from eval.tasks import TASKS  # noqa: E402

COND_FILES = {"Base": "eval_results_base.json", "V1": "eval_results_v1.json",
              "E4": "eval_results_e4.json", "V2": "eval_results_v2.json"}
TABLES = os.path.join(REV, "tables")
REPORTS = os.path.join(REV, "reports")
os.makedirs(TABLES, exist_ok=True)
os.makedirs(REPORTS, exist_ok=True)


def binom_two_sided_exact_mcnemar(b, c):
    """Exact McNemar: two-sided binomial test of min(b,c) with n=b+c, p=0.5."""
    n = b + c
    if n == 0:
        return 1.0
    k = min(b, c)
    p = sum(math.comb(n, i) for i in range(0, k + 1)) / 2 ** n
    return min(1.0, 2 * p)


def wilson(k, n, z=1.959963984540054):
    p = k / n
    den = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / den
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return max(0.0, centre - half), min(1.0, centre + half)


def load():
    out = {}
    for c, f in COND_FILES.items():
        d = json.load(open(os.path.join(REPO, "results", f), encoding="utf-8"))
        out[c] = {r["task_id"]: r for r in d["results"]}
    return out


def main():
    data = load()
    ids = [t.id for t in TASKS]
    for c in data:
        assert set(data[c]) == set(ids), c
    stats = {"n_tasks": len(ids), "conditions": {}, "mcnemar": {}}
    with open(os.path.join(TABLES, "hist_counts.csv"), "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["condition", "passed", "n", "accuracy", "wilson_lo", "wilson_hi"])
        for c in COND_FILES:
            k = sum(data[c][i]["success"] for i in ids)
            lo, hi = wilson(k, len(ids))
            stats["conditions"][c] = {"passed": k, "wilson95": [round(lo, 4), round(hi, 4)]}
            w.writerow([c, k, len(ids), round(k / len(ids), 4), round(lo, 4), round(hi, 4)])
    pairs = [("Base", "V1"), ("V1", "E4"), ("E4", "V2"), ("V1", "V2"), ("Base", "V2"), ("Base", "E4")]
    with open(os.path.join(TABLES, "hist_transitions.csv"), "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["from", "to", "gained", "lost", "mcnemar_exact_p", "gained_tasks", "lost_tasks"])
        for a, b in pairs:
            gained = [i for i in ids if not data[a][i]["success"] and data[b][i]["success"]]
            lost = [i for i in ids if data[a][i]["success"] and not data[b][i]["success"]]
            p = binom_two_sided_exact_mcnemar(len(gained), len(lost))
            stats["mcnemar"][f"{a}->{b}"] = {"gained": len(gained), "lost": len(lost), "p": p}
            w.writerow([a, b, len(gained), len(lost), round(p, 6), ";".join(gained), ";".join(lost)])
    discriminating = [i for i in ids if len({data[c][i]["success"] for c in data}) > 1]
    stats["discriminating_tasks"] = discriminating
    stats["always_pass"] = [i for i in ids if all(data[c][i]["success"] for c in data)]

    # ---- tool census: required vs actually called, per condition ----
    tools = ["calculator", "word_count", "web_search", "get_weather"]
    with open(os.path.join(TABLES, "tool_usage_census.csv"), "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["task_id", "required_tools"] + [f"called_{c}" for c in ["Base", "V1", "V2"]])
        for t in TASKS:
            row = [t.id, ";".join(sorted(t.required_tools))]
            for c in ["Base", "V1", "V2"]:
                row.append(";".join(tc["tool_name"] for tc in (data[c][t.id]["tool_calls"] or [])))
            w.writerow(row)
    census = {}
    for tool in tools:
        req = [t.id for t in TASKS if tool in t.required_tools]
        called_any = sorted({t.id for c in ["Base", "V1", "V2"] for t in TASKS
                             if any(tc["tool_name"] == tool for tc in (data[c][t.id]["tool_calls"] or []))})
        census[tool] = {"required_by": req, "n_required": len(req),
                        "called_in_any_traced_condition": called_any}
    stats["tool_census"] = census
    e4_flips = [i for i in ids if data["V1"][i]["success"] != data["E4"][i]["success"]]
    stats["e4_flips"] = {i: {"V1": data["V1"][i]["success"], "E4": data["E4"][i]["success"],
                             "required_tools": sorted(next(t for t in TASKS if t.id == i).required_tools)}
                         for i in e4_flips}
    search_tasks = set(census["web_search"]["required_by"])
    k_flip_search = sum(1 for i in e4_flips if i in search_tasks)
    # Probability that 4 flips drawn at random from 23 tasks all fall in the search set
    # (hypergeometric), reported as a descriptive figure only.
    n_s = len(search_tasks)
    p_all_search = math.comb(n_s, len(e4_flips)) / math.comb(len(ids), len(e4_flips)) if e4_flips else None
    stats["e4_flip_search_overlap"] = {"flips": len(e4_flips), "flips_requiring_web_search": k_flip_search,
                                       "tasks_requiring_web_search": n_s,
                                       "hypergeom_P_all_flips_in_search_set_if_random": p_all_search}

    # ---- predicate audit ----
    with open(os.path.join(TABLES, "predicate_audit.csv"), "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["task_id", "category", "required_tools", "answer_contains", "answer_contains_any",
                    "numeric_check", "expect_tool_error", "strength"])
        counts = {"content": 0, "tools_only": 0, "no_check": 0}
        for t in TASKS:
            content = bool(t.answer_contains or t.answer_contains_any or t.numeric_check is not None)
            s = "content" if content else ("tools_only" if t.required_tools else "no_check")
            counts[s] += 1
            w.writerow([t.id, t.category, ";".join(sorted(t.required_tools)), ";".join(t.answer_contains),
                        ";".join(t.answer_contains_any), t.numeric_check, t.expect_tool_error, s])
    stats["predicate_strength"] = counts

    # ---- per-turn reconstruction from flat traces ----
    # ft_agent semantics: each model turn either returns >=1 tool call (all executed,
    # turn ends) or a final answer. steps_taken = index of the last turn. If
    # hit_max_steps, all steps_taken turns were call turns; otherwise the last turn
    # is the answer turn and steps_taken-1 turns were call turns. Calls of one turn
    # are contiguous in the recorded list. We enumerate every split consistent with
    # these facts and report it as UNIQUE or AMBIGUOUS. No order is inferred beyond that.
    rows = []
    for c in ["Base", "V1", "V2"]:
        for t in TASKS:
            r = data[c][t.id]
            calls = [tc["tool_name"] for tc in (r["tool_calls"] or [])]
            n_call_turns = r["steps_taken"] if r["hit_max_steps"] else r["steps_taken"] - 1
            splits = []
            if n_call_turns == 0:
                splits = [[]] if not calls else []
            elif len(calls) >= n_call_turns:
                for cuts in itertools.combinations(range(1, len(calls)), n_call_turns - 1):
                    b = (0,) + cuts + (len(calls),)
                    splits.append([calls[b[j]:b[j + 1]] for j in range(n_call_turns)])
            fmt = [" | ".join(f"T{j + 1}:" + ",".join(s) for j, s in enumerate(sp)) for sp in splits]
            rows.append({"condition": c, "task_id": t.id, "success": r["success"],
                         "steps_taken": r["steps_taken"], "hit_max_steps": r["hit_max_steps"],
                         "n_calls": len(calls), "call_turns": n_call_turns,
                         "answer_turn": None if r["hit_max_steps"] else r["steps_taken"],
                         "status": "UNIQUE" if len(splits) == 1 else ("AMBIGUOUS" if splits else "INCONSISTENT"),
                         "consistent_splits": " || ".join(fmt)})
    with open(os.path.join(TABLES, "per_turn_reconstruction.csv"), "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    stats["per_turn_status_counts"] = {s: sum(1 for r in rows if r["status"] == s)
                                       for s in ["UNIQUE", "AMBIGUOUS", "INCONSISTENT"]}

    json.dump(stats, open(os.path.join(TABLES, "hist_stats.json"), "w"), indent=2)
    print(json.dumps({k: stats[k] for k in ["conditions", "mcnemar", "predicate_strength",
                                            "e4_flip_search_overlap", "per_turn_status_counts"]}, indent=1))
    print("web_search required by:", census["web_search"]["required_by"])
    print("get_weather required by:", census["get_weather"]["required_by"])


if __name__ == "__main__":
    main()
