# Local Architecture Benchmark: `A0` / `A1` vs. `A2` on Pure Fixed-Station 9-Constraint BA-VRP (Late-Defuzz)

- **Scope:** Pure Fixed-Station BA-VRP (`y_bar_w` exogenous, **ZERO LRP** `y_w` or `f_w`).
- **Formulation:** All 9 constraint groups (`G1`–`G9`) + Bi-Objective `(Z_cost, Omega_defuzz)` + Late-Defuzzification (`right_alpha_cut`, `alpha = 0.80`).
- **Independent Audit:** `100%` of returned solutions across both tracks passed `validator.validate_pure_vrp_solution(..., defuzz_timing='late')` with zero cost/risk drift.

## Track 1 — Small-Scale Exact Comparison (`n = 12`, `7` instances, Exact Pool)

- **`A2-Profile-9C` Covers 100% of `A1-Wang2023` Pareto Front:** **`7/7`** (`+51` extra dense Pareto points recovered without $\delta$-jump, `0` MILPs)

| Method | Mean Norm HV | Mean Pareto Pts | Total Weakly Dom Pts | Mean Best Cost | Mean Min Omega_late | Mean MILP Calls | Mean Time (s) |
|:---|---:|---:|---:|---:|---:|---:|---:|
| `A0-Standard` | 0.4753 | 6.43 | 1 | 496.7 | 15.31 | 8.9 | 2.289 |
| `A0-Lex` | 0.4754 | 6.43 | 0 | 496.7 | 15.31 | 17.7 | 3.949 |
| `A1-Wang2023` | 0.4897 | 39.00 | 0 | 496.7 | 12.41 | 39.9 | 13.734 |
| `A2-Profile-9C` | 0.4897 | 46.29 | 0 | 496.7 | 12.40 | 0.0 | 3.564 |
| `A2-Beam-9C` | 0.4797 | 25.57 | 0 | 497.0 | 15.31 | 25.7 | 0.561 |

## Track 2 — Multi-Scale Local Scaling Comparison (`n = 25, 50`, `12` instances)

| Method | Mean Norm HV | Mean Pareto Pts | Weakly Dom Pts | Duplicate Hits | Mean Best Cost | Mean Min Omega_late | Mean MILP Calls | Mean Time (s) |
|:---|---:|---:|---:|---:|---:|---:|---:|---:|
| `Witness-Base` | 0.2641 | 1.75 | 0 | 1 | 1946.8 | 43.26 | 0.0 | 0.000 |
| `A0-Std-Pool` | 0.4924 | 6.75 | 1 | 0 | 1183.9 | 19.75 | 8.0 | 0.961 |
| `A1-Wang-Pool` | 0.3957 | 24.83 | 0 | 0 | 1183.9 | 38.62 | 24.8 | 3.171 |
| `A2-Beam-9C` | 0.5258 | 22.92 | 0 | 22 | 1161.1 | 17.19 | 25.0 | 3.431 |

### Paired Wilcoxon Tests (Track 2, `M = 12`)
- `A2-Beam-9C` vs `A0-Std-Pool` (Norm HV): stat=0.0, $p = 0.0004883$ | Best Cost: stat=0.0, $p = 0.01562$
- `A2-Beam-9C` vs `A1-Wang-Pool` (Norm HV): stat=0.0, $p = 0.0004883$ | Best Cost: stat=0.0, $p = 0.01562$
