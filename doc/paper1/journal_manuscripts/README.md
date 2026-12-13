# Paper 1 — Publication-Grade Q1/Q2 Journal Manuscript Drafts & Blind Submission Packages

This directory contains three full-length, publication-grade LaTeX manuscripts (`camera_ready` + anonymized double-blind `submission/` packages) synthesized from the Single Source of Truth (SSOT) mathematical formulations, 27 Lean 4 core formal theorems (`0 sorry`), and verified experimental datasets in `ba-vrp` (`PR #53` + `PR #54`).

To eliminate duplicate binary PNG files in version control, all `.tex` sources reference canonical 300-DPI thesis and benchmark figures directly via LaTeX `\graphicspath`:
- `./` (for CAIE's dedicated visual graphical abstract [`graphical_abstract_caie.png`](graphical_abstract_caie.png))
- `../../thesis/chapters/01_introduction/figures/`
- `../../thesis/chapters/02_related_works/figures/`
- `../../thesis/chapters/03_methodology/figures/`
- `../../thesis/chapters/04_solution_development/`
- `../../thesis/chapters/05_results/`
- `../../../experiments/full_operational_vrp_benchmark/results/`

## Manuscript & Submission Package Matrix

| File | Target Journal (Ranking) | LaTeX Class & Citation Style | Positioning Angle | Pages | Audit & Verification |
| :--- | :--- | :--- | :--- | :---: | :--- |
| `01_CAIE_Elsevier_Sample.pdf` | *Computers & Industrial Engineering* (**CAIE**, Elsevier Q1) | `cas-dc.cls` + `cas-model2-names.bst` (Harvard Author–Year) + Graphical Abstract | Closed 9-constraint feed-mill systems model (`G1`–`G9`), 3-tier solver spine (`n=8..600`), CPLEX/Gurobi 5-solver & `55/55` QOBLIB, `B0`–`B5` Price of Biosecurity | **17** | `0 FAIL / 0 WARN`, `100.0/100 SUBMISSION_READY` (`48` refs) |
| `02_ESWA_Elsevier_Sample.pdf` | *Expert Systems with Applications* (**ESWA**, Elsevier Q1) | `elsarticle.cls` (`5p,twocolumn`) + `elsarticle-harv.bst` (APA Author–Year) | 4-Layer Intelligent DSS under neutrosophic uncertainty (`SVNS -> TFN`), Nguyen (1978) vs. Lean 4 Theorem 11, `50,000 x 8` Monte Carlo (`76.8M` draws), Hybrid `n=20..25`, `StrictDom` `n=400..600` | **18** | `0 FAIL / 0 WARN`, `100.0/100 SUBMISSION_READY` (`48` refs) |
| `03_JIPE_TaylorFrancis_Sample.pdf` | *Journal of Industrial and Production Engineering* (**JIPE**, Taylor & Francis Q1/Q2) | Authentic T&F JIPE masthead (`multicols`) + `vancouver.bst` (NLM `[1]`) | Extension of multi-depot animal-feed VRP (*Sessomboon et al., 2025*) to ASF biosecurity, Vietnam 3F/smallholder sector, `G1`–`G9`, `StrictDom` dispatch, 3-regime managerial SOP | **18** | `0 FAIL / 0 WARN`, `100.0/100 SUBMISSION_READY` (`47` refs) |

### Double-Blind Submission Packages (`submission/`)
Generated deterministically via [`build_blind_submission.py`](build_blind_submission.py) for portal upload:
- `submission/01_CAIE_Elsevier_Sample_BlindSubmission.pdf` + `submission/01_CAIE_Elsevier_Sample_TitlePage.pdf`
- `submission/02_ESWA_Elsevier_Sample_BlindSubmission.pdf` + `submission/02_ESWA_Elsevier_Sample_TitlePage.pdf`
- `submission/03_JIPE_TaylorFrancis_Sample_BlindSubmission.pdf` + `submission/03_JIPE_TaylorFrancis_Sample_TitlePage.pdf`

## Rebuilding & Auditing Locally

Requires TeX Live (`pdflatex`, `bibtex`, `cas-dc.cls`, `elsarticle.cls`, `adjustbox`, `placeins`, `tcolorbox`, `xurl`), `poppler` (`pdfinfo`), and `journal-paper-author-audit` scripts:

```bash
# Build 3 camera-ready PDFs + check ZERO_ERR
make -C doc/paper1/journal_manuscripts all

# Generate & build 3 double-blind submission PDFs + 3 Title Pages
make -C doc/paper1/journal_manuscripts submission

# Run strict 11–12 gate verification & 100-pt audit across all 6 deliverables
make -C doc/paper1/journal_manuscripts verify-all

# Clean LaTeX auxiliary intermediates while keeping .tex & .pdf deliverables
make -C doc/paper1/journal_manuscripts clean
```

Consolidated verification and audit results across all six deliverables are logged in [`JOURNAL_AUDIT_REPORT.md`](JOURNAL_AUDIT_REPORT.md).
