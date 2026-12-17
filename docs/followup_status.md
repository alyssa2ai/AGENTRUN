# Follow-up study: status and handoff

**As of 2026-10-16.** This page tracks Phases 1–3 of `docs/research_protocol_v1.md`. All of this work runs on CPU. **No model has been trained or evaluated for the follow-up study, so there are no results.**

## What exists

| Phase | Deliverable | Where | Checked by |
|---|---|---|---|
| 1 | Protocol draft: hypotheses, score definitions (R0, R0-rule, R1, R2, `UNADJUDICABLE`), tool-necessity taxonomy, neutral-data definition, analysis plan | `docs/research_protocol_v1.md` | Two adversarial review passes |
| 1 | Related-work matrix with venues verified on primary pages | `docs/related_work.md` | — |
| 1 | E0 programmatic re-score (R0 vs R1, 69 traces) | `annotation/e0/e0_programmatic_r0_r1.md` | `tests/test_e0.py`: recomputed R0 matches all 69 committed outcomes |
| 1 | Blinded sheet builder, agreement analysis (raw, κ, AC1, bootstrap CIs), adjudication flow | `scripts/e0_build_sheets.py`, `scripts/e0_analyze.py`, `agentrun_v2/agreement.py`, `agentrun_v2/e0.py` | `tests/test_agreement.py`, `tests/test_e0.py` |
| 1 | Annotation guide | `docs/annotation_guide.md` | — |
| 2 | Deterministic tool environment with outcome classes (OK / VALIDATION_ERROR / TOOL_ERROR) | `agentrun_v2/env/` | `tests/test_v2_env_and_parser.py` |
| 2 | Runner with raw-generation and full-observation logging, run manifest, record/replay | `agentrun_v2/runner.py`, `agentrun_v2/clients.py`, `scripts/run_v2_eval.py` | `tests/test_v2_replay_gate.py`: **Phase 2 gate passes**; replay reproduces log and scores exactly with a scripted model |
| 2 | Client-side parser equal to the legacy pipeline (server two-pass plus `ft_agent` fallback) | `agentrun_v2/parser.py` | Checked against the parser extracted from `serving/colab_server_v2.py` |
| 2 | `scorer_v2` (R2, R0-rule, compliance, call accounting, argument correctness, failure modes) | `agentrun_v2/scorer_v2.py`, `scripts/score_v2.py` | Unit and regression tests |
| 2 | Raw-generation server | `serving/colab_server_v3.py` | Not run (needs a GPU) |
| 3 | Benchmark v2: 185 tasks, 17 families, necessity labels, ground truth, oracle plans | `agentrun_v2/benchmark/` | Oracle 185/185 at budget 3; trivial agents 0–5.4% |
| 3 | Leakage checks (exact, template, TF-IDF) | `agentrun_v2/benchmark/leakage.py` | 0 / 0 / max cosine 0.57 |
| 3 | ABC self-audit | `docs/abc_audit.md` | — |
| 3 | **Seal**: dev split (55) committed; test split (130) sealed | `benchmark_v2/dev.jsonl`, `benchmark_v2/SEAL.json`, `.sealed/` (git-ignored) | `seal verify`: hashes, regeneration and code hashes all true |

**Tests.** 186 CPU tests pass and `ruff` is clean.

**Pre-seal reviews.** Two independent review rounds stress-tested the checkers with natural model answers. They found and fixed:

- worked answers wrongly treated as hedges;
- quotes and possessives;
- weak abstention and division-by-zero lexicons;
- the definition of R0-rule errors;
- missing code hashes in the seal;
- an ambiguous "Georgia" prompt.

The cases are kept in `tests/test_v2_checkers_natural.py`.

## Actions for you

1. **Move the sealed directory out of the repository now.**
   - It is `E:\agentrun\.sealed\` (`test.jsonl`, `SECRET_seed.json`, `test_leakage_detail.json`). Git ignores it, but it should live somewhere you will not open by accident, such as a separate drive or a private cloud folder.
   - Do not open `test.jsonl` before the confirmatory run.
   - To verify the seal: `python -m agentrun_v2.benchmark.seal verify --sealed-dir <path>`.
2. **Review the protocol with your mentor.** Then register §2 (hypotheses) and §7 (analysis) on OSF before any GPU run. Record the OSF link and date in protocol §10.
3. **Name the second annotator for E0.**
4. **Generate E0 sheets with a private salt:** `python scripts/e0_build_sheets.py --salt <private> --out annotation/e0`.
   - Give each annotator only their own sheet and `docs/annotation_guide.md`.
   - Keep `annotation/e0/key/` private; git ignores it.
5. **Run the embedding leakage check where a sentence-transformers model is available** (for example Colab):
   - command: `leakage.check(pool, embed_model="sentence-transformers/all-MiniLM-L6-v2")`;
   - run it on the dev split and, through a script that prints only counts, on the sealed test split;
   - log the result in protocol §10.
6. **Send GPU type and allocation details.** These are needed for Phase 4.

## Next CPU work, not yet built

- **Neutral-data generator** (protocol §4.2): 11 trajectories with the allocation calculator 3, word_count 1, weather 2, search 2, multi-tool 2, no-tool 1. It needs a token-length match against the F11 set using the Qwen tokenizer.
- **Training script** parameterised by condition and seed, with every seed set and logged and the same configuration for all conditions.
- **Analysis scripts** for protocol §7: task bootstrap, TOST, Holm, and the mixed model as a sensitivity analysis.
- **Phase 4 pilot check.** Compare the tool-schema JSON in `agentrun_v2/env/toolenv.py` with one live `list_tools()` output from `mcp_server.py`. The v2 schemas were reconstructed from FastMCP's conventions.

## Known limitations

These are recorded in protocol §9 and in the ABC audit.

- **Public banks.** 28 of the 130 test items come from public banks: general knowledge, language and real facts. That includes all 21 unnecessary test tasks used in H2.
- **Benchmark author.** The benchmark was generated by an AI assistant that had seen the V1 failure analysis.
- **Pattern-graded items.** 10 abstention and division-by-zero test items need the human audit described in protocol §5.4.
- **Environment.** It is synthetic (fictional entities, synthetic weather) and is not the open web.
