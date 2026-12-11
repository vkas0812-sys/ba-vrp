# Three-Layer Independent Exact Verification Report — BA-VRP (Fixed-Station Biosecure Routing)

Generated automatically by `run_exact_verification.py --layers oracle arc sp`. Every Pareto solution is verified independently without sharing solver code.

## 1. Layer 1 — Pure-Python Brute-Force Combinatorial Oracle (`exact_bruteforce_oracle.csv` — `10/10` Exact Frontier Match)

| Instance | $n$ | Verification Mode | Brute-Force Partitions | Pareto Pts | Oracle Best Cost | Solver Best Cost | Oracle Time (ms) | Solver Time (ms) | Match |
| :--- | :---: | :--- | ---: | :---: | ---: | ---: | ---: | ---: | :---: |
| `micro_n6_s601` | 6 | `pareto_frontier_static` | 9,668 | 6 | 250 | 250 | 16.7 | 4.7 | **100%** |
| `micro_n6_s601` | 6 | `pareto_frontier_memory` | 8,336 | 13 | 304 | 304 | 20.3 | 5.7 | **100%** |
| `micro_n6_s602` | 6 | `pareto_frontier_static` | 9,228 | 8 | 232 | 232 | 24.0 | 6.1 | **100%** |
| `micro_n6_s602` | 6 | `pareto_frontier_memory` | 7,926 | 19 | 261 | 261 | 17.4 | 4.0 | **100%** |
| `micro_n6_s603` | 6 | `pareto_frontier_static` | 10,971 | 4 | 286 | 286 | 22.5 | 5.3 | **100%** |
| `micro_n6_s603` | 6 | `pareto_frontier_memory` | 7,134 | 15 | 340 | 340 | 15.8 | 4.1 | **100%** |
| `micro_n7_s701` | 7 | `pareto_frontier_static` | 33,167 | 6 | 327 | 327 | 72.6 | 4.7 | **100%** |
| `micro_n7_s701` | 7 | `pareto_frontier_memory` | 21,737 | 21 | 357 | 357 | 57.6 | 4.9 | **100%** |
| `micro_n7_s702` | 7 | `pareto_frontier_static` | 24,727 | 4 | 267 | 267 | 52.2 | 4.8 | **100%** |
| `micro_n7_s702` | 7 | `pareto_frontier_memory` | 27,530 | 14 | 327 | 327 | 72.7 | 5.5 | **100%** |

## 2. Layer 2 — Independent 2-Index Arc-Flow MILP Baseline (`exact_arc_baseline.csv` — `14/20` Certified `0.00%`, `0` Bound Contradictions)

| Instance | Cohort | $\varepsilon$ | `A2-Profile` Cost | `A2` Time (s) | Arc Incumbent | Arc Dual LB | MIP Nodes | Arc Time (s) | Certified | Bound Gap % |
| :--- | :---: | :---: | ---: | ---: | ---: | ---: | ---: | ---: | :---: | ---: |
| `ba_n12_s01` | `n12` | 50 | **499** | 0.056 | 499 | 499 | 37 | 1.402 | `True` | 0.00% |
| `ba_n12_s01` | `n12` | 20 | **668** | 0.056 | 668 | 668 | 681 | 1.688 | `True` | 0.00% |
| `ba_n12_s03` | `n12` | 50 | **443** | 0.036 | 443 | 443 | 6,935 | 9.153 | `True` | 0.00% |
| `ba_n12_s03` | `n12` | 20 | **578** | 0.036 | 578 | 578 | 1,762 | 2.983 | `True` | 0.00% |
| `ba_n12_s05` | `n12` | 50 | **509** | 0.050 | 509 | 509 | 707 | 2.852 | `True` | 0.00% |
| `ba_n12_s05` | `n12` | 20 | **657** | 0.050 | 657 | 657 | 1,471 | 2.819 | `True` | 0.00% |
| `ba_n12_s06` | `n12` | 50 | **546** | 0.048 | 546 | 546 | 3,618 | 5.012 | `True` | 0.00% |
| `ba_n12_s06` | `n12` | 20 | **687** | 0.048 | 687 | 646 | 15,793 | 15.004 | `False` | 5.97% |
| `ba_n12_s08` | `n12` | 50 | **271** | 0.055 | 271 | 271 | 3,378 | 5.928 | `True` | 0.00% |
| `ba_n12_s08` | `n12` | 20 | **396** | 0.055 | 396 | 396 | 1,077 | 2.302 | `True` | 0.00% |
| `ba_n12_s10` | `n12` | 50 | **529** | 0.040 | 529 | 529 | 3,116 | 6.233 | `True` | 0.00% |
| `ba_n12_s10` | `n12` | 20 | **677** | 0.040 | 677 | 642 | 14,860 | 15.002 | `False` | 5.17% |
| `ba_n16_s02` | `n16` | 50 | **510** | 2.473 | 510 | 510 | 2,080 | 6.006 | `True` | 0.00% |
| `ba_n16_s02` | `n16` | 20 | **773** | 2.473 | 773 | 737 | 14,159 | 15.005 | `False` | 4.66% |
| `ba_n16_s04` | `n16` | 50 | **587** | 2.429 | 587 | 514 | 8,792 | 15.004 | `False` | 12.44% |
| `ba_n16_s04` | `n16` | 20 | **738** | 2.429 | 738 | 738 | 3,014 | 7.118 | `True` | 0.00% |
| `ba_n16_s06` | `n16` | 50 | **400** | 2.193 | 404 | 328 | 8,943 | 15.009 | `False` | 18.00% |
| `ba_n16_s06` | `n16` | 20 | `INFEASIBLE` | 2.193 | — | 0 | 0 | 0.004 | `True` | 0.00% |
| `ba_n16_s09` | `n16` | 50 | **340** | 2.513 | 340 | 255 | 9,053 | 15.004 | `False` | 25.00% |
| `ba_n16_s09` | `n16` | 20 | `INFEASIBLE` | 2.513 | — | 0 | 0 | 0.003 | `True` | 0.00% |

