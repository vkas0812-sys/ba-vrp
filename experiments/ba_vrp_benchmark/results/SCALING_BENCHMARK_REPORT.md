# Multi-Size BA-VRP Scaling Benchmark Report (`n = 12, 16, 20`)

Generated automatically by `summarize_scaling_stats.py`. Every reported Pareto solution is independently verified by `independent_validator.py` (`validate_general_bavrp_solution`).

## Track 1A — Fixed-Station Biosecure Routing (Static Arc-Risk: `A0` vs `A1` vs `A2-Profile`)

| Cohort | Algorithm | Complete | Verified | Median Time (s) | IQR (s) | SGM Time (s) | Mean Pareto Pts | Mean Recall | Timeouts |
| :---: | :--- | :---: | :---: | ---: | :---: | ---: | ---: | ---: | ---: |
| `n12` | `A0` | 0/10 | 10/10 | 16.009 | [16.008, 16.016] | 16.012 | 3.20 | 0.0% | 93 |
| `n12` | `A1` | 0/10 | 10/10 | 15.562 | [13.952, 16.013] | 14.889 | 6.20 | 5.7% | 105 |
| `n12` | `A2-Profile` | 10/10 | 10/10 | 0.085 | [0.072, 0.091] | 0.085 | 9.90 | 100.0% | 0 |
| `n16` | `A0` | 0/10 | 10/10 | 16.006 | [15.341, 16.007] | 15.696 | 2.40 | 0.0% | 92 |
| `n16` | `A1` | 0/10 | 10/10 | 16.007 | [15.383, 16.008] | 15.195 | 5.00 | 0.0% | 108 |
| `n16` | `A2-Profile` | 10/10 | 10/10 | 5.426 | [3.723, 5.937] | 4.829 | 13.00 | 100.0% | 0 |
| `n20` | `A0` | 0/10 | 10/10 | 15.140 | [13.581, 16.005] | 14.302 | 1.70 | 41.7% | 67 |
| `n20` | `A1` | 1/10 | 10/10 | 5.281 | [3.399, 11.702] | 6.103 | 1.80 | 58.3% | 42 |
| `n20` | `A2-Profile` | 0/10 | 10/10 | 16.009 | [16.009, 16.010] | 16.011 | 0.00 | 0.0% | 10 |
| `ALL` | `A0` | 0/30 | 30/30 | 16.006 | [15.130, 16.009] | 15.319 | 2.43 | 13.9% | 252 |
| `ALL` | `A1` | 1/30 | 30/30 | 15.104 | [10.955, 16.007] | 11.226 | 4.33 | 21.3% | 255 |
| `ALL` | `A2-Profile` | 20/30 | 30/30 | 5.426 | [0.094, 16.009] | 3.756 | 7.63 | 66.7% | 10 |

### Paired Nonparametric Statistical Tests (Wilcoxon Signed-Rank + Friedman/Holm)

| Cohort | Metric | Pairwise Comparison | Paired N | W / T / L (A2) | Median Ratio | Wilcoxon p | Rank-Biserial r |
| :---: | :--- | :--- | :---: | :---: | ---: | ---: | ---: |
| `n12` | Runtime (Capped) | `A2-Profile_vs_A0` | 10 | 10/0/0 | 188.24x | 0.0020 | -1.000 |
| `n12` | Runtime (Capped) | `A2-Profile_vs_A1` | 10 | 10/0/0 | 183.60x | 0.0020 | -1.000 |
| `n12` | Pareto Recall | `A2-Profile_vs_A0` | 10 | 10/0/0 | — | 0.0020 | -1.000 |
| `n12` | Pareto Recall | `A2-Profile_vs_A1` | 10 | 10/0/0 | 0.14x | 0.0020 | -1.000 |
| `n16` | Runtime (Capped) | `A2-Profile_vs_A0` | 10 | 10/0/0 | 2.87x | 0.0020 | -1.000 |
| `n16` | Runtime (Capped) | `A2-Profile_vs_A1` | 10 | 10/0/0 | 2.87x | 0.0020 | -1.000 |
| `n16` | Pareto Recall | `A2-Profile_vs_A0` | 10 | 10/0/0 | — | 0.0020 | -1.000 |
| `n16` | Pareto Recall | `A2-Profile_vs_A1` | 10 | 10/0/0 | — | 0.0020 | -1.000 |
| `n20` | Runtime (Capped) | `A2-Profile_vs_A0` | 10 | 1/0/9 | 0.95x | 0.0059 | +0.927 |
| `n20` | Runtime (Capped) | `A2-Profile_vs_A1` | 10 | 0/0/10 | 0.33x | 0.0020 | +1.000 |
| `n20` | Pareto Recall | `A2-Profile_vs_A0` | 10 | 0/5/5 | — | 0.0625 | +1.000 |
| `n20` | Pareto Recall | `A2-Profile_vs_A1` | 10 | 0/3/7 | — | 0.0156 | +1.000 |
| `ALL` | Runtime (Capped) | `A2-Profile_vs_A0` | 30 | 21/0/9 | 2.87x | 7.91e-05 | -0.772 |
| `ALL` | Runtime (Capped) | `A2-Profile_vs_A1` | 30 | 20/0/10 | 2.87x | 0.0087 | -0.540 |
| `ALL` | Pareto Recall | `A2-Profile_vs_A0` | 30 | 20/5/5 | — | 0.0007 | -0.723 |
| `ALL` | Pareto Recall | `A2-Profile_vs_A1` | 30 | 20/3/7 | 0.14x | 0.0097 | -0.534 |

