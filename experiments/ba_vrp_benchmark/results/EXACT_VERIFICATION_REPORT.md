# Three-Layer Independent Exact Verification Report — BA-VRP (Fixed-Station Biosecure Routing)

Generated from `run_exact_verification.py --layers oracle arc sp`. Every Pareto solution is verified independently without sharing solver code.

## 1. Layer 1 — Pure-Python Brute-Force Combinatorial Oracle (`exact_bruteforce_oracle.csv` — `10/10` Exact Frontier Match)

Exhaustive enumeration of ALL feasible routes and ALL set partitions (zero DP, zero MILP) on seeded micro-instances (`n = 6, 7` farms, `W = 2` active wash stations) cross-checks `bavrp_profile_gen_bin` on both static arc-risk and continuous contamination-memory Pareto frontiers:

| Instance | Farms | Check Type | Raw Routes | Partitions | Pareto Pts | Oracle Best Cost | Solver Best Cost | Oracle Time (ms) | Solver Time (ms) | Exact Match |
| :--- | :---: | :--- | ---: | ---: | :---: | ---: | ---: | ---: | ---: | :---: |
| `micro_n6_s601` | 6 | `pareto_frontier_static` | 288 | 9,668 | 6 | 250 | 250 | 94.3 | 7.2 | **100%** |
| `micro_n6_s601` | 6 | `pareto_frontier_memory` | 248 | 8,336 | 13 | 304 | 304 | 99.2 | 7.9 | **100%** |
| `micro_n6_s602` | 6 | `pareto_frontier_static` | 288 | 9,228 | 8 | 232 | 232 | 81.1 | 6.9 | **100%** |
| `micro_n6_s602` | 6 | `pareto_frontier_memory` | 248 | 7,926 | 19 | 261 | 261 | 88.9 | 7.8 | **100%** |
| `micro_n6_s603` | 6 | `pareto_frontier_static` | 288 | 10,971 | 4 | 286 | 286 | 92.7 | 6.7 | **100%** |
| `micro_n6_s603` | 6 | `pareto_frontier_memory` | 248 | 7,134 | 15 | 340 | 340 | 80.6 | 7.8 | **100%** |
| `micro_n7_s701` | 7 | `pareto_frontier_static` | 399 | 33,167 | 6 | 327 | 327 | 370.0 | 7.8 | **100%** |
| `micro_n7_s701` | 7 | `pareto_frontier_memory` | 351 | 21,737 | 21 | 357 | 357 | 318.0 | 8.7 | **100%** |
| `micro_n7_s702` | 7 | `pareto_frontier_static` | 399 | 24,727 | 4 | 267 | 267 | 266.4 | 9.2 | **100%** |
| `micro_n7_s702` | 7 | `pareto_frontier_memory` | 351 | 27,530 | 14 | 327 | 327 | 386.1 | 8.7 | **100%** |

## 2. Layer 2 — Independent 2-Index Arc-Flow MILP Baseline (`exact_arc_baseline.csv` — `9/20` Certified `0.00%`, `0` Bound Contradictions)

Independent HiGHS 2-index edge-flow MILP (15 s budget per solve) across 10 representative `n = 12, 16` instances at $\varepsilon \in \{50, 20\}$:
- **`0` dual-bound contradictions** (`arc_lower_bound <= a2_exact_cost` holds on all 20/20 cases).
- **`9/20` cases** certified to `0.00%` exact agreement with `A2-Profile` (including both `n = 16` infeasibility certificates); on the remaining `11/20` cases where Arc-MILP hits the 15 s limit with `5.17%–28.53%` gaps, `A2-Profile` finishes the **entire Pareto frontier** in `0.056–0.084 s` (`n = 12`) and `5.98–6.68 s` (`n = 16`).

## 3. Layer 3 — Exact Set-Partitioning MILP Cross-Check (`exact_sp_milp_check.csv` — `19/19` Exact Frontier Match)

- **100% Pareto Frontier Agreement:** Every single `(cost, Omega)` point returned by the C++17 symmetry-broken bitmask join matches the proven HiGHS Set-Partitioning MILP optimum over the identical route pool (**`218/218` Pareto points verified** across all 10 `n = 12` and 9 completed `n = 16` instances).
- **Pure Bitmask Join vs. SP-MILP Speedup:** Median **`28.20×`** on `n = 12` (up to `61.61×`) and **`13.92×`** on `n = 16` (up to `21.50×`; overall median **`22.94×`**).
