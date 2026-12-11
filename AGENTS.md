# Repository Agent Rules (`vkas0812-sys/ba-vrp`)

This repository contains the **Fixed-Station Biosecurity-Aware Vehicle Routing Problem (`BA-VRP`)** Paper 1 & Master's Thesis (`M.Eng. IEM-IU, VNU-HCMC`), positioned at four-axis taxonomy coordinate **`(D3, N3, O2, U2b)`**.

## Mandatory Git & Pull Request Workflow (Human Merge Only)

1. **PR-Only Trunk-Based Workflow:** Never push commits directly to `main`, and never update `main` directly via `git push` or GitHub API.
2. **Human Merge Only:** Agents are **strictly forbidden** from merging Pull Requests (`gh pr merge`, GitHub merge API, or local merge-and-push to `main`). Only the repository owner (`vkas0812-sys`) merges PRs.
3. **Required Workflow:**
   - Create a descriptive feature branch (e.g., `feat/...`, `fix/...`, `docs/...`, `chore/...`) from the latest `origin/main`.
   - Commit and push only the feature branch.
   - Open a Pull Request targeting `main`, share the PR link with the user, and wait for the user to review and merge.
4. **Scope Separation (`R4.6`):** Keep this repository strictly focused on **Fixed-Station `BA-VRP`** ($y_w = \bar{y}_w$, zero endogenous opening cost $f_w y_w$). Endogenous C&D location-routing (`BA-LRP`, $y_w \in \{0,1\}$ with Theorems `20–23`) belongs exclusively in `vkas0812-sys/ba-lrp`.
5. **Copyright & Build Hygiene:** Never commit copyrighted publisher PDFs (`doc/references/pdfs/*.pdf` is gitignored) or generated thesis build artifacts (`doc/thesis/output/*` is gitignored). Author-created defense handouts belong compressed under `doc/handouts/`.

---

## Canonical Repo Ground-Truth Snapshot (Do Not Regress)

Every agent editing docs, code, or summaries MUST stay synchronized with these locked repository facts:

- **Unified Three-Tier Solver Spine (`n = 12..400`, `11` native C++17 engines `-O3 -Wall -Wextra -Werror`):**
  1. **Tier 1 (`n <= 16`, tested up to `n = 20`):** Zero-MILP exact **`A2-Profile`** (`14/14` Static in `0.176 s` [`223.1×` vs. `A1`]; `147/147` Memory `laya` in `79.2 s` [`2.30×` vs. `A1`]; Track 1A `35/35` on `n=12,16` [`288.09×` `n12`]; Track 1B `35/35 = 100%` complete; **`55/55` archived IBM/ZIB QOBLIB `XSH-n20-k4`** CVRP in `1.985 s` wall / `1.662 s` C++ [`>928×` vs. `B0`, `3,238×` join vs. `B1`]; `229/229` HiGHS SP-MILP exact match at `30.59×` `n12` / `10.29×` `n16` / `13.53×` overall join speedup; and beats **Gurobi 14.0.0 WLS** `10/10` total [**`1.86×`**] / `8/10` pure [`1.39×` join] on `n=16` & **`60.26×`** join across `55/55` QOBLIB while standalone Gurobi 2-index SCF hits `0/55` incumbents at `5 s` and `0/6` certified optima at `60 s`) + native **`A2-Fuzzy-InSolver`** (`3-Cut` / `Credibility Cr >= 0.90`).
  2. **Tier 2 (`n ∈ {35, 55, 100}`):** 64-bit **`A2-Beam-VRP`** (`0.28%` `n=12` gap; Solomon `n=35,55` 1-pass `HV 0.8320`, Friedman $p = 7.35 \times 10^{-7}$; 10-seed equal-budget unified-box control `360/360` runs retaining deepest `min Ω = 10.89`, $p_{\text{Holm}} \le 0.0068$) & 128-bit **`A2-Beam-FullSpec`** (`6/6` Full SINTEF Solomon `n = 100` `(G1)–(G9)` HV `0.8150` & Best-Cost `2804.5` wins in `5.86 s`).
  3. **Tier 3 (`n ∈ {100, 200, 300, 400}`):** Zero-MILP multi-depot **`Evo-HGS-LNS-9C`** (`libvrp9c_fast.so`, `TestLarge30` `360/360` equal-budget runs `4–10 s`: `#1` Best Cost `6066.4 ± 81.3`, `#1` `n=400` HV `0.5309`, `30/0/0` vs. `ALNS-Base-9C`, $p_{\text{Holm}} = 9.31 \times 10^{-9}$).
