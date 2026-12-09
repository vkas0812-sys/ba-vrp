# Large-Scale Biosecurity-Aware Metaheuristic & Matheuristic Research Report (`BA-ALNS` & `BA-ALNS-SP`)

Generated automatically by `run_large_scale_research_suite.py` in `497.0 s` across `n = 12, 35, 55, 100, 150, 200` farms (`100%` of reported solutions independently certified by `independent_validator.py`).

## 1. Loop 1 Exit Gate — C++17 Exact-DP Wash-Station Evaluator Parity & Throughput

| Instance | Verified DP Paths | Max Validator Parity Error | Single-Core DP Throughput (routes/sec) | Gate Target (`>= 200k/s`) |
|---|---:|---:|---:|:---:|
| `ba_n12_s01` | 7 | `4.82e-11` | `1,882,341` | **PASS** |
| `sol_c1_n55` | 8 | `4.82e-11` | `538,164` | **PASS** |
| `ch4_c_n100` | 7 | `3.20e-09` | `2,237,533` | **PASS** |
| `ch4_rc_n200` | 6 | `3.20e-09` | `1,401,917` | **PASS** |

## 2. Exp L1-A — Exact Fuzzy Optimality-Gap Calibration (`ba_n12_s01..s10`, TFN `3-cut` & `Cr >= 0.90`, 5 Seeds)

| Algorithm | Feasible Targets | Exact `0.00%` Hits (Best Seed) | Mean Gap Across 5 Seeds (%) | Median Gap (%) | Best-Seed Mean Gap (%) | Max Gap (%) | Mean Sweep Time (s) |
|---|---:|---:|---:|---:|---:|---:|---:|
| `A2-ngBeam` | 55/58 | 16/55 | 0.937% | 0.412% | 0.937% | 4.218% | 0.694 |
| `BA-ALNS` | 58/58 | 39/58 | 1.356% | 0.996% | 0.391% | 4.815% | 0.023 |
| `BA-ALNS-SP` | 58/58 | 47/58 | 0.896% | 0.597% | 0.218% | 4.786% | 0.187 |

## 3. Exp L1-B — Head-to-Head Multi-Seed Solomon Benchmark (`n = 35` & `n = 55`, 12 Instances x 5 Seeds)

Omnibus Friedman test on Normalized Hypervolume across 6 methods: **$p = 2.685e-11$**.

