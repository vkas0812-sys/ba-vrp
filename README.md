# BA-VRP — Biosecurity-Aware Vehicle Routing Problem (Paper 1 & Master's Thesis)

> **Master's Thesis & Paper 1 Repository** — Fixed-Station Fuzzy–Neutrosophic Biosecurity-Aware Vehicle Routing Problem (**BA-VRP**) for Animal-Feed Distribution under African Swine Fever (ASF) Threat.  
> **Author:** Vương Khả Anh Sơn (`MLSIU24033`) | **Advisor:** Dr. Hà Thị Xuân Chi (IEM-IU, VNU-HCMC)  
> **Keywords:** `vehicle routing problem`; `animal-feed biosecurity`; `contamination memory`; `neutrosophic fuzzy modeling`; `exact Pareto optimization`

| Companion Repositories | Scope |
| :--- | :--- |
| **`vkas0812-sys/ba-vrp` (This repo — Paper 1 & Thesis)** | Fixed-Station Biosecure VRP ($y_w = \bar{y}$), continuous contamination memory $\rho \in [0,1]$, SVNS $\to$ TFN $\to$ right $\alpha$-cut + ex-post TFN spread & In-Solver TFN audit, exact zero-MILP **`A2-Profile`** (`14/14` Static Pareto in `0.176 s` [`223.1×` over `A1`]; `147/147` exact Memory Pareto on `laya` [`2.30×` over `A1`]; `M = 55` scaling + 3-layer exact verification), 64-bit **`A2-Beam-VRP`** (Solomon $n = 35, 55$, $p = 7.35 \times 10^{-7}$), 128-bit **`A2-Beam-FullSpec`** (Full Solomon $n = 100$, `G1`–`G9`), and extended multi-depot **`Evo-HGS-LNS-9C`** ($n = 100..400$), **23 core Lean 4 theorems (27 declarations)**, positioned against **Raba et al. (2022)**, **Wang et al. (2023)**, and **Ghosh & Roy (2023)**. |
| **`vkas0812-sys/ba-lrp` (Paper 2 Extension)** | Endogenous C&D Location-Routing Problem ($y_w \in \{0,1\}$), persistent-pool Column Generation with zero-state 3-farm Subset-Row cuts **`A2-CG-SR`** (`16.50% → 0.00%` root gap, `M = 55` scaling, Exact B&P & Solomon $n = 55$ `A2-CG-Beam`), maintained separately as Companion Paper 2. |
| **`vkas0812-sys/ba-vrp-thesis` (Original Archive)** | Original combined monorepo preserving full git history of both phases. |

---

## Problem Statement

Animal-feed trucks serving livestock farms form an indirect contact network—accounting for 9.2%–12% of between-farm infections in sow/finisher swine networks (Galvis et al., 2022)—capable of spreading high-consequence pathogens such as African swine fever (ASF), where a single farm incursion triggers mandatory 100% herd culling. Conventional feed VRPs minimize transport cost without pathogen states, and even biosecurity-aware feed routing (Raba et al., 2022) relies on static visit-order heuristics without on-route cleaning and disinfection (C&D). Meanwhile, infectious-risk VRP (Wang et al., 2023) and neutrosophic-fuzzy waste VRP (Ghosh & Roy, 2023) do not capture continuous path-dependent contamination memory $\rho \in [0,1]$, imperfect C&D attenuation, or zero-MILP exact Pareto enumeration.

> **Core Problem Statement:** Given a provincial network of feed depots ($|D| \ge 1$), risk-stratified livestock farms (including controlled high-risk zones requiring feed supply), and **pre-activated C&D wash stations ($y_w = \bar{y}$)** under epistemic ASF uncertainty, determine daily heterogeneous, multi-compartment, time-windowed vehicle routes and intermediate C&D wash detours that simultaneously minimize **total logistics cost** and **peak arc biosecurity risk** $\Omega = \max_r \omega_r x_r$—solved to provable Pareto optimality on small-to-medium networks (**exact `A2-Profile`**) and scaled via beam-guided column generation on large networks (**matheuristic `A2-Beam-VRP`**).

### Research Questions

