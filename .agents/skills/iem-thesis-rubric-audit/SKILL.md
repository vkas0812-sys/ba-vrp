---
name: iem-thesis-rubric-audit
description: >-
  Audits and scores Master's Thesis chapters (doc/thesis/) against Dr. Hà Thị Xuân Chi's
  advisor methodology standards (Fact & Figure problem statement, 14-feature VRP paper
  matrix, Flowchart/Alternatives justification, 5W1H data table, I-P-O system design),
  IEM-IU formatting rules, Fixed-Station BA-VRP scope guard (y_w = y_bar), and official
  100-point Midway (20-40-30-10) and Final Defense (10-10-30-35-5-10) rubrics. Use when
  reviewing, scoring, revising, or pre-flight auditing thesis chapters before opening a
  PR or submitting drafts to the advisor or defense committee.
---

# IEM-IU & Advisor Thesis Rubric Audit Skill (`BA-VRP`)

Executes a structured, evidence-grounded academic audit of `doc/thesis/` against **Dr. Hà Thị Xuân Chi's** supervision standards and **IEM-IU (VNU-HCMC)** official evaluation rubrics (`Midway: 100 pts`, `Final Defense: 100 pts`), while enforcing the repository's **Fixed-Station `BA-VRP`** ($y_w = \bar{y}$) scope boundary.

## Canonical Reference Standard

Read [references/iem_advisor_rubric.md](references/iem_advisor_rubric.md) when scoring chapters, checking VRP literature tables, or resolving advisor/committee feedback. It is the sanitized Single Source of Truth for:
- **Section 1.1:** Midway Thesis Evaluation Rubric (`20 + 40 + 30 + 10 = 100 pts`)
- **Section 1.2:** Final Thesis Defense Evaluation Rubric (`10 + 10 + 30 + 35 + 5 + 10 = 100 pts`)
- **Section 2:** Advisor's 14-Column VRP Paper-Summary Schema → `BA-VRP` `Table 2.1` / `Table 2.2`
- **Section 3:** Proposal & Methodology Blueprint (`Fact & Figure`, `Flowchart & Alternatives`, `5W1H`, `I–P–O`)
- **Section 4:** IEM-IU Formatting & Submission Checklist

## Audit & Scoring Workflow

### Step 1 — Run Deterministic Structural & Scope Pre-Flight

Execute [scripts/audit_thesis_rubric.py](scripts/audit_thesis_rubric.py) from the repository root before qualitative grading:

```bash
# Full Markdown diagnostic across Midway + Final rubrics and Fixed-Station scope guard
python3 .agents/skills/iem-thesis-rubric-audit/scripts/audit_thesis_rubric.py --thesis-dir doc/thesis

# Machine-readable JSON output or strict CI-style fail-on-warning gate
python3 .agents/skills/iem-thesis-rubric-audit/scripts/audit_thesis_rubric.py --thesis-dir doc/thesis --json
python3 .agents/skills/iem-thesis-rubric-audit/scripts/audit_thesis_rubric.py --thesis-dir doc/thesis --strict
```

Also verify build & bibliography sync gates when `doc/thesis/` or `doc/references/` changed:

```bash
make -C doc/thesis check
python3 scripts/audit_references/build_ref_views.py doc/references --check
```

### Step 2 — Qualitative Deep Audit by Advisor Criteria

Inspect the target chapter(s) against the specific failure modes emphasized by Dr. Hà Thị Xuân Chi and the IEM Defense Committee (`R1`–`R4` in root `README.md`):

1. **Ch. 1 (`Fact & Figure` + Scope Guard):**
   - Are problem claims backed by concrete numbers/citations and the explicit causal chain ($\rho > 0 \to \text{ASF} \to 100\%$ culling $\to$ loss)?
   - Do Problem Statement, RQ1–RQ3, Objectives, and Fixed-Station Scope ($y_w = \bar{y}$) map 1-to-1?
2. **Ch. 2 (`Thematic Synthesis` + `3 Key Papers`):**
   - Is literature synthesized thematically by stream (zero study-by-study laundry lists)?
   - Does `Table 2.1` preserve VRP operational columns (`MD`, `HF`, `MT`, `MC/Acc.`, `Obj.`, `Risk Metric`, `Biosecurity/C&D`, `Uncertainty`, `Solution Method`), and does `Table 2.2` lock strictly onto *Raba et al. (2022)*, *Wang et al. (2023)*, and *Ghosh & Roy (2023)*?
3. **Ch. 3 & Ch. 4 (`Alternatives` + `5W1H` + `I–P–O` — `30–40%` of Grade):**
   - Does Ch. 3 evaluate **competing design alternatives** (`A0` vs. `A1` vs. `A2-Profile`; static vs. memory $\rho$; exact vs. `A2-Beam-VRP`) with explicit *Why / Pros & Cons / Problem Fit* before selecting the final design?
   - Does `Table 3.2` answer `Where – When – How – How Many – What` mapped directly to Ch. 4 symbols, and are physical transport constraints cleanly separated from biosecurity constraints?
4. **Ch. 5 (`4 Mandatory Result Pillars` — `35%` of Final Grade):**
   - Verify all 4 pillars: *(i) head-to-head efficiency & exact oracle verification*, *(ii) sensitivity analysis including right $\alpha$-cut + ex-post TFN spread $[\Omega_L, \Omega_M, \Omega_R]$*, *(iii) economic / social / environmental-biosecurity impacts*, and *(iv) applied multi-scale dispatch insights ($n \le 20$ and Solomon $n \in \{35, 55\}$)*.
5. **Ch. 6 & Appendices (`Clean Handoff & Hygiene`):**
   - Verify direct answers to RQ1–RQ3, zero proposal Gantt timelines, and zero legacy `BO-BVRP-LRP` ($y_w \in \{0,1\}$) tables masquerading as the current thesis model.

### Step 3 — Emit Standardized Scorecard Report

Present audit results using this template (selecting **Midway**, **Final Defense**, or **Both** as requested):

```markdown
## IEM-IU & Advisor Rubric Audit Report (`BA-VRP`)

- **Target Scope:** [Full Manuscript / Chapter X]
- **Pre-Flight Script Status:** [PASS / WARN / FAIL] (`X` passed, `Y` warnings, `Z` failures)
- **Fixed-Station `BA-VRP` Scope Guard ($y_w = \bar{y}$):** [CLEAN / LEAKAGE DETECTED]

### Rubric Scorecard ([Midway 100-pt / Final Defense 100-pt])
| Criterion | Max | Est. Score | Evidence & Gap Assessment |
| :--- | :-: | :-: | :--- |
| ... | ... | ... | Cite exact `file:line` evidence and any missing rubric element |
| **Total** | **100** | **XX / 100** | |

### Actionable Findings (Ordered by Severity)
- **[CRITICAL / FAIL]** `path:line` — Issue & exact fix required before PR/submission.
- **[ADVISORY / WARN]** `path:line` — Rubric or formatting refinement recommended.
- **[VERIFIED]** Key advisor requirements confirmed intact.
```
