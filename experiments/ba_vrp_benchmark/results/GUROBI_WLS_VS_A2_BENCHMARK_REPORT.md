# Commercial Solver Head-to-Head Report: `A2-Profile` (Zero-MILP C++17) vs. Gurobi `14.0.0` Academic WLS & HiGHS

All solvers were executed strictly single-threaded (`Threads = 1`; `OMP_NUM_THREADS=1`) on frozen repository instances.

**Reproduction Commands:**
```bash
# Requires valid Gurobi WLS/license via GRB_LICENSE_FILE for Gurobi tracks; falls back cleanly with --skip-gurobi
python3 experiments/ba_vrp_benchmark/run_gurobi_wls_benchmark.py
python3 experiments/ba_vrp_benchmark/run_gurobi_wls_benchmark.py --skip-gurobi --dry-run-ci
```

---

## Part A — Layer 3 Exact Set-Partitioning Cross-Check (`10/10` `BA-VRP n = 16`, `Threads = 1`)

Evaluated over identical `A2-Profile` skyline pools (`17,515–20,397` columns, median `18,685.5`) across all **`130` Pareto breakpoints** (`140` epsilon-sweep MILPs):

- **Exact Pareto Match:** `10/10` (`130/130` breakpoints) across `A2-Profile`, `Gurobi 14.0.0 WLS`, and `HiGHS`.
- **Median Runtime (`A2-Profile` vs. Commercial Gurobi & HiGHS):** `A2-Profile` completes pricing (`14.29 ms`) + bitmask cover join (`1651.65 ms`) in **`1665.82 ms`** total, outperforming **`Gurobi 14.0.0`** on **`10/10`** instances over total sweep time (**`1.86×`** median speedup; `2935.07 ms`) and **`8/10`** instances comparing bitmask join against pure `m.optimize()` (**`1.39×`** median speedup; `2049.09 ms`), while outperforming **`HiGHS`** (`21147.26 ms`) by **`14.23×`** (`Gurobi` beats `HiGHS` pure by `10.60×`).

| Instance | Columns | Pareto Pts (`MIPs`) | `A2` Pricing (ms) | `A2` Join (ms) | `A2` Total (ms) | `Gurobi` Pure (ms) | `Gurobi` Total (ms) | `HiGHS` Pure (ms) | `A2 / Grb(tot)` | `A2 / HiGHS(tot)` |
| :--- | ---: | :---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `ba_n16_s01` | 18,793 | 11 (`12`) | 16.80 | 1797.07 | 1813.87 | 1664.00 | 2371.18 | 14,889.43 | 1.31× | 8.52× |
| `ba_n16_s02` | 19,711 | 15 (`16`) | 14.30 | 1643.95 | 1658.25 | 2073.00 | 2958.47 | 19,324.50 | 1.78× | 12.07× |
| `ba_n16_s03` | 18,578 | 14 (`15`) | 13.74 | 1319.80 | 1333.54 | 2025.19 | 2911.68 | 24,346.04 | 2.18× | 18.78× |
| `ba_n16_s04` | 19,266 | 16 (`17`) | 14.03 | 1659.35 | 1673.38 | 2455.07 | 3531.90 | 19,769.53 | 2.11× | 12.30× |
| `ba_n16_s05` | 17,726 | 17 (`18`) | 13.38 | 1506.93 | 1520.31 | 1938.86 | 2883.80 | 18,867.23 | 1.90× | 12.89× |
| `ba_n16_s06` | 17,927 | 11 (`12`) | 12.89 | 1382.08 | 1394.97 | 1633.53 | 2300.50 | 21,133.95 | 1.65× | 15.56× |
| `ba_n16_s07` | 19,552 | 12 (`13`) | 15.47 | 1456.29 | 1471.76 | 2459.44 | 3446.92 | 22,615.95 | 2.34× | 15.83× |
| `ba_n16_s08` | 20,397 | 10 (`11`) | 14.71 | 1870.29 | 1885.00 | 2769.66 | 3444.61 | 37,594.26 | 1.83× | 20.27× |
| `ba_n16_s09` | 18,557 | 10 (`11`) | 15.93 | 1733.92 | 1749.84 | 1487.15 | 2169.36 | 17,055.81 | 1.24× | 10.05× |
| `ba_n16_s10` | 17,515 | 14 (`15`) | 14.28 | 1700.71 | 1714.98 | 2579.88 | 3521.78 | 33,482.50 | 2.05× | 19.95× |