| Cohort | Algorithm | Mean Norm. HV | Cross-Seed HV Std | Mean Best Cost | Mean Cost Gap (%) | Mean Min $\Omega$ | Mean Pareto Pts | Mean Time (s) |
|:---:|---|---:|---:|---:|---:|---:|---:|---:|
| `n35` | `Wang2023-A4` | 0.7296 | 0.0000 | 812.7 | 26.84% | 13.99 | 4.2 | 0.00 |
| `n35` | `Wang2023-A3` | 0.7744 | 0.0000 | 719.3 | 12.22% | 14.73 | 4.8 | 0.03 |
| `n35` | `NSGA2-VRP` | 0.7769 | 0.0085 | 742.5 | 16.07% | 13.02 | 19.7 | 0.13 |
| `n35` | `A2-Beam-VRP` | 0.7978 | 0.0000 | 707.2 | 10.38% | 10.84 | 7.2 | 18.83 |
| `n35` | `BA-ALNS` | 0.8226 | 0.0043 | 652.9 | 1.44% | 13.30 | 20.1 | 1.67 |
| `n35` | `BA-ALNS-SP` | 0.8246 | 0.0047 | 651.0 | 1.18% | 13.30 | 19.8 | 3.54 |
| `n55` | `Wang2023-A4` | 0.7468 | 0.0000 | 1057.0 | 27.08% | 14.66 | 4.2 | 0.00 |
| `n55` | `Wang2023-A3` | 0.7789 | 0.0000 | 974.3 | 16.63% | 14.90 | 4.2 | 0.07 |
| `n55` | `NSGA2-VRP` | 0.7743 | 0.0064 | 1011.4 | 21.27% | 13.78 | 19.8 | 0.23 |
| `n55` | `A2-Beam-VRP` | 0.7954 | 0.0000 | 971.8 | 16.38% | 10.94 | 6.5 | 27.08 |
| `n55` | `BA-ALNS` | 0.8264 | 0.0026 | 853.3 | 1.76% | 13.88 | 23.6 | 9.11 |
| `n55` | `BA-ALNS-SP` | 0.8276 | 0.0029 | 850.0 | 1.40% | 13.88 | 22.7 | 11.91 |
| `ALL` | `Wang2023-A4` | 0.7382 | 0.0000 | 934.8 | 26.96% | 14.32 | 4.2 | 0.00 |
| `ALL` | `Wang2023-A3` | 0.7767 | 0.0000 | 846.8 | 14.42% | 14.81 | 4.5 | 0.05 |
| `ALL` | `NSGA2-VRP` | 0.7756 | 0.0074 | 877.0 | 18.67% | 13.40 | 19.7 | 0.18 |
| `ALL` | `A2-Beam-VRP` | 0.7966 | 0.0000 | 839.5 | 13.38% | 10.89 | 6.8 | 22.96 |
| `ALL` | `BA-ALNS` | 0.8245 | 0.0035 | 753.1 | 1.60% | 13.59 | 21.9 | 5.39 |
| `ALL` | `BA-ALNS-SP` | 0.8261 | 0.0038 | 750.5 | 1.29% | 13.59 | 21.3 | 7.72 |

### Paired Wilcoxon Signed-Rank Tests on `ALL` 12 Solomon Instances (`BA-ALNS-SP` vs. Baselines)

| Comparison | HV W/T/L | $\Delta$HV Mean | HV Wilcoxon $p$ | HV $r_{\text{rb}}$ | Cost W/T/L (Lower Wins) | $\Delta$Cost Mean | Cost Wilcoxon $p$ | Cost $r_{\text{rb}}$ |
|---|:---:|---:|---:|---:|:---:|---:|---:|---:|
| `BA-ALNS-SP_vs_Wang2023-A3` | 12/0/0 | +0.0495 | 0.0005 | +1.000 | 12/0/0 | -96.3 | 0.0005 | -1.000 |
| `BA-ALNS-SP_vs_NSGA2-VRP` | 12/0/0 | +0.0505 | 0.0005 | +1.000 | 12/0/0 | -126.5 | 0.0005 | -1.000 |
| `BA-ALNS-SP_vs_A2-Beam-VRP` | 12/0/0 | +0.0295 | 0.0005 | +1.000 | 12/0/0 | -89.0 | 0.0005 | -1.000 |
| `BA-ALNS-SP_vs_BA-ALNS` | 12/0/0 | +0.0016 | 0.0005 | +1.000 | 11/1/0 | -2.6 | 0.0010 | -1.000 |

## 4. Exp L2-A — Industrial Full Chapter 4 `(G1)-(G9)` + In-Solver Fuzzy `3-Cut` (`n = 100, 150, 200`, 5 Seeds)

