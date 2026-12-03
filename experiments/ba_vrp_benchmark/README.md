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
| `test_validator_fault_injection.py` | 6/6 fault-injection + differential engine check (`14/14` match) + heterogeneous validator + micro brute-force VRP oracle |

## Quick Start

```bash
pip install -r requirements.txt
make test           # Compile all 5 C++17 fixed-station engines + run full regression & micro-oracle suite
make exp2           # Chapter 4 Fixed-Station Bi-Objective VRP benchmark
make exp4           # Tight-fleet asymmetric capacity allocation demo
make scaling        # Run M = 55 multi-size scaling suite (n = 12, 16, 20) + Wilcoxon/Friedman report
make exact-verify   # Run 3-layer independent exact verification suite
```

## Key `M = 55` Multi-Size Fixed-Station Results ([`results/VRP_SCALING_BENCHMARK_REPORT.md`](results/VRP_SCALING_BENCHMARK_REPORT.md))

- **`n = 12` (`18` instances):** `A2-Profile` solves **`18/18` exact** in median **`0.128 s`** (`100.0%` recall, `0` timeouts) vs `A0` (`16.014 s`, `1.4%` recall) and `A1` (`15.270 s`, `1.5%` recall) — **`18/0/0` wins (`125.3x` faster, Wilcoxon $p = 7.63 \times 10^{-6}$, $r = -1.000$)**.
- **`n = 16` (`17` instances):** `A2-Profile` completes **`16/17` exact** in median **`8.497 s`** (`94.1%` recall) vs `A0` (`1.7%`) and `A1` (`4.2%`) — **`16/0/1` recall wins ($p = 7.12 \times 10^{-5}$, $r = -0.987$)**.
- **Three-Layer Exact Cross-Check ([`results/VRP_EXACT_VERIFICATION_REPORT.md`](results/VRP_EXACT_VERIFICATION_REPORT.md)):** `10/10` exact matches vs pure-Python brute-force oracle (`n=6,7`); `0/20` dual-bound contradictions vs independent 2-index Arc-MILP; **`218/218` exact Pareto matches (`19/19` instances)** vs HiGHS Set-Partitioning MILP (`28.20x` `n12` & `13.92x` `n16` bitmask join speedup).

> **Note:** The endogenous C&D facility location-routing extension ($y_w \in \{0,1\}$, `A2-CG-SR`, Exact B&P, and large-scale Solomon `n = 35, 55` `A2-CG-Beam`) is maintained separately in the companion Paper 2 repository [`vkas0812-sys/ba-lrp`](https://github.com/vkas0812-sys/ba-lrp).
