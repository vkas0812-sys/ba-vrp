# Multi-Size BA-VRP Scaling Benchmark Report (`n = 12, 16, 20`)

Generated automatically by `summarize_scaling_stats.py`. Every reported Pareto solution is independently verified by `independent_validator.py` (`validate_general_bavrp_solution`).

## Track 1A — Fixed-Station Biosecure Routing (Static Arc-Risk: `A0` vs `A1` vs `A2-Profile`)

| Cohort | Algorithm | Complete | Verified | Median Time (s) | IQR (s) | SGM Time (s) | Mean Pareto Pts | Mean Recall | Timeouts |
| :---: | :--- | :---: | :---: | ---: | :---: | ---: | ---: | ---: | ---: |
| `n12` | `A0` | 0/18 | 18/18 | 16.004 | [16.004, 16.005] | 16.005 | 3.22 | 2.4% | 152 |
| `n12` | `A1` | 0/18 | 18/18 | 14.298 | [13.541, 16.005] | 14.045 | 5.56 | 3.8% | 179 |
| `n12` | `A2-Profile` | 18/18 | 18/18 | 0.051 | [0.047, 0.054] | 0.050 | 10.72 | 100.0% | 0 |
| `n16` | `A0` | 0/17 | 17/17 | 16.004 | [14.905, 16.005] | 15.289 | 2.53 | 0.0% | 121 |
| `n16` | `A1` | 1/17 | 17/17 | 13.560 | [9.049, 16.005] | 10.485 | 3.00 | 0.0% | 122 |
| `n16` | `A2-Profile` | 17/17 | 17/17 | 3.413 | [3.090, 3.798] | 3.486 | 13.35 | 100.0% | 0 |
| `n20` | `A0` | 3/20 | 20/20 | 12.516 | [9.904, 13.755] | 11.940 | 1.30 | 90.0% | 74 |
| `n20` | `A1` | 14/20 | 20/20 | 1.510 | [1.508, 3.016] | 1.990 | 0.30 | 20.0% | 8 |
| `n20` | `A2-Profile` | 0/20 | 20/20 | 16.040 | [16.030, 16.049] | 16.040 | 0.00 | 10.0% | 20 |
| `ALL` | `A0` | 3/55 | 55/55 | 15.974 | [13.461, 16.005] | 14.194 | 2.31 | 33.5% | 347 |
| `ALL` | `A1` | 15/55 | 55/55 | 10.536 | [1.516, 14.341] | 6.690 | 2.85 | 8.5% | 309 |
| `ALL` | `A2-Profile` | 35/55 | 55/55 | 3.640 | [0.055, 16.030] | 3.532 | 7.64 | 67.3% | 20 |

### Paired Nonparametric Statistical Tests (Wilcoxon Signed-Rank + Friedman/Holm)

| Cohort | Metric | Pairwise Comparison | Paired N | W / T / L (A2) | Median Ratio | Wilcoxon p | Rank-Biserial r |
| :---: | :--- | :--- | :---: | :---: | ---: | ---: | ---: |
| `n12` | Runtime (Capped) | `A2-Profile_vs_A0` | 18 | 18/0/0 | 316.25x | 7.63e-06 | -1.000 |
| `n12` | Runtime (Capped) | `A2-Profile_vs_A1` | 18 | 18/0/0 | 288.09x | 7.63e-06 | -1.000 |
| `n12` | Pareto Recall | `A2-Profile_vs_A0` | 18 | 18/0/0 | 0.12x | 8.05e-05 | -1.000 |
| `n12` | Pareto Recall | `A2-Profile_vs_A1` | 18 | 18/0/0 | 0.12x | 9.78e-05 | -1.000 |
| `n16` | Runtime (Capped) | `A2-Profile_vs_A0` | 17 | 17/0/0 | 4.31x | 1.53e-05 | -1.000 |
| `n16` | Runtime (Capped) | `A2-Profile_vs_A1` | 17 | 16/0/1 | 3.56x | 4.58e-05 | -0.974 |
| `n16` | Pareto Recall | `A2-Profile_vs_A0` | 17 | 17/0/0 | — | 3.74e-05 | -1.000 |
| `n16` | Pareto Recall | `A2-Profile_vs_A1` | 17 | 17/0/0 | — | 3.74e-05 | -1.000 |
| `n20` | Runtime (Capped) | `A2-Profile_vs_A0` | 20 | 0/0/20 | 0.78x | 1.91e-06 | +1.000 |
| `n20` | Runtime (Capped) | `A2-Profile_vs_A1` | 20 | 0/0/20 | 0.09x | 1.91e-06 | +1.000 |
| `n20` | Pareto Recall | `A2-Profile_vs_A0` | 20 | 0/3/17 | 1.00x | 5.83e-05 | +1.000 |
| `n20` | Pareto Recall | `A2-Profile_vs_A1` | 20 | 0/17/3 | 1.00x | 0.0835 | +1.000 |
| `ALL` | Runtime (Capped) | `A2-Profile_vs_A0` | 55 | 35/0/20 | 4.21x | 2.71e-06 | -0.727 |
| `ALL` | Runtime (Capped) | `A2-Profile_vs_A1` | 55 | 34/0/21 | 3.48x | 0.4712 | -0.112 |
| `ALL` | Pareto Recall | `A2-Profile_vs_A0` | 55 | 35/3/17 | 0.12x | 0.0144 | -0.353 |
| `ALL` | Pareto Recall | `A2-Profile_vs_A1` | 55 | 35/17/3 | 0.17x | 7.86e-08 | -0.930 |

