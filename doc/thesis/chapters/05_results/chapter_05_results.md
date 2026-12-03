# Chapter 5 Computational Experiments, Multi-Scale Benchmarks, and Sensitivity Analysis

This chapter evaluates the proposed **Fixed-Station Biosecurity-Aware Vehicle Routing Problem (`BA-VRP`, $y_w = \bar{y}$)**, the exact zero-MILP **`A2-Profile`** engine ($n \le 18$), and the scalable 64-bit **`A2-Beam-VRP`** matheuristic ($n \in \{35, 55\}$) across five reproducible experimental suites (`experiments/ba_vrp_benchmark/`). Every reported route plan across all algorithms, instances, and parameter sweeps is independently audited from scratch by `independent_validator.py` (`0` solver imports; `6/6` fault-injection detection rate).

---

## 5.1 Three-Layer Independent Exact Verification (`run_vrp_exact_verification.py`)

Before comparing algorithmic speed or scaling, a three-layer independent exact verification protocol (`results/VRP_EXACT_VERIFICATION_REPORT.md`) certifies that **`A2-Profile`** incurs **zero modelling or implementation error**:

1. **Layer 1 — Pure-Python Brute-Force Combinatorial Oracle ($n = 6, 7$; `10/10` Exact Frontier Match):** Exhaustively enumerates 100% of elementary route partitions in pure Python (up to `33,167` feasible fleet partitions on `micro_n7_s701`) without DP or MILP solvers across both static and continuous contamination-memory models. `A2-Profile` matches **100% of Pareto points and objective values** across all `10/10` tests in `6.7–9.2 ms`.
2. **Layer 2 — Independent 2-Index Compact Arc-Flow MILP (`exact_arc_baseline.csv`):** Solves an independent HiGHS 2-index arc-flow MILP (`15 s` cap per $\varepsilon \in \{50, 20\}$) across 10 representative `n = 12, 16` instances (`20` targets). Wherever HiGHS closes its MIP gap (`9/20` targets), `A2-Profile` matches the proven optimum to the exact integer (`ba_n12_s01`: `499 = 499` at $\varepsilon = 50$, `668 = 668` at $\varepsilon = 20$); on the remaining `11/20` targets where HiGHS hits `15 s` with `5.2%–28.5%` dual gaps, `A2-Profile` strictly satisfies `Arc Dual LB <= A2-Profile <= Arc Incumbent` (`0` bound contradictions) and beats uncertified incumbents on `ba_n16_s02, s04, s06`.
3. **Layer 3 — Exact Set-Partitioning MILP Cross-Check (`exact_sp_milp_check.csv`):** Feeds `A2-Profile`'s exact skyline route pool (`1,505–20,397` routes across 19 instances of $n = 12, 16$) into a standalone HiGHS Set-Partitioning MILP at every breakpoint (`218` MILP solves). All **`218/218` Pareto points match 100%**, isolating the pure combinatorial speedup of symmetry-broken bitmask joining over SP-MILP (**median `28.20×` on $n = 12$** and **`13.92×` on $n = 16$**, peaking at `61.61×`).

Table 5.1. Summary of the three-layer independent exact verification suite for `A2-Profile`.

| Verification Layer | Independent Baseline | Test Scope | Certified Agreement | Key Speedup / Bound Result |
| :--- | :--- | :--- | :---: | :--- |
| **Layer 1: Brute-Force Oracle** | Pure-Python exhaustive partition enumeration | `5` micro instances ($n \in \{6,7\}$) $\times$ static & memory (`10` fronts) | **`10/10` (`100%` exact front match)** | `6.7–9.2 ms` (`A2-Profile`) vs. `80.6–386.1 ms` (oracle) |
| **Layer 2: 2-Index Arc-Flow MILP** | Standalone HiGHS compact arc-flow MILP (`15 s`/pt) | `10` instances ($n \in \{12,16\}$) $\times$ $\varepsilon \in \{50,20\}$ (`20` runs) | **`9/9` certified optima match; `0` bound contradictions** | Compact MILP leaves `5.2%–28.5%` gap on `11/20` runs; `A2-Profile` finishes in `0.08 s` ($n=12$) / `6.1 s` ($n=16$) |
| **Layer 3: SP-MILP Cross-Check** | Standalone HiGHS Set-Partitioning MILP over $\mathcal{R}_{\text{sky}}$ | `19` instances ($n \in \{12,16\}$), `218` Pareto breakpoints | **`218/218` (`100%` exact objective match)** | Symmetry-broken bitmask join is **`28.20×`** ($n=12$) and **`13.92×`** ($n=16$) faster than SP-MILP |

