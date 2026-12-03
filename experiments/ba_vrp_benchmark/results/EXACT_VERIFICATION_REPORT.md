# Three-Layer Independent Exact Verification Report — BA-VRP (Fixed-Station Biosecure Routing)

Generated automatically by `run_exact_verification.py --layers oracle arc sp`. Every Pareto solution is verified independently without sharing solver code.

## 1. Layer 1 — Pure-Python Brute-Force Combinatorial Oracle (`exact_bruteforce_oracle.csv` — `10/10` Exact Frontier Match)

| Instance | $n$ | Verification Mode | Brute-Force Partitions | Pareto Pts | Oracle Best Cost | Solver Best Cost | Oracle Time (ms) | Solver Time (ms) | Match |
| :--- | :---: | :--- | ---: | :---: | ---: | ---: | ---: | ---: | :---: |
| `micro_n6_s601` | 6 | `pareto_frontier_static` | 9,668 | 6 | 250 | 250 | 23.0 | 6.3 | **100%** |
| `micro_n6_s601` | 6 | `pareto_frontier_memory` | 8,336 | 13 | 304 | 304 | 22.5 | 4.7 | **100%** |
| `micro_n6_s602` | 6 | `pareto_frontier_static` | 9,228 | 8 | 232 | 232 | 26.3 | 6.3 | **100%** |
| `micro_n6_s602` | 6 | `pareto_frontier_memory` | 7,926 | 19 | 261 | 261 | 20.0 | 4.7 | **100%** |
| `micro_n6_s603` | 6 | `pareto_frontier_static` | 10,971 | 4 | 286 | 286 | 28.8 | 4.5 | **100%** |
| `micro_n6_s603` | 6 | `pareto_frontier_memory` | 7,134 | 15 | 340 | 340 | 18.4 | 4.3 | **100%** |
| `micro_n7_s701` | 7 | `pareto_frontier_static` | 33,167 | 6 | 327 | 327 | 86.1 | 5.2 | **100%** |
| `micro_n7_s701` | 7 | `pareto_frontier_memory` | 21,737 | 21 | 357 | 357 | 64.9 | 6.5 | **100%** |
| `micro_n7_s702` | 7 | `pareto_frontier_static` | 24,727 | 4 | 267 | 267 | 69.0 | 4.5 | **100%** |
| `micro_n7_s702` | 7 | `pareto_frontier_memory` | 27,530 | 14 | 327 | 327 | 80.2 | 4.6 | **100%** |

## 2. Layer 2 — Independent 2-Index Arc-Flow MILP Baseline (`exact_arc_baseline.csv` — `14/20` Certified `0.00%`, `0` Bound Contradictions)

| Instance | Cohort | $\varepsilon$ | `A2-Profile` Cost | `A2` Time (s) | Arc Incumbent | Arc Dual LB | MIP Nodes | Arc Time (s) | Certified | Bound Gap % |
| :--- | :---: | :---: | ---: | ---: | ---: | ---: | ---: | ---: | :---: | ---: |
| `ba_n12_s01` | `n12` | 50 | **499** | 0.043 | 499 | 499 | 55 | 0.616 | `True` | 0.00% |
| `ba_n12_s01` | `n12` | 20 | **668** | 0.043 | 668 | 668 | 815 | 2.776 | `True` | 0.00% |
| `ba_n12_s03` | `n12` | 50 | **443** | 0.042 | 443 | 443 | 6,355 | 12.535 | `True` | 0.00% |
| `ba_n12_s03` | `n12` | 20 | **578** | 0.042 | 578 | 578 | 5,190 | 8.035 | `True` | 0.00% |
| `ba_n12_s05` | `n12` | 50 | **509** | 0.041 | 509 | 509 | 727 | 3.535 | `True` | 0.00% |
| `ba_n12_s05` | `n12` | 20 | **657** | 0.041 | 657 | 657 | 783 | 4.334 | `True` | 0.00% |
| `ba_n12_s06` | `n12` | 50 | **546** | 0.049 | 546 | 546 | 1,065 | 3.164 | `True` | 0.00% |
| `ba_n12_s06` | `n12` | 20 | **687** | 0.049 | 687 | 625 | 10,018 | 15.003 | `False` | 9.02% |
| `ba_n12_s08` | `n12` | 50 | **271** | 0.044 | 271 | 271 | 1,601 | 5.584 | `True` | 0.00% |
| `ba_n12_s08` | `n12` | 20 | **396** | 0.044 | 396 | 396 | 1,345 | 4.239 | `True` | 0.00% |
| `ba_n12_s10` | `n12` | 50 | **529** | 0.031 | 529 | 529 | 3,773 | 10.598 | `True` | 0.00% |
| `ba_n12_s10` | `n12` | 20 | **677** | 0.031 | 677 | 638 | 11,209 | 15.003 | `False` | 5.76% |
| `ba_n16_s02` | `n16` | 50 | **510** | 3.252 | 510 | 510 | 1,456 | 8.860 | `True` | 0.00% |
| `ba_n16_s02` | `n16` | 20 | **773** | 3.252 | 773 | 737 | 10,547 | 15.002 | `False` | 4.66% |
| `ba_n16_s04` | `n16` | 50 | **587** | 3.392 | 597 | 513 | 6,279 | 15.005 | `False` | 12.61% |
| `ba_n16_s04` | `n16` | 20 | **738** | 3.392 | 738 | 738 | 6,732 | 11.133 | `True` | 0.00% |
| `ba_n16_s06` | `n16` | 50 | **400** | 3.289 | 403 | 324 | 5,716 | 15.006 | `False` | 19.00% |
| `ba_n16_s06` | `n16` | 20 | `INFEASIBLE` | 3.289 | — | 0 | 0 | 0.018 | `True` | 0.00% |
| `ba_n16_s09` | `n16` | 50 | **340** | 3.724 | 340 | 261 | 7,369 | 15.003 | `False` | 23.24% |
| `ba_n16_s09` | `n16` | 20 | `INFEASIBLE` | 3.724 | — | 0 | 0 | 0.013 | `True` | 0.00% |

