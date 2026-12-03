# Chapter 5 Computational Experiments, Multi-Scale Benchmarks, and Sensitivity Analysis

This chapter reports the computational benchmark and sensitivity results for the proposed **Fixed-Station Biosecurity-Aware Vehicle Routing Problem (`BA-VRP`, $y_w = \bar{y}$)**, the exact zero-MILP **`A2-Profile`** solver ($n \le 16$), and the scalable 64-bit **`A2-Beam-VRP`** matheuristic ($n \in \{35, 55\}$) across five reproducible suites (`experiments/ba_vrp_benchmark/`): (i) the canonical 12-farm Chapter 4 benchmark (`Exp 2` and `Exp 4`), (ii) **Track 1A** (30 static-risk instances across `n = 12, 16, 20`, including CVRPLIB `XSH` geometries) and **Track 1B** (20 exact `mode=1` continuous contamination-memory instances across `n = 12, 16`, `laya`) evaluated with paired nonparametric statistics, (iii) a **3-Layer Independent Exact Verification Suite** (`Brute-Force Combinatorial Oracle`, `2-Index Arc-Flow MILP`, and `HiGHS Set-Partitioning MILP`), (iv) a **Large-Scale Solomon Benchmark ($n = 35, 55$ farms)** mirroring Section 6 of Wang et al. (2023), and (v) **Multi-Parameter Sensitivity, Policy Counterfactuals (`M0` vs. `M2`), and Right $\alpha$-Cut Ex-Post TFN Spread Audits**.

## 5.1 Experimental Protocol and Verification Guarantees

All experiments evaluate controlled counterfactuals on frozen feed-distribution instances where farm locations, compartment demands, road-access rules, active C&D wash stations ($y_w = \bar{y}$), and SVNS-to-TFN risk inputs are held fixed while comparing:

1. **Standard $\varepsilon$-Constraint (`A0`):** Fixed-grid $\varepsilon$-constraint baseline (`{120, 95, 90, 80, 50, 20, 10}`).
2. **Weighted $\varepsilon$-Constraint (`A1`, Wang et al., 2023):** Adaptive single-MILP-per-step weighted $\varepsilon$-constraint ($\min Z_{\text{cost}} + \theta \Omega$). In contamination-memory `Exp 2B` and `Track 1B`, `A0` and `A1` operate over the ESPPRC column-generation pool coupled with the HiGHS Set-Partitioning MILP master (`CG+MILP`).
3. **Proposed Exact `A2-Profile` ($n \le 16$) & Scalable `A2-Beam-VRP` ($n \in \{35, 55\}$):** One-pass C++17 ESPPRC route-skyline pricing (`mode=0` static or `mode=1` contamination-memory) + symmetry-broken $2^n$ bitmask Pareto-profile cover join (`0` MILPs, zero $\theta$-distortion) on small-to-medium instances, paired with 64-bit beam ESPPRC pricing + zero-state 3-farm Subset-Row cuts + Set-Partitioning Cover IP (`A2-Beam-VRP`) on large regional instances.

**Hardware & Canonical Parameterisation.** Exact small-to-medium benchmarks (`Exp 2`, `Exp 4`, `Track 1A/1B`) were measured using C++17 binaries compiled with `-O3 -std=c++17 -Wall -Wextra -Werror` and HiGHS inside SciPy/Python `3.12` pinned to **single-thread execution per worker** (`threads = 1`; `OMP_NUM_THREADS=1`). The canonical Chapter 4 instance uses the single-mill canonical reduction ($|D| = 1$, capacity $Q = 40$, $12$ farms, $\le 10$ trips, time horizon $800$), while multi-depot coordination and heterogeneous fleet capacities (`2 t / 4 t / 6 t`) are verified directly in `Exp 4`, Section 5.6, and `independent_validator.py`.