| Scale ($n$) | Algorithm | Feasible | Mean Norm. HV | HV Std | Mean Best Cost | Mean Cost ($\varepsilon=25$) | Feas ($\varepsilon=25$) | Mean Outsourced Trips | Mean Min $\Omega$ | Mean Time (s) |
|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 100 | `Constructive-Regret` | 3/3 | 0.5011 | 0.0000 | 3888.0 | 5399.5 | 2/3 | 0.00 | 34.75 | 0.21 |
| 100 | `A2-ngBeam-256` | 3/3 | 0.2643 | 0.0000 | 7916.3 | 6628.0 | 1/3 | 1.00 | 29.93 | 32.04 |
| 100 | `BA-ALNS` | 3/3 | 0.7218 | 0.0066 | 3390.1 | 4880.4 | 3/3 | 0.00 | 18.44 | 2.65 |
| 100 | `BA-ALNS-SP` | 3/3 | 0.7285 | 0.0071 | 3344.6 | 4790.3 | 3/3 | 0.00 | 18.44 | 17.09 |
| 150 | `Constructive-Regret` | 3/3 | 0.4705 | 0.0000 | 6605.0 | 9037.0 | 2/3 | 0.00 | 28.96 | 0.40 |
| 150 | `A2-ngBeam-256` | 2/3 | 0.0599 | 0.0000 | 10799.0 | — | 0/3 | 0.00 | 60.26 | 22.78 |
| 150 | `BA-ALNS` | 3/3 | 0.6522 | 0.0114 | 6000.1 | 8485.5 | 3/3 | 0.00 | 18.64 | 2.51 |
| 150 | `BA-ALNS-SP` | 3/3 | 0.6634 | 0.0126 | 5925.9 | 8387.7 | 3/3 | 0.00 | 18.64 | 13.42 |
| 200 | `Constructive-Regret` | 3/3 | 0.4970 | 0.0000 | 8291.3 | 12134.3 | 3/3 | 0.00 | 19.13 | 0.94 |
| 200 | `A2-ngBeam-256` | 0/3 | 0.0000 | 0.0000 | — | — | 0/3 | — | — | 19.72 |
| 200 | `BA-ALNS` | 3/3 | 0.6292 | 0.0126 | 7862.6 | 10886.0 | 3/3 | 0.00 | 18.89 | 3.04 |
| 200 | `BA-ALNS-SP` | 3/3 | 0.6385 | 0.0118 | 7790.0 | 10788.9 | 3/3 | 0.00 | 18.89 | 8.89 |

### Instance-by-Instance Industrial Full Ch.4 `(G1)-(G9)` Results (`n = 100, 150, 200`)

| Instance | $n$ | `Constructive` Cost | `A2-ngBeam-256` Cost (Time) | `BA-ALNS` Mean Cost / HV (Time) | `BA-ALNS-SP` Mean Cost / Cost@$\varepsilon=25$ / HV (Time) |
|---|---:|---:|---:|---:|---:|
| `ch4_c_n100` | 100 | 3691 | 6628 (29.8s) | 3302 / 0.6946 (2.60s) | **3225** / **4814** / **0.7038** (13.60s) |
| `ch4_r_n100` | 100 | 3520 | 7329 (28.7s) | 3076 / 0.6952 (2.66s) | **3060** / **4402** / **0.7026** (17.46s) |
| `ch4_rc_n100` | 100 | 4453 | 9792 (37.6s) | 3792 / 0.7758 (2.69s) | **3749** / **5155** / **0.7792** (20.20s) |
| `ch4_c_n150` | 150 | 6248 | 10476 (18.0s) | 5731 / 0.6347 (2.49s) | **5628** / **8067** / **0.6483** (13.70s) |
| `ch4_r_n150` | 150 | 5981 | 11122 (19.0s) | 5436 / 0.6779 (3.07s) | **5396** / **7673** / **0.6836** (11.90s) |
| `ch4_rc_n150` | 150 | 7586 | None (31.4s) | 6833 / 0.6439 (1.97s) | **6753** / **9423** / **0.6584** (14.67s) |
| `ch4_c_n200` | 200 | 8526 | None (19.1s) | 7836 / 0.6338 (2.87s) | **7744** / **10801** / **0.6470** (10.26s) |
| `ch4_r_n200` | 200 | 7525 | None (22.1s) | 7245 / 0.6224 (3.39s) | **7177** / **10191** / **0.6292** (7.26s) |
| `ch4_rc_n200` | 200 | 8823 | None (17.9s) | 8507 / 0.6315 (2.88s) | **8449** / **11375** / **0.6392** (9.14s) |

