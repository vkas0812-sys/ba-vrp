---
name: iem-thesis-rubric-audit
description: >-
  Audits and scores Master's Thesis chapters (doc/thesis/) against Dr. Hà Thị Xuân Chi's
  advisor methodology standards (Fact & Figure problem statement, 14-feature VRP paper
  matrix, Flowchart/Alternatives justification, 5W1H data table, I-P-O system design),
  official IEM-IU Thesis Guidelines (Updated-03/2023) & Template (10/2023) regulations
  (A1/A2/A3 20-20-60 weights, 300-500-word Abstract, max 5 keywords, >=50% 5-year
  reference recency, >300 dpi figures, Appendix cross-references, Outcomes-not-Tasks
  objectives), Fixed-Station BA-VRP scope guard (y_w = y_bar), 100-point Midway
  (20-40-30-10) & Final Defense (10-10-30-35-5-10) rubrics, end-to-end claim-to-data
  consistency checks, the 83-form IEM-IU Defense Committee Q&A red-flag audit
  (G1-G7), and Top-Journal OR/VRP Peer-Review Simulation (EJOR / Transportation Science /
  COR / ESWA standards via 5 deterministic --referee gates + 2-seat Math/Computation &
  Devil's Advocate critique + Associate Editor verdict & Rebuttal Matrix). Use when
  reviewing, scoring, peer-reviewing, stress-testing, revising, or pre-flight auditing
  thesis chapters, Paper 1 (BA-VRP), or repository claims before opening a PR or
  submitting drafts to the advisor, reviewer, defense committee, or Q1 journal.
---

# IEM-IU Thesis Rubric, Defense Committee & Top-Journal OR/VRP Referee Skill (`BA-VRP`)

Executes a unified deterministic + qualitative academic audit of `doc/thesis/` against **Dr. Hà Thị Xuân Chi's** supervision standards, the official **IEM-IU Thesis Guidelines (`03/2023`)**, **Template (`10/2023`)**, the **83-form IEM-IU Defense Committee Q&A Bank (`G1–G7`)**, and **Top-Journal OR/VRP Referee Standards (*EJOR / Transportation Science / COR / TRE / ESWA*)**, while enforcing the repository's **Fixed-Station `BA-VRP`** ($y_w = \bar{y}$) scope boundary.

## Canonical Reference Standards (One Level Deep)

- **[references/iem_advisor_rubric.md](references/iem_advisor_rubric.md)** — Sanitized SSOT for Midway (`20–40–30–10`) & Final Defense (`10–10–30–35–5–10`) 100-point rubrics, the Advisor's 14-column VRP paper-summary schema mapped to `Table 2.1`/`Table 2.2`, and `Fact & Figure` / `5W1H` / `I–P–O` blueprints.
- **[references/iem_format_and_chapter_guidelines.md](references/iem_format_and_chapter_guidelines.md)** — Official `IEM-IU Thesis Guidelines (03/2023)` + 18 Margin Comments + `Thesis_format_template.docx (10/2023)` authoring directives, `A1/A2/A3 (20%–20%–60%)` assessment scheme, 14-part binding sequence (`Appendices A–M`), typography reconciliation (`13 pt / 14 pt` TNR vs. template shell), and chapter-level writing rules.
- **[references/iem_defense_committee_questions.md](references/iem_defense_committee_questions.md)** — Standardized 83-file IEM-IU Defense Committee Q&A & Critique Bank (`01/2026–11/2026` real `Form IS-THE03` / `IS-THE05` / `IS07` evaluations categorized into **Groups `G1`–`G7`**, Top 12 high-frequency defense traps, pre-defense checklist, and `BA-VRP` SSOT verification mapping).
- **[references/or_vrp_top_journal_referee_protocol.md](references/or_vrp_top_journal_referee_protocol.md)** — Top-journal OR/VRP peer-review protocol (*EJOR / Transportation Science / COR / ESWA*): evidence-bounded chain, 2-seat peer-blind rubric (MILP tightness, ESPPRC/SR-cut dominance, equal-budget benchmarking, statistical GLP, Devil's Advocate Frame-Lock & overclaim attacks), Confidential Editor note, and Point-by-Point Rebuttal Matrix.

## Audit & Scoring Workflow

### Step 1 — Run Deterministic Pre-Flight Auditor (20 IEM Gates + Optional 5 `--referee` Gates)

Execute [scripts/audit_thesis_rubric.py](scripts/audit_thesis_rubric.py) from the repository root before qualitative grading (the default 20 IEM gates are enforced automatically in `.github/workflows/build-thesis.yml` after `make -C doc/thesis all`):

```bash
# Default CI mode: 20-gate IEM-IU & Advisor Rubric audit
python3 .agents/skills/iem-thesis-rubric-audit/scripts/audit_thesis_rubric.py --thesis-dir doc/thesis
python3 .agents/skills/iem-thesis-rubric-audit/scripts/audit_thesis_rubric.py --thesis-dir doc/thesis --strict

# Top-Journal OR/VRP Referee mode: 25 gates (adds 5 deterministic REF-* OR/VRP technical gates)
python3 .agents/skills/iem-thesis-rubric-audit/scripts/audit_thesis_rubric.py --thesis-dir doc/thesis --referee
python3 .agents/skills/iem-thesis-rubric-audit/scripts/audit_thesis_rubric.py --thesis-dir doc/thesis --referee --json
```

Also verify build, end-to-end claim-to-data consistency, and bibliography sync gates when `doc/thesis/`, `doc/references/`, `README.md`, or `experiments/` changed:

```bash
make -C doc/thesis check
python3 scripts/verify_consistency.py   # add --require-rendered after `make -C doc/thesis all`
python3 scripts/audit_references/build_ref_views.py doc/references --check
```

### Step 2 — Qualitative Deep Audit by Advisor & IEM-IU Criteria

Inspect the target chapter(s) against the official IEM-IU directives and the Advisor/Committee Review Log (`R1`–`R4` in root `README.md`):

1. **Front Matter (`cover.yaml`, `abstract.md`):**
   - Verify Master's degree title, no comma in `Month Year`, `300–500` words, **maximum 5 keywords** (avoid `'and'`/`'of'`), and zero unnecessary citations or undefined abbreviations.
2. **Ch. 1 (`Fact & Figure` + `Outcomes, Not Tasks` + Scope Guard):**
   - Are problem claims backed by concrete numbers/citations and the explicit ASF causal chain ($\rho > 0 \to \text{ASF} \to 100\%$ culling $\to$ loss)?
   - Are **Objectives framed as measurable outcomes** rather than procedural tasks, and aligned 1-to-1 with RQ1–RQ3 and Fixed-Station scope ($y_w = \bar{y}$)?
3. **Ch. 2 (`Thematic Synthesis` + `>= 50%` 5-Year Recency + `3 Key Papers`):**
   - Is literature synthesized thematically across streams with `>= 10` references and `>= 50%` published within the last 5 years?
   - Does `Table 2.1` preserve VRP columns (`MD`, `HF`, `MT`, `MC/Acc.`, `Obj.`, `Risk Metric`, `Biosecurity/C&D`, `Uncertainty`, `Solution Method`), and does `Table 2.2` lock onto *Sessomboon et al. (2025)*, *Wang et al. (2023)*, and *Ghosh & Roy (2023)*?
4. **Ch. 3 & Ch. 4 (`Alternatives` + `5W1H` + System `I–P–O` + Worked Example — `30–40%` of Grade):**
   - Does Ch. 3 evaluate **competing design alternatives** (`A0` vs. `A1` vs. `A2-Profile`; static vs. memory $\rho$; exact vs. `A2-Beam-VRP`) with explicit *Why / Pros & Cons / Problem Fit*?
   - Does the conceptual diagram model the **designed system's `I–P–O` pipeline (NOT thesis-writing steps)**, does `Table 3.2` answer `Where–When–How–How Many–What`, and does Ch. 4 include a **small worked numerical example** with separated transport vs. biosecurity constraints?
5. **Ch. 5 (`4 Mandatory Result Pillars` — `35%` of Final Grade):**
   - Verify all 4 pillars: *(i) head-to-head efficiency & 3-layer exact verification*, *(ii) controlled sensitivity sweeps including right $\alpha$-cut + ex-post TFN spread $[\Omega_L, \Omega_M, \Omega_R]$*, *(iii) **topic-specific** (non-generic) economic / social / environmental-biosecurity impacts*, and *(iv) applied multi-scale dispatch insights ($n \le 20$ and Solomon $n \in \{35, 55\}$)*.
6. **Ch. 6, Figures & Appendices (`Synthesis Only`, `> 300 dpi`, `Cross-Referenced Appendices`):**
   - Confirm Ch. 6 introduces **no new data/results**, answers RQ1–RQ3, and has zero proposal Gantt timelines.
   - Confirm all figures are `> 300 dpi` non-JPEG with proper copyright clearance; centered captions (`Table` above, `Figure` below, bold label).
   - Confirm every `Appendix A, B...` is cross-referenced from `Ch. 1–6`, opens with explanatory prose, has zero `XXX` placeholders, and carries zero unlabelled legacy `BO-BVRP-LRP` ($y_w \in \{0,1\}$) tables.

### Step 2B — Empirical IEM-IU Defense Committee Red-Flag Audit (`G1`–`G7`)

After scoring against the advisor & IEM format rubric, stress-test the draft against the real IEM-IU defense committee patterns cataloged in **[references/iem_defense_committee_questions.md](references/iem_defense_committee_questions.md)**:

1. Screen the manuscript against the **Top 12 High-Frequency Committee Traps** (Section 3) and **Section 6 (`BA-VRP` Mapping)** across **`G1`–`G7`**.
2. Flag any mismatch in: *(G1)* Title/Objective/Scope vs. model equations, *(G2)* Key-paper matrix & 5-year Q1/Q2 depth, *(G3)* `5W1H` data provenance & train/test hygiene, *(G4)* MILP/ESPPRC/SVNS formula-to-code fidelity & full Pareto coverage, *(G5)* head-to-head baselines (`A0`/`A1`), multi-seed statistical testing (`n=35,55` Friedman), and controlled sensitivity, *(G6)* non-inflated *Price of Biosecurity* & 3-pillar TBL impacts, and *(G7)* cross-artifact numeric identity.
3. For each triggered red flag, formulate the likely **Committee Examiner Question** and verify that the thesis text + Ch. 5/6 evidence already contains a concrete, defensible answer.

### Step 2C — Top-Journal OR / VRP Peer-Review Simulation (Optional / Paper 1 Stress-Test)

When requested to simulate a Q1 Operations Research / VRP journal review (*EJOR*, *Transportation Science*, *COR*, *TRE*, *ESWA*) or prepare a rebuttal, read **[references/or_vrp_top_journal_referee_protocol.md](references/or_vrp_top_journal_referee_protocol.md)** in full and run the 3-phase protocol:

1. **Phase 0:** Execute `--referee` (5 deterministic `REF-*` gates: `REF-DATA-FEASIBILITY`, `REF-THEOREM-BOUNDS`, `REF-FORMULATION-TIGHTNESS`, `REF-BENCHMARK-FAIRNESS`, `REF-CROSS-TABLE-SYNC`).
2. **Phase 1 (Peer-Blind 2-Seat Critique):** Run **Seat A (OR/VRP Math & Computation Referee)** (Big-$M$ tightness, symmetry breaking, ESPPRC/SR-cut dominance, LP/Lagrangian bounds, equal-budget & multi-seed benchmarking, Friedman + Holm) and **Seat B (Devil's Advocate & Claim–Evidence Auditor)** (Frame-Lock, pre-MIP defuzzification, synthetic-to-policy overclaim, proof-vs-binary boundary).
3. **Phase 2 (Associate Editor Synthesis):** Emit the three separated blocks from `or_vrp_top_journal_referee_protocol.md`: **Block 1 (Author Report + Editorial Verdict)**, **Block 2 (Confidential Editor Note)**, and **Block 3 (Point-by-Point Rebuttal Matrix)**.

### Step 3 — Emit Standardized Scorecard & Defense-Readiness Report

Present audit results using this template (selecting **Midway**, **Final Defense**, or **Both** as requested):

```markdown
## IEM-IU & Advisor Rubric Audit Report (`BA-VRP`)

- **Target Scope:** [Full Manuscript / Chapter X]
- **Pre-Flight Rubric Status:** [PASS / WARN / FAIL] (`X` passed, `Y` warnings, `Z` failures across 20 gates)
- **Claim-to-Data Consistency (`verify_consistency.py`):** [PASS / WARN / FAIL] (`X` passed, `Y` warnings, `Z` failures)
- **Fixed-Station `BA-VRP` Scope Guard ($y_w = \bar{y}$):** [CLEAN / LEAKAGE DETECTED]
- **IEM Assessment Context:** [A2 Midway (>50% pass) / A3 Final (20% Advisor + 20% Reviewer + 60% Committee)]

### Rubric Scorecard ([Midway 100-pt / Final Defense 100-pt])
| Criterion | Max | Est. Score | Evidence & Gap Assessment |
| :--- | :-: | :-: | :--- |
| ... | ... | ... | Cite exact `file:line` evidence and any missing rubric/guideline element |
| **Total** | **100** | **XX / 100** | |

### Defense Committee Red-Flag Matrix (`G1`–`G7`)
| Group | Status | Verified Defense Evidence / Triggered Risk (`file:line`) |
| :---: | :---: | :--- |
| `G1`–`G7` | PASS / WARN / FAIL | Concise check against `iem_defense_committee_questions.md` Section 6 |

### Actionable Findings & Anticipated Committee Questions
- **[CRITICAL / FAIL]** `path:line` — Issue & exact fix required before PR/submission.
- **[ADVISORY / WARN]** `path:line` — Rubric, IEM 03/2023 guideline, or formatting refinement recommended.
- **[DEFENSE Q&A PREP]** Likely examiner question & pointer to exact prepared defense evidence.
- **[VERIFIED]** Key advisor, IEM-IU, & committee requirements confirmed intact.
```
