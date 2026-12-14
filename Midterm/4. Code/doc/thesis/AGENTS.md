---
description: >-
  IEM-IU Master's Thesis (03/2023 Guidelines & 10/2023 Template) and Advisor
  (Dr. Hà Thị Xuân Chi) academic authoring, formatting, and Fixed-Station BA-VRP
  scope rules for doc/thesis/.
---

# Thesis Authoring, IEM-IU Format & Advisor Standards (`doc/thesis/`)

These rules apply whenever reading, drafting, revising, or auditing thesis files under `doc/thesis/`. They complement root [`AGENTS.md`](../../AGENTS.md) and [`AI_POLICY.md`](../../AI_POLICY.md) with the **IEM-IU Thesis Guidelines (`03/2023`)**, the **IEM Official Template Directives (`10/2023`)**, and **Dr. Hà Thị Xuân Chi's advisor methodology & evaluation standards**.

## 1. Source-of-Truth & Build Discipline

- **Edit Markdown & Standalone TeX Tables Only:** Modify `front_matter/*.md`, `front_matter/cover.yaml`, `chapters/*/*.md`, `appendices/appendix.md`, and standalone Q1 LaTeX tables (`chapters/*/*.tex`).
- **Never Hand-Edit Generated Artifacts:**
  - `doc/thesis/output/*` (`.docx`, `.pdf`, `.tex`) is built solely by `make -C doc/thesis all`.
  - `doc/references/references.md` is generated solely from `doc/references/references.bib` via `python3 scripts/audit_references/build_ref_views.py doc/references`.
- **Mandatory Build, 20-Gate Rubric & End-to-End Consistency Check:** After any change in `doc/thesis/`, run `make -C doc/thesis check`, `make -C doc/thesis all` (when Pandoc + XeLaTeX are installed), `python3 .agents/skills/iem-thesis-rubric-audit/scripts/audit_thesis_rubric.py --thesis-dir doc/thesis --strict`, and `python3 scripts/verify_consistency.py` (or `--require-rendered` after building) — all enforced automatically in `.github/workflows/build-thesis.yml`.

## 2. Strict Fixed-Station `BA-VRP` Scope Boundary (`R4.6`)

- **Fixed Active Stations Only ($y_w = \bar{y}$):** Chapters 1–5 and Appendices must formulate and evaluate **Fixed-Station `BA-VRP`** over pre-activated C&D wash stations ($\bar{W} \subseteq W$).
- **No `BA-LRP` Leakage:** Never introduce endogenous binary station-opening variables ($y_w \in \{0,1\}$), fixed daily station-activation charges ($f_w y_w$) in Objective 1, or `BA-LRP` Branch-and-Price (`A2-CG-SR`) claims as contributions of this thesis. Reference endogenous `BA-LRP` (`vkas0812-sys/ba-lrp`) **only** as explicit scope exclusion (Ch. 1.4 / Table 2.2 notes) or Companion Paper 2 future work (**Section 6.4**).

## 3. Chapter-by-Chapter IEM-IU & Advisor Standards

1. **Front Matter (`cover.yaml`, `abstract.md`, `abbreviations.md`, `symbols.md`):**
   - `cover.yaml`: Keep Master's degree title exact (`Master of Engineering in Logistics and Supply Chain Management`), **ALL CAPS** rendered cover metadata (`Title`, `Student`, `Advisor`), and **`Month Year` with NO comma** (e.g., `September 2026`). Master's hardcover is **Blue**.
   - `abstract.md`: Keep prose within **`300–500 words`** (zero in-text citations; define uncommon acronyms on first mention), covering *purpose, sources/methodology, multi-scale solvers (`A2-Profile`, `A2-Beam-VRP`), and quantitative findings*, followed by **`Keywords:` with a maximum of 5 keywords** (American spelling; avoid `'and'` / `'of'` compounds).
   - `abbreviations.md` & `symbols.md`: Maintain concise single-page **List of Abbreviations** (`Appendix I1`) and **List of Symbols** (`Appendix I2`), placed after `List of Tables` (`Appendix G`) and `List of Figures` (`Appendix H`) in the rendered thesis.
2. **Chapter 1 — Problem Statement (`Fact & Figure` + Outcomes, Not Tasks):**
   - Ground every problem claim in **empirical facts, quantitative figures, and verified citations**, preserving the ASF catastrophe chain ($\rho > 0 \to \text{incursion} \to 100\% \text{ culling} \to \text{loss}$, `R4.2`).
   - State **Objectives as measurable OUTCOMES**, never as procedural tasks (`IEM Template`). Align Problem Statement ↔ RQ1–RQ3 ↔ Objectives ↔ Scope/Limitations (`R4.1`).
