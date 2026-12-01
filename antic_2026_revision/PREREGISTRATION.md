# ANTIC 2026 revision: pre-registration of the new experiments

Written on 2026-12-01, **before any new GPU run**. It is committed to git before the first job is submitted, so the commit time shows that it came first. Later changes go in the deviation log at the end. Earlier text is not rewritten.

Historical results (`results/eval_results_{base,v1,e4,v2}.json`, Base 22, V1 18, E4 18, V2 23 out of 23) are **immutable**. No new number replaces them. New conditions have new names.

## 1. Conditions

| Name | Adapter | Server parser (verbatim source) | Client | Tools |
|---|---|---|---|---|
| `Base_rerun` | none | single-pass (`serving/colab_server_base.py`) | `ft_agent.py` @ f9e6c60 | `mcp_server.py` @ f9e6c60 behind a frozen cassette |
| `V1_rerun` | historical V1 adapter (`agentlab_qwen_lora_7b`) | single-pass (`serving/colab_server.py`) | same | same |
| `E4_client_matched` | historical V1 adapter (same file and hash as `V1_rerun`) | two-pass (`serving/colab_server_e4.py`) | same | same |
| `V2_rerun` | historical V2 adapter (= repo-root `adapter_model.safetensors` = `checkpoint-18`) | two-pass (`serving/colab_server_v2.py`) | same | same |

The only intended difference between `V1_rerun` and `E4_client_matched` is the server's `parse_model_output()`. Everything else is shared: client, MCP server, tool code, tool schemas, serialization, budget (`max_steps=3`), decoding (greedy, `max_new_tokens=512`), hardware, software versions, fixtures, day of the run, and the task file `eval/tasks.py` (blob `1e8280c9`). The run manifests record this, and `analysis/verify_matching.py` checks it.

**Differences from the historical stack, the same for every new condition:**
- serving runs on an NVIDIA L40 (HPC) rather than a Colab T4;
- library versions are those installed on the HPC and are recorded;
- the client connects over localhost rather than through ngrok;
- live tool output is replaced by fixtures captured on 2026-12-01.

New runs are therefore **reruns**. They are not reproductions of the September runs.

## 2. Fixtures (Experiment C)

The original September tool responses are not recoverable in full. The committed results keep only a 200-character `result_preview`. Fixtures are **new captures** made on 2026-12-01 through the unchanged provider code. `frozen_tool_fixtures/cassette.jsonl` records the provenance, UTC timestamp, host and SHA-256 of every fixture. Requests are replayed by exact key (method, URL, parameters minus the API key).

A request missing from the cassette is a **miss**. It is logged, and the run is marked `valid=false`. The missing request is then captured live and the run is repeated. Only runs with zero misses enter the analysis. Invalid attempts are kept on disk, renamed `*.attempt_<time>`.

## 3. Repeated evaluation (Experiment B)

- **Runs:** 5 runs per condition (at least 3 if time runs out), interleaved r1: all conditions, r2: all conditions, and so on.
- **Independence:** every run is a fresh server process with a fresh model load.
- **Seed:** the seed is recorded (1000 × run index). Greedy decoding does not use it. **We expect runs to be identical or nearly identical.** Any variation will be reported as GPU or numerical nondeterminism, not as sampling.
- **Per condition, reported:** pass count per run; mean, minimum and maximum; per-task pass frequency; pass^k (all k runs pass) and pass@k; the number of tasks whose outcome varies across runs.
- **Paired tests:** the unit is the task.
  - Primary: exact McNemar on the per-task majority outcome over runs (ties count as fail; ties are reported).
  - Secondary: exact sign test on per-task pass rates.
  - Runs are never pooled as if they were separate tasks.
- **Unchanged:** the historical McNemar results stay as they are.

## 4. Controlled training (Experiment D)

`hpc/train_controlled.py` uses the V2 recipe for both arms.
- **Arms:** D35 (`training/training_data.jsonl`) and D46 (`training/training_data_augmented.jsonl`). D46 is D35 unchanged and in the same order, plus the 11 additions. This was verified on 2026-12-01.
- **Seeds:** 42, 1, 2. Each seed is applied before LoRA initialization, so both arms start from identical LoRA weights for a given seed (`lora_init_sha256` is logged).
- **Evaluation:** each adapter is evaluated with the two-pass server parser on the same frozen stack, in 3 runs.
- **Analysis:**
  - Primary contrast: D46 − D35 per seed. Paired over tasks, the McNemar test uses each arm's majority outcome per seed.
  - Summary across seeds: the mean difference and the per-task pass rates averaged over seeds and runs.
