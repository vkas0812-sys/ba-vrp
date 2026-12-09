# Equal-Time-Budget 10-Seed Solomon `n = 35, 55` Control Benchmark (Common Unified HV Box)

- **Hardware:** Apple M4 (16 GB RAM, macOS; matching Apple M-series `A2-Beam-VRP` provenance).
- **Normalization:** Common unified box `(c_min_union, c_ref_union)` across all 4 algorithms (zero lower/upper clamping; all Best-Cost Gaps $\ge 0.00\%$).
- **Budgets:** `n35 = 18.0 s`, `n55 = 28.5 s`; **Seeds:** `10` (`0..9`); **Total validated baseline runs:** `360/360`.
- **Friedman HV ($\chi^2 = 33.3000$):** $p = 2.78e-07$ (Iman–Davenport $F = 135.67$, $p = 1.24e-18$).

| Cohort | Algorithm | Seeds | Mean Norm. HV (± seed std) | Mean Pts | Best-Cost Gap (%) | Mean Min $\Omega$ | Median Time (s) |
| :---: | :--- | :---: | :---: | ---: | ---: | ---: | ---: |
| `n35` | `Wang2023-A4` | 10 | 0.8141 ± 0.0024 | 35.60 | 6.78% | 12.57 | 18.000 |
| `n35` | `Wang2023-A3` | 10 | 0.8245 ± 0.0017 | 34.40 | 4.14% | 12.67 | 18.000 |
| `n35` | `NSGA2-VRP` | 10 | 0.8318 ± 0.0067 | 47.87 | 4.81% | 11.06 | 18.001 |
| `n35` | `A2-Beam-VRP` | 1 | 0.8022 | 7.17 | 8.44% | 10.84 | 18.085 |
| `n55` | `Wang2023-A4` | 10 | 0.8074 ± 0.0024 | 34.35 | 7.15% | 13.66 | 28.500 |
| `n55` | `Wang2023-A3` | 10 | 0.8207 ± 0.0014 | 35.82 | 2.71% | 13.75 | 28.500 |
| `n55` | `NSGA2-VRP` | 10 | 0.8227 ± 0.0070 | 45.97 | 5.97% | 12.54 | 28.501 |
| `n55` | `A2-Beam-VRP` | 1 | 0.7996 | 6.50 | 10.99% | 10.94 | 28.450 |
| `ALL` | `Wang2023-A4` | 10 | 0.8108 ± 0.0024 | 34.98 | 6.96% | 13.12 | 23.336 |
| `ALL` | `Wang2023-A3` | 10 | 0.8226 ± 0.0016 | 35.11 | 3.43% | 13.21 | 23.275 |
| `ALL` | `NSGA2-VRP` | 10 | 0.8272 ± 0.0069 | 46.92 | 5.39% | 11.80 | 23.316 |
| `ALL` | `A2-Beam-VRP` | 1 | 0.8009 | 6.83 | 9.71% | 10.89 | 22.857 |

## Paired Wilcoxon Signed-Rank Tests with Holm–Bonferroni Adjustment (`ALL` 12 Instances)

| Metric | Comparison | W/T/L (`A2-Beam-VRP`) | $p_{\text{raw}}$ | $p_{\text{Holm}}$ | Rank-Biserial $r$ |
| :--- | :--- | :---: | ---: | ---: | ---: |
| Normalized Hypervolume | `A2-Beam-VRP_vs_Wang2023-A4` | 0/0/12 | 0.0005 | 0.0015 | +1.000 |
| Normalized Hypervolume | `A2-Beam-VRP_vs_Wang2023-A3` | 0/0/12 | 0.0005 | 0.0015 | +1.000 |
| Normalized Hypervolume | `A2-Beam-VRP_vs_NSGA2-VRP` | 0/0/12 | 0.0005 | 0.0015 | +1.000 |
| Best VRP Cost Gap (%) | `A2-Beam-VRP_vs_Wang2023-A4` | 1/0/11 | 0.0161 | 0.0161 | +0.769 |
| Best VRP Cost Gap (%) | `A2-Beam-VRP_vs_Wang2023-A3` | 1/0/11 | 0.0015 | 0.0029 | +0.949 |
| Best VRP Cost Gap (%) | `A2-Beam-VRP_vs_NSGA2-VRP` | 1/0/11 | 0.0010 | 0.0029 | +0.974 |
| Minimum Achievable Risk Omega | `A2-Beam-VRP_vs_Wang2023-A4` | 12/0/0 | 0.0005 | 0.0015 | -1.000 |
| Minimum Achievable Risk Omega | `A2-Beam-VRP_vs_Wang2023-A3` | 12/0/0 | 0.0005 | 0.0015 | -1.000 |
| Minimum Achievable Risk Omega | `A2-Beam-VRP_vs_NSGA2-VRP` | 9/0/3 | 0.0068 | 0.0068 | -0.846 |
