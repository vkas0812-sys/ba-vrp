# Large-Scale Fixed-Station Solomon BA-VRP Benchmark up to `n = 55` Farms

Paper 1 & Master's Thesis (`vkas0812-sys/ba-vrp`). Mirrors Section 6 of **Wang et al. (2023)** (*Expert Systems with Applications* 234, 121035) strictly under **Fixed-Station Contamination-Memory Routing (`laya`, $y_w = \bar{y}$, $f_w = 0$)**. Every reported solution across all methods is independently validated by `validate_general_bavrp_solution`.

## Part A — Optimality-Gap Calibration Against Proven `0.00%` Exact `A2-Profile` (`n = 12`, 20 Targets)

| Algorithm | Feasible | Exact `0.00%` Hits | Mean Opt Gap (%) | Median Opt Gap (%) | Max Opt Gap (%) | Mean Sweep Time (s) |
| :--- | :---: | :---: | ---: | ---: | ---: | ---: |
| `Wang2023-A4` | 20/20 | 0/20 | 17.49% | 18.31% | 31.58% | 0.000 |
| `Wang2023-A3` | 20/20 | 0/20 | 7.97% | 6.86% | 17.19% | 0.004 |
| `NSGA2-VRP` | 20/20 | 0/20 | 5.07% | 4.04% | 12.90% | 0.206 |
| `A2-Beam-VRP` | 20/20 | 17/20 | 0.28% | 0.00% | 3.07% | 0.236 |

## Part B — Large-Scale Fixed-Station Solomon BA-VRP Pareto Benchmark (`n = 35` & `n = 55` Farms)

| Cohort | Algorithm | Verified | Mean Norm. HV | Mean Pareto Pts | Ref. Union Share | Mean Best-Cost Gap | Mean Min $\Omega$ | Median Time (s) |
| :---: | :--- | :---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `n35` | `Wang2023-A4` | 6/6 | 0.7499 | 4.17 | 4.6% | 14.84% | 13.99 | 0.007 |
| `n35` | `Wang2023-A3` | 6/6 | 0.8047 | 4.83 | 14.4% | 1.73% | 14.73 | 0.095 |
| `n35` | `NSGA2-VRP` | 6/6 | 0.8133 | 18.67 | 64.6% | 4.35% | 12.85 | 0.422 |
| `n35` | `A2-Beam-VRP` | 6/6 | 0.8280 | 7.17 | 35.2% | 0.00% | 10.84 | 18.085 |
| `n55` | `Wang2023-A4` | 6/6 | 0.7846 | 4.17 | 1.1% | 9.16% | 14.66 | 0.013 |
| `n55` | `Wang2023-A3` | 6/6 | 0.8210 | 4.17 | 14.9% | 0.22% | 14.90 | 0.229 |
| `n55` | `NSGA2-VRP` | 6/6 | 0.8182 | 20.67 | 69.3% | 3.15% | 13.80 | 0.816 |
| `n55` | `A2-Beam-VRP` | 6/6 | 0.8361 | 6.50 | 30.5% | 0.00% | 10.94 | 28.450 |
| `ALL` | `Wang2023-A4` | 12/12 | 0.7673 | 4.17 | 2.8% | 12.00% | 14.32 | 0.007 |
| `ALL` | `Wang2023-A3` | 12/12 | 0.8128 | 4.50 | 14.6% | 0.98% | 14.81 | 0.151 |
| `ALL` | `NSGA2-VRP` | 12/12 | 0.8157 | 19.67 | 67.0% | 3.75% | 13.33 | 0.596 |
| `ALL` | `A2-Beam-VRP` | 12/12 | 0.8320 | 6.83 | 32.9% | 0.00% | 10.89 | 22.857 |

### Paired Wilcoxon Signed-Rank Tests (`ALL` 12 Large Instances; Friedman HV $p = 7.35e-07$)

