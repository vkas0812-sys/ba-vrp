# BA-VRP — Biosecurity-Aware Vehicle Routing Problem (Paper 1 & Master's Thesis)

> **Master's Thesis & Paper 1 Repository** — Fixed-Station Fuzzy–Neutrosophic Biosecurity-Aware Vehicle Routing Problem (**BA-VRP**) for Animal-Feed Distribution under African Swine Fever (ASF) Threat.  
> **Author:** Vương Khả Anh Sơn (`MLSIU24033`) | **Advisor:** Dr. Hà Thị Xuân Chi (IEM-IU, VNU-HCMC)  
> **Keywords:** `vehicle routing problem`; `animal-feed biosecurity`; `contamination memory`; `neutrosophic fuzzy modeling`; `exact Pareto optimization`

| Companion Repositories | Scope |
| :--- | :--- |
| **`vkas0812-sys/ba-vrp` (This repo — Paper 1 & Thesis)** | Fixed-Station Biosecure VRP ($y_w = \bar{y}$), continuous contamination memory $\rho \in [0,1]$, SVNS $\to$ TFN $\to$ right $\alpha$-cut + ex-post TFN spread & In-Solver TFN audit, exact zero-MILP **`A2-Profile`** (`14/14` Static Pareto in `0.176 s` [`223.1×` over `A1`]; `147/147` exact Memory Pareto on `laya` [`2.30×` over `A1`]; `M = 55` scaling + 3-layer exact verification), 64-bit **`A2-Beam-VRP`** (Solomon $n = 35, 55$, $p = 7.35 \times 10^{-7}$), 128-bit **`A2-Beam-FullSpec`** (Full Solomon $n = 100$, `G1`–`G9`), and extended multi-depot **`Evo-HGS-LNS-9C`** ($n = 100..400$), **27 core Lean 4 theorems (31 declarations)**, positioned against **Sessomboon et al. (2025)**, **Wang et al. (2023)**, and **Ghosh & Roy (2023)**. |
| **`vkas0812-sys/ba-lrp` (Paper 2 Extension)** | Endogenous C&D Location-Routing Problem ($y_w \in \{0,1\}$), persistent-pool Column Generation with zero-state 3-farm Subset-Row cuts **`A2-CG-SR`** (`16.50% → 0.00%` root gap, `M = 55` scaling, Exact B&P & Solomon $n = 55$ `A2-CG-Beam`), maintained separately as Companion Paper 2. |
| **`vkas0812-sys/ba-vrp-thesis` (Original Archive)** | Original combined monorepo preserving full git history of both phases. |

---

## Problem Statement

Animal-feed trucks serving livestock farms form an indirect contact network—accounting for 9.2%–12% of between-farm infections in sow/finisher swine networks (Galvis et al., 2022)—capable of spreading high-consequence pathogens such as African swine fever (ASF), where a single farm incursion triggers mandatory 100% herd culling. Conventional Southeast Asian feed-manufacturing VRPs (Sessomboon et al., 2025) minimize internal fuel and 3PL outsourcing costs while permitting split deliveries with zero pathogen or C&D state, and even biosecurity-aware feed heuristics (Raba et al., 2022) stop at static visit-order rules without MILP exactness or on-route cleaning and disinfection (C&D). Meanwhile, infectious-risk VRP (Wang et al., 2023) and neutrosophic-fuzzy waste VRP (Ghosh & Roy, 2023) do not capture continuous path-dependent contamination memory $\rho \in [0,1]$, imperfect C&D attenuation, or zero-MILP exact Pareto enumeration.

> **Core Problem Statement:** Given a provincial network of feed depots ($|D| \ge 1$), risk-stratified livestock farms (including controlled high-risk zones requiring feed supply), and **pre-activated C&D wash stations ($y_w = \bar{y}$)** under epistemic ASF uncertainty, determine daily heterogeneous, multi-compartment, time-windowed vehicle routes and intermediate C&D wash detours enforcing all nine operational groups `(G1)–(G9)` that simultaneously minimize **total logistics cost** and **peak arc biosecurity risk** $\Omega = \max_r \omega_r x_r$—solved across a unified three-tier solver spine (**Tier 1** exact zero-MILP `A2-Profile` & `A2-Fuzzy-InSolver` for $n \le 16$, **Tier 2** 64/128-bit `A2-Beam-VRP` & `A2-Beam-FullSpec` for $n \in \{35, 55, 100\}$, and **Tier 3** zero-MILP multi-depot `Evo-HGS-LNS-9C` for $n = 100..400$).

### Research Questions