---

## 5.2 Canonical Fixed-Station Benchmark (`Exp 2`: `A0` vs. Wang et al. `A1` vs. `A2-Profile`)

On the canonical 12-farm provincial benchmark (`ch4_cg_instance.json`), `run_exp2_clean.py` compares classical fixed-grid $\varepsilon$-constraint (`A0`), Wang et al. (2023) weighted $\varepsilon$-constraint (`A1`), and **`A2-Profile`**:

- **Static-Risk Ablation (`Exp 2A`, active stations $W_3, W_{10}$):** **`A2-Profile`** recovers all **`14/14` exact non-dominated Pareto points in `1.17 s` with `0` MILPs**—a **`50.6×` speedup over `A0`** (`59.2 s`, `13` MILPs, finding only `3/14` points on the coarse grid) and **`53.2×` speedup over Wang et al. (2023) `A1`** (`62.2 s`, `14` MILPs, recovering `9/14` points due to 11 solver timeouts).
- **Continuous Contamination-Memory Frontier (`Exp 2B`, `laya`, active stations $W_1, W_6, W_8, W_{10}$):** **`A2-Profile`** recovers `100%` of the exact frontier with zero $\theta$-perturbation distortion (`0.71 s` bitmask cover join; `87.4 s` total fine-grid sweep vs. `147.0 s` and `79` MILPs for `A1`), independently certified at every knee (e.g., optimal cost `473` at $\varepsilon = 50$).

---

## 5.3 Multi-Size Small-to-Medium Scaling Benchmark ($M = 55$ Instances, $n \in \{12, 16, 20\}$)

To test exact algorithmic scaling rigorously and identify the exact tractability boundary of $2^n$ bitmask cover joining, `run_vrp_scaling_benchmark.py` evaluates `A0`, `A1` (Wang et al., 2023), and **`A2-Profile`** across **$M = 55$ fixed-station instances** (`18` instances at $n = 12$, `17` at $n = 16$, and `20` QOBLIB `XSH-n20-k4` instances at $n = 20$) under a strict `16 s` wall-clock cap per run (`results/VRP_SCALING_BENCHMARK_REPORT.md`).

Table 5.2. Multi-size Fixed-Station `BA-VRP` scaling results across $M = 55$ instances (`16 s` cap per instance).

| Cohort | Algorithm | Complete Runs | Verified | Median Time (s) | SGM Time (s) | Mean Pareto Pts | Mean Pareto Recall | Solver Timeouts |
| :---: | :--- | :---: | :---: | ---: | ---: | ---: | ---: | ---: |
| `n12` ($18$) | `A0` (Standard $\varepsilon$-C) | `0/18` | `18/18` | 16.014 | 16.016 | 3.06 | 1.4% | 191 |
| `n12` ($18$) | `A1` (Wang et al., 2023) | `0/18` | `18/18` | 15.270 | 13.485 | 5.00 | 1.5% | 172 |
| `n12` ($18$) | **`A2-Profile` (Proposed)** | **`18/18`** | **`18/18`** | **0.128** | **0.123** | **10.72** | **100.0%** | **0** |
| `n16` ($17$) | `A0` (Standard $\varepsilon$-C) | `0/17` | `17/17` | 16.010 | 15.828 | 2.82 | 1.7% | 163 |
| `n16` ($17$) | `A1` (Wang et al., 2023) | `0/17` | `17/17` | 15.291 | 10.808 | 4.06 | 4.2% | 137 |
| `n16` ($17$) | **`A2-Profile` (Proposed)** | **`16/17`** | **`17/17`** | **8.497** | **8.925** | **12.71** | **94.1%** | **1** |
| `n20` ($20$) | `A0` (Standard $\varepsilon$-C) | `0/20` | `20/20` | 15.520 | 14.590 | 2.00 | 60.3% | 116 |
| `n20` ($20$) | `A1` (Wang et al., 2023) | `3/20` | `20/20` | 6.086 | 6.085 | 2.10 | 39.7% | 92 |
| `n20` ($20$) | **`A2-Profile` (Exact Bitmask)** | `0/20` | `20/20` | 16.056 | 16.063 | 0.00 | 0.0% | 20 |

