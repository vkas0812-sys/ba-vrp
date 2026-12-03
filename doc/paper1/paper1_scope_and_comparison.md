# Paper 1 & Master's Thesis — Biosecurity-Aware Vehicle Routing Problem (`BA-VRP`)

> **Working Title:** *A Fuzzy–Neutrosophic Biosecurity-Aware Vehicle Routing Problem with Continuous Contamination Memory and Exact Zero-MILP Pareto-Profile Decomposition*  
> **Companion Extension (Paper 2 — Endogenous C&D Location-Routing):** [`vkas0812-sys/ba-lrp`](https://github.com/vkas0812-sys/ba-lrp) (`BA-LRP`, `A2-CG-SR` & `A2-CG-Beam`)

---

## 1. Problem Boundary: Fixed-Station Biosecure VRP ($y_w = \bar{y}$)

In **Paper 1 & Master's Thesis (`BA-VRP`)**, active cleaning-and-disinfection (C&D) wash stations are fixed exogenously across the provincial feed-delivery zone ($y_w = \bar{y}$), isolating the daily operational dispatch problem with zero facility-opening variables. This clean boundary yields:

1. **Zero-MILP Exact Separability (`A2-Profile`):** Because routes do not compete for endogenous binary station-opening budgets, the bi-objective frontier ($\min \sum c_r x_r$ vs. $\min \max_r \omega_r x_r$) decomposes into a one-pass C++17 ESPPRC contamination-memory skyline filter followed by a symmetry-broken bitmask Pareto-profile cover join (`0` MILP calls, zero $\theta$ perturbation distortion).
2. **Zero Key-Paper Overlap with Companion Paper 2 (`BA-LRP`):** All three core Key Papers of `BA-VRP` are strictly **fixed-facility VRP** models (`LRP = --`):
   - **Key Paper 1 — Domain Biosecurity Feed VRP:** **[56] Raba et al. (2022)**, *INFORMS Journal on Applied Analytics* (`raba2022digital`)
   - **Key Paper 2 — Bi-Objective Min–Max Risk VRP & Exact $\varepsilon$-Constraint:** **[26] Wang et al. (2023)**, *Expert Systems with Applications* (`wang2023routing`)
   - **Key Paper 3 — Neutrosophic–Fuzzy Multi-Objective VRP:** **[38] Ghosh & Roy (2023)**, *Applied Soft Computing* (`ghosh2023closed`)

*(By contrast, endogenous daily station activation $y_w \in \{0,1\}$ in `vkas0812-sys/ba-lrp` is positioned separately against **Oppen et al., 2010**, **Mohammadi et al., 2020**, and **Zhao et al., 2025**).*

---

## 2. Head-to-Head VRP Key-Paper Comparison (`Table 2.2`)

Standalone publication-grade LaTeX source: [`doc/thesis/chapters/02_related_works/table_2_2_key_paper_comparison.tex`](../thesis/chapters/02_related_works/table_2_2_key_paper_comparison.tex).

| Criterion | **Key Paper 1:** Raba et al. (2022), *INFORMS JAA* | **Key Paper 2:** Wang et al. (2023), *ESWA* | **Key Paper 3:** Ghosh & Roy (2023), *Appl. Soft Comput.* | **Paper 1 / Thesis (`BA-VRP` — Fixed-Station Biosecure VRP)** |
| --- | --- | --- | --- | --- |
| **Problem Class** | Rich animal-feed VRP (fixed feed mills; single objective) | Bi-objective Max-Risk VRP (fixed multi-disposal centres) | Multi-objective closed-loop waste VRP under neutrosophic fuzzy sets | **Bi-objective Fixed-Station Biosecurity-Aware VRP ($y_w = \bar{y}$ active C&D stations)** |
| **Decision-Maker & Domain** | Commercial animal-feed producer (325 farm bins, Spain & UK) | Municipal medical-waste collection operator | Municipal closed-loop waste-management operator | **Vietnamese animal-feed producer serving a multi-depot provincial zone under ASF threat** |
| **Network & Fleet Structure** | Multi-depot; heterogeneous multi-compartment fleet; farm access rules | Multiple fixed disposal centres; homogeneous fleet; single trip | Multi-depot closed-loop pickup/delivery; homogeneous fleet | **Multi-depot ($|D| \ge 1$); heterogeneous multi-compartment / multi-trip fleet ($n \in \{12,16,20,35,55\}$); hard access rules** |
| **Stage 1 — Uncertainty & Risk Input** | IoT bin sensors + stochastic demand forecast (no disease score) | Deterministic parameters (no uncertainty layer) | Neutrosophic hesitant-fuzzy sets $(T,I,F)$ on cost, demand & risk | **SVNS $(T,I,F)$ across 5 scenarios (`baseline`, `laya`, `bart_mnli`, `deberta_ft`, `ensemble`) $\to$ TFN $\to$ right $\alpha$-cut $U_\alpha = z^R - \alpha(z^R - z^M)$** |
| **Facility Setting** | Fixed feed mills (no C&D wash stations) | Fixed disposal centres (exogenous) | Fixed depots / processing centres (no C&D LRP) | **Fixed active C&D wash stations ($y_w = \bar{y}$); zero overlap with endogenous Paper 2 (`BA-LRP`, $y_w \in \{0,1\}$)** |
| **Routing Formulation** | Rich arc-based MCVRP with visiting-order constraints | Two-commodity arc-flow VRP with load-dependent risk | Compact arc-based multi-objective VRP MILP | **Set-Partitioning route master ($x_r$) + C++17 ESPPRC contamination-memory pricing ($n \le 62$, vs. 52%–87% arc-MIP gaps)** |
| **Biosecurity & C&D Mechanism** | Static farm visiting-order rule (high-concern last); no C&D wash | None (infectious risk from traffic incident along arcs) | None (no vehicle contamination state or wash station) | **Continuous memory $\rho \in [0,1]$: start $0.15$, farm $\rho \oplus s = s+(1-s)\rho$, decay $e^{-0.005 d_{ij}}$, imperfect C&D $\delta_h \rho$, dirty-flag $z$** |
| **Primary Cost Objective** | Delivery tariff & transport cost (single objective) | Transportation & vehicle operating cost | Total routing & closed-loop handling cost | **Total route travel, on-route wash, and vehicle dispatch cost ($\sum c_r x_r$)** |
| **Risk Objective & Metric** | None (biosecurity enforced only via visit order) | **Min-Max** peak infectious exposure (S–I incident engine) | **Min-Sum** aggregate transport risk (+ carbon emissions) | **Min-Max peak arc biosecurity risk $\Omega = \max_r \omega_r x_r$ where $R_{ij}(r) = 100\,\rho_{\text{in}}\,g_j\,\mathrm{Sus}_j$ (catastrophe avoidance)** |
| **Multi-Objective & Multi-Scale Solver** | Biased-randomised 2-phase simheuristic (no exact bound) | Weighted $\varepsilon$-constraint (`A1`, exact small) + $O(mn^4)$ split (`A2`/`A3`) | Neutrosophic Goal Programming (`NGP` compromise MILP; misses non-convex knees) | **Exact `A2-Profile` (`0` MILPs; `14/14` Static in `0.176 s` [`223.1×`], `147/147` Memory [`2.30×`]) + 64-bit `A2-Beam-VRP` on Solomon $n \in \{35,55\}$ ($p = 7.35 \times 10^{-7}$)** |
| **Formal & Exact Verification** | Industrial pilot validation (Spain & UK) | Numerical benchmark & case instances | Numerical case study across fuzzy/NGP variants | **22 Lean 4 (`v4.36.0`) theorems (`0 sorry`) + 3-layer exact suite (brute-force, arc-MILP, SP-MILP `28.5×` join) + 40-ref Q1/Q2 SSOT** |
| **Evaluation & Sensitivity** | Real-world feed-replenishment KPIs | Cost–risk frontier; load & disposal-site sensitivity | Truth, indeterminacy & falsity aspiration-weight sensitivity | **`Exp 2` (Static & `mode=1` Memory), Track 1A/1B scaling ($n \in \{12,16,20\}$), Solomon $n \in \{35,55\}$, `Exp 4`, policy `M0/M2` & $\alpha \in [0,1]$ TFN spread** |

---

## 3. Reproducible Fixed-Station BA-VRP Benchmark Suites

- **Canonical `Exp 2` & `Exp 4` (`run_exp2_clean.py`, `exp4_asymmetric_fleet_demo.py`):** Exact Pareto frontier comparison (`A0` vs. Wang et al., 2023 `A1` vs. `A2-Profile`: `14/14` Static in `0.176 s` [`223.1×`], `90/90` `notebook_baseline` & `147/147` `laya` Memory [`2.30×`]) and tight-fleet asymmetric capacity allocation.
- **Multi-Size Small/Medium Scaling Suite (`run_scaling_benchmark.py`):** Track 1A Static (`30` instances across `n = 12, 16, 20`, `183.60×` on `n = 12`) & Track 1B exact `mode=1` Memory (`20` instances across `n = 12, 16`, `13.46×` on `n = 12`, `results/SCALING_BENCHMARK_REPORT.md`).
- **3-Layer Independent Exact Verification Suite (`run_exact_verification.py`):** Brute-Force Oracle (`10/10` `100%` exact frontier match), 2-Index Arc-Flow MILP (`0` bound contradictions), and HiGHS Set-Partitioning MILP (`229/229` exact match, `28.53×` `n12` & `17.50×` `n16` bitmask join speedup, `results/EXACT_VERIFICATION_REPORT.md`).
- **Large-Scale Solomon `n = 35, 55` Suite (`run_vrp_large_n55_benchmark.py`):** Calibrated on `20` exact `A2-Profile` targets (`17/20` `0.00%` hits, `0.28%` mean gap) and evaluated across `12` Solomon `n = 35, 55` instances (`A2-Beam-VRP` Rank `1.08`, Friedman $p = 7.35 \times 10^{-7}$, `results/VRP_LARGE_SCALE_N55_REPORT.md`).
- **Multi-Parameter Sensitivity & Pre-Defuzzification Audit (`run_vrp_sensitivity_suite.py`):** Policy `M0` vs. `M2` across all 5 SVNS scenarios, $\alpha \in [0.00, 1.00]$ sweep with ex-post 3-point TFN spread $[\Omega_L, \Omega_M, \Omega_R]$, and fleet/capacity sweeps (`results/VRP_SENSITIVITY_REPORT.md`).
