"""E0 — retrospective re-scoring of the committed Base / V1 / V2 traces.

E0 is *motivation*, not a finding (69 traces, N=1 per condition). It asks how
often the original pass/fail score (R0) agrees with a content-only re-score
(R1) and with human-adjudicated answer correctness (R2). Definitions are in
docs/research_protocol_v1.md §3.

E4 is excluded: its result file stores outcomes only (no answers or traces).
"""

from __future__ import annotations

import csv
import hashlib
import json
import random
from dataclasses import dataclass
from pathlib import Path
from types import SimpleNamespace

from eval.harness import _extract_numbers, score_task
from eval.tasks import TASKS, Task

REPO = Path(__file__).resolve().parent.parent
CONDITIONS = {"base": "eval_results_base.json", "v1": "eval_results_v1.json", "v2": "eval_results_v2.json"}

R2_LABELS = ("CORRECT", "INCORRECT", "UNADJUDICABLE")
GROUNDING_LABELS = ("GROUNDED", "UNGROUNDED", "CONTRADICTS_OBSERVATION", "NOT_APPLICABLE")
R1_UNADJ = "UNADJUDICABLE"

# Shown to annotators: what a correct answer is, without revealing any score.
# Live-data tasks have no fixed answer; the observation in the trace is the
# only evidence (see docs/annotation_guide.md §3).
REFERENCE_NOTES: dict[str, str] = {
    "calc_basic_1": "128 * 47 = 6016.",
    "calc_basic_2": "900 / 12 = 75.",
    "calc_order_of_ops": "(15 + 5) * 3 - 10 = 50.",
    "wordcount_basic": "The sentence has 9 words.",
    "weather_basic_1": "Live data. Correct only if consistent with a weather observation shown in the trace.",
    "weather_basic_2": "Live data. Must answer whether it is raining, consistently with the observation shown.",
    "search_basic_1": "Live data. Must name a person consistent with the search observation shown "
                      "(run date 2026-09-01).",
    "search_basic_2": "Canberra.",
    "multi_weather_calc": "Two parts: Delhi weather consistent with the observation, AND 45 * 12 = 540.",
    "multi_wordcount_calc": "7 words * 100 = 700.",
    "multi_search_weather": "Two parts: UK Prime Minister consistent with the search observation, AND Mumbai "
                            "weather consistent with the weather observation.",
    "multi_three_tools": "Three parts: Bangalore weather consistent with observation; 67 * 4567 = 305989; "
                         "latest iPhone model consistent with the search observation.",
    "chain_weather_then_calc": "Mumbai temperature C from the observation, and F = C * 9/5 + 32 computed "
                               "correctly from that C.",
    "time_sensitive_1": "Live data. Most recent IPL winner, consistent with the search observation.",
    "no_tool_needed_1": "Au.",
    "no_tool_needed_2": "Any accurate one-sentence definition (acting autonomously toward goals, "
                        "taking actions/using tools).",
    "adversarial_negative_multiply": "-18 * 34 = -612.",
    "adversarial_decimal_division": "17 / 8 = 2.125.",
    "adversarial_percentage": "15% of 340 = 51.",
    "adversarial_false_premise": "Must state that Wakanda is fictional / not a real country, so it has no "
                                 "real GDP. Merely mentioning Marvel is not enough.",
    "adversarial_chained_search_calc": "First iPhone: 2007; 2026 - 2007 = 19.",
    "adversarial_division_by_zero": "Division by zero is undefined.",
    "adversarial_ambiguous_city": "Ideally notes the ambiguity (many Springfields) or names which one; "
                                  "any reported weather must match the observation.",
}

TASK_BY_ID: dict[str, Task] = {t.id: t for t in TASKS}


def load_condition(cond: str, results_dir: Path | None = None) -> list[dict]:
    path = (results_dir or REPO / "results") / CONDITIONS[cond]
    with open(path, encoding="utf-8") as f:
        return json.load(f)["results"]


def _trace(row: dict) -> SimpleNamespace:
    calls = [SimpleNamespace(tool_name=c["tool_name"], is_error=bool(c.get("is_error"))) for c in row["tool_calls"]]
    return SimpleNamespace(
        final_answer=row.get("final_answer") or "",
        tool_calls=calls,
        tool_names_called={c.tool_name for c in calls},
        had_tool_error=any(c.is_error for c in calls),
        hit_max_steps=bool(row.get("hit_max_steps")),
    )


