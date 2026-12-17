# Paper 2 — Evidence-Basis Arbitration (Overleaf project, TMLR template)

*Evidence-Basis Arbitration for Conflicting Persistent Memory in Small Tool-Using Agents:
A Pre-registered Evaluation of Gated Enforcement*

## Three documents in one project

| File | What it builds | When to use it |
|---|---|---|
| `main.tex` | Anonymous paper (30 pp) | **TMLR submission.** Overleaf opens this one by default. |
| `supplementary.tex` | Anonymous supplement (9 pp) | Upload as the separate supplementary PDF |
| `main_preprint.tex` | Same paper with authors shown | arXiv or preprint. Fill in the `\author{...}` block first. |

To build a different document, open **Menu → Main document**, pick the file, and click **Recompile**.

## Import into Overleaf

1. **New Project → Upload Project**, and select `Paper2_EvidenceBasisArbitration_TMLR.zip`.
2. **Menu → Compiler: pdfLaTeX.** BibTeX runs automatically.
3. Click **Recompile**.

## Why the figures are PDFs (Overleaf free-plan time limit)

When all 9 TikZ/PGFPlots figures were drawn on every compile, the project exceeded Overleaf's free compile time
("Your project needs more compile time"). Each figure is now pre-rendered to a vector PDF in `figures/rendered/`,
and `main.tex` no longer loads TikZ or PGFPlots. The layout is unchanged: all 76 labels get the same numbers and
land on the same pages as in the original build.

**To edit a figure,** change `figures/tikz_source/figN_*.tex`, which is the original TikZ code. Re-render it on a
machine with TeX by adding `\usetikzlibrary{external}\tikzexternalize[prefix=rendered/]` and the four TikZ/PGFPlots
preamble lines back to a copy of `main.tex`, then compiling with `-shell-escape`. Text in the captions can be
edited directly in `figures/figN_*.tex` without re-rendering anything.

## Layout

| Path | Contents |
|---|---|
| `tmlr.sty`, `tmlr.bst`, `fancyhdr.sty` | Official TMLR template files, unmodified |
| `sections/` | 17 section files that `main.tex` inputs |
| `figures/figN_*.tex` | Figure environments with captions; each includes `figures/rendered/figN_*.pdf` |
| `figures/rendered/` | The 9 figures as pre-rendered vector PDFs |
| `figures/tikz_source/` | The original TikZ/PGFPlots code for each figure (not compiled by Overleaf) |
| `figures/palette_colors.tex` | Colour definitions the paper uses; `palette.tex` adds the TikZ styles for the sources |
| `figures/data/` | Plotted values, with `PROVENANCE.txt` |
| `tables/` | 8 typeset tables |
| `supplementary/` | The three long tables that `supplementary.tex` inputs |
| `references.bib` | 37 entries, all cited |

## Before you submit

- `main.tex` must stay anonymous. Don't add `[preprint]` or `[accepted]` to `\usepackage{tmlr}`, and don't add
  names, an institution, or a GitHub or Zenodo link that identifies you.
- For the camera-ready version, change `main.tex` to `\usepackage[accepted]{tmlr}` and fill in the author block.

## Difference from the repository source

These sources are byte-identical to
`research/AGENTRUN_PUBLICATION_2026/PHASE5_PUBLICATION/submission/`, which is checked by `SOURCE_MANIFEST.sha256`,
with two exceptions:

1. The supplement now sits at the project root as `supplementary.tex`. Its `\input` paths point to
   `figures/palette_colors` and `supplementary/tab_s_*`, so that it compiles inside a single Overleaf project.
2. The figures are pre-rendered PDFs (see above). In each `figures/figN_*.tex`, the `tikzpicture` block was
   replaced by one `\includegraphics` line. In the three `.tex` roots, the TikZ/PGFPlots preamble lines were removed
   and `figures/palette` was replaced by `figures/palette_colors`. No text, caption, number or table changed.
