# IEM-IU & Advisor (Dr. Hà Thị Xuân Chi) Thesis Standard & Evaluation Rubric

> **Canonical Reference Standard (`vkas0812-sys/ba-vrp`)**  
> Distilled and standardized from **Dr. Hà Thị Xuân Chi's** thesis supervision workbook (*Research Guideline, Journal Paper Summary Matrix, Proposal/Methodology Blueprint, Midway Evaluation Form, and Final Thesis Evaluation Form*), reconciled with **IEM-IU (VNU-HCMC) Master's Thesis Format Regulations** and the `BA-VRP` Advisor/Committee Review Log (`R1`–`R4` in root [`README.md`](../../../../README.md)).  
> **Sanitization & Privacy Notice:** All undergraduate student PII, internal administrative contact lists, spreadsheet formula artifacts, and non-compliant external download links from the raw workbook are permanently excluded from this standard.

---

## 1. Official Quantitative Evaluation Rubrics (100-Point Scales)

### 1.1 Midway Thesis Evaluation Rubric (`100 Points`)

Used for proposal / mid-term progress review. Notice that **Method Development (`40 pts`)** carries the single largest weight at Midway.

| Criterion | Weight | Official IEM / Advisor Scope Descriptor | Required Evidence in `BA-VRP` (`doc/thesis/`) |
| :--- | :---: | :--- | :--- |
| **1. Problem Statement, Objectives, Scope, Literature Review** | **20** | Rationale/motivation; clear problem description to solve (gap, editing clarity, assumptions, limitations, specified details, key parameters); comprehensive, relevant, up-to-date literature & key references; initial design concept. | **Ch. 1 & Ch. 2:** Fact-and-figure ASF motivation + causal catastrophe chain ($\rho > 0 \to \text{ASF} \to 100\%$ culling); RQ1–RQ3 & Fixed-Station scope ($y_w = \bar{y}$); Q1/Q2 SSOT bibliography; `Table 2.1` (4 streams) & `Table 2.2` (3 locked pure-VRP key papers: *Sessomboon 2025, Wang 2023, Ghosh & Roy 2023*). |
| **2. Method Development** | **40** | Alignment with objectives; clear methods for data collection and analysis; problem-solving and system-design steps; explicit design requirements. | **Ch. 3 & Ch. 4:** 3-phase `I–P–O` flowchart & phase-to-phase handshake; pros/cons comparison of $\varepsilon$-constraint alternatives (`Table 3.1`: `A0` vs. `A1` vs. `A2-Profile`); `Where–What–How–How Many` data table (`Table 3.2`); `SVNS → TFN → right α-cut` ($\alpha=0.80$); separated transport vs. biosecurity constraint groups `(G1)–(G9)`; multi-scale exact (`A2-Profile`) + matheuristic (`A2-Beam-VRP`) design; 22 Lean 4 proofs (`0 sorry`). |
| **3. Initial Result Analysis** | **30** | Initial solution findings; analysis of solution efficiency; sensitivity analysis; economic, social, and environmental impacts; improved/applied solution development. | **Ch. 5:** Canonical 12-farm exact Pareto frontier (`Exp 2`, `Exp 4`); speedup & non-dominance vs. Wang et al. (2023) `A0`/`A1`; 3-layer exact verification; initial sensitivity (`M0` vs. `M2`, $\alpha$-cut, fleet/capacity) and biosecurity cost–risk trade-off interpretation. |
| **4. Report Writing** | **10** | Clear academic English; free of spelling, grammar, and notation errors; strict adherence to IEM-IU formatting guidelines. | Clean `make -C doc/thesis all` build (`.docx` + XeLaTeX `.pdf`), 300–500-word Abstract, numbered headings (`1.1`, `1.1.1`), captions positioned correctly, 100% synced APA 7 citations. |
| **Total** | **100** | | |

---

### 1.2 Final Thesis Defense Evaluation Rubric (`100 Points`)

Used for final Master's Thesis defense grading. Notice the shift in weight toward **Solutions & Result Analysis (`35 pts`)** and **Design Alternatives Evaluation in Methodology (`30 pts`)** (`65/100 pts` combined).

