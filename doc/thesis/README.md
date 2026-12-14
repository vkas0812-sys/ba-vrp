# BA-VRP Thesis Source (`doc/thesis/`)

IEM-IU Master's Thesis authoring layout for **Paper 1 / Thesis Track: Fixed-Station Biosecurity-Aware Vehicle Routing Problem (BA-VRP)**, wired directly to the audited Single Source of Truth bibliography ([`doc/references/references.md`](../references/references.md) generated from [`doc/references/references.bib`](../references/references.bib)).

Edit **only Markdown** (`front_matter/`, `chapters/`, `appendices/`), then render directly to **IEM Word (`.docx`)** or **LaTeX / XeLaTeX PDF (`.pdf`)** with one command.

## Directory Structure

```text
doc/thesis/
├── AGENTS.md                             # Directory-scoped IEM-IU & Advisor (Dr. Hà Thị Xuân Chi) authoring rules
├── Makefile                              # make check | make docx | make word-pdf | make pdf | make all | make clean
├── front_matter/
│   ├── cover.yaml                        # BA-VRP Master's Thesis cover metadata
│   ├── abstract.md
│   └── acknowledgements.md
├── chapters/
│   ├── 01_introduction/chapter_01_introduction.md
│   ├── 02_related_works/
│   │   ├── chapter_02_related_works.md           # Q1 Table 2.1 (14 studies), 4 Gaps & Table 2.2 (Sessomboon 2025, Wang 2023 & Ghosh & Roy 2023 vs. BA-VRP)
│   │   ├── table_2_1_literature_comparison.tex   # Publication-grade LaTeX Table 2.1 (14 studies taxonomy)
│   │   └── table_2_2_key_paper_comparison.tex    # Publication-grade LaTeX Table 2.2 (3 Core VRP Key Papers vs. BA-VRP)
│   ├── 03_methodology/
│   │   ├── chapter_03_methodology.md                 # Includes Table 3.1 (ε-constraint) & Table 3.2 (Where–What–How–How Many)
│   │   ├── table_3_1_eps_constraint_comparison.tex   # Publication-grade LaTeX Table 3.1 (ε-constraint comparison)
│   │   ├── figures/fig_3_1_research_framework.png    # Monochrome ISO 5807 vertical spine (+ .pdf / .tex vector source)
│   │   └── supplementary_figures/                    # 22 supplementary OR-journal & systems-design figure alternatives + README.md
│   ├── 04_solution_development/
│   ├── 05_results/chapter_05_results.md
│   └── 06_conclusions/chapter_06_conclusions.md  # Includes Section 6.4 Companion Paper 2 Extension (BA-LRP)
├── appendices/appendix.md
├── templates/Thesis_format_template.docx
├── scripts/
│   ├── build_thesis.py                   # Markdown + IU template -> Word DOCX (OMML math) + optional Word IU PDF
│   └── build_thesis_latex.py             # Markdown -> canonical .tex -> XeLaTeX PDF (A4 IEM margins)
└── output/                               # Generated .docx / .tex / .pdf (gitignored)
```

## One-Command Build & Advisor Rubric Audit

```bash
make -C doc/thesis check
make -C doc/thesis all       # -> BA_VRP_Master_Thesis.docx + BA_VRP_Master_Thesis_IU_Word.pdf (when Word/LibreOffice installed) + canonical XeLaTeX BA_VRP_Master_Thesis.pdf
make -C doc/thesis word-pdf  # -> Build IU DOCX and strictly export BA_VRP_Master_Thesis_IU_Word.pdf via Word/LibreOffice

# Run 25-gate IEM-IU & OR/VRP Referee rubric & scope audit
python3 .agents/skills/iem-thesis-rubric-audit/scripts/audit_thesis_rubric.py --thesis-dir doc/thesis --referee
```