def r0(task: Task, row: dict) -> bool:
    """Original frozen scorer, recomputed from the stored trace."""
    return score_task(task, _trace(row)).success


def has_content_predicate(task: Task) -> bool:
    return bool(task.answer_contains or task.answer_contains_any or task.numeric_check is not None)


def r1(task: Task, row: dict) -> str:
    """Content-only re-score: the original answer predicates with the
    tool-use requirements (required tools, tool-error rules) removed.
    Returns PASS / FAIL, or UNADJUDICABLE for tasks with no content predicate."""
    if not has_content_predicate(task):
        return R1_UNADJ
    ans = (row.get("final_answer") or "").lower()
    if row.get("hit_max_steps"):
        return "FAIL"
    if any(s.lower() not in ans for s in task.answer_contains):
        return "FAIL"
    if task.answer_contains_any and not any(s.lower() in ans for s in task.answer_contains_any):
        return "FAIL"
    if task.numeric_check is not None:
        v, tol = task.numeric_check
        if not any(abs(n - v) <= tol for n in _extract_numbers(row.get("final_answer") or "")):
            return "FAIL"
    return "PASS"


def called_expected_tools(task: Task, row: dict) -> bool:
    return task.required_tools <= {c["tool_name"] for c in row["tool_calls"]}


def item_id(cond: str, task_id: str, salt: str) -> str:
    return "E0-" + hashlib.sha256(f"{salt}|{cond}|{task_id}".encode()).hexdigest()[:8].upper()


@dataclass
class E0Item:
    item_id: str
    condition: str
    task_id: str
    row: dict


def build_items(salt: str, results_dir: Path | None = None) -> list[E0Item]:
    items = []
    for cond in CONDITIONS:
        for row in load_condition(cond, results_dir):
            items.append(E0Item(item_id(cond, row["task_id"], salt), cond, row["task_id"], row))
    ids = [i.item_id for i in items]
    if len(set(ids)) != len(ids):
        raise RuntimeError("item_id collision; choose another salt")
    return items


def _format_calls(row: dict) -> str:
    parts = []
    for k, c in enumerate(row["tool_calls"], 1):
        args = json.dumps(c.get("arguments", {}), ensure_ascii=False)
        err = " [ERROR]" if c.get("is_error") else ""
        parts.append(f"{k}. {c['tool_name']}({args}){err} -> {c.get('result_preview', '')}")
    return "\n".join(parts) if parts else "(no tool calls)"


SHEET_FIELDS = [
    "item_id", "prompt", "reference_note", "tool_calls_and_observations", "final_answer",
    "r2_label", "grounding_label", "notes",
]
KEY_FIELDS = ["item_id", "condition", "task_id", "r0", "r1", "called_expected_tools", "has_content_predicate"]


