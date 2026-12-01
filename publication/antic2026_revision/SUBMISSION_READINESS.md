# ANTIC 2026, Paper 347: submission readiness (1 Dec 2026)

**Deadline:** 5 Dec 2026, Meteor portal.

**Verdict:** NOT ready to upload yet.

- **Done:** all experiments, all numbers, the tables, the figures, the LaTeX build and the evidence for every reviewer comment.
- **Missing:** the authors' own writing. The conference forbids AI- or machine-generated content in the paper, so the authors must write the prose themselves.

## Files

| File | What it is | Status |
|---|---|---|
| `AGENTRUN_ANTIC2026_Revision_20261201.pdf` | Revised paper, 16 pages. Revised text is blue; places needing author text are red `[AUTHOR: …]` | Needs author text |
| `AGENTRUN_ANTIC2026_Revision_20261201.zip` | LaTeX source and figures, ready for Overleaf. Builds cleanly from scratch | Needs author text |
| `Response_to_Reviewers_TEMPLATE_20261201.pdf` / `Response_to_Reviewers/response_to_reviewers.tex` | Every reviewer comment quoted, with where it is addressed and the verified evidence | Responses to be written |
| `antic_2026_revision/reviewer_evidence/EVIDENCE_MATRIX.md` | Every number, with its source file | Done |

## Must be done before upload (authors)

1. **Write the text at the red `[AUTHOR: …]` markers and the 7 captions.** Delete every marker afterwards; `main.log` lists any left as `AUTHOR-TODO`. The main places are:
   - abstract;
   - Sect. 3.3 (parser);
   - Sect. 3.5 (revision experiments);
   - Results paragraphs;
   - Sect. 5 (search flips, V2 rerun failure);
   - Discussion;
   - Threats and Conclusion;
   - one sentence on network-technology relevance.
2. **Rethink the narrative, not only the numbers.** The new evidence changes the conclusions:
   - **Parser:** it has no measurable effect.
   - **Matched training:** with matched training, the 11 trajectories do not improve the pass count. The 35-trajectory model does not reproduce V1's regression (22/23, not 18/23).
   - **V2 rerun:** V2 scores 22/23, not 23/23, when rerun on the same stack as Base.
   - **Original V1 weights:** they are lost. The paper must say so and present the parser-isolation substitute.
3. **Correct Table 2, seed row.** For V2, the Trainer default seed 42 was applied after LoRA initialisation. For V1, the seed was not recorded.
4. **Fix the page count:** reduce from 16 to ≤ 15 pages (Related Work and Introduction are the obvious places). 18 is the absolute maximum.
5. **Authors (Dr. Chittaragi to confirm):**
   - the author order shown is Alyssa L, then Nagaratna B. Chittaragi;
   - the corresponding author is not yet marked;
   - all of this must match the Meteor record of Paper 347 exactly.
6. **AI-use statement (end of paper):** it currently says an AI assistant drafted and edited the manuscript, which conflicts with the conference rule. Decide the wording with Dr. Chittaragi and, if needed, the chair.
7. **Artifact availability:**
   - the revision code and results are not public yet (they are on a local git branch);
   - either push and tag them, which the authors must approve, or do not claim they are public;
   - commit `a4a6976` is on a side branch only, so it should be tagged.
8. **Response letter:** write the red "Response" blocks and delete the grey evidence notes.
9. **Withdraw the duplicate submission**, which the committee flagged as identical to Paper 347.
10. **Similarity check:** must be under 20% overall and under 5% from any single source, including the authors' own preprint. Check before upload.

## Upload set (Meteor)

1. Final PDF.
2. Source ZIP: LaTeX files and figures.
3. Response-to-reviewers PDF.
