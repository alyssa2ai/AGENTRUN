# Reviewer-by-reviewer evidence matrix (ANTIC 2026, Paper 347)

**Status: 2026-12-01, final.** All experiments are complete, run on the SIT HPC (jobs 4458 and 4459, NVIDIA L40). The results summary below covers 40 official runs: none invalid, and no fixture was captured live during an official run. The client-matched E4 with the original V1 weights could not be run because those weights are lost. A parser-isolation run on a matched adapter replaces it. Nothing in this file is manuscript prose. The author writes the paper text and the response letter.

**Sources:**
- Reviews: the decision e-mail forwarded on 2026-11-30.
- Numbers: the scripts under `analysis/`, run on the committed files. Where a statement depends on code, it cites the file and line.

## RESULTS SUMMARY (new evidence; historical results unchanged)

All new runs: L40, transformers 5.22 / torch 2.15 / peft 0.21 / bitsandbytes 0.50, original `ft_agent.py` + `mcp_server.py` (commit f9e6c60), frozen fixtures (0 misses and 0 live captures in every official run), greedy decoding.

| Finding | Evidence |
|---|---|
| Run-to-run variance is zero on this stack | Base_rerun 22,22,22,22,22; V2_rerun 22,22,22,22,22; raw generations byte-identical across runs (45/45 and 44/44 positions); same for every controlled adapter |
| Base reproduces | Base_rerun 22/23 = historical 22/23 |
| V2 does not reproduce 23/23 | V2_rerun 22/23: `multi_search_weather` fails because V2 emitted `<tool_call>{web_search}<tool_call><tool_call>{get_weather}</tool_call>`; both parsers and the ft_agent re-parse lose both calls (the closed-block regex matches one invalid span, which blocks every fallback). This is the motivating malformed-output case, recovered by neither parser |
| Rerun Base vs V2 | majority McNemar +1/-1, p = 1.0 (V2 gains adversarial_division_by_zero, loses multi_search_weather) |
| Matched training (D35 vs D46, same recipe, seeds 42/1/2) | D35: 22 in every run of every seed. D46: 21 (seed 42), 22 (seed 1), 21 (seed 2); 3 runs each, all identical. In every seed D46 gains `adversarial_division_by_zero` and loses `multi_three_tools` (step budget); also loses `multi_weather_calc` in seeds 42 and 2. All p = 1.0. **Under one matched recipe the 11 trajectories did not improve the pass count; the matched D35 adapter did not reproduce V1's 18/23 regression** |
| Held-out (24 tasks, pre-registered) | Base_rerun 21,21,21; V2_rerun 22,22,22. Post-hoc reading: V2's Mars answer is correct but misses the phrase list (manual: V2 23/24, Base 21/24) |
| Answer-verified (legacy23-av1) | Base_rerun and V2_rerun 20/22 each run; D35 all seeds 20/22; D46 seeds 42/2 19/22, seed 1 20/22 |
| Original V1 weights | Lost (Colab temp storage; zip downloaded to a laptop later reformatted; not on HPC, Drive, Gmail, or any local drive; recycle-bin copies hash to V2). Client-matched E4 with the original weights cannot be run. |
| Parser isolation (substitute for client-matched E4) | D35_seed42 single-pass 22,22,22 vs two-pass 22,22,22; +0/-0, p = 1.0. Manifests verify that only the parser differs (adapter hash, client, MCP, tools, schemas, task file, libraries, GPU, date all identical; 0 fixture conflicts). Confirms the pre-registered code-based prediction |

## A. Required items