Every reported solution across all five suites is audited independently from scratch by `experiments/ba_vrp_benchmark/independent_validator.py` (`validate_general_bavrp_solution` / `validate_bavrp_solution`, zero solver imports, `6/6` fault-injection tests passing), confirming farm coverage, compartment and heterogeneous fleet capacities, hard dirty-depot blocking, active wash-station usage, routing cost, and peak arc risk $\Omega = \max_r \omega_r x_r$.

## 5.2 Canonical 12-Farm Benchmark (`Exp 2` & `Exp 4`)

On the canonical 12-farm Chapter 4 benchmark (`experiments/ba_vrp_benchmark/run_exp2_clean.py --workers 6`):

- **Static-risk frontier (`Exp 2A`, active stations $W_3, W_{10}$):** **`A2-Profile`** recovers all **`14/14` exact Pareto points in `0.176 s` (`176.2 ms`: `43.3 ms` pricing + `91.2 ms` join) with `0` MILPs**, achieving a **`122.4×` speedup over `A0`** (`21.57 s`, `13` MILPs, `3/14` Pareto points; `11/14` Pareto knees missed) and a **`223.1×` speedup over Wang et al. (2023) `A1`** (`39.32 s`, `15` MILPs, `14/14` Pareto points, `1` timeout at 5 s).
- **Globally exact continuous contamination-memory frontier (`Exp 2B`, `mode=1`, active stations $W_1, W_6, W_8, W_{10}$):** Running true one-pass `mode=1` `A2-Profile` eliminates heuristic root-LP truncation completely and reveals how much of the true memory Pareto front CG+MILP heuristics miss:
  - **`notebook_baseline`:** **`A2-Profile`** (`0` MILPs, `74.0 s` [`66.7 s` pricing + `7.0 s` cover join], `230,093` skyline routes) recovers **`90/90` (`100.0%`) globally exact Pareto points** (`cost [465..1425]`, $\Omega \in [9.37, 72.59]$). By contrast, `A1` (`65.2 s`, `78` MILPs) finds only `58/90` (`64.4%` recall, plus `10` dominated/suboptimal points from incomplete CG columns), and `A0` (`9.66 s`, `14` MILPs) recovers only `3/90` (`3.3%` recall).
  - **`laya`:** **`A2-Profile`** (`0` MILPs, `79.2 s` [`68.4 s` pricing + `10.4 s` cover join], `261,039` skyline routes) recovers **`147/147` (`100.0%`) globally exact Pareto points** (`cost [465..1479]`, $\Omega \in [5.03, 58.06]$) while achieving a **`2.30×` speedup over `A1`** (`182.2 s`, `116` MILPs, `92/147` = `62.6%` recall plus `14` dominated/suboptimal points) and `100.0%` vs. `2.0%` recall over `A0` (`7.96 s`, `14` MILPs, `3/147`).
- **Tight & Heterogeneous Fleet Sensitivity (`Exp 4`, `exp4_asymmetric_fleet_demo.py --workers 2`):** Under total capacity `105` across $k=3$ trucks over active stations $W_3, W_{10}$, all three capacity vectors `(30, 30, 30)`, `(35, 35, 35)`, and `(30, 30, 45)` achieve minimum cost **`451`** at $\varepsilon = 50$ ($\Omega = 50$). When the biosecurity cap tightens to $\varepsilon = 20$ ($\Omega = 16$), uniform upgrades `(35, 35, 35)` remain stuck at **`561`**, whereas asymmetric capacity allocation `(30, 30, 45)` leverages high-payload flexibility (`1,035,018` feasible partitions) to reduce exact total cost to **`557`** (`86.6 s` wall-clock; all 6 designs verified).

## 5.3 Multi-Size Scaling Benchmarks (`Track 1A` Static & `Track 1B` Memory)

To evaluate generalisation beyond a single topology, `run_scaling_benchmark.py --tracks static memory --workers 8` benchmarks **Track 1A** (**30 Static Arc-Risk instances** across `n = 12, 16, 20`, including 10 CVRPLIB `XSH-n20-k4` geometries) and **Track 1B** (**20 Exact `mode=1` Contamination-Memory instances**, `laya`, across `n = 12, 16`) under a uniform `16.0 s` per-instance budget.

