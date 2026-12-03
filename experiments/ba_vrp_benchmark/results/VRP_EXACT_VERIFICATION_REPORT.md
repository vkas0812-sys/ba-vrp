# Three-Layer Independent Exact Verification Report (Fixed-Station BA-VRP)

Paper 1 & Master's Thesis (`vkas0812-sys/ba-vrp`). Independently verifies `A2-Profile` against exhaustive brute-force enumeration, compact 2-index Arc-Flow MILP, and HiGHS Set-Partitioning MILP.

## 1. Pure-Python Brute-Force Combinatorial Oracle (`exact_bruteforce_vrp_oracle.csv` — `10/10` Exact Frontier Match)

| Instance | $n$ | Verification Mode | Brute-Force Partitions | Pareto Pts | Oracle Best Cost | Solver Best Cost | Oracle Time (ms) | Solver Time (ms) | Match |
| :--- | :---: | :--- | ---: | :---: | ---: | ---: | ---: | ---: | :---: |
| `micro_n6_s601` | 6 | `pareto_frontier_static` | 9,668 | 6 | 250 | 250 | 94.3 | 7.2 | **100%** |
| `micro_n6_s601` | 6 | `pareto_frontier_memory` | 8,336 | 13 | 304 | 304 | 99.2 | 7.8 | **100%** |
| `micro_n6_s602` | 6 | `pareto_frontier_static` | 9,228 | 8 | 232 | 232 | 81.1 | 6.9 | **100%** |
| `micro_n6_s602` | 6 | `pareto_frontier_memory` | 7,926 | 19 | 261 | 261 | 88.9 | 7.8 | **100%** |
| `micro_n6_s603` | 6 | `pareto_frontier_static` | 10,971 | 4 | 286 | 286 | 92.7 | 6.7 | **100%** |
| `micro_n6_s603` | 6 | `pareto_frontier_memory` | 7,134 | 15 | 340 | 340 | 80.6 | 7.8 | **100%** |
| `micro_n7_s701` | 7 | `pareto_frontier_static` | 33,167 | 6 | 327 | 327 | 370.0 | 7.8 | **100%** |
| `micro_n7_s701` | 7 | `pareto_frontier_memory` | 21,737 | 21 | 357 | 357 | 318.0 | 8.7 | **100%** |
| `micro_n7_s702` | 7 | `pareto_frontier_static` | 24,727 | 4 | 267 | 267 | 266.4 | 9.2 | **100%** |
| `micro_n7_s702` | 7 | `pareto_frontier_memory` | 27,530 | 14 | 327 | 327 | 386.1 | 8.7 | **100%** |

## 2. Independent 2-Index Arc-Flow MILP Baseline (`exact_arc_baseline.csv` — `9/20` Certified `0.00%`, `0` Bound Contradictions)

| Instance | Cohort | $\varepsilon$ | `A2-Profile` Cost | `A2` Time (s) | Arc Incumbent | Arc Dual LB | MIP Nodes | Arc Time (s) | Certified | Bound Gap % |
| :--- | :---: | :---: | ---: | ---: | ---: | ---: | ---: | ---: | :---: | ---: |
| `ba_n12_s01` | `n12` | 50 | **499** | 0.083 | 499 | 499 | 48 | 1.638 | `True` | 0.00% |
| `ba_n12_s01` | `n12` | 20 | **668** | 0.083 | 668 | 668 | 1,178 | 5.907 | `True` | 0.00% |
| `ba_n12_s03` | `n12` | 50 | **443** | 0.079 | 443 | 407 | 4,000 | 15.011 | `False` | 8.13% |
| `ba_n12_s03` | `n12` | 20 | **578** | 0.079 | 578 | 578 | 4,589 | 13.360 | `True` | 0.00% |
| `ba_n12_s05` | `n12` | 50 | **509** | 0.084 | 509 | 509 | 437 | 6.745 | `True` | 0.00% |
| `ba_n12_s05` | `n12` | 20 | **657** | 0.084 | 657 | 657 | 1,099 | 6.157 | `True` | 0.00% |
| `ba_n12_s06` | `n12` | 50 | **546** | 0.077 | 546 | 506 | 4,030 | 15.010 | `False` | 7.33% |
| `ba_n12_s06` | `n12` | 20 | **687** | 0.077 | 687 | 621 | 4,439 | 15.017 | `False` | 9.61% |
| `ba_n12_s08` | `n12` | 50 | **271** | 0.081 | 271 | 271 | 2,116 | 10.564 | `True` | 0.00% |
| `ba_n12_s08` | `n12` | 20 | **396** | 0.081 | 396 | 396 | 1,084 | 5.867 | `True` | 0.00% |
| `ba_n12_s10` | `n12` | 50 | **529** | 0.056 | 529 | 498 | 3,113 | 15.010 | `False` | 5.86% |
| `ba_n12_s10` | `n12` | 20 | **677** | 0.056 | 677 | 632 | 4,609 | 15.008 | `False` | 6.65% |
| `ba_n16_s02` | `n16` | 50 | **510** | 6.676 | 534 | 440 | 2,354 | 15.012 | `False` | 13.73% |
| `ba_n16_s02` | `n16` | 20 | **773** | 6.676 | 773 | 733 | 2,871 | 15.010 | `False` | 5.17% |
| `ba_n16_s04` | `n16` | 50 | **587** | 6.122 | 593 | 503 | 2,738 | 15.011 | `False` | 14.31% |
| `ba_n16_s04` | `n16` | 20 | **738** | 6.122 | 738 | 694 | 2,791 | 15.008 | `False` | 5.96% |
| `ba_n16_s06` | `n16` | 50 | **400** | 5.976 | 404 | 317 | 2,456 | 15.011 | `False` | 20.75% |
| `ba_n16_s06` | `n16` | 20 | `INFEASIBLE` | 5.976 | — | 0 | 0 | 0.037 | `True` | 0.00% |
| `ba_n16_s09` | `n16` | 50 | **340** | 6.155 | 340 | 243 | 2,458 | 15.013 | `False` | 28.53% |
| `ba_n16_s09` | `n16` | 20 | `INFEASIBLE` | 6.155 | — | 0 | 0 | 0.047 | `True` | 0.00% |

