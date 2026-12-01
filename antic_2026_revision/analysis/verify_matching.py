"""
verify_matching.py -- check, from the run manifests, which components are and
are not matched between two conditions (default V1_rerun vs E4_client_matched).
Writes ../tables/matching_<a>_vs_<b>.json and prints a table.
"""

from __future__ import annotations

import glob
import json
import os
import sys

FIELDS_SERVER = ["base_model", "base_model_resolved", "adapter_sha256", "parser", "parser_source_file_sha256",
                 "parser_extracted_source_sha256", "torch", "cuda", "transformers", "peft", "bitsandbytes",
                 "gpu", "generate_kwargs", "model_generation_config", "python"]
FIELDS_CLIENT = ["client_sha256", "harness_sha256", "mcp_server_sha256", "tools_sha256", "tools_schema_sha256",
                 "task_file_sha256", "max_steps", "pace_delay_seconds", "fixture_mode"]


def collect(exp, cond):
    vals = {}
    for rdir in sorted(glob.glob(os.path.join(exp, cond, "r*"))):
        if ".attempt_" in rdir:
            continue
        s = json.load(open(os.path.join(rdir, "server_manifest.json"), encoding="utf-8"))
        c = json.load(open(os.path.join(rdir, "results.json"), encoding="utf-8"))
        for f in FIELDS_SERVER:
            vals.setdefault(f, set()).add(json.dumps(s.get(f), sort_keys=True, default=str))
        for f in FIELDS_CLIENT:
            vals.setdefault(f, set()).add(json.dumps(c.get(f), sort_keys=True))
        vals.setdefault("date_utc", set()).add(c["started_utc"][:10])
    return vals


def fixture_consistency(exp, conds):
    """Same request key -> same fixture id/response across all runs of the given conditions."""
    seen, conflicts, n = {}, 0, 0
    for c in conds:
        for p in glob.glob(os.path.join(exp, c, "r*", "fixture_hits.jsonl")):
            if ".attempt_" in p:
                continue
            for line in open(p, encoding="utf-8"):
                e = json.loads(line)
                k = json.dumps(e["key"], sort_keys=True)
                n += 1
                if k in seen and seen[k] != e["fixture_id"]:
                    conflicts += 1
                seen[k] = e["fixture_id"]
    return {"fixture_lookups": n, "distinct_requests": len(seen), "conflicts": conflicts}


def main():
    exp = sys.argv[1]
    a = sys.argv[2] if len(sys.argv) > 2 else "V1_rerun"
    b = sys.argv[3] if len(sys.argv) > 3 else "E4_client_matched"
    va, vb = collect(exp, a), collect(exp, b)
    rows = {}
    for f in sorted(set(va) | set(vb)):
        A, B = va.get(f, set()), vb.get(f, set())
        rows[f] = {"matched": A == B and len(A) == 1, "a": sorted(A), "b": sorted(B)}
    rep = {"a": a, "b": b, "components": rows, "fixtures": fixture_consistency(exp, [a, b])}
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tables", f"matching_{a}_vs_{b}.json")
    json.dump(rep, open(out, "w"), indent=2)
    for f, r in rows.items():
        flag = "MATCHED " if r["matched"] else "DIFFERS "
        print(f"{flag} {f:34} " + ("" if r["matched"] else f"{a}={[x[:60] for x in r['a']]} {b}={[x[:60] for x in r['b']]}"))
    print("fixtures:", rep["fixtures"])


if __name__ == "__main__":
    main()
