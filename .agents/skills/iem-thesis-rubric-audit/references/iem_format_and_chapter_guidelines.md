# IEM-IU Official Thesis Format, Assessment & Chapter Guidelines (`03/2023` & `10/2023` Template)

> **Canonical Formatting & Structural Standard (`vkas0812-sys/ba-vrp`)**  
> Standardized from two official **School of Industrial Engineering and Management (IEM — International University, VNU-HCMC)** documents:
> 1. **`IEM-IU Thesis Guidelines (Updated-03/2023)`** (including all 14 binding sections, Appendices A–M, `Table 1` Assessment Scheme, and 18 embedded Margin Comments).
> 2. **`Thesis_format_template.docx (10/2023)`** (`doc/thesis/templates/Thesis_format_template.docx`, authored/revised by Dean Assoc. Prof. Dr. Nguyễn Văn Hợp — OOXML styles, page geometry, and embedded authoring directives).
>
> Companion to [iem_advisor_rubric.md](iem_advisor_rubric.md) (which holds the 100-point Midway & Final Defense grading rubrics and Dr. Hà Thị Xuân Chi's VRP methodology standards).

---

## 1. Official IEM-IU 3-Stage Assessment Scheme (`Table 1`)

| Assessment Stage | Component | Weight / Threshold | Grading Instrument |
| :--- | :--- | :---: | :--- |
| **A1. Proposal Assessment** | `A1.1` Proposal Report | `> 50%` (Pass) | Advisor / Proposal Rubric |
| | `A1.2` Proposal Presentation | `> 50%` (Pass) | Proposal Committee |
| **A2. Midterm Assessment** | `A2.1` Midterm (Midway) Report | `> 50%` (Pass) | Midway Rubric (`20–40–30–10 = 100 pts`) |
| **A3. Final Defense Assessment** | `A3.1` Advisor Evaluation | **20%** | Final Defense Rubric (`10–10–30–35–5–10 = 100 pts`) |
| | `A3.2` Reviewer Evaluation | **20%** | Final Defense Rubric (`100 pts`) |
| | `A3.3` Defense Committee Evaluation | **60%** | Final Defense Rubric (`100 pts`) |

- **Academic Integrity & Workload:** Zero plagiarism/cheating; full coverage across all 6 chapters; mandatory attendance before and after Midway. *(Individual Master's Thesis: single author owns all sections; teamwork task-allocation table applies only to team undergraduate theses.)*

---

## 2. Official 14-Part Binding Sequence & Pagination (`Appendices A–M`)

| # | Section | Ref. Appendix | Page Numbering & Formatting Rule |
| :-: | :--- | :---: | :--- |
| 1 | **Front Cover** | `Appendix A` | **Blue hardcover for Master's theses** (Dark green for Bachelor's). Includes VNU-HCMC / IU / IEM School header, **ALL CAPS Title**, full degree title (`Master of Engineering in Logistics and Supply Chain Management`), **ALL CAPS Student Name**, Student ID, **ALL CAPS Advisor Name**, `Ho Chi Minh City, Vietnam`, and **`Month Year` with NO comma** (e.g., `September 2026`). Unnumbered. |
| 2 | **Inside Cover** | `Appendix B` | Same metadata as Front Cover on standard paper. Unnumbered. |
| 3 | **Approval Letter** | `Appendix C` | Title, author, degree, `Month Year` (no comma), plus signature blocks: *Signature of Student*, *Certified by Thesis Advisor*, *Approved by Dean of IEM School*. Unnumbered. |
| 4 | **Abstract** | `Appendix D` | Starts lowercase Roman pagination (`i, ii, iii...`) bottom-center. Heading `Abstract` centered, bold, own page. Length: **`300–500 words`**, left-justified (unindented), covering *topic/problem, sources/methodology, key results, and implications*. Avoid citations unless essential; define any uncommon abbreviations on first mention. Followed immediately by **`Keywords:` (maximum 5 keywords**, American spelling, avoid general/plural terms and compound phrases with `'and'` or `'of'`). |
| 5 | **Acknowledgements** | `Appendix E` | Optional; own page, centered bold heading, concise & respectful. Roman pagination. |
| 6 | **Table of Contents** | `Appendix F` | Auto-generated from Word Heading styles (`Heading 1–3`) — never manually typed. Must match body headings 1-to-1; zero `XXX` placeholders under Appendices. Roman pagination. |
| 7 | **List of Tables** | `Appendix G` | Own page, centered bold heading, auto-generated from `Table` captions (`Table X.Y. ...`). Roman pagination. |
| 8 | **List of Figures** | `Appendix H` | Own page, centered bold heading, auto-generated from `Figure` captions (`Figure X.Y. ...`). Roman pagination. |
| 9 | **List of Abbreviations** | `Appendix I1` | Own page (fit on one page); list and expand abbreviations without numbering entries. Roman pagination. |
| 10 | **List of Symbols** | `Appendix I2` | Own page (fit on one page); list and define all mathematical notations/symbols without numbering entries. Roman pagination. |
| 11 | **Main Text (`Ch. 1–6`)** | `Appendix J` | Resets to **Arabic numerals (`1, 2, 3...`)** centered at bottom of every page. |
| 12 | **References** | `Appendix K` | Starts on a new page immediately after Ch. 6; continuous Arabic pagination. Alphabetized by first author surname (chronological + `a, b, c` suffix for same-author/same-year); **APA style**; **100% bidirectional 1-to-1 match** between in-text citations and reference list. |
| 13 | **Appendices (`A, B, ...`)** | `Appendix L` | New page; ordered as first referenced in main text; `Heading 1` with descriptive title (replace any `XXX`). Separate numbering: `Eq. (A.1)`, `Table A.1`, `Fig. A.1` (then `B.1`, etc.). Continuous Arabic pagination. |
| 14 | **Back Cover & Spine** | `Appendix M` | Left-hand binding; spine prints graduation year, school, department, Master degree, thesis title, and author name. |

---

## 3. Typography, Layout & Reconciliation (`Guidelines 03/2023` vs. `Template 10/2023`)

Because minor legacy discrepancies exist between the written `03/2023` IEM Guidelines and the `10/2023` Word template shell (`doc/thesis/templates/Thesis_format_template.docx`), `ba-vrp` enforces the following canonical resolution:

| Formatting Parameter | `Guidelines (03/2023)` | `Template Shell (10/2023)` | Canonical `ba-vrp` Build Rule (`build_thesis.py` / `build_thesis_latex.py`) |
| :--- | :--- | :--- | :--- |
| **Paper Size** | A4 (`210 × 297 mm`) | A4 (`210 × 297 mm`) | **A4 (`210 × 297 mm`)** portrait across all sections. |
| **Body Font & Size** | **Times New Roman, `13 pt`** | Legacy prose mentions `12 pt` (`Normal` `12 pt`, `BodyText` `13 pt`) | **Times New Roman, `13 pt`**, black (`#000000`) — `build_thesis.py` explicitly overrides template styles to obey `03/2023` Guidelines. |
| **Heading Font & Size** | **Times New Roman, `14 pt`** (Chapter centered) | XML `Heading 1–4` defaulted to `Arial` (`14/13 pt`) | **Times New Roman, `14 pt` bold**, black (`Heading 1` centered; built-in numbering stripped because Markdown carries `1.1`, `1.1.1`). |
| **Line Spacing & Density** | **`1.5` or `2.0`** (`>= 25` lines/page; double space below chapter title) | `thesis-bodytext` double-spaced | **`1.5` line spacing** (IEM standard) with clean paragraph spacing and no manual blank-line hacks. |
| **Margins (cm)** | Top `2.5`, Bottom `2.5`, Left `3.0`, Right `2.0` (footer `1.5 cm` bottom-center) | Top `2.5`, Bottom `2.5`, Left `3.7` (binding), Right `2.5` (footer `1.27–1.88 cm`) | Both `build_thesis.py` (DOCX) and `build_thesis_latex.py` (XeLaTeX PDF) enforce the official **`03/2023` IEM A4 margins (`Top 2.5, Bottom 2.5, Left 3.0, Right 2.0 cm`)**, `13 pt` Times New Roman body (`14 pt` bold headings), and `1.5` line spacing. |
| **Abstract Word Count** | **`300–500 words`** | Legacy boilerplate mentions `200–250 words` | **`300–500 words`** (official `03/2023` regulation) + **`<= 5` keywords**. |

---

## 4. Detailed Writing, Equation, Table, Figure & Appendix Rules

1. **Equations (`Guidelines P055`, `Template P148`):**
   - Number every displayed equation sequentially or by chapter — e.g., `(1)` or `(4.1)` — centered/indented with the right-aligned number in parentheses (converted to native Word OMML equations by `build_thesis.py`).
2. **Tables (`Guidelines P059–P068`, `Template P152–P153`, Margin Comment):**
   - Place as close as possible after first in-text cross-reference (`Table X.Y`).
   - **Caption ABOVE table**, **center-aligned**, with **`Table X.Y`** bolded followed by a self-contained descriptive title; place source notes/comments **under** the table.
   - Use clean horizontal-rule academic styling (`Table Simple 1` / LaTeX `booktabs`); all table text must be typed (never scanned screenshots).
3. **Figures (`Guidelines P059–P068`, `Template P155–P156`, Margin Comment):**
   - **Caption BELOW figure**, **center-aligned**, with **`Figure X.Y`** bolded; source notes under caption.
   - **Resolution & Format Gate:** **`> 300 dpi` (preferably `600 dpi`)**; use lossless `.png`, `.svg`/PDF vector, or `.emf` — **avoid `.jpeg`** for technical plots, flowcharts, and network diagrams.
   - **Copyright Gate:** Never paste third-party copyrighted figures into Ch. 1–2 without explicit copyright permission (citation alone is insufficient); redraw or generate original project figures.
4. **Footnotes (`Guidelines P056–P058`):**
   - Superscript numbering resetting per chapter, separated from body text by a bottom horizontal rule.
5. **Appendices (`Guidelines P031` & Comment, `Template P192`):**
   - *"Appendices do not speak for themselves."* Every Appendix (`Appendix A`, `Appendix B`...) MUST:
     1. Be explicitly **cross-referenced in the main chapters** (listed in the order first referenced).
     2. Begin with a brief **introductory paragraph** explaining what the material is and how it supports the thesis.
     3. Replace any template `XXX` placeholder with a real title and use Appendix-prefixed numbering (`Eq. (A.1)`, `Table A.1`, `Fig. A.1`).

---

## 5. Official IEM-IU 6-Chapter Authoring Directives (`Guidelines P295–P398` + `Template P102–P179`)

- **Manuscript-Based Master's Thesis Rule (`Template P116`):** Chapters derived from peer-reviewed journal manuscripts (such as Paper 1 `BA-VRP`) are explicitly accepted when the Master's candidate is principal author, provided the dissertation still delivers cohesive **Introduction**, **Literature Review**, and **Overall Conclusions & Recommendations**.
- **Chapter 1 — Introduction:**
  - `1.1 Background` (*Why study?*), `1.2 Problem Statement` (*Gap & need*), `1.3 Objectives` (**Must state OUTCOMES — what is achieved/minimized/discovered — NEVER procedural tasks** like "solve equations" or "run experiments"; identify beneficiaries, expected scientific contributions, and design requirements), `1.4 Scope & Limitations` (*controllable inclusion/exclusion boundaries, data sources/timeframe, model assumptions vs. uncontrollable limitations*).
- **Chapter 2 — Related Works:**
  - `2.1 Overview / Theoretical Foundations`, `2.2 Literature Review` (**minimum `10` cited references AND at least `50%` published within the last 5 years**; classify & synthesize existing approaches, identify gaps, establish design concepts), `2.3 Key References / Candidate Solution Methods` (*detailed comparison of similarities and differences vs. this thesis*).
- **Chapter 3 — Methodology:**
  - `3.1 Approaches Comparison & Selection` (*strengths/weaknesses + qualitative/quantitative rationale aligned to objectives*).
  - `3.2 Proposed System Design / Conceptual Design` (*Inputs → Process → Outputs of the **system being designed** — explicitly **NOT** the administrative procedure of writing the thesis; justify techniques and quality-assurance/verification checks*).
- **Chapter 4 — Solution Development:**
  - `4.1 Mathematical Model / Prototype Formulation` (*parameters, assumptions, constraints, numbered equations*).
  - `4.2 Solution Development / Algorithm` (**construct a small worked numerical solution** illustrating the model before full-scale implementation; verify feasibility against domain/operational standards).
- **Chapter 5 — Result Analysis:**
  - `5.1 Experimental Design` (*pre-planned objective hypothesis/counterfactual test protocol*).
  - `5.2 Result Illustration, Validation & Efficiency` (*independent validation & computational efficiency*).
  - `5.3 Result Analysis` (*controlled one-at-a-time / multi-run **Sensitivity Analysis** holding other parameters constant; **topic-specific** economic, social, and environmental impacts — **never generic boilerplate**; recommended operational solution*).
- **Chapter 6 — Conclusions:**
  - **Synthesis only — no new data or unanalyzed findings.** Discuss how results resolve the research problem and extend literature, distinguish probable vs. improbable societal implications, and ground future-research recommendations directly in stated limitations.
