# Manuscript revision checklist (factual; you write the prose)

**Source:** `publication/antic2026_submission/AGENTRUN_ANTIC2026_Overleaf/main.tex`, identical to `overleaf/main.tex`. Line numbers refer to that file as of 2026-12-01.

**Status keys:**
- **[CAN DO NOW]**: the evidence already exists.
- **[AFTER GPU]**: depends on experiments A, B, D or E.
- **[AUTHOR]**: needs a decision or information only you have.

## Front matter

| Line | Item | Fact or evidence | Status |
|---|---|---|---|
| 20–21 | Title and running title | R1 asks for "small" or "toy". Your option is "...in a 7B Tool-Using Agent on a Small Benchmark". | AUTHOR |
| 23–26 | Authors, affiliation, e-mail | Only one author is listed. The portal record for Paper 347 is Dr. Chittaragi's. Order, affiliations, country, e-mails and corresponding author must match Meteor. | AUTHOR |
| 31 | Abstract | **(a)** "does not isolate the parser": update with the client-matched E4 result. **(b)** "A retrained adapter (V2)…passed all 23": add the held-out result, or soften as R1.4 asks. **(c)** "single run": update with the repeat counts. | AFTER GPU |
| 33 | Keywords | Optional: add "reproducibility". | AUTHOR |

## Methods

| Line | Item | Fact or evidence | Status |
|---|---|---|---|
| 79 | Turn definition | `steps_taken` counts the final-answer turn. Calls returned in one turn are all executed before the next turn. The budget is m=3 model turns. | CAN DO NOW |
| 84 | Predicate counts | 15/7/1 verified. Add the pointer to the secondary scoring version `legacy23-av1`. | CAN DO NOW |
| 79 / Table 1 | Search census (R4.M3) | 7/23 tasks require `web_search` and 7/23 require `get_weather`; `tables/hist_stats.json` lists them. | CAN DO NOW |
| 116 | Seeds | See EVIDENCE_MATRIX D1. The V2 run used the Trainer default seed=42, applied after LoRA init. V1 is unknown. | CAN DO NOW |
| 116 | Optimizer | The 8-bit claim is supported by the size of `optimizer.pt` (D1). `args.optim` reads `adamw_torch_fused` but was ignored. | CAN DO NOW |
| 116 | Controlled retraining | New subsection or paragraph: D35 vs D46 under one recipe, seeds 42/1/2. | AFTER GPU |
| 134 | Table 2, "Random seed: not set / not set" | Correct it to: V2 = Trainer default 42 (from saved args; LoRA init unseeded), V1 = not recorded. Add columns for the matched arms. | CAN DO NOW / AFTER GPU |
| 142 | Parser description | Replace "nested arguments" with the exact limitation in EVIDENCE_MATRIX D3. Cite `tables/parser_behaviour.md` (R4.minor5). State that ft_agent's client re-parse recovers the unclosed single-call case under both parsers. | CAN DO NOW |
| 147 | E4 description | Keep the historical E4 as is. Add `E4_client_matched` as a new, separately named condition. | AFTER GPU |
| 160 | Table 4 (conditions) | Add columns: Base/V1/E4cm/V2 reruns. Columns: L40 hardware, run date 2026-12-0x, frozen fixtures, full traces. | AFTER GPU |
| 177 | "No experiment was re-run … client-matched E4 … has not been performed" | **Must be changed**, because new experiments are being run. Separate the historical evidence from the new evidence. | AFTER GPU |
| — | New: frozen tools | Fixtures are new captures from 2026-12-01. The September responses are not recoverable beyond 200-character previews. | CAN DO NOW |

## Results

