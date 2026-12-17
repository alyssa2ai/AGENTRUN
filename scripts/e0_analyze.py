"""Analyse returned E0 annotation sheets.

Step 1 (after both sheets are returned):
    python scripts/e0_analyze.py --a A.csv --b B.csv --key key/e0_key.csv --out annotation/e0/analysis
  -> agreement.json / agreement.md (raw agreement, Cohen's kappa, Gwet's AC1,
     bootstrap 95% CIs) and disagreements.csv for adjudication.

Step 2 (after filling r2_final in disagreements.csv):
    ... same command plus --adjudicated disagreements.csv
  -> outcomes.json / outcomes.md (R0 / R1 / R2 per condition and the
     correctness x called-expected-tools 2x2).

Without --a/--b it reports the programmatic R0 vs R1 part only.
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from agentrun_v2.agreement import agreement, bootstrap_ci  # noqa: E402
from agentrun_v2.e0 import (  # noqa: E402
    GROUNDING_LABELS, R2_LABELS, disagreements, final_labels, outcome_table, read_csv, read_labels,
)


def _fmt(x):
    return "undefined" if x is None else f"{x:.3f}"


def _ci(x):
    return "n/a" if x is None else f"[{x[0]:.3f}, {x[1]:.3f}]"


def agreement_block(name, la, lb, cats):
    res = agreement(la, lb, cats)
    ci = {s: bootstrap_ci(la, lb, s, cats) for s in ("raw", "kappa", "ac1")}
    return {
        "label": name, "n": res.n, "categories": list(cats),
        "raw_agreement": res.raw_agreement, "cohen_kappa": res.cohen_kappa, "gwet_ac1": res.gwet_ac1,
        "ci95": {k: (list(v) if v else None) for k, v in ci.items()},
        "confusion": {f"{x}|{y}": c for (x, y), c in res.confusion.items()},
    }


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--a", type=Path)
    p.add_argument("--b", type=Path)
    p.add_argument("--key", type=Path, required=True)
    p.add_argument("--adjudicated", type=Path)
    p.add_argument("--out", type=Path, required=True)
    args = p.parse_args(argv)
    args.out.mkdir(parents=True, exist_ok=True)
    key = read_csv(args.key)
    r2 = None

    if args.a and args.b:
        a, b = read_labels(args.a), read_labels(args.b)
        if set(a) != set(b) or set(a) != {k["item_id"] for k in key}:
            raise SystemExit("sheets and key do not cover the same item_ids")
        ids = sorted(a)
        blocks = [
            agreement_block("r2 (3 categories)", [a[i]["r2_label"] for i in ids], [b[i]["r2_label"] for i in ids],
                            R2_LABELS),
            agreement_block("grounding (4 categories)", [a[i]["grounding_label"] for i in ids],
                            [b[i]["grounding_label"] for i in ids], GROUNDING_LABELS),
        ]
        both = [i for i in ids if a[i]["r2_label"] != "UNADJUDICABLE" and b[i]["r2_label"] != "UNADJUDICABLE"]
        if both:
            blocks.append(agreement_block("r2 binary (items both raters adjudicated)",
                                          [a[i]["r2_label"] for i in both], [b[i]["r2_label"] for i in both],
                                          ("CORRECT", "INCORRECT")))
        (args.out / "agreement.json").write_text(json.dumps(blocks, indent=2), encoding="utf-8")
        md = ["# E0 inter-annotator agreement", "",
              "| Label | n | Raw agreement | Cohen's kappa | Gwet's AC1 |", "|---|---:|---|---|---|"]
        for bl in blocks:
            md.append(f"| {bl['label']} | {bl['n']} | {_fmt(bl['raw_agreement'])} {_ci(bl['ci95']['raw'])} | "
                      f"{_fmt(bl['cohen_kappa'])} {_ci(bl['ci95']['kappa'])} | "
                      f"{_fmt(bl['gwet_ac1'])} {_ci(bl['ci95']['ac1'])} |")
        md += ["", "Brackets: 95% percentile bootstrap over items (2000 resamples, fixed seed). "
               "Kappa is reported alongside AC1 because kappa is unstable under skewed labels."]
        (args.out / "agreement.md").write_text("\n".join(md) + "\n", encoding="utf-8")
        dis = disagreements(a, b)
        with open(args.out / "disagreements.csv", "w", newline="", encoding="utf-8") as f:
            fields = list(dis[0].keys()) if dis else ["item_id", "r2_final"]
            w = csv.DictWriter(f, fieldnames=fields)
            w.writeheader()
            w.writerows(dis)
        print(f"agreement written; {len(dis)} disagreements to adjudicate")
        adj = {r["item_id"]: r for r in read_csv(args.adjudicated)} if args.adjudicated else None
        try:
            r2 = final_labels(a, b, adj)
        except ValueError as e:
            print(f"R2 not final yet: {e}")

    table = outcome_table(key, r2)
    (args.out / "outcomes.json").write_text(json.dumps(table, indent=2), encoding="utf-8")
    cols = list(table[0].keys())
    md = ["# E0 outcomes (R0 original scorer, R1 content-only, R2 adjudicated correctness)", "",
          "| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
    md += ["| " + " | ".join(str(r[c]) for c in cols) + " |" for r in table]
    md += ["", "N=1 run per condition; 23 tasks each. Descriptive only — E0 is motivation, not a result."]
    (args.out / "outcomes.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("outcomes written" + (" (with R2)" if r2 else " (R0/R1 only)"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