### Track 1A — Fixed-Station Static Arc-Risk (`n = 12, 16, 20`; 30 Instances)

Table 5.1. Multi-size Static Arc-Risk scaling performance (`results/scaling_fixed_runs.csv`).

| Cohort | Algorithm | Complete | Verified | Median Time (s) | IQR (s) | SGM Time (s) | Mean Pareto Pts | Mean Recall | Timeouts |
| :---: | :--- | :---: | :---: | ---: | :---: | ---: | ---: | ---: | ---: |
| `n12` | `A0` | 0/10 | 10/10 | 16.009 | [16.008, 16.016] | 16.012 | 3.20 | 0.0% | 93 |
| `n12` | `A1` | 0/10 | 10/10 | 15.562 | [13.952, 16.013] | 14.889 | 6.20 | 5.7% | 105 |
| `n12` | **`A2-Profile`** | **10/10** | **10/10** | **0.085** | **[0.072, 0.091]** | **0.085** | **9.90** | **100.0%** | **0** |
| `n16` | `A0` | 0/10 | 10/10 | 16.006 | [15.341, 16.007] | 15.696 | 2.40 | 0.0% | 92 |
| `n16` | `A1` | 0/10 | 10/10 | 16.007 | [15.383, 16.008] | 15.195 | 5.00 | 0.0% | 108 |
| `n16` | **`A2-Profile`** | **10/10** | **10/10** | **5.426** | **[3.723, 5.937]** | **4.829** | **13.00** | **100.0%** | **0** |
| `n20` | `A0` | 0/10 | 10/10 | 15.140 | [13.581, 16.005] | 14.302 | 1.70 | 41.7% | 67 |
| `n20` | `A1` | 1/10 | 10/10 | 5.281 | [3.399, 11.702] | 6.103 | 1.80 | 58.3% | 42 |
| `n20` | `A2-Profile` | 0/10 | 10/10 | 16.009 | [16.009, 16.010] | 16.011 | 0.00 | 0.0% | 10 |
| `ALL` | `A0` | 0/30 | 30/30 | 16.006 | [15.130, 16.009] | 15.319 | 2.43 | 13.9% | 252 |
| `ALL` | `A1` | 1/30 | 30/30 | 15.104 | [10.955, 16.007] | 11.226 | 4.33 | 21.3% | 255 |
| `ALL` | **`A2-Profile`** | **20/30** | **30/30** | **5.426** | **[0.094, 16.009]** | **3.756** | **7.63** | **66.7%** | **10** |

Table 5.2. Track 1A paired nonparametric Wilcoxon signed-rank tests (`A2-Profile` vs. `A0` and `A1`).

| Cohort | Metric | Pairwise Comparison | Paired $N$ | W / T / L (`A2`) | Median Ratio / Recall | Wilcoxon $p$ | Rank-Biserial $r$ |
| :---: | :--- | :--- | :---: | :---: | ---: | ---: | ---: |
| `n12` | Runtime | `A2-Profile` vs. `A0` | 10 | 10/0/0 | **188.24×** | **0.0020** | -1.000 |
| `n12` | Runtime | `A2-Profile` vs. `A1` | 10 | 10/0/0 | **183.60×** | **0.0020** | -1.000 |
| `n12` | Pareto Recall | `A2-Profile` vs. `A1` | 10 | 10/0/0 | 100.0% vs. 5.7% | **0.0020** | -1.000 |
| `n16` | Runtime | `A2-Profile` vs. `A0` | 10 | 10/0/0 | **2.87×** | **0.0020** | -1.000 |
| `n16` | Runtime | `A2-Profile` vs. `A1` | 10 | 10/0/0 | **2.87×** | **0.0020** | -1.000 |
| `n16` | Pareto Recall | `A2-Profile` vs. `A1` | 10 | 10/0/0 | 100.0% vs. 0.0% | **0.0020** | -1.000 |
| `ALL` | Runtime | `A2-Profile` vs. `A0` | 30 | 21/0/9 | **2.87×** | **7.91e-05** | -0.772 |
| `ALL` | Runtime | `A2-Profile` vs. `A1` | 30 | 20/0/10 | **2.87×** | **0.0087** | -0.540 |
| `ALL` | Pareto Recall | `A2-Profile` vs. `A0` | 30 | 20/5/5 | 66.7% vs. 13.9% | **0.0007** | -0.723 |
| `ALL` | Pareto Recall | `A2-Profile` vs. `A1` | 30 | 20/3/7 | 66.7% vs. 21.3% | **0.0097** | -0.534 |

