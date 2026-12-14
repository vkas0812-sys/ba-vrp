# Pure Fixed-Station Full Operational BA-VRP Benchmark (`experiments/full_operational_vrp_benchmark/`)

Standardized **56-instance** Pure Fixed-Station BA-VRP benchmark (`y_bar_w` exogenous, **ZERO LRP** `y_w` or `f_w` terms) enforcing **all 9 Chapter 4.4 constraint groups (`G1`–`G9`)**, **Bi-Objective (`Z_cost`, `Omega_defuzz`) Pareto evaluation**, and an end-to-end **Fuzzy-In / Defuzzify-Last** uncertainty pipeline (`SVNS -> TFN propagation -> final-step defuzzification`).

> **Locked Tier-3 Architecture (`Ch. 4 §4.5.4` & `Ch. 5 §5.9.2`):** Within the Master's Thesis unified three-tier solver spine (`n = 12..400`), zero-MILP **`Evo-HGS-LNS-9C`** ([`hgs_lns_9c.py`](hgs_lns_9c.py) + [`vrp9c_fast_core.cpp`](vrp9c_fast_core.cpp)) is the official Tier-3 solver for ultra-large multi-depot instances (`n = 100..400`), while `ALNS-Base-9C`, `A2-Beam-9C`, and `Corridor-A2-LNS-9C` serve as controlled equal-budget comparators/ablations.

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
| [`generate_largescale_benchmark.py`](generate_largescale_benchmark.py) | Deterministic 50-instance Multi-Depot Large-Scale generator (`n = 100, 200, 300, 400`; `10 train / 10 val / 30 test`) |
| [`vrp9c_fast_core.cpp`](vrp9c_fast_core.cpp) / [`fast_core_bindings.py`](fast_core_bindings.py) | Zero-bitwidth-limit C++17 9C+TFN evaluator, VND polisher (`2-opt`/`Or-opt`/`Theorem-14` wash shift), C++ vehicle insertion kernel, & 512-bit Beam ESPPRC subset pricer |
| [`hgs_lns_9c.py`](hgs_lns_9c.py) / [`evolve_largescale_hgs.py`](evolve_largescale_hgs.py) | `0`-MILP `Evo-HGS-LNS-9C` metaheuristic (Clarke-Wright `V_small`-first savings, delta-cached Regret-2, Cross-Depot VND, Pareto Set-Cover Crossover) + train/val structural evolution |
| [`corridor_a2_lns_9c.py`](corridor_a2_lns_9c.py) / [`calibrate_corridor_a2.py`](calibrate_corridor_a2.py) | `Corridor-A2-LNS-9C` subproblem matheuristic (trip-aligned spatial + bottleneck corridor decomposition with exact residual `ws_cap_rem` & Late-Defuzz SP-MILP) |
| [`test_largescale_suite.py`](test_largescale_suite.py) | `50/50` large-scale SHA-256/witness integrity + `800+` route C++/Python `< 1e-9` parity + speedup tests |
| [`run_largescale_test30_benchmark.py`](run_largescale_test30_benchmark.py) | Sequential 3-seed equal-time (`4/6/8/10s`) benchmark on 30 unseen test instances (`360` runs, `100%` validator verified) |
| [`results/RESEARCH_LOOP_LOG.md`](results/RESEARCH_LOOP_LOG.md) | Controlled `10 val` closed-loop ablation log (`Phase 0`, `Loop 1`, `Loop 2`, `Track 3A`, `Track 3B`) |
| [`results/LARGESCALE_N100_N400_BENCHMARK_REPORT.md`](results/LARGESCALE_N100_N400_BENCHMARK_REPORT.md) | Independent `TestLarge30` report (Friedman/Wilcoxon-Holm, Anytime HV `25->100%`, Early-vs-Late audit) |
| [`run_hgs_gurobi_sp_polish_n400plus.py`](run_hgs_gurobi_sp_polish_n400plus.py) | Optional Tier-3+ (`n = 400..600`, `Gurobi WLS`) `Evo-HGS-LNS-9C` + SP-Polishing Pareto benchmark |
| [`audit_sp_polish_n400plus_validity.py`](audit_sp_polish_n400plus_validity.py) | Forensic causal audit (`H1`–`H4`: SameTime, `2x`, `StrictDom`, `3` seeds, cost/wash decomposition) |
| [`plot_sp_polish_n400plus_analysis.py`](plot_sp_polish_n400plus_analysis.py) | Generates `300`-DPI diagnostic figures `fig_sp_polish_n400_n600_audit.png` & `fig_sp_polish_hv_tradeoff_n400_n600.png` |
| [`results/LARGESCALE_N400_N600_GUROBI_SP_POLISH_REPORT.md`](results/LARGESCALE_N400_N600_GUROBI_SP_POLISH_REPORT.md) | Deep analytical report for `n = 400..600` SP-Polishing + forensic audit CSV/JSON & figures |

## Quick Start (Pure Python 3 Stdlib — Zero External Dependencies)

```bash
make generate     # Regenerate all 56 Pure VRP instances, manifest, witnesses, and summaries
make test         # Run full unit + 9-constraint fault-injection + 56/56 witness & SHA-256 test suite
make audit        # Run generate + test

make build-fast   # Compile C++17 fast core (libvrp9c_fast.so, -O3 -std=c++17 -Werror)
make test-large   # Verify 50/50 n=100..400 witnesses + 800-route C++/Python differential parity
```
