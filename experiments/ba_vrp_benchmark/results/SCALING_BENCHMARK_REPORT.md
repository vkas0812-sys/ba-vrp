# Multi-Size BA-VRP Scaling Benchmark Report (`n = 12, 16, 20`)

Generated automatically by `summarize_scaling_stats.py`. Every reported Pareto solution is independently verified by `independent_validator.py` (`validate_general_bavrp_solution`).

## Track 1 — Fixed-Station Biosecure Routing (Static Arc-Risk: `A0` vs `A1` vs `A2-Profile`)

| Cohort | Algorithm | Complete | Verified | Median Time (s) | IQR (s) | SGM Time (s) | Mean Pareto Pts | Mean Recall | Timeouts |
| :---: | :--- | :---: | :---: | ---: | :---: | ---: | ---: | ---: | ---: |
| `n12` | `A0` | 0/10 | 10/10 | 16.021 | [16.015, 16.024] | 16.022 | 3.10 | 0.0% | 113 |
| `n12` | `A1` | 0/10 | 10/10 | 15.302 | [14.086, 16.021] | 12.635 | 4.60 | 1.1% | 90 |
| `n12` | `A2-Profile` | 10/10 | 10/10 | 0.168 | [0.143, 0.183] | 0.170 | 9.90 | 100.0% | 0 |
| `n16` | `A0` | 0/10 | 10/10 | 16.017 | [15.466, 16.026] | 15.787 | 2.70 | 2.9% | 98 |
| `n16` | `A1` | 0/10 | 10/10 | 14.620 | [10.292, 16.025] | 10.755 | 3.90 | 7.1% | 82 |
| `n16` | `A2-Profile` | 9/10 | 10/10 | 11.786 | [8.904, 14.850] | 11.530 | 11.90 | 90.0% | 1 |
| `n20` | `A0` | 0/10 | 10/10 | 15.259 | [13.773, 16.014] | 14.395 | 1.70 | 54.5% | 59 |
| `n20` | `A1` | 1/10 | 10/10 | 6.101 | [3.441, 11.069] | 6.009 | 2.10 | 45.5% | 40 |
| `n20` | `A2-Profile` | 0/10 | 10/10 | 16.070 | [16.061, 16.078] | 16.076 | 0.00 | 0.0% | 10 |
| `ALL` | `A0` | 0/30 | 30/30 | 16.015 | [15.370, 16.025] | 15.385 | 2.50 | 19.1% | 270 |
| `ALL` | `A1` | 1/30 | 30/30 | 13.766 | [5.341, 16.016] | 9.396 | 3.53 | 17.9% | 212 |
| `ALL` | `A2-Profile` | 19/30 | 30/30 | 11.786 | [0.190, 16.061] | 5.302 | 7.27 | 63.3% | 11 |

### Paired Nonparametric Statistical Tests (Wilcoxon Signed-Rank + Friedman/Holm)

| Cohort | Metric | Pairwise Comparison | Paired N | W / T / L (A2) | Median Ratio | Wilcoxon p | Rank-Biserial r |
| :---: | :--- | :--- | :---: | :---: | ---: | ---: | ---: |
| `n12` | Runtime (Capped) | `A2-Profile_vs_A0` | 10 | 10/0/0 | 95.15x | 0.0020 | -1.000 |
| `n12` | Runtime (Capped) | `A2-Profile_vs_A1` | 10 | 10/0/0 | 87.09x | 0.0020 | -1.000 |
| `n12` | Pareto Recall | `A2-Profile_vs_A0` | 10 | 10/0/0 | — | 0.0020 | -1.000 |
| `n12` | Pareto Recall | `A2-Profile_vs_A1` | 10 | 10/0/0 | 0.11x | 0.0020 | -1.000 |
| `n16` | Runtime (Capped) | `A2-Profile_vs_A0` | 10 | 9/0/1 | 1.34x | 0.0039 | -0.964 |
| `n16` | Runtime (Capped) | `A2-Profile_vs_A1` | 10 | 6/0/4 | 1.04x | 0.6250 | -0.200 |
| `n16` | Pareto Recall | `A2-Profile_vs_A0` | 10 | 9/0/1 | — | 0.0039 | -0.964 |
| `n16` | Pareto Recall | `A2-Profile_vs_A1` | 10 | 9/0/1 | — | 0.0039 | -0.964 |
| `n20` | Runtime (Capped) | `A2-Profile_vs_A0` | 10 | 0/0/10 | 0.95x | 0.0020 | +1.000 |
| `n20` | Runtime (Capped) | `A2-Profile_vs_A1` | 10 | 0/0/10 | 0.38x | 0.0020 | +1.000 |
| `n20` | Pareto Recall | `A2-Profile_vs_A0` | 10 | 0/2/8 | — | 0.0078 | +1.000 |
| `n20` | Pareto Recall | `A2-Profile_vs_A1` | 10 | 0/4/6 | — | 0.0312 | +1.000 |
| `ALL` | Runtime (Capped) | `A2-Profile_vs_A0` | 30 | 19/0/11 | 1.34x | 0.0015 | -0.643 |
| `ALL` | Runtime (Capped) | `A2-Profile_vs_A1` | 30 | 16/0/14 | 1.04x | 0.3387 | -0.204 |
| `ALL` | Pareto Recall | `A2-Profile_vs_A0` | 30 | 19/2/9 | — | 0.0046 | -0.591 |
| `ALL` | Pareto Recall | `A2-Profile_vs_A1` | 30 | 19/4/7 | 0.11x | 0.0012 | -0.727 |