### Track 1B — Fixed-Station Contamination-Memory (`laya`, Exact `mode=1`; `n = 12, 16`)

Table 5.3. Multi-size Exact `mode=1` Contamination-Memory scaling performance (`results/scaling_memory_runs.csv`).

| Cohort | Algorithm | Complete | Verified | Median Time (s) | IQR (s) | SGM Time (s) | Mean Pareto Pts | Mean Recall | Timeouts |
| :---: | :--- | :---: | :---: | ---: | :---: | ---: | ---: | ---: | ---: |
| `n12` | `A0` | 10/10 | 10/10 | 0.231 | [0.188, 0.285] | 0.257 | 2.40 | 8.9% | 0 |
| `n12` | `A1` | 10/10 | 10/10 | 0.760 | [0.742, 0.821] | 0.789 | 23.30 | 92.4% | 0 |
| `n12` | **`A2-Profile`** | **10/10** | **10/10** | **0.055** | **[0.053, 0.058]** | **0.055** | **24.40** | **100.0%** | **0** |
| `n16` | `A0` | 10/10 | 10/10 | 1.063 | [0.825, 1.928] | 1.366 | 2.80 | 3.2% | 0 |
| `n16` | `A1` | 0/10 | 10/10 | 6.522 | [5.747, 8.629] | 7.306 | 33.60 | 45.7% | 1 |
| `n16` | **`A2-Profile`** | **9/10** | **10/10** | **13.008** | **[11.945, 14.211]** | **11.588** | **67.40** | **90.0%** | **1** |
| `ALL` | `A0` | 20/20 | 20/20 | 0.502 | [0.236, 1.018] | 0.725 | 2.60 | 6.1% | 0 |
| `ALL` | `A1` | 10/20 | 20/20 | 3.171 | [0.762, 6.370] | 2.854 | 28.45 | 69.0% | 1 |
| `ALL` | **`A2-Profile`** | **19/20** | **20/20** | **2.845** | **[0.056, 12.871]** | **2.645** | **45.90** | **95.0%** | **1** |

**Exact Tractability Frontier ($n \le 16$ vs. $n = 20$).** Across Track 1A Static instances, `A2-Profile` solves **`20/20`** (`10/10` on `n = 12` at median `0.085 s`, **`183.60×`** faster than `A1`; `10/10` on `n = 16` at median `5.426 s`, `100.0%` recall vs. `0.0%` for `A0`/`A1`, both $p = 0.0020$). Across Track 1B Contamination-Memory instances (`laya`, `mode=1`), `A2-Profile` dominates both `A0` and `A1` on `n = 12` (`10/10` complete in `0.055 s`, **`13.46×`** faster than `A1` at $p = 0.0020$, `100.0%` recall vs. `92.4%` at $p = 0.0078$) and completes `9/10` instances on `n = 16` with mean `67.40` exact Pareto points (`90.0%` overall recall vs. `45.7%` for incomplete `A1` and `3.2%` for `A0`; overall Track 1B Wilcoxon recall advantage: $p = 0.0018, r = -0.789$ vs. `A1` and $p = 0.0001, r = -0.991$ vs. `A0`). At `n = 20`, the $2^{20}$ bitmask state space exceeds the strict `16.0 s` budget (`0/10` completed), cleanly demarcating the exact bitmask-join tractability boundary ($n \le 16$) and motivating our scalable **`A2-Beam-VRP`** solver for larger networks (Section 5.5).

