# Chapter 5 Experimental Results and Independent Exact Verification

This chapter reports the computational benchmark results for the proposed **Fixed-Station Biosecurity-Aware Vehicle Routing Problem (BA-VRP)** and exact **`A2-Profile`** solver across (i) the canonical 12-farm Chapter 4 benchmark (`Exp 2` and `Exp 4`), (ii) a 30-instance multi-size scaling suite (`n = 12, 16, 20`, including CVRPLIB `XSH` geometries) evaluated with paired nonparametric statistics (Wilcoxon signed-rank tests and rank-biserial effect sizes), and (iii) a **3-Layer Independent Exact Verification Suite** (`Brute-Force Combinatorial Oracle`, `2-Index Arc-Flow MILP`, and `HiGHS Set-Partitioning MILP`).

## 5.1 Experimental Protocol and Verification Guarantees

All experiments evaluate controlled counterfactuals on frozen feed-distribution instances where farm locations, compartment demands, road-access rules, active C&D wash stations ($y_w = \bar{y}$), and SVNS-to-TFN risk inputs are held fixed while comparing:

1. **Standard $\varepsilon$-Constraint (`A0`):** Fixed-grid $\varepsilon$-constraint baseline (`{120, 95, 90, 80, 50, 20, 10}`).
2. **Weighted $\varepsilon$-Constraint (`A1`, Wang et al., 2023):** Adaptive single-MILP-per-step weighted $\varepsilon$-constraint ($\min Z_{\text{cost}} + \theta \Omega$).
3. **Proposed Exact `A2-Profile`:** One-pass C++17 route-skyline filter + symmetry-broken $2^n$ bitmask Pareto-profile cover join (`0` MILPs, zero $\theta$-distortion).

Every reported solution is audited independently from scratch by `experiments/ba_vrp_benchmark/independent_validator.py` (`validate_general_bavrp_solution`, zero solver imports, `6/6` fault-injection tests passing), confirming farm coverage, compartment and heterogeneous fleet capacities, hard dirty-depot blocking, active wash-station usage, routing cost, and peak arc risk $\Omega = \max_r \omega_r x_r$.

## 5.2 Canonical 12-Farm Benchmark (`Exp 2` & `Exp 4`)

On the canonical 12-farm Chapter 4 benchmark (`experiments/ba_vrp_benchmark/run_exp2_clean.py`):

- **Static-risk frontier (active stations $W_3, W_{10}$):** **`A2-Profile`** recovers all **`14/14` exact Pareto points in `1.17 s` with `0` MILPs**, achieving a **`50.6×` speedup over `A0`** (`59.2 s`, `3/14` Pareto points) and **`53.2×–56.4×` speedup over Wang et al. (2023) `A1`** (`62.2 s`, `9/14` Pareto points, 11/14 timeouts).
- **Continuous contamination-memory frontier (`laya`, active stations $W_1, W_6, W_8, W_{10}$):** **`A2-Profile`** recovers the full non-dominated frontier with zero $\theta$-scaling distortion (`0.71 s` bitmask cover join; `87.4 s` total fine sweep vs. `147.0 s` and 79 MILPs for `A1`; optimal cost `473` at $\varepsilon = 50$).
- **Tight & Heterogeneous Fleet Sensitivity (`Exp 4`):** Asymmetric compartment upgrades (e.g., `(30, 30, 45)` vs. symmetric `(35, 35, 35)`) verified by `validate_general_bavrp_solution` quantify how heterogeneous payload allocation preserves biosecurity feasibility under tight truck availability.

## 5.3 Multi-Size Scaling Benchmark (`n = 12, 16, 20`; 30 Instances)

To test generalisation beyond a single benchmark topology, `run_scaling_benchmark.py --tracks fixed` evaluates **30 instances** across three size cohorts (`n12`: 10 uniform/clustered instances; `n16`: 10 instances; `n20`: 10 CVRPLIB `XSH-n20-k4` instances) under a shared 16 s per-instance budget. Table 5.1 summarises runtime, Pareto completeness, and timeout counts, and Table 5.2 reports paired Wilcoxon signed-rank tests.

Table 5.1. Multi-size scaling performance of `A0`, Wang et al. (2023) `A1`, and `A2-Profile` across 30 fixed-station BA-VRP instances (`results/scaling_fixed_runs.csv`).

| Cohort | Algorithm | Complete | Verified | Median Time (s) | IQR (s) | SGM Time (s) | Mean Pareto Pts | Mean Recall | Timeouts |
| :---: | :--- | :---: | :---: | ---: | :---: | ---: | ---: | ---: | ---: |
| `n12` | `A0` | 0/10 | 10/10 | 16.021 | [16.015, 16.024] | 16.022 | 3.10 | 0.0% | 113 |
| `n12` | `A1` | 0/10 | 10/10 | 15.302 | [14.086, 16.021] | 12.635 | 4.60 | 1.1% | 90 |
| `n12` | **`A2-Profile`** | **10/10** | **10/10** | **0.168** | **[0.143, 0.183]** | **0.170** | **9.90** | **100.0%** | **0** |
| `n16` | `A0` | 0/10 | 10/10 | 16.017 | [15.466, 16.026] | 15.787 | 2.70 | 2.9% | 98 |
| `n16` | `A1` | 0/10 | 10/10 | 14.620 | [10.292, 16.025] | 10.755 | 3.90 | 7.1% | 82 |
| `n16` | **`A2-Profile`** | **9/10** | **10/10** | **11.786** | **[8.904, 14.850]** | **11.530** | **11.90** | **90.0%** | **1** |
| `n20` | `A0` | 0/10 | 10/10 | 15.259 | [13.773, 16.014] | 14.395 | 1.70 | 54.5% | 59 |
| `n20` | `A1` | 1/10 | 10/10 | 6.101 | [3.441, 11.069] | 6.009 | 2.10 | 45.5% | 40 |
| `n20` | `A2-Profile` | 0/10 | 10/10 | 16.070 | [16.061, 16.078] | 16.076 | 0.00 | 0.0% | 10 |
| `ALL` | `A0` | 0/30 | 30/30 | 16.015 | [15.370, 16.025] | 15.385 | 2.50 | 19.1% | 270 |
| `ALL` | `A1` | 1/30 | 30/30 | 13.766 | [5.341, 16.016] | 9.396 | 3.53 | 17.9% | 212 |
| `ALL` | **`A2-Profile`** | **19/30** | **30/30** | **11.786** | **[0.190, 16.061]** | **5.302** | **7.27** | **63.3%** | **11** |

