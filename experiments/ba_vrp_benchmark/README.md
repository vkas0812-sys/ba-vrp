# BA-VRP Benchmark Suite (`experiments/ba_vrp_benchmark/`)

Fixed-station Biosecurity-Aware Vehicle Routing Problem (**BA-VRP**, Paper 1 & Master's Thesis) C++17 & Python benchmark, **`M = 55` multi-size scaling (`n = 12, 16, 20`)**, exact **`mode=1` Contamination-Memory `A2-Profile`**, and **3-Layer Independent Exact Verification** suite.

## Core Solvers, Scaling & Verification Files

| File | Role |
| :--- | :--- |
| `bavrp_profile_engine.cpp`, `bavrp_profile_gen.cpp` | Native C++17 **`A2-Profile`** engines (canonical Ch.4 & generalized $n \le 20$, supporting BOTH Static `mode=0` and exact Contamination-Memory `mode=1`): 1-pass dominance skyline + bitmask Pareto cover join (`0` MILPs) |
| `join_only.cpp`, `join_only_gen.cpp` | Exact bitmask cover join for fixed-station contamination-memory route pools |
| `ch4_sr_price.cpp`, `bavrp_sr_price_gen.cpp` | Native C++17 ESPPRC pricing kernels (invoked with 0 SR cuts in fixed-station VRP mode) |
| `run_exp2_clean.py` | **Exp 2 — Canonical 12-Farm VRP Benchmark:** `A0` vs. `A1` (Wang et al., 2023) vs. `A2-Profile` (`14/14` Static in `0.176 s` [`223.1×` over `A1`]; `90/90` `notebook_baseline` & `147/147` `laya` Memory [`2.30×` over `A1`]) |
| `exp4_asymmetric_fleet_demo.py` | **Exp 4 — Tight & Heterogeneous Fleet Sensitivity** |
| `generate_scaling_instances.py`, `run_scaling_benchmark.py`, `run_vrp_scaling_benchmark.py`, `summarize_scaling_stats.py`, `summarize_vrp_scaling_stats.py` | **`M = 55` Multi-Size Scaling (`n = 12, 16, 20` incl. CVRPLIB `XSH`)** + exact `mode=1` Memory scaling (`results/scaling_fixed_runs.csv`, `results/scaling_memory_runs.csv`) + Wilcoxon / Friedman statistics |
| `run_exact_verification.py`, `run_vrp_exact_verification.py` | **3-Layer VRP Exact Verification** (`--layers oracle arc sp`): Brute-Force Oracle (`10/10`), Independent 2-Index Arc-MILP (`0` bound contradictions), HiGHS SP-MILP (`100%` exact Pareto match) |
| `independent_validator.py`, `test_validator_fault_injection.py` | Zero-solver-dependency general validator + `6/6` fault-injection + `14/14` differential engine + `n = 6` brute-force VRP oracle CI test suite |

## Quick Start

```bash
pip install -r requirements.txt
make build
make test          # 6/6 fault-injection + 14/14 differential engine + n=6 brute-force VRP oracle
make exp2          # Canonical Ch.4 A0 / A1 / A2-Profile benchmark (Static + exact mode=1 Memory)
make scaling       # Multi-size scaling (static + memory) + Wilcoxon stats
make exact-verify  # 3-layer independent VRP verification (oracle, arc, sp)
```

> **Companion Paper 2:** Endogenous C&D location-routing (`BA-LRP`, `A2-CG-SR`, and Exact Branch-and-Price) lives in [`vkas0812-sys/ba-lrp`](https://github.com/vkas0812-sys/ba-lrp).