| # | Criterion | Max Mark | Official IEM / Advisor Scope Descriptor | Required Evidence in `BA-VRP` (`doc/thesis/`) |
| :-: | :--- | :---: | :--- | :--- |
| **1** | **Problem Statement, Objectives, Scope** | **10** | Rationale/motivation; clear problem description (gap, assumptions, limitations, specified operational details, key parameters). | **Ch. 1 (`1.1–1.4`):** Quantitative ASF & Vietnamese feed-mill evidence; crisp Fixed-Station boundary ($y_w = \bar{y}$, excluding `BA-LRP`); aligned Problem Statement ↔ RQ1–RQ3 ↔ Objectives. |
| **2** | **Literature Review** | **10** | Comprehensive, relevant, up-to-date literature; locked key references; clear conceptual design bridge. | **Ch. 2 (`2.1–2.3`):** Thematic synthesis across 4 streams (100% Q1/Q2 audited SSOT); `Table 2.1` VRP feature taxonomy; `Table 2.2` head-to-head gap closure against *Sessomboon (2025)*, *Wang (2023)*, and *Ghosh & Roy (2023)*. |
| **3** | **Methodology & System Design** | **30** | Aligned to objectives; clear data collection & analysis methods; problem-solving & system-design steps; design requirements; **evaluation of different design alternatives, choice of design, description of final design**. | **Ch. 3 & Ch. 4:** Explicit comparison of competing modeling/algorithmic alternatives (`A0`/`A1` MILP vs. zero-MILP `A2-Profile`; static pairwise risk vs. continuous memory $\rho$; exact $n \le 20$ vs. `A2-Beam-VRP` $n \in \{35,55\}$; right $\alpha$-cut vs. pre-MIP defuzzification); full `I–P–O` pipeline + `5W1H` data mapping + mathematical formulation. |
| **4** | **Solutions and Result Analysis** | **35** | Clear description of solution findings; **analysis of solution efficiency**; **sensitivity analysis**; **impacts on economics, society, and environment**; **improved/applied solution development**. | **Ch. 5 (`5.1–5.6`):** All 4 pillars mandatory: (i) multi-scale computational efficiency & statistical tests (`Track 1A/1B`, 3-layer exact oracle, Solomon $n=35,55$ Friedman $p = 7.35 \times 10^{-7}$); (ii) sensitivity sweeps ($\varepsilon$, $\alpha \in [0,1]$ + ex-post TFN spread $[\Omega_L,\Omega_M,\Omega_R]$, fleet $|K|, Q$, 5 SVNS scenarios); (iii) economic cost vs. social/environmental biosecurity outbreak prevention; (iv) actionable dispatch & wash-detour decision rules. |
| **5** | **Conclusion** | **5** | Clear summary of contributions; practical & methodological recommendations for improvement. | **Ch. 6 (`6.1–6.4`):** Direct answers to RQ1–RQ3; theoretical & practical contributions; candid limitations (pre-MIP crispification `R4.3`); clean handoff to Companion Paper 2 (`BA-LRP`, Section 6.4). |
| **6** | **Report Writing** | **10** | Clear, error-free English prose and mathematical notation; strict compliance with IEM-IU thesis formatting guidelines; zero proposal artifacts. | **Full Manuscript:** Zero spelling/grammar/LaTeX errors; zero leftover proposal Gantt timelines (`R3.3`); consistent symbols across Ch. 3–5, Appendices, and `lean/BaVrpProofs.lean`; clean `.docx` & `.pdf` builds. |
| | **Total** | **100** | | |

---

## 2. Advisor's VRP Literature Extraction & Paper-Summary Standard

Dr. Hà Thị Xuân Chi's original **14-column VRP Paper Summary Schema** (adapted to Q1 OR/SCM standards in `BA-VRP`):

### 2.1 Core Structural Columns (Advisor Baseline → `BA-VRP` `Table 2.1` / `literature_matrix.csv`)

