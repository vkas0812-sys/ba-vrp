# Pure Fixed-Station Full Operational BA-VRP Benchmark (`experiments/full_operational_vrp_benchmark/`)

Standardized **56-instance** Pure Fixed-Station BA-VRP benchmark (`y_bar_w` exogenous, **ZERO LRP** `y_w` or `f_w` terms) enforcing **all 9 Chapter 4.4 constraint groups (`G1`–`G9`)**, **Bi-Objective (`Z_cost`, `Omega_defuzz`) Pareto evaluation**, and an end-to-end **Fuzzy-In / Defuzzify-Last** uncertainty pipeline (`SVNS -> TFN propagation -> final-step defuzzification`).

## Files & Architecture

| File | Purpose |
| :--- | :--- |
| [`SPECIFICATION.md`](SPECIFICATION.md) | Canonical Single Source of Truth math & JSON schema specification |
| [`fuzzy_late_engine.py`](fuzzy_late_engine.py) | Pure-stdlib SVNS Max-Indeterminacy aggregation, TFN propagation primitives, sign-locked wash duality, and final-step defuzzifiers (`right_alpha_cut`, `gmir`, `centroid`, `three_cut`) + early ablation baseline |
| [`validator.py`](validator.py) | Zero-solver-dependency 9-constraint Pure VRP validator, early-vs-late comparator, Pareto extractor, and 2D Hypervolume archive evaluator |
| [`generate_benchmark.py`](generate_benchmark.py) | Deterministic 56-instance suite generator (`1` Ch.4 reference + `55` `n12/n25/n50` scaling instances) + feasible witness verification |
| [`test_benchmark_suite.py`](test_benchmark_suite.py) | Unit tests for Fuzzy-In/Defuzzify-Last algebra, fault injection across all 9 constraints + Pure VRP scope guards, Pareto/HV tests, and `56/56` manifest/witness audit |
| [`data/manifest.json`](data/manifest.json) | Versioned SHA-256 manifest (`reference=1`, `train=15`, `val=10`, `test=30`) |
| [`data/baseline_witnesses.json`](data/baseline_witnesses.json) | Validated feasible baseline & biosecure trade-off witnesses (`eps = 50.0`, Late-Defuzzification) |
| [`results/instance_features.csv`](results/instance_features.csv) | Tidy per-instance structural, witness, and early-vs-late delta metrics |
| [`results/BENCHMARK_SUMMARY.md`](results/BENCHMARK_SUMMARY.md) | Suite summary metrics |

## Quick Start (Pure Python 3 Stdlib — Zero External Dependencies)

```bash
make generate   # Regenerate all 56 Pure VRP instances, manifest, witnesses, and summaries
make test       # Run full unit + 9-constraint fault-injection + 56/56 witness & SHA-256 test suite
make audit      # Run generate + test
```