## 5.4 Three-Layer Independent Exact Verification (`EXACT_VERIFICATION_REPORT.md`)

To eliminate any possibility of solver implementation bugs or missed Pareto optima, `run_exact_verification.py --layers oracle arc sp` certifies `A2-Profile` across three fully independent mathematical layers (Table 5.4):

1. **Layer 1 — Pure-Python Brute-Force Combinatorial Oracle (`exact_bruteforce_oracle.csv`):** Exhaustively enumerates all feasible routes and all set partitions (no DP, no MILP) across 5 seeded micro-instances (`n = 6, 7`, `W = 2` active wash stations) on both static risk and continuous contamination memory — achieving **`10/10` (`100%`) exact Pareto-frontier agreement** in `6.7–9.2 ms`.
2. **Layer 2 — Independent 2-Index Arc-Flow MILP Baseline (`exact_arc_baseline.csv`):** Solves an independent HiGHS 2-index edge-flow MILP (`15 s` limit) on 10 representative `n = 12, 16` instances at $\varepsilon \in \{50, 20\}$ — confirming **`0` dual-bound contradictions** (`arc_lb <= a2_exact_cost` on all `20/20` cases) and **`14/20` exact `0.00%` certifications**, while `A2-Profile` solves the entire frontier orders of magnitude faster than a single Arc-MILP solve.
3. **Layer 3 — Exact Set-Partitioning MILP Cross-Check (`exact_sp_milp_check.csv`):** Feeds the identical `A2-Profile` skyline route pool into HiGHS Set-Partitioning MILP across all **20 completed `n = 12, 16` instances (`ba_n12_s01..s10` and `ba_n16_s01..s10`)**, proving **`20/20` (`100%`) exact frontier match (`229/229` Pareto points)** while the C++17 bitmask cover join outperforms HiGHS SP-MILP by a median **`28.53×`** on `n = 12` (up to `58.20×` on `ba_n12_s06`) and **`17.50×`** on `n = 16` (overall median **`20.94×`**).
4. **Formal Verification (`lean/BaVrpProofs.lean`):** All **22 core VRP, fuzzy–neutrosophic, contamination-memory, and `A2-Profile` theorems** are machine-checked with `0 sorry` in **Lean 4 (`v4.36.0`)**.

Table 5.4. Summary of the three-layer independent exact verification suite for `A2-Profile`.

| Verification Layer | Independent Baseline | Test Scope | Certified Agreement | Key Speedup / Bound Result |
| :--- | :--- | :--- | :---: | :--- |
| **Layer 1: Brute-Force Oracle** | Pure-Python exhaustive partition enumeration | `5` micro instances ($n \in \{6,7\}$) $\times$ static & memory (`10` fronts) | **`10/10` (`100%` exact front match)** | `6.7–9.2 ms` (`A2-Profile`) vs. `80.6–386.1 ms` (oracle) |
| **Layer 2: 2-Index Arc-Flow MILP** | Standalone HiGHS compact arc-flow MILP (`15 s`/pt) | `10` instances ($n \in \{12,16\}$) $\times$ $\varepsilon \in \{50,20\}$ (`20` runs) | **`14/20` `0.00%` certified; `0` bound contradictions** | `arc_lb <= a2_exact_cost` on `20/20`; `A2-Profile` finishes in `0.085 s` ($n=12$) / `5.43 s` ($n=16$) |
| **Layer 3: SP-MILP Cross-Check** | Standalone HiGHS Set-Partitioning MILP over $\mathcal{R}_{\text{sky}}$ | `20` instances ($n \in \{12,16\}$), `229` Pareto breakpoints | **`229/229` (`100%` exact objective match)** | Symmetry-broken bitmask join is **`28.53×`** ($n=12$) and **`17.50×`** ($n=16$) faster than SP-MILP |

