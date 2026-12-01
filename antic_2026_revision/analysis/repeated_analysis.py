"""
repeated_analysis.py -- analysis of repeated runs (ANTIC 2026 revision, Exp. A/B/D).

Input: an experiment directory  <exp>/<condition>/r<k>/results.json  written by
hpc/run_condition.py. Only runs with valid=true (zero fixture misses) are used;
invalid attempts are counted and listed.

Per condition: pass count per run, mean/min/max, per-task pass frequency,
pass^k (task passes in all k runs) and pass@k (in at least one), tasks whose
outcome varies across runs, and the fraction of model turns whose raw output is
byte-identical across runs (from raw_generations.jsonl).
Pairs: exact McNemar on per-task majority outcomes (ties -> fail, counted),
and an exact two-sided sign test on per-task pass rates. Task is the unit;
runs are never treated as extra tasks. Also reports answer-verified (legacy23-av1)
counts for every run.

Usage: python repeated_analysis.py <exp_dir> [--pairs A:B,C:D] [--out-prefix name]
"""

from __future__ import annotations

import argparse
import csv
import glob
import hashlib
import json
import math
import os
import sys
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from historical_verify import binom_two_sided_exact_mcnemar, wilson  # noqa: E402
from score_answer_verified import score_run  # noqa: E402


def sign_test(pos, neg):
    return binom_two_sided_exact_mcnemar(pos, neg)


def load(exp):
    runs = defaultdict(dict)
    invalid = []
    for p in sorted(glob.glob(os.path.join(exp, "*", "r*", "results.json"))):
        if ".attempt_" in p:  # quarantined / superseded attempts are never analysed
            continue
        d = json.load(open(p, encoding="utf-8"))
        if not d.get("valid"):
            invalid.append(p)
            continue
        runs[d["condition"]][d["run_id"]] = d
    return runs, invalid


def raw_identity(exp, cond):
    """Fraction of (task, turn) positions whose raw generation is identical across all runs."""
    by_pos = defaultdict(list)
    for p in sorted(glob.glob(os.path.join(exp, cond, "r*", "raw_generations.jsonl"))):
        if ".attempt_" in p:
            continue
        seq = [json.loads(l) for l in open(p, encoding="utf-8")]
        # requests are sequential: key each by its index in the run
        for i, rec in enumerate(seq):
            by_pos[i].append(hashlib.sha256(rec["raw_text"].encode()).hexdigest())
    if not by_pos:
        return None
    n_runs = max(len(v) for v in by_pos.values())
    full = [v for v in by_pos.values() if len(v) == n_runs]
    same = sum(1 for v in full if len(set(v)) == 1)
    return {"positions_compared": len(full), "identical_across_runs": same, "runs": n_runs}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("exp")
    ap.add_argument("--pairs", default="")
    ap.add_argument("--out-prefix", default="repeated")
    args = ap.parse_args()
    runs, invalid = load(args.exp)
    out_tables = os.path.join(HERE, "..", "tables")
    summary = {"exp": os.path.abspath(args.exp), "invalid_attempts_excluded": invalid, "conditions": {}, "pairs": {}}
    task_ids = None
    per_task = {}
    for cond, rr in sorted(runs.items()):
        ids = [r["task_id"] for r in next(iter(rr.values()))["results"]]
        task_ids = task_ids or ids
        k = len(rr)
        mat = {t: [] for t in ids}
        counts, av = [], []
        for rid in sorted(rr, key=lambda s: int(s[1:])):
            d = rr[rid]
            for r in d["results"]:
                mat[r["task_id"]].append(bool(r["success"]))
            counts.append(d["passed"])
            if d.get("task_set", "legacy23") == "legacy23":
                s = score_run(d["results"], historical=False)
                av.append(f"{s['av1_passed']}/{s['av1_denominator']}")
        freq = {t: sum(v) / len(v) for t, v in mat.items()}
        per_task[cond] = {"freq": freq, "majority": {t: (sum(v) * 2 > len(v)) for t, v in mat.items()},
                          "ties": [t for t, v in mat.items() if sum(v) * 2 == len(v)]}
        summary["conditions"][cond] = {
            "runs": k, "run_ids": sorted(rr, key=lambda s: int(s[1:])), "pass_counts": counts,
            "mean": round(sum(counts) / k, 3), "min": min(counts), "max": max(counts),
            "n_tasks": len(ids),
            "pass_hat_k_all_runs": sum(all(v) for v in mat.values()),
            "pass_at_k_any_run": sum(any(v) for v in mat.values()),
            "tasks_varying_across_runs": sorted(t for t, v in mat.items() if 0 < sum(v) < len(v)),
            "majority_pass": sum(per_task[cond]["majority"].values()),
            "majority_wilson95": [round(x, 4) for x in wilson(sum(per_task[cond]["majority"].values()), len(ids))],
            "answer_verified_av1_per_run": av,
            "raw_output_identity": raw_identity(args.exp, cond),
        }
    pairs = [tuple(p.split(":")) for p in args.pairs.split(",") if p] or \
        [(a, b) for i, a in enumerate(sorted(runs)) for b in sorted(runs)[i + 1:]]
    for a, b in pairs:
        if a not in per_task or b not in per_task:
            continue
        ma, mb = per_task[a]["majority"], per_task[b]["majority"]
        gained = [t for t in task_ids if not ma[t] and mb[t]]
        lost = [t for t in task_ids if ma[t] and not mb[t]]
        fa, fb = per_task[a]["freq"], per_task[b]["freq"]
        pos = [t for t in task_ids if fb[t] > fa[t]]
        neg = [t for t in task_ids if fb[t] < fa[t]]
        summary["pairs"][f"{a}->{b}"] = {
            "majority_gained": gained, "majority_lost": lost,
            "mcnemar_exact_p_majority": binom_two_sided_exact_mcnemar(len(gained), len(lost)),
            "ties_in_majority": {a: per_task[a]["ties"], b: per_task[b]["ties"]},
            "rate_higher_in_b": pos, "rate_lower_in_b": neg,
            "sign_test_p_rates": sign_test(len(pos), len(neg)),
            "mean_rate_difference_b_minus_a": round(sum(fb[t] - fa[t] for t in task_ids) / len(task_ids), 4),
        }
    os.makedirs(out_tables, exist_ok=True)
    json.dump(summary, open(os.path.join(out_tables, f"{args.out_prefix}_summary.json"), "w"), indent=2)
    with open(os.path.join(out_tables, f"{args.out_prefix}_per_task_freq.csv"), "w", newline="") as fh:
        w = csv.writer(fh)
        conds = sorted(per_task)
        w.writerow(["task_id"] + conds)
        for t in task_ids or []:
            w.writerow([t] + [round(per_task[c]["freq"][t], 3) for c in conds])
    for c, s in summary["conditions"].items():
        print(f"{c:>20}: runs={s['runs']} counts={s['pass_counts']} mean={s['mean']} "
              f"pass^k={s['pass_hat_k_all_runs']} varying={s['tasks_varying_across_runs']} av1={s['answer_verified_av1_per_run']} "
              f"raw_identity={s['raw_output_identity']}")
    for p, s in summary["pairs"].items():
        print(f"{p:>40}: +{len(s['majority_gained'])}/-{len(s['majority_lost'])} p={s['mcnemar_exact_p_majority']:.4g} "
              f"sign p={s['sign_test_p_rates']:.4g} gained={s['majority_gained']} lost={s['majority_lost']}")
    if invalid:
        print("INVALID attempts excluded:", len(invalid))


if __name__ == "__main__":
    main()
