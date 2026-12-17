"""Leakage checks between benchmark v2 and the training sets (protocol §5.3).

Three tests, each against the 35 V1 trajectories, the 11 failure-informed V2
additions and the 23 legacy benchmark prompts:

  exact      identical after lower-casing and whitespace/punctuation
             normalisation (hard gate: must be zero)
  template   identical after additionally replacing every number with <N>
             and every quoted span with <Q> (reported; tasks are tagged)
  tfidf      highest cosine similarity of character 3-5-gram TF-IDF vectors
             (pairs >= 0.80 are flagged for manual review)

A sentence-embedding check is supported when a local sentence-transformers
model is available (`embed_model=`); it was not available in the build
environment, so it is listed as pending in the seal record.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from agentrun_v2.env.toolenv import normalize

REPO = Path(__file__).resolve().parents[2]
TFIDF_FLAG = 0.80
EMBED_FLAG = 0.90


def norm_exact(s: str) -> str:
    s = normalize(s)
    s = re.sub(r"[^\w\s]", " ", s)
    return " ".join(s.split())


def norm_template(s: str) -> str:
    s = re.sub(r"[\"“”'‘’][^\"“”'‘’]{3,}[\"“”'‘’]", " <Q> ", s)
    s = re.sub(r"-?\d[\d,]*(?:\.\d+)?", " <N> ", s)
    s = normalize(s)
    s = re.sub(r"[^\w\s<>]", " ", s)
    return " ".join(s.split())


def training_prompts() -> dict[str, list[str]]:
    def users(path: Path) -> list[str]:
        rows = [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()]
        return [next(m["content"] for m in r["messages"] if m["role"] == "user") for r in rows]

    v1 = users(REPO / "training" / "training_data.jsonl")
    v2 = users(REPO / "training" / "training_data_augmented.jsonl")
    if v2[:35] != v1:
        raise RuntimeError("V2 training set no longer starts with the 35 V1 trajectories")
    from eval.tasks import TASKS
    return {"train_v1_35": v1, "train_fi_11": v2[35:], "legacy_bench_23": [t.prompt for t in TASKS]}


def check(tasks: list[dict], refs: dict[str, list[str]] | None = None, embed_model: str | None = None) -> dict:
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.metrics.pairwise import cosine_similarity

    refs = refs or training_prompts()
    ref_items = [(src, p) for src, ps in refs.items() for p in ps]
    exact_idx = {norm_exact(p): (src, p) for src, p in ref_items}
    tmpl_idx = {}
    for src, p in ref_items:
        tmpl_idx.setdefault(norm_template(p), []).append((src, p))

    prompts = [t["prompt"] for t in tasks]
    vec = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), lowercase=True)
    vec.fit(prompts + [p for _, p in ref_items])
    sim = cosine_similarity(vec.transform(prompts), vec.transform([p for _, p in ref_items]))

    emb = None
    if embed_model:
        from sentence_transformers import SentenceTransformer
        m = SentenceTransformer(embed_model)
        a = m.encode(prompts, normalize_embeddings=True)
        b = m.encode([p for _, p in ref_items], normalize_embeddings=True)
        emb = a @ b.T

    per_task = []
    for i, t in enumerate(tasks):
        j = int(sim[i].argmax())
        rec = {"task_id": t["task_id"], "exact_match": exact_idx.get(norm_exact(t["prompt"])),
               "template_matches": tmpl_idx.get(norm_template(t["prompt"]), []),
               "tfidf_max": round(float(sim[i, j]), 4), "tfidf_nearest": ref_items[j]}
        if emb is not None:
            k = int(emb[i].argmax())
            rec.update({"embed_max": round(float(emb[i, k]), 4), "embed_nearest": ref_items[k]})
        per_task.append(rec)

    return {
        "n_tasks": len(tasks), "n_reference_prompts": len(ref_items),
        "exact_matches": [r["task_id"] for r in per_task if r["exact_match"]],
        "template_matches": [r["task_id"] for r in per_task if r["template_matches"]],
        "tfidf_flagged": [r["task_id"] for r in per_task if r["tfidf_max"] >= TFIDF_FLAG],
        "tfidf_max_overall": max(r["tfidf_max"] for r in per_task),
        "embedding_check": ("run with " + embed_model) if embed_model else "PENDING (no local model)",
        "embed_flagged": ([r["task_id"] for r in per_task if r.get("embed_max", 0) >= EMBED_FLAG]
                          if embed_model else None),
        "per_task": per_task,
    }