**Statistical & Structural Insights:**
- **Dominance on Small-to-Medium Networks ($n = 12, 16$):** On `n12`, **`A2-Profile`** wins `18/0/0` paired comparisons against both `A0` and `A1` with a **`125.29×` median speedup** ($p = 7.63 \times 10^{-6}$, rank-biserial $r = -1.000$) and **`100.0%` vs. `1.5%` exact Pareto recall**. On `n16`, `A2-Profile` completes `16/17` full frontiers (`94.1%` recall vs. `4.2%` for `A1`, Wilcoxon $p = 7.12 \times 10^{-5}$). Across all `55` instances combined, `A2-Profile` achieves statistically significant Pareto recall superiority over `A1` ($p = 5.66 \times 10^{-6}$, $r = -0.787$).
- **Empirical Identification of the $2^{20}$ Bitmask Boundary ($n = 20$):** At $n = 20$ (`1,048,576` farm masks $\times$ station slot states), the exact all-pairs bitmask join exceeds the `16 s` budget (`0/20` completed), whereas `A0`/`A1` also suffer `92–116` MILP timeouts and recover $\le 2.1$ points/instance. This sharp phase transition motivates switching from exhaustive bitmask joining to **`A2-Beam-VRP`** for $n \ge 20$.

---

## 5.4 Large-Scale Fixed-Station Solomon Benchmark ($n = 35, 55$ Farms — Key Paper `[26]` Scale)

Directly mirroring Section 6 of **Wang et al. (2023, *ESWA*)** under **Fixed-Station Contamination-Memory Routing (`laya`, $y_w = \bar{y}$, $f_w = 0$)**, `run_vrp_large_n55_benchmark.py` executes a two-part protocol (`results/VRP_LARGE_SCALE_N55_REPORT.md`) comparing four scalable methods: **`Wang2023-A4`** (single-TSP greedy split), **`Wang2023-A3`** (multi-TSP + 2-Opt Order-First Split-Second DP), **`NSGA2-VRP`** (bi-objective evolutionary algorithm), and the proposed **`A2-Beam-VRP`** (64-bit beam ESPPRC pricing + zero-state 3-farm Subset-Row cuts + Set-Partitioning Cover IP).

### 5.4.1 Part A — Exact Optimality-Gap Calibration Against `A2-Profile` ($n = 12$, `20` Proven Optima)

Evaluating all four scalable methods on `ba_n12_s01..s10` at $\varepsilon \in \{50, 20\}$ (`20` targets whose `0.00%` global optima are certified by exact `A2-Profile`) confirms that **`A2-Beam-VRP`** recovers **`17/20` (`85%`) exact `0.00%` global optima** with **`0.28%` mean gap** (`0.00%` median gap, `0.236 s`), whereas `NSGA2-VRP` (`5.07%` mean gap, `0/20` exact), `Wang2023-A3` (`7.97%` mean gap, `0/20` exact), and `Wang2023-A4` (`17.49%` mean gap, `0/20` exact) leave substantial optimality gaps.

Table 5.3. Optimality-gap calibration on `20` proven `0.00%` exact `A2-Profile` targets ($n = 12$, $\varepsilon \in \{50, 20\}$).

| Scalable Method | Feasible Targets | Exact `0.00%` Hits | Mean Opt. Gap (%) | Median Opt. Gap (%) | Max Opt. Gap (%) | Mean Sweep Time (s) |
| :--- | :---: | :---: | ---: | ---: | ---: | ---: |
| `Wang2023-A4` (Greedy Split) | `20/20` | `0/20` | 17.49% | 18.31% | 31.58% | 0.001 |
| `Wang2023-A3` (Multi-TSP + 2-Opt Split) | `20/20` | `0/20` | 7.97% | 6.86% | 17.19% | 0.004 |
| `NSGA2-VRP` (Evolutionary Metaheuristic) | `20/20` | `0/20` | 5.07% | 4.04% | 12.90% | 0.206 |
| **`A2-Beam-VRP` (Proposed 64-Bit Beam CG+IP)** | **`20/20`** | **`17/20`** | **0.28%** | **0.00%** | **3.07%** | **0.236** |

