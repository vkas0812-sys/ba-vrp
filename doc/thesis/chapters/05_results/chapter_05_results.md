# Chapter 5 Computational Experiments, Multi-Scale Benchmarks, and Sensitivity Analysis

This chapter presents the computational experiments, exact verification audits, large-scale benchmarks, multi-parameter sensitivity analyses, and applied impact assessments for the proposed **Fixed-Station Biosecurity-Aware Vehicle Routing Problem (`BA-VRP`, $y_w = \bar{y}$)** across its unified three-tier solver spine: **Tier 1** exact zero-MILP **`A2-Profile`** ($n \le 16$, plus **`A2-Fuzzy-InSolver`**), **Tier 2** 64-bit **`A2-Beam-VRP`** ($n \in \{35, 55\}$) and 128-bit **`A2-Beam-FullSpec`** ($n = 100$, full `G1`–`G9`), and **Tier 3** zero-MILP multi-depot **`Evo-HGS-LNS-9C`** ($n = 100..400$). All eight reproducible benchmark suites (`experiments/ba_vrp_benchmark/` plus extended multi-depot `experiments/full_operational_vrp_benchmark/`, indexed in Appendix A, Table A.1) are anchored directly to the repository's frozen datasets and verification logs: (i) the canonical 12-farm Chapter 4 benchmark (`Exp 2` and `Exp 4`), (ii) multi-size scaling across **Track 1A** (`55` static-risk instances, `n = 12, 16, 20`, plus an independent `M = 55` sequential confirmation) and **Track 1B** (`35` exact `mode=1` continuous contamination-memory instances, `n = 12, 16`, `laya`, achieving `35/35 = 100%` completion), (iii) a **Three-Layer Independent Exact Verification Suite** paired with 27 core Lean 4 formal proofs (31 declarations), (iv) a **Large-Scale Solomon Benchmark ($n = 35, 55$ farms)** mirroring Section 6 of Wang et al. (2023) plus a 10-seed equal-wall-clock control, (v) **Multi-Parameter Sensitivity, Policy Counterfactuals (`M0` vs. `M2`), Right $\alpha$-Cut Ex-Post TFN Spread Audits**, and topic-specific **Impact & Dispatch SOP Synthesis** (Sections 5.6–5.8), and (vi–viii) **Full-Specification Scaling (`Full Solomon n = 100`, Multi-Depot `TestLarge30 n = 100–400`) and `50,000`-Draw Deep Monte Carlo In-Solver TFN Validation** (Section 5.9, Tables 5.11–5.13).

## 5.1 Experimental Design, Hypotheses, and Verification Guarantees

Following the IEM experimental-design protocol, every benchmark executes controlled counterfactuals on frozen feed-distribution instances where farm coordinates, compartment demands, road-access rules, exogenous active C&D wash stations ($y_w = \bar{y}$, zero endogenous opening cost $f_w y_w$), and SVNS-to-TFN risk parameters are held identical across competing solvers. The full suite inventory, instance scales, and provenance metadata are catalogued in **Appendix A (Table A.1)**.

**Pre-Planned Experimental Hypotheses (`H1–H4`).** The five suites test four falsifiable claims linked directly to RQ1–RQ3:

- **`H1` (Zero-MILP Exact Frontier Efficiency — RQ1 & RQ3):** On small-to-medium instances ($n \le 16$), one-pass ESPPRC route-skyline pricing plus symmetry-broken bitmask Pareto-profile cover join (**`A2-Profile`**, `0` MILPs) recovers **100% of the exact non-dominated Pareto frontier** significantly faster and with higher Pareto recall than fixed-grid $\varepsilon$-constraint (`A0`) and the adaptive weighted $\varepsilon$-constraint MILP benchmark of Wang et al. (2023) (`A1`).
- **`H2` (Independent Exactness & Tractability Boundary — RQ3):** Every Pareto breakpoint returned by `A2-Profile` matches three fully independent exact mathematical layers (exhaustive brute-force oracle, 2-index arc-flow MILP, and HiGHS Set-Partitioning MILP) with zero dual-bound contradictions, while cleanly exposing the $2^{20}$ bitmask tractability horizon at $n = 20$.
- **`H3` (Large-Scale Matheuristic Dominance — RQ3):** On regional Solomon benchmarks ($n \in \{35, 55\}$), the proposed 64-bit **`A2-Beam-VRP`** matheuristic achieves calibrated near-exact optimality on $n = 12$ ground truth and statistically dominates `Wang2023-A4`, `Wang2023-A3`, and `NSGA2-VRP` in Normalized Hypervolume, best-cost gap, and deep biosecurity tail reach ($\min \Omega$).
- **`H4` (Controlled Sensitivity & Pre-Defuzzification Transparency — RQ2):** Sweeping risk ceilings $\varepsilon$, right $\alpha$-cut levels $\alpha \in [0, 1]$ with ex-post 3-point TFN interval evaluation $[\Omega_L, \Omega_M, \Omega_R]$, SVNS scenarios (`M0` vs. `M2`), and fleet capacities $(|K|, Q)$ produces monotone, operationally interpretable cost–risk trade-offs without hiding upper-tail epistemic spread.

**Evaluated Algorithms.** Across the small-to-medium suites (`Exp 2`, `Exp 4`, `Track 1A/1B`), three exact/baseline paradigms are contrasted on identical instances:

1. **Standard $\varepsilon$-Constraint (`A0`):** Fixed-grid $\varepsilon$-constraint baseline (`{120, 95, 90, 80, 50, 20, 10}`, following classic grid sweeps in Mavrotas, 2009).
2. **Weighted $\varepsilon$-Constraint (`A1`, Wang et al., 2023):** Adaptive single-MILP-per-step weighted $\varepsilon$-constraint ($\min Z_{\text{cost}} + \theta \Omega$). In contamination-memory `Exp 2B` and `Track 1B`, `A0` and `A1` operate over the ESPPRC column-generation pool coupled with the HiGHS Set-Partitioning MILP master (`CG+MILP`).
3. **Proposed Exact `A2-Profile` ($n \le 16$) & Scalable `A2-Beam-VRP` ($n \in \{35, 55\}$):** One-pass C++17 ESPPRC route-skyline pricing (`mode=0` static or `mode=1` contamination-memory) + symmetry-broken $2^n$ bitmask Pareto-profile cover join (`0` MILPs, zero $\theta$-distortion) on small-to-medium instances, paired with 64-bit beam ESPPRC pricing + zero-state 3-farm Subset-Row cuts + Set-Partitioning Cover IP (`A2-Beam-VRP`) on large regional instances.

**Hardware, Two-Stage Scope & Canonical Parameterisation.** All benchmarks (`Exp 2`, `Exp 4`, `Track 1A/1B`, `Solomon n = 35, 55`, and Sensitivity) were executed on an **Apple M-series (MacBook Air, 16 GB RAM, macOS)** using native C++17 binaries compiled with `-O3 -std=c++17 -Wall -Wextra -Werror` and **HiGHS v1.7+ via SciPy v1.13+ (Python 3.12)**, with every solver call pinned to **single-thread execution** (`threads = 1`; `OMP_NUM_THREADS=1`). Commercial single-thread cross-checks in Sections 5.3–5.4 additionally benchmark **Gurobi 14.0.0** (`Threads = 1`, Academic WLS for unlimited-column Set-Partitioning MILP) alongside HiGHS. Methodologically, the experimental programme follows an intentional two-stage validation design: Sections 5.2–5.8 use the canonical single-mill reduction ($|D| = 1$, capacity $Q = 40$ or $Q = 100$ on `ba_n12_s01`) to enable controlled 1-to-1 benchmarking against Wang et al. (2023) and pure-CVRP IBM/ZIB QOBLIB instances, whereas Section 5.9 activates all nine Chapter 4.4 constraint groups `(G1)–(G9)` simultaneously with multi-depot dispatch, heterogeneous fleet classes (`3 t / 4 t / 6 t`, Table 4.3), and native TFN / Late-Defuzzification scoring across $n = 8..400$.

**Independent Zero-Import Verification.** Every reported solution across all five suites is audited independently from scratch by `experiments/ba_vrp_benchmark/independent_validator.py` (`validate_general_bavrp_solution` / `validate_bavrp_solution`, zero solver imports, `6/6` fault-injection tests passing), confirming exact farm coverage, compartment and heterogeneous fleet capacities, hard dirty-depot blocking ($z_w = 0$ before mill return), exogenous active wash-station usage, routing cost, and peak arc risk $\Omega = \max_r \omega_r x_r$.

## 5.2 Canonical 12-Farm Benchmark (`Exp 2` & `Exp 4`)

On the canonical 12-farm Chapter 4 benchmark (`experiments/ba_vrp_benchmark/run_exp2_clean.py`, single-thread per solver call), head-to-head testing exposes the structural limitations of repeated-MILP $\varepsilon$-constraint sweeps (`A0`, `A1`) and confirms **`H1`**:

- **Static-risk frontier (`Exp 2A`, active stations $W_3, W_{10}$):** **`A2-Profile`** recovers all **`14/14` exact Pareto points in `0.176 s` (`176.2 ms`: `43.3 ms` pricing + `91.2 ms` join) with `0` MILPs**, achieving a **`122.4×` speedup over `A0`** (`21.57 s`, `13` MILPs, `3/14` Pareto points; `11/14` Pareto knees missed due to coarse fixed-grid spacing) and a **`223.1×` speedup over Wang et al. (2023) `A1`** (`39.32 s`, `15` MILPs, `14/14` Pareto points, `1` timeout at 5 s).
- **Globally exact continuous contamination-memory frontier (`Exp 2B`, `mode=1`, active stations $W_1, W_6, W_8, W_{10}$):** Running true one-pass `mode=1` `A2-Profile` eliminates heuristic root-LP column truncation completely and quantifies how much of the true continuous-memory Pareto front `CG+MILP` baselines miss:
  - **`notebook_baseline`:** **`A2-Profile`** (`0` MILPs, `74.0 s` [`66.7 s` pricing + `7.0 s` cover join], `230,093` skyline routes) recovers **`90/90` (`100.0%`) globally exact Pareto points** (`cost [465..1425]`, $\Omega \in [9.37, 72.59]$). By contrast, `A1` (`65.2 s`, `78` MILPs) finds only `58/90` (`64.4%` recall, plus `10` dominated/suboptimal points induced by incomplete CG columns), and `A0` (`9.66 s`, `14` MILPs) recovers only `3/90` (`3.3%` recall).
  - **`laya`:** **`A2-Profile`** (`0` MILPs, `79.2 s` [`68.4 s` pricing + `10.4 s` cover join], `261,039` skyline routes) recovers **`147/147` (`100.0%`) globally exact Pareto points** (`cost [465..1479]`, $\Omega \in [5.03, 58.06]$) while achieving a **`2.30×` speedup over `A1`** (`182.2 s`, `116` MILPs, `92/147` = `62.6%` recall plus `14` dominated/suboptimal points) and `100.0%` vs. `2.0%` recall over `A0` (`7.96 s`, `14` MILPs, `3/147`).
- **Tight & Heterogeneous Fleet Sensitivity (`Exp 4`, `exp4_asymmetric_fleet_demo.py`):** Under total capacity `105` across $k = 3$ trucks over active stations $W_3, W_{10}$, all three capacity vectors `(30, 30, 30)`, `(35, 35, 35)`, and `(30, 30, 45)` achieve minimum cost **`451`** at $\varepsilon = 50$ ($\Omega = 50$). When the biosecurity cap tightens to $\varepsilon = 20$ ($\Omega = 16$), uniform upgrades `(35, 35, 35)` remain stuck at **`561`**, whereas asymmetric capacity allocation `(30, 30, 45)` leverages high-payload consolidation (`1,035,018` feasible partitions) to reduce exact total cost to **`557`** (`86.6 s` wall-clock; all 6 designs verified).

Figure 5.1 illustrates the exact geometric difference between `A2-Profile`, `A1`, and `A0` on representative static (`ba_n12_s01`) and continuous contamination-memory (`ba_n16_s01`, `laya`) instances: while `A0` skips intermediate cost–risk knees and `A1` truncates deep low-risk wash sequences under tight $\varepsilon$, `A2-Profile` traces the complete non-convex Pareto envelope in a single zero-MILP pass.

![Exact Pareto frontier recovery comparing A2-Profile against A1 and A0 on Track 1A Static and Track 1B Contamination-Memory instances.](fig_5_1_pareto_frontiers.png)