| # | Concern (reviewer) | Evidence now | Status | Output files |
|---|---|---|---|---|
| A1 | Run client-matched E4: V1 adapter, two-pass parser, `ft_agent.py` and MCP, same day (R1.1, R3, R4.M1, R4.Req1) | Harness built. `E4_client_matched` and `V1_rerun` share the client, MCP, tools, schemas, budget, fixtures and day; only `parse_model_output()` differs. `verify_matching.py` checks this from the manifests. **Prediction from code:** E4_cm = V1_rerun unless rare outputs occur (§D3). | **NOT POSSIBLE with original weights (lost)**. Substitute DONE: D35_seed42 single vs two-pass, identical (+0/-0) | `tables/parser_isolation_summary.json`, `tables/matching_D35_seed42_singlepass_vs_D35_seed42_twopass.json` |
| A2 | Repeat runs per condition; report spread or pass^k (R1.2, R3, R4.M2, R4.Req2) | Plan: 5 runs per condition, interleaved, fresh server per run. Reports per-run counts, mean/min/max, pass^k, pass@k, varying tasks, raw-output identity, and the McNemar test on majority outcomes plus a sign test on rates. | **DONE** (5 runs Base/V2; 2–3 runs per controlled adapter) | `tables/legacy_matrix_summary.json`, `tables/controlled_matrix_summary.json` |
| A3 | Freeze or log search and weather outputs (R1.3, R3, R4.M2) | **Done (capture).** `frozen_tool_fixtures/cassette.jsonl` holds 40 HTTP responses for 25 tool requests, captured live on 2026-12-01 through the unchanged provider code. Each has a timestamp, host, SHA-256 and fixture id; the API key is excluded. Strict replay is tested end to end: a missing request is caught and the run is marked invalid. The September responses are **not recoverable in full** (only 200-character previews were committed). | Fixtures done; replay is used in A1/A2 | `frozen_tool_fixtures/`, `hpc/capture_fixtures.py`, `stack_f9e6c60/fixture_cassette.py` |
| A4 | Evaluate V2 on a held-out set, or soften the V2 framing (R1.4, R4.minor3, R4.Req6) | **Set built and pre-registered** (24 tasks, commit `1f44dbb`). Leakage check: 0 exact and 0 template matches; max char-TF-IDF 0.40 against 35 + 11 training prompts and 23 benchmark prompts. **Limitation:** the set was written by the AI assistant, which had read the V1 failure analysis. The author should review it before the run. | **DONE** (Base, V2 × 3 runs) | `tables/heldout_scores.json` |
| A5 | Resolve the training-config confound: retrain V1 with V2's settings and fixed seeds (R1.5, R4.minor2, R4.Req4) | Verified: D46 = D35 unchanged and in order + 11 appended (hashes `df5c98d5…`, `d25d34e1…`). Matched-recipe script ready: V2 recipe, seeds 42/1/2 set before LoRA init, LoRA-init hash logged. Historical facts recovered (§D1). | **DONE** (6 adapters, 15/18 steps as expected) | `tables/controlled_matrix_summary.json` |
| A6 | All 4 E4 flips involve web_search; report how many tasks use search (R4.M3, R4.Req3) | **Done.** 7 of 23 tasks require `web_search`: search_basic_1, search_basic_2, multi_search_weather, multi_three_tools, time_sensitive_1, adversarial_false_premise, adversarial_chained_search_calc. All 4 E4 flips are among them. If 4 flips were drawn at random from 23 tasks, P(all 4 in the search set) = C(7,4)/C(23,4) = 0.0040. This is descriptive and post hoc, not a test of a pre-stated hypothesis. Per-task E4 records have no tool calls, answers or observations (`tool_calls: null`), so the flips cannot be traced to search results. The notebook run without a search key scored 13/23. | Done; A1 adds the client-matched comparison | `tables/hist_stats.json`, `tables/tool_usage_census.csv` |
| A7 | Show calls per turn in Table 5; resolve "3 calls in 3 turns" vs the one-action-per-turn rule (R4.minor1, R4.Req5) | **Done for the historical traces (deduction, not inference).** Under ft_agent semantics, `steps_taken` counts the answer turn. Of 69 traces, 66 have a unique split and 3 have two possible splits; none is inconsistent. The three "3 calls in 3 turns" passes (Base multi_wordcount_calc, Base chain_weather_then_calc, V2 multi_wordcount_calc) answered in turn 3, so their 3 calls fall in 2 turns. V1 multi_three_tools hit the budget, so its split is forced: T1 get_weather, T2 calculator, T3 web_search, no answer. The new runs log turns explicitly. | Done (historical deduction + explicit per-turn logs for all new runs; `tables/latex/tab_turns.tex`) | `tables/per_turn_reconstruction.csv` |

## B. Minor items

| # | Concern | Evidence | Status |
|---|---|---|---|
| B1 | Task naming: `adv_false_premise` vs `adversarial_false_premise` (R1) | The source of `adv_` is `figures/src/make_figures.py:171` (`t.replace("adversarial_", "adv_")`) and `main.tex` Table 5, lines 235–237 (`adv.\_…`). Data files use the full name everywhere. | Fix in figure script and table (author) |
| B2 | Public artifacts (R1) | Verified 2026-12-01: `github.com/alyssa2ai/AGENTRUN` is public. Commit `a4a6976` resolves on GitHub, and its `eval/tasks.py`, result files, notebook and training data are present. **Risk:** `a4a6976` is only on branch `public-sync-2026-11`, which was force-updated today and shares no history with `main`. A tag is recommended (needs your approval to push). The Zenodo DOI in CITATION.cff (`10.5281/zenodo.22346935`) is the **September preprint**, not a code snapshot. | Author decision |
| B3 | Title should say "small" (R1) | Your proposed title adds "on a Small Benchmark". | Author |
| B4 | Predicate strength: 7 tool-only tasks, 1 unchecked (R4.minor4, R4.Req7) | **Done for historical; new runs pending.** Scoring version `legacy23-av1` is separate and pre-registered. Results: **Base 19/21, V1 15/21, V2 20/21** (original: 22, 18, 23 of 23); 2 tasks per condition are unverifiable (no_tool_needed_2 always; time_sensitive_1 in history). `multi_search_weather` fails av1 in all three conditions: each answered "Andy Burnham" while the top search observation it received was "Keir Starmer". | `tables/hist_answer_verified.json` |
| B5 | Malformed outputs the two-pass parser was tested on (R4.minor5, R4.Req8) | **Done.** See §D3. 18 cases were run through the verbatim parsers and through ft_agent's client re-parse. | `tables/parser_behaviour.md` |
| B6 | Network-technology relevance (R4.minor6) | Not something to measure. You write it. | Author |
| B7 | Review 2 refers to "eight major comments"; prioritise 3, 4 and 5 | The e-mail contains no separate list of eight comments from Review 2. The only numbered list of eight is Review 4's "Required" 1–5 plus "Minor" 6–8. Under that reading, 3–5 are web_search flips (A6), retraining (A5) and per-turn calls (A7). **Confirm with the chair if unsure.** | Author |