| Metric | Pairwise Comparison | Paired N | W / T / L (`A2-Beam-VRP`) | Wilcoxon $p$ | Rank-Biserial $r$ |
| :--- | :--- | :---: | :---: | ---: | ---: |
| Normalized Hypervolume | `A2-Beam-VRP_vs_Wang2023-A4` | 12 | 12/0/0 | 0.0005 | -1.000 |
| Normalized Hypervolume | `A2-Beam-VRP_vs_Wang2023-A3` | 12 | 12/0/0 | 0.0005 | -1.000 |
| Normalized Hypervolume | `A2-Beam-VRP_vs_NSGA2-VRP` | 12 | 11/0/1 | 0.0010 | -0.974 |
| Best VRP Cost Gap (%) | `A2-Beam-VRP_vs_Wang2023-A4` | 12 | 12/0/0 | 0.0005 | -1.000 |
| Best VRP Cost Gap (%) | `A2-Beam-VRP_vs_Wang2023-A3` | 12 | 5/7/0 | 0.0625 | -1.000 |
| Best VRP Cost Gap (%) | `A2-Beam-VRP_vs_NSGA2-VRP` | 12 | 11/1/0 | 0.0010 | -1.000 |
| Minimum Achievable Risk Omega | `A2-Beam-VRP_vs_Wang2023-A4` | 12 | 12/0/0 | 0.0005 | -1.000 |
| Minimum Achievable Risk Omega | `A2-Beam-VRP_vs_Wang2023-A3` | 12 | 12/0/0 | 0.0005 | -1.000 |
| Minimum Achievable Risk Omega | `A2-Beam-VRP_vs_NSGA2-VRP` | 12 | 12/0/0 | 0.0005 | -1.000 |

### Instance-by-Instance Summary (`n = 35` & `n = 55`)

| Instance | $n$ | Active C&D | `Wang2023-A4` HV / Cost | `Wang2023-A3` HV / Cost | `NSGA2-VRP` HV / Cost | `A2-Beam-VRP` HV / Cost (Time) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| `sol_c1_n35` | 35 | 4 | 0.711 / 714 | 0.791 / 577 | 0.794 / 605 | **0.814** / **577** (15.69s) |
| `sol_c1_n55` | 55 | 6 | 0.791 / 970 | 0.819 / 926 | 0.822 / 946 | **0.832** / **926** (18.50s) |
| `sol_c2_n35` | 35 | 4 | 0.778 / 654 | 0.786 / 654 | 0.789 / 685 | **0.806** / **613** (21.53s) |
| `sol_c2_n55` | 55 | 6 | 0.754 / 1003 | 0.812 / 872 | 0.817 / 876 | **0.825** / **872** (24.19s) |
| `sol_r1_n35` | 35 | 4 | 0.764 / 726 | 0.824 / 647 | 0.831 / 647 | **0.842** / **647** (26.60s) |
| `sol_r1_n55` | 55 | 6 | 0.769 / 1027 | 0.820 / 890 | 0.801 / 951 | **0.834** / **890** (30.11s) |
| `sol_r2_n35` | 35 | 4 | 0.763 / 733 | 0.821 / 646 | 0.815 / 673 | **0.836** / **646** (20.48s) |
| `sol_r2_n55` | 55 | 6 | 0.792 / 1027 | 0.831 / 923 | 0.816 / 969 | **0.846** / **923** (26.79s) |
| `sol_rc1_n35` | 35 | 4 | 0.730 / 1021 | 0.793 / 885 | 0.830 / 877 | **0.827** / **862** (14.75s) |
| `sol_rc1_n55` | 55 | 6 | 0.808 / 1142 | 0.823 / 1106 | 0.821 / 1140 | **0.842** / **1104** (31.63s) |
| `sol_rc2_n35` | 35 | 4 | 0.753 / 1028 | 0.813 / 907 | 0.821 / 930 | **0.843** / **898** (13.96s) |
| `sol_rc2_n55` | 55 | 6 | 0.795 / 1173 | 0.821 / 1129 | 0.831 / 1129 | **0.838** / **1116** (31.28s) |