| Advisor Schema Group | Original Advisor Columns | `BA-VRP` Standardized Equivalent (`Table 2.1` & `Table 2.2`) |
| :--- | :--- | :--- |
| **Bibliographic Identity** | `Name of paper`, `publishing year`, `Name of Journal`, `Keywords`, `link` | Audited BibTeX `citekey`, Author (Year), Q1/Q2 Venue, canonical `DOI` (`doc/references/references.bib`). |
| **Network & Fleet Characteristics** | `multi-depot`, `heterogeneous`, `shared resources`, `mul-trip`, `split delivery`, `case study` | `MD` ($|D| \ge 1$), `HF` (heterogeneous capacity/cost), `MT` (multi-trip with reload buffer), `MC/Acc.` (multi-compartment & farm road-access limits), empirical/benchmark scale. *(Note: fixed active stations $y_w = \bar{y}$ in `BA-VRP`; no endogenous `LRP` column claiming $y_w \in \{0,1\}$ for `BA-VRP`)*. |
| **Model & Algorithm Triplet** | `objective`, `methods`, plus model decomposition: `Input (data collection) parameters` → `mathematical model` → `output` | `Objectives` (Cost vs. Peak Risk $\Omega = \max_r \omega_r x_r$), `Biosecurity / C&D` (continuous memory $\rho$, $\oplus$, decay, $\delta_h$, dirty-depot flag $z$), `Uncertainty` (`SVNS → TFN → U_α`), `Solution Method` (`A2-Profile`, `A2-Beam-VRP`). |
| **Synthesis & Gap Bridge** | `Conclusion` | Thematic limitation / unclosed operational gap leading directly to `This study (BA-VRP)`. |

---

## 3. Advisor's Proposal & Methodology Blueprint (`Fact & Figure`, `Flowchart`, `5W1H`, `I–P–O`)

Every methodological chapter revision must satisfy four structural checks emphasized by Dr. Hà Thị Xuân Chi:

1. **Problem Statement by `Fact & Figure`:**
   - Frame the operational deficiency (*lack of biosecure routing, elevated cross-farm transmission risk, distorted weighted scalarization*) with concrete numbers, real outbreak/culling statistics, and cited domain evidence.
2. **Methodological Flowchart & Design Alternatives Justification:**
   - Present `Steps → Methods → Why? → Advantages & Disadvantages of Methods → Match with Problem?`
   - Never state the chosen solver or uncertainty operator in isolation: contrast alternatives first (e.g., `A0` grid MILP vs. Wang `A1` weighted $\varepsilon$-constraint vs. `A2-Profile`; static arc risk vs. path-dependent memory $\rho$; exact pricing vs. `A2-Beam-VRP`), then justify why the chosen design matches the problem structure.
3. **Data Collection & Parameter Grounding (`5W1H`):**
   - Explicitly answer **`Where? When? How? How many? What?`** for every dataset and parameter block (`Table 3.2`), linking empirical/literature sources (e.g., Martinez et al., 2025 wash records; Dee et al., 2018/2020 ASF survival; Solomon/XSH benchmarks) to mathematical symbols.
4. **System Design (`I–P–O` Handshake):**
   - Specify **`Input → Process → Output`** for each stage so the output of Stage 1 (`SVNS → TFN → U_α` crispified risk/wash parameters + TFN bounds) feeds Stage 2–3 (`A2-Profile` / `A2-Beam-VRP` route generation & Pareto cover join) without notation drift.

---

## 4. IEM-IU Formatting & Submission Checklist

- **Language & Typography:** English; A4 (`210 × 297 mm`); Times New Roman (`13 pt` body, `14 pt` major headings); Margins: Top `2.5 cm`, Bottom `2.5 cm`, Left `3.0 cm`, Right `2.0 cm`; `1.5` line spacing.
- **Sequence:** Cover → Inside Cover → Approval Letter → Abstract (`300–500 words`, Roman pagination `i, ii...`) → Acknowledgements → TOC → List of Tables → List of Figures → Abbreviations / Symbols → Main Text (`Ch. 1–6`, Arabic pagination `1, 2...`) → References → Appendices (`Appendix A, B...` with `Eq. (A.1)`, `Table A.1`, `Fig. A.1`).
- **Numbering & Captions:** Sections numbered `1`, `1.1`, `1.1.1`; Equations numbered `(1)` or `(4.1)` sequentially; **Table captions placed ABOVE tables**; **Figure captions placed BELOW figures**; sources/notes placed beneath tables/figures.
- **Citation Integrity:** Every in-text citation (APA author–year: `Single (Year)`, `Two and Author (Year)`, `Three et al. (Year)`) must exist in `References` and vice versa (`0` orphan or uncited entries; `100%` verified via `scripts/audit_references/`).