---

## Part B — Full `55/55` IBM/ZIB QOBLIB `XSH-n20-k4` (`Δ = 0`, `Threads = 1`)

- **`A2-Profile` (Zero-MILP Exact):** **`55/55` OPT (`0.00%` gap)**, median `536` skyline routes (`300–961`), median **`30.21 ms`** C++ (`29.79 ms` pricing + **`0.36 ms`** join; mean `37.34 ms`, max `307.87 ms`).
- **`Gurobi 14.0.0` Track `Q-L3` (SP-MILP on A2's `sky_routes` pool):** **`55/55` OPT** (all `55/55` closed at root node), median `21.58 ms` pure / `23.71 ms` total. `A2-Profile`'s bitmask join beats Gurobi SP-MILP on **`55/55`** instances by **`60.26×` (pure)** / **`66.06×` (total)**.
- **`Gurobi 14.0.0` Track `Q-L2` (Standalone 2-Index Strengthened SCF MILP, `TL = 5.0 s`):** **`0/55` certified optima**, **`0/55` feasible incumbents** (`55/55 NOINC`, `0` dual-bound contradictions, median `5000.27 ms`).

---

## Part C — Supplementary `60.0 s` Stress Check for Standalone `Gurobi Track Q-L2` (`6` Representative Instances)

To test whether `0/55` feasible incumbents under `TL = 5.0 s` merely reflected an aggressive short time limit, standalone 2-Index Strengthened Gavish–Graves SCF MILP (`Gurobi 14.0.0`, `Threads = 1`; `832–840` variables and `854–862` linear constraints; Parts A & B executed under Gurobi `14.0.0` Academic WLS) was re-run at **`TL = 60.0 s`** across six representative `XSH-n20-k4` instances spanning the minimum-skyline, median-runtime, and maximum-difficulty regimes:

- **Summary (`6` Instances at `60.0 s`):** **`0/6` certified optima**, **`5/6` feasible incumbents found**, `0` dual-bound contradictions (median B&B nodes `32,697.5`, solve time median `60,000.24 ms`).

| Instance | Regime Role | `OPT` | `A2` Total (ms) | `Sky` Routes | `L2 (5 s) LB` | `L2 (60 s) Inc.` | `L2 (60 s) LB` | Certified? | Gap vs. `OPT` | `L2 (60 s)` Time (ms) | `B&B` Nodes | `A2` Speedup |
| :--- | :--- | ---: | ---: | ---: | ---: | :---: | ---: | :---: | :---: | ---: | ---: | ---: |
| `XSH-n20-k4-53` | Fastest A2 / smallest skyline (300 routes) | 967 | 5.92 | 300 | 841 | 979 | 865 | `False` | +1.24% | 60,001.61 | 29,283 | **`10,135.4×`** |
| `XSH-n20-k4-55` | 2nd smallest skyline / fastest GrbSP (306 routes) | 617 | 9.29 | 306 | 486 | 652 | 528 | `False` | +5.67% | 60,001.01 | 32,501 | **`6,458.7×`** |
| `XSH-n20-k4-01` | Canonical first instance (546 routes) | 646 | 33.99 | 546 | 539 | 654 | 558 | `False` | +1.24% | 60,000.18 | 55,923 | **`1,765.2×`** |
| `XSH-n20-k4-38` | Exact median A2 runtime (552 routes) | 991 | 30.21 | 552 | 863 | NOINC | 870 | `False` | — | 60,000.24 | 27,490 | **`1,986.1×`** |
| `XSH-n20-k4-08` | Largest skyline pool (961 routes) | 718 | 81.28 | 961 | 607 | 735 | 627 | `False` | +2.37% | 60,000.23 | 33,831 | **`738.2×`** |
| `XSH-n20-k4-02` | Slowest / hardest A2 instance (917 routes) | 650 | 307.87 | 917 | 482 | 720 | 500 | `False` | +10.77% | 60,000.21 | 32,894 | **`194.9×`** |

*Data files:* [`layer3_n16_gurobi_wls_vs_a2.csv`](layer3_n16_gurobi_wls_vs_a2.csv), [`qoblib_55_gurobi_wls_vs_a2.csv`](qoblib_55_gurobi_wls_vs_a2.csv), [`qoblib_rep6_gurobi_l2_60s.csv`](qoblib_rep6_gurobi_l2_60s.csv), [`gurobi_wls_benchmark_summary.json`](gurobi_wls_benchmark_summary.json), [`qoblib55_hybrid_nodelta_results.csv`](qoblib55_hybrid_nodelta_results.csv), and [`qoblib55_hybrid_summary.json`](qoblib55_hybrid_summary.json). For the companion five-solver Layer-2 Arc-Flow and `n = 12` Layer-3 cross-check including **`IBM CPLEX 22.2.0.0`**, see [`CPLEX_GUROBI_5SOLVER_BENCHMARK_REPORT.md`](CPLEX_GUROBI_5SOLVER_BENCHMARK_REPORT.md).

---

## Part D — Auxiliary Unpruned Loose-Slack (`--no-delta-prune`) Hybrid Ablation (`55/55` `XSH-n20-k4`, `Threads = 1`)

To pinpoint the exact crossover between tight-slack `Δ = 0` (`A2-Profile` bitmask join wins by `60.26×`) and loose-slack route pools (`n = 20..25` Hybrid Exact scaling), [`run_qoblib55_hybrid_sp.py`](../run_qoblib55_hybrid_sp.py) disables exact $\Delta$-slack route-load pruning (`run_fixed_join = 0` or `--no-delta-prune`) across all **`55/55` `XSH-n20-k4`** instances (`Threads = 1`, `Gurobi 14.0.0 WLS` + independent TSPLIB / Rust `check_cvrp` verification):

- **Pool Expansion Without $\Delta$-Slack (`55/55`):** Skyline routes expand **`51.44×` median** (`536` $\to$ `26,982` columns; range `16,112–47,168`, expansion **`41.26×–61.94×`**, mean `28,101.9`).
- **Full `55/55` Hybrid Performance (`0.00%` OPT, `55/55` Root-Node Closed `nodes <= 1`):** `A2-Pricing` takes **`64.11 ms` median** (`21.47–185.77 ms`), and `Gurobi SP-MILP` takes **`288.94 ms` pure / `348.29 ms` total median** (`173.57–849.79 ms`), yielding **`406.66 ms` median** (`462.47 ms` mean, range **`201.96–1,035.56 ms`**) end-to-end across all `55/55` instances.
- **Controlled Head-to-Head on Identical Unpruned `25k–47k` Pools (`--no-delta-prune` Join vs. Gurobi SP-MILP):** Once $\Delta$-slack pruning is turned off, `Gurobi 14.0.0 SP-MILP` outperforms `A2`'s unpruned Bitmask Join on all three representative instances by **`2.61×–5.22×`**:

| Instance | Unpruned Skyline Cols | `A2 --no-delta` Join (ms) | `A2 --no-delta` Total (ms) | `Gurobi SP` Pure (ms) | `Gurobi SP` Total (ms) | `Gurobi SP / A2 Join` |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| `XSH-n20-k4-01` | `25,120` | `1,621.84` | `1,683.14` | `255.87` | **`310.42`** | **`5.22×`** |
| `XSH-n20-k4-02` | `47,168` | `2,216.07` | `2,373.54` | `723.55` | **`849.79`** | **`2.61×`** |
| `XSH-n20-k4-38` | `28,273` | `1,558.91` | `1,621.74` | `506.00` | **`568.49`** | **`2.74×`** |

```bash
# Dry-run CSV/JSON & live XSH-01 unpruned C++ parity check (no Gurobi license needed)
python3 experiments/ba_vrp_benchmark/run_qoblib55_hybrid_sp.py --dry-run-ci
```