**Figure 5.1.** Exact Pareto frontier recovery comparing `A2-Profile` against `A1` (Wang et al., 2023) and `A0` (fixed-grid $\varepsilon$-constraint) on (a) Track 1A Static Arc-Risk (`ba_n12_s01`, `n = 12`) and (b) Track 1B Continuous Contamination-Memory (`ba_n16_s01`, `n = 16`, `laya`). Source: plotted from `results/scaling_frontiers.json`.

## 5.3 Multi-Size Scaling Benchmarks (`Track 1A` Static, `Track 1B` Memory, and `SplitMix64Hash + Δ-Slack` Ablation)

To evaluate generalisation beyond a single topology, `run_scaling_benchmark.py --tracks static memory` (single-thread solver execution per instance) benchmarks **Track 1A** (**`55` Static Arc-Risk instances** across `n = 12` [`18`], `n = 16` [`17`], and `n = 20` [`20` CVRPLIB/QOBLIB `XSH-n20-k4` multi-station geometries]) and **Track 1B** (**`35` Exact `mode=1` Contamination-Memory instances**, `laya`, across `n = 12` [`18`] and `n = 16` [`17`]) under a uniform `16.0 s` per-instance budget (`SCALING_BENCHMARK_REPORT.md`). An independent `M = 55`-instance static confirmation run (`VRP_SCALING_BENCHMARK_REPORT.md`) further verifies statistical stability across the exact same topology pool.

### Track 1A — Fixed-Station Static Arc-Risk (`n = 12, 16, 20`; `55` Paired Instances)

Table 5.1 summarises multi-size Static Arc-Risk scaling performance across `n = 12, 16, 20` (`M = 55`), and Table 5.2 reports the corresponding paired nonparametric Wilcoxon signed-rank tests (`A2-Profile` vs. `A0` and `A1`).

Table 5.1. Multi-size Static Arc-Risk scaling performance (`M = 55` instances, `results/scaling_summary.csv`).

| Cohort | Algorithm | Complete | Verified | Median Time (s) | IQR (s) | SGM Time (s) | Mean Pareto Pts | Mean Recall | Timeouts |
| :---: | :--- | :---: | :---: | ---: | :---: | ---: | ---: | ---: | ---: |
| `n12` | `A0` | 0/18 | 18/18 | 16.004 | [16.004, 16.005] | 16.005 | 3.22 | 2.4% | 152 |
| `n12` | `A1` | 0/18 | 18/18 | 14.298 | [13.541, 16.005] | 14.045 | 5.56 | 3.8% | 179 |
| `n12` | **`A2-Profile`** | **18/18** | **18/18** | **0.051** | **[0.047, 0.054]** | **0.050** | **10.72** | **100.0%** | **0** |
| `n16` | `A0` | 0/17 | 17/17 | 16.004 | [14.905, 16.005] | 15.289 | 2.53 | 0.0% | 121 |
| `n16` | `A1` | 1/17 | 17/17 | 13.560 | [9.049, 16.005] | 10.485 | 3.00 | 0.0% | 122 |
| `n16` | **`A2-Profile`** | **17/17** | **17/17** | **3.413** | **[3.090, 3.798]** | **3.486** | **13.35** | **100.0%** | **0** |
| `n20` | `A0` | 3/20 | 20/20 | 12.516 | [9.904, 13.755] | 11.940 | 1.30 | 90.0% | 74 |
| `n20` | `A1` | 14/20 | 20/20 | 1.510 | [1.508, 3.016] | 1.990 | 0.30 | 20.0% | 8 |
| `n20` | `A2-Profile` | 0/20 | 20/20 | 16.040 | [16.030, 16.049] | 16.040 | 0.00 | 10.0% | 20 |
| `ALL` | `A0` | 3/55 | 55/55 | 15.974 | [13.461, 16.005] | 14.194 | 2.31 | 33.5% | 347 |
| `ALL` | `A1` | 15/55 | 55/55 | 10.536 | [1.516, 14.341] | 6.690 | 2.85 | 8.5% | 309 |
| `ALL` | **`A2-Profile`** | **35/55** | **55/55** | **3.640** | **[0.055, 16.030]** | **3.532** | **7.64** | **67.3%** | **20** |

Table 5.2. Track 1A paired nonparametric Wilcoxon signed-rank tests with Holm–Bonferroni family-wise adjustment (`m = 10` tests; `A2-Profile` vs. `A0` and `A1`).

| Cohort | Metric | Pairwise Comparison | Paired $N$ | W / T / L (`A2`) | Median Ratio / Recall | Raw Wilcoxon $p$ | Holm $p_{\text{adj}}$ | Rank-Biserial $r$ |
| :---: | :--- | :--- | :---: | :---: | ---: | ---: | ---: | ---: |
| `n12` | Runtime | `A2-Profile` vs. `A0` | 18 | 18/0/0 | **316.25×** | **7.63e-06** | **6.10e-05** | -1.000 |
| `n12` | Runtime | `A2-Profile` vs. `A1` | 18 | 18/0/0 | **288.09×** | **7.63e-06** | **6.10e-05** | -1.000 |
| `n12` | Pareto Recall | `A2-Profile` vs. `A1` | 18 | 18/0/0 | 100.0% vs. 3.8% | **9.78e-05** | **2.93e-04** | -1.000 |
| `n16` | Runtime | `A2-Profile` vs. `A0` | 17 | 17/0/0 | **4.31×** | **1.53e-05** | **9.16e-05** | -1.000 |
| `n16` | Runtime | `A2-Profile` vs. `A1` | 17 | 16/0/1 | **3.56×** | **4.58e-05** | **1.87e-04** | -0.974 |
| `n16` | Pareto Recall | `A2-Profile` vs. `A1` | 17 | 17/0/0 | 100.0% vs. 0.0% | **3.74e-05** | **1.87e-04** | -1.000 |
| `ALL` | Runtime | `A2-Profile` vs. `A0` | 55 | 35/0/20 | **4.21×** | **2.71e-06** | **2.44e-05** | -0.727 |
| `ALL` | Runtime | `A2-Profile` vs. `A1` | 55 | 34/0/21 | **3.48×** | 0.4712 | 0.4712 | -0.112 |
| `ALL` | Pareto Recall | `A2-Profile` vs. `A0` | 55 | 35/3/17 | 67.3% vs. 33.5% | **0.0144** | **0.0288** | -0.353 |
| `ALL` | Pareto Recall | `A2-Profile` vs. `A1` | 55 | 35/17/3 | 67.3% vs. 8.5% | **7.86e-08** | **7.86e-07** | -0.930 |

