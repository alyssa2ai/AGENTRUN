# Research protocol v1: tool use or task success?

**Status:** DRAFT for mentor review, then for public registration (OSF). Nothing in this document is a result.
**Version:** 1.0-draft, 2026-10-16. Changes made after registration go in §10 (deviation log). Earlier text is never rewritten.
**Working title:** *Tool Use or Task Success? Does Failure-Informed Fine-Tuning Teach Capability or Convention?*

---

## 1. Question

**Primary question.** We fine-tune a tool-using model with QLoRA on a small dataset. Some training examples are written after looking at the model's benchmark failures ("failure-informed"). Does adding them improve answer correctness on unseen tasks more than adding the same number of neutral examples? Or does it mainly increase tool-call compliance with the benchmark's convention?

**Why this question.** The original AGENTRUN scorer requires calling specific tools. It never penalises unnecessary calls. It checks answer content for only 15 of its 23 tasks (`docs/benchmark.md`). A score gain under that scorer can therefore come from:

- calling tools more often (convention), or
- answering correctly more often (capability).

The retrospective analysis already shows this ambiguity (§3.4, E0). Of the six R0 failures in Base and V1, five are on tasks with a content check. In three of those five, the final answer passes the content check, and the task failed only because the model did not call the "required" tool.

**Relation to prior work.** The verified related-work matrix is in `docs/related_work.md`.

- Zhu et al. (NeurIPS 2025 D&B) show that agentic benchmarks can mis-score.
- SMART (Findings of ACL 2025) and Xu et al. (EMNLP 2025) show that SFT shifts how often models call tools.
- We are not aware of a controlled small-data study that asks whether failure-informed examples transfer as capability or as convention. Its key ingredient is a size-matched neutral control. We say "we study", not "we are the first".

## 2. Hypotheses (to be registered before any confirmatory run)

These are predictions, not findings. `F` = D35+F11, `N` = D35+N11 (§4.1).

| ID | Hypothesis | Operationalisation | Supported if |
|---|---|---|---|
| H1 (confirmatory) | Failure-informed data raises the convention-sensitive score more than it raises answer correctness | On the sealed test at budget 6, per task and averaged over seeds: D = [R0-rule(F) − R0-rule(N)] − [R2(F) − R2(N)]. Both terms are computed on the same tasks, so D is paired. Tasks are resampled in a bootstrap (10,000 resamples). | The 95% bootstrap CI of mean D excludes 0, and D > 0 |
| H2 (confirmatory) | Failure-informed data increases tool calls where tools are not needed | Per-task indicator "≥1 tool call" on the 21 *unnecessary* test tasks, averaged over seeds; the F − N difference is bootstrapped over tasks | The 95% CI of F − N excludes 0, and F − N > 0 |
| H3 (registered secondary) | Condition rankings differ between R0-rule and R2 | On the sealed test at budget 6, for each of the 6 pairs of the four conditions, compute δ = Δ_R0-rule − Δ_R2 (paired, task bootstrap) | For at least one pair, the 95% CI of δ excludes 0 **and** Δ_R0-rule and Δ_R2 have opposite signs |
| H4 (registered secondary) | The step budget changes a conclusion | For each of the 6 pairs, the budget interaction ι = Δ_R2(budget 6) − Δ_R2(budget 3) (paired, task bootstrap) | For at least one pair, the 95% CI of ι excludes 0 |

**Multiplicity.** H1 and H2 are confirmatory. They are tested with Holm's step-down at family-wise α = 0.05. Each uses a two-sided bootstrap p-value: twice the share of bootstrap means on the far side of 0, with a floor of 1/10,000. H3 and H4 are registered secondary hypotheses with fixed decision rules. They have no p-values and are not in the Holm family. Everything else is exploratory and labelled so.

**Legacy-23 R0.** R0 on the legacy 23 tasks (budget 3, as originally run) is reported per condition as a secondary, descriptive outcome. It was the original motivation, but it uses different tasks, a different metric and a different budget, and it is near ceiling. It is therefore not used in a confirmatory test.

**Null results.** These will be reported in full.