## 5. Exp L2-B — Scientific Component Ablation Study (6 Instances x 3 Seeds)

| Track | Variant | Mean Norm. HV | Mean Best Cost | Mean Cost ($\varepsilon=25$) | Feas ($\varepsilon=25$) | Mean Min $\Omega$ | Mean Time (s) |
|---|---|---:|---:|---:|:---:|---:|---:|
| `Solomon_n55_laya` | `Full_BA-ALNS-SP` | 0.8114 | 846.0 | 934.9 | 9/9 | 13.81 | 12.70 |
| `Solomon_n55_laya` | `no_SP_Recomb` | 0.8101 | 846.3 | 938.1 | 9/9 | 13.81 | 9.45 |
| `Solomon_n55_laya` | `no_PeakOmega_Destroy` | 0.8149 | 844.8 | 937.0 | 9/9 | 13.99 | 12.61 |
| `Solomon_n55_laya` | `no_Wash_DP` | 0.4859 | 1605.3 | 1626.9 | 9/9 | 14.33 | 5.47 |
| `FullCh4_n100_3cut` | `Full_BA-ALNS-SP` | 0.6644 | 3419.3 | 4900.6 | 9/9 | 18.62 | 12.27 |
| `FullCh4_n100_3cut` | `no_SP_Recomb` | 0.6622 | 3447.2 | 4900.6 | 9/9 | 18.62 | 2.43 |
| `FullCh4_n100_3cut` | `no_PeakOmega_Destroy` | 0.6743 | 3373.0 | 4776.1 | 9/9 | 18.90 | 10.69 |
| `FullCh4_n100_3cut` | `no_Wash_DP` | 0.5946 | 3675.6 | 5279.7 | 9/9 | 18.50 | 10.42 |

## 6. Exp L2-C — Large-Scale `n = 100` Deep Monte Carlo Stress-Test ($N_{\text{MC}} = 50{,}000 \times 8$ Regimes at $\varepsilon = 25$)

### 6.1 Pooled Across `ch4_{c,r,rc}_n100` and All 8 Stress Regimes (`4,800,000` Network Trajectories)

| Policy (`n=100`, $\varepsilon=25$) | Mean Cost | Mean $\Omega_{\text{ana}}$ | MC Mean | MC P95 | MC P99 | CVaR95 | CVaR99 | $P(\Omega>25)$% | $P(\Omega>50)$% |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `M0_CostOnly` | 2789.0 | 85.00 | 87.36 | 89.16 | 89.63 | 89.41 | 89.82 | 100.00% | 100.00% |
| `PreDefuzz_a080` | 4326.7 | 24.79 | 34.61 | 44.19 | 47.46 | 46.19 | 48.78 | 87.93% | 11.12% |
| `InSolver_3cut` | 4858.0 | 24.84 | 27.51 | 37.17 | 40.87 | 39.39 | 42.40 | 44.07% | 5.49% |
| `InSolver_cr090` | 5141.7 | 24.90 | 25.72 | 34.76 | 38.16 | 36.79 | 39.57 | 33.69% | 4.66% |

### 6.2 Per-Regime Breakdown on `n = 100` Full Ch.4 (`PreDefuzz_a080` vs. `InSolver_3cut` vs. `InSolver_cr090`)