## 3. Layer 3 — Exact Set-Partitioning MILP Cross-Check (`exact_sp_milp_check.csv` — `20/20` Exact Frontier Match)

- **100% Pareto Frontier Agreement:** Every single `(cost, Omega)` point produced by the C++17 symmetry-broken bitmask join matches the proven HiGHS Set-Partitioning MILP optimum over the identical route pool (`229/229` Pareto solutions verified).
- **Pure Join vs. SP-MILP Speedup:** Median **`28.53x`** on `n12`, **`17.50x`** on `n16` (overall median `20.94x`).

| Instance | Cohort | Skyline Routes | Pareto Pts | SP-MILP Solves | Pricing (ms) | Bitmask Join (ms) | SP-MILP Sweep (ms) | Join vs SP Speedup | Exact Match |
| :--- | :---: | ---: | :---: | :---: | ---: | ---: | ---: | ---: | :---: |
| `ba_n12_s01` | `n12` | 1,902 | 10 | 10 | 1.9 | 28.5 | 688.4 | `24.12x` | **Yes** |
| `ba_n12_s02` | `n12` | 1,583 | 11 | 11 | 1.0 | 22.7 | 854.7 | `37.62x` | **Yes** |
| `ba_n12_s03` | `n12` | 1,612 | 11 | 11 | 0.8 | 24.9 | 1103.3 | `44.28x` | **Yes** |
| `ba_n12_s04` | `n12` | 1,706 | 9 | 9 | 0.8 | 24.9 | 537.6 | `21.60x` | **Yes** |
| `ba_n12_s05` | `n12` | 1,896 | 10 | 10 | 1.6 | 25.8 | 608.1 | `23.61x` | **Yes** |
| `ba_n12_s06` | `n12` | 1,837 | 11 | 11 | 1.3 | 22.3 | 1297.2 | `58.20x` | **Yes** |
| `ba_n12_s07` | `n12` | 1,799 | 10 | 10 | 1.0 | 29.2 | 545.1 | `18.69x` | **Yes** |
| `ba_n12_s08` | `n12` | 1,665 | 11 | 11 | 0.8 | 22.8 | 606.9 | `26.64x` | **Yes** |
| `ba_n12_s09` | `n12` | 1,731 | 8 | 8 | 0.8 | 21.1 | 642.8 | `30.42x` | **Yes** |
| `ba_n12_s10` | `n12` | 1,505 | 8 | 8 | 1.3 | 15.3 | 803.9 | `52.45x` | **Yes** |
| `ba_n16_s01` | `n16` | 18,793 | 11 | 12 | 26.8 | 3143.7 | 34543.2 | `10.99x` | **Yes** |
| `ba_n16_s02` | `n16` | 19,711 | 15 | 16 | 25.4 | 2945.8 | 48150.3 | `16.35x` | **Yes** |
| `ba_n16_s03` | `n16` | 18,578 | 14 | 15 | 16.1 | 2532.2 | 58593.4 | `23.14x` | **Yes** |
| `ba_n16_s04` | `n16` | 19,266 | 16 | 17 | 28.8 | 3013.9 | 47960.3 | `15.91x` | **Yes** |
| `ba_n16_s05` | `n16` | 17,726 | 17 | 18 | 23.9 | 2963.1 | 47870.3 | `16.16x` | **Yes** |
| `ba_n16_s06` | `n16` | 17,927 | 11 | 12 | 22.3 | 2672.7 | 49815.4 | `18.64x` | **Yes** |
| `ba_n16_s07` | `n16` | 19,552 | 12 | 13 | 30.0 | 2660.6 | 49834.6 | `18.73x` | **Yes** |
| `ba_n16_s08` | `n16` | 20,397 | 10 | 11 | 23.5 | 3588.3 | 72763.4 | `20.28x` | **Yes** |
| `ba_n16_s09` | `n16` | 18,557 | 10 | 11 | 29.3 | 4033.2 | 39539.1 | `9.80x` | **Yes** |
| `ba_n16_s10` | `n16` | 17,515 | 14 | 15 | 33.9 | 3037.0 | 60560.3 | `19.94x` | **Yes** |

