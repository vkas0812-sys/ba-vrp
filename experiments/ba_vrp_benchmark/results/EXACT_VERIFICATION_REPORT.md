# Three-Layer Independent Exact Verification Report — BA-VRP (Fixed-Station Biosecure Routing)

Generated automatically by `run_exact_verification.py --layers oracle arc sp`. Every Pareto solution is verified independently without sharing solver code.

## 1. Layer 1 — Pure-Python Brute-Force Combinatorial Oracle (`exact_bruteforce_oracle.csv` — `10/10` Exact Frontier Match)

| Instance | $n$ | Verification Mode | Brute-Force Partitions | Pareto Pts | Oracle Best Cost | Solver Best Cost | Oracle Time (ms) | Solver Time (ms) | Match |
| :--- | :---: | :--- | ---: | :---: | ---: | ---: | ---: | ---: | :---: |
| `micro_n6_s601` | 6 | `pareto_frontier_static` | 9,668 | 6 | 250 | 250 | 23.1 | 5.3 | **100%** |
| `micro_n6_s601` | 6 | `pareto_frontier_memory` | 8,336 | 13 | 304 | 304 | 28.8 | 5.2 | **100%** |
| `micro_n6_s602` | 6 | `pareto_frontier_static` | 9,228 | 8 | 232 | 232 | 23.9 | 3.8 | **100%** |
| `micro_n6_s602` | 6 | `pareto_frontier_memory` | 7,926 | 19 | 261 | 261 | 26.1 | 6.3 | **100%** |
| `micro_n6_s603` | 6 | `pareto_frontier_static` | 10,971 | 4 | 286 | 286 | 27.2 | 4.8 | **100%** |
| `micro_n6_s603` | 6 | `pareto_frontier_memory` | 7,134 | 15 | 340 | 340 | 25.6 | 5.1 | **100%** |
| `micro_n7_s701` | 7 | `pareto_frontier_static` | 33,167 | 6 | 327 | 327 | 134.3 | 5.0 | **100%** |
| `micro_n7_s701` | 7 | `pareto_frontier_memory` | 21,737 | 21 | 357 | 357 | 111.9 | 4.8 | **100%** |
| `micro_n7_s702` | 7 | `pareto_frontier_static` | 24,727 | 4 | 267 | 267 | 101.5 | 5.7 | **100%** |
| `micro_n7_s702` | 7 | `pareto_frontier_memory` | 27,530 | 14 | 327 | 327 | 136.3 | 5.8 | **100%** |

## 2. Layer 2 — Independent 2-Index Arc-Flow MILP Baseline (`exact_arc_baseline.csv` — `14/20` Certified `0.00%`, `0` Bound Contradictions)

| Instance | Cohort | $\varepsilon$ | `A2-Profile` Cost | `A2` Time (s) | Arc Incumbent | Arc Dual LB | MIP Nodes | Arc Time (s) | Certified | Bound Gap % |
| :--- | :---: | :---: | ---: | ---: | ---: | ---: | ---: | ---: | :---: | ---: |
| `ba_n12_s01` | `n12` | 50 | **499** | 0.035 | 499 | 499 | 60 | 0.714 | `True` | 0.00% |
| `ba_n12_s01` | `n12` | 20 | **668** | 0.035 | 668 | 668 | 637 | 3.184 | `True` | 0.00% |
| `ba_n12_s03` | `n12` | 50 | **443** | 0.033 | 443 | 443 | 4,895 | 10.542 | `True` | 0.00% |
| `ba_n12_s03` | `n12` | 20 | **578** | 0.033 | 578 | 578 | 808 | 3.631 | `True` | 0.00% |
| `ba_n12_s05` | `n12` | 50 | **509** | 0.049 | 509 | 509 | 548 | 4.432 | `True` | 0.00% |
| `ba_n12_s05` | `n12` | 20 | **657** | 0.049 | 657 | 657 | 457 | 3.369 | `True` | 0.00% |
| `ba_n12_s06` | `n12` | 50 | **546** | 0.036 | 546 | 546 | 3,515 | 9.148 | `True` | 0.00% |
| `ba_n12_s06` | `n12` | 20 | **687** | 0.036 | 687 | 622 | 8,212 | 15.008 | `False` | 9.46% |
| `ba_n12_s08` | `n12` | 50 | **271** | 0.050 | 271 | 271 | 1,294 | 4.903 | `True` | 0.00% |
| `ba_n12_s08` | `n12` | 20 | **396** | 0.050 | 396 | 396 | 1,066 | 4.556 | `True` | 0.00% |
| `ba_n12_s10` | `n12` | 50 | **529** | 0.025 | 529 | 529 | 4,401 | 12.858 | `True` | 0.00% |
| `ba_n12_s10` | `n12` | 20 | **677** | 0.025 | 677 | 633 | 7,375 | 15.004 | `False` | 6.50% |
| `ba_n16_s02` | `n16` | 50 | **510** | 4.157 | 510 | 510 | 1,874 | 10.044 | `True` | 0.00% |
| `ba_n16_s02` | `n16` | 20 | **773** | 4.157 | 773 | 735 | 8,034 | 15.006 | `False` | 4.92% |
| `ba_n16_s04` | `n16` | 50 | **587** | 4.323 | 587 | 501 | 4,958 | 15.009 | `False` | 14.65% |
| `ba_n16_s04` | `n16` | 20 | **738** | 4.323 | 738 | 738 | 3,621 | 10.295 | `True` | 0.00% |
| `ba_n16_s06` | `n16` | 50 | **400** | 3.658 | 403 | 318 | 4,787 | 15.007 | `False` | 20.50% |
| `ba_n16_s06` | `n16` | 20 | `INFEASIBLE` | 3.658 | — | 0 | 0 | 0.006 | `True` | 0.00% |
| `ba_n16_s09` | `n16` | 50 | **340** | 4.387 | 343 | 248 | 5,643 | 15.006 | `False` | 27.06% |
| `ba_n16_s09` | `n16` | 20 | `INFEASIBLE` | 4.387 | — | 0 | 0 | 0.005 | `True` | 0.00% |