- **Epistemic Stress Verification (`Table 5.13`):** `50,000`-draw $\times$ `8`-regime Monte Carlo (`76.8M` trajectories) proves `PreDefuzz_a080` produces `133/469` false-feasible routes and `52.56%` exceedance (`25.23%` `R1`, `78.12%` `R2`), reduced by **`InSolver_cr090`** to `14.38%` overall (`0.06%` `R1`, `0.87%` `R2`).
- **Formal Proofs, Benchmarks & Deliverables:**
  - **Lean 4 (`v4.36.0`):** `27` core VRP theorems (`1–19, 24–31`; `31` total declarations, `0 sorry`, `0` custom axioms) in `lean/BaVrpProofs.lean`.
  - **Benchmark Inventory:** `185` BA-VRP instances (`79` core in `experiments/ba_vrp_benchmark/` + `106` extended 9C/multi-depot in `experiments/full_operational_vrp_benchmark/`) plus `35` additional archived QOBLIB pure-CVRP `XSH-n20-k4-21..55` instances (`55/55` QOBLIB total = `220` archived instances; `109+` reported directly in Ch. 5 tables), all audited by zero-import validators (`6/6` core, `10/10` FullSpec `n100`, `360/360` `TestLarge30`, `55/55` Rust `check_cvrp` + pure-Python `EUC_2D`, `12/12` Full Ch.4 `(G1)–(G9)` with repaired `Q_small = 3 t` for `V_small` Farm F1).
  - **Thesis Outputs & Handouts:** `BA_VRP_Master_Thesis.{docx,tex,pdf}` (`125` pages via `make -C doc/thesis all`), `40/40` Q1/Q2 SSOT bibliography (`65.0% >= 2021`), and `doc/handouts/BA_VRP_Defense_Handouts_Pack.zip` (`12` author-created defense & IT handouts).

---

## Standardized Repo & Defense-Readiness Audit Protocol (All AI Agents)

Every AI agent reading, editing, reviewing, or preparing a Pull Request touching `doc/thesis/`, `doc/paper1/`, `doc/references/`, `doc/handouts/`, `experiments/`, or `lean/` MUST execute this **3-Layer Audit Protocol** before reporting completion:

### Layer 1 — Deterministic Automated Gates

Run the repository verification suite corresponding to your changes (automated CI enforces all gates on every PR via [`.github/workflows/build-thesis.yml`](.github/workflows/build-thesis.yml)):

1. **Thesis Build & Schema Check:** `make -C doc/thesis check` (and `make -C doc/thesis all` when Pandoc + XeLaTeX are available to render `BA_VRP_Master_Thesis.{docx,tex,pdf}`).
2. **25-Gate IEM-IU + OR/VRP Referee Rubric Audit:**
   `python3 .agents/skills/iem-thesis-rubric-audit/scripts/audit_thesis_rubric.py --thesis-dir doc/thesis --referee --strict` (target: **`25 PASS, 0 WARN, 0 FAIL`**).
3. **14-Gate End-to-End Claim-to-Data Consistency:**
   `python3 scripts/verify_consistency.py --strict` (add `--require-rendered` after `make -C doc/thesis all`; target: **`14 PASS, 0 WARN, 0 FAIL`**).
4. **Bibliography SSOT Sync:**
   `python3 scripts/audit_references/build_ref_views.py doc/references --check` (`40/40` entries in sync).