- **RQ1 (Biosecurity Routing & Contamination Memory):** How should continuous contamination accumulation ($\rho \oplus s = s + (1-s)\rho$), arc distance decay ($e^{-\lambda d_{ij}}$), imperfect C&D washing ($\delta_h \rho$), and hard dirty-depot blocking ($z$) be formulated consistently in both closed 9-group arc-flow (`G1`–`G9`) and Set-Partitioning / ESPPRC route models?
- **RQ2 (Epistemic Uncertainty, Pre-Defuzzification Audit & In-Solver TFN):** How can incomplete, conflicting farm and C&D assessments be modeled via SVNS $(T,I,F) \to \text{TFN} \to \text{right }\alpha\text{-cut } U_\alpha$ ($\alpha = 0.80$) while transparently auditing ex-post TFN interval spread $[\Omega_L, \Omega_M, \Omega_R]$ and eliminating nonlinear multi-hop underestimation via native In-Solver TFN Credibility ($\text{Cr} \ge 0.90$) under `50,000`-draw Monte Carlo stress?
- **RQ3 (Unified Three-Tier Multi-Scale Architecture):** How can we eliminate the repeated-MILP bottleneck and $\theta$-distortion of standard/weighted $\varepsilon$-constraint (`A0`/`A1`) via zero-MILP exact **`A2-Profile`** ($n \le 16$, tested up to $n = 20$), scale to regional Solomon networks ($n \in \{35, 55, 100\}$) via 64/128-bit **`A2-Beam-VRP`** / **`A2-Beam-FullSpec`**, and scale to ultra-large multi-depot provincial networks ($n = 100..400$) via zero-MILP **`Evo-HGS-LNS-9C`**?

### Positioning Against Core Key References

**Table 1.** Head-to-head positioning of this Fixed-Station `BA-VRP` thesis against the three locked pure-VRP key papers, structured per the IEM-IU & Advisor 14-column VRP summary schema and `I–P–O` / `5W1H` evaluation rubric ([`iem_advisor_rubric.md`](.agents/skills/iem-thesis-rubric-audit/references/iem_advisor_rubric.md); standalone LaTeX [`Table 2.2`](doc/thesis/chapters/02_related_works/table_2_2_key_paper_comparison.tex) & [`paper1_scope_and_comparison.md`](doc/paper1/paper1_scope_and_comparison.md)).