### 5.4.2 Part B — Large-Scale Solomon `BA-VRP` Frontier Comparison ($n = 35$ & $n = 55$, `12` Instances)

Across the 12 Solomon instances (`C101, C201, R101, R201, RC101, RC201` at $n = 35$, `4` active C&D stations and $n = 55$, `6` active C&D stations), Friedman omnibus testing on Normalized Hypervolume yields $p = 7.35 \times 10^{-7}$:

- **Hypervolume Dominance:** **`A2-Beam-VRP`** achieves the highest mean Normalized Hypervolume on both `n35` (`0.8280`) and `n55` (`0.8361`; overall **`0.8320`**), winning **`12/0/0`** vs. `Wang2023-A4` ($p = 0.0005$), **`12/0/0`** vs. `Wang2023-A3` ($p = 0.0005$), and **`11/0/1`** vs. `NSGA2-VRP` ($p = 0.0010$, $r = -0.974$).
- **Best Cost & Deep Biosecurity Tail Reach:** **`A2-Beam-VRP`** achieves **`0.00%` best-cost gap across all `12/12` instances** (`0` losses) and drives minimum achievable peak risk down to **$\Omega = 10.89$** (`12/0/0` wins, $p = 0.0005$ against all three baselines: `13.33` for `NSGA2-VRP`, `14.81` for `Wang2023-A3`, `14.32` for `Wang2023-A4`), because 64-bit ESPPRC label propagation discovers multi-wash low-contamination detours that giant-tour split heuristics miss.

Table 5.4. Large-scale Fixed-Station Solomon `BA-VRP` benchmark results across $n = 35$ and $n = 55$ farms (`12` instances).

| Cohort | Algorithm | Verified | Mean Norm. HV | Mean Pareto Pts | Mean Best-Cost Gap | Mean Min $\Omega$ | Median Time (s) | Paired HV W/T/L (`A2-Beam-VRP`) |
| :---: | :--- | :---: | ---: | ---: | ---: | ---: | ---: | :---: |
| `n35` ($6$) | `Wang2023-A4` | `6/6` | 0.7499 | 4.17 | 14.84% | 13.99 | 0.007 | — |
| `n35` ($6$) | `Wang2023-A3` | `6/6` | 0.8047 | 4.83 | 1.73% | 14.73 | 0.095 | — |
| `n35` ($6$) | `NSGA2-VRP` | `6/6` | 0.8133 | 18.67 | 4.35% | 12.85 | 0.422 | — |
| `n35` ($6$) | **`A2-Beam-VRP`** | **`6/6`** | **0.8280** | **7.17** | **0.00%** | **10.84** | **18.085** | — |
| `n55` ($6$) | `Wang2023-A4` | `6/6` | 0.7846 | 4.17 | 9.16% | 14.66 | 0.013 | — |
| `n55` ($6$) | `Wang2023-A3` | `6/6` | 0.8210 | 4.17 | 0.22% | 14.90 | 0.229 | — |
| `n55` ($6$) | `NSGA2-VRP` | `6/6` | 0.8182 | 20.67 | 3.15% | 13.80 | 0.816 | — |
| `n55` ($6$) | **`A2-Beam-VRP`** | **`6/6`** | **0.8361** | **6.50** | **0.00%** | **10.94** | **28.450** | — |
| `ALL` ($12$) | `Wang2023-A4` | `12/12` | 0.7673 | 4.17 | 12.00% | 14.32 | 0.007 | **`12/0/0` ($p = 0.0005$)** |
| `ALL` ($12$) | `Wang2023-A3` | `12/12` | 0.8128 | 4.50 | 0.98% | 14.81 | 0.151 | **`12/0/0` ($p = 0.0005$)** |
| `ALL` ($12$) | `NSGA2-VRP` | `12/12` | 0.8157 | 19.67 | 3.75% | 13.33 | 0.596 | **`11/0/1` ($p = 0.0010$)** |
| `ALL` ($12$) | **`A2-Beam-VRP`** | **`12/12`** | **0.8320** | **6.83** | **0.00%** | **10.89** | **22.857** | **Control (`Rank 1.08`)** |

