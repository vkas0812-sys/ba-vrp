# BA-VRP Benchmark Suite (`experiments/ba_vrp_benchmark/`)

Fixed-station Biosecurity-Aware Vehicle Routing Problem (**BA-VRP**, Paper 1 & Master's Thesis) C++17 & Python benchmark: exact **`A2-Profile`** (Static `mode=0` & Contamination-Memory `mode=1`), **`M = 55` multi-size scaling (`n = 12, 16, 20`)**, **Large-Scale Solomon `n = 35, 55` (`A2-Beam-VRP`)**, **Multi-Parameter Sensitivity & Pre-Defuzzification TFN Audit**, and **3-Layer Independent Exact Verification** suite.

## Core Solvers, Scaling & Verification Files

| File | Role |
| :--- | :--- |
| `bavrp_profile_engine.cpp`, `bavrp_profile_gen.cpp` | Native C++17 **`A2-Profile`** engines (canonical Ch.4 & generalized $n \le 24$, supporting BOTH Static `mode=0` and exact Contamination-Memory `mode=1`): 1-pass dominance skyline + bitmask Pareto cover join (`0` MILPs) |
| `join_only.cpp`, `join_only_gen.cpp` | Standalone C++17 symmetry-broken bitmask Pareto cover join for fixed-station route pools |
| `ch4_sr_price.cpp`, `bavrp_sr_price_gen.cpp` | Native C++17 ESPPRC pricing kernels (invoked with 0 SR cuts in fixed-station VRP mode) |
| `bavrp_vrp_beam_price.cpp` | 64-bit C++17 ESPPRC contamination-memory beam pricer (`libbavrpbeam.so`, $n \le 62$) over fixed active stations ($y_w = \bar{y}$) |
| `bavrp_fullspec_beam_price.cpp` | 128-bit C++17 Full-Spec ESPPRC beam pricer (`libbavrpfullspec.so`, $n \le 126$) enforcing all 9 Chapter 4.4 constraint groups (`G1–G9`: 2-compartment, exact SINTEF TW, zones, `V_small`, 3-farm SR cuts) |
| `generate_solomon_n100_fullspec.py`, `validate_fullspec_n100.py`, `run_solomon_n100_fullspec_benchmark.py` | **Full Solomon `n = 100` 9-Constraint (`G1–G9`) Suite:** All 6 SINTEF Solomon 100 families (`C101..RC201`), `10/10` fault-injection validator, heterogeneous 3-class fleet + multi-trip 30-min reload scheduler (`A2-Beam-FullSpec` vs. `Wang2023-A3/A4-FullSpec`) -> [`results/SOLOMON_N100_FULLSPEC_REPORT.md`](results/SOLOMON_N100_FULLSPEC_REPORT.md) |
| `run_exp2_clean.py` | **Exp 2 — Canonical 12-Farm VRP Benchmark:** `A0` vs. `A1` (Wang et al., 2023) vs. `A2-Profile` (`14/14` Static in `0.176 s` [`223.1×` over `A1`]; `90/90` `notebook_baseline` & `147/147` `laya` Memory [`2.30×` over `A1`]) |
| `exp4_asymmetric_fleet_demo.py` | **Exp 4 — Tight & Heterogeneous Fleet Sensitivity:** Asymmetric vs. equal compartment upgrades |
| `generate_scaling_instances.py`, `run_scaling_benchmark.py`, `run_vrp_scaling_benchmark.py`, `summarize_scaling_stats.py`, `summarize_vrp_scaling_stats.py` | **Multi-Size Scaling (`n = 12, 16, 20` incl. CVRPLIB `XSH`)** across Track 1A Static (`30` instances), Track 1B exact `mode=1` Memory (`20` instances), and `M = 55` suite + Wilcoxon / Friedman statistics -> [`results/SCALING_BENCHMARK_REPORT.md`](results/SCALING_BENCHMARK_REPORT.md) |
| `run_qoblib_xsh20_ablation.py` | **Reproducible QOBLIB `XSH-n20-k4` (`55/55`) & 4-Way `SplitMix64Hash + Δ-Slack` Ablation** (`B0..B3` on `XSH-01/02` + standalone TSPLIB `EUC_2D` verifier across all `55/55` archived `.vrp` instances) -> [`results/QOBLIB_XSH20_ABLATION_REPORT.md`](results/QOBLIB_XSH20_ABLATION_REPORT.md) |
| `run_gurobi_wls_benchmark.py` | **Commercial Solver Head-to-Head (`A2-Profile` vs. Gurobi 14.0 WLS & HiGHS, `Threads = 1`):** `10/10` `n = 16` Layer 3 (`130` Pareto pts), `55/55` QOBLIB `XSH-n20-k4` (`Q-L3` SP-MILP & `Q-L2` 2-Index SCF `5 s`), and `6`-instance `Q-L2` `60.0 s` stress check -> [`results/GUROBI_WLS_VS_A2_BENCHMARK_REPORT.md`](results/GUROBI_WLS_VS_A2_BENCHMARK_REPORT.md) |
| `run_hybrid_a2_gurobi_scaling.py`, `plot_hybrid_exact_n20_n24.py` | **Hybrid Exact Scaling (`n = 20..24`, Optional Gurobi WLS):** `A2-Pricing` (`run_fixed_join=0`) + Profile-Collapsed Pure-Binary SP-MILP & Baldacci (2011) RC-Fixing across `20/20` `ba_n20_xsh`, `12/12` `n = 20, 22, 24` static, and `n = 20` `mode = 1` continuous memory -> [`results/HYBRID_EXACT_N20_N24_SCALING_REPORT.md`](results/HYBRID_EXACT_N20_N24_SCALING_REPORT.md) |
| `run_exact_verification.py`, `run_vrp_exact_verification.py` | **3-Layer VRP Exact Verification** (`--layers oracle arc sp`): Brute-Force Oracle (`10/10`), Independent 2-Index Arc-MILP (`14/20` `0.00%`, `0` bound contradictions), HiGHS SP-MILP (`229/229` exact Pareto match, `30.59×` `n12` & `10.29×` `n16` [`13.53×` overall] join speedup) -> [`results/EXACT_VERIFICATION_REPORT.md`](results/EXACT_VERIFICATION_REPORT.md) |
| `generate_vrp_large_n55_instances.py`, `run_vrp_large_n55_benchmark.py` | **Large-Scale Solomon Benchmark (`n = 35, 55`):** Exact `n = 12` calibration (`17/20` `0.00%` hits, `0.28%` mean gap) + `Wang2023-A4`, `Wang2023-A3`, `NSGA2-VRP`, and **`A2-Beam-VRP`** -> [`results/VRP_LARGE_SCALE_N55_REPORT.md`](results/VRP_LARGE_SCALE_N55_REPORT.md) |
| `run_vrp_sensitivity_suite.py` | **Multi-Parameter Sensitivity & Pre-Defuzzification Audit:** Policy `M0/M2` across 5 SVNS scenarios, $\alpha \in [0,1]$ TFN spread audit, and fleet/capacity sweeps -> [`results/VRP_SENSITIVITY_REPORT.md`](results/VRP_SENSITIVITY_REPORT.md) |
| `independent_validator.py`, `test_validator_fault_injection.py` | Zero-solver-dependency general validator + `6/6` fault-injection + `14/14` differential engine + `n = 6` brute-force VRP oracle CI test suite |

## Quick Start

```bash
pip install -r requirements.txt
make build          # Compile all 8 native C++17 fixed-station engines (-O3 -Wall -Wextra -Werror)
make test           # 6/6 core + 10/10 Full-Spec G1-G9 fault-injection + 14/14 differential + n=6 oracle
make exp2           # Canonical Ch.4 A0 / A1 / A2-Profile benchmark (Static + exact mode=1 Memory)
make exp4           # Tight-fleet asymmetric capacity allocation demo
make scaling        # Multi-size scaling (Track 1A Static + Track 1B mode=1 Memory) + Wilcoxon stats
make qoblib-xsh20   # Reproducible 55/55 QOBLIB XSH-n20-k4 & SplitMix64Hash + Delta-Slack ablation
make gurobi-wls     # Gurobi 14.0 WLS vs A2-Profile & HiGHS (n=16, 55/55 QOBLIB + 60s L2 stress check)
make exact-verify   # 3-layer independent VRP verification (oracle, arc, sp)
make large-n55      # Run Solomon n = 35, 55 fixed-station benchmark (A2-Beam-VRP vs Wang2023-A3/A4 & NSGA2-VRP)
make fullspec-n100  # Run Full Solomon n = 100 9-constraint (G1-G9) benchmark (128-bit A2-Beam-FullSpec)
make sensitivity    # Run policy M0/M2, right alpha-cut TFN spread audit, and fleet/capacity sensitivity
```

## Key Verified Results

- **Canonical `Exp 2` & Multi-Size Scaling ([`results/SCALING_BENCHMARK_REPORT.md`](results/SCALING_BENCHMARK_REPORT.md)):** `A2-Profile` recovers `14/14` exact Static Pareto points in `0.176 s` (`223.1×` over `A1`) and `147/147` exact `laya` Memory points in `79.2 s` (`2.30×` over `A1`); solves `35/35` Track 1A `n = 12, 16` (`288.09×` on `n = 12`, `0.051 s`; `3.413 s` on `n = 16`), `35/35` (`100%`) Track 1B `mode=1` Memory (`11.11×` on `n = 12`, `0.075 s`; `10.417 s` on `n = 16`), and all **`55/55` archived IBM/ZIB QOBLIB `XSH-n20-k4` CVRP instances** to `0.00%` proven optimality in **`1.985 s` sequential wall time (`1.662 s` C++ cumulative**; median `23.96 ms`, mean `30.22 ms`; `> 928×` total speedup vs. `B0` and `3,238×` join speedup vs. `B1` via `SplitMix64Hash` + $\Delta$-slack, [`results/QOBLIB_XSH20_ABLATION_REPORT.md`](results/QOBLIB_XSH20_ABLATION_REPORT.md)).
- **Commercial Gurobi `14.0.0` Head-to-Head ([`results/GUROBI_WLS_VS_A2_BENCHMARK_REPORT.md`](results/GUROBI_WLS_VS_A2_BENCHMARK_REPORT.md)):** Pinned to `Threads = 1`, `A2-Profile` matches **Gurobi 14.0.0 Academic WLS** on `10/10` `n = 16` Layer-3 fronts (`130/130` breakpoints) while running `1.86×` faster overall (`10/10` total, `8/10` pure vs. `m.optimize()`, `14.23×` vs. `HiGHS`); across all `55/55` QOBLIB `XSH-n20-k4`, `A2-Profile`'s bitmask join beats Gurobi `SP-MILP` by `60.26×` (pure) / `66.06×` (total) on `55/55` instances, whereas standalone Gurobi 2-index SCF achieves `0/55` feasible incumbents at `5.0 s` (`55/55 NOINC`) and `0/6` certified optima at `60.0 s` (`1/6 NOINC`, `5/6` suboptimal by `+1.24%..+10.77%`).
- **Large-Scale Solomon `n = 35, 55` ([`results/VRP_LARGE_SCALE_N55_REPORT.md`](results/VRP_LARGE_SCALE_N55_REPORT.md)):** Calibrated on `20` exact `A2-Profile` optima (`17/20` `0.00%` hits, `0.28%` mean gap), **`A2-Beam-VRP`** achieves top Hypervolume (`0.8320`, Friedman $p = 7.35 \times 10^{-7}$), `0.00%` best-cost gap across all `12/12` instances, and lowest peak risk $\Omega = 10.89$ (`12/0/0` wins, $p = 0.0005$).
- **Three-Layer Exact Cross-Check ([`results/EXACT_VERIFICATION_REPORT.md`](results/EXACT_VERIFICATION_REPORT.md)):** `10/10` exact matches vs. pure-Python brute-force oracle (`n = 6, 7`); `0/20` dual-bound contradictions (`14/20` `0.00%` certified) vs. independent 2-index Arc-MILP; **`229/229` exact Pareto matches (`20/20` instances)** vs. HiGHS Set-Partitioning MILP (`30.59×` `n12` & `10.29×` `n16` [`13.53×` overall] bitmask join speedup).
- **Hybrid Exact Boundary Push to `n = 24` ([`results/HYBRID_EXACT_N20_N24_SCALING_REPORT.md`](results/HYBRID_EXACT_N20_N24_SCALING_REPORT.md)):** Decoupling `A2-Pricing` from Bitmask Join via Profile-Collapsed SP-MILP + Baldacci RC-Fixing (`Gurobi 14.0 WLS`) achieves `5/5` sanity exactness (`2.0×–3.0×` faster on `n = 16`), **`20/20` complete pricing on `ba_n20_xsh01..20`** (`12/20` zero-timeout exact, unlocking `9–22` Pareto pts where old `A0/A1/A2` scored `0.0%` recall), **`12/12` `100%` exact (`0` timeout) across `n = 20, 22, 24`** (`63.83 s` mean at `n = 24`, up to `~942×` RC compression on `ba_n24_h02`), and `2/2` `cap = 100` `mode = 1` exact at `n = 20` (`118`/`106` pts, `0` timeout).

> **Companion Paper 2:** Endogenous C&D location-routing ($y_w \in \{0,1\}$, `BA-LRP`, `A2-CG-SR`, Exact B&P, and endogenous `A2-CG-Beam`) lives in [`vkas0812-sys/ba-lrp`](https://github.com/vkas0812-sys/ba-lrp).
