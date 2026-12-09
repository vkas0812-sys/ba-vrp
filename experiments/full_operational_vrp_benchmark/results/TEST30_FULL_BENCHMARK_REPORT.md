# Independent 30-Instance Test Benchmark (`n12=10, n25=9, n50=11`): Pure VRP + 9 Constraints + Late-Defuzz

- **Evaluated Methods (6):** Standard $\varepsilon$-constraint (`A0-Std-Pool`, `A1-Wang-Pool`), Metaheuristics (`ALNS-Base-9C`, `ALNS-Evolved-9C` trained zero-leakage on `15 train / 10 val`), Matheuristic (`A2-Beam-9C`), and Hybrid Synergy (`A2-Beam+ALNS`).
- **Independent Validation:** `100%` of returned Pareto solutions across all `30 × 6` solver runs passed `validator.validate_pure_vrp_solution(..., defuzz_timing='late')`.

## Overall Test Results (`M = 30` Unseen Instances)

- **Friedman Omnibus (`df = 5`):** Norm HV $\chi^2 = 116.95$ ($p = 1.391e-23$), Best Cost $\chi^2 = 136.59$ ($p = 9.482e-28$), Min $\Omega_{\text{late}}$ $\chi^2 = 103.36$ ($p = 1.033e-20$).

| Method | Mean Norm HV | Mean Pareto Pts | Weakly Dom | Dup Hits | Mean Best Cost | Mean Min Omega_late | Mean MILPs | Mean Time (s) |
|:---|---:|---:|---:|---:|---:|---:|---:|---:|
| `A0-Std-Pool` | 0.3971 | 6.33 | 6 | 0 | 1023.3 | 19.60 | 8.0 | 0.820 |
| `A1-Wang-Pool` | 0.3520 | 21.70 | 0 | 0 | 1023.3 | 32.86 | 21.7 | 2.725 |
| `ALNS-Base-9C` | 0.3652 | 11.10 | 4380 | 2015 | 1186.6 | 20.79 | 0.0 | 0.858 |
| `ALNS-Evolved-9C` | 0.3675 | 11.23 | 4331 | 2060 | 1197.2 | 20.11 | 0.0 | 0.828 |
| `A2-Beam-9C` | 0.4259 | 19.20 | 0 | 136 | 1015.2 | 16.81 | 24.0 | 2.792 |
| `A2-Beam+ALNS` | 0.4323 | 19.80 | 0 | 113 | 1009.8 | 15.04 | 24.1 | 6.688 |

## Cohort `n12` (`M = 10`)

| Method | Mean Norm HV | Mean Pareto Pts | Mean Best Cost | Mean Min Omega_late | Mean Time (s) |
|:---|---:|---:|---:|---:|---:|
| `A0-Std-Pool` | 0.4004 | 5.40 | 557.3 | 19.37 | 0.111 |
| `A1-Wang-Pool` | 0.4101 | 15.10 | 557.3 | 17.95 | 0.187 |
| `ALNS-Base-9C` | 0.3899 | 9.30 | 597.5 | 18.45 | 0.104 |
| `ALNS-Evolved-9C` | 0.3840 | 8.10 | 615.7 | 18.73 | 0.104 |
| `A2-Beam-9C` | 0.4214 | 12.60 | 555.2 | 15.82 | 0.465 |
| `A2-Beam+ALNS` | 0.4251 | 13.20 | 555.2 | 14.83 | 0.642 |

## Cohort `n25` (`M = 9`)

| Method | Mean Norm HV | Mean Pareto Pts | Mean Best Cost | Mean Min Omega_late | Mean Time (s) |
|:---|---:|---:|---:|---:|---:|
| `A0-Std-Pool` | 0.3883 | 6.44 | 968.9 | 19.52 | 0.463 |
| `A1-Wang-Pool` | 0.3539 | 25.00 | 968.9 | 30.62 | 1.362 |
| `ALNS-Base-9C` | 0.3649 | 10.44 | 1103.9 | 19.15 | 0.485 |
| `ALNS-Evolved-9C` | 0.3623 | 13.11 | 1101.8 | 20.46 | 0.500 |
| `A2-Beam-9C` | 0.4208 | 20.33 | 963.0 | 17.25 | 2.024 |
| `A2-Beam+ALNS` | 0.4299 | 21.56 | 959.0 | 14.61 | 3.698 |

## Cohort `n50` (`M = 11`)

| Method | Mean Norm HV | Mean Pareto Pts | Mean Best Cost | Mean Min Omega_late | Mean Time (s) |
|:---|---:|---:|---:|---:|---:|
| `A0-Std-Pool` | 0.4012 | 7.09 | 1491.4 | 19.88 | 1.756 |
| `A1-Wang-Pool` | 0.2977 | 25.00 | 1491.4 | 48.24 | 6.146 |
| `ALNS-Base-9C` | 0.3430 | 13.27 | 1789.9 | 24.26 | 1.850 |
| `ALNS-Evolved-9C` | 0.3568 | 12.55 | 1804.0 | 21.08 | 1.754 |
| `A2-Beam-9C` | 0.4341 | 24.27 | 1476.0 | 17.34 | 5.537 |
| `A2-Beam+ALNS` | 0.4409 | 24.36 | 1464.7 | 15.57 | 14.630 |

## Paired Wilcoxon Signed-Rank Tests with Holm-Bonferroni Correction (`M = 30`)

| Comparison | W/T/L (HV) | HV p (raw) | HV p (Holm) | Cost p (raw) | Cost p (Holm) |
|:---|:---:|---:|---:|---:|---:|
| `A2-Beam+ALNS vs A0-Std-Pool` | 30W/0T/0L | 1.863e-09 | 1.49e-08 | 3.977e-05 | 0.0001989 |
| `A2-Beam+ALNS vs A1-Wang-Pool` | 30W/0T/0L | 1.863e-09 | 1.49e-08 | 3.977e-05 | 0.0001989 |
| `A2-Beam+ALNS vs ALNS-Base-9C` | 30W/0T/0L | 1.863e-09 | 1.49e-08 | 1.732e-06 | 1.213e-05 |
| `A2-Beam+ALNS vs ALNS-Evolved-9C` | 30W/0T/0L | 1.863e-09 | 1.49e-08 | 1.733e-06 | 1.213e-05 |
| `A2-Beam+ALNS vs A2-Beam-9C` | 27W/1T/2L | 8.848e-06 | 1.77e-05 | 0.0002885 | 0.000577 |
| `A2-Beam-9C vs A0-Std-Pool` | 30W/0T/0L | 1.863e-09 | 1.49e-08 | 8.77e-05 | 0.0002631 |
| `A2-Beam-9C vs ALNS-Evolved-9C` | 30W/0T/0L | 1.863e-09 | 1.49e-08 | 1.863e-09 | 1.49e-08 |
| `ALNS-Evolved-9C vs ALNS-Base-9C` | 16W/1T/13L | 0.9397 | 0.9397 | 0.2748 | 0.2748 |