| Criterion | **Key Paper 1:** Sessomboon et al. (2025) | **Key Paper 2:** Wang et al. (2023) | **Key Paper 3:** Ghosh & Roy (2023) | **This Thesis (`BA-VRP`)** |
| :--- | :--- | :--- | :--- | :--- |
| **Title, Citekey & DOI** | *Multi-depot and product vehicle routing problem with precedence constraint and selective backhauling in animal feed manufacturing industry* (`sessomboon2025multi`, [DOI](https://doi.org/10.1080/21681015.2024.2405113)) | *Routing optimization for medical waste collection considering infectious risk and multiple disposal centers* (`wang2023routing`, [DOI](https://doi.org/10.1016/j.eswa.2023.121035)) | *Closed-loop multi-objective waste management through vehicle routing problem in neutrosophic hesitant fuzzy environment* (`ghosh2023closed`, [DOI](https://doi.org/10.1016/j.asoc.2023.110854)) | ***A Fuzzy–Neutrosophic Biosecurity-Aware Vehicle Routing Model for Animal-Feed Distribution*** ([`vkas0812-sys/ba-vrp`](https://github.com/vkas0812-sys/ba-vrp)) |
| **Year & Venue** | `2025` *(online Sept 2024)* — *J. Ind. Prod. Eng.* (Q1/Q2) | `2023` — *Expert Syst. Appl.* (Q1) | `2023` — *Appl. Soft Comput.* (Q1) | **`2026` — M.Eng. Thesis (IEM-IU, VNU-HCMC) / Paper 1** |
| **Keywords** | `precedence constraint`; `selective backhauling`; `pickup and delivery`; `multi-depot`; `extended adaptive grey wolf optimizer` | `medical waste collection`; `routing optimization`; `infectious risk`; `multiple disposal centers`; `ε-constraint method` | `multi-objective waste management`; `vehicle routing problem`; `carbon policy`; `neutrosophic hesitant fuzzy programming`; `global criterion method and TOPSIS` | **`vehicle routing problem`; `animal-feed biosecurity`; `contamination memory`; `neutrosophic fuzzy modeling`; `exact Pareto optimization`** |
| **Problem Statement (Fact & Figure)** | Inadequate coordination of internal feed trucks and 3PL carriers for finished-feed delivery and raw-material pickup inflates transport expenditure; optimizing route sequencing & outsourcing cuts cost by `38.1%` (`RI`) over current practice and reaches `97.6%` (`HP`) of LINGO MILP optima. | Post-COVID-19 medical-waste surges (+40% globally; China 3,233 → 6,200 t/day) amplify acute public infectious exposure if collection-truck incidents occur along routes serving multiple disposal centers. | Closed-loop urban commercial, industrial, and residential waste networks face conflicting economic (profit), social (workload deviation), and environmental ($\text{CO}_2$ under carbon cap-and-trade & tax) pressures under uncertain waste supply and plant capacities. | **Feed trucks act as an indirect disease vector (accounting for 9.2%–12% of between-farm infections in sow/finisher swine networks; Galvis et al., 2022), where a single ASF incursion triggers 100% herd culling; dispatchers must balance daily delivery cost against cross-farm transmission risk using fixed active C&D wash stations ($y_w = \bar{y}$).** |
| **Target Decision-Maker** | Commercial animal-feed manufacturer in Thailand coordinating central mill ($\Theta$), subcontractor depots ($D$), customer farms ($L$), and warehouses ($B$) | Municipal medical-waste collection operator | Municipal closed-loop solid-waste management operator (commercial, industrial & residential zones) | **Vietnamese animal-feed producer serving a multi-depot provincial service zone under ASF threat** |
| **Multi-Depot (`MD`)** | `✓` (`1` central feed factory $\Theta$ + multiple external subcontractor vehicle depots $D$, `2–8` depots across `1A–11B`) | `—` *(single depot $v_0$; multiple fixed capacitated disposal centers $V_D$, 2–5 sites)* | `✓` *(multiple waste sources & multiple fixed transfer stations $L$ and treatment plants — multi-echelon flow)* | **`✓` ($|D| \ge 1$; single mill as special case)** |
| **Heterogeneous Fleet & Access (`HF`, `MC/Acc.`)** | `✓` *(heterogeneous internal $K_F$ & 3PL $K_S$ trucks [e.g., `25 t`/`50 t`] + multi-product $r \in R$; no multi-compartment hoppers & no narrow-road $V_{\text{small}}$ bans)* | `—` (homogeneous fleet, uniform capacity $Q$) | `—` (no heterogeneous vehicle fleet or compartment modeling) | **`✓` (multi-class, multi-compartment hoppers + hard rural road-access limits)** |
| **Shared Resources** | `—` *(shared subcontractor depots $D$ & supplier warehouses $B$; no C&D wash stations)* | `✓` (shared fixed capacitated disposal centers $V_D$ with capacity $l_j$) | `✓` (shared capacitated transfer stations, LFG/recycle/incineration & power/CNG plants) | **`✓` (shared active C&D wash stations $\bar{W}$ with daily slot capacity `ws_cap` + shared depots/fleet)** |
| **Multi-Trip (`MT`)** | `—` *(single-period single-tour VRP with deterministic time windows $[e_i, \gamma_i]$)* | `—` *(single trip per vehicle: depot → hospitals → 1 disposal center → depot)* | `—` *(multi-echelon period flow; no timed multi-trip vehicle scheduling)* | **`✓` (up to 5 trips/truck/day with 30-min depot reload buffer)** |
| **Split Delivery** | `✓` *(explicitly allowed on oversubscribed node set $U$ when demand $d_{jr} > b_k$, `Eqs. 2–3, 15`)* | `—` *(each medical institution visited exactly once, Assumption 2)* | `✓` *(continuous shipment flows $x_{il}, y_{lm} \ge 0$ split across multiple transfer stations & plants)* | **`—`** *(exact single visit per farm $\sum_r a_{ir} x_r = 1$ by biosecurity design to avoid repeated farm entries; multi-compartment mixed feed in 1 visit)* |
| **Stage 1 — Input & Uncertainty (`I`)** | Deterministic demands ($d_{jr}$), asymmetric distance/time matrices ($D_{ij}, \text{tra}_{ij}$), time windows $[e_i, \gamma_i]$, fuel price $E$, and 3PL tariffs ($P_k, H, L$) *(no epistemic uncertainty or disease score)* | Deterministic parameters; VanUlden box + S–I incident infectious-exposure engine *(no epistemic uncertainty layer)* | Triangular Neutrosophic Hesitant Fuzzy Numbers (`TNHFN`) on waste supply & facility capacities ($\tilde{\check{a}}, \tilde{\check{b}}$), pre-defuzzified via average ranking index $\mathfrak{R}(\tilde{\hat{A}}) = \frac{a+b+c}{3} s(\tilde{\hat{A}})$ | **Multi-source SVNS $(T,I,F)$ (5 NLI/expert scenarios) $\to$ max-Indeterminacy aggregation $\to$ TFN $\to$ conservative right $\alpha$-cut $U_\alpha = z^R - \alpha(z^R - z^M)$ ($\alpha = 0.80$) + parallel `R4.3` TFN audit, In-Solver Credibility ($\text{Cr} \ge 0.90$), & Late-Defuzzification** |
| **Stage 2 — Mathematical Model (`P`)** | Compact 3-index arc-flow MILP (`Eqs. 1–20`, `MdMpVRPB_PcSb`): binary arc $X_{ijk}$, dispatch $Y_k$, split load $Z_{jrk}$, delivery-before-pickup precedence (`Eq. 11`), Big-$M$ TW, DFJ subtours | Two-commodity arc-flow bi-objective MIP across fixed capacitated disposal centers | Multi-echelon closed-loop network-flow MILP with VRP time-window constraints (forward waste + reverse electricity/CNG supply; arc activation $\eta \in \{0,1\}$) | **Fixed-station ($y_w = \bar{y}$, taxonomy `(D3, N3, O2, U2b)`) Set-Partitioning master ($x_r$) + C++17 ESPPRC contamination-memory pricing (64/128-bit up to $n \le 126$ + zero-bitwidth core to $n = 600$), cleanly separating transport & biosecurity groups `(G1)–(G9)`** |
| **Decision Outputs (`O`)** | Internal vs. 3PL dispatch ($Y_k$), route & mission sequences ($X_{ijk}$: delivery, pickup, or delivery-then-pickup), split loads ($Z_{jrk}$), start times ($h_{ik}$) | Complete Pareto set of collection routes & disposal-center assignments $(f_1^*, f_2^*)$ | Single TOPSIS-selected Pareto-optimal plan for multi-echelon waste/energy flows ($x, y, z, E$) and active arcs ($\eta$) | **Verified daily route selections $x_r$, intermediate C&D wash assignments, and complete cost–risk Pareto frontier $\{(Z_{\text{cost}}^*, \Omega^*)\}$** |
| **Compliance & Penalties** | Hard time windows $[e_i, \gamma_i]$, delivery-before-pickup precedence (`Eq. 11`), and explicit 3PL fixed/loaded/empty tariffs ($P_k, H, L$) *(zero biosecurity or C&D rules)* | Hard peak-risk cap ($\max I_{ij}(T) \le \varepsilon$), vehicle capacity $Q$, and disposal-center capacity $l_j$ *(no wash or outsourcing fee)* | Soft time-window penalty (`PCTW`), uncollected-waste penalty (`PCNW`), carbon cap-and-trade (`CAP`, surplus penalty $\phi P_c$ / credit $\psi$) & plant carbon taxes ($\theta_1$–$\theta_6$) | **Zero-tolerance hard biosecurity barriers** (forbidden unwashed red-farm $\to$ depot return via dirty flag $z$, hard peak cap $\Omega \le \varepsilon$, hard road-access limits) + explicit C&D wash fee ($c_{\text{wash}} = 30$) & outsourced truck surcharge ($F_{\text{out}} = 2000$) |
| **Risk Definition** | **None** *(zero disease, biosecurity, contamination-memory, or C&D risk metrics)* | **Min–Max** peak load-dependent infectious exposure ($\max I_{ij}(T)$ via VanUlden + S–I); memoryless across visits | **None** *(no quantitative health/disease risk objective; waste hazards mitigated only indirectly via VRP time windows and $\text{CO}_2$ emission reduction)* | **Continuous path-dependent contamination memory** $\rho \in [0,1]$ ($\rho \oplus s$, exponential decay $e^{-0.005 d_{ij}}$, imperfect C&D $\delta_h \rho$) + **Min–Max peak arc risk** $\Omega = \max_r \omega_r x_r$ *(catastrophe avoidance)* |
| **Objectives** | Single objective (`Eq. 1`) — minimize total transport expenditure (internal fuel cost + 3PL fixed rental & loaded/empty km charges) | Bi-objective — min total transport cost vs. min–max peak infectious risk | Tri-objective — max total system profit ($Z_1$), min workload deviation ($Z_2$), and min total carbon emission charge ($Z_3$) | **Bi-objective** — min daily logistics cost ($\sum c_r x_r$) vs. min–max peak arc biosecurity risk ($\Omega = \max_r \omega_r x_r$) |
| **Solution Method & Pros/Cons Fit** | Exact MILP in **LINGO 16.0** on small sets (`1A–6A` optimal, `6B` hits `48 h` limit, `7A–11B` intractable) + Extended Adaptive Grey Wolf Optimizer (**`EAGWO`**, Go `1.19`) *(Con: compact MILP stalls >19 nodes, 1-objective cost)* | Weighted $\varepsilon$-constraint MIP (`A1`, exact `#1–#6`) + $O(mn^4)$ Order-first Split-second (`A2`/`A3`: `18.8%` risk / `16.3%` cost avg. gap; `A4` w/o TSP op.) & `NSGA-II` (`A5`) *(Con: repeated MILP bottlenecks & $\theta$-scaling sensitivity)* | Three scalarization methods — Neutrosophic Hesitant Fuzzy Programming (`NHFP`, Model 4B), `NLP`, and Global Criterion Method (`GCM`) — ranked by **TOPSIS** *(Con: 1 compromise point per method, misses full non-convex Pareto front)* | **Unified 3-Tier Spine:** **Tier 1** Exact `0`-MILP **`A2-Profile`** (`55/55` QOBLIB `30.2 ms`) & Hybrid Baldacci SP (`n = 20..25`); **Tier 2** 64b **`A2-Beam-VRP`** & 128b **`A2-Beam-FullSpec`** ($n \in \{35..100\}$, `6/6` `n=100`); **Tier 3** `0`-MILP **`Evo-HGS-LNS-9C`** + **`PostPolish_StrictDom`** ($n = 100..600$, `-6.11%`) |
| **Case Study & Data (`5W1H`)** | `8`-node validation example + `22` Thai animal-feed manufacturing datasets (`1A–11B`: `2–35` delivery + `2–20` pickup nodes, `2–8` depots, `3–10` vehicles) | 12 adapted Solomon instances (`R101–RC102`): `#1–#6` exact small (`11–16` vertices / `8–13` hospitals, `2` disposal sites) & `#7–#12` large (`31–101` vertices / `27–95` hospitals, `3–5` disposal sites) | Two small hypothetical numerical examples (`CAP = 1500` vs. `4500`; 8 waste sources, 2 transfer stations, 5 treatment/energy plants) | **`185` BA-VRP (`n = 6..600`) + `35` additional QOBLIB `XSH-21..55` (`55/55` XSH total = `220` unique instances):** VN grid (`12` farms, `2` depots, `10` C&D sites) + `5` micro-oracle + `M = 55` (incl. `20` QOBLIB `XSH-01..20`) + `35` `XSH-21..55` + `12` Solomon (`35, 55`) + `6` Full SINTEF (`100`) + `56` `vrp9` + `50` multi-depot (`100..400`) + `n = 500, 600` audit |
| **Evaluation & Verification (4 Pillars)** | `10` runs/dataset vs. LINGO MILP, Current Practice, `PSO`, `DE`, `ISADE`, `SCSO`, `GWO` (`HP = 97.6%`, `RI = 38.1%`); SPSS `v28` paired $t$-tests ($p = 0.163$ vs. MILP small; $p \le 0.002$ large) | Small exact vs. `A0`/`A1`/`A3`/`A4`/`A5` (Wilcoxon 95%, Hypervolume); sensitivity on vehicle capacity (`0.75Q`) & disposal-center capacity (`0.75/1.25 l_j`) | TOPSIS ranking (`NHFP = 1.0`) + comparison vs. 3 prior models (Table 13); sensitivity on $T_{\max}$, waste supply, plant demand & conversion factors ($\alpha,\beta,\gamma,\delta$) | **(1) Multi-scale & exactness:** `Exp 2/4`, `M = 55`, `55/55` QOBLIB, Hybrid `n=20..25`, Solomon `n = 35, 55` (1-pass Friedman $p = 7.35 \times 10^{-7}$ + 10-seed equal-budget `360/360`), Full Solomon `n = 100` (`6/6`), `TestLarge30` (`360/360`), `PostPolish` `n=400..600`, 3-layer exact oracle (`229/229` SP-MILP, `Gurobi`/`CPLEX`) + **27 core Lean 4 theorems (31 declarations, `0 sorry`)**; **(2) Uncertainty:** `50k`-draw MC (`76.8M` traj.: `52.56% → 14.38%`, `0.06% R1` at `Cr >= 0.90`); **(3) Impact:** `M0/M2` PoB (`+23.65%–60.32%`, `-10.9%` via $Q=125$); **(4) 3-Regime SOP & Rolling-Horizon (`< 1 min`)** |
| **Conclusion & Gap Closed** | Establishes industrial Thai feed-VRP MILP with selective backhauling & 3PL outsourcing, but minimizes cost alone, permits split delivery, stalls in MILP >19 nodes, and omits biosecurity/C&D & uncertainty. | Establishes exact Min–Max infectious-risk VRP over fixed disposal centers, but lacks epistemic fuzzy inputs, path-dependent contamination memory, and C&D washing. | Demonstrates `TNHFN` + `NHFP`/`NLP`/`GCM` + `TOPSIS` for closed-loop waste flows, but lacks a quantitative biosecurity risk objective, uses average (non-conservative) defuzzification, and selects 1 TOPSIS point rather than the full Pareto front. | **Closes all 4 gaps across $n = 6..600$: prohibits split delivery (`Eq. 4.12`), unites SVNS/TFN right $\alpha$-cut & In-Solver Credibility, continuous C&D memory $\rho$, exact zero-MILP `A2-Profile` + Baldacci Hybrid ($n \le 25$), 64/128-bit `A2-Beam`, and zero-MILP `Evo-HGS-LNS-9C` + `StrictDom` with 27 Lean 4 theorems—leaving endogenous station opening ($y_w \in \{0,1\}$) cleanly to Paper 2 (`ba-lrp`).** |

*Notes:* All bibliographic keys and DOIs synchronize 1-to-1 with [`doc/references/references.bib`](doc/references/references.bib) (`40` Q1/Q2 audited entries; `65.0% >= 2021`; `0` local copyrighted PDFs). Abbreviations follow `Table 2.1`: `MD` = multi-depot, `HF` = heterogeneous fleet, `MT` = multi-trip, `MC/Acc.` = multi-compartment & road-access restrictions, `I–P–O` = Input–Process–Output.

---

## Headline Quantitative Results Summary

| Pillar / Suite | Scale & Verification | Proposed Method | Key Verified Result (`Chapter 5` Ground Truth) |
| :--- | :--- | :--- | :--- |
| **Tier 1 Exact (`Exp 2`, `Track 1A/1B`, `M=55`, QOBLIB `55/55`, Hybrid `n=20..25`)** | $n \in \{12..25\}$, `3`-Layer Oracle (`229/229` HiGHS, `18/20` `Gurobi ∪ CPLEX` L2, `130/130` Gurobi `14.0` WLS) | **`A2-Profile`** (`0` MILP) + Hybrid RC-Fixed SP | **`223.1×`** speedup vs. `A1` (`Exp 2A`, `0.176 s`, `14/14`); **`147/147`** exact Memory (`2.30×`); `Track 1A` **`35/35`** (`n=12` **`288.09×`**, `0.051 s`; `n=16` **`3.413 s`**); `Track 1B` **`35/35 = 100%`** (`n=12` **`11.11×`**, `0.075 s`; `n=16` `10.417 s`); **`55/55` archived QOBLIB `XSH-n20-k4`** (`1.985 s` wall / `1.662 s` C++, `>928×` total vs. `B0` & `3,238×` join vs. `B1`); **`30.59×`** `n12` / **`10.29×`** `n16` (`13.53×` overall) faster than HiGHS SP-MILP; beats **Gurobi 14.0** & **IBM CPLEX 22.2** **`43.5×` / `53.6×`** on `n=12` L2, **`1.86×`** total on `n=16` L3, & **`60.26×`** join across `55/55` QOBLIB; Hybrid `A2-Pricing + RC-Fixed Gurobi WLS` closes `12/12` `0`-TO exact across `n=20–24` & reaches `n=25` (`4.16–4.99 GiB` RSS, `ba_n25_h01` `22` pts in `81.31 s`). |
| **Tier 2 Core Solomon (`Table 5.6`)** | $n \in \{35, 55\}$ (`12` inst., 1-pass + 10-seed equal-budget `360/360`) | **`A2-Beam-VRP`** (`64-bit`) | `n=12` gap **`0.28%`** (`17/20` exact); 1-pass HV **`0.8320`** (Friedman $p = 7.35 \times 10^{-7}$, `12/12` Cost wins); equal-budget unified box retains deepest **`min Ω = 10.89`** ($p_{\text{Holm}} \le 0.0068$). |
| **Tier 2 Full SINTEF 9C (`Table 5.11`)** | $n = 100$ (`6` families, full `G1`–`G9`) | **`A2-Beam-FullSpec`** (`128-bit`) | **`6/6`** HV wins (**`0.8150`** vs. `0.7611` `A3`, `0.4954` `A4`) & **`6/6`** Best-Cost wins (**`2804.5`**, `0.00%` gap, `5.86 s`); `10/10` validator fault tests PASS. |
| **Tier 3 Multi-Depot 9C (`Tables 5.12 & 5.17`)** | $n = 100..600$ (`TestLarge30` `360/360` + `SP-Polish` `n=400–600`) | **`Evo-HGS-LNS-9C`** (`+ PostPolish_StrictDom`) | **`#1` Best Cost** (**`6066.4 ± 81.3`**), **`#1` `n=400` HV** (**`0.5309`**), **`30/0/0`** wins vs. `ALNS-Base-9C` ($p_{\text{Holm}} = 9.31 \times 10^{-9}$); `PostPolish_StrictDom` adds **`-6.11%`** strictly dominated savings up to `n = 600` (`max ΔΩ = 0.0000`, `8/8` wins vs. matched-time HGS). |
| **Epistemic Stress & Policy (`Tables 5.7–5.10, 5.13`)** | `50,000` MC draws $\times$ `8` regimes (`76.8M` trajectories) | **`A2-Fuzzy-InSolver`** (`Cr >= 0.90`) | Eliminates `133/469` Pre-Defuzz false-feasible dispatches; cuts MC exceedance **`52.56% → 14.38%`** overall (**`0.06%`** on endemic `R1`, **`0.87%`** on `R2`); PoB `+23.7%..+39.3%` cuts peak risk `-50%..-87%` (offset `-10.9%` via $Q=125$). |
| **Formal & Automated CI Gates** | Lean 4 (`v4.36.0`) + `11` C++17 engines + `125`-page Thesis | Full CI Verification | **`27`** core Lean 4 theorems (`31` decl., `0 sorry`); **`25/25 PASS`** (`--referee --strict`); **`14/14 PASS`** (`verify_consistency --strict --require-rendered`); **`40/40`** SSOT refs. |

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
| **22/09 & 28/09/2026** | `R2.4` | Do not stop at small-size exact Branch-and-Bound; must handle both small exact and large-scale instances (`Q8`). | Resolved | Unified three-tier solver spine (`n = 12..400`): Tier 1 exact zero-MILP **`A2-Profile`** / **`A2-Fuzzy-InSolver`** ($n \le 16$), Tier 2 64/128-bit **`A2-Beam-VRP`** / **`A2-Beam-FullSpec`** ($n \in \{35, 55, 100\}$), and Tier 3 zero-MILP multi-depot **`Evo-HGS-LNS-9C`** ($n = 100..400$). |
| **07/10/2026**<br>*(IEM Defense Committee C1–C6)* | `R3.1` | Narrow key references from 5 papers down to 1–3 closest benchmarks (`C1`). | Resolved | Locked to **3 pure-VRP key papers**: Sessomboon et al. (2025), Wang et al. (2023), and Ghosh & Roy (2023) (`doc/paper1/`, `Table 2.2`). |
| **07/10/2026** | `R3.2` | Fix Chapter 3 numbering (`3.1`, `3.2`…), compare pros/cons of prior methods, and justify chosen method (`C2–C4`). | Resolved | Restructured Ch. 3 with IEM numbering, `Table 3.1` (`A0` vs. `A1` vs. `A2-Profile`), and method justification. |
| **07/10/2026** | `R3.3` | Align Ch. 4 Modeling / Ch. 5 Results / Ch. 6 Conclusions and remove proposal timeline from thesis body (`C5–C6`). | Resolved | Full Ch. 1–6 aligned to IEM guidelines; proposal Gantt timeline replaced by RQ1–RQ3 conclusions & managerial insights (Ch. 6). |

### 2. Latest Advisor Review (`04/11/2026` — Dr. Hà Thị Xuân Chi, 36-min Audio Transcript)

| ID | Timestamp | Advisor Review Point (`04/11/2026`) | Status | Resolution & Verification in `ba-vrp` |
| :---: | :---: | :--- | :---: | :--- |
| `R4.1` | `00:00–12:20` | Sharpen Problem Statement (*why solve it*), explicit I–P–O System Design answering *where / what / how / how many* from the model, and phase-to-phase linkage. | Resolved | Updated Ch. 1.2 + Ch. 3 I–P–O handshake & `Table 3.2` (`Where–What–How–How Many` symbol/constraint mapping, PR #5). |
| `R4.2` | `12:00–18:30` | Make the ASF catastrophe chain explicit ($\rho > 0 \to \text{ASF} \to 100\%$ culling $\to$ loss) and separate transport constraints (fleet, capacity, demand, TW) from biosecurity constraints (arc risk, controlled red-farm supply, C&D detours). | Resolved | Added causal chain in Ch. 1.1 and explicit constraint groups `(G1)–(G9)` in Ch. 4 alongside 27 core Lean 4 theorems (31 declarations, `0 sorry`). |
| `R4.3` | `18:30–23:40` | Justify right $\alpha$-cut (upper-tail worst-case risk) and $\alpha$ selection on Low–Medium–High tiers; **warning (`22:48–23:26`)**: pre-defuzzifying inputs before the model can lose fuzzy interval information. | Resolved | Formalized `Table 4.4` + Lean 4 Thms 9–11 & 19 + `Section 5.6.2 / Table 5.7` ex-post 3-point TFN spread audit $[\Omega_L, \Omega_M, \Omega_R]$ across $\alpha \in [0, 1]$, **plus** native C++17 In-Solver TFN (`bavrp_fuzzy_engine.cpp`, proving & eliminating `133/469` Pre-Defuzz false-feasible dispatches) and end-to-end Late-Defuzzification (`fuzzy_late_engine.py`). |
| `R4.4` | `24:18–25:31` | Clarify publishable optimization contribution vs. purely simulation-based veterinary biosecurity studies. | Resolved | Sharp contrast against scenario-simulation literature (Galvis et al., 2025; Martinez et al., 2025) in Ch. 1 & 2. |
| `R4.5` | `26:06–30:20` | Establish strong contribution by benchmarking head-to-head against a standard key-paper method, exposing its limitations, modifying/improving it, and re-running on identical instances. | Resolved | Direct head-to-head vs. Wang et al. (2023) `A0`/`A1` (`Exp 2A/2B`, `M = 55` scaling, 3-layer exact verification: Brute-Force Oracle, Arc-MILP, SP-MILP). |
| `R4.6` | `30:30–32:41` | **Separate C&D station opening/closing (LRP)** from the current VRP thesis (*"opening/closing is a separate problem"*). | Resolved | Removed endogenous $y_w \in \{0,1\}$ from Ch. 4 (`ba-vrp` locked to Fixed-Station $y_w = \bar{y}$); endogenous LRP maintained separately in Companion Paper 2 (`vkas0812-sys/ba-lrp`). |
| `R4.7` | `33:54–34:14` | Introduce a scalable heuristic/matheuristic and fair comparison protocol as instance size grows. | Resolved | Added 64-bit **`A2-Beam-VRP`** (Solomon $n \in \{35, 55\}$: 1-pass Friedman HV $p = 7.35 \times 10^{-7}$ + 10-seed equal-budget unified-box control `360/360`), 128-bit **`A2-Beam-FullSpec`** (`6/6` Full Solomon `n = 100`, `G1`–`G9`), and zero-MILP **`Evo-HGS-LNS-9C`** (`TestLarge30` `n = 100..400`, `360/360` equal-budget runs, `30/0/0` vs. `ALNS`). |

---

## Repository Structure

```text
ba-vrp/
├── app/                            # Zero-bloat Interactive Web App (http://localhost:8501, VI/EN) wrapping all 11 native C++17 engines & validators
├── docker/                         # Reproducibility verification entrypoint (verify_all.sh: Lean 4 + 11 C++17 engines + API tests)
├── doc/
│   ├── handouts/                   # Compressed 12-PDF Defense & Technical Handouts Pack (BA_VRP_Defense_Handouts_Pack.zip: I-P-O, Model, Benchmarks, DevSpec, B&W Cheat Sheet)
│   ├── paper1/                     # Paper 1 scope & standalone 3-Key-Paper VRP comparison (Sessomboon 2025, Wang 2023, Ghosh & Roy 2023)
│   ├── references/                 # SSOT bibliography (40 Q1/Q2 VRP/Biosecurity/Fuzzy/ε-C DOI-verified entries; copyrighted publisher PDFs gitignored)
│   └── thesis/                     # Complete 6-Chapter Master's Thesis (Markdown + Figs. 3.1–3.2 -> BA_VRP_Master_Thesis.{docx,pdf}, 125 pages)
├── experiments/
│   ├── ba_vrp_benchmark/           # Thesis Core (10 C++17 engines): A2-Profile (Static + Memory), A2-Beam-VRP (n=35,55), A2-Beam-FullSpec (Solomon n=100 G1-G9), In-Solver TFN, Full Ch.4 G1-G9, 50k MC & 3-Layer Exact Verification
│   └── full_operational_vrp_benchmark/ # Extended Multi-Depot 9C Late-Defuzz Suite (n=12..400, C++17 libvrp9c_fast.so, Evo-HGS-LNS-9C, Corridor-A2-LNS-9C, & First-Principles Epidemiological M0 vs M1 Audit)
├── lean/
│   └── BaVrpProofs.lean            # 27 core Lean 4 (v4.36.0) VRP theorems (31 formal declarations, 0 sorry)
├── scripts/
│   └── audit_references/           # 3-layer Crossref/DOI, SSOT sync & local PDF verification toolkit
├── .agents/                        # Workspace agent skills (25-gate IEM-IU + OR/VRP referee rubric & 83-form Defense Committee Q&A protocol)
├── AGENTS.md                       # Repository PR-only trunk-based workflow, Fixed-Station scope & 3-layer AI audit protocol
├── AI_POLICY.md                    # Transparent AI usage, 3-tier disclosure & human-merge-only governance (adapted from QOBLIB)
├── Dockerfile                      # Multi-target container build (`solver`, `app`, `verify`, `thesis`) for linux/amd64 & linux/arm64
├── docker-compose.yml              # 1-command launcher for Interactive Web App (`docker compose up`) & verification profiles
├── .devcontainer/                  # 1-click GitHub Codespaces / VS Code Dev Container configuration (port 8501 auto-forwarded)
└── .github/                        # Automated CI workflows (Lean 4, C++17, Thesis build, Multi-arch Docker/GHCR) & PR template
```

## Interactive Web App & Docker Quick Start (No-Code Demo & Reproducibility)

Shareable multi-target Docker packaging lets defense committee members, reviewers, and industry partners run all **11 compiled C++17 engines** interactively in a browser (`VI / EN`, offline-ready) or reproduce every formal proof and test with one command:

```bash
# 1. Launch Interactive Web App directly from GHCR (no git clone or compiler needed!)
docker run --rm -p 8501:8501 ghcr.io/vkas0812-sys/ba-vrp:app
# -> Open http://localhost:8501 (Tier 1 Exact A2-Profile, Full Ch.4 G1-G9, Tier 3 n=100..400, Live Verification)

# 2. Or build & run locally via Docker Compose
docker compose up --build

# 3. One-command Q1 Artifact Verification (Lean 4 v4.36.0 + 11 C++17 engines + API & BibTeX checks)
docker compose --profile verify run --rm verify

# 4. Run natively without Docker (macOS / Linux with g++ & Python 3.12+)
make -C experiments/ba_vrp_benchmark build && make -C experiments/full_operational_vrp_benchmark build-fast
python3 -m app.server --port 8501
```

| Docker Target | Contents | Intended Audience |
| :--- | :--- | :--- |
| **`app`** *(default)* | `solver` + Interactive Web Studio (`http://localhost:8501`, bilingual VI/EN, SVG maps & Pareto explorer) | Defense committee, livestock/feed industry partners |
| **`solver`** | Slim `python:3.12-slim` + all 11 pre-compiled C++17 engines + `numpy/scipy/ortools` | OR researchers running CLI benchmarks |
| **`verify`** | `solver` + **Lean 4 `v4.36.0`** + `docker/verify_all.sh` + GitHub Codespaces `.devcontainer` | Q1 journal referees & reproducibility audits |
| **`thesis`** | `verify` + Pandoc + XeLaTeX + `python-docx` (`make -C doc/thesis all`) | Rebuilding `BA_VRP_Master_Thesis.{docx,pdf}` |

> **Timing Note:** Containerized runs guarantee **100% exactness, validator parity, and Lean 4 equivalence** across Windows, macOS, and Linux. For absolute native wall-clock C++ benchmarking, run on bare-metal Linux (multi-arch `linux/amd64` + `linux/arm64` images avoid Rosetta emulation overhead on Apple Silicon).

## Quick Verification

```bash
# 1. Machine-check all 27 core Lean 4 VRP theorems (31 declarations, 0 sorry)
lean -DwarningAsError=true lean/BaVrpProofs.lean

# 2. Build all 11 C++17 engines (-Wall -Wextra -Werror) & run core + Full Ch.4 + multi-depot n=12..400 tests
make -C experiments/ba_vrp_benchmark test test-full-ch4
make -C experiments/full_operational_vrp_benchmark test test-large

# 3. Audit 40-entry Q1/Q2 SSOT bibliography & DOI sync
python3 scripts/audit_references/build_ref_views.py doc/references --check
python3 scripts/audit_references/audit_local_pdfs_and_sync.py doc/references --strict

# 4. Render Master's Thesis to Word (.docx) & XeLaTeX PDF (.pdf)
make -C doc/thesis all

# 5. Run 25-gate IEM-IU + Referee rubric audit & 14-gate end-to-end claim-to-data consistency verification
python3 .agents/skills/iem-thesis-rubric-audit/scripts/audit_thesis_rubric.py --thesis-dir doc/thesis --referee --strict
python3 scripts/verify_consistency.py --strict --require-rendered
```

## AI Policy & Disclosure

This repository enforces transparent AI usage, uniform verification standards, and human-only PR merges — see [`AI_POLICY.md`](AI_POLICY.md) for full rules (adapted from QOBLIB).

- **Repository disclosure:** `assisted` — research design, mathematical modeling, academic responsibility, and final PR merges are owned by **Vương Khả Anh Sơn** (`MLSIU24033`), with AI coding, Lean 4 formalization, and editing assistance independently verified via `lean` (`0 sorry`), C++17 brute-force/MILP checks, and 3-layer DOI audits.
- **Methodological AI components:** Stage-1 NLI/NLP risk-scoring scenarios (`deberta_ft`, `bart_mnli`, `laya`, `ensemble`) are documented separately as methodological components in Chapters 3–5.

## Branching & PR Workflow

- `main`: Single canonical trunk for Paper 1 & Master's Thesis (`BA-VRP`). All changes land via short-lived feature branches (`feat/*`, `fix/*`, `docs/*`, `chore/*`) and human-merged Pull Requests (with automatic head-branch cleanup on merge).