5. **Formal Proofs & All 11 C++17 Engines (when `lean/` or `experiments/` changes):**
   - `lean -DwarningAsError=true lean/BaVrpProofs.lean` (`0 sorry`, `0` warnings).
   - `make -C experiments/ba_vrp_benchmark test test-full-ch4` (core `6/6`, FullSpec `n100` `10/10`, Full Ch.4 `(G1)–(G9)` `12/12`).
   - `make -C experiments/full_operational_vrp_benchmark test test-large` (`56/56` `vrp9` + `50/50` `n=100..400` SHA-256 witnesses & `800+`-route C++/Python `< 1e-9` parity).

### Layer 2 — Empirical IEM-IU Defense Committee Red-Flag Audit (`G1`–`G7`)

Load [`.agents/skills/iem-thesis-rubric-audit/SKILL.md`](.agents/skills/iem-thesis-rubric-audit/SKILL.md) and cross-check changes against the standardized IEM-IU Defense Committee Question & Critique Bank in [`.agents/skills/iem-thesis-rubric-audit/references/iem_defense_committee_questions.md`](.agents/skills/iem-thesis-rubric-audit/references/iem_defense_committee_questions.md) (synthesized from 83 real IEM-IU thesis evaluation forms and defense memos):

| Group | Mandatory Check Before Approving / Reporting Work | BA-VRP SSOT Guard |
| :---: | :--- | :--- |
| **`G1`** | Title ↔ RQ1–RQ3 ↔ Outcome Objectives ↔ Ch. 4 Math ↔ Ch. 5–6 align 1-to-1; novelty vs. 3 key papers explicit; 5 out-of-scope boundaries locked (`§4.4.4`). | `SCOPE-MAIN`, `(D3, N3, O2, U2b)`, Fixed-Station $y_w = \bar{y}$ (`R4.6`) |
| **`G2`** | Thematic synthesis (never study-by-study summary); explicit feature comparison matrix; `>= 50%` 5-year Q1/Q2 recency (`65.0%` actual); zero uncited/arXiv claims. | `FMT-BIB-RECENCY`, `40/40` SSOT, 3 locked key papers (`Table 2.2`) |
| **`G3`** | `5W1H` input traceability; calibrated synthetic vs. real data clearly disclosed; `Q_small = 3 t` No-Split feasibility verified; strict `train/val/test` separation (`SHA-256`). | `Table 3.2`, `REF-DATA-FEASIBILITY`, `185` instances (`ba_vrp` + `full_op`) |
| **`G4`** | Formula indices/units match all 11 C++17 engines; closed `G1`–`G9` (`Eqs. 4.1–4.14`); exact-mask zero-state 3-SR cuts explained; `In-Solver TFN` justified. | `lean/BaVrpProofs.lean` (`27` core / `31` decl.), `REF-FORMULATION-TIGHTNESS` |
| **`G5`** | Fair multi-seed & equal-wall-clock controls (Friedman/Wilcoxon + Holm $p_{\text{adj}}$); honest reporting of discrete-MILP equal-budget ceiling; 3-layer exact oracle. | `Tables 5.1–5.6, 5.11–5.13`, `REF-BENCHMARK-FAIRNESS`, `76.8M` MC |
| **`G6`** | Quantified *Price of Biosecurity* (`+23.65%..+60.32%`), Economic/Social/Biosecurity impacts, `Rolling-Horizon Re-Dispatch SOP` (`< 1 min`), honest First-Principles audit (`Eq. 4.3` vs `M1`). | `M0` vs `M2`, `Tables 5.7–5.10`, `§5.8`, `§6.3` |
| **`G7`** | 100% numeric sync across Abstract, Ch. 1–6, `README.md`, `AGENTS.md`, `doc/paper1/`, `doc/handouts/`, `.tex`, `.docx`, `.pdf`; `>= 300 dpi` figures (`Fig. 3.1`, `Fig. 3.2`). | `verify_consistency.py` (`14/14`), `audit_thesis_rubric.py` (`25/25`) |

### Layer 3 — Standardized Audit Reporting

Whenever asked to review, audit, or summarize changes, report: **(a)** Layer-1 script exit statuses (`PASS`/`WARN`/`FAIL` counts), **(b)** Layer-2 `G1`–`G7` red-flag status with exact `file:line` citations, and **(c)** any unresolved defense risk requiring owner (`vkas0812-sys`) approval.
