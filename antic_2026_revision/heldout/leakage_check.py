"""Leakage check for heldout-v1 against the 35 V1 trajectories, the 11 V2
additions and the 23 legacy prompts, reusing agentrun_v2/benchmark/leakage.py
(exact / template / char 3-5-gram TF-IDF, flag >= 0.80)."""
import json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, REPO)
sys.path.insert(0, HERE)
from agentrun_v2.benchmark import leakage  # noqa: E402
from tasks_heldout import TASKS  # noqa: E402
res = leakage.check([{"task_id": t.id, "prompt": t.prompt} for t in TASKS])
out = os.path.join(HERE, "leakage_report.json")
json.dump(res, open(out, "w", encoding="utf-8"), indent=2, ensure_ascii=False)
print({k: res[k] for k in ["n_tasks", "n_reference_prompts", "exact_matches", "template_matches", "tfidf_flagged", "tfidf_max_overall"]})
for r in sorted(res["per_task"], key=lambda r: -r["tfidf_max"])[:6]:
    print(r["task_id"], r["tfidf_max"], r["tfidf_nearest"])
