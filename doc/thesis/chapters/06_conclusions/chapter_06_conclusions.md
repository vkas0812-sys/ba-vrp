# Chapter 6 Conclusions, Managerial Implications, and Research Boundary

## 6.1 Summary of Findings Against Research Questions

This thesis formulated, formally verified, and solved across multiple network scales the **Fixed-Station Biosecurity-Aware Vehicle Routing Problem (`BA-VRP`, $y_w = \bar{y}$)** for provincial animal-feed distribution under African swine fever (ASF) threat:

1. **Answer to RQ1 (Biosecurity-Aware Routing & Path-Dependent Contamination Memory):** Embedding continuous contamination accumulation ($\rho_{\text{out}} = s + (1-s)\rho_{\text{in}}$), exponential arc decay ($e^{-0.005 d_{ij}}$), controlled high-risk ("red") farm service, imperfect C&D washing ($\delta_h \rho$), and hard dirty-depot blocking ($z \in \{0,1\}$) inside an equivalent Set-Partitioning / ESPPRC route model eliminates the `52%–87%` LP relaxation gaps of Big-$M$ memory arc-flow MIPs while guaranteeing 100% veterinary compliance across all **22 machine-checked Lean 4 (`v4.36.0`) theorems (`0 sorry`)**.
2. **Answer to RQ2 (Conservative Fuzzy–Neutrosophic Risk Reduction & Information Trade-Off):** Reducing multi-source SVNS $(T,I,F)$ and TFN $(z^L, z^M, z^R)$ assessments via the **right $\alpha$-cut** $U_\alpha(\tilde{z}) = z^R - \alpha(z^R - z^M)$ protects against catastrophic right-tail viral shedding without suffering the sanitation sign-inversion trap. Auditing ex-post 3-point TFN risk intervals $[\Omega_L, \Omega_M, \Omega_R]$ across $\alpha \in [0.00, 1.00]$ transparently quantifies pre-MIP spread compression (`17.02` risk units at modal $\alpha = 1.00$ vs. `9.14` and full worst-case compliance $\Omega_R = 24.01 \le 25$ as $\alpha \to 0$).
3. **Answer to RQ3 (Multi-Scale Exact & Large-Scale Bi-Objective Solvers):**
   - *Small-to-Medium Scale ($n \in \{12, 16, 20\}$, `Exp 2` & Track 1A/1B):* **`A2-Profile`** (`0` MILPs, 1-pass route skyline + symmetry-broken bitmask Pareto join) recovers `14/14` exact Static Pareto points in `0.176 s` (`223.1×` over Wang et al., 2023 `A1`) and `147/147` globally exact `laya` Contamination-Memory points in `79.2 s` (`2.30×` over `A1`), solves `20/20` Track 1A `n = 12, 16` (`183.60×` on `n = 12`) and `19/20` Track 1B `mode=1` Memory (`13.46×` on `n = 12`), matches 3-layer exact baselines (`10/10` Brute-Force Oracle fronts, `14/20` certified Arc-Flow MILP optima with `0` bound contradictions, `229/229` SP-MILP breakpoints with `28.53×` join speedup), and pinpoints the empirical $2^{20}$ bitmask boundary at $n = 20$.
   - *Large Scale ($n \in \{35, 55\}$ Solomon instances):* Calibrated on $n = 12$ where it recovers `17/20` (`85%`) exact `0.00%` optima (`0.28%` mean gap), **`A2-Beam-VRP`** significantly outperforms `Wang2023-A4`, `Wang2023-A3`, and `NSGA2-VRP` across all 12 large Solomon instances on Hypervolume (`0.8320`, Friedman $p = 7.35 \times 10^{-7}$), best VRP cost (`0.00%` gap on `12/12` instances), and minimum achievable biosecurity risk ($\Omega = 10.89$, `12/0/0` wins, $p = 0.0005$).

---

## 6.2 Managerial and Operational Implications

For Vietnamese animal-feed producers and provincial veterinary officers, three actionable insights emerge from Chapter 5:

1. **Quantifying the Price of Biosecurity vs. Unwashed Mill Exposure:** Cost-only dispatch (`M0`) saves wash detours in the short run (`cost = 499`) but exposes feed mills and downstream breeding farms to critical unwashed contamination ($\Omega = 85.00$). Enforcing `BA-VRP` at $\varepsilon = 50$ cuts peak exposure below `42.6` via `3–4` targeted C&D washes (`+23.7%` to `+27.1%` transport cost), providing dispatchers an explicit daily cost-versus-safety frontier rather than arbitrary penalty weights.
2. **Calibrating $\alpha$ to Epidemiological Alert Levels:** During routine surveillance, $\alpha = 0.80$ balances modal estimates with moderate right-tail precaution across Low/Medium/High tiers; during active regional ASF flare-ups, lowering $\alpha \to 0.25$ automatically re-routes trucks to insert pre-emptive washes so even worst-case upper TFN realisations $\Omega_R$ stay below the veterinary ceiling.
3. **Asymmetric Hopper Sizing & Fleet Slack:** When rural access rules coexist with discrete farm order sizes, concentrating payload upgrades onto an asymmetric high-capacity truck (`(30, 30, 45)` in `Exp 4` or $Q = 125$ in Section 5.6.3) reduces both active truck dispatches and required C&D wash visits more effectively than uniform small increments.

---

## 6.3 Methodological Limitations

1. **Bitmask Join State Growth Beyond $n \approx 16$:** Exact `A2-Profile` relies on $O(2^n \cdot (\text{ws\_cap}+1)^{|\bar{W}|})$ subset layering; for $n \ge 20$, dispatchers should transition to **`A2-Beam-VRP`**, which trades exhaustive bitmask enumeration for `0.28%` calibrated near-optimality up to $n = 55$.
2. **Pre-Routing Scalarisation of TFN Distributions:** Crispifying TFNs prior to ESPPRC pricing compresses intra-route lower-tail shape; while Theorem 19 preserves bottleneck ordering and Section 5.6.2 audits $[\Omega_L, \Omega_M, \Omega_R]$ ex-post, stochastic/dynamic in-route testing updates remain an open extension.
3. **Exogenous Station Set ($\bar{y}_w$ Fixed):** This thesis intentionally holds active C&D wash stations fixed on the planning day so operational routing is isolated cleanly without facility-opening variables.

---

## 6.4 Companion Extension to Endogenous Location-Routing (`BA-LRP` — Paper 2)

When a company or provincial authority must **jointly decide which candidate C&D wash stations to activate ($y_w \in \{0,1\}$ at fixed cost $f_w$)** alongside biosecure vehicle routes, inter-route station coupling ($x_r \le y_w$) breaks bitmask cover separability and induces up to `16.50%` root LP relaxation gaps in standard Column Generation. Extending exact livestock Column Generation (Oppen et al., 2010) to that structurally distinct **Biosecurity-Aware Location-Routing Problem (`BA-LRP`)**—solved via persistent-pool Column Generation with zero-state 3-farm Subset-Row cuts (**`A2-CG-SR`**), Exact Branch-and-Price, and **`A2-CG-Beam`**—is developed in the companion Paper 2 repository (`vkas0812-sys/ba-lrp`). Future field work will calibrate C&D residual fractions $\delta_h$ and time-window parameters on commercial Vietnamese swine-feed telemetry.