- **RQ1 (Biosecurity Routing & Contamination Memory):** How should continuous contamination accumulation ($\rho \oplus s = s + (1-s)\rho$), arc distance decay ($e^{-\lambda d_{ij}}$), imperfect C&D washing ($\delta_h \rho$), and hard dirty-depot blocking ($z$) be formulated consistently in both arc-flow and Set-Partitioning / ESPPRC route models?
- **RQ2 (Epistemic Uncertainty & Pre-Defuzzification Audit):** How can incomplete, conflicting farm and C&D assessments be modeled via SVNS $(T,I,F) \to \text{TFN} \to \text{right }\alpha\text{-cut } U_\alpha$ ($\alpha = 0.80$) while transparently auditing ex-post TFN interval spread $[\Omega_L, \Omega_M, \Omega_R]$ across $\alpha \in [0, 1]$?
- **RQ3 (Multi-Scale Exact vs. Matheuristic Architecture):** How can we eliminate the MILP bottleneck and $\theta$-distortion of standard/weighted $\varepsilon$-constraint (`A0`/`A1`) via zero-MILP exact **`A2-Profile`** ($n \le 16$, tested up to $n = 20$) and scale to regional Solomon networks ($n \in \{35, 55\}$) via **`A2-Beam-VRP`**?

### Positioning Against Core Key References

**Table 1.** Head-to-head positioning of this Fixed-Station `BA-VRP` thesis against the three locked pure-VRP key papers, structured per the IEM-IU & Advisor 14-column VRP summary schema and `I–P–O` / `5W1H` evaluation rubric ([`iem_advisor_rubric.md`](.agents/skills/iem-thesis-rubric-audit/references/iem_advisor_rubric.md); standalone LaTeX [`Table 2.2`](doc/thesis/chapters/02_related_works/table_2_2_key_paper_comparison.tex) & [`paper1_scope_and_comparison.md`](doc/paper1/paper1_scope_and_comparison.md)).

