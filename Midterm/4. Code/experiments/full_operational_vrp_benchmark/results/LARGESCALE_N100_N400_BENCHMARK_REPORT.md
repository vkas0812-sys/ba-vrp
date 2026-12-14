# Large-Scale Multi-Depot Pure BA-VRP Benchmark Report (`n = 100, 200, 300, 400`, 9C + Late-Defuzz)

- **Scope:** Strictly Pure Fixed-Station BA-VRP (`y_bar_w` exogenous, ZERO LRP `y_w` / `f_w`).
- **Independent Test Suite (`TestLarge30`):** `30` unseen instances (`8 n100 + 8 n200 + 8 n300 + 6 n400`) × `3` seeds (`42, 142, 242`) × `4` methods = **`360` runs**.
- **Equal Wall-Clock Budgets:** `n100=4.0s, n200=6.0s, n300=8.0s, n400=10.0s` (single-process sequential execution).
- **Independent Validation:** **`360/360` (`100%`)** of all returned Pareto solutions passed unmodified `validator.validate_pure_vrp_solution(..., defuzz_timing='late')`.

## 1. Overall Results (`M = 30` Unseen Test Instances, 3-Seed Mean ± Within-Instance Seed Std)

- **Friedman Omnibus (`df = 3`):** Norm HV $\chi^2 = 59.92$ ($p = 6.114e-13$), Best Cost $\chi^2 = 72.52$ ($p = 1.232e-15$), Min $\Omega_{\text{late}}$ $\chi^2 = 60.04$ ($p = 5.764e-13$).

| Method | Mean Norm HV (± seed std) | Best Cost (± seed std) | Min Omega_late | Pareto Pts | Outsourced Trips | MILP Calls | WDom | Time (s) |
|:---|---:|---:|---:|---:|---:|---:|---:|---:|
| `ALNS-Base-9C` | 0.2591 ± 0.0146 | 7663.3 ± 308.1 | 46.35 | 9.73 | 0.00 | 0.0 | 0 | 7.278 |
| `A2-Beam-9C` | 0.4646 ± 0.0104 | 6303.5 ± 302.1 | 20.22 | 8.92 | 0.00 | 9.3 | 0 | 6.741 |
| `Evo-HGS-LNS-9C` | 0.4634 ± 0.0029 | 6066.4 ± 81.3 | 20.13 | 22.09 | 0.00 | 0.0 | 0 | 6.846 |
| `Corridor-A2-LNS-9C` | 0.4666 ± 0.0085 | 7324.9 ± 140.0 | 19.21 | 22.39 | 0.00 | 90.1 | 0 | 6.763 |

## 2. Per-Cohort Breakdown (`n = 100, 200, 300, 400`)

### Cohort `n100` (`T_max = 4.0s`)

| Method | Mean Norm HV | Best Cost | Min Omega_late | Pareto Pts | Outsourced Trips | MILP Calls | Time (s) |
|:---|---:|---:|---:|---:|---:|---:|---:|
| `ALNS-Base-9C` | 0.2351 | 3199.6 | 39.43 | 11.46 | 0.00 | 0.0 | 4.080 |
| `A2-Beam-9C` | 0.3872 | 2712.4 | 19.69 | 14.83 | 0.00 | 15.1 | 3.672 |
| `Evo-HGS-LNS-9C` | 0.3738 | 2642.2 | 18.46 | 24.17 | 0.00 | 0.0 | 4.002 |
| `Corridor-A2-LNS-9C` | 0.3779 | 3144.8 | 17.33 | 21.21 | 0.00 | 54.9 | 3.960 |

### Cohort `n200` (`T_max = 6.0s`)

| Method | Mean Norm HV | Best Cost | Min Omega_late | Pareto Pts | Outsourced Trips | MILP Calls | Time (s) |
|:---|---:|---:|---:|---:|---:|---:|---:|
| `ALNS-Base-9C` | 0.2449 | 6596.4 | 48.03 | 9.54 | 0.00 | 0.0 | 6.337 |
| `A2-Beam-9C` | 0.4884 | 5209.5 | 19.48 | 8.75 | 0.00 | 9.0 | 6.000 |
| `Evo-HGS-LNS-9C` | 0.4740 | 5141.0 | 20.10 | 22.38 | 0.00 | 0.0 | 6.011 |
| `Corridor-A2-LNS-9C` | 0.4870 | 6220.3 | 18.80 | 21.29 | 0.00 | 83.5 | 5.967 |