| Regime | Policy | Mean Cost | MC P95 | CVaR95 | CVaR99 | $P(\Omega>25)$% | $P(\Omega>50)$% |
|---|---|---:|---:|---:|---:|---:|---:|
| `R1_Endemic_Triangular` | `PreDefuzz_a080` | 4326.7 | 30.77 | 31.78 | 33.29 | 92.15% | 0.00% |
| `R1_Endemic_Triangular` | `InSolver_3cut` | 4858.0 | 23.93 | 24.77 | 25.90 | 1.51% | 0.00% |
| `R1_Endemic_Triangular` | `InSolver_cr090` | 5141.7 | 22.14 | 22.87 | 23.80 | 0.02% | 0.00% |
| `R2_Epidemic_Wave_RightSkew` | `PreDefuzz_a080` | 4326.7 | 34.57 | 35.27 | 36.25 | 100.00% | 0.00% |
| `R2_Epidemic_Wave_RightSkew` | `InSolver_3cut` | 4858.0 | 26.35 | 26.86 | 27.53 | 23.07% | 0.00% |
| `R2_Epidemic_Wave_RightSkew` | `InSolver_cr090` | 5141.7 | 24.27 | 24.68 | 25.21 | 0.91% | 0.00% |
| `R3_Spatial_Zone_Cluster_r075` | `PreDefuzz_a080` | 4326.7 | 34.51 | 35.83 | 37.43 | 63.31% | 0.00% |
| `R3_Spatial_Zone_Cluster_r075` | `InSolver_3cut` | 4858.0 | 25.60 | 26.60 | 27.87 | 7.52% | 0.00% |
| `R3_Spatial_Zone_Cluster_r075` | `InSolver_cr090` | 5141.7 | 23.25 | 24.14 | 25.29 | 0.69% | 0.00% |
| `R4_Wet_Cold_Monsoon_Decay` | `PreDefuzz_a080` | 4326.7 | 36.67 | 37.72 | 39.20 | 100.00% | 0.00% |
| `R4_Wet_Cold_Monsoon_Decay` | `InSolver_3cut` | 4858.0 | 32.48 | 33.97 | 36.05 | 76.84% | 0.00% |
| `R4_Wet_Cold_Monsoon_Decay` | `InSolver_cr090` | 5141.7 | 29.17 | 30.12 | 31.53 | 50.08% | 0.00% |
| `R5_CD_Wash_Failure_Mixture` | `PreDefuzz_a080` | 4326.7 | 56.19 | 58.85 | 61.68 | 96.76% | 15.51% |
| `R5_CD_Wash_Failure_Mixture` | `InSolver_3cut` | 4858.0 | 56.55 | 59.74 | 63.40 | 57.18% | 14.12% |
| `R5_CD_Wash_Failure_Mixture` | `InSolver_cr090` | 5141.7 | 53.62 | 56.37 | 59.50 | 60.51% | 11.01% |
| `R6_Silent_Subclinical_Misclass` | `PreDefuzz_a080` | 4326.7 | 58.30 | 61.94 | 66.93 | 99.98% | 18.64% |
| `R6_Silent_Subclinical_Misclass` | `InSolver_3cut` | 4858.0 | 44.42 | 50.41 | 59.37 | 84.45% | 2.09% |
| `R6_Silent_Subclinical_Misclass` | `InSolver_cr090` | 5141.7 | 40.84 | 46.75 | 56.09 | 64.76% | 1.25% |
| `R7_Correlated_Systemic_r065` | `PreDefuzz_a080` | 4326.7 | 33.57 | 35.10 | 37.00 | 51.37% | 0.00% |
| `R7_Correlated_Systemic_r065` | `InSolver_3cut` | 4858.0 | 25.44 | 26.53 | 27.88 | 6.58% | 0.00% |
| `R7_Correlated_Systemic_r065` | `InSolver_cr090` | 5141.7 | 23.34 | 24.30 | 25.43 | 0.88% | 0.00% |
| `R8_Compound_Crisis` | `PreDefuzz_a080` | 4326.7 | 68.96 | 73.04 | 78.44 | 99.86% | 54.81% |
| `R8_Compound_Crisis` | `InSolver_3cut` | 4858.0 | 62.55 | 66.27 | 71.21 | 95.41% | 27.70% |
| `R8_Compound_Crisis` | `InSolver_cr090` | 5141.7 | 61.48 | 65.11 | 69.73 | 91.64% | 25.03% |
