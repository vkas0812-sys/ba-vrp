# BA-VRP — Biosecurity-Aware Vehicle Routing Problem (Paper 1 & Master's Thesis)

> **Master's Thesis & Paper 1 Repository** — Fixed-Station Fuzzy–Neutrosophic Biosecurity-Aware Vehicle Routing Problem (**BA-VRP**) for Animal-Feed Distribution under African Swine Fever (ASF) Threat.  
> **Author:** Vương Khả Anh Sơn (`MLSIU24033`) | **Advisor:** Dr. Hà Thị Xuân Chi (IEM-IU, VNU-HCMC)

| Companion Repositories | Scope |
| :--- | :--- |
| **`vkas0812-sys/ba-vrp` (This repo — Paper 1 & Thesis)** | Fixed-Station Biosecure VRP ($y_w = \bar{y}$), continuous contamination memory $\rho \in [0,1]$, SVNS $\to$ TFN $\to$ right $\alpha$-cut, exact zero-MILP **`A2-Profile`** solver (`14/14` Static Pareto in `0.176 s`, `223.1×` over Wang et al., 2023 `A1`; `147/147` exact Contamination-Memory Pareto on `laya`, `2.30×` over `A1`), **22 Lean 4 theorems**, full IEM Thesis (`doc/thesis/`). |
| **`vkas0812-sys/ba-lrp` (Paper 2 Extension)** | Endogenous 10-Station C&D Location-Routing Problem ($y_w \in \{0,1\}$), persistent-pool Column Generation with zero-state 3-farm Subset-Row cuts **`A2-CG-SR`** (`16.50% → 0.00%` root gap, `13/13` LRP Pareto), extending Zhao et al. (2025) & Oppen et al. (2010). |
| **`vkas0812-sys/ba-vrp-thesis` (Original Archive)** | Original combined monorepo preserving full git history of both phases. |

---

## Repository Structure

```text
ba-vrp/
├── doc/
│   ├── references/                 # SSOT bibliography (40 Q1/Q2 VRP/Biosecurity/Fuzzy/ε-C entries, 20 <citekey>.pdf files)
│   └── thesis/                     # Master's Thesis source (Markdown -> IEM Word .docx & XeLaTeX .pdf)
├── experiments/
│   └── ba_vrp_benchmark/           # C++17 A2-Profile & ESPPRC engines, Exp 2/4, 30-inst scaling, 3-layer exact verification
├── lean/
│   └── BaVrpProofs.lean            # 22 machine-checked Lean 4 (v4.36.0) VRP theorems (0 sorry)
├── scripts/
│   └── audit_references/           # 3-layer Crossref/DOI, SSOT sync & PDF verification toolkit
└── .github/workflows/              # Automated CI: Lean 4 + C++17 tests, Bibliography Audit, Thesis Build
```

## Quick Verification

```bash
# 1. Machine-check all 22 Lean 4 VRP theorems (0 sorry)
lean -DwarningAsError=true lean/BaVrpProofs.lean

# 2. Build C++17 engines (-Wall -Wextra -Werror) & run fault-injection + Pareto + brute-force oracle tests
make -C experiments/ba_vrp_benchmark test

# 3. Audit 40-entry SSOT bibliography & PDF sync
python3 scripts/audit_references/build_ref_views.py doc/references --check
python3 scripts/audit_references/audit_local_pdfs_and_sync.py doc/references --strict

# 4. Render Master's Thesis to Word (.docx) & XeLaTeX PDF (.pdf)
make -C doc/thesis all
```

## Branches

- `main`: Verified release baseline for Paper 1 / Master's Thesis (`BA-VRP`).
- `paper/ba-vrp`: Active Paper 1 / Thesis manuscript development branch.