---

## 5.5 Multi-Parameter Sensitivity, Policy Counterfactuals, and Pre-Defuzzification Audit

To demonstrate how optimal dispatch decisions respond systematically to parameter changes (`run_vrp_sensitivity_suite.py` & `exp4_asymmetric_fleet_demo.py`, `results/VRP_SENSITIVITY_REPORT.md`), four controlled sensitivity sweeps are conducted:

### 5.5.1 Biosecurity Policy Counterfactuals (`M0` Cost-Only vs. `M2` `BA-VRP` Across 5 SVNS Scenarios)

Across all five SVNS evidence scenarios (`notebook_baseline`, `deberta_ft`, `bart_mnli`, `laya`, `ensemble` on `ba_n12_s01`), cost-only routing (`M0`, cost `499`, `0` washes) exposes the mill and farms to an unacceptable **ex-post peak contamination hazard of $\Omega = 85.00$** due to unwashed depot returns from red farms. Enforcing **`M2` (`BA-VRP`)** at $\varepsilon = 50$ inserts `3–4` strategic C&D washes, cutting peak risk by more than half (`33.59–42.56`) for a `+23.65%` to `+27.05%` **Price of Biosecurity** (`cost = 617–634`), while tightening to $\varepsilon = 15$ inserts `5–6` washes and drives peak risk down to `10.89–14.98` (`+39.28%` to `+60.32%`).

### 5.5.2 Right $\alpha$-Cut Sweep ($\alpha \in [0.00, 1.00]$) & Pre-MIP Defuzzification Information-Loss Audit

Table 5.5 reports the exact `A2-Profile` dispatch plan across seven $\alpha$-cut levels on the Table 4.4 TFN triples alongside its **ex-post full 3-point TFN risk interval $[\Omega_L, \Omega_M, \Omega_R]$**:

- **Quantifying Pre-MIP Information Compression:** At $\varepsilon = 25$, modal defuzzification ($\alpha = 1.00$, $U_{1.00} = z^M$, ignoring epistemic spread) selects a route plan of cost `696` with nominal $\Omega(1.00) = 19.75$, compressing **`17.02` risk units** of right-tail uncertainty ($\Omega_R = 36.77 > 25$).
- **Conservative Right-Tail Protection as $\alpha$ Decreases:** Selecting $\alpha = 0.80$ guards against moderate right spread ($\Omega(0.80) = 22.61 \le 25$), while tightening conservatism to $\alpha = 0.50 \to 0.25 \to 0.00$ actively switches route topologies (`Cost = 696 -> 697 -> 756 -> 797`), compressing worst-case upper exposure $\Omega_R$ from `36.77` down to **`24.01 <= 25`** and cutting right-tail spread $(\Omega_R - \Omega_M)$ nearly in half (`17.02 -> 9.14`). Thus, sweeping $\alpha$ paired with ex-post TFN interval evaluation fully recovers the distributional insight lost during pre-MIP crispification.

Table 5.5. Right $\alpha$-cut sensitivity and ex-post 3-point TFN information-compression audit at $\varepsilon \in \{50, 25\}$.

