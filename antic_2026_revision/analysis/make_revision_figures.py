"""
make_revision_figures.py -- figures for the revision, drawn only from result files.

  fig_r1_repeated_counts.pdf  pass counts per run (dots) for each new condition,
                              with the historical single-run count as a hollow marker
                              (historical values read from results/*.json, not typed in)
  fig_r2_task_frequency.pdf   per-task pass frequency across runs (rows = tasks that
                              are not 100% in every condition), one column per condition
Usage: python make_revision_figures.py <tables/<prefix>_summary.json> <tables/<prefix>_per_task_freq.csv>
"""

from __future__ import annotations

import csv
import json
import os
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
FIG = os.path.join(HERE, "..", "figures")
HIST = {"Base_rerun": "eval_results_base.json", "V1_rerun": "eval_results_v1.json",
        "E4_client_matched": "eval_results_e4.json", "V2_rerun": "eval_results_v2.json"}
ORDER = ["Base_rerun", "V1_rerun", "E4_client_matched", "V2_rerun"]


def main():
    summ = json.load(open(sys.argv[1]))
    freq_rows = list(csv.DictReader(open(sys.argv[2])))
    os.makedirs(FIG, exist_ok=True)
    conds = [c for c in ORDER if c in summ["conditions"]] + \
        [c for c in summ["conditions"] if c not in ORDER]

    fig, ax = plt.subplots(figsize=(5.2, 2.6))
    for i, c in enumerate(conds):
        counts = summ["conditions"][c]["pass_counts"]
        n = summ["conditions"][c]["n_tasks"]
        xs = [i + (j - (len(counts) - 1) / 2) * 0.06 for j in range(len(counts))]
        ax.scatter(xs, counts, s=18, color="#1f4e79", zorder=3, label="new runs" if i == 0 else None)
        if c in HIST:
            h = json.load(open(os.path.join(REPO, "results", HIST[c]), encoding="utf-8"))
            hk = sum(r["success"] for r in h["results"])
            lab = "historical single run" + (" (E4: different stack)" if c == "E4_client_matched" else "")
            ax.scatter([i + 0.3], [hk], s=30, facecolors="none", edgecolors="#c55a11", zorder=3,
                       label="historical single run" if i == 0 else None)
    ax.set_xticks(range(len(conds)))
    ax.set_xticklabels([c.replace("_", "\n", 1) for c in conds], fontsize=7)
    ax.set_ylabel(f"tasks passed (of {n})", fontsize=8)
    ax.set_ylim(max(0, min(min(summ["conditions"][c]["pass_counts"]) for c in conds) - 3), n + 0.5)
    ax.grid(axis="y", linewidth=0.3)
    ax.legend(fontsize=6.5, loc="lower right", frameon=False)
    fig.tight_layout()
    fig.savefig(os.path.join(FIG, "fig_r1_repeated_counts.pdf"))
    fig.savefig(os.path.join(FIG, "fig_r1_repeated_counts.png"), dpi=200)

    cols = [c for c in conds if c in freq_rows[0]]
    rows = [r for r in freq_rows if any(float(r[c]) < 1.0 for c in cols)]
    if rows:
        fig, ax = plt.subplots(figsize=(1.2 + 1.0 * len(cols), 0.28 * len(rows) + 0.9))
        data = [[float(r[c]) for c in cols] for r in rows]
        im = ax.imshow(data, cmap="Greys", vmin=0, vmax=1, aspect="auto")
        for y, r in enumerate(data):
            for x, v in enumerate(r):
                ax.text(x, y, f"{v:.2f}".rstrip("0").rstrip(".") if v not in (0, 1) else str(int(v)),
                        ha="center", va="center", fontsize=6.5, color="white" if v > 0.5 else "black")
        ax.set_xticks(range(len(cols)))
        ax.set_xticklabels([c.replace("_", "\n", 1) for c in cols], fontsize=6.5)
        ax.set_yticks(range(len(rows)))
        ax.set_yticklabels([r["task_id"] for r in rows], fontsize=6.5)
        ax.set_title("pass frequency across runs", fontsize=8)
        fig.colorbar(im, ax=ax, fraction=0.04)
        fig.tight_layout()
        fig.savefig(os.path.join(FIG, "fig_r2_task_frequency.pdf"))
        fig.savefig(os.path.join(FIG, "fig_r2_task_frequency.png"), dpi=200)
    print("figures written to", os.path.abspath(FIG))


if __name__ == "__main__":
    main()
