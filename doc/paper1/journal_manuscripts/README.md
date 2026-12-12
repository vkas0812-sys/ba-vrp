# Paper 1 — Publication-Grade Q1/Q2 Journal Manuscript Drafts

This directory contains three full-length, two-column LaTeX manuscripts and compiled camera-ready PDF drafts synthesized from the Single Source of Truth (SSOT) mathematical formulations, Lean 4 formal proofs, and verified experimental datasets in `ba-vrp` (`PR #53`).

To eliminate duplicate binary PNG files in version control, all three `.tex` sources reference the canonical 300-DPI thesis and benchmark figures directly via LaTeX `\graphicspath`:
- `../../thesis/chapters/01_introduction/figures/`
- `../../thesis/chapters/02_related_works/figures/`
- `../../thesis/chapters/03_methodology/figures/`
- `../../thesis/chapters/04_solution_development/`
- `../../thesis/chapters/05_results/`
- `../../../experiments/full_operational_vrp_benchmark/results/`

## Manuscript Matrix

| File | Target Journal (Ranking) | LaTeX Class & Citation Style | Positioning Angle | Pages | Contents |
| :--- | :--- | :--- | :--- | :---: | :--- |
| `01_CAIE_Elsevier_Sample.pdf` | *Computers & Industrial Engineering* (**CAIE**, Elsevier Q1) | `cas-dc.cls` + `cas-model2-names.bst` (Harvard Author–Year) | Closed 9-constraint feed-mill systems model (`G1`–`G9`), 3-tier solver spine (`n=8..600`), CPLEX/Gurobi 5-solver & `55/55` QOBLIB, `B0`–`B5` Price of Biosecurity | **15** | Highlights + 7 sections, 13 eqs, 3 algs, 7 tables, 9 figs, 27 refs |
| `02_ESWA_Elsevier_Sample.pdf` | *Expert Systems with Applications* (**ESWA**, Elsevier Q1) | `elsarticle.cls` (`5p,twocolumn`) + `elsarticle-harv.bst` (APA Author–Year) | Intelligent DSS under neutrosophic uncertainty (`SVNS -> TFN`), Nguyen (1978) vs. Lean 4 Theorem 11, `50,000 x 8` Monte Carlo (`76.8M` draws), 27 Lean 4 proofs, Hybrid `n=20..25`, `StrictDom` `n=400..600` | **14** | Highlights + 7 sections, 11 eqs, 2 algs, 7 tables, 9 figs, 27 refs |
| `03_JIPE_TaylorFrancis_Sample.pdf` | *Journal of Industrial and Production Engineering* (**JIPE**, Taylor & Francis Q1/Q2) | Authentic T&F JIPE layout + `vancouver.bst` (NLM `[1]`) | Direct extension of multi-depot animal-feed VRP (*Sessomboon et al., 2025*) to ASF biosecurity, Vietnam 3F/smallholder sector, `G1`–`G9`, `StrictDom` dispatch, 3-regime managerial SOP | **10** | Masthead + 7 sections, 9 eqs, 2 algs, 7 tables, 8 figs, T&F back-matter, 27 refs |

## Rebuilding Locally

Requires TeX Live (`pdflatex`, `bibtex`, `cas-dc.cls`, `elsarticle.cls`, `adjustbox`, `placeins`, `tcolorbox`, `xurl`) and `poppler` (`pdfinfo`):

```bash
make -C doc/paper1/journal_manuscripts all
make -C doc/paper1/journal_manuscripts clean
```
