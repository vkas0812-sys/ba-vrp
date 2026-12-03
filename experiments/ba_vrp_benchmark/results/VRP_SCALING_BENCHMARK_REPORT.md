# Multi-Size Fixed-Station BA-VRP Scaling Benchmark Report (`n = 12, 16, 20`; `M = 55` Instances)

Paper 1 & Master's Thesis (`vkas0812-sys/ba-vrp`). Every Pareto solution is independently validated by `validate_general_bavrp_solution`.

| Cohort | Algorithm | Complete | Verified | Median Time (s) | IQR (s) | SGM Time (s) | Mean Pareto Pts | Mean Recall | Timeouts |
| :---: | :--- | :---: | :---: | ---: | :---: | ---: | ---: | ---: | ---: |
| `n12` | `A0` | 0/18 | 18/18 | 16.014 | [16.008, 16.021] | 16.016 | 3.06 | 1.4% | 191 |
| `n12` | `A1` | 0/18 | 18/18 | 15.270 | [13.613, 16.011] | 13.485 | 5.00 | 1.5% | 172 |
| `n12` | `A2-Profile` | 18/18 | 18/18 | 0.128 | [0.069, 0.170] | 0.123 | 10.72 | 100.0% | 0 |
| `n16` | `A0` | 0/17 | 17/17 | 16.010 | [15.676, 16.018] | 15.828 | 2.82 | 1.7% | 163 |
| `n16` | `A1` | 0/17 | 17/17 | 15.291 | [9.109, 16.021] | 10.808 | 4.06 | 4.2% | 137 |
| `n16` | `A2-Profile` | 16/17 | 17/17 | 8.497 | [6.107, 12.931] | 8.925 | 12.71 | 94.1% | 1 |
| `n20` | `A0` | 0/20 | 20/20 | 15.520 | [13.804, 16.013] | 14.590 | 2.00 | 60.3% | 116 |
| `n20` | `A1` | 3/20 | 20/20 | 6.086 | [3.058, 12.577] | 6.085 | 2.10 | 39.7% | 92 |
| `n20` | `A2-Profile` | 0/20 | 20/20 | 16.056 | [16.051, 16.069] | 16.063 | 0.00 | 0.0% | 20 |
| `ALL` | `A0` | 0/55 | 55/55 | 16.011 | [15.536, 16.018] | 15.426 | 2.60 | 22.9% | 470 |
| `ALL` | `A1` | 3/55 | 55/55 | 13.691 | [6.075, 16.011] | 9.485 | 3.65 | 16.2% | 401 |
| `ALL` | `A2-Profile` | 34/55 | 55/55 | 8.685 | [0.172, 16.051] | 4.924 | 7.44 | 61.8% | 21 |

## Paired Nonparametric Statistical Tests (Wilcoxon Signed-Rank + Friedman/Holm)

| Cohort | Metric | Pairwise Comparison | Paired N | W / T / L (`A2-Profile`) | Median Ratio | Wilcoxon $p$ | Rank-Biserial $r$ |
| :---: | :--- | :--- | :---: | :---: | ---: | ---: | ---: |
| `n12` | Runtime (Capped) | `A2-Profile_vs_A0` | 18 | 18/0/0 | 125.32x | 7.63e-06 | -1.000 |
| `n12` | Runtime (Capped) | `A2-Profile_vs_A1` | 18 | 18/0/0 | 125.29x | 7.63e-06 | -1.000 |
| `n12` | Pareto Recall | `A2-Profile_vs_A0` | 18 | 18/0/0 | 0.08x | 6.36e-05 | -1.000 |
| `n12` | Pareto Recall | `A2-Profile_vs_A1` | 18 | 18/0/0 | 0.14x | 4.79e-05 | -1.000 |
| `n16` | Runtime (Capped) | `A2-Profile_vs_A0` | 17 | 16/0/1 | 1.84x | 3.05e-05 | -0.987 |
| `n16` | Runtime (Capped) | `A2-Profile_vs_A1` | 17 | 12/0/5 | 1.30x | 0.0638 | -0.516 |
| `n16` | Pareto Recall | `A2-Profile_vs_A0` | 17 | 16/0/1 | — | 7.12e-05 | -0.987 |
| `n16` | Pareto Recall | `A2-Profile_vs_A1` | 17 | 16/0/1 | — | 7.12e-05 | -0.987 |
| `n20` | Runtime (Capped) | `A2-Profile_vs_A0` | 20 | 0/0/20 | 0.97x | 1.91e-06 | +1.000 |
| `n20` | Runtime (Capped) | `A2-Profile_vs_A1` | 20 | 0/0/20 | 0.38x | 1.91e-06 | +1.000 |
| `n20` | Pareto Recall | `A2-Profile_vs_A0` | 20 | 0/2/18 | — | 9.14e-05 | +1.000 |
| `n20` | Pareto Recall | `A2-Profile_vs_A1` | 20 | 0/9/11 | — | 0.0012 | +1.000 |
| `ALL` | Runtime (Capped) | `A2-Profile_vs_A0` | 55 | 34/0/21 | 1.76x | 1.86e-05 | -0.664 |
| `ALL` | Runtime (Capped) | `A2-Profile_vs_A1` | 55 | 30/0/25 | 1.07x | 0.0653 | -0.286 |
| `ALL` | Pareto Recall | `A2-Profile_vs_A0` | 55 | 34/2/19 | 0.08x | 0.0010 | -0.502 |
| `ALL` | Pareto Recall | `A2-Profile_vs_A1` | 55 | 34/9/12 | 0.14x | 5.66e-06 | -0.787 |