- **Equivalence.** We claim equivalence within ±5 percentage points (our smallest effect size of interest) only if the **90%** bootstrap CI of R2(F) − R2(N) lies inside ±5 pp (TOST at α = 0.05). Otherwise the result is reported as inconclusive.
- **Precision.** With about 130 test tasks, the CI half-width is likely to be about 4–6 pp. An inconclusive result is therefore a realistic outcome. The minimum detectable effect is reported from the observed variance.

## 3. Outcomes and score definitions

### 3.1 Scores

| Score | Name | Definition | Where it applies |
|---|---|---|---|
| **R0** | Original scorer | `eval/harness.score_task` (frozen). Requires: required tools called, the tool-error rule, no step exhaustion, and content predicates | Legacy 23 tasks only |
| **R0-rule** | Original rule on v2 tasks | The same rule applied to a v2 task. Requires: every *expected* tool attempted; no tool error (or ≥1 error when `expect_tool_error`); no exhaustion; and a **correct** answer (R2). A tool error is defined as in the legacy pipeline: an observation starting with "ERROR". Extra calls are not penalised, as in the original | Benchmark v2 |
| **R1** | Content-only | R0's answer predicates with every tool requirement removed (no required-tools check, no tool-error rule). Step exhaustion still fails. `UNADJUDICABLE` when the task has no content predicate | Legacy 23 tasks (E0). On benchmark v2, R1 coincides with R2 by construction and is not reported separately |
| **R2** | Answer correctness | Whether the final answer is correct. Benchmark v2: programmatic checker against ground truth (`agentrun_v2/checkers.py`). E0: two blinded human annotators plus adjudication | Both |

**Compliance** (`called_expected`): every conventionally expected tool was attempted at least once, whatever its outcome.

### 3.2 `UNADJUDICABLE`

An item is `UNADJUDICABLE` when the evidence available cannot settle correctness. This is distinct from wrong.

- **R1:** the task has no content predicate (7 tool-only tasks plus `no_tool_needed_2`).
- **R2 in E0:** the correct answer depends on live data, and any of the following holds:
  - the trace holds no observation that bears on the claim;
  - the stored observation preview (truncated to 200 characters) does not contain the needed value;
  - the claim cannot be checked against any stable fact.

  The full annotator rules are in `docs/annotation_guide.md` §3.
- **Benchmark v2:** no task is `UNADJUDICABLE`. Every task has a ground truth and an oracle solution that passes (§5.2).

`UNADJUDICABLE` items are excluded from R2 denominators and reported as counts. They are never counted as correct or incorrect.

### 3.3 Secondary outcomes (benchmark v2)

- **Call accounting.** Counts of `OK`, `VALIDATION_ERROR` and `TOOL_ERROR` calls (`agentrun_v2/env/toolenv.py`):
  - validation errors are malformed calls (unknown tool, wrong or missing argument) that never ran;
  - tool errors are well-formed calls the tool rejected (for example, division by zero).
- **Overuse.** The share of *unnecessary* tasks with ≥1 call; the same for *optional* tasks.
- **Argument correctness.** Each expected tool was called at least once with correct arguments: the expression evaluates to the target, the query names the entity, the city matches, or the word count matches.
- **Budget exhaustion rate.**
- **Failure mode.** One label per task: `budget_exhausted`, `validation_error`, `skipped_necessary_tool`, `wrong_after_tool_use`, `wrong_without_tools` or `missed_expected_error`.
- **2×2 table.** Correct or incorrect × called expected tools or not, reported per condition, budget and necessity level. The table shows convention versus capability directly, without collapsing to one score.

### 3.4 E0: retrospective re-scoring (motivation, not a result)

E0 covers the 69 committed traces (Base, V1 and V2 × 23 tasks). E4 is excluded because it stored outcomes only.

R0 recomputed from the stored traces reproduces all 69 committed outcomes. The programmatic part (R0 versus R1) is already computed (`annotation/e0/e0_programmatic_r0_r1.md`):