| $\alpha$ Level | $\varepsilon$ Cap | $s_{\text{high}}(\alpha)$ | $\delta_H(\alpha)$ | Optimal Cost | Nominal $\Omega(\alpha)$ | Ex-Post TFN Risk Interval $[\Omega_L, \Omega_M, \Omega_R]$ | Compressed Spread $(\Omega_R - \Omega_M)$ | Worst-Case $\Omega_R \le \varepsilon$? |
| :---: | :---: | :---: | :---: | ---: | ---: | :---: | ---: | :---: |
| `1.00` (Modal $z^M$) | 25 | 0.700 | 0.250 | 696 | 19.75 | `[10.27, 19.75, 36.77]` | 17.02 | `False` |
| `0.80` (Default) | 25 | 0.740 | 0.270 | 696 | 22.61 | `[10.27, 19.75, 36.77]` | 17.02 | `False` |
| `0.50` (Balanced R-Cut) | 25 | 0.800 | 0.300 | 697 | 24.23 | `[8.99, 17.65, 31.84]` | 14.19 | `False` |
| `0.25` (High Precaution) | 25 | 0.850 | 0.325 | 756 | 23.77 | `[8.35, 16.05, 26.51]` | 10.46 | `False` |
| `0.00` (Worst-Case $z^R$) | 25 | 0.900 | 0.350 | 797 | 24.01 | `[7.95, 14.86, 24.01]` | **9.14** | **`True`** |
| `0.80` (Default) | 50 | 0.740 | 0.270 | 634 | 40.42 | `[29.09, 37.12, 59.57]` | 22.45 | `False` |
| `0.25` (High Precaution) | 50 | 0.850 | 0.325 | 635 | 46.14 | `[29.09, 37.12, 49.15]` | **12.03** | **`True`** |

### 5.5.3 Fleet Size ($|K|$), Vehicle Capacity ($Q$), and Asymmetric Upgrade Sensitivity (`Exp 4`)

Table 5.6 demonstrates sharp operational responses to fleet size $|K| \in \{4, 5, 6, 8\}$ and hopper capacity $Q \in \{75, 100, 125\}$ on `ba_n12_s01` (total farm demand `400` units, `laya`):

- **Capacity Infeasibility & Tight-Fleet Regimes:** At $Q = 75$, $|K| \in \{4, 5\}$ is infeasible (`Total Cap <= 375 < 400`), while $|K| = 6$ ($450 \ge 400$) becomes feasible at elevated cost (`709` at $\varepsilon = 50$; `841` with `6` washes at $\varepsilon = 20$). At zero capacity slack ($|K| = 4, Q = 100$), optimal cost is `657` ($\varepsilon = 50$) and `705` ($\varepsilon = 20$); adding one truck ($|K| = 5, Q = 100$) lowers cost to `617` / `695` (`-6.1%`), and enlarging hopper capacity to $Q = 125$ reduces cost further to **`580` / `619`** (`-10.9%` at $\varepsilon = 20$) using only `4` active trucks.
- **Symmetric vs. Asymmetric Fleet Capacity Allocation (`Exp 4` — `exp4_asymmetric_fleet_demo.py`):** Under tight 3-truck capacity (`Total Cap = 105`), concentrating a `+15` capacity upgrade onto **one asymmetric truck `(30, 30, 45)`** outperforms splitting it equally `(35, 35, 35)` on discrete 15-tonne compartment demands, unlocking feasible 3-farm consolidated biosecure tours that `(35, 35, 35)` cannot pack.

Table 5.6. Sensitivity of optimal cost, peak risk $\Omega$, active trucks, and C&D washes to fleet size $|K|$ and vehicle capacity $Q$ (`laya`).

| Max Fleet $|K|$ | Truck Capacity $Q$ | Total Fleet Cap. | Cost / $\Omega$ / Trucks / Washes ($\varepsilon = 50$) | Cost / $\Omega$ / Trucks / Washes ($\varepsilon = 20$) |
| :---: | :---: | :---: | :---: | :---: |
| 4 | 75 | 300 | `Infeasible` ($300 < 400$) | `Infeasible` ($300 < 400$) |
| 6 | 75 | 450 | `709` / `45.36` / `6` trucks / `2` washes | `841` / `13.15` / `6` trucks / `6` washes |
| 4 | 100 | 400 (`0` slack) | `657` / `45.00` / `4` trucks / `2` washes | `705` / `13.46` / `4` trucks / `4` washes |
| 5 | 100 | 500 | `617` / `39.12` / `5` trucks / `3` washes | `695` / `14.20` / `5` trucks / `5` washes |
| 6 | 100 | 600 | `617` / `39.12` / `5` trucks / `3` washes | `695` / `14.20` / `5` trucks / `5` washes |
| 5 | 125 | 625 | **`580`** / `45.42` / `4` trucks / `2` washes | **`619`** / `14.20` / `4` trucks / `4` washes |