## 5.5 Large-Scale Fixed-Station Solomon Benchmark ($n = 35, 55$ Farms — Wang et al., 2023 Scale)

Directly mirroring Section 6 of **Wang et al. (2023, *ESWA*)** under **Fixed-Station Contamination-Memory Routing (`laya`, $y_w = \bar{y}$, $f_w = 0$)**, `run_vrp_large_n55_benchmark.py` executes a two-part protocol (`results/VRP_LARGE_SCALE_N55_REPORT.md`) comparing four scalable methods: **`Wang2023-A4`** (single-TSP greedy split), **`Wang2023-A3`** (multi-TSP + 2-Opt Order-First Split-Second DP), **`NSGA2-VRP`** (bi-objective evolutionary algorithm), and the proposed **`A2-Beam-VRP`** (64-bit beam ESPPRC pricing + zero-state 3-farm Subset-Row cuts + Set-Partitioning Cover IP).

### 5.5.1 Part A — Exact Optimality-Gap Calibration Against `A2-Profile` ($n = 12$, `20` Proven Optima)

Evaluating all four scalable methods on `ba_n12_s01..s10` at $\varepsilon \in \{50, 20\}$ (`20` targets whose `0.00%` global optima are certified by exact `A2-Profile`) confirms that **`A2-Beam-VRP`** recovers **`17/20` (`85%`) exact `0.00%` global optima** with **`0.28%` mean gap** (`0.00%` median gap, `0.236 s`), whereas `NSGA2-VRP` (`5.07%` mean gap, `0/20` exact), `Wang2023-A3` (`7.97%` mean gap, `0/20` exact), and `Wang2023-A4` (`17.49%` mean gap, `0/20` exact) leave substantial optimality gaps.

Table 5.5. Optimality-gap calibration on `20` proven `0.00%` exact `A2-Profile` targets ($n = 12$, $\varepsilon \in \{50, 20\}$).

| Scalable Method | Feasible Targets | Exact `0.00%` Hits | Mean Opt. Gap (%) | Median Opt. Gap (%) | Max Opt. Gap (%) | Mean Sweep Time (s) |
| :--- | :---: | :---: | ---: | ---: | ---: | ---: |
| `Wang2023-A4` (Greedy Split) | `20/20` | `0/20` | 17.49% | 18.31% | 31.58% | 0.001 |
| `Wang2023-A3` (Multi-TSP + 2-Opt Split) | `20/20` | `0/20` | 7.97% | 6.86% | 17.19% | 0.004 |
| `NSGA2-VRP` (Evolutionary Metaheuristic) | `20/20` | `0/20` | 5.07% | 4.04% | 12.90% | 0.206 |
| **`A2-Beam-VRP` (Proposed 64-Bit Beam CG+IP)** | **`20/20`** | **`17/20`** | **0.28%** | **0.00%** | **3.07%** | **0.236** |

### 5.5.2 Part B — Large-Scale Solomon `BA-VRP` Frontier Comparison ($n = 35$ & $n = 55$, `12` Instances)

Across the 12 Solomon instances (`C101, C201, R101, R201, RC101, RC201` at $n = 35$, `4` active C&D stations and $n = 55$, `6` active C&D stations), Friedman omnibus testing on Normalized Hypervolume yields $p = 7.35 \times 10^{-7}$:

- **Hypervolume Dominance:** **`A2-Beam-VRP`** achieves the highest mean Normalized Hypervolume on both `n35` (`0.8280`) and `n55` (`0.8361`; overall **`0.8320`**), winning **`12/0/0`** vs. `Wang2023-A4` ($p = 0.0005$), **`12/0/0`** vs. `Wang2023-A3` ($p = 0.0005$), and **`11/0/1`** vs. `NSGA2-VRP` ($p = 0.0010$, $r = -0.974$).
- **Best Cost & Deep Biosecurity Tail Reach:** **`A2-Beam-VRP`** achieves **`0.00%` best-cost gap across all `12/12` instances** (`0` losses) and drives minimum achievable peak risk down to **$\Omega = 10.89$** (`12/0/0` wins, $p = 0.0005$ against all three baselines: `13.33` for `NSGA2-VRP`, `14.81` for `Wang2023-A3`, `14.32` for `Wang2023-A4`), because 64-bit ESPPRC label propagation discovers multi-wash low-contamination detours that giant-tour split heuristics miss.

