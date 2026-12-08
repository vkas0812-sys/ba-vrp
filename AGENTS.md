# Repository Agent Rules (`vkas0812-sys/ba-vrp`)

This repository contains the **Fixed-Station Biosecurity-Aware Vehicle Routing Problem (`BA-VRP`)** Paper 1 & Master's Thesis.

## Mandatory Git & Pull Request Workflow (Human Merge Only)

1. **PR-Only Trunk-Based Workflow:** Never push commits directly to `main`, and never update `main` directly via `git push` or GitHub API.
2. **Human Merge Only:** Agents are **strictly forbidden** from merging Pull Requests (`gh pr merge`, GitHub merge API, or local merge-and-push to `main`). Only the repository owner (`vkas0812-sys`) merges PRs.
3. **Required Workflow:**
   - Create a descriptive feature branch (e.g., `feat/...`, `fix/...`, `docs/...`, `chore/...`) from `main`.
   - Commit and push only the feature branch.
   - Open a Pull Request targeting `main`, share the PR link with the user, and wait for the user to review and merge.
4. **Scope Separation:** Keep this repository strictly focused on **Fixed-Station `BA-VRP`** ($y_w = \bar{y}$, Paper 1 & Master's Thesis). Endogenous C&D location-routing (`BA-LRP`, $y_w \in \{0,1\}$) belongs in `vkas0812-sys/ba-lrp`.

## Standardized Repo & Defense-Readiness Audit Protocol (All AI Agents)

Every AI agent reading, editing, reviewing, or preparing a Pull Request touching `doc/thesis/`, `doc/paper1/`, `doc/references/`, `experiments/`, or `lean/` MUST execute this **3-Layer Audit Protocol** before reporting completion:

### Layer 1 — Deterministic Automated Gates

Run the repository verification suite corresponding to your changes (full CI enforces all thesis/data gates on every PR via [`.github/workflows/build-thesis.yml`](.github/workflows/build-thesis.yml)):

1. **Thesis Build & Schema Check:** `make -C doc/thesis check` (and `make -C doc/thesis all` when Pandoc + XeLaTeX are available).
2. **20-Gate IEM-IU & Advisor Rubric Audit:** `python3 .agents/skills/iem-thesis-rubric-audit/scripts/audit_thesis_rubric.py --thesis-dir doc/thesis --strict` (after `make -C doc/thesis all`; omit `--strict` before building `output/*.docx`).
3. **End-to-End Claim-to-Data Consistency:** `python3 scripts/verify_consistency.py` (add `--require-rendered` after building `.tex`/`.docx`/`.pdf`).
4. **Bibliography & PDF SSOT Sync:** `python3 scripts/audit_references/build_ref_views.py doc/references --check`.
5. **Formal Proofs & C++17 Engines (when `lean/` or `experiments/` changes):** `lean -DwarningAsError=true lean/BaVrpProofs.lean` and `make -C experiments/ba_vrp_benchmark test`.

### Layer 2 — Empirical IEM-IU Defense Committee Red-Flag Audit (`G1`–`G7`)

Load [`.agents/skills/iem-thesis-rubric-audit/SKILL.md`](.agents/skills/iem-thesis-rubric-audit/SKILL.md) and cross-check changes against the standardized IEM-IU Defense Committee Question & Critique Bank in [`.agents/skills/iem-thesis-rubric-audit/references/iem_defense_committee_questions.md`](.agents/skills/iem-thesis-rubric-audit/references/iem_defense_committee_questions.md) (synthesized from 83 real IEM-IU thesis evaluation forms and defense memos):

| Group | Mandatory Check Before Approving / Reporting Work | BA-VRP SSOT Guard |
| :---: | :--- | :--- |
| **`G1`** | Title ↔ RQ1–RQ3 ↔ Outcome Objectives ↔ Ch. 4 Math ↔ Ch. 5–6 align 1-to-1; novelty vs. key papers explicit; zero scope creep. | `SCOPE-MAIN`, Fixed-Station $y_w = \bar{y}$ (`R4.6`) |
| **`G2`** | Thematic synthesis (never study-by-study summary); explicit feature comparison matrix; `>= 50%` 5-year Q1/Q2 recency; zero arXiv/URL/uncited claims. | `FMT-BIB-RECENCY`, 3 locked key papers (`Table 2.2`) |
| **`G3`** | `5W1H` input traceability; real vs. synthetic datasets cleanly separated; justified distributions/assumptions; zero train/test leakage or text–table parameter drift. | `Table 3.2`, `experiments/ba_vrp_benchmark/data/` |
| **`G4`** | Formula indices/units match C++17 implementation; full Pareto frontier preserved; constraints cleanly separated; ML/fuzzy/heuristic choice justified over simpler baselines. | `lean/BaVrpProofs.lean`, `(G1)–(G9)`, `A2-Profile` |
| **`G5`** | Fair head-to-head baseline (`A0`/`A1`, Solomon baselines); multi-seed statistical tests (Friedman/Wilcoxon — never single-seed heuristic claims); controlled sensitivity & 3-layer exact oracle. | `Exp 2/4`, `M = 55`, Solomon $n \in \{35,55\}$ |
| **`G6`** | Quantified *Price of Biosecurity* without inflated savings; topic-specific **Economic, Social & Environmental/Biosecurity** impacts; realistic dispatch workflow. | `M0` vs `M2`, `Section 5.6.2` TFN spread audit |
| **`G7`** | 100% numeric sync across Abstract, tables, prose, `README.md`, `.tex`, `.docx`, `.pdf`; crisp captions & `>300 dpi` figures; cautious scientific phrasing. | `verify_consistency.py`, `audit_thesis_rubric.py` |

### Layer 3 — Standardized Audit Reporting

Whenever asked to review, audit, or summarize changes, report: **(a)** Layer-1 script exit statuses (`PASS`/`WARN`/`FAIL` counts), **(b)** Layer-2 `G1`–`G7` red-flag status with exact `file:line` citations, and **(c)** any unresolved defense risk requiring owner (`vkas0812-sys`) approval.
