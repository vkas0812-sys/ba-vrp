# BA-VRP — Biosecurity-Aware Vehicle Routing Problem (Paper 1 & Master's Thesis)

> **Master's Thesis & Paper 1 Repository** — Fixed-Station Fuzzy–Neutrosophic Biosecurity-Aware Vehicle Routing Problem (**BA-VRP**) for Animal-Feed Distribution under African Swine Fever (ASF) Threat.  
> **Author:** Vương Khả Anh Sơn (`MLSIU24033`) | **Advisor:** Dr. Hà Thị Xuân Chi (IEM-IU, VNU-HCMC)

| Companion Repositories | Scope |
| :--- | :--- |
| **`vkas0812-sys/ba-vrp` (This repo — Paper 1 & Thesis)** | Fixed-Station Biosecure VRP ($y_w = \bar{y}$), continuous contamination memory $\rho \in [0,1]$, SVNS $\to$ TFN $\to$ right $\alpha$-cut + ex-post TFN spread audit, exact zero-MILP **`A2-Profile`** (`14/14` Static Pareto in `0.176 s` [`223.1×` over `A1`]; `147/147` exact Memory Pareto on `laya` [`2.30×` over `A1`]; `M = 55` scaling + 3-layer exact verification) & 64-bit **`A2-Beam-VRP`** (Solomon $n = 35, 55$, $p = 7.35 \times 10^{-7}$), **22 Lean 4 theorems**, positioned against **Raba et al. (2022)**, **Wang et al. (2023)**, and **Ghosh & Roy (2023)**. |
| **`vkas0812-sys/ba-lrp` (Paper 2 Extension)** | Endogenous C&D Location-Routing Problem ($y_w \in \{0,1\}$), persistent-pool Column Generation with zero-state 3-farm Subset-Row cuts **`A2-CG-SR`** (`16.50% → 0.00%` root gap, `M = 55` scaling, Exact B&P & Solomon $n = 55$ `A2-CG-Beam`), maintained separately as Companion Paper 2. |
| **`vkas0812-sys/ba-vrp-thesis` (Original Archive)** | Original combined monorepo preserving full git history of both phases. |

---

## Problem Statement

Animal-feed trucks serving livestock farms form an indirect contact network capable of spreading African swine fever (ASF), where a single farm incursion triggers mandatory 100% herd culling. Conventional feed VRPs minimize transport cost without pathogen states, and even biosecurity-aware feed routing (Raba et al., 2022) relies on static visit-order heuristics without on-route cleaning and disinfection (C&D). Meanwhile, infectious-risk VRP (Wang et al., 2023) and neutrosophic-fuzzy waste VRP (Ghosh & Roy, 2023) do not capture continuous path-dependent contamination memory $\rho \in [0,1]$, imperfect C&D attenuation, or zero-MILP exact Pareto enumeration.

> **Core Problem Statement:** Given a provincial network of feed depots ($|D| \ge 1$), risk-stratified livestock farms (including controlled high-risk zones requiring feed supply), and **pre-activated C&D wash stations ($y_w = \bar{y}$)** under epistemic ASF uncertainty, determine daily heterogeneous, multi-compartment, time-windowed vehicle routes and intermediate C&D wash detours that simultaneously minimize **total logistics cost** and **peak arc biosecurity risk** $\Omega = \max_r \omega_r x_r$—solved to provable Pareto optimality on small-to-medium networks (**exact `A2-Profile`**) and scaled via beam-guided column generation on large networks (**matheuristic `A2-Beam-VRP`**).

### Research Questions