3. **Chapter 2 — Thematic Literature Review, Recency & VRP Matrix:**
   - Synthesize **thematically by stream** (never study-by-study summaries), maintaining **`>= 10` references with `>= 50%` published within the last 5 years** (`IEM 03/2023`, 100% synced 1-to-1 with `references.bib`).
   - Preserve VRP operational columns (`MD`, `HF`, `MT`, `MC/Acc.`, `Obj.`, `Risk Metric`, `Biosecurity/C&D`, `Uncertainty`, `Solution Method`) in `Table 2.1`, and lock `Table 2.2` strictly onto the **3 pure-VRP key papers** (*Sessomboon et al., 2025; Wang et al., 2023; Ghosh & Roy, 2023* — `R3.1`) plus **`This study (BA-VRP)`**.
4. **Chapters 3 & 4 — Design Alternatives, `5W1H`, System `I–P–O` & Worked Example (`30–40%` Grade):**
   - **Alternatives & System `I–P–O`:** Justify `Steps → Methods → Why? → Pros/Cons → Problem Fit` across competing alternatives (`A0` vs. `A1` vs. `A2-Profile`; exact vs. `A2-Beam-VRP`). Ensure the Ch. 3 conceptual diagram depicts the **designed system's `Input–Process–Output` pipeline—NOT the thesis-writing procedure** (`IEM 03/2023`).
   - **`5W1H` & Constraint Separation:** Map `Where – When – How – How Many – What` to model parameters (`Table 3.2`), separate transport constraints from biosecurity constraints (`R4.2`), and preserve a **small worked numerical example** in Ch. 4 (`IEM 03/2023`).
5. **Chapter 5 — Four Mandatory Result Pillars (`35%` Final / `30%` Midway Grade):**
   - Preserve all four IEM pillars: *(1) head-to-head computational efficiency & 3-layer exact verification (`R4.5`, `R4.7`)*; *(2) controlled multi-parameter sensitivity ($\varepsilon$, right $\alpha$-cut + ex-post TFN spread $[\Omega_L,\Omega_M,\Omega_R]$ per `R4.3`, fleet/capacity, `M0` vs. `M2`)*; *(3) **topic-specific** (non-generic) economic, social, and environmental/biosecurity impacts*; *(4) applied operational insights across exact ($n \le 20$) and Solomon ($n \in \{35, 55\}$) scales*.
6. **Chapter 6, Figures, Tables & Appendices Hygiene:**
   - **Ch. 6:** Synthesize RQ1–RQ3, managerial implications, and limitations without introducing new unanalyzed data (`IEM Template`); keep **zero proposal Gantt/timeline sections** (`R3.3`).
   - **Captions & Figures:** **Table captions ABOVE tables**, **Figure captions BELOW figures**, center-aligned with bold `Table X.Y` / `Figure X.Y`; figures must be **`> 300 dpi`** lossless PNG/vector (avoid `.jpeg`; never copy copyrighted Ch. 1–2 figures without permission).
   - **Appendices:** Every `Appendix A, B...` must replace `XXX` placeholders, **open with an explanatory paragraph**, use Appendix-prefixed numbering (`Eq. (A.1)`, `Table A.1`), and be **explicitly cross-referenced from Chapters 1–6**.

## 4. On-Demand Rubric, Guidelines & Defense Committee Audit

When asked to review, score, or pre-flight check any chapter or full manuscript draft for **Midway** or **Final Defense (`20% Advisor + 20% Reviewer + 60% Committee`)**, load [`.agents/skills/iem-thesis-rubric-audit/SKILL.md`](../../.agents/skills/iem-thesis-rubric-audit/SKILL.md), execute both `scripts/audit_thesis_rubric.py --strict` and `scripts/verify_consistency.py`, and run the **83-Form IEM-IU Defense Committee Red-Flag Audit (`G1`–`G7`)** documented in [`.agents/skills/iem-thesis-rubric-audit/references/iem_defense_committee_questions.md`](../../.agents/skills/iem-thesis-rubric-audit/references/iem_defense_committee_questions.md).

## 5. Chapter 1–2 Scoping Figures & Pruning Audit Record (`Figure 1.1`–`1.3`, `Figure 2.1`–`2.5`)

Chapters 1 and 2 contain `8` finalized scoping/gap figures pruned from a `20`-candidate pool (`F01`–`F20`) under the `P1`–`P7` audit documented in [`CH1_CH2_FIGURE_AUDIT.md`](CH1_CH2_FIGURE_AUDIT.md) and regenerated standalone from [`data/ch1_ch2_scoping_snapshot/`](data/ch1_ch2_scoping_snapshot/README.md) via `python3 doc/thesis/scripts/generate_ch1_ch2_figures.py`. Any future edits to these figures must preserve `83/83` primary-study panel sums (`Figure 2.4`), `Table 2.1`/`Table 2.2` alignment (`Figure 2.3` & `Figure 2.5`), and strict Fixed-Station `BA-VRP` (`R4.6`) framing.