## 3. Exact Set-Partitioning MILP Cross-Check (`exact_sp_milp_check.csv` — `19/19` Instances, `218/218` Exact Pareto Match)

- **Pure Bitmask Join vs. SP-MILP Speedup:** Median **`28.20x`** on `n12`, **`13.92x`** on `n16`.

| Instance | Cohort | Skyline Routes | Pareto Pts | SP-MILP Solves | Pricing (ms) | Bitmask Join (ms) | SP-MILP Sweep (ms) | Join vs SP Speedup | Exact Match |
| :--- | :---: | ---: | :---: | :---: | ---: | ---: | ---: | ---: | :---: |
| `ba_n12_s01` | `n12` | 1,902 | 10 | 10 | 5.5 | 70.2 | 1696.1 | `24.18x` | **Yes** |
| `ba_n12_s02` | `n12` | 1,583 | 11 | 11 | 5.1 | 62.5 | 1824.8 | `29.19x` | **Yes** |
| `ba_n12_s03` | `n12` | 1,612 | 11 | 11 | 3.0 | 54.3 | 2805.7 | `51.71x` | **Yes** |
| `ba_n12_s04` | `n12` | 1,706 | 9 | 9 | 3.3 | 48.3 | 1243.9 | `25.76x` | **Yes** |
| `ba_n12_s05` | `n12` | 1,896 | 10 | 10 | 3.5 | 60.1 | 1429.4 | `23.77x` | **Yes** |
| `ba_n12_s06` | `n12` | 1,837 | 11 | 11 | 3.3 | 54.3 | 3345.8 | `61.61x` | **Yes** |
| `ba_n12_s07` | `n12` | 1,799 | 10 | 10 | 3.3 | 61.6 | 1413.2 | `22.94x` | **Yes** |
| `ba_n12_s08` | `n12` | 1,665 | 11 | 11 | 3.1 | 59.6 | 1623.3 | `27.22x` | **Yes** |
| `ba_n12_s09` | `n12` | 1,731 | 8 | 8 | 3.1 | 49.6 | 1541.8 | `31.07x` | **Yes** |
| `ba_n12_s10` | `n12` | 1,505 | 8 | 8 | 3.0 | 40.4 | 2452.8 | `60.75x` | **Yes** |
| `ba_n16_s02` | `n16` | 19,711 | 15 | 16 | 64.5 | 6201.6 | 81402.8 | `13.13x` | **Yes** |
| `ba_n16_s03` | `n16` | 18,578 | 14 | 15 | 69.2 | 5558.9 | 88933.5 | `16.00x` | **Yes** |
| `ba_n16_s04` | `n16` | 19,266 | 16 | 17 | 60.5 | 6261.3 | 82989.9 | `13.25x` | **Yes** |
| `ba_n16_s05` | `n16` | 17,726 | 17 | 18 | 63.6 | 5775.4 | 73041.9 | `12.65x` | **Yes** |
| `ba_n16_s06` | `n16` | 17,927 | 11 | 12 | 56.0 | 5580.0 | 79378.5 | `14.23x` | **Yes** |
| `ba_n16_s07` | `n16` | 19,552 | 12 | 13 | 60.2 | 5675.7 | 79014.4 | `13.92x` | **Yes** |
| `ba_n16_s08` | `n16` | 20,397 | 10 | 11 | 62.7 | 6543.0 | 115330.9 | `17.63x` | **Yes** |
| `ba_n16_s09` | `n16` | 18,557 | 10 | 11 | 66.3 | 6283.3 | 56777.2 | `9.04x` | **Yes** |
| `ba_n16_s10` | `n16` | 17,515 | 14 | 15 | 55.1 | 5800.2 | 124695.3 | `21.50x` | **Yes** |
