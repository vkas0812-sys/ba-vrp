---
name: iem-thesis-rubric-audit
description: >-
  Audits and scores Master's Thesis chapters (doc/thesis/) against Dr. Hà Thị Xuân Chi's
  advisor methodology standards (Fact & Figure problem statement, 14-feature VRP paper
  matrix, Flowchart/Alternatives justification, 5W1H data table, I-P-O system design),
  official IEM-IU Thesis Guidelines (Updated-03/2023) & Template (10/2023) regulations
  (A1/A2/A3 20-20-60 weights, 300-500-word Abstract, max 5 keywords, >=50% 5-year
  reference recency, >300 dpi figures, Appendix cross-references, Outcomes-not-Tasks
  objectives), Fixed-Station BA-VRP scope guard (y_w = y_bar), and 100-point Midway
  (20-40-30-10) & Final Defense (10-10-30-35-5-10) rubrics. Use when reviewing, scoring,
  revising, or pre-flight auditing thesis chapters before opening a PR or submitting
  drafts to the advisor, reviewer, or defense committee.
---

# IEM-IU & Advisor Thesis Rubric & Guidelines Audit Skill (`BA-VRP`)

Executes a deterministic + qualitative academic audit of `doc/thesis/` against **Dr. Hà Thị Xuân Chi's** supervision standards, the official **IEM-IU Thesis Guidelines (`03/2023`)**, and the **IEM Official Template (`10/2023`)** while enforcing the repository's **Fixed-Station `BA-VRP`** ($y_w = \bar{y}$) scope boundary.

## Canonical Reference Standards (One Level Deep)

- **[references/iem_advisor_rubric.md](references/iem_advisor_rubric.md)** — Sanitized SSOT for Midway (`20–40–30–10`) & Final Defense (`10–10–30–35–5–10`) 100-point rubrics, the Advisor's 14-column VRP paper-summary schema mapped to `Table 2.1`/`Table 2.2`, and `Fact & Figure` / `5W1H` / `I–P–O` blueprints.
- **[references/iem_format_and_chapter_guidelines.md](references/iem_format_and_chapter_guidelines.md)** — Official `IEM-IU Thesis Guidelines (03/2023)` + 18 Margin Comments + `Thesis_format_template.docx (10/2023)` authoring directives, `A1/A2/A3 (20%–20%–60%)` assessment scheme, 14-part binding sequence (`Appendices A–M`), typography reconciliation (`13 pt / 14 pt` TNR vs. template shell), and chapter-level writing rules.

## Audit & Scoring Workflow

### Step 1 — Run Deterministic 20-Gate Pre-Flight Auditor

Execute [scripts/audit_thesis_rubric.py](scripts/audit_thesis_rubric.py) from the repository root before qualitative grading (also enforced automatically in `.github/workflows/build-thesis.yml` after `make -C doc/thesis all`):

```bash
# Full 20-gate Markdown diagnostic (IEM 03/2023 Format + Citation Sync + Captions + Rendered DOCX + Scope + Rubric)
python3 .agents/skills/iem-thesis-rubric-audit/scripts/audit_thesis_rubric.py --thesis-dir doc/thesis

# Machine-readable JSON output or strict fail-on-warning gate
python3 .agents/skills/iem-thesis-rubric-audit/scripts/audit_thesis_rubric.py --thesis-dir doc/thesis --json
python3 .agents/skills/iem-thesis-rubric-audit/scripts/audit_thesis_rubric.py --thesis-dir doc/thesis --strict
```

Also verify build & bibliography sync gates when `doc/thesis/` or `doc/references/` changed:

```bash
make -C doc/thesis check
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
   - Does `Table 2.1` preserve VRP columns (`MD`, `HF`, `MT`, `MC/Acc.`, `Obj.`, `Risk Metric`, `Biosecurity/C&D`, `Uncertainty`, `Solution Method`), and does `Table 2.2` lock onto *Raba et al. (2022)*, *Wang et al. (2023)*, and *Ghosh & Roy (2023)*?
4. **Ch. 3 & Ch. 4 (`Alternatives` + `5W1H` + System `I–P–O` + Worked Example — `30–40%` of Grade):**
   - Does Ch. 3 evaluate **competing design alternatives** (`A0` vs. `A1` vs. `A2-Profile`; static vs. memory $\rho$; exact vs. `A2-Beam-VRP`) with explicit *Why / Pros & Cons / Problem Fit*?
   - Does the conceptual diagram model the **designed system's `I–P–O` pipeline (NOT thesis-writing steps)**, does `Table 3.2` answer `Where–When–How–How Many–What`, and does Ch. 4 include a **small worked numerical example** with separated transport vs. biosecurity constraints?
5. **Ch. 5 (`4 Mandatory Result Pillars` — `35%` of Final Grade):**
   - Verify all 4 pillars: *(i) head-to-head efficiency & 3-layer exact verification*, *(ii) controlled sensitivity sweeps including right $\alpha$-cut + ex-post TFN spread $[\Omega_L, \Omega_M, \Omega_R]$*, *(iii) **topic-specific** (non-generic) economic / social / environmental-biosecurity impacts*, and *(iv) applied multi-scale dispatch insights ($n \le 20$ and Solomon $n \in \{35, 55\}$)*.
6. **Ch. 6, Figures & Appendices (`Synthesis Only`, `> 300 dpi`, `Cross-Referenced Appendices`):**
   - Confirm Ch. 6 introduces **no new data/results**, answers RQ1–RQ3, and has zero proposal Gantt timelines.
   - Confirm all figures are `> 300 dpi` non-JPEG with proper copyright clearance; centered captions (`Table` above, `Figure` below, bold label).
   - Confirm every `Appendix A, B...` is cross-referenced from `Ch. 1–6`, opens with explanatory prose, has zero `XXX` placeholders, and carries zero unlabelled legacy `BO-BVRP-LRP` ($y_w \in \{0,1\}$) tables.

### Step 3 — Emit Standardized Scorecard Report

Present audit results using this template (selecting **Midway**, **Final Defense**, or **Both** as requested):

```markdown
## IEM-IU & Advisor Rubric Audit Report (`BA-VRP`)

- **Target Scope:** [Full Manuscript / Chapter X]
- **Pre-Flight Script Status:** [PASS / WARN / FAIL] (`X` passed, `Y` warnings, `Z` failures across 20 gates)
- **Fixed-Station `BA-VRP` Scope Guard ($y_w = \bar{y}$):** [CLEAN / LEAKAGE DETECTED]
- **IEM Assessment Context:** [A2 Midway (>50% pass) / A3 Final (20% Advisor + 20% Reviewer + 60% Committee)]

### Rubric Scorecard ([Midway 100-pt / Final Defense 100-pt])
| Criterion | Max | Est. Score | Evidence & Gap Assessment |
| :--- | :-: | :-: | :--- |
| ... | ... | ... | Cite exact `file:line` evidence and any missing rubric/guideline element |
| **Total** | **100** | **XX / 100** | |

### Actionable Findings (Ordered by Severity)
- **[CRITICAL / FAIL]** `path:line` — Issue & exact fix required before PR/submission.
- **[ADVISORY / WARN]** `path:line` — Rubric, IEM 03/2023 guideline, or formatting refinement recommended.
- **[VERIFIED]** Key advisor & IEM-IU requirements confirmed intact.
```