| Line | Item | Fact or evidence | Status |
|---|---|---|---|
| 184–208 | Table 3 | Keep the historical rows unchanged. Add a new block: per condition, the counts over runs, mean [min, max], pass^k, and McNemar on majority outcomes. Mark that the units are tasks. | AFTER GPU |
| 190 | Fig. 2 caption, "from one run each" | Keep it for the historical figure. New figure `figures/fig_r1_repeated_counts.pdf` shows the repeats. | AFTER GPU |
| 212 | "E4 has no traces" | Still true for the historical E4. `E4_client_matched` has full traces. | AFTER GPU |
| 216–219 | Fig. 3 | Rename `adv_` → `adversarial_`. The source is `figures/src/make_figures.py:171`. Optionally add columns for the new conditions. | CAN DO NOW |
| 222–240 | Table 5 | **(a)** Rename `adv.\_false\_premise`, `adv.\_chained\_search\_calc` and `adv.\_division\_by\_zero` to their full names (R1). **(b)** Show calls per turn: `tables/per_turn_reconstruction.csv` has historical splits (66 unique, 3 with two consistent splits, marked as such), and the new runs have explicit turn logs. **(c)** Caption: "turns used" includes the answer turn. | CAN DO NOW (a, c), AFTER GPU (b, new rows) |

## Failure analysis and discussion

| Line | Item | Fact or evidence | Status |
|---|---|---|---|
| 249 | "it must have issued one call per turn" | This is a forced deduction (budget hit, 3 calls, 3 turns), not an inference. Explain why the passing three-call traces differ: they answered in turn 3 (A7). | CAN DO NOW |
| 255 | Scoring artifacts | Make it concrete: all three conditions answered "Andy Burnham" when the top observation was "Keir Starmer" (av1 FAIL). | CAN DO NOW |
| 257 | Infrastructure / search | Add the search census and the 4/4 overlap with its descriptive probability (0.0040; post hoc). State that the historical E4 records hold no observations, so search content cannot be checked for those flips. | CAN DO NOW |
| 265 | "What E4 does and does not show" | Rewrite with the client-matched result. The code-based prediction (§D3) is that E4cm ≈ V1. Report either way. | AFTER GPU |
| 268 | "What V2 does and does not show" | Add the held-out result and the matched-training result, including the authorship limitation of the held-out set. | AFTER GPU |
| 271 | Practical checks | Unchanged, or note that checks 1–4 were applied in the revision. | AUTHOR |
| 276 | Threats | Update: repeats done (n=?), fixtures frozen but new, L40 vs T4, held-out authorship, schema train/serve mismatch (D4). | AFTER GPU |
| 276 | "are public [11]" | Repo is public (verified). The commit is on a side branch; tag it. The DOI is the preprint. | AUTHOR (tag push needs approval) |
| 281 | Conclusion, "Justified future work is …" | Most of that future work is now done. Update. | AFTER GPU |
| new | Network-technology relevance (R4.minor6) | One scoped sentence, which you write. | AUTHOR |

## Declarations

| Line | Item | Fact or evidence | Status |
|---|---|---|---|
| 288 | AI-use statement | It conflicts with the conference rule against AI or machine-generated content (EVIDENCE_MATRIX E1). The final prose must be yours. Decide the disclosure wording with your supervisor or the chair. | AUTHOR (critical) |
| 255–261 | references.bib `l2026agentrunrepo` | "Commit a4a6976, accessed 9 Oct 2026". Update the access date. If new artifacts are cited, add the new commit or tag. | AUTHOR |

## Formatting and compliance

**Page count:**
- Current PDF: 14 pages (`AGENTRUN_ANTIC2026_Submission.pdf`).
- Target: ≤15 pages; absolute maximum 18.
- Budget: about 1 page of additions at the 15-page target. Make room by trimming related work or the introduction, as the e-mail suggests.
- Re-check after rebuilding.

**Other items:**
- **Highlight revisions in colour.** Formatting help: `\usepackage{xcolor}` and `\newcommand{\rev}[1]{\textcolor{blue}{#1}}` around your changed text.
- **Class file.** It is `llncs` v2.24 (ANTIC-hosted), which is acceptable for CCIS. Keep `splncs04.bst`.
- **Submission files:** the PDF, a ZIP of the LaTeX source with figures, and the response letter.
- **Clean-up.** Remove outdated files from the submission package: older PDFs, `overleaf/` duplicates, and debug files.
- **Similarity index.** Must be under 20% overall and under 5% from any single source. The preprint overlap needs checking (`PREPRINT_OVERLAP_REVIEW.md` exists).