Table 5.6. Large-scale Fixed-Station Solomon `BA-VRP` benchmark results across $n = 35$ and $n = 55$ farms (`12` instances).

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

## 5.6 Multi-Parameter Sensitivity, Policy Counterfactuals, and Pre-Defuzzification Audit

To demonstrate how optimal dispatch decisions respond systematically to parameter changes (`run_vrp_sensitivity_suite.py`, `results/VRP_SENSITIVITY_REPORT.md`), three controlled sensitivity sweeps complement `Exp 4`:

### 5.6.1 Biosecurity Policy Counterfactuals (`M0` Cost-Only vs. `M2` `BA-VRP` Across 5 SVNS Scenarios)

Across all five SVNS evidence scenarios (`notebook_baseline`, `deberta_ft`, `bart_mnli`, `laya`, `ensemble` on `ba_n12_s01`), cost-only routing (`M0`, cost `499`, `0` washes) exposes the mill and farms to an unacceptable **ex-post peak contamination hazard of $\Omega = 85.00$** due to unwashed depot returns from red farms. Enforcing **`M2` (`BA-VRP`)** at $\varepsilon = 50$ inserts `3–4` strategic C&D washes, cutting peak risk by more than half (`33.59–42.56`) for a `+23.65%` to `+27.05%` **Price of Biosecurity** (`cost = 617–634`), while tightening to $\varepsilon = 15$ inserts `5–6` washes and drives peak risk down to `10.89–14.98` (`+39.28%` to `+60.32%`).

### 5.6.2 Right $\alpha$-Cut Sweep ($\alpha \in [0.00, 1.00]$) & Pre-MIP Defuzzification Information-Loss Audit

Table 5.7 reports the exact `A2-Profile` dispatch plan across seven $\alpha$-cut levels on the Table 4.4 TFN triples alongside its **ex-post full 3-point TFN risk interval $[\Omega_L, \Omega_M, \Omega_R]$**:

- **Quantifying Pre-MIP Information Compression:** At $\varepsilon = 25$, modal defuzzification ($\alpha = 1.00$, $U_{1.00} = z^M$, ignoring epistemic spread) selects a route plan of cost `696` with nominal $\Omega(1.00) = 19.75$, compressing **`17.02` risk units** of right-tail uncertainty ($\Omega_R = 36.77 > 25$).
- **Conservative Right-Tail Protection as $\alpha$ Decreases:** Selecting $\alpha = 0.80$ guards against moderate right spread ($\Omega(0.80) = 22.61 \le 25$), while tightening conservatism to $\alpha = 0.50 \to 0.25 \to 0.00$ actively switches route topologies (`Cost = 696 -> 697 -> 756 -> 797`), compressing worst-case upper exposure $\Omega_R$ from `36.77` down to **`24.01 <= 25`** and cutting right-tail spread $(\Omega_R - \Omega_M)$ nearly in half (`17.02 -> 9.14`). Thus, sweeping $\alpha$ paired with ex-post TFN interval evaluation fully recovers the distributional insight lost during pre-MIP crispification.

Table 5.7. Right $\alpha$-cut sensitivity and ex-post 3-point TFN information-compression audit at $\varepsilon \in \{50, 25\}$.

