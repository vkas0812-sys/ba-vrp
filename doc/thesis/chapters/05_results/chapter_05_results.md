# Chapter 5 Experimental Design and Benchmark Results Plan

This chapter specifies the computational benchmark protocol designed to evaluate the proposed **Fixed-Station Biosecurity-Aware Vehicle Routing Problem (BA-VRP)** and exact **`A2-Profile`** solver against textbook and key-paper baselines.

## 5.1 Experimental Objectives

All experiments evaluate controlled counterfactuals on frozen regional feed-distribution instances where farm locations, compartment demands, road-access rules, active C&D wash stations ($y_w = \bar{y}$), and SVNS-to-TFN risk inputs are held fixed while varying:

1. **Biosecurity Policy:** Cost-only VRP (`M0`, ex-post risk evaluation), fuzzy-only risk control (`M1`), and full SVNS-to-TFN $\alpha$-cut contamination-memory routing (`M2`).
2. **Exact Bi-Objective Solver (`Exp 2` — `experiments/ba_vrp_benchmark/run_exp2_clean.py`):** Direct head-to-head comparison of **Standard $\varepsilon$-Constraint (`A0`)**, **Wang et al. (2023) Weighted $\varepsilon$-Constraint (`A1`)**, and the proposed **`A2-Profile`** (1-pass C++17 route-skyline + $2^{12}$ bitmask Pareto-profile cover join) across both static-risk ablation and continuous contamination-memory (`laya` scenario) instances.
3. **Fleet & Operational Sensitivity (`Exp 4` — `experiments/ba_vrp_benchmark/exp4_asymmetric_fleet_demo.py`):** Impact of heterogeneous payload classes, tight vehicle availability, farm road-access limits, and $\alpha$-cut conservatism ($\alpha \in [0.50, 0.95]$) on the Price of Biosecurity.

## 5.2 Verification Protocol

Every solution returned by `A0`, `A1`, and `A2-Profile` is independently audited by `experiments/ba_vrp_benchmark/independent_validator.py` (zero solver imports, verified by `6/6` fault-injection tests in `test_validator_fault_injection.py`) confirming exact farm coverage, compartment capacity, hard dirty-depot blocking, active station usage, routing cost, and peak arc risk $\Omega = \max_r \omega_r x_r$.

## 5.3 Summary of Verified Reference Benchmarks

On the canonical 12-farm fixed-station BA-VRP benchmark (`Exp 2`):

- **Static-risk frontier (active stations $W_3, W_{10}$):** **`A2-Profile`** recovers all **`14/14` exact Pareto points in `1.17 s` with `0` MILPs**, achieving a **`50.6×` speedup over `A0`** (`59.2 s`, `3/14` Pareto points on coarse grid) and **`53.2×–56.4×` speedup over Wang et al. (2023) `A1`** (`62.2 s`, `9/14` Pareto points with 11 solver timeouts).
- **Continuous contamination-memory frontier (`laya`, active stations $W_1, W_6, W_8, W_{10}$):** **`A2-Profile`** recovers the full non-dominated frontier with zero $\theta$-scaling distortion (`0.71 s` bitmask cover join; `87.4 s` total fine-grid sweep vs. `147.0 s` and 79 MILPs for `A1`), independently verified at every breakpoint (e.g., optimal cost `473` at $\varepsilon = 50$).
- **Formal Guarantees:** All 22 VRP formulation, fuzzy–neutrosophic, contamination-memory, and `A2-Profile` theorems are machine-checked with `0 sorry` in `lean/BaVrpProofs.lean` (`Lean v4.36.0`).
