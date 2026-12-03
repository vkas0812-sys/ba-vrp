# BA-VRP Benchmark Suite (`experiments/ba_vrp_benchmark/`)

Fixed-station Biosecurity-Aware Vehicle Routing Problem (**BA-VRP**, Paper 1 & Master's Thesis) C++17 & Python benchmark suite.

## Core Solvers & Experiments

| File | Role |
| :--- | :--- |
| `bavrp_profile_engine.cpp` | Native C++17 **`A2-Profile`** engine: 1-pass dominance skyline + $2^{12}$ bitmask cover join (`0` MILPs, `14/14` exact Pareto points in `1.17 s`, `53.2x–56.4x` faster than Wang et al. 2023 `A1`) |
| `bavrp_profile_gen.cpp` | Generalized C++17 **`A2-Profile`** engine ($n \le 24$ farms, $W \le 12$ wash stations, sparse hash buckets, load-based completion-slack time clamping, sparse layered symmetry-broken bitmask join) |
| `join_only.cpp` / `join_only_gen.cpp` | Standalone C++17 symmetry-broken bitmask Pareto cover join over fixed-station route pools |
| `ch4_sr_price.cpp` | Native C++17 ESPPRC pricing kernel (invoked with 0 SR cuts in fixed-station VRP mode) |
| `run_exp2_clean.py` | **Exp 2 — Fixed-Station Bi-Objective VRP Benchmark (`n = 12`):** `A0` vs. `A1` (Wang et al., 2023) vs. `A2-Profile` |
| `exp4_asymmetric_fleet_demo.py` | **Exp 4 — Tight & Heterogeneous Fleet Sensitivity:** Asymmetric vs. equal compartment upgrades |
| `generate_scaling_instances.py` | **55-Instance Multi-Size Generator (`n = 12, 16, 20`):** `18` `n=12` + `17` `n=16` + `20` `n=20` inheriting QOBLIB `XSH-n20-k4-01..20.vrp` |
| `run_vrp_scaling_benchmark.py` | **Multicore `M = 55` Fixed-Station Scaling Suite:** `A0` vs. `A1` vs. `A2-Profile` (`--workers`, `--only-missing`, per-instance checkpointing) |
| `summarize_vrp_scaling_stats.py` | Nonparametric statistical evaluator (Wilcoxon signed-rank, rank-biserial $r$, Friedman/Holm, SGM) -> [`results/VRP_SCALING_BENCHMARK_REPORT.md`](results/VRP_SCALING_BENCHMARK_REPORT.md) |
| `run_vrp_exact_verification.py` | **Three-Layer Independent Exact Verification Suite:** (1) Pure-Python Brute-Force Oracle (`n=6,7` Static & Memory `10/10`), (2) Independent 2-Index Arc-Flow MILP (`exact_arc_baseline.csv`), (3) Exact Set-Partitioning MILP Cross-Check (`exact_sp_milp_check.csv`, `19/19` instances, `218/218` Pareto match) -> [`results/VRP_EXACT_VERIFICATION_REPORT.md`](results/VRP_EXACT_VERIFICATION_REPORT.md) |
| `independent_validator.py` | Zero-solver-dependency feasibility & objective recomputation checker (`validate_bavrp_solution` + `validate_general_bavrp_solution`) |
| `bavrp_vrp_beam_price.cpp` | 64-bit C++17 ESPPRC contamination-memory beam pricer (`libbavrpbeam.so`, $n \le 62$) over fixed active stations ($y_w = \bar{y}$) |
| `generate_vrp_large_n55_instances.py` | **Large-Scale Solomon Fixed-Station Generator (`n = 35, 55`):** 12 instances (`C101..RC201`) mirroring Wang et al. (2023) Section 6 |
| `run_vrp_large_n55_benchmark.py` | **Large-Scale Solomon Benchmark (`n = 35, 55`):** Exact `n = 12` calibration + `Wang2023-A4`, `Wang2023-A3`, `NSGA2-VRP`, and **`A2-Beam-VRP`** -> [`results/VRP_LARGE_SCALE_N55_REPORT.md`](results/VRP_LARGE_SCALE_N55_REPORT.md) |
| `run_vrp_sensitivity_suite.py` | **Multi-Parameter Sensitivity & Pre-Defuzzification Audit:** Policy `M0/M2` across 5 SVNS scenarios, $\alpha \in [0,1]$ TFN spread audit, and fleet/capacity sweeps -> [`results/VRP_SENSITIVITY_REPORT.md`](results/VRP_SENSITIVITY_REPORT.md) |
| `test_validator_fault_injection.py` | 6/6 fault-injection + differential engine check (`14/14` match) + heterogeneous validator + micro brute-force VRP oracle |

## Quick Start

```bash
pip install -r requirements.txt
make test           # Compile all 6 C++17 fixed-station engines + run full regression & micro-oracle suite
make exp2           # Chapter 4 Fixed-Station Bi-Objective VRP benchmark
make exp4           # Tight-fleet asymmetric capacity allocation demo
make scaling        # Run M = 55 multi-size scaling suite (n = 12, 16, 20) + Wilcoxon/Friedman report
make exact-verify   # Run 3-layer independent exact verification suite
make large-n55      # Run Solomon n = 35, 55 fixed-station benchmark (A2-Beam-VRP vs Wang2023-A3/A4 & NSGA2-VRP)
make sensitivity    # Run policy M0/M2, right alpha-cut TFN spread audit, and fleet/capacity sensitivity
```

## Key Verified Results

- **`M = 55` Small/Medium Exact Scaling ([`results/VRP_SCALING_BENCHMARK_REPORT.md`](results/VRP_SCALING_BENCHMARK_REPORT.md)):** `A2-Profile` solves **`18/18` `n = 12` exact** in median **`0.128 s`** (`125.3x` faster than Wang et al. 2023 `A1`, $p = 7.63 \times 10^{-6}$) and **`16/17` `n = 16` exact** (`94.1%` recall, $p = 7.12 \times 10^{-5}$).
- **Large-Scale Solomon `n = 35, 55` ([`results/VRP_LARGE_SCALE_N55_REPORT.md`](results/VRP_LARGE_SCALE_N55_REPORT.md)):** Calibrated on `20` exact `A2-Profile` optima (`17/20` `0.00%` hits, `0.28%` mean gap), **`A2-Beam-VRP`** achieves top Hypervolume (`0.8320`, Friedman $p = 7.35 \times 10^{-7}$), `0.00%` best-cost gap across all `12/12` instances, and lowest peak risk $\Omega = 10.89$ (`12/0/0` wins, $p = 0.0005$).
- **Three-Layer Exact Cross-Check ([`results/VRP_EXACT_VERIFICATION_REPORT.md`](results/VRP_EXACT_VERIFICATION_REPORT.md)):** `10/10` exact matches vs pure-Python brute-force oracle (`n=6,7`); `0/20` dual-bound contradictions vs independent 2-index Arc-MILP; **`218/218` exact Pareto matches (`19/19` instances)** vs HiGHS Set-Partitioning MILP (`28.20x` `n12` & `13.92x` `n16` bitmask join speedup).

> **Note:** The endogenous C&D facility location-routing extension ($y_w \in \{0,1\}$, `A2-CG-SR`, Exact B&P, and endogenous `A2-CG-Beam`) is maintained separately in the companion Paper 2 repository [`vkas0812-sys/ba-lrp`](https://github.com/vkas0812-sys/ba-lrp).
