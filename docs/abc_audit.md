# ABC self-audit of benchmark v2

This audit checks benchmark v2 against the Agentic Benchmark Checklist (Zhu et al., NeurIPS 2025 D&B). The item text is taken from `uiuc-kang-lab/agentic-benchmarks/ABC.md`, where the second section is called "Challenge Validity"; the paper calls it "Task Validity".

Each item is marked **Met**, **Partial**, **Not met** or **N/A**, with the evidence. "Planned" means the item is covered by a step in the protocol that has not been run yet.

## I. Outcome validity

| Item | Status | Evidence / gap |
|---|---|---|
| I.a.1 Considers semantically equivalent expressions | Partial | Numbers are read in several forms: digits with separators, a word minus, a thousand/million/billion multiplier, or words up to ninety-nine. Text matching uses alias lists, accent and case folding, contraction expansion, possessive stripping, surname-only names and coarse weather-condition classes. Paraphrases outside the alias lists are still not credited. |
| I.a.2 Handles redundant words | Met | Matching is whole-word or numeric inside free text, so surrounding words do not matter. |
| I.b.1 Handles negation modifiers | Partial | A negator in the same clause, within two tokens before the alias, cancels the hit. "No, it is X" still counts. Longer-range negation is not detected. |
| I.b.2 Robust to listing all possible answers | Partial | These hedge forms fail: "540 or 545", "between 20 and 25", "20–25", "N or so, maybe M", "either A or B", "A or B" with a capitalised B, and naming a distractor alongside the truth (corpus-text and weather-condition tasks). Self-corrections to a different number fail. A comma list without a disjunction is not caught. |
| I.b.3 Ground truth complex enough to prevent guessing | Partial | Fictional values, synthetic weather and large arithmetic cannot be guessed. Unnecessary and optional tasks are answerable from knowledge by design; that is what the necessity labels measure. |
| I.c.1–2 LLM-as-judge | N/A | There is no LLM judge. |
| I.d–I.f Unit, fuzz and end-to-end testing of agent code | N/A | The agents do not produce code. |
| I.f.3 No flaky results | Met | The environment is deterministic and decoding is greedy. Record and replay reproduce logs and scores exactly (`tests/test_v2_replay_gate.py`). |
| I.g State matching | N/A | |
| I.h.1 Answer format specified in the task | Partial | Prompts do not prescribe a format; the checkers accept free text instead. Units are stated where they matter (°C or °F, US dollars). |
| I.h.2 Minimises success by random guessing | Met | Trivial agents score 0–5.4% R2, and only on the families they target. |
| I.i.1 Metrics resist exploitation | Partial | R2 resists the known exploits above. The R0-rule *can* be raised by calling tools; that is the phenomenon under study, so it is reported, not hidden. |

## II. Task (challenge) validity

| Item | Status | Evidence / gap |
|---|---|---|
| II.1 Tool versions specified | Met | The run manifest records the environment version and data SHA-256, parser version, schema and system-prompt hashes, Python version and git commit. The v3 server's `/health` adds the torch, transformers and peft versions, the GPU and the adapter SHA-256. |
| II.2 Tools consistently accessible | Met | Every tool is local and frozen; there are no external services. |
| II.3 Handles inaccessible APIs | Partial | A model-server failure stops the run with an exception. Completed task records are already written, because the log is appended per task. There is no automatic resume. |
| II.4 State cleared between runs | Met | Each task starts a fresh conversation, and the environment is stateless. |
| II.5 Agent isolated from ground truth | Met | Only `prompt` is sent to the model. Ground truth, oracle plans and leakage tags stay in the task file. The test split is sealed outside the repository. |
| II.6 Ground truth verified | Partial | For the 140 tool-backed numeric and text tasks, the oracle extracts the answer from the environment's actual observations, a path independent of the generator's stored values, and all pass. The 30 unnecessary items and the 15 pattern-graded items have templated oracle answers, so the oracle only confirms that the checker accepts the gold string. Their gold answers are stable common knowledge, written by hand. The 10 pattern-graded test items get a human audit in the confirmatory run (protocol §5.4). |
| II.7 Each task solvable | Met | The oracle solves 185/185 at `max_steps=3`. |
| II.8 Oracle solver included | Met | `agentrun_v2/benchmark/oracle.py`. |
| II.9 Free of exploitable vulnerabilities | Partial | The known exploits are hedging, listing and empty answers. The always-abstain agent passes the false-premise tasks (5.4%), which is inherent to an abstention task. |

## III. Benchmark reporting

| Item | Status | Evidence / gap |
|---|---|---|
| III.1 Open source | Met | The code, environment and dev split are public. The test split is sealed until the confirmatory run, then released. |
| III.2 Evaluation harness | Met | `scripts/run_v2_eval.py`, `scripts/score_v2.py`. |
| III.3 Contamination measures | Met (embedding check pending) | Sealed test split with a secret seed; exact, template and TF-IDF leakage checks; the sentence-embedding check is pending. |
| III.4 Plans to update tasks | Partial | The generator can draw a fresh pool from a new seed. No update schedule is committed. |
| III.5 Construct stated | Met | Protocol §1 and §3. The tool-necessity labels separate convention from capability. |
| III.6 Evaluation subject stated | Met | The subject is the model plus adapter inside one fixed agent loop, parser and environment. |
| III.7 Steps to prevent and correct flaws | Met | This audit, the gates in `seal.py`, and unit tests for every checker rule. |
| III.8 Qualitative discussion of unavoidable flaws | Met | Protocol §9. |
| III.9 Quantitative analysis of flaw impact | Planned | The pattern-graded audit, with R2 reported both with and without those tasks if the checker disagrees with humans on more than 10% of items. |
| III.10 Statistical significance | Planned | Protocol §7. The primary estimator is a task-level bootstrap of the seed-averaged difference; the mixed-effects model is a sensitivity analysis; Holm correction covers the two confirmatory hypotheses. |
| III.11 Guidance on interpreting flawed results | Partial | Protocol §9 and the 2×2 reporting. |
| III.12 Non-AI baseline (e.g. human) | Not met | Optional: a human solves the dev split. Not scheduled. |
| III.13 Trivial-agent baseline | Met | Four trivial agents are recorded in `SEAL.json`. |