## 3. Layer 3 — Exact Set-Partitioning MILP Cross-Check (`exact_sp_milp_check.csv` — `20/20` Exact Frontier Match)

- **100% Pareto Frontier Agreement:** Every single `(cost, Omega)` point produced by the C++17 symmetry-broken bitmask join matches the proven HiGHS Set-Partitioning MILP optimum over the identical route pool (`229/229` Pareto solutions verified).
- **Pure Join vs. SP-MILP Speedup:** Median **`29.33x`** on `n12`, **`12.44x`** on `n16` (overall median `17.61x`).

| Instance | Cohort | Skyline Routes | Pareto Pts | SP-MILP Solves | Pricing (ms) | Bitmask Join (ms) | SP-MILP Sweep (ms) | Join vs SP Speedup | Exact Match |
| :--- | :---: | ---: | :---: | :---: | ---: | ---: | ---: | ---: | :---: |
| `ba_n12_s01` | `n12` | 1,902 | 10 | 10 | 2.7 | 36.0 | 924.1 | `25.70x` | **Yes** |
| `ba_n12_s02` | `n12` | 1,583 | 11 | 11 | 2.4 | 31.1 | 1046.7 | `33.67x` | **Yes** |
| `ba_n12_s03` | `n12` | 1,612 | 11 | 11 | 1.6 | 30.5 | 1471.0 | `48.20x` | **Yes** |
| `ba_n12_s04` | `n12` | 1,706 | 9 | 9 | 1.8 | 24.1 | 754.8 | `31.38x` | **Yes** |
| `ba_n12_s05` | `n12` | 1,896 | 10 | 10 | 1.8 | 31.3 | 829.3 | `26.53x` | **Yes** |
| `ba_n12_s06` | `n12` | 1,837 | 11 | 11 | 1.7 | 31.8 | 2066.4 | `65.05x` | **Yes** |
| `ba_n12_s07` | `n12` | 1,799 | 10 | 10 | 2.0 | 35.2 | 736.1 | `20.91x` | **Yes** |
| `ba_n12_s08` | `n12` | 1,665 | 11 | 11 | 2.7 | 36.5 | 834.6 | `22.87x` | **Yes** |
| `ba_n12_s09` | `n12` | 1,731 | 8 | 8 | 1.9 | 29.9 | 814.3 | `27.28x` | **Yes** |
| `ba_n12_s10` | `n12` | 1,505 | 8 | 8 | 2.7 | 24.6 | 1270.8 | `51.65x` | **Yes** |
| `ba_n16_s01` | `n16` | 18,793 | 11 | 12 | 41.6 | 4536.3 | 43951.9 | `9.69x` | **Yes** |
| `ba_n16_s02` | `n16` | 19,711 | 15 | 16 | 50.5 | 4325.9 | 50547.0 | `11.68x` | **Yes** |
| `ba_n16_s03` | `n16` | 18,578 | 14 | 15 | 94.0 | 3602.6 | 51262.8 | `14.23x` | **Yes** |
| `ba_n16_s04` | `n16` | 19,266 | 16 | 17 | 91.4 | 4353.0 | 43410.1 | `9.97x` | **Yes** |
| `ba_n16_s05` | `n16` | 17,726 | 17 | 18 | 69.5 | 4150.7 | 59398.1 | `14.31x` | **Yes** |
| `ba_n16_s06` | `n16` | 17,927 | 11 | 12 | 67.5 | 3857.1 | 49395.2 | `12.81x` | **Yes** |
| `ba_n16_s07` | `n16` | 19,552 | 12 | 13 | 71.0 | 3802.0 | 45839.1 | `12.06x` | **Yes** |
| `ba_n16_s08` | `n16` | 20,397 | 10 | 11 | 77.6 | 4809.0 | 65190.0 | `13.56x` | **Yes** |
| `ba_n16_s09` | `n16` | 18,557 | 10 | 11 | 61.9 | 4274.3 | 26803.4 | `6.27x` | **Yes** |
| `ba_n16_s10` | `n16` | 17,515 | 14 | 15 | 72.5 | 3998.8 | 56557.4 | `14.14x` | **Yes** |