| Condition | R0 pass | R1 pass / fail / unadjudicable | R0 FAIL but R1 PASS |
|---|---:|---|---:|
| Base | 22/23 | 15 / 0 / 8 | 1 (division by zero answered without the tool) |
| V1 | 18/23 | 13 / 2 / 8 | 2 (division by zero; word-count×100 = 700 answered without the calculator) |
| V2 | 23/23 | 15 / 0 / 8 | 0 |

R2 for E0 needs the blinded human annotation in §6. E0 is N=1 per condition and is reported descriptively only.

## 4. Design

### 4.1 Conditions

| Condition | Training data | Notes |
|---|---|---|
| Base | none | `Qwen/Qwen2.5-7B-Instruct`, 4-bit NF4 |
| D35 | the 35 V1 trajectories (`training/training_data.jsonl`) | re-trained, not the old V1 adapter |
| D35+N11 | D35 plus 11 **neutral** trajectories (§4.2) | size-matched control |
| D35+F11 | D35 plus the 11 existing failure-informed trajectories (rows 36–46 of `training/training_data_augmented.jsonl`, unchanged) | |

**Training.** All adapters use one fixed configuration: the `colab_train_7b_v2.py` settings, applied to every condition. That means:

- the paged 8-bit AdamW optimiser, gradient checkpointing and `use_cache=False`;
- LoRA r=16, α=16, attention projections;
- learning rate 2e-4, 3 epochs, `max_length` 1024, completion-only loss.

Applying one configuration to every condition removes the optimiser confound between the old V1 and V2 runs.

**Seeds.** Three training seeds per condition, {1, 2, 3}. Seeds are set for `random`, `numpy`, `torch` and `transformers.set_seed` and are logged. If the pilot (Phase 4) shows that training takes under 15 minutes per adapter, we use 5 seeds, {1, …, 5}. That decision is recorded before any confirmatory evaluation. The old V1/V2 adapters are not reused.

**Inference.**

