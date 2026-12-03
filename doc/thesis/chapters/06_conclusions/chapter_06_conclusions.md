# Chapter 6 Work Plan, Risks, and Future Extension to BA-LRP

## 6.1 Work Plan

The proposal defence is scheduled for late September 2026, with subsequent thesis completion over eight months:

| Period | Milestone | Deliverable |
| --- | --- | --- |
| Sep 2026 | Proposal | Fixed-station **BA-VRP** formulation, 17-study literature synthesis, head-to-head comparison vs. Raba et al. (2022) & Wang et al. (2023), and Lean 4 logical audit |
| Oct 2026 | Data protocol freeze | Frozen SVNS-to-TFN risk scenarios (`baseline`, `laya`, `bart_mnli`, `deberta_ft`, `ensemble`) and multi-depot farm-access datasets |
| Nov 2026 | Exact route skyline | C++17 ESPPRC contamination-memory pricing and route-skyline dominance filter (`bavrp_profile_engine.cpp`, `join_only.cpp`) |
| Dec 2026 – Jan 2027 | `Exp 2` benchmark | Full exact Pareto benchmarking of `A2-Profile` against `A0` and Wang et al. (2023) `A1` on static and continuous-memory instances |
| Feb 2027 | Policy & sensitivity | `M0` / `M1` / `M2` policy counterfactuals, $\alpha$-cut sweeps, and `Exp 4` heterogeneous / tight-fleet sensitivity |
| Mar 2027 | Scaling & validation | Medium/large heuristic fallback evaluation and full independent validator + CI audit |
| Apr–May 2027 | Thesis write-up | Final results, managerial Price-of-Biosecurity insights, and defence preparation |

## 6.2 Risks and Contingencies

| Risk | Effect | Contingency |
| --- | --- | --- |
| No commercial company coordinates or invoices | No Tier-A industrial dataset | Complete evaluation on documented synthetic regional scenarios; label provenance transparently |
| Limited expert SVNS elicitation | Sparse multi-expert `(T, I, F)` inputs | Retain fuzzy `M1` control and conduct multi-scenario sensitivity across all 5 SVNS scenarios |
| Very tight risk cap $\varepsilon$ | Infeasible routing under active station set | Report exact minimum achievable $\Omega_{\min}$ without relaxing hard dirty-depot blocking $z$ |
| Large farm counts ($> 25$ farms) | Bitmask cover join $2^{|N|}$ state growth | Report exact `A2-Profile` frontier up to tractability limit and pair with column-generation / heuristic fallback |

## 6.3 Practical Use

For a Vietnamese animal-feed dispatcher, **BA-VRP** delivers an actionable daily dispatch plan across active depots and pre-activated C&D wash stations: which vehicle routes to dispatch, where and when trucks must wash to break contamination chains, and the exact marginal logistics cost (**Price of Biosecurity**) of tightening the peak arc-risk cap $\varepsilon$. For the biosecurity officer, the model isolates the critical bottleneck arc ($\Omega = \max_r \omega_r x_r$) and verifies mechanically that no contaminated truck returns unwashed to a mill.

## 6.4 Future Research — Companion Extension to BA-LRP (Paper 2)

While this thesis establishes the exact routing, contamination-memory, SVNS-to-TFN $\alpha$-cut, and `A2-Profile` Pareto foundation under **fixed active C&D stations ($y_w = \bar{y}$)**, a direct tactical extension is the **Biosecurity-Aware Location-Routing Problem (`BA-LRP`)**—maintained as a dedicated companion Paper 2 research track (`vkas0812-sys/ba-lrp`):

1. **Endogenous C&D Station Activation ($y_w \in \{0,1\}$):** Introducing binary daily opening decisions with fixed charges $\sum f_w y_w$ couples routes across shared wash stations ($x_r \le y_w$), breaking the bitmask separability of `A2-Profile` and creating severe root LP relaxation gaps (up to `16.50%`) in standard column generation.
2. **Exact Cut-and-Price (`A2-CG-SR`):** Extending exact livestock column generation (Oppen et al., 2010) to endogenous contamination-memory location-routing requires persistent-pool column generation strengthened with **zero-state-overhead 3-farm Subset-Row cuts** and **1-station disjunctive lower bounds**, closing root gaps to `0.00%` across multi-scenario SVNS instances.
3. **Broader Future Directions:** Dynamic multi-day outbreak feedback, stochastic travel/wash times, and empirical field calibration of C&D attenuation $\delta_h$ with Vietnamese swine-feed integrators.