| Criterion | **Key Paper 1:** Raba et al. (2022) | **Key Paper 2:** Wang et al. (2023) | **Key Paper 3:** Ghosh & Roy (2023) | **This Thesis (`BA-VRP`)** |
| :--- | :--- | :--- | :--- | :--- |
| **Title, Citekey & DOI** | *A Digital Twin for Decision Making on Livestock Feeding* (`raba2022digital`, [DOI](https://doi.org/10.1287/inte.2021.1110)) | *Routing optimization for medical waste collection considering infectious risk and multiple disposal centers* (`wang2023routing`, [DOI](https://doi.org/10.1016/j.eswa.2023.121035)) | *Closed-loop multi-objective waste management through vehicle routing problem in neutrosophic hesitant fuzzy environment* (`ghosh2023closed`, [DOI](https://doi.org/10.1016/j.asoc.2023.110854)) | ***A Fuzzy–Neutrosophic Biosecurity-Aware Vehicle Routing Model for Animal-Feed Distribution*** ([`vkas0812-sys/ba-vrp`](https://github.com/vkas0812-sys/ba-vrp)) |
| **Year & Venue** | `2022` *(online Dec 2021)* — *INFORMS J. Appl. Anal.* (Q1) | `2023` — *Expert Syst. Appl.* (Q1) | `2023` — *Appl. Soft Comput.* (Q1) | **`2026` — M.Eng. Thesis (IEM-IU, VNU-HCMC) / Paper 1** |
| **Keywords** | `vehicle routing problem`; `internet of things`; `animal farming`; `feeding`; `heuristics` | `medical waste collection`; `routing optimization`; `infectious risk`; `multiple disposal centers`; `ε-constraint method` | `multi-objective waste management`; `vehicle routing problem`; `carbon policy`; `neutrosophic hesitant fuzzy programming`; `global criterion method and TOPSIS` | **`vehicle routing problem`; `animal-feed biosecurity`; `contamination memory`; `neutrosophic fuzzy modeling`; `exact Pareto optimization`** |
| **Problem Statement (Fact & Figure)** | High feed-delivery costs, urgent orders, and farm-bin stockouts/excess-feed clearing across commercial feed networks (saving up to £28,000/yr in UK runouts and €30,000/yr in Spanish biosecurity bin clearing). | Post-COVID-19 medical-waste surges (+40% globally; China 3,233 → 6,200 t/day) amplify acute public infectious exposure if collection-truck incidents occur along routes serving multiple disposal centers. | Closed-loop urban commercial, industrial, and residential waste networks face conflicting economic (profit), social (workload deviation), and environmental ($\text{CO}_2$ under carbon cap-and-trade & tax) pressures under uncertain waste supply and plant capacities. | **Feed trucks act as an indirect disease vector (accounting for 9.2%–12% of between-farm infections in sow/finisher swine networks; Galvis et al., 2022), where a single ASF incursion triggers 100% herd culling; dispatchers must balance daily delivery cost against cross-farm transmission risk using fixed active C&D wash stations ($y_w = \bar{y}$).** |
| **Target Decision-Maker** | Commercial animal-feed producers (Batallé Group / ESPORC in Spain; Dugdale Nutrition in the UK) | Municipal medical-waste collection operator | Municipal closed-loop solid-waste management operator (commercial, industrial & residential zones) | **Vietnamese animal-feed producer serving a multi-depot provincial service zone under ASF threat** |
| **Multi-Depot (`MD`)** | `✓` (multiple feed mills $j \in J$ with preassigned depot–customer–product links $e_{ijp}$) | `—` *(single depot $v_0$; multiple fixed capacitated disposal centers $V_D$, 2–5 sites)* | `✓` *(multiple waste sources & multiple fixed transfer stations $L$ and treatment plants — multi-echelon flow)* | **`✓` ($|D| \ge 1$; single mill as special case)** |
| **Heterogeneous Fleet & Access (`HF`, `MC/Acc.`)** | `✓` (heterogeneous multi-compartment trucks, farm road-access scores $b_{ik}$, medicated/nonmedicated incompatibility) | `—` (homogeneous fleet, uniform capacity $Q$) | `—` (no heterogeneous vehicle fleet or compartment modeling) | **`✓` (multi-class, multi-compartment hoppers + hard rural road-access limits)** |
| **Shared Resources** | `—` (depot-dedicated fleets $u_{jk}$; no shared C&D facilities) | `✓` (shared fixed capacitated disposal centers $V_D$ with capacity $l_j$) | `✓` (shared capacitated transfer stations, LFG/recycle/incineration & power/CNG plants) | **`✓` (shared active C&D wash stations $\bar{W}$ with daily slot capacity `ws_cap` + shared depots/fleet)** |
| **Multi-Trip (`MT`)** | `—` *(no timed multi-trip scheduling; loading/unloading times ignored)* | `—` *(single trip per vehicle: depot → hospitals → 1 disposal center → depot)* | `—` *(multi-echelon period flow; no timed multi-trip vehicle scheduling)* | **`✓` (up to 5 trips/truck/day with 30-min depot reload buffer)** |
| **Split Delivery** | `—` *(single truck per order; one order may span separate compartments on the same truck)* | `—` *(each medical institution visited exactly once, Assumption 2)* | `✓` *(continuous shipment flows $x_{il}, y_{lm} \ge 0$ split across multiple transfer stations & plants)* | **`—`** *(exact single visit per farm $\sum_r a_{ir} x_r = 1$ by biosecurity design to avoid repeated farm entries; multi-compartment mixed feed in 1 visit)* |
| **Stage 1 — Input & Uncertainty (`I`)** | IoT 3D RGB-D bin sensors (`error < 3%`) + deterministic ADCR/ETA consumption forecast *(stochastic parameters deferred to future work; no disease risk score)* | Deterministic parameters; VanUlden box + S–I incident infectious-exposure engine *(no epistemic uncertainty layer)* | Triangular Neutrosophic Hesitant Fuzzy Numbers (`TNHFN`) on waste supply & facility capacities ($\tilde{\check{a}}, \tilde{\check{b}}$), pre-defuzzified via average ranking index $\mathfrak{R}(\tilde{\hat{A}}) = \frac{a+b+c}{3} s(\tilde{\hat{A}})$ | **Multi-source SVNS $(T,I,F)$ (5 NLI/expert scenarios) $\to$ max-Indeterminacy aggregation $\to$ TFN $\to$ conservative right $\alpha$-cut $U_\alpha = z^R - \alpha(z^R - z^M)$ ($\alpha = 0.80$)** |
| **Stage 2 — Mathematical Model (`P`)** | Rich multi-depot, multi-product, multi-compartment VRP with farm access & static biosecurity visit order *(solved heuristically; no C&D)* | Two-commodity arc-flow bi-objective MIP across fixed capacitated disposal centers | Multi-echelon closed-loop network-flow MILP with VRP time-window constraints (forward waste + reverse electricity/CNG supply; arc activation $\eta \in \{0,1\}$) | **Fixed-station ($y_w = \bar{y}$) Set-Partitioning master ($x_r$) + C++17 ESPPRC contamination-memory pricing ($n \le 62$), cleanly separating transport & biosecurity constraint groups `(G1)–(G9)`** |
| **Decision Outputs (`O`)** | Daily silo replenishment alerts (BP1), compartment loads $x_{aklpt}$, vehicle assignments & delivery routes (BP2) | Complete Pareto set of collection routes & disposal-center assignments $(f_1^*, f_2^*)$ | Single TOPSIS-selected Pareto-optimal plan for multi-echelon waste/energy flows ($x, y, z, E$) and active arcs ($\eta$) | **Verified daily route selections $x_r$, intermediate C&D wash assignments, and complete cost–risk Pareto frontier $\{(Z_{\text{cost}}^*, \Omega^*)\}$** |
| **Compliance & Penalties** | Hard static biosecurity visit-order ($g_i$), medicated/nonmedicated segregation, vehicle-access ($b_{ik}$) & mandatory weekday ($r_{it}$) rules *(runouts managed via IoT BP1 alerts, not VRP penalty)* | Hard peak-risk cap ($\max I_{ij}(T) \le \varepsilon$), vehicle capacity $Q$, and disposal-center capacity $l_j$ *(no wash or outsourcing fee)* | Soft time-window penalty (`PCTW`), uncollected-waste penalty (`PCNW`), carbon cap-and-trade (`CAP`, surplus penalty $\phi P_c$ / credit $\psi$) & plant carbon taxes ($\theta_1$–$\theta_6$) | **Zero-tolerance hard biosecurity barriers** (forbidden unwashed red-farm $\to$ depot return via dirty flag $z$, hard peak cap $\Omega \le \varepsilon$, hard road-access limits) + explicit C&D wash fee ($c_{\text{wash}} = 30$) & outsourced truck surcharge ($F_{\text{out}} = 2000$) |
| **Risk Definition** | Implicit only *(static ascending priority / high-concern-last visit-order rule $g_i$; no quantitative risk objective)* | **Min–Max** peak load-dependent infectious exposure ($\max I_{ij}(T)$ via VanUlden + S–I); memoryless across visits | **None** *(no quantitative health/disease risk objective; waste hazards mitigated only indirectly via VRP time windows and $\text{CO}_2$ emission reduction)* | **Continuous path-dependent contamination memory** $\rho \in [0,1]$ ($\rho \oplus s$, exponential decay $e^{-0.005 d_{ij}}$, imperfect C&D $\delta_h \rho$) + **Min–Max peak arc risk** $\Omega = \max_r \omega_r x_r$ *(catastrophe avoidance)* |
| **Objectives** | Single objective — min delivery cost (fixed route cost + flat-rate stop tariff), tracking 4 KPIs (distance, cost, #routes, truck utilization) | Bi-objective — min total transport cost vs. min–max peak infectious risk | Tri-objective — max total system profit ($Z_1$), min workload deviation ($Z_2$), and min total carbon emission charge ($Z_3$) | **Bi-objective** — min daily logistics cost ($\sum c_r x_r$) vs. min–max peak arc biosecurity risk ($\Omega = \max_r \omega_r x_r$) |
| **Solution Method & Pros/Cons Fit** | Biased-Randomized Multi-Start 2-Stage Savings Heuristic (`Algorithms 1–2`, 60 s pool of 4 KPI-best plans) *(Pro: fast industrial scale; Con: no exact optimality bound)* | Weighted $\varepsilon$-constraint MIP (`A1`, exact `#1–#6`) + $O(mn^4)$ Order-first Split-second (`A2`/`A3`: `18.8%` risk / `16.3%` cost avg. gap; `A4` w/o TSP op.) & `NSGA-II` (`A5`) *(Con: repeated MILP bottlenecks & $\theta$-scaling sensitivity)* | Three scalarization methods — Neutrosophic Hesitant Fuzzy Programming (`NHFP`, Model 4B), `NLP`, and Global Criterion Method (`GCM`) — ranked by **TOPSIS** *(Con: 1 compromise point per method, misses full non-convex Pareto front)* | **Exact** zero-MILP **`A2-Profile`** ($n \le 16$, tested up to $n = 20$: `14/14` Static in `0.176 s` [`223.1×` vs. `A1`], `147/147` Memory [`2.30×` vs. `A1`], zero $\theta$-distortion) + 64-bit **Matheuristic `A2-Beam-VRP`** ($n \in \{35, 55\}$) |
| **Case Study & Data (`5W1H`)** | IoFEED project (~325 target bins; 225 sensors in Spain at Batallé swine pilot [44-day routing dataset] + 50 in UK at Dugdale dairy pilot; +50 in Sweden) | 12 adapted Solomon instances (`R101–RC102`): `#1–#6` exact small (`11–16` vertices / `8–13` hospitals, `2` disposal sites) & `#7–#12` large (`31–101` vertices / `27–95` hospitals, `3–5` disposal sites) | Two small hypothetical numerical examples (`CAP = 1500` vs. `4500`; 8 waste sources, 2 transfer stations, 5 treatment/energy plants) | **Vietnamese provincial feed zone (`12` farms, `2` depots, `10` active C&D sites; GIS + veterinary parameters) + `M = 55` scaling ($n \in \{12,16,20\}$, XSH) + `12` Solomon instances ($n \in \{35,55\}$)** |
| **Evaluation & Verification (4 Pillars)** | 44-day Spanish pilot vs. manual Batallé routes (`−4.4%` distance, `−1.1%` cost in 60 s); UK BP1 cuts order-planning time `6–7 h → 55 min` (`20 min` VMI) | Small exact vs. `A0`/`A1`/`A3`/`A4`/`A5` (Wilcoxon 95%, Hypervolume); sensitivity on vehicle capacity (`0.75Q`) & disposal-center capacity (`0.75/1.25 l_j`) | TOPSIS ranking (`NHFP = 1.0`) + comparison vs. 3 prior models (Table 13); sensitivity on $T_{\max}$, waste supply, plant demand & conversion factors ($\alpha,\beta,\gamma,\delta$) | **(1) Efficiency & exactness:** `Exp 2/4`, `M = 55`, Solomon $n \in \{35,55\}$ (Friedman $p = 7.35 \times 10^{-7}$), Full Solomon `n = 100`, multi-depot `n = 100..400`, 3-layer exact oracle (Brute-Force, Arc-MILP, SP-MILP) + **23 core Lean 4 theorems (27 declarations, `0 sorry`)**; **(2) Sensitivity:** $\varepsilon$-front, $\alpha \in [0,1]$ ex-post TFN spread & In-Solver TFN audit, fleet/capacity; **(3) Economic/biosecurity impact:** `M0` vs. `M2` Price of Biosecurity (`+23.7%`–`+60.3%` vs. 100% culling avoidance); **(4) Applied dispatch rules** |
| **Conclusion & Gap Closed** | Proves IoT 3D sensors + biased-randomized savings cut feed-logistics cost and runouts, but leaves quantitative disease risk, stochasticity, and C&D wash routing unmodeled. | Establishes exact Min–Max infectious-risk VRP over fixed disposal centers, but lacks epistemic fuzzy inputs, path-dependent contamination memory, and C&D washing. | Demonstrates `TNHFN` + `NHFP`/`NLP`/`GCM` + `TOPSIS` for closed-loop waste flows, but lacks a quantitative biosecurity risk objective, uses average (non-conservative) defuzzification, and selects 1 TOPSIS point rather than the full Pareto front. | **Closes all 4 gaps simultaneously: unites SVNS/TFN right $\alpha$-cut scoring, continuous C&D memory $\rho$, exact zero-MILP `A2-Profile`, and scalable `A2-Beam-VRP` with formal Lean 4 certification—leaving endogenous station opening ($y_w \in \{0,1\}$) cleanly to Paper 2 (`ba-lrp`).** |

*Notes:* All bibliographic keys and DOIs synchronize 1-to-1 with [`doc/references/references.bib`](doc/references/references.bib) (`40` Q1/Q2 audited entries). Abbreviations follow `Table 2.1`: `MD` = multi-depot, `HF` = heterogeneous fleet, `MT` = multi-trip, `MC/Acc.` = multi-compartment & road-access restrictions, `I–P–O` = Input–Process–Output.

---

## Advisor & Committee Review Tracking

Evolution of feedback from **Dr. Hà Thị Xuân Chi** (Thesis Advisor) and the **IEM Proposal Defense Committee** (Assoc. Prof. Dr. Hồ Thị Thu Hòa, Assoc. Prof. Dr. Phan Nguyễn Kỳ Phúc, Dr. Phạm Huỳnh Trâm), traced from initial review notebooks (`4. Code`: `SEP_2026/OR_Formulas_Chapter4.ipynb`, `20261001_OR_Formulas_Chapter4.ipynb`) through the latest audio-transcribed review (`04/11/2026`).

### 1. Historical Review Log (`12/08/2026` – `07/10/2026`)

| Round & Source | ID | Review Comment / Question | Status | Resolution in `ba-vrp` |
| :--- | :---: | :--- | :---: | :--- |
| **12/08/2026**<br>*(Whiteboard Q1–Q8)* | `R1.1` | Literature positioning matrix against key papers (`Q1`). | Resolved | Q1 LaTeX `Table 2.1` (14 studies) & `Table 2.2` (3-key-paper comparison). |
| **12/08/2026** | `R1.2` | How biosecurity risk is defined and embedded in the VRP (`Q2–Q3`). | Resolved | Continuous contamination memory $\rho \in [0,1]$, arc risk $R_{ij}(r)$, peak-risk $\Omega = \max_r \omega_r x_r$, dirty-depot flag $z$ (Ch. 4). |
| **12/08/2026** | `R1.3` | Justification of Fuzzy/Neutrosophic modeling (`Q4`), bi-objective conflict (`Q5`), and constraint grouping (`Q6`). | Resolved | SVNS $(T,I,F) \to \text{TFN} \to U_\alpha$; min cost vs. min-max $\Omega$; operational constraint groups `(G1)–(G9)` (Ch. 4). |
| **22/09 & 28/09/2026**<br>*(Dr. Chi Meeting, Zalo & Audio Q1–Q8)* | `R2.1` | Homogeneous single-trip fleet is unrealistic; VN mills run heterogeneous trucks (e.g., 5/10/15 t) with road-access limits and 2–3 trips/day (`Q1–Q2`). | Resolved | Heterogeneous multi-compartment fleet with road-access limits and multi-trip operation (Ch. 4, `Exp 4`, sensitivity sweep). |
| **22/09 & 28/09/2026** | `R2.2` | Single-mill focus risks suboptimality vs. multi-depot inter-mill coordination (`Q3`). | Resolved | Multi-depot master formulation ($|D| \ge 1$, single mill as special case) with depot-home dispatch rules (Ch. 1 & 4). |
| **22/09 & 28/09/2026** | `R2.3` | Why Fuzzy–Neutrosophic, and how to aggregate conflicting expert assessments instead of passing raw numbers unchanged (`Q5`). | Resolved | Multi-source SVNS max-Indeterminacy aggregation verified in Lean 4 (`Theorem 12`) across 5 NLI/expert scenarios. |
| **22/09 & 28/09/2026** | `R2.4` | Do not stop at small-size exact Branch-and-Bound; must handle both small exact and large-scale instances (`Q8`). | Resolved | Two-tier solver suite: exact zero-MILP **`A2-Profile`** ($n \le 16$, tested up to $n = 20$) + 64-bit matheuristic **`A2-Beam-VRP`** ($n \in \{35, 55\}$). |
| **07/10/2026**<br>*(IEM Defense Committee C1–C6)* | `R3.1` | Narrow key references from 5 papers down to 1–3 closest benchmarks (`C1`). | Resolved | Locked to **3 pure-VRP key papers**: Raba et al. (2022), Wang et al. (2023), and Ghosh & Roy (2023) (`doc/paper1/`, `Table 2.2`). |
| **07/10/2026** | `R3.2` | Fix Chapter 3 numbering (`3.1`, `3.2`…), compare pros/cons of prior methods, and justify chosen method (`C2–C4`). | Resolved | Restructured Ch. 3 with IEM numbering, `Table 3.1` (`A0` vs. `A1` vs. `A2-Profile`), and method justification. |
| **07/10/2026** | `R3.3` | Align Ch. 4 Modeling / Ch. 5 Results / Ch. 6 Conclusions and remove proposal timeline from thesis body (`C5–C6`). | Resolved | Full Ch. 1–6 aligned to IEM guidelines; proposal Gantt timeline replaced by RQ1–RQ3 conclusions & managerial insights (Ch. 6). |

### 2. Latest Advisor Review (`04/11/2026` — Dr. Hà Thị Xuân Chi, 36-min Audio Transcript)

| ID | Timestamp | Advisor Review Point (`04/11/2026`) | Status | Resolution & Verification in `ba-vrp` |
| :---: | :---: | :--- | :---: | :--- |
| `R4.1` | `00:00–12:20` | Sharpen Problem Statement (*why solve it*), explicit I–P–O System Design answering *where / what / how / how many* from the model, and phase-to-phase linkage. | Resolved | Updated Ch. 1.2 + Ch. 3 I–P–O handshake & `Table 3.2` (`Where–What–How–How Many` symbol/constraint mapping, PR #5). |
| `R4.2` | `12:00–18:30` | Make the ASF catastrophe chain explicit ($\rho > 0 \to \text{ASF} \to 100\%$ culling $\to$ loss) and separate transport constraints (fleet, capacity, demand, TW) from biosecurity constraints (arc risk, controlled red-farm supply, C&D detours). | Resolved | Added causal chain in Ch. 1.1 and explicit constraint groups `(G1)–(G9)` in Ch. 4 alongside 23 core Lean 4 theorems (27 declarations, `0 sorry`). |
| `R4.3` | `18:30–23:40` | Justify right $\alpha$-cut (upper-tail worst-case risk) and $\alpha$ selection on Low–Medium–High tiers; **warning (`22:48–23:26`)**: pre-defuzzifying inputs before the model can lose fuzzy interval information. | Resolved | Formalized `Table 4.4` + Lean 4 Thms 9–11 & 19 + `Section 5.6.2 / Table 5.7` ex-post 3-point TFN spread audit $[\Omega_L, \Omega_M, \Omega_R]$ across $\alpha \in [0, 1]$, **plus** native C++17 In-Solver TFN (`bavrp_fuzzy_engine.cpp`, proving & eliminating `134/469` Pre-Defuzz false-feasible dispatches) and end-to-end Late-Defuzzification (`fuzzy_late_engine.py`). |
| `R4.4` | `24:18–25:31` | Clarify publishable optimization contribution vs. purely simulation-based veterinary biosecurity studies. | Resolved | Sharp contrast against scenario-simulation literature (Galvis et al., 2025; Martinez et al., 2025) in Ch. 1 & 2. |
| `R4.5` | `26:06–30:20` | Establish strong contribution by benchmarking head-to-head against a standard key-paper method, exposing its limitations, modifying/improving it, and re-running on identical instances. | Resolved | Direct head-to-head vs. Wang et al. (2023) `A0`/`A1` (`Exp 2A/2B`, `M = 55` scaling, 3-layer exact verification: Brute-Force Oracle, Arc-MILP, SP-MILP). |
| `R4.6` | `30:30–32:41` | **Separate C&D station opening/closing (LRP)** from the current VRP thesis (*"opening/closing is a separate problem"*). | Resolved | Removed endogenous $y_w \in \{0,1\}$ from Ch. 4 (`ba-vrp` locked to Fixed-Station $y_w = \bar{y}$); endogenous LRP maintained separately in Companion Paper 2 (`vkas0812-sys/ba-lrp`). |
| `R4.7` | `33:54–34:14` | Introduce a scalable heuristic/matheuristic and fair comparison protocol as instance size grows. | Resolved | Added 64-bit matheuristic **`A2-Beam-VRP`** benchmarked against `Wang2023-A4`, `Wang2023-A3`, and `NSGA2-VRP` on Solomon $n \in \{35, 55\}$ (Friedman HV $p = 7.35 \times 10^{-7}$). |

---

## Repository Structure

```text
ba-vrp/
├── doc/
│   ├── paper1/                     # Paper 1 scope & standalone 3-Key-Paper VRP comparison (Raba 2022, Wang 2023, Ghosh & Roy 2023)
│   ├── references/                 # SSOT bibliography (40 Q1/Q2 VRP/Biosecurity/Fuzzy/ε-C DOI-verified entries; copyrighted publisher PDFs gitignored)
│   └── thesis/                     # Complete 6-Chapter Master's Thesis (Markdown -> BA_VRP_Master_Thesis.{docx,pdf})
├── experiments/
│   ├── ba_vrp_benchmark/           # Thesis Core (10 C++17 engines): A2-Profile (Static + Memory), A2-Beam-VRP (n=35,55), A2-Beam-FullSpec (Solomon n=100 G1-G9), In-Solver TFN, Full Ch.4 G1-G9, 50k MC & 3-Layer Exact Verification
│   └── full_operational_vrp_benchmark/ # Extended Multi-Depot 9C Late-Defuzz Suite (n=12..400, C++17 libvrp9c_fast.so, Evo-HGS-LNS-9C, Corridor-A2-LNS-9C, & First-Principles Epidemiological M0 vs M1 Audit)
├── lean/
│   └── BaVrpProofs.lean            # 23 core Lean 4 (v4.36.0) VRP theorems (27 formal declarations, 0 sorry)
├── scripts/
│   └── audit_references/           # 3-layer Crossref/DOI, SSOT sync & local PDF verification toolkit
├── .agents/                        # Workspace agent skills (25-gate IEM-IU + OR/VRP referee rubric & 83-form Defense Committee Q&A protocol)
├── AGENTS.md                       # Repository PR-only trunk-based workflow, Fixed-Station scope & 3-layer AI audit protocol
├── AI_POLICY.md                    # Transparent AI usage, 3-tier disclosure & human-merge-only governance (adapted from QOBLIB)
└── .github/                        # Automated CI workflows & PR template with mandatory AI disclosure
```

## Quick Verification

```bash
# 1. Machine-check all 23 core Lean 4 VRP theorems (27 declarations, 0 sorry)
lean -DwarningAsError=true lean/BaVrpProofs.lean

# 2. Build all 11 C++17 engines (-Wall -Wextra -Werror) & run core + Full Ch.4 + multi-depot n=12..400 tests
make -C experiments/ba_vrp_benchmark test test-full-ch4
make -C experiments/full_operational_vrp_benchmark test test-large

# 3. Audit 40-entry Q1/Q2 SSOT bibliography & DOI sync
python3 scripts/audit_references/build_ref_views.py doc/references --check
python3 scripts/audit_references/audit_local_pdfs_and_sync.py doc/references --strict

# 4. Render Master's Thesis to Word (.docx) & XeLaTeX PDF (.pdf)
make -C doc/thesis all

# 5. Run 25-gate IEM-IU + Referee rubric audit & end-to-end claim-to-data consistency verification
python3 .agents/skills/iem-thesis-rubric-audit/scripts/audit_thesis_rubric.py --thesis-dir doc/thesis --referee
python3 scripts/verify_consistency.py
```

## AI Policy & Disclosure

This repository enforces transparent AI usage, uniform verification standards, and human-only PR merges — see [`AI_POLICY.md`](AI_POLICY.md) for full rules (adapted from QOBLIB).

- **Repository disclosure:** `assisted` — research design, mathematical modeling, academic responsibility, and final PR merges are owned by **Vương Khả Anh Sơn** (`MLSIU24033`), with AI coding, Lean 4 formalization, and editing assistance independently verified via `lean` (`0 sorry`), C++17 brute-force/MILP checks, and 3-layer DOI audits.
- **Methodological AI components:** Stage-1 NLI/NLP risk-scoring scenarios (`deberta_ft`, `bart_mnli`, `laya`, `ensemble`) are documented separately as methodological components in Chapters 3–5.

## Branching & PR Workflow

- `main`: Single canonical trunk for Paper 1 & Master's Thesis (`BA-VRP`). All changes land via short-lived feature branches (`feat/*`, `fix/*`, `docs/*`, `chore/*`) and human-merged Pull Requests (with automatic head-branch cleanup on merge).
