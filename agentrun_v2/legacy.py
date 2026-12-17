"""Run and score the 23 legacy tasks inside the v2 runner.

R0 for the legacy tasks is the frozen scorer (eval/harness.score_task),
applied to a trace rebuilt from a v2 log record. is_error follows the legacy
convention (observation starts with "ERROR"), not the v2 outcome class.

Deviation from the original runs (protocol §4.3): search and weather come
from the frozen environment's legacy fixture, not from live services.
"""

from __future__ import annotations

from types import SimpleNamespace

from eval.harness import score_task
from eval.tasks import TASKS


def legacy_tasks() -> list[dict]:
    return [{"task_id": t.id, "prompt": t.prompt} for t in TASKS]


def trace_from_record(rec: dict) -> SimpleNamespace:
    calls = [SimpleNamespace(tool_name=o["tool_name"], is_error=str(o["observation"]).startswith("ERROR"))
             for s in rec["steps"] for o in s["tool_outcomes"]]
    return SimpleNamespace(final_answer=rec["final_answer"] or "", tool_calls=calls,
                           tool_names_called={c.tool_name for c in calls},
                           had_tool_error=any(c.is_error for c in calls), hit_max_steps=rec["hit_max_steps"])


def score_legacy(records: list[dict]) -> list[dict]:
    by_id = {t.id: t for t in TASKS}
    out = []
    for r in records:
        res = score_task(by_id[r["task_id"]], trace_from_record(r))
        out.append({"task_id": r["task_id"], "r0": res.success, "failure_reasons": res.failure_reasons})
    return out