- **Interpretation rule:** a seed-consistent difference is evidence about the 11 trajectories *under this recipe only*. It says nothing about the historical V1 (different optimizer, no gradient checkpointing, unknown TRL). It is also confounded by step count (15 vs 18 optimizer steps) and data order. Both are stated as limitations.

## 5. Held-out set (Experiment E)

- **The set:** `heldout/tasks_heldout.py` (24 tasks), with predicates and grounded weather checks fixed in this commit.
- **Leakage report:** `heldout/leakage_report.json`. It found 0 exact matches, 0 template matches, and a maximum char-TF-IDF of 0.40 against the 35 + 11 training prompts and the 23 legacy prompts.
- **Scoring:** `heldout/score_heldout.py`.
- **Conditions and runs:** V2_rerun is the target. Base_rerun, V1_rerun and E4_client_matched are evaluated for reference. Each gets 3 runs.

**Authorship disclosure (limitation).** The tasks were written by the AI coding assistant during this revision session. The assistant had read the V1 failure analysis. The tasks were not targeted at those failures, but the author was not blind to them. The construction rule was to follow the tool × skill grid and to avoid the benchmark's and training data's templates. The templates avoided were word-count×N, weather→°F, year-difference from search, division by zero, fictional country, and "Springfield"-style ambiguity. The author of the paper should review the set. Any change must be logged below before the held-out evaluation runs.

## 6. Answer-verified scoring version of the legacy 23 (reviewer comment on predicate strength)

`analysis/score_answer_verified.py` (scoring version `legacy23-av1`) applies the same rules to every condition and run. For the eight tasks without a content predicate, it adds a check that is grounded in the trace:
- **Weather tasks:** the reported temperature must match the frozen observation (±0.5 °C).
  - `chain_weather_then_calc`: the answer must contain the Fahrenheit value of the observed temperature (±0.2).
  - `adversarial_ambiguous_city`: the observed temperature must be reported, or the answer must acknowledge the ambiguity.
- **Search tasks:** the answer must contain an entity that appears in the frozen search results the model received.
  - `search_basic_1`: the person named as CEO in the results.
  - `multi_search_weather`: the person named as UK PM in the results, plus the Mumbai temperature.
  - `time_sensitive_1`: the IPL winner named in the results.

The exact rules are in the script. The script is committed with this file.

`no_tool_needed_2` stays without a content check, because there is no objective predicate for a one-sentence definition. That task is reported as `UNVERIFIABLE`. Historical runs are re-scored only where the 200-character previews contain the needed value. Otherwise they are marked `UNVERIFIABLE_HISTORICAL`.

The original scorer stays the primary historical analysis.

## 7. Predictions derived from code before running (stated so they can fail)

1. `parser_behaviour.csv` shows that the two-pass fallback regex stops at the first `}`, so it cannot recover any unclosed call that has an `arguments` object. `ft_agent.py`'s client re-parse recovers the unclosed single-call case under both parsers. **Prediction:** `E4_client_matched` will match `V1_rerun` on every task, unless V1 emits a closed block without `name` or an unclosed call without arguments. Any difference will be traced to a specific raw output.
2. Under greedy decoding with frozen fixtures, repeated runs of one condition will be identical or nearly identical.

## 8. Deviation log

(empty at registration)

- **2026-12-01 ~10:00 UTC, before any GPU run (fixture mode).** The protocol said strict replay, with a miss invalidating the run. That required a capture loop on a machine holding the Tavily key, which cannot run unattended. Changed to **record-on-first-use**: the first time a request is seen, it is fetched live once (compute node, under a file lock across all processes) and frozen. Every later identical request, in any condition or run, replays that exact response. Each run records `fixture_live_captures_in_this_run` and `fixture_replays_in_this_run`. A run starts with a **capture pass** (one run per condition, kept separately and not part of the official runs), so official runs are expected to be pure replay; any live capture during an official run is reported. Non-200 API responses are never frozen: they are logged as misses and the run is marked invalid.
- **2026-12-01 (V1 adapter).** The historical V1 7B adapter is not present on the local machine or the HPC. Lanes A and B run without it. `V1_rerun` and `E4_client_matched` run via `hpc/lane_V1.sbatch` once the adapter is supplied. A parser-isolation pair on the matched-recipe `D35_seed42` adapter is added as an extra condition. It is not a substitute for the historical V1.