## Track 1B — Fixed-Station Contamination-Memory (`laya`, Exact `mode=1`: `A0` vs `A1` vs `A2-Profile`)

| Cohort | Algorithm | Complete | Verified | Median Time (s) | IQR (s) | SGM Time (s) | Mean Pareto Pts | Mean Recall | Timeouts |
| :---: | :--- | :---: | :---: | ---: | :---: | ---: | ---: | ---: | ---: |
| `n12` | `A0` | 18/18 | 18/18 | 0.357 | [0.238, 0.518] | 0.382 | 2.39 | 8.4% | 0 |
| `n12` | `A1` | 17/18 | 18/18 | 0.808 | [0.711, 1.013] | 0.864 | 25.72 | 90.5% | 0 |
| `n12` | `A2-Profile` | 18/18 | 18/18 | 0.075 | [0.068, 0.081] | 0.075 | 27.22 | 100.0% | 0 |
| `n16` | `A0` | 16/17 | 17/17 | 1.493 | [0.994, 2.025] | 1.604 | 2.76 | 2.6% | 1 |
| `n16` | `A1` | 0/17 | 17/17 | 6.863 | [5.755, 8.262] | 6.948 | 33.53 | 40.9% | 1 |
| `n16` | `A2-Profile` | 17/17 | 17/17 | 10.417 | [9.744, 12.075] | 10.569 | 74.29 | 100.0% | 0 |
| `ALL` | `A0` | 34/35 | 35/35 | 0.586 | [0.357, 1.409] | 0.880 | 2.57 | 5.6% | 1 |
| `ALL` | `A1` | 17/35 | 35/35 | 1.470 | [0.808, 6.697] | 2.771 | 29.51 | 66.5% | 1 |
| `ALL` | `A2-Profile` | 35/35 | 35/35 | 0.094 | [0.075, 10.252] | 2.409 | 50.09 | 100.0% | 0 |

### Paired Nonparametric Statistical Tests (Wilcoxon Signed-Rank + Friedman/Holm)

| Cohort | Metric | Pairwise Comparison | Paired N | W / T / L (A2) | Median Ratio | Wilcoxon p | Rank-Biserial r |
| :---: | :--- | :--- | :---: | :---: | ---: | ---: | ---: |
| `n12` | Runtime (Capped) | `A2-Profile_vs_A0` | 18 | 18/0/0 | 4.83x | 7.63e-06 | -1.000 |
| `n12` | Runtime (Capped) | `A2-Profile_vs_A1` | 18 | 18/0/0 | 11.11x | 7.63e-06 | -1.000 |
| `n12` | Pareto Recall | `A2-Profile_vs_A0` | 18 | 18/0/0 | 0.08x | 0.0002 | -1.000 |
| `n12` | Pareto Recall | `A2-Profile_vs_A1` | 18 | 15/3/0 | 0.89x | 0.0003 | -1.000 |
| `n16` | Runtime (Capped) | `A2-Profile_vs_A0` | 17 | 0/0/17 | 0.12x | 1.53e-05 | +1.000 |
| `n16` | Runtime (Capped) | `A2-Profile_vs_A1` | 17 | 2/0/15 | 0.63x | 7.63e-05 | +0.961 |
| `n16` | Pareto Recall | `A2-Profile_vs_A0` | 17 | 17/0/0 | 0.03x | 0.0003 | -1.000 |
| `n16` | Pareto Recall | `A2-Profile_vs_A1` | 17 | 17/0/0 | 0.41x | 1.53e-05 | -1.000 |
| `ALL` | Runtime (Capped) | `A2-Profile_vs_A0` | 35 | 18/0/17 | 2.10x | 0.0174 | +0.457 |
| `ALL` | Runtime (Capped) | `A2-Profile_vs_A1` | 35 | 20/0/15 | 7.53x | 0.1684 | +0.270 |
| `ALL` | Pareto Recall | `A2-Profile_vs_A0` | 35 | 35/0/0 | 0.05x | 2.47e-07 | -1.000 |
| `ALL` | Pareto Recall | `A2-Profile_vs_A1` | 35 | 32/3/0 | 0.74x | 3.17e-07 | -1.000 |