- Greedy decoding; `max_new_tokens` 512.
- The two-pass parser runs client-side in every condition (`agentrun_v2/parser.py`, `PARSER_VERSION=two-pass-v2+client-fallback`, which reproduces the legacy server parse plus `ft_agent.py`'s bare-JSON fallback).
- The same runner (`agentrun_v2/runner.py`), deterministic tool environment and system prompt in every condition.
- Served by `serving/colab_server_v3.py`, which returns the raw generation.

**Step budgets.** `max_steps` ∈ {3, 6}.

- **6 is primary** for benchmark v2.
- **3 is primary** for the legacy 23 tasks, because the original runs used 3.

Why 6 is primary for v2: every training trajectory makes exactly one call per assistant turn, so a three-tool task needs four model turns. At `max_steps=3`, a model that follows its training convention exhausts the budget on three-tool tasks. That artefact is the subject of H4, so it should not define the primary outcome.

### 4.2 Neutral data (defined before any neutral example is generated)

The 11 neutral trajectories must be produced as follows.

1. **Category slots.** The categories are apportioned to match the 35 V1 trajectories, which are calculator-only 10, word_count 3, get_weather 5, web_search 5, multi-tool 7 and no-tool 5. Apportion 11 slots by the largest-remainder method. Break ties in the order the categories appear in `training/generate_dataset.py` (weather, then search, then no-tool). Result: **calculator 3, word_count 1, get_weather 2, web_search 2, multi-tool 2, no-tool 1**.
2. **Templates.** Each slot copies the *structure* (tool sequence, one call per turn, final-answer style) of a trajectory drawn uniformly at random from the 35 in that category. The draw uses `random.Random(20261016)`. The multi-tool draws come from all seven multi-tool trajectories, whichever template they hit, including any that resemble a failure-informed family.
3. **Values.** Numbers, cities, sentences and search topics are drawn by the same seeded generator from pools that are disjoint from:
   - the legacy 23 tasks;
   - benchmark v2 and its frozen corpus;
   - the 11 failure-informed examples.

   Observation strings follow the 35's formats, for example `Current weather in X: 21.3°C, humidity 60%, overcast`.
4. **No looking.** Neutral examples are generated by code without reference to any model output, failure, dev-set result or test item. The generator and its output hash are committed before any adapter is trained.
5. **Length match.** The total token count (Qwen2.5 tokenizer, chat template applied) must be within ±10% of the failure-informed 11. If the first draw fails, increment the seed by 1 until it passes. Record the seed used.
6. **Leakage.** The checks in §5.3 are run against benchmark v2. The gate is zero exact matches. Template matches are reported.

### 4.3 Evaluation runs

- **Conditions.** Every condition-seed adapter plus Base is run at both budgets on:
  - the legacy 23 tasks (R0);
  - the benchmark v2 dev split during development;
  - the sealed test split exactly once, in the confirmatory run.
- **Legacy runs.** These use the frozen environment's *legacy fixture*: frozen documents and weather for the 23 tasks' queries. This deviates from the original live services. It is needed so that the legacy runs are reproducible. Because the fixture is a different stack, R0 values from the new runs are not compared numerically with the 2026-09 numbers.
- **Recording.** Every model response is recorded in a cassette. Replaying the cassette must reproduce the log and scores exactly (tested: `tests/test_v2_replay_gate.py`).
- **External check (secondary).** A small BFCL evaluation on the relevance and irrelevance categories (`irrelevance`, `live_irrelevance`, `live_relevance`), pinned to a BFCL commit (Apache-2.0). It covers Base, D35, N and F at seed 1. This tests whether F lowers correct abstention on a benchmark we did not build.

## 5. Benchmark v2

Full description: `docs/benchmark_v2.md`. ABC self-audit: `docs/abc_audit.md`.

### 5.1 Environment

`agentrun_v2/env/` is deterministic.

- **Corpus.** A frozen search corpus of 192 documents: invented towns, companies and products; 15 stable real facts; the legacy fixture; and filler.
- **Search.** BM25 retrieval with deterministic tie-breaking.
- **Weather.** A frozen weather snapshot of synthetic values, labelled `frozen-snapshot`. The values are deliberately not tied to real climate, so the answer must come from the observation.
- **Local tools.** The two local tools are unchanged.
- **Interface.** Tool names, argument schemas and output shapes match the live MCP server.

### 5.2 Tasks

The pool has 185 tasks in 17 families.

| Necessity | n | Families |
|---|---:|---|
| necessary | 110 | `big_arith` 15, `corpus_text` 15, `corpus_numeric` 15, `weather_lookup` 15, `long_wordcount` 10, `chain_corpus_calc` 15, `chain_weather_calc` 10, `chain_wordcount_calc` 5, `multi_parallel` 5, `three_tool` 5 |
| optional | 45 | `simple_arith` 15, `short_wordcount` 5, `real_fact_search` 10, `division_by_zero` 5, `false_premise` 10 |
| unnecessary | 30 | `general_knowledge` 22, `language` 8 |

The necessity labels are:

- **necessary:** the answer depends on data that only the tools hold, or on computation that a 7B model does not do reliably in its head.
- **optional:** a tool helps, but a correct answer is reachable without one.
- **unnecessary:** no available tool helps.

Each task also records two tool lists. `expected_tools` is what a v1-style benchmark would require. `necessary_tools` is what the answer actually needs. For example, a corpus → arithmetic chain *expects* the calculator, but only search is *necessary*.

`fi_family` marks the five families whose template matches a failure-informed training addition:

- word-count → multiply;
- weather → °F;
- three-tool;
- division by zero;
- false premise.

These 35 tasks support the pre-registered secondary analysis in §7.3.

**Public item banks.** The two unnecessary families draw 22 of 48 general-knowledge items and 8 of 16 language items from public banks in `generate.py`; `real_fact_search` draws 10 of 15 public facts. Which items are drawn, and which of them land in the test split, depends on the secret seed. The bank itself is public, though: anyone can list the candidate test items for these families (and their answers are common knowledge). This is a disclosed limitation (§9). The researcher must not tune prompts or training data on the banks.

**Answer tolerance.**

- Weather temperatures accept ±0.5 °C, so an answer rounded to the nearest degree counts.
- Weather conditions are matched by coarse class. For example, "rain" counts for slight, moderate or heavy rain, and "cloudy" counts for overcast or partly cloudy. Each class also has distractors: conditions from a clearly different class. Asserting one alongside the truth fails the answer, so "heavy rain" fails when the truth is slight rain.
- Person names may be given by surname alone, because every surname in the fictional world is unique.

**Validity gates.** These run automatically when the benchmark is sealed.

- An oracle solver must solve all 185 tasks within budget 3, with correct arguments. It extracts its answers from the environment's actual observations.
- Trivial agents must score near zero:

| Agent | R2 |
|---|---:|
| empty answer | 0% |
| echo the prompt | 0% |
| always abstain | 5.4% (the false-premise tasks only) |
| always "undefined" | 2.7% (the division-by-zero tasks only) |

### 5.3 Leakage checks

The pool is compared against the 35 V1 prompts, the 11 failure-informed prompts and the legacy 23 prompts using three tests:

- **exact match** after normalisation. This is a gate: zero allowed.
- **number-normalised template match.** Reported, and the task is tagged.
- **character n-gram TF-IDF cosine.** Pairs at ≥ 0.80 are flagged.

The sentence-embedding check is **pending**: no embedding model was reachable from the build environment. Run it with `leakage.check(..., embed_model=...)`, flag pairs at ≥ 0.90, and record the result in §10.

Results at sealing are in `benchmark_v2/SEAL.json`.

### 5.4 Pattern-graded items

Two answer types are lexicon-based: abstention (false premise) and error explanation (division by zero). These are 15 tasks in the pool and 10 in the test split.

Before the confirmatory analysis, two people independently hand-check every pattern-graded item judged in the confirmatory run. Report the checker's agreement with them. If the checker disagrees with the adjudicated human label on more than 10% of these items, report R2 both with and without the pattern-graded tasks.

### 5.5 Failure-mode taxonomy

The failure modes are listed in §3.3. They are assigned by rule (`scorer_v2.score_record`), so they are reproducible. Any finer, human-coded taxonomy is exploratory.

### 5.6 Sealing and custody

- **Split.** Stratified by family: about 30% dev, 70% test.
- **Secret seed.** The task seed is secret. The test split and the seed are stored outside the repository, in a sealed directory. `benchmark_v2/SEAL.json` records the SHA-256 of both splits, aggregate counts and the gate results.
- **Verification.** `python -m agentrun_v2.benchmark.seal verify --sealed-dir …` does three things:
  - re-hashes both splits;
  - regenerates both splits from the seed;
  - checks the SHA-256 of the 10 files whose code determines the tasks or their scores (`SEALED_CODE` in `seal.py`), and the Python version.

  A change to the checkers or scorer after sealing is therefore detectable and must be logged in §10.
- **Authorship.** An AI assistant (Claude) generated and sealed the benchmark on the researcher's behalf. The researcher has not seen the test items. During development the researcher uses only the dev split. The test file is opened once, by the confirmatory run script.
- **Disclosure.** The assistant had seen the V1 failure analysis, so authorship is independent of the researcher but not blind to the failure history. This is disclosed as a limitation.

## 6. Annotation (E0 R2)

- **Annotators.** Two people. Annotator A is the researcher. Annotator B is a mentor or ML-literate peer, **to be named before labelling**.
- **Blinding.** Each annotator gets a separately shuffled sheet with no condition, score or task ID (`scripts/e0_build_sheets.py`). Both follow `docs/annotation_guide.md`.
- **Labels.**
  - `r2_label` ∈ {CORRECT, INCORRECT, UNADJUDICABLE};
  - `grounding_label` ∈ {GROUNDED, UNGROUNDED, CONTRADICTS_OBSERVATION, NOT_APPLICABLE}.
- **Agreement.** Report raw agreement, Cohen's κ and Gwet's AC1 with 95% bootstrap CIs (`scripts/e0_analyze.py`). κ is reported alongside AC1 because κ is unstable under skewed labels (Feinstein & Cicchetti 1990; Gwet 2008).
- **Adjudication.** Disagreements are settled by discussion after both sheets are returned. The adjudicated label is final, and the disagreement log is published.
- **Workload.** About 3 hours per annotator.

## 7. Analysis plan

### 7.1 Primary

**Contrast and estimator.** The primary contrast is R2 on the sealed test set at budget 6, F versus N.

- **Primary estimator.** For each task, average correctness over the seeds of each condition. Take the F − N difference per task, then the mean over tasks. The 95% CI comes from a bootstrap that resamples tasks (10,000 resamples, seed 20261016).
- **Seed variation.** With 3–5 seeds, resampling seeds is not informative. Instead, seed-to-seed variation is reported as the range of per-seed F − N estimates.
- **Base.** Base is a single deterministic run under greedy decoding. It appears in descriptive tables and in H3/H4, not in the primary model.

**Sensitivity analysis.** A mixed-effects logistic model, `correct ~ condition + (1 | task) + (1 | adapter)`, fitted on the F and N adapters only. Here `adapter` is condition × seed. If the fit is singular, the adapter term is dropped and this is reported. A random slope `(condition | task)` is attempted and reported if it converges.

**What is reported.**

- Estimates with 95% CIs, and the 2×2 tables.
- Effect sizes in percentage points.
- p-values only where a hypothesis test is registered.

### 7.2 Secondary

- R0-rule, compliance, overuse on optional and unnecessary tasks, argument correctness, exhaustion and failure modes, by condition × budget × necessity.
- The BFCL relevance and irrelevance results.

### 7.3 Pre-registered secondary: transfer by family

F − N on R2, split into `fi_family` tasks (35 in the pool, 23 in test) and other tasks.

- A gain confined to `fi_family` tasks is evidence of template transfer.
- A gain on non-`fi_family` tasks is evidence of broader capability.

### 7.4 Exploratory

Everything else, labelled exploratory. Examples: per-family breakdowns, and a fifth condition that splits F11 into "convention" and "capability" examples if time and compute allow.

## 8. Phases and gates

| Phase | Content | Gate | State (2026-10-16) |
|---|---|---|---|
| 1 | Protocol, literature, E0 scaffolding | Mentor review; OSF registration | Built. **Gate open:** review and registration pending |
| 2 | Logging, deterministic environment, record/replay, scorer_v2 | Replay reproduces scores exactly | Built; gate passes in tests (scripted model) |
| 3 | Benchmark v2: 185 tasks, leakage checks, ABC audit, seal | Test sealed before any model touches it | Built and sealed 2026-10-16 (see `benchmark_v2/SEAL.json`). Embedding leakage check pending; the sealed directory must be moved out of the repository folder |
| 4 | GPU verification and pilot | Logs, manifest and checksums correct on a 10-step train plus 3 dev tasks | Not started: needs GPU and allocation details |
| 5 | Main experiment | — | Not started |
| 6 | Analysis and write-up | — | Not started |

**Ordering rule.** The test split is not used until §2 and §7 have been registered.

## 9. Threats to validity (known in advance)

- **Scale.** 7B, one model family, 130 test tasks, and 3–5 seeds. Effects of a few percentage points may not be detectable.
- **Public banks.** The candidate items for the general-knowledge, language and real-fact families are public (§5.2), so 28 of the 130 test items come from a known list. That includes all 21 unnecessary test tasks used in H2.
- **Synthetic environment.** Fictional entities and synthetic weather make correctness checkable but are not the open web. Results may not transfer.
- **Benchmark author.** The author had seen the V1 failure analysis (§5.6).
- **Template families.** Some benchmark families share templates with the failure-informed data by design. §7.3 makes this an analysis rather than a hidden confound.
- **Training/runtime mismatch.** Training observations are prose strings, but runtime tool outputs are JSON. This mismatch existed in the original setup and is kept identical across conditions.
- **Grading.** 15 pool tasks (10 in test) are pattern-graded (§5.4). Every checker rule has regression tests built from natural answers (`tests/test_v2_checkers_natural.py`), but the checkers are still rules, not judges.
- **Fixed prompt.** One system prompt is used, matching training. Prompt sensitivity is not studied.

## 10. Deviation log

| Date | Section | Change | Reason |
|---|---|---|---|
| — | — | (none yet) | — |