### Cohort `n300` (`T_max = 8.0s`)

| Method | Mean Norm HV | Best Cost | Min Omega_late | Pareto Pts | Outsourced Trips | MILP Calls | Time (s) |
|:---|---:|---:|---:|---:|---:|---:|---:|
| `ALNS-Base-9C` | 0.2702 | 9505.8 | 49.23 | 9.42 | 0.00 | 0.0 | 8.535 |
| `A2-Beam-9C` | 0.4844 | 7804.3 | 20.83 | 5.33 | 0.00 | 6.1 | 8.038 |
| `Evo-HGS-LNS-9C` | 0.4919 | 7524.9 | 20.79 | 20.75 | 0.00 | 0.0 | 8.026 |
| `Corridor-A2-LNS-9C` | 0.4927 | 9112.0 | 19.88 | 22.58 | 0.00 | 107.7 | 7.960 |

### Cohort `n400` (`T_max = 10.0s`)

| Method | Mean Norm HV | Best Cost | Min Omega_late | Pareto Pts | Outsourced Trips | MILP Calls | Time (s) |
|:---|---:|---:|---:|---:|---:|---:|---:|
| `ALNS-Base-9C` | 0.2948 | 12580.7 | 49.50 | 8.11 | 0.00 | 0.0 | 11.121 |
| `A2-Beam-9C` | 0.5098 | 10549.4 | 21.10 | 6.06 | 0.00 | 6.3 | 10.093 |
| `Evo-HGS-LNS-9C` | 0.5309 | 9921.4 | 21.50 | 20.72 | 0.00 | 0.0 | 10.178 |
| `Corridor-A2-LNS-9C` | 0.5228 | 11988.6 | 21.40 | 25.17 | 0.00 | 122.3 | 9.966 |

## 3. Anytime Hypervolume Convergence (`25% -> 50% -> 75% -> 100%` of Equal Time Budget)

| Method | HV @ 25% | HV @ 50% | HV @ 75% | HV @ 100% |
|:---|---:|---:|---:|---:|
| `ALNS-Base-9C` | 0.2392 | 0.2488 | 0.2555 | 0.2590 |
| `A2-Beam-9C` | 0.2702 | 0.3555 | 0.4417 | 0.4637 |
| `Evo-HGS-LNS-9C` | 0.4467 | 0.4568 | 0.4612 | 0.4634 |
| `Corridor-A2-LNS-9C` | 0.4356 | 0.4515 | 0.4600 | 0.4666 |

## 4. Paired Wilcoxon Signed-Rank Tests with Holm-Bonferroni Correction (`M = 30`)

| Comparison | W/T/L (HV) | HV p (raw) | HV p (Holm) | Cost p (raw) | Cost p (Holm) |
|:---|:---:|---:|---:|---:|---:|
| `Evo-HGS-LNS-9C vs ALNS-Base-9C` | 30W/0T/0L | 1.863e-09 | 9.313e-09 | 1.863e-09 | 9.313e-09 |
| `Evo-HGS-LNS-9C vs A2-Beam-9C` | 10W/0T/20L | 2.710e-01 | 5.420e-01 | 3.085e-01 | 3.085e-01 |
| `Corridor-A2-LNS-9C vs ALNS-Base-9C` | 30W/0T/0L | 1.863e-09 | 9.313e-09 | 4.712e-07 | 1.414e-06 |
| `Corridor-A2-LNS-9C vs A2-Beam-9C` | 12W/0T/18L | 8.553e-01 | 8.553e-01 | 1.419e-06 | 2.839e-06 |
| `Evo-HGS-LNS-9C vs Corridor-A2-LNS-9C` | 6W/0T/24L | 9.932e-03 | 2.979e-02 | 1.863e-09 | 9.313e-09 |

## 5. Large-Scale Early-vs-Late Defuzzification Epistemic Audit (`alpha = 0.80`)

| Uncertainty Regime | Samples | Mean `Omega_late - Omega_early` | Min Gap | Max Gap |
|:---|---:|---:|---:|---:|
| `consensus_low_spread` | 40 | +0.0686 | -0.0497 | +0.4414 |
| `moderate_epistemic` | 44 | +0.1603 | -0.1650 | +0.8452 |
| `high_conflict_svns` | 36 | +0.2625 | -0.2238 | +1.3770 |
