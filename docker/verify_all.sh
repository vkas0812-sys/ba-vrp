#!/usr/bin/env bash
set -euo pipefail

echo "======================================================================"
echo " BA-VRP Reproducibility Verification Suite (Lean 4 + 11 C++17 Engines)"
echo "======================================================================"

echo "[1/5] Machine-checking Lean 4 proofs (23 core theorems, 0 sorry)..."
lean --version
if grep -En '^[[:space:]]*(sorry|admit|axiom[[:space:]])' lean/BaVrpProofs.lean; then
  echo "ERROR: Forbidden sorry/admit/axiom found!"
  exit 1
fi
lean -DwarningAsError=true lean/BaVrpProofs.lean
echo "  -> PASS: lean/BaVrpProofs.lean (0 sorry, 0 warnings)"

echo "[2/5] Running Core C++17 & Full Ch.4 (G1-G9) tests..."
make -C experiments/ba_vrp_benchmark test test-full-ch4

echo "[3/5] Running Large-Scale Multi-Depot n=12..400 tests & C++/Python parity..."
make -C experiments/full_operational_vrp_benchmark test test-large

echo "[4/5] Running Interactive Web App API integration tests..."
python3 -m unittest discover -s app -p "test_*.py" -v

echo "[5/5] Checking 40-entry SSOT bibliography sync..."
python3 scripts/audit_references/build_ref_views.py doc/references --check

echo "======================================================================"
echo " ALL BA-VRP VERIFICATION GATES PASSED"
echo "======================================================================"