## 3. Layer 3 — Exact Set-Partitioning MILP Cross-Check (`exact_sp_milp_check.csv` — `20/20` Exact Frontier Match)

- **100% Pareto Frontier Agreement:** Every single `(cost, Omega)` point produced by the C++17 symmetry-broken bitmask join matches the proven HiGHS Set-Partitioning MILP optimum over the identical route pool (`229/229` Pareto solutions verified).
- **Pure Join vs. SP-MILP Speedup:** Median **`30.59x`** on `n12`, **`10.29x`** on `n16` (overall median `13.53x`).

| Instance | Cohort | Skyline Routes | Pareto Pts | SP-MILP Solves | Pricing (ms) | Bitmask Join (ms) | SP-MILP Sweep (ms) | Join vs SP Speedup | Exact Match |
| :--- | :---: | ---: | :---: | :---: | ---: | ---: | ---: | ---: | :---: |
| `ba_n12_s01` | `n12` | 1,902 | 10 | 10 | 3.2 | 28.1 | 803.4 | `28.54x` | **Yes** |
| `ba_n12_s02` | `n12` | 1,583 | 11 | 11 | 1.7 | 20.3 | 807.1 | `39.78x` | **Yes** |
| `ba_n12_s03` | `n12` | 1,612 | 11 | 11 | 1.7 | 24.1 | 865.6 | `35.91x` | **Yes** |
| `ba_n12_s04` | `n12` | 1,706 | 9 | 9 | 1.6 | 18.1 | 589.0 | `32.63x` | **Yes** |
| `ba_n12_s05` | `n12` | 1,896 | 10 | 10 | 0.8 | 27.9 | 639.3 | `22.88x` | **Yes** |
| `ba_n12_s06` | `n12` | 1,837 | 11 | 11 | 1.9 | 32.9 | 1438.1 | `43.68x` | **Yes** |
| `ba_n12_s07` | `n12` | 1,799 | 10 | 10 | 1.6 | 44.3 | 585.5 | `13.22x` | **Yes** |
| `ba_n12_s08` | `n12` | 1,665 | 11 | 11 | 1.8 | 44.6 | 617.0 | `13.84x` | **Yes** |
| `ba_n12_s09` | `n12` | 1,731 | 8 | 8 | 0.9 | 26.9 | 649.4 | `24.17x` | **Yes** |
| `ba_n12_s10` | `n12` | 1,505 | 8 | 8 | 0.8 | 19.7 | 801.9 | `40.76x` | **Yes** |
| `ba_n16_s01` | `n16` | 18,793 | 11 | 12 | 31.3 | 3280.3 | 24396.1 | `7.44x` | **Yes** |
| `ba_n16_s02` | `n16` | 19,711 | 15 | 16 | 36.4 | 2934.4 | 31382.8 | `10.69x` | **Yes** |
| `ba_n16_s03` | `n16` | 18,578 | 14 | 15 | 25.4 | 2497.8 | 31436.2 | `12.59x` | **Yes** |
| `ba_n16_s04` | `n16` | 19,266 | 16 | 17 | 24.6 | 3009.3 | 29071.5 | `9.66x` | **Yes** |
| `ba_n16_s05` | `n16` | 17,726 | 17 | 18 | 24.9 | 2919.0 | 34000.8 | `11.65x` | **Yes** |
| `ba_n16_s06` | `n16` | 17,927 | 11 | 12 | 22.6 | 2718.7 | 26855.0 | `9.88x` | **Yes** |
| `ba_n16_s07` | `n16` | 19,552 | 12 | 13 | 22.1 | 2751.3 | 33568.6 | `12.20x` | **Yes** |
| `ba_n16_s08` | `n16` | 20,397 | 10 | 11 | 25.2 | 3441.2 | 47644.2 | `13.85x` | **Yes** |
| `ba_n16_s09` | `n16` | 18,557 | 10 | 11 | 38.8 | 3344.9 | 14362.7 | `4.29x` | **Yes** |
| `ba_n16_s10` | `n16` | 17,515 | 14 | 15 | 26.6 | 3036.6 | 27037.8 | `8.90x` | **Yes** |