Table 5.2. Paired nonparametric Wilcoxon signed-rank tests (`A2-Profile` vs. `A0` and Wang et al., 2023 `A1`).

| Cohort | Metric | Pairwise Comparison | Paired $N$ | W / T / L (`A2`) | Median Speedup / Ratio | Wilcoxon $p$ | Rank-Biserial $r$ |
| :---: | :--- | :--- | :---: | :---: | ---: | ---: | ---: |
| `n12` | Runtime | `A2-Profile` vs. `A0` | 10 | 10/0/0 | **95.15×** | **0.0020** | -1.000 |
| `n12` | Runtime | `A2-Profile` vs. `A1` | 10 | 10/0/0 | **87.09×** | **0.0020** | -1.000 |
| `n12` | Pareto Recall | `A2-Profile` vs. `A1` | 10 | 10/0/0 | 100.0% vs. 1.1% | **0.0020** | -1.000 |
| `n16` | Runtime | `A2-Profile` vs. `A0` | 10 | 9/0/1 | 1.34× | **0.0039** | -0.964 |
| `n16` | Pareto Recall | `A2-Profile` vs. `A1` | 10 | 9/0/1 | 90.0% vs. 7.1% | **0.0039** | -0.964 |
| `ALL` | Pareto Recall | `A2-Profile` vs. `A0` | 30 | 19/2/9 | 63.3% vs. 19.1% | **0.0046** | -0.591 |
| `ALL` | Pareto Recall | `A2-Profile` vs. `A1` | 30 | 19/4/7 | 63.3% vs. 17.9% | **0.0012** | -0.727 |

**Exact Tractability Frontier ($n \le 16$ vs. $n = 20$).** On `n = 12` (`10/10` complete, median `0.168 s`, `87.09×` over `A1`, $p = 0.0020$) and `n = 16` (`9/10` complete, `90.0%` recall vs. `7.1%` for `A1`, $p = 0.0039$), `A2-Profile` dominates both `A0` and `A1` decisively. At `n = 20`, the $2^{20}$ bitmask state space exceeds the 16 s budget (`0/10` completed), cleanly demarcating the exact tractability boundary ($n \le 16$ for exact bitmask join) and motivating column-generation / heuristic fallbacks for larger networks (Chapter 6).

## 5.4 Three-Layer Independent Exact Verification (`EXACT_VERIFICATION_REPORT.md`)

To eliminate any possibility of solver implementation bugs or missed Pareto optima, `run_exact_verification.py --layers oracle arc sp` certifies `A2-Profile` across three fully independent mathematical layers:

1. **Layer 1 — Pure-Python Brute-Force Combinatorial Oracle (`exact_bruteforce_oracle.csv`):** Exhaustively enumerates all feasible routes and all set partitions (no DP, no MILP) across 5 seeded micro-instances (`n = 6, 7`, `W = 2` active wash stations) on both static risk and continuous contamination memory — achieving **`10/10` (`100%`) exact Pareto-frontier agreement**.
2. **Layer 2 — Independent 2-Index Arc-Flow MILP Baseline (`exact_arc_baseline.csv`):** Solves an independent HiGHS 2-index edge-flow MILP (15 s limit) on 10 representative `n = 12, 16` instances at $\varepsilon \in \{50, 20\}$ — confirming **`0` dual-bound contradictions** (`arc_lb <= a2_exact_cost` on all 20/20 cases) and **`9/20` exact `0.00%` certifications**, while `A2-Profile` solves the entire frontier `20×–180×` faster than a single Arc-MILP solve.
3. **Layer 3 — Exact Set-Partitioning MILP Cross-Check (`exact_sp_milp_check.csv`):** Feeds the identical `A2-Profile` skyline route pool into HiGHS Set-Partitioning MILP across all **19 completed `n = 12, 16` instances**, proving **`19/19` (`100%`) exact frontier match (`218/218` Pareto points)** while the C++17 bitmask cover join outperforms HiGHS SP-MILP by a median **`28.20×`** on `n = 12` (up to `61.61×`) and **`13.92×`** on `n = 16` (overall median **`22.94×`**).
4. **Formal Verification (`lean/BaVrpProofs.lean`):** All **22 core VRP, fuzzy–neutrosophic, contamination-memory, and `A2-Profile` theorems** are machine-checked with `0 sorry` in **Lean 4 (`v4.36.0`)**.
