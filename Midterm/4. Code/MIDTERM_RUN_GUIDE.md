# Folder 4 — Source Code & Reproducibility Guide (`BA-VRP` Midterm)

## 1. Repository & Commit Provenance
- **Repository:** `https://github.com/vkas0812-sys/ba-vrp.git`
- **Locked Midterm Commit SHA:** `054226520e52d2918474c2078b61028c0bbc0fb1`
- **Bundled At:** `2026-12-14T12:24:25Z`
- **Clean-Bundle Hygiene:** Excludes `.git/`, `.github/`, `.env*`, API/license tokens, virtual environments (`venv/`, `.venv/`), caches (`__pycache__/`, `.pytest_cache/`), compiled binaries (`*.so`, `*_bin`), `doc/paper1/`, and `doc/references/pdfs/`.

## 2. Dependencies & Environment
- **Core Solver / Validation Stack (open-source, zero license tokens required):**
  - `g++` or `clang++` supporting **C++17** (`-O3 -std=c++17`)
  - **Python 3.11+** with packages from `experiments/ba_vrp_benchmark/requirements.txt` (`scipy>=1.13` with bundled `HiGHS`, `numpy`, plus `matplotlib` for figures)
  - Thesis build & audit extras (`doc/thesis/scripts/requirements.txt`): `python-docx`, `pyyaml`, `pymupdf` (`fitz`), `Pandoc`, and `XeLaTeX` (optional PDF check)
- **Optional Verification Tools:**
  - **Lean 4 (`v4.36.0`):** Checks `lean/BaVrpProofs.lean` (`27` core VRP theorems / `31` declarations, `0 sorry`)
  - **Commercial MILP Solvers (optional Layer 2/3 & Hybrid checks):** `Gurobi 14.0+` (`gurobipy`) and `IBM ILOG CPLEX 22.2+` (`docplex` / `cplex`) — **no license keys or WLS tokens are stored in this bundle**; all scripts run in open-source `HiGHS` or `--skip-commercial` fallback mode when absent.

## 3. Clean-Room Verification & Build Commands (Run from `4. Code/`)

```bash
# 1. Compile all C++17 engines & run core/worked-example/Full-Spec validator suites (zero tokens needed)
make -C experiments/ba_vrp_benchmark test
make -C experiments/ba_vrp_benchmark test-worked-example

# 2. Run Full Ch.4 (G1-G9) & Multi-Depot TestLarge30 validator suites
make -C experiments/ba_vrp_benchmark test-full-ch4
make -C experiments/full_operational_vrp_benchmark test test-large

# 3. Verify Bibliography SSOT (40 entries) and Thesis Markdown + Template inputs
python3 scripts/audit_references/build_ref_views.py --check doc/references
make -C doc/thesis check
```

## 4. Reproducing Specific Midterm Tables & Figures
- **Ch. 4 Worked Example (`§4.7`, `Tables 4.6–4.7`):** `python3 experiments/ba_vrp_benchmark/verify_ch4_worked_example.py --full-frontier`
- **Ch. 5 `Exp 2` & `Exp 4` (`Tables 5.1–5.2, 5.8`):** `make -C experiments/ba_vrp_benchmark exp2 exp4`
- **Three-Layer Oracle & Arc/SP MILP (`§5.4`, `Table 5.4`):** `make -C experiments/ba_vrp_benchmark exact-verify`
- **QOBLIB `55/55` SplitMix64Hash + Δ-Slack Ablation (`§5.3`):** `make -C experiments/ba_vrp_benchmark qoblib-xsh20`
- **Solomon `n = 100` (`§5.9.1`) & Multi-Depot `TestLarge30` (`§5.9.2`):** `make -C experiments/ba_vrp_benchmark fullspec-n100` and `python3 experiments/full_operational_vrp_benchmark/run_largescale_test30_benchmark.py`
- **Formal Proofs (`§5.4`):** `lean lean/BaVrpProofs.lean`
