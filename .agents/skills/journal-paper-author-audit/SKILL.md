---
name: journal-paper-author-audit
description: >-
  Authors, re-angles, verifies, and audits Q1/Q2 research manuscripts for specific target
  journals (Computers & Industrial Engineering [CAIE], Expert Systems with Applications
  [ESWA], Journal of Industrial and Production Engineering [JIPE], or any new venue).
  Instructs the agent to perform live web search for the journal's latest Guide for
  Authors, Aims & Scope, impact metrics, and recent papers, store standards in the
  Journal Standards Vault (vault/), tailor the manuscript's unique editorial identity
  ("tầm riêng"), and run two strictly separated tools: scripts/verify_manuscript.py
  (format, citations, 85-char highlights, double-blind hygiene) and scripts/audit_manuscript.py
  (100-point Q1/Q2 editorial readiness & desk-reject audit).
---

# Journal-Specific Authoring, Standards Vault & Audit Skill

Enforces journal-by-journal differentiation ("tầm riêng"), live standards verification, deterministic format compliance, and Q1/Q2 peer-review readiness across academic manuscripts.

## Directory Architecture (Separated Vault, Verify, & Audit)

- **`vault/`** — The **Journal Standards Vault** storing machine-readable JSON gates + qualitative Markdown editorial rubrics:
  - [vault/caie_elsevier.json](vault/caie_elsevier.json) & [vault/caie_elsevier.md](vault/caie_elsevier.md) (*CAIE*, Elsevier, IF `7.3`, CiteScore `13.2`, Q1)
  - [vault/eswa_elsevier.json](vault/eswa_elsevier.json) & [vault/eswa_elsevier.md](vault/eswa_elsevier.md) (*ESWA*, Elsevier, IF `9.4`, Q1)
  - [vault/jipe_taylor_francis.json](vault/jipe_taylor_francis.json) & [vault/jipe_taylor_francis.md](vault/jipe_taylor_francis.md) (*JIPE*, Taylor & Francis, IF `3.4`, Q1/Q2)
  - [vault/generic_journal_template.json](vault/generic_journal_template.json) — schema for onboarding any new journal.
- **[scripts/verify_manuscript.py](scripts/verify_manuscript.py)** — Standalone deterministic technical verifier (zero editorial opinions: Abstract word limits & zero-citation check, Highlights count & rendered `<=85`-char check, Graphical Abstract check, Keyword overlap check, strict Double-Blind anonymization check, BibTeX style & missing-key check, 5-year recency check, LaTeX syntax hygiene).
- **[scripts/audit_manuscript.py](scripts/audit_manuscript.py)** — Standalone 100-point Q1/Q2 editorial & "tầm riêng" auditor evaluating 6 weighted pillars, Desk-Reject blockers, Major Revision gaps, and generating Markdown/JSON audit reports.

---

## Mandatory 4-Phase Workflow

### Phase 1 — Live Journal Standards & Recent-Literature Deep-Search (Always First)

Before writing or auditing any manuscript, **never rely solely on memory**:
1. Run targeted `search_web` queries for the target journal's current **Guide for Authors / Instructions for Authors**, **Aims & Scope**, **Impact Factor / CiteScore**, **peer-review anonymization model** (double-anonymized vs. single-anonymized), **word/abstract/highlight/graphical-abstract limits**, and **reference style** (APA, Harvard, NLM/Vancouver, IEEE).
2. Inspect 2–3 recently published papers (`2025`–`2026`) from that exact journal to verify section cadence, nomenclature conventions, table/figure density, and typical experimental rigor.
3. Update `last_verified_date` and thresholds in `vault/<journal>.json` & `vault/<journal>.md` (or create a new profile from `vault/generic_journal_template.json`).

### Phase 2 — Journal-Specific Re-Angling & Authoring ("Tầm Riêng")

