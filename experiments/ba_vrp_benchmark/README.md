# BA-VRP Benchmark Suite (`experiments/ba_vrp_benchmark/`)

Fixed-station Biosecurity-Aware Vehicle Routing Problem (**BA-VRP**, Paper 1 & Master's Thesis) C++17 & Python benchmark suite.

## Core Solvers & Experiments

| File | Role |
| :--- | :--- |
| `bavrp_profile_engine.cpp` | Native C++17 **`A2-Profile`** engine: 1-pass dominance skyline + $2^{12}$ bitmask cover join (`0` MILPs, `14/14` exact Pareto points in `1.17 s`, `53.2x–56.4x` faster than Wang et al. 2023 `A1`) |
| `join_only.cpp` | Exact bitmask cover join for fixed-station contamination-memory route pools |
| `ch4_sr_price.cpp` | Native C++17 ESPPRC pricing kernel (invoked with 0 SR cuts in fixed-station VRP mode) |
| `run_exp2_clean.py` | **Exp 2 — Fixed-Station Bi-Objective VRP Benchmark:** `A0` (Standard $\varepsilon$-Constraint) vs. `A1` (Wang et al., 2023) vs. `A2-Profile` (Proposed) |
| `exp4_asymmetric_fleet_demo.py` | **Exp 4 — Tight & Heterogeneous Fleet Sensitivity:** Fleet mix, access rules, and tight-vehicle biosecurity trade-offs |
| `independent_validator.py` | Zero-solver-dependency feasibility & objective recomputation checker |
| `test_validator_fault_injection.py` | 6/6 fault-injection tests + end-to-end C++17 Pareto regression suite |

## Quick Start

```bash
pip install -r requirements.txt
make build
make test   # Runs 6/6 fault-injection tests + exact 14/14 static Pareto & laya eps=50 regression
make exp2   # Full A0 / A1 / A2-Profile fixed-station VRP benchmark
make exp4   # Asymmetric / tight-fleet sensitivity demo
```

> **Note:** The endogenous C&D facility location-routing extension ($y_w \in \{0,1\}$, `A2-CG-SR` with 3-farm Subset-Row cuts) is maintained separately in the companion Paper 2 repository [`vkas0812-sys/ba-lrp`](https://github.com/vkas0812-sys/ba-lrp).