## C. Numbers re-verified from raw records (all match the manuscript)

| Item | Recomputed |
|---|---|
| Base / V1 / E4 / V2 pass counts | 22, 18, 18, 23 out of 23 |
| Exact McNemar | Base→V1 +0/−4, p=0.125. V1→E4 +2/−2, p=1.0. E4→V2 and V1→V2 +5/−0, p=0.0625 |
| Wilson 95% interval | 22/23: [79.0, 99.2]. 18/23: [58.1, 90.3]. 23/23: [85.7, 100] |
| Predicate strength | 15 content, 7 tools only, 1 no check (sum 23) |
| Discriminating tasks | 7; 16 pass in every condition |
| Artifact identity | Every stack, result and training file is byte-identical between `a4a6976` and the revision branch (`inventory/`) |

## D. Facts that need manuscript corrections (your wording)

**D1. Seeds and optimizer (main.tex lines 116 and 134).** The saved V2 `training_args.bin` (checkpoint-18) records `seed=42`, the HF Trainer default. The Trainer applies it after `get_peft_model()`, so LoRA initialization was unseeded, and so were the earlier steps. "No random seeds were set" is therefore true of the script but not of the run. The same file records `optim=adamw_torch_fused`. That field is ignored because the script passes `PagedAdamW8bit` through `optimizers=` (`colab_train_7b_v2.py`, lines 205–232). The saved `optimizer.pt` is 20.8 MB. That size fits 8-bit Adam states for the ~10.1 M LoRA parameters (fp32 states would be about 81 MB), so it supports the 8-bit claim. No V1 checkpoint or `training_args` is in the repository.

**D2. Adapter locations.** The local `agentlab_qwen_lora/` is a **Qwen2.5-0.5B (unsloth)** adapter, not V1. The repo-root adapter equals `checkpoint-18` (SHA-256 `e50e7661…`, 18 steps = 46 examples × 3 epochs / 8), so it is **V2**. The V1 7B adapter (`agentlab_qwen_lora_7b`, 15 steps) is **not on this machine**. Its location is the blocking item for A1, A2 and the V1 rows.

**D3. Parser (main.tex line 142).** The fallback regex `<tool_call>\s*(\{.*?\})` is non-greedy and stops at the first `}`. Every Qwen tool call nests an `arguments` object, so the fallback fails for **every unclosed call that has an arguments object**, not only for "nested arguments". That includes the motivating case. In the tested corpus, the server fallback succeeds only on `{"name": …}` with no arguments.

In the full historical pipeline, ft_agent's client re-parse runs whenever the server returns text and no calls. It recovers the unclosed single call and the motivating repeated-open case **under both parsers**. Within the ft_agent stack, single-pass and two-pass differ on only two cases:
- a closed block without `name`: single-pass emits a call with name `None`; two-pass returns text;
- an unclosed call with no arguments.

The E4 notebook had no client re-parse.

**D4. Train/serve schema wording.** The tool descriptions used in training (`TOOLS_SCHEMA` in both training scripts) differ from the MCP-derived descriptions that `ft_agent.py` sends at evaluation. Example: `web_search` is "…Returns structured JSON results with title, url, snippet, and source for each hit." in training, but "Search the live web for current information and return structured JSON." at evaluation. The MCP schemas also carry `title` fields. The mismatch is the same for Base, V1, V2 and all new conditions. It is a pre-existing property of the stack and not a confound between them.

**D5. Calculator code.** The reported runs used the `eval()`-based calculator (commit `f9e6c60`). The current `tools.py` uses an AST walker (commit `bab6588`, 2026-10-09). The new runs use the `f9e6c60` version.

**D6. Model revision.** The HPC cache holds Qwen2.5-7B-Instruct snapshot `a09a3545…`. Colab's September revision was not recorded.

## E. Compliance issues with the decision e-mail (not experimental)

1. **AI-generated content.** The e-mail says the final paper "must not include AI- or machine-generated content". The current `\credits` section (main.tex line 288) states that an AI assistant was used to "draft and edit this manuscript". You need to settle this with your supervisor or the chair, and the final text must be your own.
2. **Duplicate submission.** A second, byte-identical submission was rejected as a duplicate of Paper 347, and the committee asked for it to be withdrawn.
3. **Author list.** main.tex lists one author (Alyssa L). Paper 347 was handled through Dr. Chittaragi's Meteor account. The author order, affiliations, country, e-mails and corresponding author must match the portal. This was not changed here.
