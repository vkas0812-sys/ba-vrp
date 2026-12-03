# BA-VRP Benchmark Suite (`experiments/ba_vrp_benchmark/`)

Fixed-station Biosecurity-Aware Vehicle Routing Problem (**BA-VRP**, Paper 1 & Master's Thesis) C++17 & Python benchmark, multi-size scaling (`n = 12, 16, 20`), and **3-Layer Independent Exact Verification** suite.

## Core Solvers, Scaling & Verification Files

| File | Role |
| :--- | :--- |
| `bavrp_profile_engine.cpp`, `bavrp_profile_gen.cpp` | Native C++17 **`A2-Profile`** engines (canonical Ch.4 & generalized $n \le 20$): 1-pass dominance skyline + bitmask Pareto cover join (`0` MILPs) |
| `join_only.cpp`, `join_only_gen.cpp` | Exact bitmask cover join for fixed-station contamination-memory route pools |
| `ch4_sr_price.cpp`, `bavrp_sr_price_gen.cpp` | Native C++17 ESPPRC pricing kernels (invoked with 0 SR cuts in fixed-station VRP mode) |
| `run_exp2_clean.py` | **Exp 2 — Canonical 12-Farm VRP Benchmark:** `A0` vs. `A1` (Wang et al., 2023) vs. `A2-Profile` (`14/14` Pareto in `1.17 s`, `53.2×–56.4×` over `A1`) |
| `exp4_asymmetric_fleet_demo.py` | **Exp 4 — Tight & Heterogeneous Fleet Sensitivity** |
| `generate_scaling_instances.py`, `run_scaling_benchmark.py`, `summarize_scaling_stats.py` | **Track 1 Multi-Size Scaling (`n = 12, 16, 20`, 30 instances incl. CVRPLIB `XSH`)** + Wilcoxon / Friedman statistical report (`results/SCALING_BENCHMARK_REPORT.md`) |
| `run_exact_verification.py` | **3-Layer VRP Exact Verification** (`--layers oracle arc sp`): Brute-Force Oracle (`10/10`), 2-Index Arc-MILP (`0` contradictions), HiGHS SP-MILP (`19/19` instances, `218/218` Pareto pts, `28.20×` / `13.92×` speedup) |
| `independent_validator.py`, `test_validator_fault_injection.py` | Zero-solver-dependency general validator + `6/6` fault-injection + differential engine + micro brute-force oracle CI test suite |

## Quick Start

```bash
pip install -r requirements.txt
make build
make test          # 6/6 fault-injection + 14/14 differential engine + n=6 brute-force VRP oracle
make exp2          # Canonical Ch.4 A0 / A1 / A2-Profile benchmark
make scaling       # Track 1 multi-size scaling (n=12, 16, 20) + Wilcoxon stats
make exact-verify  # 3-layer independent VRP verification (oracle, arc, sp)
```

> **Companion Paper 2:** Endogenous C&D location-routing (`Track 2`, `A2-CG-SR`, and Layer 4 Exact Branch-and-Price `20/20` global certification) lives in [`vkas0812-sys/ba-lrp`](https://github.com/vkas0812-sys/ba-lrp).