- **RQ1 (Biosecurity Routing & Contamination Memory):** How should continuous contamination accumulation ($\rho \oplus s = s + (1-s)\rho$), arc distance decay ($e^{-\lambda d_{ij}}$), imperfect C&D washing ($\delta_h \rho$), and hard dirty-depot blocking ($z$) be formulated consistently in both arc-flow and Set-Partitioning / ESPPRC route models?
- **RQ2 (Epistemic Uncertainty & Pre-Defuzzification Audit):** How can incomplete, conflicting farm and C&D assessments be modeled via SVNS $(T,I,F) \to \text{TFN} \to \text{right }\alpha\text{-cut } U_\alpha$ ($\alpha = 0.80$) while transparently auditing ex-post TFN interval spread $[\Omega_L, \Omega_M, \Omega_R]$ across $\alpha \in [0, 1]$?
- **RQ3 (Multi-Scale Exact vs. Matheuristic Architecture):** How can we eliminate the MILP bottleneck and $\theta$-distortion of standard/weighted $\varepsilon$-constraint (`A0`/`A1`) via zero-MILP exact **`A2-Profile`** ($n \le 18$) and scale to regional Solomon networks ($n \in \{35, 55\}$) via **`A2-Beam-VRP`**?

---

## Repository Structure

```text
ba-vrp/
├── doc/
│   ├── paper1/                     # Paper 1 scope & standalone 3-Key-Paper VRP comparison (Raba 2022, Wang 2023, Ghosh & Roy 2023)
│   ├── references/                 # SSOT bibliography (40 Q1/Q2 VRP/Biosecurity/Fuzzy/ε-C entries, 20 <citekey>.pdf files, 100% Q1/Q2)
│   └── thesis/                     # Complete 6-Chapter Master's Thesis (Markdown -> IEM Word .docx & XeLaTeX .pdf)
├── experiments/
│   └── ba_vrp_benchmark/           # C++17 A2-Profile (Static + exact mode=1 Memory) & A2-Beam-VRP engines, Exp 2/4, Scaling, Solomon n=55, 3-Layer Exact & Sensitivity
├── lean/
│   └── BaVrpProofs.lean            # 22 machine-checked Lean 4 (v4.36.0) VRP theorems (0 sorry)
├── scripts/
│   └── audit_references/           # 3-layer Crossref/DOI, SSOT sync & PDF verification toolkit
├── AI_POLICY.md                    # Transparent AI usage, 3-tier disclosure & human-merge-only governance (adapted from QOBLIB)
└── .github/                        # Automated CI workflows & PR template with mandatory AI disclosure
```

## Quick Verification

```bash
# 1. Machine-check all 22 Lean 4 VRP theorems (0 sorry)
lean -DwarningAsError=true lean/BaVrpProofs.lean

# 2. Build C++17 engines (-Wall -Wextra -Werror) & run fault-injection + Pareto + brute-force oracle tests
make -C experiments/ba_vrp_benchmark test

# 3. Audit 40-entry Q1/Q2 SSOT bibliography & PDF sync
python3 scripts/audit_references/build_ref_views.py doc/references --check
python3 scripts/audit_references/audit_local_pdfs_and_sync.py doc/references --strict

# 4. Render Master's Thesis to Word (.docx) & XeLaTeX PDF (.pdf)
make -C doc/thesis all
```

## AI Policy & Disclosure

This repository enforces transparent AI usage, uniform verification standards, and human-only PR merges — see [`AI_POLICY.md`](AI_POLICY.md) for full rules (adapted from QOBLIB).

- **Repository disclosure:** `assisted` — research design, mathematical modeling, academic responsibility, and final PR merges are owned by **Vương Khả Anh Sơn** (`MLSIU24033`), with AI coding, Lean 4 formalization, and editing assistance independently verified via `lean` (`0 sorry`), C++17 brute-force/MILP checks, and 3-layer DOI audits.
- **Methodological AI components:** Stage-1 NLI/NLP risk-scoring scenarios (`deberta_ft`, `bart_mnli`, `laya`, `ensemble`) are documented separately as methodological components in Chapters 3–5.

## Branches

- `main`: Verified release baseline for Paper 1 / Master's Thesis (`BA-VRP`).
- `paper/ba-vrp`: Active Paper 1 / Thesis manuscript development branch.
