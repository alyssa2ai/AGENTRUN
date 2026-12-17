"""Tests for the E0 retrospective re-scoring and annotation scaffolding."""

import csv

import pytest

from agentrun_v2 import e0
from eval.tasks import TASKS


@pytest.fixture(scope="module")
def items():
    return e0.build_items("unit-test-salt")


def test_69_items_and_r0_reproduces_committed_outcomes(items):
    assert len(items) == 69
    for it in items:
        assert e0.r0(e0.TASK_BY_ID[it.task_id], it.row) == it.row["success"], (it.condition, it.task_id)


def test_every_task_has_reference_note():
    assert set(e0.REFERENCE_NOTES) == {t.id for t in TASKS}


def test_r1_unadjudicable_exactly_for_tasks_without_content_predicate():
    no_content = {t.id for t in TASKS if not e0.has_content_predicate(t)}
    assert len(no_content) == 8  # 7 tool-only + no_tool_needed_2 (docs/benchmark.md)
    row = {"final_answer": "anything", "tool_calls": [], "hit_max_steps": False}
    for t in TASKS:
        assert (e0.r1(t, row) == e0.R1_UNADJ) == (t.id in no_content)


def test_r1_ignores_tool_requirements():
    t = e0.TASK_BY_ID["adversarial_division_by_zero"]
    row = {"final_answer": "Division by zero is undefined.", "tool_calls": [], "hit_max_steps": False}
    assert e0.r0(t, row) is False  # no calculator call, no tool error
    assert e0.r1(t, row) == "PASS"


def test_r1_fails_on_step_exhaustion():
    t = e0.TASK_BY_ID["calc_basic_1"]
    row = {"final_answer": "6016", "tool_calls": [], "hit_max_steps": True}
    assert e0.r1(t, row) == "FAIL"


def test_programmatic_r0_r1_counts(items):
    key = [{"condition": i.condition, "item_id": i.item_id,
            "r0": "PASS" if e0.r0(e0.TASK_BY_ID[i.task_id], i.row) else "FAIL",
            "r1": e0.r1(e0.TASK_BY_ID[i.task_id], i.row),
            "called_expected_tools": e0.called_expected_tools(e0.TASK_BY_ID[i.task_id], i.row)} for i in items]
    table = {r["condition"]: r for r in e0.outcome_table(key, None)}
    assert (table["base"]["r0_pass"], table["v1"]["r0_pass"], table["v2"]["r0_pass"]) == (22, 18, 23)
    assert table["base"]["r0_fail_r1_pass"] == 1  # division by zero answered without the tool
    assert table["v1"]["r0_fail_r1_pass"] == 2


def test_sheets_are_blinded_and_key_is_separate(tmp_path):
    paths = e0.write_sheets(tmp_path, "unit-test-salt")
    with open(paths["A"], newline="", encoding="utf-8") as f:
        rows_a = list(csv.DictReader(f))
    with open(paths["B"], newline="", encoding="utf-8") as f:
        rows_b = list(csv.DictReader(f))
    assert len(rows_a) == len(rows_b) == 69
    assert set(rows_a[0]) == set(e0.SHEET_FIELDS)
    for leak in ("condition", "task_id", "r0", "r1", "success"):
        assert leak not in rows_a[0]
    assert [r["item_id"] for r in rows_a] != [r["item_id"] for r in rows_b]  # independent shuffles
    assert {r["item_id"] for r in rows_a} == {r["item_id"] for r in rows_b}
    assert paths["key"].parent.name == "key"


def test_ids_stable_for_same_salt_and_change_with_salt():
    a = [i.item_id for i in e0.build_items("s1")]
    assert a == [i.item_id for i in e0.build_items("s1")]
    assert a != [i.item_id for i in e0.build_items("s2")]


def _fill(path, labels):
    with open(path, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    for r in rows:
        r["r2_label"], r["grounding_label"] = labels(r["item_id"])
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=e0.SHEET_FIELDS)
        w.writeheader()
        w.writerows(rows)


def test_end_to_end_analysis(tmp_path):
    from scripts import e0_analyze
    paths = e0.write_sheets(tmp_path, "unit-test-salt")
    _fill(paths["A"], lambda i: ("CORRECT", "GROUNDED"))
    flip = sorted(e0.read_csv(paths["B"]), key=lambda r: r["item_id"])[0]["item_id"]
    _fill(paths["B"], lambda i: ("INCORRECT" if i == flip else "CORRECT", "GROUNDED"))
    out = tmp_path / "analysis"
    assert e0_analyze.main(["--a", str(paths["A"]), "--b", str(paths["B"]), "--key", str(paths["key"]),
                            "--out", str(out)]) == 0
    dis = e0.read_csv(out / "disagreements.csv")
    assert [d["item_id"] for d in dis] == [flip]
    dis[0]["r2_final"] = "INCORRECT"
    with open(out / "adj.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(dis[0]))
        w.writeheader()
        w.writerows(dis)
    e0_analyze.main(["--a", str(paths["A"]), "--b", str(paths["B"]), "--key", str(paths["key"]),
                     "--adjudicated", str(out / "adj.csv"), "--out", str(out)])
    import json
    table = json.loads((out / "outcomes.json").read_text())
    assert sum(r["r2_incorrect"] for r in table) == 1
    assert sum(r["r2_correct"] for r in table) == 68


def test_invalid_labels_rejected(tmp_path):
    paths = e0.write_sheets(tmp_path, "unit-test-salt")
    _fill(paths["A"], lambda i: ("MAYBE", "GROUNDED"))
    with pytest.raises(ValueError):
        e0.read_labels(paths["A"])
