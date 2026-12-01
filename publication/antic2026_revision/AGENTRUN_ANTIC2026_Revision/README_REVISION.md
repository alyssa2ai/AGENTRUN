# ANTIC 2026 revision package (DRAFT, 2026-12-01)

**Build:** `pdflatex main`, then `bibtex main`, then `pdflatex main` twice. Upload this folder's zip to Overleaf and set `main.tex` as the main document.

## Markup

| Marker | Meaning | What you do |
|---|---|---|
| `\rev{...}` (blue) | Text that changed in the revision | Wrap your own new or changed sentences in it, as the conference requires |
| `\authornote{...}` (red) | A place where **you** must write text | Each one also prints `AUTHOR-TODO` in `main.log`. Delete every marker before submitting |
| `\authorcaption{...}` (red) | A caption for you to write | The factual content for it is in the comment at the top of each `tables/*.tex` file |

The conference rule bans AI- or machine-generated content in the manuscript. So the prose and captions are left to you. Only the following were produced by script, from result files:
- numbers;
- tables;
- figures;
- mechanical changes:
  - title (your own proposed wording);
  - full task names (`adversarial_false_premise`, not `adv_…`);
  - Table 5 replaced by the per-turn table;
  - colour macros.

## Generated files (do not edit numbers by hand)

**Regenerate** with `antic_2026_revision/analysis/make_latex_tables.py`.

**Tables:**

| File | Contents |
|---|---|
| `tables/tab_repeated.tex` | Repeated runs: reruns plus controlled D35/D46 |
| `tables/tab_paired.tex` | Exact McNemar tests: historical, then reruns, then matched training |
| `tables/tab_heldout.tex` | 24-task held-out set |
| `tables/tab_turns.tex` | Tool calls per turn (replaces the old Table 5) |
| `tables/tab_census.tex` | Tasks requiring each tool; E4 flips |
| `tables/tab_parser.tex` | Malformed-output behaviour of both parsers and the client re-parse |

**Figures:**

| File | Contents |
|---|---|
| `figures/fig_r1_repeated_counts.pdf` | New figure |
| `figures/fig3_task_matrix.pdf` | Regenerated with full task names |

## Pending before final

- **Lane B tail:** the last 3 controlled runs and the D35_seed42 parser-isolation pair. They were not synced when the HPC network dropped. Runs are deterministic, so the numbers are not expected to change. Regenerate the tables once they arrive.
- **Page count:** currently 16 pages with red markers. Your new text will add some length, and the target is ≤ 15 (maximum 18). Related Work (about 1 page) and the Introduction are the places the decision e-mail suggests trimming.
- **Front matter:** confirm the author list, affiliations and e-mails against Meteor, and decide on the AI-use statement.
