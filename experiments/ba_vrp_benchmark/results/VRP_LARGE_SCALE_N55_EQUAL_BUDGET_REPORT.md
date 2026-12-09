# Equal-Time-Budget 10-Seed Solomon `n = 35, 55` Control Benchmark

- **Budgets:** `n35 = 18.0 s`, `n55 = 28.5 s`; **Seeds:** `10` (`0..9`); **Total validated baseline runs:** `360/360`.
- **Friedman HV ($\chi^2 = 32.7000$):** $p = 3.73e-07$ (Iman–Davenport $F = 109.00$, $p = 3.37e-17$).

| Cohort | Algorithm | Seeds | Mean Norm. HV (± seed std) | Mean Pts | Best-Cost Gap (%) | Mean Min $\Omega$ | Median Time (s) |
| :---: | :--- | :---: | :---: | ---: | ---: | ---: | ---: |
| `n35` | `Wang2023-A4` | 10 | 0.8400 ± 0.0017 | 36.18 | -1.57% | 12.55 | 18.000 |
| `n35` | `Wang2023-A3` | 10 | 0.8454 ± 0.0010 | 34.13 | -3.94% | 12.67 | 18.000 |
| `n35` | `NSGA2-VRP` | 10 | 0.8543 ± 0.0044 | 48.28 | -3.36% | 11.03 | 18.000 |
| `n35` | `A2-Beam-VRP` | 1 | 0.8280 | 7.17 | 0.00% | 10.84 | 18.085 |
| `n55` | `Wang2023-A4` | 10 | 0.8401 ± 0.0013 | 35.13 | -3.63% | 13.62 | 28.500 |
| `n55` | `Wang2023-A3` | 10 | 0.8435 ± 0.0006 | 36.47 | -7.57% | 13.73 | 28.500 |
| `n55` | `NSGA2-VRP` | 10 | 0.8518 ± 0.0032 | 47.52 | -4.73% | 12.46 | 28.501 |
| `n55` | `A2-Beam-VRP` | 1 | 0.8361 | 6.50 | 0.00% | 10.94 | 28.450 |
| `ALL` | `Wang2023-A4` | 10 | 0.8401 ± 0.0015 | 35.66 | -2.60% | 13.09 | 23.250 |
| `ALL` | `Wang2023-A3` | 10 | 0.8444 ± 0.0008 | 35.30 | -5.76% | 13.20 | 23.251 |
| `ALL` | `NSGA2-VRP` | 10 | 0.8530 ± 0.0038 | 47.90 | -4.04% | 11.74 | 23.263 |
| `ALL` | `A2-Beam-VRP` | 1 | 0.8320 | 6.83 | 0.00% | 10.89 | 22.857 |

## Paired Wilcoxon Signed-Rank Tests with Holm–Bonferroni Adjustment (`ALL` 12 Instances)

| Metric | Comparison | W/T/L (`A2-Beam-VRP`) | $p_{\text{raw}}$ | $p_{\text{Holm}}$ | Rank-Biserial $r$ |
| :--- | :--- | :---: | ---: | ---: | ---: |
| Normalized Hypervolume | `A2-Beam-VRP_vs_Wang2023-A4` | 1/0/11 | 0.0010 | 0.0015 | +0.974 |
| Normalized Hypervolume | `A2-Beam-VRP_vs_Wang2023-A3` | 0/0/12 | 0.0005 | 0.0015 | +1.000 |
| Normalized Hypervolume | `A2-Beam-VRP_vs_NSGA2-VRP` | 0/0/12 | 0.0005 | 0.0015 | +1.000 |
| Best VRP Cost Gap (%) | `A2-Beam-VRP_vs_Wang2023-A4` | 1/0/11 | 0.0161 | 0.0161 | +0.769 |
| Best VRP Cost Gap (%) | `A2-Beam-VRP_vs_Wang2023-A3` | 1/0/11 | 0.0015 | 0.0029 | +0.949 |
| Best VRP Cost Gap (%) | `A2-Beam-VRP_vs_NSGA2-VRP` | 1/0/11 | 0.0010 | 0.0029 | +0.974 |
| Minimum Achievable Risk Omega | `A2-Beam-VRP_vs_Wang2023-A4` | 12/0/0 | 0.0005 | 0.0015 | -1.000 |
| Minimum Achievable Risk Omega | `A2-Beam-VRP_vs_Wang2023-A3` | 12/0/0 | 0.0005 | 0.0015 | -1.000 |
| Minimum Achievable Risk Omega | `A2-Beam-VRP_vs_NSGA2-VRP` | 9/0/3 | 0.0093 | 0.0093 | -0.821 |