| $\alpha$ Level | $\varepsilon$ Cap | $s_{\text{high}}(\alpha)$ | $\delta_H(\alpha)$ | Optimal Cost | Nominal $\Omega(\alpha)$ | Ex-Post TFN Risk Interval $[\Omega_L, \Omega_M, \Omega_R]$ | Compressed Spread $(\Omega_R - \Omega_M)$ | Worst-Case $\Omega_R \le \varepsilon$? |
| :---: | :---: | :---: | :---: | ---: | ---: | :---: | ---: | :---: |
| `1.00` (Modal $z^M$) | 25 | 0.700 | 0.250 | 696 | 19.75 | `[10.27, 19.75, 36.77]` | 17.02 | `False` |
| `0.80` (Default) | 25 | 0.740 | 0.270 | 696 | 22.61 | `[10.27, 19.75, 36.77]` | 17.02 | `False` |
| `0.50` (Balanced R-Cut) | 25 | 0.800 | 0.300 | 697 | 24.23 | `[8.99, 17.65, 31.84]` | 14.19 | `False` |
| `0.25` (High Precaution) | 25 | 0.850 | 0.325 | 756 | 23.77 | `[8.35, 16.05, 26.51]` | 10.46 | `False` |
| `0.00` (Worst-Case $z^R$) | 25 | 0.900 | 0.350 | 797 | 24.01 | `[7.95, 14.86, 24.01]` | **9.14** | **`True`** |
| `0.80` (Default) | 50 | 0.740 | 0.270 | 634 | 40.42 | `[29.09, 37.12, 59.57]` | 22.45 | `False` |
| `0.25` (High Precaution) | 50 | 0.850 | 0.325 | 635 | 46.14 | `[29.09, 37.12, 49.15]` | **12.03** | **`True`** |

### 5.6.3 Fleet Size ($|K|$) and Vehicle Capacity ($Q$) Sensitivity

Table 5.8 demonstrates sharp operational responses to fleet size $|K| \in \{4, 5, 6, 8\}$ and hopper capacity $Q \in \{75, 100, 125\}$ on `ba_n12_s01` (total farm demand `400` units, `laya`):

- **Capacity Infeasibility & Tight-Fleet Regimes:** At $Q = 75$, $|K| \in \{4, 5\}$ is infeasible (`Total Cap <= 375 < 400`), while $|K| = 6$ ($450 \ge 400$) becomes feasible at elevated cost (`709` at $\varepsilon = 50$; `841` with `6` washes at $\varepsilon = 20$). At zero capacity slack ($|K| = 4, Q = 100$), optimal cost is `657` ($\varepsilon = 50$) and `705` ($\varepsilon = 20$); adding one truck ($|K| = 5, Q = 100$) lowers cost to `617` / `695` (`-6.1%`), and enlarging hopper capacity to $Q = 125$ reduces cost further to **`580` / `619`** (`-10.9%` at $\varepsilon = 20$) using only `4` active trucks.

Table 5.8. Sensitivity of optimal cost, peak risk $\Omega$, active trucks, and C&D washes to fleet size $|K|$ and vehicle capacity $Q$ (`laya`).

| Max Fleet $|K|$ | Truck Capacity $Q$ | Total Fleet Cap. | Cost / $\Omega$ / Trucks / Washes ($\varepsilon = 50$) | Cost / $\Omega$ / Trucks / Washes ($\varepsilon = 20$) |
| :---: | :---: | :---: | :---: | :---: |
| 4 | 75 | 300 | `Infeasible` ($300 < 400$) | `Infeasible` ($300 < 400$) |
| 6 | 75 | 450 | `709` / `45.36` / `6` trucks / `2` washes | `841` / `13.15` / `6` trucks / `6` washes |
| 4 | 100 | 400 (`0` slack) | `657` / `45.00` / `4` trucks / `2` washes | `705` / `13.46` / `4` trucks / `4` washes |
| 5 | 100 | 500 | `617` / `39.12` / `5` trucks / `3` washes | `695` / `14.20` / `5` trucks / `5` washes |
| 6 | 100 | 600 | `617` / `39.12` / `5` trucks / `3` washes | `695` / `14.20` / `5` trucks / `5` washes |
| 5 | 125 | 625 | **`580`** / `45.42` / `4` trucks / `2` washes | **`619`** / `14.20` / `4` trucks / `4` washes |