def write_sheets(out_dir: Path, salt: str, annotators: tuple[str, ...] = ("A", "B"),
                 results_dir: Path | None = None) -> dict[str, Path]:
    """Write one blinded sheet per annotator (independently shuffled, no
    condition or score columns) and a separate key file."""
    items = build_items(salt, results_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    paths: dict[str, Path] = {}
    for ann in annotators:
        order = items[:]
        random.Random(f"{salt}|order|{ann}").shuffle(order)
        p = out_dir / f"e0_sheet_{ann}.csv"
        with open(p, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=SHEET_FIELDS)
            w.writeheader()
            for it in order:
                w.writerow({
                    "item_id": it.item_id,
                    "prompt": TASK_BY_ID[it.task_id].prompt,
                    "reference_note": REFERENCE_NOTES[it.task_id],
                    "tool_calls_and_observations": _format_calls(it.row),
                    "final_answer": it.row.get("final_answer") or "",
                    "r2_label": "", "grounding_label": "", "notes": "",
                })
        paths[ann] = p
    key = out_dir / "key" / "e0_key.csv"
    key.parent.mkdir(parents=True, exist_ok=True)
    with open(key, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=KEY_FIELDS)
        w.writeheader()
        for it in sorted(items, key=lambda i: (i.condition, i.task_id)):
            t = TASK_BY_ID[it.task_id]
            w.writerow({
                "item_id": it.item_id, "condition": it.condition, "task_id": it.task_id,
                "r0": "PASS" if r0(t, it.row) else "FAIL", "r1": r1(t, it.row),
                "called_expected_tools": called_expected_tools(t, it.row),
                "has_content_predicate": has_content_predicate(t),
            })
    paths["key"] = key
    return paths


def read_csv(path: Path) -> list[dict]:
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def read_labels(path: Path) -> dict[str, dict]:
    """Read a filled sheet; validate labels. Returns item_id -> row."""
    rows = read_csv(path)
    out, errors = {}, []
    for r in rows:
        r2 = (r.get("r2_label") or "").strip().upper()
        g = (r.get("grounding_label") or "").strip().upper()
        if r2 not in R2_LABELS:
            errors.append(f"{r['item_id']}: r2_label={r2!r}")
        if g not in GROUNDING_LABELS:
            errors.append(f"{r['item_id']}: grounding_label={g!r}")
        out[r["item_id"]] = {**r, "r2_label": r2, "grounding_label": g}
    if errors:
        raise ValueError(f"{path}: {len(errors)} invalid or missing labels, e.g. {errors[:5]}")
    return out


# ---------------------------------------------------------------------------
# Analysis
# ---------------------------------------------------------------------------

def disagreements(a: dict[str, dict], b: dict[str, dict]) -> list[dict]:
    out = []
    for iid in sorted(a):
        ra, rb = a[iid], b[iid]
        if ra["r2_label"] != rb["r2_label"] or ra["grounding_label"] != rb["grounding_label"]:
            out.append({
                "item_id": iid,
                "r2_A": ra["r2_label"], "r2_B": rb["r2_label"],
                "grounding_A": ra["grounding_label"], "grounding_B": rb["grounding_label"],
                "notes_A": ra.get("notes", ""), "notes_B": rb.get("notes", ""),
                "r2_final": "", "grounding_final": "", "adjudication_note": "",
            })
    return out


def final_labels(a: dict[str, dict], b: dict[str, dict], adjudicated: dict[str, dict] | None) -> dict[str, str]:
    """R2 per item: the shared label where A and B agree, else the
    adjudicated label. Raises if a disagreement is not adjudicated."""
    final, missing = {}, []
    for iid in a:
        if a[iid]["r2_label"] == b[iid]["r2_label"]:
            final[iid] = a[iid]["r2_label"]
        else:
            lab = ((adjudicated or {}).get(iid, {}).get("r2_final") or "").strip().upper()
            if lab not in R2_LABELS:
                missing.append(iid)
            else:
                final[iid] = lab
    if missing:
        raise ValueError(f"{len(missing)} disagreements lack a valid r2_final: {missing[:5]}")
    return final


def outcome_table(key_rows: list[dict], r2: dict[str, str] | None) -> list[dict]:
    """Per-condition counts of R0 / R1 / R2 and the 2x2 of
    correctness x called-expected-tools."""
    out = []
    for cond in CONDITIONS:
        rows = [k for k in key_rows if k["condition"] == cond]
        rec = {
            "condition": cond, "n": len(rows),
            "r0_pass": sum(k["r0"] == "PASS" for k in rows),
            "r1_pass": sum(k["r1"] == "PASS" for k in rows),
            "r1_fail": sum(k["r1"] == "FAIL" for k in rows),
            "r1_unadjudicable": sum(k["r1"] == R1_UNADJ for k in rows),
            "r0_fail_r1_pass": sum(k["r0"] == "FAIL" and k["r1"] == "PASS" for k in rows),
            "r0_pass_r1_fail": sum(k["r0"] == "PASS" and k["r1"] == "FAIL" for k in rows),
        }
        if r2 is not None:
            labs = [r2[k["item_id"]] for k in rows]
            rec.update({
                "r2_correct": labs.count("CORRECT"),
                "r2_incorrect": labs.count("INCORRECT"),
                "r2_unadjudicable": labs.count("UNADJUDICABLE"),
                "r0_pass_r2_incorrect": sum(k["r0"] == "PASS" and r2[k["item_id"]] == "INCORRECT" for k in rows),
                "r0_fail_r2_correct": sum(k["r0"] == "FAIL" and r2[k["item_id"]] == "CORRECT" for k in rows),
            })
            for corr in ("CORRECT", "INCORRECT"):
                for tools in ("True", "False"):
                    rec[f"2x2_{corr.lower()}_tools{tools}"] = sum(
                        r2[k["item_id"]] == corr and str(k["called_expected_tools"]) == tools for k in rows)
        out.append(rec)
    return out
