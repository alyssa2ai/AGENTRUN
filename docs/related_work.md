# Related work matrix (verified 2026-10-15)

Each row was checked against a primary page: ACL Anthology, PMLR, NeurIPS/ICLR proceedings, arXiv or an official repository. "Status" says what was and was not confirmed. Cite papers by their final venue, not by their arXiv version.

## Core comparison

| Work | Venue | What it establishes | Relation to this study | Status |
|---|---|---|---|---|
| Zhu et al., *Establishing Best Practices **in** Building Rigorous Agentic Benchmarks* (arXiv title uses "for"). arXiv 2507.02825 | NeurIPS 2025, Datasets and Benchmarks Track | Agentic benchmarks have task-setup and reward-design flaws. In τ-bench, a trivial agent that returns empty responses succeeds on intentionally impossible tasks. Such flaws can mis-estimate performance by up to 100% in relative terms. Introduces the Agentic Benchmark Checklist (ABC). | Closest prior work on benchmark validity. We audit benchmark v2 against ABC (`docs/abc_audit.md`). Our question is narrower: what fine-tuning learns from a flawed scorer. | Confirmed (proceedings page and abstract) |
| Patil et al., *The Berkeley Function Calling Leaderboard (BFCL): From Tool Use to Agentic Evaluation of LLMs*. PMLR 267:48371–48392 | ICML 2025 | AST-based evaluation of serial and parallel function calls, including abstention and multi-step agentic settings | Our external check uses BFCL `irrelevance`, `live_irrelevance` and `live_relevance`. The gorilla repository is Apache-2.0; the current version is BFCL V4. BFCL grades calls rather than final answers. | Confirmed. No arXiv ID found. |
| Lu et al., *ToolSandbox*. arXiv 2408.04682 | Findings of NAACL 2025, pp. 1160–1183 | Stateful tool execution, a user simulator, and milestone-based evaluation over trajectories | A stateful and conversational alternative. We stay single-turn so that correctness can be checked programmatically. | Confirmed |
| Qian et al., *SMART: Self-Aware Agent for Tool Overuse Mitigation*. arXiv 2502.11435 | Findings of ACL 2025, pp. 4604–4621 | Defines tool overuse as relying on tools "for tasks solvable with parametric knowledge". SFT on SMART-ER reduces tool use and improves accuracy. | Gives us the overuse framing. The original AGENTRUN scorer rewards exactly what SMART calls overuse. | Confirmed |
| Xu et al., *Alignment for Efficient Tool Calling of Large Language Models* | EMNLP 2025 (main), pp. 17776–17792 | SFT on Qwen-2.5-7B and Llama-3.1-8B, about 10k samples per dataset. Reports accuracy and tool-call rate together. A larger share of tool-using SFT data increases tool reliance (§5.3). | Closest prior result on SFT data mix and tool reliance. It uses moderate to large data and no failure-informed versus neutral control. | Confirmed |
| Ross et al., *When2Call: When (not) to Call Tools*. arXiv 2504.18851 | NAACL 2025 (long), pp. 3391–3409 | A benchmark for three choices: call a tool, ask a follow-up, or say the request cannot be answered. Preference optimisation improves over standard fine-tuning. | Related to tool necessity. Its abstention categories parallel our false-premise and unnecessary tasks. | Confirmed |
| Li et al., *Adaptive Tool Use … with Meta-Cognition Trigger (MeCo)*. arXiv 2502.12961 | ACL 2025 (long), pp. 13346–13370 | Fine-tuning-free probing to decide when to call a tool | Background on tool necessity | Confirmed |
| Yao et al., *τ-bench*. arXiv 2406.12045 | ICLR 2025 | Tool–agent–user benchmark scored on final database state; introduces pass^k | Shows a reliability metric across repeated runs; we use seeds instead | Confirmed (proceedings PDF) |
| Qin et al., *ToolLLM* (ToolBench). arXiv 2307.16789 | ICLR 2024 (spotlight) | Large tool-use instruction data built from more than 16,000 real APIs | Scale contrast: we study 35–46 examples | Venue confirmed. Abstract not re-read. |
| Li et al., *API-Bank*. arXiv 2304.08244 | EMNLP 2023 (main), pp. 3102–3116 | Runnable tool-augmented benchmark plus training set | Background | Confirmed |
| Kapoor et al., *AI Agents That Matter*. arXiv 2407.01502 | TMLR 2025 | Accuracy-only agent evaluation is misleading; holdout sets are often inadequate; reproducibility is poor | Motivates the sealed test set and the cost/necessity reporting | Venue confirmed via mlanthology and the author's CV; the OpenReview page was not reachable |
| Dettmers et al., *QLoRA*. arXiv 2305.14314 | NeurIPS 2023 (oral) | 4-bit NF4 fine-tuning with paged optimisers | Training method | Confirmed |

## Statistics

| Work | Citation | Used for | Status |
|---|---|---|---|
| Gwet (2008), *Computing inter-rater reliability and its variance in the presence of high agreement* | Br. J. Math. Stat. Psychol. 61(1):29–48, doi:10.1348/000711006X126600 | AC1. Eq. 38: pe = 1/(Q−1) Σ πq(1−πq), where πq is the mean of the two raters' marginal proportions | Confirmed (author's PDF) |
| Feinstein & Cicchetti (1990), *High agreement but low kappa: I. The problems of two paradoxes* | J. Clin. Epidemiol. 43(6):543–549, doi:10.1016/0895-4356(90)90158-L | Why κ is reported alongside AC1 | Confirmed through a peer-reviewed reference list; primary page not opened |

## Also checked (not cited as core)

These preprints were checked so that the novelty claim is honest:

- Sun et al. 2026, *LLM Agents Already Know When to Call Tools* (arXiv 2605.09252): a probe for tool necessity.
- Li et al. 2026, *Rethinking the Role of Entropy …* (arXiv 2602.02050): SFT raises both accuracy and tool calls on Qwen2.5-7B.
- Laskar et al. 2026 (arXiv 2609.17848): SFT versus RL using 10k–56k examples. It does not report overuse.
- Chen et al. (arXiv 2608.25198): steering tool-call rates.
- Shemla et al. (arXiv 2605.17774): QLoRA on about 1.7k examples. It does not measure tool-call rate.

## Novelty statement (for the write-up)

Prior work shows two things. First, agent benchmarks can mis-score (Zhu et al.; Kapoor et al.). Second, SFT shifts how often models call tools (SMART; Xu et al.; Li et al. 2026).

We found no study that uses a size-matched neutral control to test whether a handful of **failure-informed** fine-tuning examples improve answer correctness on unseen tasks or mainly teach the benchmark's tool-calling convention. Our search was not exhaustive, and very recent preprints may be missing. The write-up should therefore say "we study", not "we are the first".