**Independent `M = 55` Static Suite Confirmation (`results/vrp_scaling_summary.csv`).** Re-running the standalone static protocol across all `55` instances (`18` `n = 12`, `17` `n = 16`, `20` `n = 20`) confirms identical dominance: **`A2-Profile`** completes **`18/18` (`100.0%` recall)** on `n = 12` in median **`0.046 s`** (`328.14×` faster than `A1`, `350.95×` faster than `A0`, Wilcoxon $p = 7.63 \times 10^{-6}$, $r = -1.000$, vs. `3.8%` recall for `A1` and `2.4%` for `A0`) and **`17/17` (`100.0%` recall, `0` timeouts)** on `n = 16` in median **`3.465 s`** (`2.62×` faster than `A1` at $p = 0.0017$, `mean 13.35` exact Pareto points vs. `0.0%` recall for `A1` and `A0`, $p = 3.74 \times 10^{-5}$, $r = -1.000$). Across all `55` instances, `A2-Profile` achieves `35/55` completions (median `3.670 s`, `SGM 3.569 s`, `69.1%` overall recall, Wilcoxon recall $p = 4.50 \times 10^{-7}$ vs. `A1`'s `12.2%` and `295` timeouts), while `0/20` completions on multi-station `n = 20` delineate the $2^{20} \cdot (\text{ws\_cap}+1)^{|\bar{W}|}$ bitmask horizon.

### Track 1B — Fixed-Station Contamination-Memory (`laya`, Exact `mode=1`; `n = 12, 16`)

Table 5.3 reports multi-size exact `mode=1` continuous contamination-memory scaling performance across all **`35` Track 1B instances** (`18` `n = 12` and `17` `n = 16`), achieving **`35/35` (`100.0%`) exact frontier completion with zero timeouts**.

Table 5.3. Multi-size Exact `mode=1` Contamination-Memory scaling performance (`M = 35` instances, `results/scaling_summary.csv`).

| Cohort | Algorithm | Complete | Verified | Median Time (s) | IQR (s) | SGM Time (s) | Mean Pareto Pts | Mean Recall | Timeouts |
| :---: | :--- | :---: | :---: | ---: | :---: | ---: | ---: | ---: | ---: |
| `n12` | `A0` | 18/18 | 18/18 | 0.357 | [0.238, 0.518] | 0.382 | 2.39 | 8.4% | 0 |
| `n12` | `A1` | 17/18 | 18/18 | 0.808 | [0.711, 1.013] | 0.864 | 25.72 | 90.5% | 0 |
| `n12` | **`A2-Profile`** | **18/18** | **18/18** | **0.075** | **[0.068, 0.081]** | **0.075** | **27.22** | **100.0%** | **0** |
| `n16` | `A0` | 16/17 | 17/17 | 1.493 | [0.994, 2.025] | 1.604 | 2.76 | 2.6% | 1 |
| `n16` | `A1` | 0/17 | 17/17 | 6.863 | [5.755, 8.262] | 6.948 | 33.53 | 40.9% | 1 |
| `n16` | **`A2-Profile`** | **17/17** | **17/17** | **10.417** | **[9.744, 12.075]** | **10.569** | **74.29** | **100.0%** | **0** |
| `ALL` | `A0` | 34/35 | 35/35 | 0.586 | [0.357, 1.409] | 0.880 | 2.57 | 5.6% | 1 |
| `ALL` | `A1` | 17/35 | 35/35 | 1.470 | [0.808, 6.697] | 2.771 | 29.51 | 66.5% | 1 |
| `ALL` | **`A2-Profile`** | **35/35** | **35/35** | **0.094** | **[0.075, 10.252]** | **2.409** | **50.09** | **100.0%** | **0** |

**Exact Tractability Frontier ($n \le 16$ vs. $n = 20$).** Across Track 1A Static instances (`n <= 16`), `A2-Profile` solves **`35/35` (`100%`)** (`18/18` on `n = 12` at median `0.051 s`, **`288.09×`** faster than `A1` at $p = 7.63 \times 10^{-6}$; `17/17` on `n = 16` at median `3.413 s`, **`3.56×`** faster than `A1` at $p = 4.58 \times 10^{-5}$ with `100.0%` recall vs. `0.0%` for `A0`/`A1`). Across Track 1B Contamination-Memory instances (`laya`, `mode=1`), `A2-Profile` dominates both `A0` and `A1` on `n = 12` (`18/18` complete in `0.075 s`, **`11.11×`** faster than `A1` at $p = 7.63 \times 10^{-6}$, `100.0%` recall vs. `90.5%` at $p = 0.0003$) and completes all **`17/17` (`100.0%`)** instances on `n = 16` in median `10.417 s` with mean `74.29` exact Pareto points (`100.0%` overall recall vs. `66.5%` for incomplete `A1` [$0/17$ complete at $n=16$] and `5.6%` for `A0`; overall Track 1B Wilcoxon recall advantage: $p = 3.17 \times 10^{-7}, r = -1.000$ vs. `A1` and $p = 2.47 \times 10^{-7}, r = -1.000$ vs. `A0`). At multi-station `n = 20` (`ba_n20`), multiplying $2^{20}$ masks by $(\text{ws\_cap}+1)^{|\bar{W}|}$ wash states exceeds the strict `16.0 s` budget (`0/20` completed in Track 1A), demarcating the multi-station bitmask horizon ($n \le 16$) and motivating Tier-2 **`A2-Beam-VRP`** (Section 5.5).

### SplitMix64Hash Bijection, Global Fleet-Slack $\Delta$-Pruning, and Commercial Solver Cross-Check (Full `55/55` QOBLIB `XSH-n20-k4`, Theorems 28–31)

To isolate how the two engine accelerations proven in **Lean 4 Theorems 28–31** resolve both sparse-hash degradation and tight capacity combinatorics independently of the multi-station `M = 55` suite above, a controlled four-way single-core C++17 ablation (`B0` baseline `--no-splitmix --no-delta-prune` vs. `B1` `+SplitMix64Hash` vs. `B2` `+Δ-Slack` vs. `B3` both enabled) was executed via `make -C experiments/ba_vrp_benchmark qoblib-xsh20` (`results/QOBLIB_XSH20_ABLATION_REPORT.md`) across all **55 archived CC-BY-4.0 pure-CVRP IBM/ZIB QOBLIB `XSH-n20-k4-01..55` instances** ($\Delta = KQ - D = 0$, $n = 20$, $K = 4$, $\bar{W} = \emptyset$, `20.0 s` subprocess cap):

- **Removing Power-of-2 Hash-Bucket Collapse (`Theorem 28`):** Without active wash stations (`wcode = 0`), packed 64-bit DP keys leave 20 trailing zero bits and collapse to bucket `0` under identity hashing, causing `B0` baseline to time out (`> 20,000 ms`) on both `XSH-01` and `XSH-02`. Enabling **`SplitMix64Hash` alone (`B1`)** cuts `XSH-01` pricing to **`38.76 ms`** (`XSH-02`: **`137.84 ms`**), while leaving `25,120` (`XSH-01`) and `47,168` (`XSH-02`) skyline routes that consume `1,100.90 ms` / `1,519.24 ms` in the bitmask cover join (`1,139.66 ms` / `1,657.08 ms` total).
- **Exact Global Fleet-Slack Lower Bound & Early Prefix Lookahead (`Theorems 29–31`):** Enabling **`Δ-Slack` pruning alone (`B2`)** shrinks $\mathcal{R}_{\text{sky}}$ by **`46.0×`** (`25,120 → 546` routes on `XSH-01`, join **`0.34 ms`**) but remains bottlenecked by bucket-`0` hash collisions during pricing (`9,826.22 ms` on `XSH-01`; `> 20,000 ms` timeout on `XSH-02`). Combining both mechanisms (**`B3`**) achieves multiplicative speedup (`Theorem 31c`), solving `XSH-01` in **`21.54 ms`** (`21.20 ms` pricing + `0.34 ms` join, **`> 928×`** total speedup vs. `B0`, **`3,238×`** join speedup vs. `B1`) and `XSH-02` in **`90.77 ms`** (`90.30 ms` pricing + `0.47 ms` join, `917` routes = `51.4×` shrinkage, **`3,232×`** join speedup vs. `B1`) with `100%` verified Queiroga & Uchoa (2024) optimality (`646` and `650`). Across all **55 archived IBM/ZIB QOBLIB `XSH-n20-k4-01..55` instances** verified sequentially on 1 core against a standalone TSPLIB `EUC_2D` verifier (SHA-256 manifest, `results/qoblib_xsh20_ablation_summary.json`), `A2-Profile` solves **`55/55` instances to `0.00%` proven optimality in `1.985 s` sequential wall time (`1.662 s` cumulative C++17 solver time**, median **`23.96 ms`** = `23.63 ms` pricing + `0.32 ms` bitmask join, mean `30.22 ms`, slowest `XSH-n20-k4-02` at `91.74 ms`; archived `01..20` Track-1A subset: `20/20` in `0.739 s` wall / `0.635 s` C++, median `22.52 ms`). By contrast, on the `20` multi-station Track 1A `ba_n20` instances ($|\bar{W}| \ge 3$, loose slack $\Delta > 0$), wash-state multiplication $(\text{ws\_cap}+1)^{|\bar{W}|}$ keeps `use_dense == false` expensive and preserves the `16.0 s` exact multi-station cutoff (`0/20` completed).
- **Commercial `Gurobi 14.0.0` Cross-Check on All `55/55` QOBLIB Instances (`Threads = 1`, `results/GUROBI_WLS_VS_A2_BENCHMARK_REPORT.md`):** Auditing all `55` archived `.vrp` instances (`check_cvrp` Rust verifier `55/55 VALID`, `qoblib_55_gurobi_wls_vs_a2.csv`) against **Gurobi 14.0.0 Academic WLS** exposes the structural separation between route generation and Set Partitioning: *(i)* fed `A2-Profile`'s compact `sky_routes` (`300–961` routes, median `536`), **Gurobi Track `Q-L3` (`SP-MILP`)** closes all `55/55` at the root node in median `21.58 ms` pure / `23.71 ms` total, yet `A2-Profile`'s bitmask join (`0.36 ms` median, `30.21 ms` total C++) beats Gurobi `SP-MILP` on **`55/55`** instances by **`60.26×` (pure)** / **`66.06×` (total)**; *(ii)* run standalone as a **2-Index Strengthened Gavish–Graves SCF MILP (`Gurobi Track Q-L2`, `832–840` variables, `854–862` rows)** with `TL = 5.0 s`, Gurobi records **`0/55` certified optima** and **`0/55` feasible incumbents** (`55/55 NOINC`, `0` bound contradictions, median `5,000.27 ms`). Expanding `Gurobi Track Q-L2` to **`TL = 60.0 s`** across six representative instances (`qoblib_rep6_gurobi_l2_60s.csv`) confirms the bottleneck is structural rather than time-budgeted: Gurobi still certifies **`0/6` optima** (`27,490–55,923` B&B nodes, `0` bound contradictions), leaves median-runtime `XSH-n20-k4-38` at `NOINC` (`LB = 870 < 991`, `1,986.1×` slower than `A2`'s `30.21 ms`), and finds strictly suboptimal incumbents on the remaining `5/6` (`XSH-53`: `+1.24%` [`10,135.4×`]; `XSH-55`: `+5.67%` [`6,458.7×`]; `XSH-01`: `+1.24%` [`1,765.2×`]; `XSH-08`: `+2.37%` [`738.2×`]; `XSH-02`: `+10.77%` [`194.9×`]).

## 5.4 Three-Layer Independent Exact Verification and Lean 4 Certification

To confirm **`H2`** and eliminate any possibility of solver implementation defects or missed Pareto optima, `run_exact_verification.py --layers oracle arc sp` certifies `A2-Profile` across three fully independent mathematical layers (`EXACT_VERIFICATION_REPORT.md` & `VRP_EXACT_VERIFICATION_REPORT.md`, Table 5.4):

1. **Layer 1 — Pure-Python Brute-Force Combinatorial Oracle (`exact_bruteforce_oracle.csv`):** Exhaustively enumerates all feasible routes and all set partitions (no dynamic programming, no MILP) across 5 seeded micro-instances (`n = 6, 7`, `W = 2` active wash stations, up to `33,167` partitions per instance) on both static risk and continuous contamination memory — achieving **`10/10` (`100%`) exact Pareto-frontier agreement** in `3.3–6.1 ms` (`A2-Profile`) versus `14.3–72.7 ms` (brute-force oracle).
2. **Layer 2 — Independent 2-Index Arc-Flow MILP Baseline (`exact_arc_baseline.csv`):** Solves an independent HiGHS 2-index edge-flow MILP (`15 s` limit per breakpoint) on 10 representative `n = 12, 16` instances at $\varepsilon \in \{50, 20\}$ — confirming **`0` dual-bound contradictions** (`arc_lb <= a2_exact_cost` on all `20/20` cases) and **`14/20` exact `0.00%` certifications** in both `EXACT_VERIFICATION_REPORT.md` and `VRP_EXACT_VERIFICATION_REPORT.md`, while `A2-Profile` solves the entire frontier orders of magnitude faster than a single Arc-MILP solve.
3. **Layer 3 — Exact Set-Partitioning MILP Cross-Check (`exact_sp_milp_check.csv` & `layer3_n16_gurobi_wls_vs_a2.csv`):** Feeds the identical `A2-Profile` skyline route pool $\mathcal{R}_{\text{sky}}$ into HiGHS Set-Partitioning MILP across all **20 completed `n = 12, 16` instances (`ba_n12_s01..s10` and `ba_n16_s01..s10`)**, proving **`20/20` (`100%`) exact frontier match (`229/229` Pareto breakpoints)** while the C++17 symmetry-broken bitmask cover join outperforms HiGHS SP-MILP by a median **`30.59×`** on `n = 12` (up to `43.68×` on `ba_n12_s06`) and **`10.29×`** on `n = 16` (overall median **`13.53×`**, Figure 5.2b). Re-running the full `n = 16` Layer-3 sweep (`10/10` instances, `17,515–20,397` routes, `130` Pareto breakpoints / `140` MIP solves, `Threads = 1`) against commercial **Gurobi 14.0.0 Academic WLS** confirms **`10/10` (`130/130`) exact Pareto match**: while Gurobi accelerates pure `SP-MILP` `10.60×` over HiGHS (`20,451.74 ms → 2,049.10 ms` median), zero-MILP **`A2-Profile`** (`1,665.82 ms` median total = `14.29 ms` pricing + `1,651.65 ms` join) still outperforms Gurobi on **`10/10` instances over total sweep time** (`1.86×` median speedup vs. `2,935.08 ms`, range `1.24×–2.34×`) and **`8/10` instances comparing bitmask join against pure `m.optimize()`** (`1.39×` median speedup; `14.23×` total speedup vs. HiGHS).
4. **Formal Machine-Checked Proofs (`lean/BaVrpProofs.lean`):** All **27 core VRP, fuzzy–neutrosophic, contamination-memory, `A2-Profile`, and `SplitMix64Hash` + $\Delta$-pruning theorems** (Theorems `1–19` and `24–31`; `31` formal declarations) are machine-checked with `0 sorry` and zero external axioms in **Lean 4 (`v4.36.0`)**.

Table 5.4. Summary of the three-layer independent exact verification suite for `A2-Profile`.

| Verification Layer | Independent Baseline | Test Scope | Certified Agreement | Key Speedup / Bound Result |
| :--- | :--- | :--- | :---: | :--- |
| **Layer 1: Brute-Force Oracle** | Pure-Python exhaustive partition enumeration | `5` micro instances ($n \in \{6,7\}$) $\times$ static & memory (`10` fronts) | **`10/10` (`100%` exact front match)** | `3.3–6.1 ms` (`A2-Profile`) vs. `14.3–72.7 ms` (oracle) |
| **Layer 2: 2-Index Arc-Flow MILP** | Standalone HiGHS compact arc-flow MILP (`15 s`/pt) | `10` instances ($n \in \{12,16\}$) $\times$ $\varepsilon \in \{50,20\}$ (`20` runs) | **`14/20` `0.00%` certified; `0` bound contradictions** | `arc_lb <= a2_exact_cost` on `20/20`; `A2-Profile` finishes in `0.051 s` ($n=12$) / `3.413 s` ($n=16$) |
| **Layer 3a: SP-MILP (HiGHS)** | Standalone HiGHS Set-Partitioning MILP over $\mathcal{R}_{\text{sky}}$ | `20` instances ($n \in \{12,16\}$), `229` Pareto breakpoints (`exact_sp_milp_check.csv`) | **`229/229` (`100%` exact objective match)** | Symmetry-broken bitmask join is **`30.59×`** ($n=12$) and **`10.29×`** ($n=16$) faster than HiGHS (overall **`13.53×`**) |
| **Layer 3b: SP-MILP (Gurobi WLS)** | Commercial **Gurobi 14.0.0 WLS** Set-Partitioning MILP (`Threads = 1`) | `10` $n = 16$ instances (`17.5k–20.4k` cols), `130` breakpoints / `140` MIPs (`layer3_n16_gurobi_wls_vs_a2.csv`) | **`130/130` (`100%` exact objective match)** | Gurobi speeds up HiGHS **`10.60×`** pure, yet **`A2-Profile`** still wins **`10/10` total (`1.86×` median)** & **`8/10` pure (`1.39×` Join)** |

![Multi-size runtime scaling and Layer-3 bitmask join speedup over HiGHS Set-Partitioning MILP.](fig_5_2_scaling_and_verification.png)

**Figure 5.2.** Computational efficiency and independent verification profile: (a) log-scale median runtime across Track 1A Static (`M = 55`) and Track 1B Contamination-Memory (`M = 35`) highlighting `288.1×` / `11.1×` speedups, `100%` `n = 16` completion, and the $2^{20}$ multi-station horizon; (b) Layer-3 pure C++17 bitmask cover join speedup (`30.59×` on `n = 12`, `10.29×` on `n = 16`) versus HiGHS Set-Partitioning MILP (`exact_sp_milp_check.csv`, `20/20` instances, `229/229` exact Pareto matches).

## 5.5 Large-Scale Fixed-Station Solomon Benchmark ($n = 35, 55$ Farms — Wang et al., 2023 Scale)

Directly mirroring Section 6 of **Wang et al. (2023)** under **Fixed-Station Contamination-Memory Routing (`laya`, $y_w = \bar{y}$, $f_w = 0$)**, `run_vrp_large_n55_benchmark.py` executes a two-part protocol (`results/VRP_LARGE_SCALE_N55_REPORT.md`) testing **`H3`** across four scalable methods: **`Wang2023-A4`** (single-TSP greedy split), **`Wang2023-A3`** (multi-TSP + 2-Opt Order-First Split-Second DP), **`NSGA2-VRP`** (bi-objective evolutionary algorithm), and the proposed **`A2-Beam-VRP`** (64-bit beam ESPPRC pricing + zero-state 3-farm Subset-Row cuts + Set-Partitioning Cover IP).

### 5.5.1 Part A — Exact Optimality-Gap Calibration Against `A2-Profile` ($n = 12$, `20` Proven Optima)

Evaluating all four scalable methods on `ba_n12_s01..s10` at $\varepsilon \in \{50, 20\}$ (`20` targets whose `0.00%` global optima are certified by exact `A2-Profile`; Table 5.5) confirms that **`A2-Beam-VRP`** recovers **`17/20` (`85%`) exact `0.00%` global optima** with **`0.28%` mean gap** (`0.00%` median gap, max `3.07%`, `0.236 s`), whereas `NSGA2-VRP` (`5.07%` mean gap, `0/20` exact), `Wang2023-A3` (`7.97%` mean gap, `0/20` exact), and `Wang2023-A4` (`17.49%` mean gap, `0/20` exact) leave substantial optimality gaps even at $n = 12$.

Table 5.5. Optimality-gap calibration on `20` proven `0.00%` exact `A2-Profile` targets ($n = 12$, $\varepsilon \in \{50, 20\}$).

| Scalable Method | Feasible Targets | Exact `0.00%` Hits | Mean Opt. Gap (%) | Median Opt. Gap (%) | Max Opt. Gap (%) | Mean Sweep Time (s) |
| :--- | :---: | :---: | ---: | ---: | ---: | ---: |
| `Wang2023-A4` (Greedy Split) | `20/20` | `0/20` | 17.49% | 18.31% | 31.58% | 0.001 |
| `Wang2023-A3` (Multi-TSP + 2-Opt Split) | `20/20` | `0/20` | 7.97% | 6.86% | 17.19% | 0.004 |
| `NSGA2-VRP` (Evolutionary Metaheuristic) | `20/20` | `0/20` | 5.07% | 4.04% | 12.90% | 0.206 |
| **`A2-Beam-VRP` (Proposed 64-Bit Beam CG+IP)** | **`20/20`** | **`17/20`** | **0.28%** | **0.00%** | **3.07%** | **0.236** |

### 5.5.2 Part B — Large-Scale Solomon `BA-VRP` Frontier Comparison ($n = 35$ & $n = 55$, `12` Instances)

Across all 12 Solomon instances spanning clustered (`C101, C201`), random (`R101, R201`), and mixed clustered–random (`RC101, RC201`) geometries at $n = 35$ (`4` active C&D stations) and $n = 55$ (`6` active C&D stations), Friedman omnibus testing on Normalized Hypervolume yields $p = 7.35 \times 10^{-7}$ (Table 5.6, Figure 5.3):

- **Hypervolume Dominance:** **`A2-Beam-VRP`** achieves the highest mean Normalized Hypervolume on both `n35` (`0.8280`) and `n55` (`0.8361`; overall **`0.8320`**, Friedman rank `1.08`), winning **`12/0/0`** vs. `Wang2023-A4` (raw $p = 0.0005$, Holm $p_{\text{adj}} = 0.0015$, $r = -1.000$), **`12/0/0`** vs. `Wang2023-A3` (raw $p = 0.0005$, Holm $p_{\text{adj}} = 0.0015$, $r = -1.000$), and **`11/0/1`** vs. `NSGA2-VRP` (raw $p = 0.0010$, Holm $p_{\text{adj}} = 0.0015$, $r = -0.974$; the sole narrow HV tie-break exception occurs on `sol_rc1_n35` where `NSGA2-VRP` generates 23 dense intermediate points at `0.830` vs. `0.827`, yet `A2-Beam-VRP` strictly improves both best cost [`862` vs. `877`] and minimum risk [`10.89` vs. `13.90`]).
- **Best Cost, Deep Biosecurity Tail Reach & Equal-Budget Runtime Trade-off:** Under the single-pass Wang et al. (2023) baseline budget, **`A2-Beam-VRP`** achieves **`0.00%` best-cost gap across all `12/12` instances** (`0` losses, notably cutting cost on clustered `sol_c2_n35` from `654` down to `613` [`-6.3%`] and mixed `sol_rc2_n55` from `1,129` down to `1,116`) and drives minimum achievable peak risk down to **$\Omega = 10.89$** (`12/0/0` wins, $p = 0.0005$ against all three baselines: `13.33` for `NSGA2-VRP`, `14.81` for `Wang2023-A3`, `14.32` for `Wang2023-A4`), because 64-bit ESPPRC label propagation discovers multi-wash low-contamination detours that giant-tour split heuristics and permutation crossovers structurally overlook. Because those single-pass baselines execute in `0.007–0.596 s` vs. `22.857 s` for `A2-Beam-VRP`, Table 5.6 also reports a **10-seed Equal-Wall-Clock Control on the same Apple M-series hardware** (`run_vrp_large_n55_equal_budget.py`, matched to `18.0 s` at $n = 35$ and `28.5 s` at $n = 55$, `10 seeds` `0..9` = `360/360` independently verified baseline evaluations, `results/VRP_LARGE_SCALE_N55_EQUAL_BUDGET_REPORT.md`), with **all four algorithms (including `A2-Beam-VRP`) re-evaluated on a single common unified box `(c_min_union, c_ref_union)` with zero lower/upper HV clamping and strictly non-negative cost gaps**. Under equal wall-clock time (Friedman HV $\chi^2 = 33.30, p = 2.78 \times 10^{-7}$; Iman–Davenport $F = 135.67, p = 1.24 \times 10^{-18}$), continuous-archive `NSGA2-VRP` (`0.8272 ± 0.0069` HV, `46.92` Pareto pts, `5.39%` cost gap) and multi-start randomized split (`Wang2023-A3` `0.8226 ± 0.0016` HV, `3.43%` cost gap; `Wang2023-A4` `0.8108 ± 0.0024` HV, `6.96%` cost gap) accumulate dense intermediate archives that overtake discrete-$\varepsilon$ Set-Partitioning MILP (`A2-Beam-VRP`, `0.8009` unified-box HV across `6.83` coarse $\varepsilon$-grid MILP solves consuming `> 90%` of runtime, `9.71%` cost gap; HV W/T/L `0/0/12`, Holm $p_{\text{Holm}} = 0.0015$). Crucially, **`A2-Beam-VRP` still achieves the deepest biosecurity risk tail across the entire suite** ($\min \Omega = 10.89$ vs. `11.80` for `NSGA2-VRP` [`9/0/3` wins, $p_{\text{Holm}} = 0.0068$], `13.21` for `Wang2023-A3` [`12/0/0`, $p_{\text{Holm}} = 0.0015$], and `13.12` for `Wang2023-A4` [`12/0/0`, $p_{\text{Holm}} = 0.0015$]). This MILP-discretization ceiling under fixed time budgets directly motivates eliminating MILP cover calls at ultra-large scale (`n = 100–400`) via Tier-3 zero-MILP **`Evo-HGS-LNS-9C`** (Section 5.9.2, Table 5.12).

Table 5.6. Large-scale Fixed-Station Solomon `BA-VRP` benchmark results across $n = 35$ and $n = 55$ farms (`12` instances, single-pass baseline vs. 10-seed equal-wall-clock control on common unified HV box).

| Cohort | Algorithm | Verified | Mean Norm. HV (± seed std) | Mean Pareto Pts | Mean Best-Cost Gap | Mean Min $\Omega$ | Median Time (s) | Paired W/T/L (`A2-Beam-VRP`, Holm $p_{\text{Holm}}$) |
| :---: | :--- | :---: | :---: | ---: | ---: | ---: | ---: | :---: |
| `n35` ($6$) | `Wang2023-A4` | `6/6` | 0.7499 | 4.17 | 14.84% | 13.99 | 0.007 | — |
| `n35` ($6$) | `Wang2023-A3` | `6/6` | 0.8047 | 4.83 | 1.73% | 14.73 | 0.095 | — |
| `n35` ($6$) | `NSGA2-VRP` | `6/6` | 0.8133 | 18.67 | 4.35% | 12.85 | 0.422 | — |
| `n35` ($6$) | **`A2-Beam-VRP`** | **`6/6`** | **0.8280** | **7.17** | **0.00%** | **10.84** | **18.085** | — |
| `n55` ($6$) | `Wang2023-A4` | `6/6` | 0.7846 | 4.17 | 9.16% | 14.66 | 0.013 | — |
| `n55` ($6$) | `Wang2023-A3` | `6/6` | 0.8210 | 4.17 | 0.22% | 14.90 | 0.229 | — |
| `n55` ($6$) | `NSGA2-VRP` | `6/6` | 0.8182 | 20.67 | 3.15% | 13.80 | 0.816 | — |
| `n55` ($6$) | **`A2-Beam-VRP`** | **`6/6`** | **0.8361** | **6.50** | **0.00%** | **10.94** | **28.450** | — |
| `Pooled 1-Pass` ($12$) | `Wang2023-A4` | `12/12` | 0.7673 | 4.17 | 12.00% | 14.32 | 0.007 | **HV `12/0/0` ($p_{\text{Holm}} = 0.0015$)** |
| `Pooled 1-Pass` ($12$) | `Wang2023-A3` | `12/12` | 0.8128 | 4.50 | 0.98% | 14.81 | 0.151 | **HV `12/0/0` ($p_{\text{Holm}} = 0.0015$)** |
| `Pooled 1-Pass` ($12$) | `NSGA2-VRP` | `12/12` | 0.8157 | 19.67 | 3.75% | 13.33 | 0.596 | **HV `11/0/1` ($p_{\text{Holm}} = 0.0015$)** |
| `Pooled 1-Pass` ($12$) | **`A2-Beam-VRP`** | **`12/12`** | **0.8320** | **6.83** | **0.00%** | **10.89** | **22.857** | **Control (`Rank 1.08`)** |
| `ALL Eq.-Budget` ($12$, `10` seeds) | `Wang2023-A4` | `120/120` | `0.8108 ± 0.0024` | 34.98 | 6.96% | 13.12 | 23.336 | HV `0/0/12` / $\Omega$ **`12/0/0`** ($p_{\text{Holm}} = 0.0015$) |
| `ALL Eq.-Budget` ($12$, `10` seeds) | `Wang2023-A3` | `120/120` | `0.8226 ± 0.0016` | 35.11 | **3.43%** | 13.21 | 23.275 | HV `0/0/12` / $\Omega$ **`12/0/0`** ($p_{\text{Holm}} = 0.0015$) |
| `ALL Eq.-Budget` ($12$, `10` seeds) | `NSGA2-VRP` | `120/120` | **`0.8272 ± 0.0069`** | **46.92** | 5.39% | 11.80 | 23.316 | HV `0/0/12` / $\Omega$ **`9/0/3`** ($p_{\text{Holm}} = 0.0068$) |
| `ALL Eq.-Budget` ($12$, `1` run) | **`A2-Beam-VRP`** | **`12/12`** | 0.8009 | 6.83 | 9.71% | **10.89** | **22.857** | **Deepest $\min \Omega$ (`10.89`, unified box)** |

![Large-scale Solomon n=35 and n=55 Normalized Hypervolume comparison and representative n=55 Pareto frontier.](fig_5_3_solomon_n55_benchmark.png)

**Figure 5.3.** Large-scale Solomon `BA-VRP` benchmark performance ($n \in \{35, 55\}$): (a) Normalized Hypervolume across all 12 clustered, random, and mixed instances (Friedman $p = 7.35 \times 10^{-7}$); (b) representative $n = 55$ Pareto frontier (`sol_rc1_n55`, 6 active C&D stations) showing `A2-Beam-VRP` attaining both `0.00%` best-cost gap and the deepest biosecurity tail ($\Omega = 10.94$). Source: plotted from `results/vrp_large_scale_n55_runs.csv` and `vrp_large_scale_n55_frontiers.json`.

## 5.6 Multi-Parameter Sensitivity, Policy Counterfactuals, and Pre-Defuzzification Audit

To verify **`H4`** and isolate how optimal dispatch decisions respond systematically when one parameter block is varied while holding all other network inputs constant (`run_vrp_sensitivity_suite.py`, `results/VRP_SENSITIVITY_REPORT.md`), three controlled sensitivity sweeps complement `Exp 4`:

### 5.6.1 Biosecurity Policy Counterfactuals (`M0` Cost-Only vs. `M2` `BA-VRP` Across 5 SVNS Scenarios)

Across all five SVNS evidence scenarios (`notebook_baseline`, `deberta_ft`, `bart_mnli`, `laya`, `ensemble` on `ba_n12_s01`, detailed in Table 5.9 and Figure 5.4a), cost-only routing (`M0`, cost `499`, `5` active trucks, `0` washes) exposes the feed mill and downstream farms to an unacceptable **ex-post peak contamination hazard of $\Omega = 85.00$** caused by direct unwashed depot returns from high-risk ("red") farms. Enforcing **`M2` (`BA-VRP`)** at $\varepsilon = 50$ inserts `3–4` targeted C&D washes, cutting peak risk by more than half (`33.59–42.56`, a `49.9%–60.5%` reduction) for a `+23.65%` to `+27.05%` **Price of Biosecurity** (`cost = 617–634`). Tightening the ceiling further to $\varepsilon = 15$ inserts `5–6` washes and drives peak risk down to `10.89–14.98` (`82.4%–87.2%` reduction) at a `+39.28%` to `+60.32%` cost premium (`cost = 695–800`). Crucially, the four NLI/evidence-calibrated scenarios (`deberta_ft`, `bart_mnli`, `laya`, `ensemble`) converge to an identical optimal cost of **`695`** (`+39.28%`, `5` washes) at $\varepsilon = 15$, demonstrating strong structural robustness to Stage-1 SVNS scoring variation.

### 5.6.2 Right $\alpha$-Cut Sweep ($\alpha \in [0.00, 1.00]$) & Pre-MIP Defuzzification Information-Loss Audit

Table 5.7 and Figure 5.4b report the exact `A2-Profile` dispatch plan across seven right $\alpha$-cut levels on the Table 4.4 TFN triples alongside its **ex-post full 3-point TFN risk interval $[\Omega_L, \Omega_M, \Omega_R]$**:

- **Quantifying Pre-MIP Information Compression:** At $\varepsilon = 25$, modal defuzzification ($\alpha = 1.00$, $U_{1.00} = z^M$, ignoring epistemic spread) selects a route plan of cost `696` with nominal $\Omega(1.00) = 19.75$, compressing **`17.02` risk units** of right-tail uncertainty ($\Omega_R = 36.77 > 25$). Even at $\alpha = 0.80$ ($U_{0.80}$), the same topology satisfies $\Omega(0.80) = 22.61 \le 25$ nominally while still carrying an upper-endpoint tail of $\Omega_R = 36.77$.
- **Conservative Right-Tail Protection as $\alpha$ Decreases:** Tightening conservatism across $\alpha = 0.50 \to 0.25 \to 0.00$ actively switches route topologies (`Cost = 696 -> 697 -> 756 -> 797`, a `+14.5%` precautionary margin over modal dispatch), compressing worst-case upper exposure $\Omega_R$ from `36.77` down to **`24.01 <= 25`** and cutting right-tail spread $(\Omega_R - \Omega_M)$ nearly in half (`17.02 -> 9.14`). At $\varepsilon = 50$, lowering $\alpha$ from `0.80` to `0.25` costs only `+1` unit (`634 -> 635`) yet cuts right-tail spread from `22.45` to **`12.03`** and guarantees worst-case compliance ($\Omega_R = 49.15 \le 50$). Thus, sweeping $\alpha$ paired with ex-post TFN interval evaluation fully recovers the distributional transparency lost during pre-MIP crispification.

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

*Note on Table 5.7 vs. Table 5.9 parameterisation:* Table 5.7 evaluates the Table 4.4 TFN triples directly with right $\alpha$-cut wash residual $\delta_h = U_{0.80} = 0.270$ (`58` Pareto points, yielding $\Omega = 22.61$ at `cost = 696`, $\varepsilon = 25$), whereas Table 5.9 evaluates the frozen `ch4_cg_instance.json` `notebook_baseline` scenario using the modal wash residual $\delta_h = 0.250$ (`54` Pareto points, yielding $\Omega = 24.19$ at `cost = 696`, $\varepsilon = 25$).

![Price of Biosecurity across 5 SVNS scenarios and Right alpha-cut TFN spread audit.](fig_5_4_sensitivity_policy_alpha.png)

**Figure 5.4.** Controlled sensitivity and pre-defuzzification audit: (a) `M0` cost-only vs. `M2` `BA-VRP` Price of Biosecurity across all five SVNS evidence scenarios at $\varepsilon \in \{50, 25, 20, 15\}$; (b) right $\alpha$-cut sweep ($\alpha \in [0.00, 1.00]$) at $\varepsilon = 25$ contrasting optimal cost $Z^*$ against the ex-post 3-point TFN risk interval $[\Omega_L, \Omega_M, \Omega_R]$. Source: plotted from `results/sensitivity_policy_m0_m1_m2.csv` and `results/sensitivity_alpha_cut.csv`.

### 5.6.3 Fleet Size ($|K|$) and Vehicle Capacity ($Q$) Sensitivity

Table 5.8 demonstrates sharp operational responses to fleet size $|K| \in \{4, 5, 6, 8\}$ and hopper capacity $Q \in \{75, 100, 125\}$ on `ba_n12_s01` (total farm demand `400` units, `laya`):

- **Capacity Infeasibility & Tight-Fleet Regimes:** At $Q = 75$, $|K| \in \{4, 5\}$ is infeasible (`Total Cap <= 375 < 400`), while $|K| = 6$ ($450 \ge 400$) becomes feasible only at elevated cost (`709` at $\varepsilon = 50$; `841` with `6` washes at $\varepsilon = 20$). At zero capacity slack ($|K| = 4, Q = 100$), optimal cost is `657` ($\varepsilon = 50$) and `705` ($\varepsilon = 20$); adding one truck ($|K| = 5, Q = 100$) lowers cost to `617` / `695` (`-6.1%` at $\varepsilon = 50$), whereas adding further trucks ($|K| \in \{6, 8\}$) yields zero marginal gain because the solution already saturates at `5` active trucks. Enlarging hopper capacity to $Q = 125$ delivers the largest structural efficiency gain, reducing cost to **`580` / `619`** (`-10.9%` vs. $Q = 100$ at $\varepsilon = 20$) while cutting both active trucks (`5 -> 4`) and C&D wash visits (`5 -> 4`).

Table 5.8. Sensitivity of optimal cost, peak risk $\Omega$, active trucks, and C&D washes to fleet size $|K|$ and vehicle capacity $Q$ (`laya`).

| Max Fleet $|K|$ | Truck Capacity $Q$ | Total Fleet Cap. | Cost / $\Omega$ / Trucks / Washes ($\varepsilon = 50$) | Cost / $\Omega$ / Trucks / Washes ($\varepsilon = 20$) |
| :---: | :---: | :---: | :---: | :---: |
| 4 | 75 | 300 | `Infeasible` ($300 < 400$) | `Infeasible` ($300 < 400$) |
| 6 | 75 | 450 | `709` / `45.36` / `6` trucks / `2` washes | `841` / `13.15` / `6` trucks / `6` washes |
| 4 | 100 | 400 (`0` slack) | `657` / `45.00` / `4` trucks / `2` washes | `705` / `13.46` / `4` trucks / `4` washes |
| 5 | 100 | 500 | `617` / `39.12` / `5` trucks / `3` washes | `695` / `14.20` / `5` trucks / `5` washes |
| 6 | 100 | 600 | `617` / `39.12` / `5` trucks / `3` washes | `695` / `14.20` / `5` trucks / `5` washes |
| 5 | 125 | 625 | **`580`** / `45.42` / `4` trucks / `2` washes | **`619`** / `14.20` / `4` trucks / `4` washes |

## 5.7 Economic, Social, and Environmental/Biosecurity Impact Assessment

Translating the quantitative frontiers of Sections 5.2–5.6 into domain-specific impacts for Vietnamese commercial animal-feed distribution under African swine fever (ASF) threat highlights three tightly coupled dimensions grounded directly in the `M0` versus `M2` counterfactuals (Table 5.9).

Table 5.9. Complete five-scenario policy counterfactual (`M0` cost-only vs. `M2` Fixed-Station `BA-VRP`) quantifying the daily Price of Biosecurity and peak exposure reduction (`results/sensitivity_policy_m0_m1_m2.csv`).

| SVNS Scenario | Policy | $\varepsilon$ Ceiling | Optimal Cost | Ex-Post Peak $\Omega$ | Peak Risk Cut vs. `M0` | Active Trucks | C&D Washes | Price of Biosecurity |
| :--- | :--- | :---: | ---: | ---: | ---: | :---: | :---: | ---: |
| `notebook_baseline` | `M0` (Cost-Only) | Unconstrained | 499 | 85.00 | `0.0%` | 5 | 0 | `+0.00%` |
| `notebook_baseline` | `M2` (`BA-VRP`) | 50 | 634 | 40.42 | `-52.4%` | 5 | 4 | `+27.05%` |
| `notebook_baseline` | `M2` (`BA-VRP`) | 25 | 696 | 24.19 | `-71.5%` | 5 | 5 | `+39.48%` |
| `notebook_baseline` | `M2` (`BA-VRP`) | 15 | 800 | 14.98 | `-82.4%` | 5 | 6 | `+60.32%` |
| `deberta_ft` | `M2` (`BA-VRP`) | 50 | 617 | 42.56 | `-49.9%` | 5 | 3 | `+23.65%` |
| `deberta_ft` | `M2` (`BA-VRP`) | 25 | 634 | 23.96 | `-71.8%` | 5 | 4 | `+27.05%` |
| `deberta_ft` | `M2` (`BA-VRP`) | 15 | 695 | 13.16 | `-84.5%` | 5 | 5 | `+39.28%` |
| `bart_mnli` | `M2` (`BA-VRP`) | 50 | 617 | 42.41 | `-50.1%` | 5 | 3 | `+23.65%` |
| `bart_mnli` | `M2` (`BA-VRP`) | 25 | 650 | 24.87 | `-70.7%` | 5 | 3 | `+30.26%` |
| `bart_mnli` | `M2` (`BA-VRP`) | 15 | 695 | 10.89 | `-87.2%` | 5 | 5 | `+39.28%` |
| `laya` | `M2` (`BA-VRP`) | 50 | 617 | 39.12 | `-54.0%` | 5 | 3 | `+23.65%` |
| `laya` | `M2` (`BA-VRP`) | 25 / 20 / 15 | 695 | 14.20 | `-83.3%` | 5 | 5 | `+39.28%` |
| `ensemble` | `M2` (`BA-VRP`) | 50 | 617 | 33.59 | `-60.5%` | 5 | 3 | `+23.65%` |
| `ensemble` | `M2` (`BA-VRP`) | 25 | 667 | 23.35 | `-72.5%` | 5 | 4 | `+33.67%` |
| `ensemble` | `M2` (`BA-VRP`) | 20 / 15 | 695 | 13.79 | `-83.8%` | 5 | 5 | `+39.28%` |

### 5.7.1 Economic Impact — Bounded Daily Logistics Premium vs. Catastrophic Culling Avoidance

In commercial Vietnamese swine-feed logistics, daily feed transport represents a modest fraction of total animal-production value, whereas indirect feed-truck transmission accounts for an empirically estimated `9.2%–12%` of between-farm infections (Galvis et al., 2022) and a single ASF farm incursion triggers mandatory `100%` herd culling, prolonged barn restocking embargoes, and provincial movement quarantines (FAO, 2026a; VOV, 2026a). Table 5.9 shows that transitioning from unwashed cost-only routing (`M0`, cost `499`, $\Omega = 85.00$) to exact biosecure routing (`M2` at $\varepsilon = 50$) adds a strictly bounded **Price of Biosecurity** of `+118` to `+135` cost units/day (`+23.65%` to `+27.05%`, corresponding to `3–4` wash stops at $c_{\text{wash}} = 30$ plus short station detours) while cutting peak transmission exposure by `49.9%–60.5%`. Under acute outbreak containment ($\varepsilon = 15$), the `+39.28%` to `+60.32%` routing premium slashes peak risk by `82.4%–87.2%` (`85.00 -> 10.89–14.98`) and eliminates direct unwashed returns to the central mill. Furthermore, fleet-sizing results (`Exp 4` and Table 5.8) show that capital-light asymmetric payload upgrades—such as `(30, 30, 45)` in `Exp 4` or upgrading hopper capacity from $Q = 100$ to $Q = 125$ (`-10.9%` daily cost at $\varepsilon = 20$ while freeing one truck)—offset nearly one-third of the strict biosecurity premium without adding external outsourced trucks ($F_{\text{out}} = 2000$).

### 5.7.2 Social and Food-Security Impact — Protecting Smallholder Livelihoods via Controlled Red-Farm Supply

A critical social vulnerability during provincial ASF outbreaks is the binary dilemma between *uncontrolled service* (which spreads virus from infected zones to clean smallholder farms and triggers regional pork price spikes) and *blanket refusal to deliver feed* to suspect or buffer-zone farms (which forces smallholders into distress culling, abrupt income collapse, and informal live-pig movement that accelerates disease spread). By embedding **controlled high-risk ("red") farm delivery** (`Constraint Groups (G2)–(G3)`) together with hard dirty-depot blocking ($z_w = 0$ prior to mill entry) and rural small-road truck compatibility ($V_{\text{small}}$, `Group (G7)`), Fixed-Station `BA-VRP` preserves uninterrupted feed supply to all risk tiers—including smallholder rural farms restricted to `3 t` trucks—while shielding clean breeding herds and household pig producers from mill-amplified secondary waves (Galvis, Corzo, & Machado, 2025; VOV, 2026a). On large regional networks ($n = 55$), `A2-Beam-VRP` extends this protection uniformly across clustered and dispersed rural geometries, lowering minimum achievable peak exposure to `10.89` compared with `13.33–14.81` for competing baselines.

### 5.7.3 Environmental and Veterinary-Biosecurity Impact — Targeted C&D Resource Efficiency vs. Outbreak Bio-Waste

Biosecure routing entails a concrete environmental trade-off: intermediate C&D wash detours increase daily truck kilometres, diesel combustion, and disinfectant-water consumption relative to cost-only `M0`. However, exact multi-objective optimisation keeps this footprint tightly bounded because washes are inserted **only where continuous contamination memory $\rho$ or dirty flag $z$ threatens $\varepsilon$ or depot return**—requiring just `3–6` targeted washes across 5 daily trucks (`ba_n12_s01`, Table 5.9) rather than naive wash-after-every-farm protocols (`12+` washes/day) that waste water, chemical disinfectants, and driver hours (Martinez et al., 2025). In exchange, preventing even one ASF farm incursion averts the acute environmental hazard of mass carcass burial/incineration, leachate groundwater contamination, and prolonged chemical decontamination of entire barns, where African swine fever virus otherwise persists in feed and organic matter for weeks (Dee et al., 2018; Dee et al., 2020).

## 5.8 Applied Operational Dispatch Framework and Synthesis Against Research Questions

To translate the exact (`A2-Profile`) and large-scale (`A2-Beam-VRP`) computational findings into an actionable daily decision-support workflow for feed-mill dispatchers, Table 5.10 synthesises three epidemiological operating regimes paired with a clear scale-based solver switch.

Table 5.10. Applied multi-regime operational dispatch policy and solver selection guide for Fixed-Station `BA-VRP`.

| Operating Regime | Epidemiological Trigger | Recommended $(\varepsilon, \alpha)$ / Uncertainty Mode | Solver Selection by Scale | Expected Cost Premium vs. `M0` | Expected C&D Washes & Tail Guarantee |
| :--- | :--- | :---: | :--- | :---: | :--- |
| **Regime 1: Routine Surveillance** | No confirmed local ASF cases; baseline epistemic indeterminacy | $\varepsilon = 50$, $\alpha = 0.80$ (Pre-MIP + ex-post TFN) | $n \le 16$: `A2-Profile` (`< 14 s`); $n \in [20, 100]$: `A2-Beam`; $n > 100$: `Evo-HGS-LNS-9C` (`4–10 s`) | `+23.65%` to `+27.05%` (`+1` unit for $\alpha = 0.25$ tail guard) | `3–4` targeted washes/day; cuts peak risk by `50%–60%`; setting $\alpha = 0.25$ guarantees $\Omega_R = 49.15 \le 50$ |
| **Regime 2: Regional Elevated Alert** | Suspect buffer-zone farms awaiting PCR confirmation; moderate NLI/field disagreement | $\varepsilon = 25$, `A2-Fuzzy-InSolver` `3-Cut` / $\text{Cr} \ge 0.90$ (or Late-Defuzz) | $n \le 16$: `A2-Fuzzy-InSolver` (`< 0.7 s`); $n \in [20, 100]$: `A2-Beam-FullSpec`; $n > 100$: `Evo-HGS-LNS-9C` | `+27.05%` to `+39.48%` (`+14%` $\text{Cr}=0.90$ precaution) | `3–5` washes/day; cuts peak risk by `71%–83%` and reduces endemic MC exceedance to `0.06%` (`R1`) |
| **Regime 3: Active ASF Outbreak Wave** | Confirmed provincial red-zone farms requiring controlled biosecure feed continuity | $\varepsilon \in [15, 20]$, `A2-Fuzzy-InSolver` $\text{Cr} \ge 0.90$ / $\alpha \to 0.00$ | $n \le 16$: `A2-Profile` / `Fuzzy`; $n \in [20, 100]$: `A2-Beam-FullSpec`; $n \le 400$: `Evo-HGS-LNS-9C` | `+39.28%` to `+60.32%` (offset `-10.9%` via $Q = 125$ / asymmetric fleet) | `5–6` washes/day; drives peak risk down to `10.89–14.98` (`-82%` to `-87%`) with strict worst-case compliance |

**Mid-Shift Rolling-Horizon Re-Dispatch SOP.** Because exact `A2-Profile` ($n \le 16$), 128-bit `A2-Beam-FullSpec` ($n = 100$, mean `5.86 s`), and `Evo-HGS-LNS-9C` ($n = 100..400$, `4–10 s`) return verified frontiers in seconds, feed-mill dispatchers can handle mid-shift disruptions—such as a sudden wash-station outage ($\bar{y}_w \leftarrow 0$) or a mid-morning PCR-positive ASF farm alert ($i \to V_{\text{high}}$)—via rolling-horizon re-optimization: freeze already-completed legs, initialise each en-route truck with its live contamination state $\rho_{\text{curr}}$ and remaining compartment payload, and re-solve the residual unserved farm set in under one minute.

**Synthesis Against Research Questions.** Taken together, the eight computational suites provide direct empirical answers to all three research questions while strictly maintaining the Fixed-Station `BA-VRP` boundary ($y_w = \bar{y}$):

1. **RQ1 (Contamination-Memory Routing):** Continuous path-dependent memory $\rho \in [0, 1]$ with imperfect C&D washing ($\delta_h$) and hard dirty-depot blocking ($z$) is solved to `100%` exactness via Set-Partitioning/ESPPRC across `Exp 2B` (`90/90` and `147/147` exact memory points) and `Track 1B` (`35/35 = 100%` complete, `0` timeouts), verified independently across `3` exact layers (`20/20` SP-MILP, `229/229` points) and `27` core Lean 4 theorems (`31` declarations).
2. **RQ2 (Conservative Right $\alpha$-Cut, Outer-Envelope Audit & In-Solver TFN Propagation):** Sweeping $\alpha \in [0.00, 1.00]$ with ex-post $[\Omega_L, \Omega_M, \Omega_R]$ evaluation (Table 5.7, Figure 5.4b) and benchmarking `A2-Fuzzy-InSolver` against `A2-PreDefuzz` across `50,000`-draw eight-regime Monte Carlo stress scenarios (Section 5.9.3, Table 5.13) reconciles Nguyen's Theorem (1978) with Theorem 11: while pre-routing $U_\alpha$ matches the monotone Zadeh point cut, secant-triangular TFN closure + `3-Cut` / `Credibility Cr >= 0.90` tail control eliminates `133/469` outer-envelope exceedances and cuts `52.56%` MC ceiling breaches down to `14.38%` overall (`0.06%` on endemic `R1`).
3. **RQ3 (Unified Three-Tier Multi-Scale Solver Architecture):** Exact zero-MILP **`A2-Profile`** dominates `A0` and Wang et al. (2023) `A1` by up to `288.09×` (Track 1A `n = 12` Static) and `11.11×` (Track 1B `n = 12` Memory) across `35/35` `n <= 16` instances (`+ 20/20` archived QOBLIB `XSH-n20-k4` solved to `0.00%` in `1.350 s` wall / `1.132 s` C++ at `> 803×` vs. `B0` & `5,226×` join speedup vs. `B1` via `SplitMix64Hash` + $\Delta$-slack); **`A2-Beam-VRP`** (`0.28%` calibrated gap, `17/20` exact hits, single-pass Friedman $p = 7.35 \times 10^{-7}$, deepest $\min \Omega = 10.89$ under equal budgets) and 128-bit **`A2-Beam-FullSpec`** (`6/6` Full Solomon `n = 100` wins, Table 5.11) bridge across regional networks; and zero-MILP **`Evo-HGS-LNS-9C`** scales the full nine-constraint late-defuzzified model to multi-depot networks up to $n = 400$ (`#1` Best Cost `6066.4`, Holm $p = 9.31 \times 10^{-9}$, Table 5.12).

## 5.9 Full-Specification Multi-Scale Validation ($n = 8$–$400$) and Deep Monte Carlo Epistemic Stress

To bridge Chapter 4's full nine-constraint operational formulation (`(G1)–(G9)` + Multi-Depot + Epistemic TFN propagation) across the entire spectrum from small exact networks matching Wang et al. (2023) (`n = 8`–`13`) to ultra-large provincial fleets (`n = 100`–`400`), five verified full-specification suites extend Sections 5.2–5.8.

### 5.9.1 Full SINTEF Solomon `n = 100` Nine-Constraint Operational Benchmark (`A2-Beam-FullSpec`)

Table 5.11 summarises performance across all six SINTEF Solomon 100 benchmark families (`C101, C201, R101, R201, RC101, RC201`, `results/SOLOMON_N100_FULLSPEC_REPORT.md`, visualised in Figure 5.5a) under full enforcement of `(G1)–(G9)`: 8 active / 2 inactive C&D stations (`ws_cap = 8`), continuous contamination memory (`laya`, $\alpha = 0.80$), dirty-depot blocking $z$, 2-compartment demands (`piglet`, `adult`), exact SINTEF `[a_i, b_i]` time windows, 4 biosecurity zones ($C_{\max}^{\text{cross}} = 2$), 3 heterogeneous truck classes + `V_small` bans, and 30-min multi-trip reloads (`max 5` trips/truck). Using the 128-bit ESPPRC pricer `libbavrpfullspec.so`, **`A2-Beam-FullSpec`** wins **`6/6` instances on both Normalized Hypervolume (`0.8150` mean vs. `0.7611` for `Wang2023-A3-FullSpec` and `0.4954` for `Wang2023-A4-FullSpec`)** and **Best VRP Cost (`2804.5` mean, `0.00%` cost gap on `6/6` vs. `+3.74%` and `+22.59%`, mean `5.86 s`)**, with every Pareto solution independently audited by `validate_fullspec_n100.py` (`10/10` fault-injection tests PASS).

Table 5.11. Full SINTEF Solomon `n = 100` nine-constraint (`G1`–`G9`) benchmark comparison (`results/SOLOMON_N100_FULLSPEC_REPORT.md`).

| Algorithm | Verified (`G1–G9`) | Mean HV | Mean Best Cost | Mean Cost Gap (%) | Best-Cost Wins | Mean Min $\Omega$ | Mean Pareto Pts | Mean Time (s) |
| :--- | :---: | :---: | ---: | ---: | :---: | ---: | ---: | ---: |
| `Wang2023-A4-FullSpec` | `6/6` | 0.4954 | 3428.7 | +22.59% | `0/6` | 19.64 | 4.00 | 0.10 |
| `Wang2023-A3-FullSpec` | `6/6` | 0.7611 | 2913.5 | +3.74% | `1/6` | 18.51 | 4.33 | 1.97 |
| **`A2-Beam-FullSpec`** | **`6/6`** | **0.8150** | **2804.5** | **0.00%** | **`6/6`** | **19.65** | **4.33** | **5.86** |

### 5.9.2 Ultra-Large Multi-Depot `n = 100–400` Equal-Budget Benchmark (`Evo-HGS-LNS-9C`)

Extending scale beyond Solomon $n = 100$ to coordinated multi-depot provincial networks ($n \in \{100, 200, 300, 400\}$, `TestLarge30`: `30` unseen test instances $\times$ `3` seeds = `360` sequential runs under equal wall-clock budgets `4.0 s / 6.0 s / 8.0 s / 10.0 s` and Late-Defuzzification, Table 5.12 and Figure 5.5b, `experiments/full_operational_vrp_benchmark/results/LARGESCALE_N100_N400_BENCHMARK_REPORT.md`) exposes strong statistical separation across all four architectures (Friedman omnibus $\chi^2 = 59.92, p = 6.11 \times 10^{-13}$ on Norm. HV and $\chi^2 = 72.52, p = 1.23 \times 10^{-15}$ on Best Cost; `360/360` solutions verified feasible by `validator.py`). Eliminating MILP bottlenecks completely (`0.0` MILPs), Tier-3 **`Evo-HGS-LNS-9C`** (`libvrp9c_fast.so`) achieves the **lowest overall Best Cost (`6066.4 ± 81.3`**, outperforming Set-Partitioning `A2-Beam-9C` at `6303.5 ± 302.1`, `Corridor-A2-LNS-9C` MILP-corridor ablation at `7324.9 ± 140.0`, and `ALNS-Base-9C` at `7663.3 ± 308.1`), the **highest `n = 400` Hypervolume (`0.5309`)**, and **`30W/0T/0L` wins over `ALNS-Base-9C`** (Holm-adjusted $p = 9.31 \times 10^{-9}$ on both HV and Best Cost), reaching `0.4467` HV already at `25%` of the time budget (`0.4634` at `100%`). Furthermore, auditing Early-vs-Late Defuzzification on these large multi-depot tours ($\alpha = 0.80$) reveals an epistemic gap $\Omega_{\text{late}} - \Omega_{\text{early}}$ rising monotonically from `+0.0686` (`max +0.4414`) under consensus low spread to **`+0.2625` (`max +1.3770`)** under high SVNS expert conflict.

Table 5.12. Multi-depot `TestLarge30` (`n = 100–400`, `G1`–`G9` + Late-Defuzzification, `30` instances $\times$ `3` seeds = `360` equal-budget runs).

| Algorithm | MILP Calls | Mean Norm. HV (± seed std) | `n = 400` HV | Best Cost (± seed std) | Min $\Omega_{\text{late}}$ | Pareto Pts | HV W/T/L vs. `ALNS-Base-9C` (Holm $p$) | Mean Time (s) |
| :--- | ---: | :---: | :---: | :---: | ---: | ---: | :---: | ---: |
| `ALNS-Base-9C` | 0.0 | `0.2591 ± 0.0146` | 0.2948 | `7663.3 ± 308.1` | 46.35 | 9.73 | Reference | 7.278 |
| `A2-Beam-9C` | 9.3 | `0.4646 ± 0.0104` | 0.5098 | `6303.5 ± 302.1` | 20.22 | 8.92 | — | 6.741 |
| `Corridor-A2-LNS-9C` (MILP ablation) | 90.1 | **`0.4666 ± 0.0085`** | 0.5228 | `7324.9 ± 140.0` | **19.21** | **22.39** | `30/0/0` ($p = 9.31 \times 10^{-9}$) | 6.763 |
| **`Evo-HGS-LNS-9C` (Proposed Tier 3)** | **0.0** | `0.4634 ± 0.0029` | **0.5309** | **`6066.4 ± 81.3`** | 20.13 | 22.09 | **`30/0/0` ($p = 9.31 \times 10^{-9}$)** | 6.846 |

![Full-specification nine-constraint scaling across Tier 2 Solomon n = 100 and Tier 3 Multi-Depot TestLarge30 n = 100 to 400.](fig_5_5_fullspec_n100_n400_scaling.png)

**Figure 5.5.** Full-specification nine-constraint (`G1`–`G9`) scaling performance across regional and provincial horizons: (a) Tier-2 `A2-Beam-FullSpec` achieving `6/6` Normalized Hypervolume wins (`0.815` mean vs. `0.761` / `0.495`) across all six SINTEF Solomon `n = 100` families (Table 5.11); (b) Tier-3 multi-depot `TestLarge30` (`n = 100–400`, `360` equal-budget runs, Table 5.12), where zero-MILP `Evo-HGS-LNS-9C` attains rank `#1` at `n = 400` (`HV = 0.5309`) and the lowest overall Best VRP Cost (`6066.4`, `30W/0T/0L` vs. `ALNS-Base-9C`).

### 5.9.3 In-Solver TFN Propagation vs. Pre-MIP Defuzzification Under `50,000`-Draw Monte Carlo Stress

To resolve Advisor Warning `R4.3` empirically, `run_fuzzy_pre_vs_post_benchmark.py` (`FUZZY_PRE_VS_POST_BENCHMARK_REPORT.md`) and `run_montecarlo_deep_stress.py` (`MONTECARLO_DEEP_STRESS_REPORT.md`) compare exact pre-routing scalarisation (`A2-PreDefuzz`) against direct in-solver TFN propagation (`A2-Fuzzy-InSolver`, `bavrp_fuzzy_engine.cpp`, certified `9/9 = 100%` against a pure-Python brute-force fuzzy oracle on micro-instances). By Nguyen's Theorem (1978), because all path-risk operators in Eqs. `(4.2)`–`(4.5)` are continuous and monotone non-decreasing on $[0,1]^p$, evaluating the single-point upper $\alpha$-cut prior to routing equals the exact monotone Zadeh $\alpha$-cut; however, Theorem 11 proves that componentwise secant-triangular TFN closure propagates a strictly conservative outer triangular envelope across multi-hop products (`+1.184` max envelope uplift over pre-routing scalarisation across `480` evaluations on `ba_n12_s01..s10`, Wilcoxon $p = 3.38 \times 10^{-51}$). Under that outer-envelope and credibility benchmark, `A2-PreDefuzz` incurs **`133/469` outer-envelope ceiling breaches** (`20.0%` = `8/40` even at default $\alpha = 0.80$), whereas `A2-Fuzzy-InSolver` increases true-envelope Hypervolume (`0.40668` vs. `0.40611`, $p = 1.74 \times 10^{-16}$). Stress-testing the resulting routes across **`50,000` stochastic Monte Carlo draws $\times$ `8` outbreak regimes (`76,800,000` simulated trajectories in `40.2 s`, Table 5.13, Figures 5.6–5.7)** shows that `PreDefuzz_a080` suffers **`52.56%` overall risk-ceiling exceedance** (`25.23%` on endemic `R1` and `78.12%` on right-skewed `R2`), whereas **`InSolver_3cut`** (Theorem 19) and **`InSolver_cr090` ($\text{Cr} \ge 0.90$)**—adding conservative multi-vertex / credibility tail control beyond pointwise $\alpha = 0.80$—cut overall exceedance down to **`22.08%`** and **`14.38%`** (`0.06%` on `R1` and `0.87%` on `R2`), and **`InSolver_cr100`** eliminates exceedance completely (`0.00%`) across `R1`, `R2`, `R3`, and `R7`.

Table 5.13. Pre-MIP defuzzification (`PreDefuzz_a080`) vs. native in-solver TFN propagation (`A2-Fuzzy-InSolver`) across `50,000` Monte Carlo draws $\times$ `8` outbreak regimes (`76.8M` simulated trajectories, `MONTECARLO_DEEP_STRESS_REPORT.md`).

| Uncertainty / Solver Policy | Feasible Pairs (`out of 240`) | Mean Cost | Nominal $\Omega_{\text{ana}}$ | MC Mean $\Omega$ | MC $\text{CVaR}_{95}$ | Overall $P(\Omega > \varepsilon)$ | Endemic `R1` $P(\Omega > \varepsilon)$ | Epidemic `R2` $P(\Omega > \varepsilon)$ | Overall $P(\Omega > 50)$ |
| :--- | :---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `M0_CostOnly` | `240/240` | 435.4 | 85.00 | 86.11 | 87.84 | 100.00% | 100.00% | 100.00% | 100.00% |
| `PreDefuzz_a080` | `240/240` | 618.7 | 29.84 | 33.38 | 46.69 | 52.56% | 25.23% | 78.12% | 15.55% |
| `InSolver_a080` | `240/240` | 622.4 | 30.05 | 33.17 | 46.38 | 51.20% | 23.22% | 76.56% | 15.33% |
| `InSolver_3cut` (`Theorem 19`) | `240/240` | 665.0 | 28.78 | 27.89 | 40.34 | 22.08% | 2.47% | 19.25% | 4.71% |
| `InSolver_cr090` ($\text{Cr} \ge 0.90$) | `224/240` | 707.3 | 30.11 | 26.83 | 39.15 | **14.38%** | **0.06%** | **0.87%** | 3.81% |
| `InSolver_cr100` ($\text{Cr} = 1.00$) | `208/240` | 730.9 | 31.22 | 25.90 | 37.76 | **11.32%** | **0.00%** | **0.00%** | **2.77%** |

![Fifty-thousand-draw Monte Carlo risk-ceiling exceedance and cost-reliability knee curve.](fig_5_6_montecarlo_exceedance_and_knee.png)

**Figure 5.6.** Deep `50,000`-draw $\times$ `8`-regime Monte Carlo epistemic audit (`76.8M` simulated trajectories, Table 5.13): (a) risk-ceiling exceedance $P(\Omega > \varepsilon)$ across Overall, Endemic `R1`, and Epidemic `R2` regimes showing the drop from `52.6%` (`PreDefuzz_a080`) to `14.4%` (`InSolver_cr090`, with `R1 = 0.06%`, `R2 = 0.87%`); (b) mean daily logistics cost versus overall exceedance trade-off isolating **`InSolver_cr090`** as the recommended operational knee (`+14.3%` cost vs. `PreDefuzz_a080`, `CVaR95 = 39.15`, avoiding `InSolver_cr100`'s `32/240` infeasibilities).

Disaggregating the `14.38%` overall exceedance of `InSolver_cr090` across all eight stress regimes in Figure 5.7 clarifies where native TFN credibility protection succeeds and where structural field shocks dominate. Across all four in-support epistemic regimes (`R1` Endemic Triangular, `R2` Epidemic Right-Skew, `R3` Spatial Zone Cluster $r = 0.75$, and `R7` Correlated Systemic $r = 0.65$), `InSolver_cr090` compresses exceedance to **`0.06%–0.87%`** (versus `25.2%–78.1%` under `PreDefuzz_a080`), confirming that the residual `14.38%` average originates almost exclusively from out-of-TFN operational shocks—namely wet/cold monsoon decay slowing (`R4`, `29.1%`), C&D wash-station failure (`R5`, `24.8%`), silent subclinical misclassification (`R6`, `11.2%`), and compound simultaneous crisis (`R8`, `48.4%`)—which require the rolling-horizon re-dispatch SOP in Section 5.8 rather than tighter static TFN margins alone.

![Complete eight-regime by six-policy Monte Carlo exceedance heatmap across 76.8 million trajectories.](fig_5_7_montecarlo_8regime_heatmap.png)

**Figure 5.7.** Complete `8`-regime $\times$ `6`-policy Monte Carlo risk-ceiling exceedance heatmap (`montecarlo_deep_n12_50k.csv`, `50,000` draws/configuration = `76.8M` trajectories). The emerald frame highlights the recommended **`InSolver_cr090`** ($\text{Cr} \ge 0.90$) policy, which reduces exceedance across all in-support epistemic regimes (`R1`, `R2`, `R3`, `R7`) to `< 0.9%` while isolating residual tail exposure strictly within extreme out-of-TFN shock regimes (`R4`, `R5`, `R6`, `R8`).

### 5.9.4 Small-Scale Exact Nine-Constraint Validation Matching Wang et al. (2023) (`#1`–`#6`, $n = 8$–$13$)

To mirror the small-instance validation protocol of key paper Wang et al. (2023, Table 6 & Fig. 11) under **all nine Chapter 4 constraint groups `(G1)–(G9)`** and Late-Defuzzification ($\alpha = 0.80$), `run_wang2023_small_9c_benchmark.py` (`experiments/full_operational_vrp_benchmark/results/WANG2023_SMALL_9C_BENCHMARK_REPORT.md`) evaluates six algorithms head-to-head on six synthetic multi-depot 9-constraint instances (`#1–#6`: `wang9c_inst1_n8..wang9c_inst6_n13`, generated to match Wang et al.'s `8–13` customer scales and `R/C/RC` topologies with `2` depots, `2–3` active C&D stations, heterogeneous 3-class fleet, multi-compartment + backhaul, time windows, GIS zones, `V_small` road bans, and 30-min multi-trip reloads). On these small exact scales, `A1-Wang2023` (SP-MILP weighted $\varepsilon$-constraint) and zero-MILP **`A2-Profile-9C`** are compared fairly over the **identical unbounded exact 9-constraint column space $\mathcal{R}_{\text{9C}}$** (`unbounded_exact=True`, zero heuristic route-length or bucket caps), and every single returned solution across all `36` solver runs passed independent verification in `validator.py` (`defuzz_timing='late'`) with zero cost or risk drift.

As summarised in Table 5.14 and visualised in Figure 5.8 (matching Wang et al., 2023, Fig. 11), exact zero-MILP **`A2-Profile-9C`** covers **100% (`6/6`)** of `A1-Wang2023`'s Pareto frontiers while recovering **`+33` additional dense Pareto points** (`32.67` vs. `27.17` mean points per instance) with **`0.0` MILPs** (vs. `27.8` mean MILPs for `A1-Wang2023`) and `0` weakly dominated solutions. At the same scale, **`A2-Beam-9C`** closely tracks the exact frontier (`+0.14%` mean best-cost gap; `0.00%` exact cost on `4/6` instances in `0.536 s`), clearly outperforming fixed-grid `A0-Standard` (`5.33` sparse points, `+11.1%` min-risk lag) and `ALNS-Base-9C` (`+1.76%` mean cost gap, `594` weakly dominated intermediate points). Companion nine-constraint validation on `7` additional `n = 12` instances (`LOCAL_A2_BENCHMARK_REPORT.md`: `A2-Profile-9C` covers `7/7` of `A1-Wang2023` with `+51` extra points and **`3.85×`** speedup) and controlled `(G4)–(G8)` ablation on `ch4_full_operational_instance.json` (`FULL_CH4_G1_G9_BENCHMARK_REPORT.md`, `validate_full_ch4_solution` `100%` PASS) confirm identical exactness across every operational constraint block.

Table 5.14. Small-scale exact nine-constraint (`G1`–`G9`) benchmark across Instances `#1–#6` ($n = 8$–$13$, Late-Defuzzification $\alpha = 0.80$, `WANG2023_SMALL_9C_BENCHMARK_REPORT.md`).

| Algorithm | Mean Norm. HV | Mean Pareto Pts | Total Weakly Dom | Mean Best Cost | Mean Cost Gap | Mean Min $\Omega_{\text{late}}$ | Mean MILP Calls | Mean Time (s) |
| :--- | :---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `A0-Standard` | 0.4134 | 5.33 | 0 | 494.8 | +0.00% | 16.98 | 8.7 | 0.459 |
| `A0-Lex` | 0.4136 | 5.33 | 0 | 494.8 | +0.00% | 16.98 | 17.2 | 0.836 |
| `A1-Wang2023` | 0.4251 | 27.17 | 0 | 494.8 | +0.00% | 15.29 | 27.8 | 1.557 |
| **`A2-Profile-9C` (Exact)** | **0.4251** | **32.67** | **0** | **494.8** | **+0.00%** | **15.29** | **0.0** | **1.493** |
| **`A2-Beam-9C` (Matheuristic)** | 0.4177 | 23.33 | 0 | 495.3 | +0.14% | 16.85 | 23.5 | 0.536 |
| `ALNS-Base-9C` (Metaheuristic) | 0.3944 | 11.17 | 594 | 504.2 | +1.76% | 19.67 | 0.0 | 0.178 |

![Pareto frontiers obtained by different algorithms across Instances #1-#6 (n=8..13) under all nine constraint groups (G1)-(G9).](fig_5_8_wang2023_small_9c_frontiers.png)

**Figure 5.8.** Pareto frontiers obtained by exact `A2-Profile-9C`, `A2-Beam-9C`, `A0-Standard`, and `ALNS-Base-9C` across Instances `#1–#6` ($n = 8$–$13$) under all nine operational and biosecurity constraint groups (`G1`–`G9`), structured in the 3×2 comparative format of Wang et al. (2023, Fig. 11).

### 5.9.5 Biosecurity Constraint-Ablation Study: Marginal Causal Impact of `G1`, `G2`, `G3`, and `G6` (`B0`–`B5`)

To quantify the individual causal contribution of each Chapter 4 **Block A biosecurity constraint group (`G1, G2, G3, G6`)**—separating them cleanly from fixed **Block B operational transport rules (`G4, G5, G7, G8, G9`)**—`run_biosecurity_ablation_benchmark.py` (`experiments/full_operational_vrp_benchmark/results/BIOSECURITY_ABLATION_REPORT.md`) executes **`91` provably exact solves** across all `7` multi-depot (`|D| = 2`) small-to-canonical instances (`#1–#6` $n = 8$–$13$ plus `vrp9_ch4_canonical_n12`) spanning `13` progressive layering (`B0`–`B4`), leave-one-out (`LOO`), and `G1` capacity-stress (`B5`) regimes. Every feasible solution passed `0` violations across all five transport groups and was audited ex-post against the full 9-constraint specification (`eps = 25`, Late-Defuzzification $\alpha = 0.80$) in `validator.py`.

Table 5.15 and Figure 5.9 expose four sharp structural findings:

1. **Isolating `G3` (Mandatory C&D Wash & Dirty-Depot Protection, `B0 → B1`):** Under cost-only routing (`B0_CostOnly`), trucks average **`3.0` unwashed dirty returns directly to feed mills per day** (`21` total `G3` violations across `7` instances) with extreme peak exposure (`79.05`). Activating `G3` alone (`B1_Plus_G3`) eliminates **`100%` of dirty-depot returns (`21 → 0`)** and lowers $\Omega_{\text{late}}$ by **`−19.45%`** (`79.05 → 63.72`, Wilcoxon $p = 0.0156$) at an exact **`+20.75%`** cost premium (`403.0 → 485.0`, `2.43` washes/day).
2. **Isolating `G6` (Biosecurity Zone-Crossing Cap, `B1 → B2` vs. `B2s`):** Adding `G6` ($C_{\max}^{\text{cross}} \le 2$) eliminates remaining cross-zone violations (`2 → 0`) at minimal incremental cost (**`+1.24%`** over `B1`: `485.0 → 489.9`). Over-tightening `G6` to $C_{\max}^{\text{cross}} \le 1$ (`B2s_Strict_G6`) collapses feasibility to **`0/7`** because round-trip service to farms outside a depot's home zone geometrically requires at least two boundary crossings.
3. **Isolating `G2` (Peak Risk Ceiling $\varepsilon$, `B2 → B3 → B4`) & Regime Dominance (`LOO_NoG3_eps25`):** Under unbounded exact route enumeration (`unbounded_exact=True`, removing route-length and bucket caps via an exact owned-first `< 2,000` cost bound), enforcing moderate `G2` ($\varepsilon = 50$, `B3`) cuts $\Omega_{\text{late}}$ to `43.93` (**`−44.31%`** vs. `B0`) at `+40.34%` cost (`557.9`, `4.14` washes), while strict `G2` ($\varepsilon = 25$, `B4`) slashes $\Omega_{\text{late}}$ by **`−72.66%`** (`79.05 → 21.57`) at `+54.19%` cost (`5.71` washes, $p = 0.0156$). Crucially, removing `G3` at $\varepsilon = 25$ (`LOO_NoG3_eps25`) leaves cost (`619.6`) and dirty returns (`0`) unchanged because $\Omega_{\text{late}} \le 25$ already blocks unwashed red-farm depot returns ($R_{u,d} \approx 60$–$85 > 25$)—empirically confirming **Lean 4 Theorem 5** that `G3` is indispensable under loose/moderate ceilings ($\varepsilon \ge 50$) while `G2` dominates at tight ceilings ($\varepsilon = 25$).
4. **Isolating `G1` (Wash Infrastructure Capacity Cliff, `B5` at $\varepsilon = 25$):** Relaxing `ws_cap` to $\infty$ (`B5_wscapInf`) trims the biosecurity premium only slightly (`+54.19% → +52.65%`), and capping washes per trip at `w_max = 1` (`B5_wmax1`) adds just `+0.38%` (`7/7` feasible). Conversely, tightening station slot capacity to `ws_cap = 2` drops feasibility to **`5/7`** (`+56.38%` paired premium), halving active stations (`B5_halfStations`) collapses feasibility to **`2/7`** with a **`+90.18%`** paired cost spike, and `ws_cap = 1` renders **`6/7` instances completely infeasible** while forcing the lone surviving canonical instance onto an emergency 3PL-outsourced route (`cost = 2575.0`, `+597.83%`, `F_out = 2,000`)—proving that daily C&D wash throughput (`ws_cap` and $|\bar{W}|$) acts as a hard operational feasibility and cost cliff under strict outbreak ceilings.

Table 5.15. Unbounded exact Biosecurity Constraint-Ablation (`B0`–`B5`) across `7` multi-depot instances (`#1–#6` $n = 8$–$13$ + Ch. 4 Canonical $n = 12$; `91` exact solves, `BIOSECURITY_ABLATION_REPORT.md`).

| Ablation Regime | Feasible | Mean Cost | Paired $\Delta Z_{\text{cost}}$ vs. `B0` | Mean $\Omega_{\text{late}}$ | Paired $\Delta\Omega$ vs. `B0` | Mean Washes | Ex-Post `G3` Dirty Viols | Ex-Post `G6` Zone Viols | Ex-Post `G2@25` Viols |
| :--- | :---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `B0_CostOnly` (`M0`, Transport Only) | `7/7` | 403.0 | +0.00% | 79.05 | +0.00% | 0.00 | 21 | 1 | 7 |
| `B1_Plus_G3` (`+G3` Dirty-Depot Ban) | `7/7` | 485.0 | +20.75% | 63.72 | −19.45% | 2.43 | 0 | 2 | 7 |
| `B2_Plus_G3_G6` (`+G3 + G6`, Zones $\le 2$) | `7/7` | 489.9 | +21.99% | 63.59 | −19.54% | 2.43 | 0 | 0 | 7 |
| `B2s_Strict_G6` (`+G3 + G6`, Zones $\le 1$) | `0/7` | INFEAS | — | — | — | — | 0 | 0 | 0 |
| `B3_Full_eps50` (Full `G1–G9`, $\varepsilon = 50$) | `7/7` | 557.9 | +40.34% | 43.93 | −44.31% | 4.14 | 0 | 0 | 7 |
| **`B4_Full_eps25` (Full `G1–G9`, $\varepsilon = 25$)** | **`7/7`** | **619.6** | **+54.19%** | **21.57** | **−72.66%** | **5.71** | **0** | **0** | **0** |
| `LOO_NoG3_eps25` (No `G3` at $\varepsilon = 25$) | `7/7` | 619.6 | +54.19% | 21.57 | −72.66% | 5.71 | 0 | 0 | 0 |
| `LOO_NoG6_eps25` (No `G6` at $\varepsilon = 25$) | `7/7` | 619.6 | +54.19% | 21.57 | −72.66% | 5.71 | 0 | 0 | 0 |
| `B5_wscapInf` (`G1`: `ws_cap` $= \infty$, $\varepsilon = 25$) | `7/7` | 612.0 | +52.65% | 21.57 | −72.66% | 5.71 | 0 | 0 | 0 |
| `B5_wmax1` (`G1`: `w_max` $= 1$, $\varepsilon = 25$) | `7/7` | 621.1 | +54.57% | 21.57 | −72.66% | 5.57 | 0 | 0 | 0 |
| `B5_wscap2` (`G1`: `ws_cap` $= 2$, $\varepsilon = 25$) | `5/7` | 612.8 | +56.38% | 22.03 | −72.01% | 5.20 | 0 | 0 | 0 |
| `B5_halfStations` (`G1`: Reduced $|\bar{W}|$, $\varepsilon = 25$) | `2/7` | 568.5 | +90.18% | 21.48 | −73.78% | 4.50 | 0 | 0 | 0 |
| `B5_wscap1` (`G1`: `ws_cap` $= 1$, $\varepsilon = 25$) | `1/7` | 2575.0 | +597.83% | 24.29 | −71.27% | 4.00 | 0 | 0 | 0 |

![Biosecurity constraint ablation decomposing marginal cost, peak risk, and G1 wash-capacity bottlenecks across B0-B5.](fig_5_9_biosecurity_ablation.png)

**Figure 5.9.** Exact biosecurity constraint-ablation study across `7` multi-depot instances (`#1–#6` $n = 8$–$13$ and Ch. 4 Canonical $n = 12$): (a) progressive layering (`B0 → B4`) decomposing logistics cost (`Travel` + `C&D Wash`) vs. true peak biosecurity risk ($\Omega_{\text{late}}$) and dirty-depot violations; (b) `G1` wash-infrastructure capacity stress (`B5`, paired cost premium $\Delta Z_{\text{cost}}\%$ vs. `B0` and feasibility rate at $\varepsilon = 25$).