Tailor the **title, abstract, introduction hook, Section 2 synthesis, method framing, ablation choice, and managerial conclusions** specifically to the target journal rather than cloning a generic draft:

- **CAIE (Elsevier `cas-dc`, Harvard Author–Year):** Highlight the **computerized methodology delta** solving a concrete **Industrial Engineering** problem (9-constraint systems formulation, exact + matheuristic algorithm innovation, complexity/propositions, statistical parameter sensitivity, industrial engineering managerial insights, mandatory separate visual **Graphical Abstract**, `5,000`–`10,000` words, `>= 40` refs).
- **ESWA (Elsevier `elsarticle` APA Author–Year):** Highlight **Expert / Intelligent Systems + Real-World Application Utility** (knowledge representation, SVNS-to-TFN uncertainty inference engine, architectural module diagram, **quantitative ablation of the intelligent/uncertainty module** such as 50k Monte Carlo stress, formal theorem proving, practical deployment SOP, **strict double-blind stripping** onto a separate Title Page, `6,000`–`10,000` words, `>= 45` refs).
- **JIPE (Taylor & Francis, NLM Numeric `[1]`):** Highlight **Industrial & Production Operations** (manufacturing/feed-mill logistics, industry case parameters, OR/soft computing integration, **direct dialogue with JIPE / Asian IE literature**, non-overlapping keywords vs. Title, zero citations in Abstract, `6,000`–`10,000` words, `>= 35` refs, T&F declarations).
- Always prepare **two clean deliverables** when submitting to a double-anonymized journal: (i) the scrubbed **Blinded Main Manuscript** + (ii) a separate **Title Page** containing author names, ORCIDs, affiliations, CRediT, funding, COI, and public repo links.

### Phase 3 — Run Standalone Technical Verification (`verify_manuscript.py`)

Execute deterministic verification in **both** modes (`submission` before portal upload; `camera_ready` after acceptance):

```bash
python3 .agents/skills/journal-paper-author-audit/scripts/verify_manuscript.py \
  --tex doc/paper1/journal_manuscripts/01_CAIE_Elsevier_Sample.tex \
  --journal caie --mode submission --strict

python3 .agents/skills/journal-paper-author-audit/scripts/verify_manuscript.py \
  --tex doc/paper1/journal_manuscripts/01_CAIE_Elsevier_Sample.tex \
  --journal caie --mode camera_ready --strict
```

Every `FAIL` in `--mode submission` (e.g., author leakage in ESWA/CAIE/JIPE, wrong `\bibliographystyle` or `\citet` in NLM, `>85`-char highlight, citations inside Abstract) is a **hard administrative or desk-reject hazard** that must be fixed before advancing.

### Phase 4 — Run Separate Editorial Audit (`audit_manuscript.py`) & 2-Seat Referee Critique

Run the 100-point editorial auditor to measure alignment with the journal's "tầm riêng" and full-paper depth:

```bash
python3 .agents/skills/journal-paper-author-audit/scripts/audit_manuscript.py \
  --tex doc/paper1/journal_manuscripts/02_ESWA_Elsevier_Sample.tex \
  --journal eswa --mode submission \
  --md /tmp/eswa_audit.md --json /tmp/eswa_audit.json
```

Then supplement the script's quantitative scores with a **2-Seat Peer-Review Simulation**:
- **Seat 1 (Associate Editor — Scope & "Tầm Riêng"):** Would an AE handling *this exact journal* immediately recognize why this paper belongs in CAIE / ESWA / JIPE rather than a sister venue, or desk-reject it as out-of-scope / incremental / under-length?
- **Seat 2 (Domain Technical Referee):** Are all formulations closed, are baselines fair (`Threads=1`, equal-budget), are statistical tests & ablations aligned with the headline claims, and are limitations candid?

Iterate Phases 2–4 until `--mode submission` passes `0` Desk-Reject blockers and reaches **`>= 85/100` (`MINOR_REVISION` / `SUBMISSION_READY`)**.
