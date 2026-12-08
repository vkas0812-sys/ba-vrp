---
description: >-
  IEM-IU Master's Thesis & Advisor (Dr. Hà Thị Xuân Chi) academic authoring,
  formatting, and Fixed-Station BA-VRP scope rules for doc/thesis/.
---

# Thesis Authoring & Advisor Standards (`doc/thesis/`)

These rules apply whenever reading, drafting, revising, or auditing thesis files under `doc/thesis/`. They complement root [`AGENTS.md`](../../AGENTS.md) and [`AI_POLICY.md`](../../AI_POLICY.md) with the **IEM-IU Master's Thesis Regulations** and **Dr. Hà Thị Xuân Chi's advisor methodology & evaluation standards**.

## 1. Source-of-Truth & Build Discipline

- **Edit Markdown & Standalone TeX Tables Only:** Modify `front_matter/*.md`, `front_matter/cover.yaml`, `chapters/*/*.md`, `appendices/appendix.md`, and standalone Q1 LaTeX tables (`chapters/*/*.tex`).
- **Never Hand-Edit Generated Artifacts:**
  - `doc/thesis/output/*` (`.docx`, `.pdf`, `.tex`) is generated exclusively by `make -C doc/thesis all`.
  - `doc/references/references.md` is generated exclusively from `doc/references/references.bib` via `python3 scripts/audit_references/build_ref_views.py doc/references`.
- **Mandatory Build Check:** After any change in `doc/thesis/`, run `make -C doc/thesis check` (and `make -C doc/thesis all` when Pandoc + XeLaTeX are installed).

## 2. Strict Fixed-Station `BA-VRP` Scope Boundary (`R4.6`)

- **Fixed Active Stations Only (`y_w = \bar{y}`):** Chapters 1–5 and Appendices must formulate and evaluate **Fixed-Station `BA-VRP`** over pre-activated C&D wash stations ($\bar{W} \subseteq W$).
- **No `BA-LRP` Leakage:** Never introduce endogenous binary station-opening variables ($y_w \in \{0,1\}$), fixed daily station-activation charges ($f_w y_w$) in Objective 1, or `BA-LRP` Branch-and-Price (`A2-CG-SR`) claims as contributions of this thesis. Mention endogenous `BA-LRP` (`vkas0812-sys/ba-lrp`) **only** as explicit scope exclusion (Ch. 1.4 / Table 2.2 notes) or Companion Paper 2 future work (**Section 6.4**).

## 3. Chapter-by-Chapter Advisor Standards (Dr. Hà Thị Xuân Chi)

1. **Front Matter (`abstract.md`):**
   - Keep body length within **300–500 words** (IEM-IU regulation), explicitly covering *purpose, data/sources, two-stage methodology (`SVNS → TFN → U_α` + continuous memory `BA-VRP`), multi-scale solvers (`A2-Profile`, `A2-Beam-VRP`), and quantitative findings*, followed by **Keywords**.
2. **Chapter 1 — Problem Statement (`Fact & Figure` + Causal Chain):**
   - Ground every deficiency or motivation claim (*lack of, risk exposure, cost–biosecurity conflict*) in **empirical facts, quantitative figures, and verified citations**—never generic assertions.
   - Preserve the explicit ASF catastrophe chain ($\rho > 0 \to \text{farm incursion} \to 100\% \text{ culling} \to \text{economic loss}$, `R4.2`) and direct alignment among Problem Statement, RQ1–RQ3, Objectives, and Scope (`R4.1`).
3. **Chapter 2 — Thematic Literature Review & VRP Feature Matrix:**
   - Synthesize **by research stream and methodological tension**, never as study-by-study summaries.
   - Maintain explicit VRP characteristic columns (`MD`, `HF`, `MT`, `MC/Acc.`, `Obj.`, `Risk Metric`, `Biosecurity/C&D`, `Uncertainty`, `Solution Method`) in `Table 2.1`, and anchor head-to-head positioning in `Table 2.2` strictly against the **3 locked pure-VRP key papers** (*Raba et al., 2022; Wang et al., 2023; Ghosh & Roy, 2023* — `R3.1`) plus **`This study (BA-VRP)`**.
4. **Chapters 3 & 4 — Methodology, `5W1H` Data & `I–P–O` System Design (`30–40%` Rubric Weight):**
   - **Flowchart & Design Alternatives:** Justify `Steps → Methods → Why? → Advantages & Disadvantages → Problem Fit`, explicitly evaluating competing design alternatives (`A0` vs. Wang `A1` vs. zero-MILP `A2-Profile` in `Table 3.1`; exact small/medium solver vs. large-scale `A2-Beam-VRP`) before locking the final architecture (`R3.2`, Final Criterion 3).
   - **Model-Grounded Data (`5W1H`):** Map `Where – When – How – How Many – What` directly to sets, parameters, and constraints (`Table 3.2`), cleanly separating `Exogenous Input Parameters → Mathematical Model → Decision Outputs`.
   - **Sequential `I–P–O` & Constraint Grouping:** Keep the phase-to-phase `Input–Process–Output` handshake explicit (`R4.1`) and separate physical transport constraints (depot dispatch, heterogeneous compartments, road access, multi-trip, time windows) from biosecurity/contamination-memory constraints ($\rho \oplus s$, decay, $\delta_h$, dirty-depot block $z$, peak-risk cap $\Omega \le \varepsilon$ — `R4.2`).
5. **Chapter 5 — Solutions & Result Analysis (`35%` Final / `30%` Midway Rubric Weight):**
   - Every result revision must preserve all **four IEM rubric pillars**:
     1. *Computational efficiency & head-to-head baseline comparison* on identical instances (vs. Wang et al., 2023 `A0`/`A1`/`A3`/`A4` and 3-layer exact verification, `R4.5`, `R4.7`).
     2. *Multi-parameter sensitivity analysis* ($\varepsilon$-grid, right $\alpha$-cut sweep with ex-post 3-point TFN spread audit $[\Omega_L, \Omega_M, \Omega_R]$ per `R4.3`, fleet/capacity, and policy counterfactuals `M0` vs. `M2`).
     3. *Economic, social, and environmental/biosecurity impacts* (cost of biosecurity insurance vs. avoided outbreak/culling risk).
     4. *Applied / operational decision-support insights* across both exact ($n \le 20$) and regional Solomon ($n \in \{35, 55\}$) scales.
6. **Chapter 6 & IEM Formatting Hygiene:**
   - Answer RQ1–RQ3 directly, state actionable managerial recommendations and methodological limitations, and keep **zero proposal Gantt charts or work-plan timelines** in the thesis body (`R3.3`).
   - Follow IEM numbering (`1`, `1.1`, `1.1.1`), place **table captions above tables** (`Table X.Y. ...`) and **figure captions below figures**, and ensure 100% 1-to-1 citation sync with `doc/references/references.bib`.

## 4. On-Demand Rubric Audit & Scoring

When asked to review, score, or pre-flight check any chapter or full manuscript draft for **Midway** or **Final Defense** readiness, load the workspace skill [`.agents/skills/iem-thesis-rubric-audit/SKILL.md`](../../.agents/skills/iem-thesis-rubric-audit/SKILL.md) and run its automated pre-flight auditor (`scripts/audit_thesis_rubric.py`).