## Track 1B — Fixed-Station Contamination-Memory (`laya`, Exact `mode=1`: `A0` vs `A1` vs `A2-Profile`)

| Cohort | Algorithm | Complete | Verified | Median Time (s) | IQR (s) | SGM Time (s) | Mean Pareto Pts | Mean Recall | Timeouts |
| :---: | :--- | :---: | :---: | ---: | :---: | ---: | ---: | ---: | ---: |
| `n12` | `A0` | 10/10 | 10/10 | 0.231 | [0.188, 0.285] | 0.257 | 2.40 | 8.9% | 0 |
| `n12` | `A1` | 10/10 | 10/10 | 0.760 | [0.742, 0.821] | 0.789 | 23.30 | 92.4% | 0 |
| `n12` | `A2-Profile` | 10/10 | 10/10 | 0.055 | [0.053, 0.058] | 0.055 | 24.40 | 100.0% | 0 |
| `n16` | `A0` | 10/10 | 10/10 | 1.063 | [0.825, 1.928] | 1.366 | 2.80 | 3.2% | 0 |
| `n16` | `A1` | 0/10 | 10/10 | 6.522 | [5.747, 8.629] | 7.306 | 33.60 | 45.7% | 1 |
| `n16` | `A2-Profile` | 9/10 | 10/10 | 13.008 | [11.945, 14.211] | 11.588 | 67.40 | 90.0% | 1 |
| `ALL` | `A0` | 20/20 | 20/20 | 0.502 | [0.236, 1.018] | 0.725 | 2.60 | 6.1% | 0 |
| `ALL` | `A1` | 10/20 | 20/20 | 3.171 | [0.762, 6.370] | 2.854 | 28.45 | 69.0% | 1 |
| `ALL` | `A2-Profile` | 19/20 | 20/20 | 2.845 | [0.056, 12.871] | 2.645 | 45.90 | 95.0% | 1 |

### Paired Nonparametric Statistical Tests (Wilcoxon Signed-Rank + Friedman/Holm)

| Cohort | Metric | Pairwise Comparison | Paired N | W / T / L (A2) | Median Ratio | Wilcoxon p | Rank-Biserial r |
| :---: | :--- | :--- | :---: | :---: | ---: | ---: | ---: |
| `n12` | Runtime (Capped) | `A2-Profile_vs_A0` | 10 | 10/0/0 | 4.55x | 0.0020 | -1.000 |
| `n12` | Runtime (Capped) | `A2-Profile_vs_A1` | 10 | 10/0/0 | 13.46x | 0.0020 | -1.000 |
| `n12` | Pareto Recall | `A2-Profile_vs_A0` | 10 | 10/0/0 | 0.08x | 0.0020 | -1.000 |
| `n12` | Pareto Recall | `A2-Profile_vs_A1` | 10 | 8/2/0 | 0.91x | 0.0078 | -1.000 |
| `n16` | Runtime (Capped) | `A2-Profile_vs_A0` | 10 | 0/0/10 | 0.08x | 0.0020 | +1.000 |
| `n16` | Runtime (Capped) | `A2-Profile_vs_A1` | 10 | 3/0/7 | 0.47x | 0.0371 | +0.746 |
| `n16` | Pareto Recall | `A2-Profile_vs_A0` | 10 | 9/0/1 | 0.03x | 0.0039 | -0.964 |
| `n16` | Pareto Recall | `A2-Profile_vs_A1` | 10 | 9/0/1 | 0.41x | 0.0840 | -0.636 |
| `ALL` | Runtime (Capped) | `A2-Profile_vs_A0` | 20 | 10/0/10 | 1.66x | 0.0637 | +0.476 |
| `ALL` | Runtime (Capped) | `A2-Profile_vs_A1` | 20 | 13/0/7 | 5.88x | 0.6477 | +0.124 |
| `ALL` | Pareto Recall | `A2-Profile_vs_A0` | 20 | 19/0/1 | 0.06x | 0.0001 | -0.991 |
| `ALL` | Pareto Recall | `A2-Profile_vs_A1` | 20 | 17/2/1 | 0.83x | 0.0018 | -0.789 |

