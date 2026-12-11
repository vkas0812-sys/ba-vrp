# Multi-Size Fixed-Station BA-VRP Scaling Benchmark Report (`n = 12, 16, 20`; `M = 55` Instances)

Paper 1 & Master's Thesis (`vkas0812-sys/ba-vrp`). Every Pareto solution is independently validated by `validate_general_bavrp_solution`.

| Cohort | Algorithm | Complete | Verified | Median Time (s) | IQR (s) | SGM Time (s) | Mean Pareto Pts | Mean Recall | Timeouts |
| :---: | :--- | :---: | :---: | ---: | :---: | ---: | ---: | ---: | ---: |
| `n12` | `A0` | 0/18 | 18/18 | 16.004 | [16.004, 16.004] | 15.999 | 3.22 | 2.4% | 153 |
| `n12` | `A1` | 0/18 | 18/18 | 15.044 | [13.541, 16.003] | 14.461 | 5.83 | 3.8% | 182 |
| `n12` | `A2-Profile` | 18/18 | 18/18 | 0.046 | [0.042, 0.049] | 0.046 | 10.72 | 100.0% | 0 |
| `n16` | `A0` | 0/17 | 17/17 | 16.004 | [15.027, 16.006] | 15.304 | 2.71 | 0.0% | 123 |
| `n16` | `A1` | 2/17 | 17/17 | 9.058 | [4.522, 15.073] | 7.878 | 2.88 | 0.0% | 101 |
| `n16` | `A2-Profile` | 17/17 | 17/17 | 3.465 | [3.344, 3.971] | 3.628 | 13.35 | 100.0% | 0 |
| `n20` | `A0` | 5/20 | 20/20 | 11.412 | [9.799, 12.722] | 11.308 | 1.20 | 85.0% | 58 |
| `n20` | `A1` | 14/20 | 20/20 | 1.510 | [1.508, 3.020] | 2.127 | 0.35 | 30.0% | 12 |
| `n20` | `A2-Profile` | 0/20 | 20/20 | 16.038 | [16.028, 16.045] | 16.037 | 0.00 | 15.0% | 20 |
| `ALL` | `A0` | 5/55 | 55/55 | 15.904 | [12.383, 16.004] | 13.922 | 2.33 | 31.7% | 334 |
| `ALL` | `A1` | 16/55 | 55/55 | 9.058 | [1.516, 15.044] | 6.284 | 2.93 | 12.2% | 295 |
| `ALL` | `A2-Profile` | 35/55 | 55/55 | 3.670 | [0.050, 16.029] | 3.569 | 7.64 | 69.1% | 20 |

## Paired Nonparametric Statistical Tests (Wilcoxon Signed-Rank + Friedman/Holm)

| Cohort | Metric | Pairwise Comparison | Paired N | W / T / L (`A2-Profile`) | Median Ratio | Wilcoxon $p$ | Rank-Biserial $r$ |
| :---: | :--- | :--- | :---: | :---: | ---: | ---: | ---: |
| `n12` | Runtime (Capped) | `A2-Profile_vs_A0` | 18 | 18/0/0 | 350.95x | 7.63e-06 | -1.000 |
| `n12` | Runtime (Capped) | `A2-Profile_vs_A1` | 18 | 18/0/0 | 328.14x | 7.63e-06 | -1.000 |
| `n12` | Pareto Recall | `A2-Profile_vs_A0` | 18 | 18/0/0 | 0.12x | 8.05e-05 | -1.000 |
| `n12` | Pareto Recall | `A2-Profile_vs_A1` | 18 | 18/0/0 | 0.12x | 9.78e-05 | -1.000 |
| `n16` | Runtime (Capped) | `A2-Profile_vs_A0` | 17 | 17/0/0 | 4.17x | 1.53e-05 | -1.000 |
| `n16` | Runtime (Capped) | `A2-Profile_vs_A1` | 17 | 13/0/4 | 2.62x | 0.0017 | -0.817 |
| `n16` | Pareto Recall | `A2-Profile_vs_A0` | 17 | 17/0/0 | — | 3.74e-05 | -1.000 |
| `n16` | Pareto Recall | `A2-Profile_vs_A1` | 17 | 17/0/0 | — | 3.74e-05 | -1.000 |
| `n20` | Runtime (Capped) | `A2-Profile_vs_A0` | 20 | 0/0/20 | 0.71x | 1.91e-06 | +1.000 |
| `n20` | Runtime (Capped) | `A2-Profile_vs_A1` | 20 | 0/0/20 | 0.09x | 1.91e-06 | +1.000 |
| `n20` | Pareto Recall | `A2-Profile_vs_A0` | 20 | 0/6/14 | 1.00x | 0.0002 | +1.000 |
| `n20` | Pareto Recall | `A2-Profile_vs_A1` | 20 | 0/17/3 | 1.00x | 0.0833 | +1.000 |
| `ALL` | Runtime (Capped) | `A2-Profile_vs_A0` | 55 | 35/0/20 | 4.14x | 2.71e-06 | -0.727 |
| `ALL` | Runtime (Capped) | `A2-Profile_vs_A1` | 55 | 31/0/24 | 2.50x | 0.3524 | -0.144 |
| `ALL` | Pareto Recall | `A2-Profile_vs_A0` | 55 | 35/6/14 | 0.12x | 0.0074 | -0.383 |
| `ALL` | Pareto Recall | `A2-Profile_vs_A1` | 55 | 35/17/3 | 0.17x | 4.50e-07 | -0.822 |
