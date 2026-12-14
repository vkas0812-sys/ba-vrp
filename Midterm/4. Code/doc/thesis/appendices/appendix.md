# Appendices

## Appendix A Data Protocol, Benchmark Suites, and Fixed-Station Formulation Index

Schemas and the data dictionary follow the synthetic-instance provenance protocol used throughout this thesis. Node coordinates, farm demands, and operating cost parameters represent synthetic regional scenario data unless an explicit Tier A/B primary field record is logged in the provenance register. Complete bibliographic records (`40` Q1/Q2-audited VRP, livestock biosecurity, fuzzy–neutrosophic, and $\varepsilon$-constraint references) are maintained as a single source of truth in `doc/references/references.bib` and `doc/references/literature_matrix.md`.

The mathematical formulation of the **Fixed-Station Biosecurity-Aware Vehicle Routing Problem (`BA-VRP`)** with exogenous active cleaning-and-disinfection (C&D) wash stations ($\bar{y}_w \in \{0, 1\}$, $\bar{W} = \{w \in W : \bar{y}_w = 1\}$) is specified in Chapter 4 as follows:

- **Stage 1 epistemic risk parameterisation (`SVNS` $\to$ `TFN` $\to$ conservative right $\alpha$-cut):** Eq. `(4.1)` at benchmark level $\alpha = 0.80$, swept over $\alpha \in [0, 1]$ with ex-post 3-point TFN spread auditing $[\Omega_L, \Omega_M, \Omega_R]$ in Chapter 5 (Section 5.6.2).
- **Continuous path-dependent contamination memory ($\rho \in [0, 1]$, dirty flag $z \in \{0, 1\}$):** Eqs. `(4.2)`–`(4.5)` covering depot departure ($s_{\text{clean}} = 0.150$), exponential travel decay ($e^{-\lambda d_{uv}}$, $\lambda = 0.005\text{ km}^{-1}$), arc exposure scoring $R_{uj}(\rho_u) = 100\,\rho_{\text{arr}}(u \to j)\,g_j\,\text{Sus}_j$, bounded algebraic-sum accumulation $\rho_j = \rho_{\text{arr}} \oplus s_j = s_j + (1 - s_j)\rho_{\text{arr}}$, and imperfect C&D wash attenuation $\rho_w = \delta_w \rho_{\text{arr}}$ ($z_w \leftarrow 0$).
- **Canonical operational arc-flow specification (`9` constraint groups `(G1)–(G9)`):** Eqs. `(4.6)`–`(4.12)` over fixed active wash stations $\bar{W}$ (no facility-opening cost $f_w y_w$ enters `BA-VRP`).
- **Path-based Set-Partitioning / ESPPRC reformulation:** Eqs. `(4.13)`–`(4.14)`, solved exactly with `0` MILPs by **`A2-Profile`** ($n \le 16$, extended to $n = 25$ via `A2-Pricing + Lagrangian Reduced-Cost Fixed SP-MILP` in Section 5.9.6) and scaled via 64/128-bit beam ESPPRC pricing (`A2-Beam-VRP`, `A2-Beam-FullSpec`, $n = 35..100$) and zero-MILP `Evo-HGS-LNS-9C` (`+ PostPolish_StrictDom`, $n = 100..600$).
- **Companion boundary exclusion:** Endogenous daily C&D facility opening ($y_w \in \{0, 1\}$ with fixed activation cost $f_w y_w$) is strictly excluded from this thesis and reserved for Companion Paper 2 (`BA-LRP`, `vkas0812-sys/ba-lrp`, Section 6.4).

Table A.1 summarises the benchmark suites, exact verification layers, and Lean 4 proofs supporting Chapter 5.

Table A.1. Summary of benchmark suites, exact verification layers, and formal proofs supporting Chapter 5.

| Evaluation Suite / Artifact | Instance Scale & Scope | Active C&D Setup | Primary Purpose in Chapter 5 | Verification / Statistical Anchor |
| --- | --- | --- | --- | --- |
| Canonical Provincial GIS Benchmark (`ch4_cg_instance.json`) | 12 farms (4 Low, 4 Med, 4 High), 24 physical nodes, 5 SVNS scenarios (`baseline`, `laya`, `bart_mnli`, `deberta_ft`, `ensemble`) | Fixed active $\bar{W}$ ($\bar{y}_w = 1$) | Head-to-head Static (`Exp 2A`) and Memory (`Exp 2B`) Pareto comparison: `A0`, `A1` (Wang et al., 2023), and exact `A2-Profile` | `14/14` Static (`0.176 s`, `223.1×` over `A1`); `147/147` Memory on `laya` (`2.30×` over `A1`) |
| Track 1A/1B Scaling (`M = 55`) & Full QOBLIB (`55/55`) | `55` BA-VRP instances ($n \in \{12, 16, 20\}$) + `55/55` archived CC-BY-4.0 QOBLIB `XSH-n20-k4-01..55` | Fixed active $\bar{W}$ ($\text{ws\_cap} \in \{2, 4\}$) / pure-CVRP $\bar{W} = \emptyset$ | Scaling envelope of exact `A2-Profile` vs. `A1`, `SplitMix64Hash + Δ-Slack` ablation, & calibration of `A2-Beam-VRP` | `17/20` exact `0.00%` `A2-Beam` hits (`0.28%` gap); `55/55` QOBLIB `0.00%` OPT in `1.985 s` wall (`1.662 s` C++, `> 928×` vs `B0`) |
| Large-Scale Solomon Suite (`n = 35, 55`, Wang-Inspired Adaptation) | `12` instances (`C1/C2`, `R1/R2`, `RC1/RC2` prefixes at $n = 35$ and $n = 55$) | Fixed active $\bar{W}$ ($w_{\max} = 2$) | Large-scale Pareto hypervolume & cost–risk benchmark (`A2-Beam-VRP` vs. Wang-inspired `Wang2023-A3`/`A4` & `NSGA2-VRP`) | Single-pass Friedman HV $p = 7.35 \times 10^{-7}$ (`0.00%` best-cost gap); 10-seed equal-budget control on common unified box (`360/360` verified runs, deepest $\min \Omega = 10.89$) |
| Sensitivity, Policy & Epistemic Audit (`Exp 4`, `M0/M2`, $\alpha$-sweep) | $\delta_h \in [0.10, 0.45]$, $\lambda$, $c_{\text{wash}}$, $\text{ws\_cap}$; `M0` vs. `M2`; $\alpha \in [0, 1]$ | Fixed active $\bar{W}$ | Price of Biosecurity (`+23.65%`–`+60.32%`) and ex-post 3-point TFN spread audit $[\Omega_L, \Omega_M, \Omega_R]$ | Independent verification across 7 levels $\alpha \in \{0.00, 0.25, 0.50,$ $0.65, 0.80, 0.95, 1.00\}$ |
| Three-Layer Exact Oracle, Commercial Cross-Check & Formal Proofs | `10` brute-force micro-instances, Arc-MILP (`HiGHS`, `Gurobi 14.0`, `IBM CPLEX 22.2`), SP-MILP (`20/20` `n=12,16` HiGHS/Gurobi/CPLEX & `55/55` QOBLIB + `6` `60 s` L2 checks), Lean 4 (`v4.36.0`) | Fixed active $\bar{W}$ | Independent numerical correctness & algebraic soundness of `SVNS`/`TFN`/$\rho$/`A2-Profile`/`SplitMix64`+$\Delta$ | `10/10` oracle; `0` bound contradictions; `18/20` (`90%`) `Gurobi` $\cup$ `CPLEX` L2 certs (`53.6×` on `n12`); `229/229` HiGHS (`30.59×` `n12`); `130/130` Gurobi `n16` (`A2` `1.86×` tot); `60.26×` join on `55/55` QOBLIB; `27` Lean theorems (`0 sorry`) |
| Full SINTEF Solomon 9C Suite (`n = 100`) | `6` SINTEF families (`C101, C201, R101, R201, RC101, RC201`), full `(G1)–(G9)` | Fixed active $\bar{W}$ (`8/10`, `ws_cap = 8`) | End-to-end 128-bit Set-Partitioning Beam matheuristic (`A2-Beam-FullSpec`) under full Ch.4 ops | `6/6` HV wins (`0.8150` vs. `0.7611` `A3`) & `6/6` Best-Cost wins (`2804.5`, `0.00%` gap, `5.86 s`); `10/10` `validate_fullspec_n100.py` tests |
| Multi-Depot Ultra-Large Suite (`TestLarge30`, `n = 100–600`) | `30` unseen `TestLarge30` instances (`n=100–400`, `360` runs) + `8` `n=400–600` (`PostPolish_StrictDom`, `67` audit runs) | Multi-depot fixed $\bar{W}$ + Late-Defuzz | Scalability & strictly dominated SP post-polishing of Tier-3 **`Evo-HGS-LNS-9C`** | `0` MILPs base: `#1` Best Cost (`6066.4 ± 81.3`), `n = 400` HV (`0.5309`), `30/0/0` vs. `ALNS` ($p = 9.31 \times 10^{-9}$); `PostPolish_StrictDom` (`-6.11%` cost, `8/8` wins, `max ΔΩ = 0.0000`) |
| Hybrid Exact `n = 20–25` Boundary Suite (`Table 5.16`) | `20/20` `ba_n20_xsh`, `12/12` `n = 20, 22, 24`, `n = 20` `mode = 1` (`laya`), `n = 25` RAM probe (`56.3M–63.5M` labels) | Fixed active $\bar{W}$ (Static & Memory) | Pushing exact Pareto recovery past $2^{20}$ Bitmask Join via `A2-Pricing` + Lagrangian RC-fixed Gurobi SP-MILP | `20/20` pricing on `ba_n20_xsh` (`12/20` `0`-TO); `12/12` `0`-TO exact `n = 20–24` (`~942×` RC compression); `118`/`106` `n = 20` `m=1` pts; `n = 25` `h01` `22` exact `0`-TO pts (`81.31 s`, `4.16 GiB` RSS; `h02` `14` pts, `2` TO) |
| In-Solver TFN & `50,000`-Draw Monte Carlo Suite | `ba_n12_s01..s10`, `8` outbreak regimes (`76.8M` sampled route-draw evaluations) | Fixed active $\bar{W}$ (`laya` TFNs) | Direct empirical comparison of `A2-Fuzzy-InSolver` (`3-Cut` / `Cr`) vs. `A2-PreDefuzz` under stochastic noise | `9/9` fuzzy oracle exact; `133/469` outer-envelope proof; `52.12% → 14.38%` exceedance across `224/240` matched pairs (`52.56%` [`240/240`] vs. `14.38%` [`224/240`]; `0.06%–0.87%` on `R1–R3, R7`) |

## Appendix B Extended Comparison Matrices of the Three Core Fixed-Station VRP Key Papers

The concise literature synthesis and structural positioning matrices appear in Chapter 2 as Table 2.1 and Table 2.2, and the complete Fixed-Station `BA-VRP` formulation appears in Chapter 4. Table B.1 serves as the canonical primary-source evidence and inheritance audit map—recording the exact sections, equations, and tables verified in the original papers alongside whether each baseline is re-implemented empirically in Chapter 5—for the **three locked fixed-facility VRP key papers** (**Sessomboon et al., 2025**, **Wang et al., 2023**, and **Ghosh & Roy, 2023**) and the **two empirical veterinary C&D calibrators** (**Galvis, Corzo, & Machado, 2025**; **Martinez et al., 2025**). For clean print readability, the extended 20-criterion structural positioning matrix against **`This Thesis (BA-VRP)`** is partitioned thematically into **Table B.2** (Part I: Problem Scope, Network Architecture, and Fleet Operations, Criteria 1–10) and **Table B.3** (Part II: Epistemic Uncertainty, Mathematical Formulation, Multi-Scale Solvers, and Verification, Criteria 11–20).

Table B.1. Extended evidence map of the three locked fixed-facility VRP key papers (Sessomboon et al., 2025; Wang et al., 2023; Ghosh & Roy, 2023) and the two empirical veterinary C&D calibrators (Galvis, Corzo, & Machado, 2025; Martinez et al., 2025).

| Dimension | Key Paper 1: Sessomboon et al. (2025) | Key Paper 2: Wang et al. (2023) | Key Paper 3: Ghosh & Roy (2023) | Calibrator 1: Galvis, Corzo, & Machado (2025) | Calibrator 2: Martinez et al. (2025) |
| --- | --- | --- | --- | --- | --- |
| Paper Title | Multi-depot and product vehicle routing problem with precedence constraint and selective backhauling in animal feed manufacturing industry | Routing optimization for medical waste collection considering infectious risk and multiple disposal centers | Closed-loop multi-objective waste management through vehicle routing problem in neutrosophic hesitant fuzzy environment | Mitigating between-farm disease transmission through simulating vehicle rerouting and enhanced cleaning and disinfection protocols | Truck cleaning and disinfection, and the risk of PRRSV dissemination in multi-site pig production systems in the United States |
| Authors | Sessomboon, Sethanan, Lim, & Nitisiri | Wang, Cui, Zhang, & Jiang | Ghosh & Roy | Galvis, Corzo, & Machado | Martinez, Corzo, Machado, Ekiri, Deza-Cruz, & Prada |
| Year / Journal | 2025 *(online Sept 2024)* / *Journal of Industrial and Production Engineering* | 2023 / *Expert Systems with Applications* | 2023 / *Applied Soft Computing* | 2025 / *Preventive Veterinary Medicine* | 2025 / *Preventive Veterinary Medicine* |
| DOI | <https://doi.org/10.1080/21681015.2024.2405113> | <https://doi.org/10.1016/j.eswa.2023.121035> | <https://doi.org/10.1016/j.asoc.2023.110854> | <https://doi.org/10.1016/j.prevetmed.2025.106650> | <https://doi.org/10.1016/j.prevetmed.2025.106539> |
| Primary Source Locus | §3 Eqs. 1–20; §4.2 Eqs. 32–33 (`HP`, `RI`); Tables 5–8 (pp. 353–364) | §3–4 Eqs. 1–16; §5.1–5.2 Alg. `A0–A2`; §6.1 Alg. `A3–A5` & Tables 5–7 (pp. 4–13) | §3–4 Policy `Model 3A/3B` & `NHFP` `Model 4B`; §6 Ex. `6.1–6.2` & Tables 10–13 | §2–3 ABM movement/C&D scenarios & PRRSV contact tables | §2–3 `1,190` movements, `753` wash logs & `10,000`-run chains |
| Research Type | Operational MILP formulation + metaheuristic algorithm design | Methodological + applied bi-objective VRP | Methodological + applied fuzzy–neutrosophic closed-loop waste MILP | Epidemiological simulation + rerouting heuristic | Empirical network-epidemiological simulation |
| Problem Type | Multi-depot multi-product animal-feed VRP with delivery-before-pickup precedence, selective backhauling & 3PL (`MdMpVRPB_PcSb`) | Bi-objective Max-Risk VRP (single depot; multiple fixed disposal centers) | Tri-objective closed-loop waste management with VRP time windows under TNHFN | Vehicle rerouting & C&D evaluation for PRRSV spread mitigation | Network-epidemiological C&D frequency impact assessment |
| Application Domain | Commercial animal-feed manufacturing distribution & raw-material pickup (Thailand) | Municipal medical waste collection | Municipal closed-loop waste management (commercial, industrial, residential) | Livestock transportation (US swine farms) | Multi-site swine production biosecurity |
| Network & Facility Setting | Fixed central feed factory ($\Theta$), 2–8 3PL depots ($D$), customer farms ($L$), warehouses ($B$); no C&D wash stations | Single depot ($v_0$), hospitals & 2–5 shared fixed disposal centers ($V_D$) | Multiple waste sources, fixed transfer stations ($L$), and treatment/energy plants | Feed mill to farms (star/chain vehicle movements) | Multi-site system (45 sites, 7 vehicles, 14 fixed C&D stations) |
| Fleet & Trip Structure | Heterogeneous internal ($K_F$) & outsourced 3PL ($K_S$) trucks (`25 t`/`50 t`); single-period tour with TW; split allowed | Homogeneous fleet ($Q$); single trip | Multi-echelon continuous split flows; no heterogeneous fleet/compartments | Homogeneous feed/livestock trucks | Homogeneous swine transport & feed trucks |
| Number of Objectives | 1 (single-objective minimum total transport cost) | 2 (bi-objective: Cost vs. Max Risk) | 3 (Max Profit $Z_1$, Min Workload Deviation $Z_2$, Min Carbon Charge $Z_3$) | N/A (simulation / heuristic scoring) | N/A (descriptive scenario simulation) |
| Economic / Primary Objective | Minimize total expenditure (internal fuel cost + 3PL fixed rental + loaded/empty km rates) | Minimize total transport cost | Maximize total closed-loop profit ($Z_1$: revenue minus WMC, TC, SC, OCWM, PCTW, PCNW) | Rerouting travel distance (implicit) | N/A (no formal routing cost model) |
| Risk / Secondary Objective | None (zero disease, biosecurity, or contamination metrics) | **Min–Max** peak infectious exposure ($\max I_{ij}(T)$, VanUlden + S–I) | **None** for biosecurity risk; Min workload deviation ($Z_2$) & Min carbon emission charge ($Z_3$) | Between-farm PRRSV transmission probability (simulation) | PRRSV outbreak dissemination probability across scenarios |
| Trade-off Analysis | No Pareto front (single-objective convergence comparison across 6 metaheuristics) | Yes — exact 2-stage (`A0`) & weighted (`A1`) $\varepsilon$-constraint MIPs + heuristic sweeps `A3`/`A4` (using `P3` split `A2`) & `NSGA-II` (`A5`) | Policy variants `Model 3A`/`3B` solved via 3 scalarizations (`NHFP` Model 4B, `NLP`, `GCM`) and ranked to 1 compromise plan via **TOPSIS** | Rule-based scenario comparison (no Pareto front) | Three C&D scenarios: realistic, optimistic, no-C&D |
| Operational Features | Multi-depot (`2–8`), multi-product (`r`), delivery-before-pickup precedence, selective backhauling, 3PL outsourcing, split delivery/pickup, hard TW | Single depot, multi-disposal centers ($l_j$), capacity ($Q$), catastrophe avoidance | Multi-echelon closed-loop waste/LFG/CNG/electricity flows, soft TW, carbon cap-and-trade & tax | Empirical movement traces & farm biosecurity tiers | 1,190 vehicle movements & 753 empirical truck-wash logs |
| Uncertainty Layer | Deterministic parameters ($d_{jr}, D_{ij}, \text{tra}_{ij}, [e_i,\gamma_i], E, P_k, H, L$) | Deterministic parameters | `TNHFN` on waste supply & plant capacities ($\tilde{\check{a}}, \tilde{\check{b}}$), defuzzified via average ranking $\mathfrak{R}$ | Stochastic agent-based transmission simulation | Stochastic network simulation (`10,000` iterations, R/`igraph`) |
| Biosecurity & C&D Mechanism | None (zero biosecurity constraints, zero C&D washing; split delivery permitted) | None (traffic-incident infectious exposure along arcs) | None (waste hazards mitigated only indirectly via VRP time windows & carbon cap-and-trade) | Sequence-dependent contamination & imperfect C&D scoring | Empirical imperfect C&D wash frequency & residual attenuation |
| Mathematical Formulation | Compact 3-index arc-flow MILP (`Eqs. 1–20`: $X_{ijk}, Y_k, Z_{jrk}, h_{ik}$, precedence Eq. 11, DFJ subtours) | Two-commodity bi-objective MIP | Multi-echelon closed-loop network-flow MILP with VRP time windows (arc binary $\eta$) | No formal MILP (agent-based simulation + rules) | No formal MILP (probabilistic contact network) |
| Solution Method | LINGO 16.0 MILP (`1A–6A` `Glob`, `6B` `Best` at `48 h` [`2,880 min`] cap, `7A–11B` not reported) + `EAGWO` (`Go 1.19`) vs. `PSO`/`DE`/`ISADE`/`SCSO`/`GWO` | Exact MIPs `A0`/`A1` (`#1–#6`) + $O(mn^4)$ `P3` split `A2` inside `A3` (TSP op.) / `A4` (no TSP) & `NSGA-II` (`A5`) | `Model 3A`/`3B` variants solved by `NHFP` (Model 4B), `NLP`, and `GCM`, ranked by **TOPSIS** (`3A` + `NHFP` selected) | Stochastic ABM + rule-based rerouting | Monte Carlo backward/forward infection chain analysis |
| Data Source & Scale | `8`-node validation example + `22` Thai feed-manufacturing datasets (`1A–11B`: `2–30` delivery, `2–20` pickup, `2–8` depots, `3–10` vehicles; Table 6) | 12 Solomon-derived medical-waste instances (`#1–#6`: `11–16` vertices / `8–13` institutions, `2` sites; `#7–#12`: `31–101` vertices / `27, 27, 46, 46, 70, 95` institutions, `3–5` sites; Table 5) | 2 hypothetical numerical examples (`Ex. 6.1`: `CAP = 1500`, `3` options in `3A`; `Ex. 6.2`: `CAP = 4500`, `6` options across `3A`/`3B`; 8 sources, 2 TS, 5 plants) + prior-model Table 13 | Real US swine epidemiological & movement data | Real US swine system (`45` sites, `7` trucks, `753` washes) |
| Key Strengths | Explicit Thai animal-feed MILP unifying 3PL outsourcing, delivery-before-pickup precedence & selective backhauling; mean `HP = 97.6%` ($R_{\text{math}}/R_{\text{proposed}}\times 100$ on `1A–6B`) & `RI = 38.1%` saving vs. practice (`1A–11B`) | Rigorous catastrophe-avoiding Min–Max infectious risk; exact `A0`/`A1` + scalable `A3`/`A4`/`A5` over fixed disposal centers | Handles truth/indeterminacy/falsity hesitancy (`TNHFN`) & carbon cap-and-trade + tax (`Model 3A`/`3B`) in closed-loop waste flows | Quantifies vehicle-mediated between-farm PRRSV spread and imperfect C&D rerouting benefit (up to 42% infected–uninfected contact reduction even at 0% C&D efficacy and up to 100% at 100% C&D, at up to +81% C&D events and +54% vehicle distance) | Empirical `753`-wash calibration showing routine imperfect C&D keeps spread near optimistic bounds |
| Key Limitations | Single-objective cost only; permits split deliveries (raises cross-farm contact); multi-product without compartment hoppers or $V_{\text{small}}$ road bans; LINGO hits `48 h` on `6B` (`7A–11B` unreported); no biosecurity/C&D or uncertainty | Medical-waste S–I incident model (not feed C&D); single depot; deterministic risk; `A1` needs repeated MILPs + $\theta$ tuning; **`A3`** mean gap `18.79%` risk / `16.27%` cost on `#1–#6` | No quantitative biosecurity risk objective; average (non-conservative) ranking defuzzification; `NHFP`/`NLP`/`GCM` + `TOPSIS` gives 1 compromise point per method, missing full Pareto front; no vehicle contamination state or C&D | Heuristic simulation only; no exact bi-objective optimisation or Pareto frontier | Descriptive simulation only; no routing cost objective or prescriptive solver |
| Role in `BA-VRP` | **Operational Animal-Feed VRP MILP Anchor** (Southeast Asian industrial feed-distribution baseline) | **Bi-Objective & Algorithmic Benchmark** (Min–Max risk + `A0`/`A1`/`A3`/`A4`/`A5` adaptation source) | **Epistemic Uncertainty Anchor** (neutrosophic hesitant-fuzzy $(T, I, F)$ lineage in waste VRP) | **Veterinary Domain Calibrator** (sequence contamination & rerouting evidence) | **Empirical C&D Calibrator** (imperfect wash residual $\delta_h$ & frequency evidence) |
| Ch. 5 Empirical Re-Implementation? | **No** (structural operational-feature anchor; `EAGWO` and Thai proprietor datasets are not re-run) | **Yes — as Wang-inspired `BA-VRP` adaptations** (`A0`, `A1`/`A1-Wang2023`, `Wang2023-A3`, `Wang2023-A4`, `NSGA2-VRP` on `BA-VRP` instances; not original medical-waste data) | **No** (structural uncertainty & scalarisation contrast; `NHFP`/`TOPSIS` waste model is not re-run; Table 13 compares against Xu, Midya, and Giri & Roy) | **No** (epidemiological parameter & sequence-carryover motivation) | **No** (empirical $\delta_h \in (0.15, 0.35)$ residual calibration range) |
| What Borrowed | Multi-depot dispatch, heterogeneous internal + outsourced 3PL fleet ($F_{\text{out}}$), selective backhauling ($q_i^{\text{backhaul}}$), and hard farm time windows | Fixed-facility Min–Max catastrophe-avoiding risk objective and $\varepsilon$-constraint / split / `NSGA-II` benchmark framework | Single-valued neutrosophic $(T, I, F)$ epistemic representation for scarce/hesitant data | Sequential farm-to-farm contamination buildup and imperfect C&D attenuation principle | Empirical calibration range for imperfect post-wash pathogen residual $\delta_h \in (0.15, 0.35)$ |
| What Extended | Prohibits split deliveries (`Eq. 4.12`), adds compartments + $V_{\text{small}}$ bans + multi-trip 30-min reloads, embeds SVNS/TFN uncertainty and continuous C&D memory $\rho$ ($\delta_h, z$), and replaces 48-h arc-MILP + single-objective metaheuristics with the 3-tier bi-objective Pareto spine (`A2-Profile`, `A2-Beam`, `Evo-HGS-LNS-9C`) | Replaces memoryless S–I arc risk with path-dependent $\rho$/C&D dynamics and replaces MILP-heavy `A1` / `A3`/`A4`/`A5` with zero-MILP exact `A2-Profile` (`223.1×` Static, `2.30×` Memory), `A2-Beam-VRP`, and zero-MILP `Evo-HGS-LNS-9C` ($n \le 400$) | Replaces average ranking defuzzification & single-point `TOPSIS` without disease risk by conservative right $\alpha$-cut ($U_{0.80}$), catastrophe-avoiding Min–Max $\Omega$, In-Solver Credibility / `50k` MC audit, and exact non-convex Pareto enumeration | Embeds sequential contamination accumulation and imperfect C&D directly inside exact ESPPRC pricing & Set-Partitioning | Embeds calibrated imperfect residual $\delta_h$ into exact multi-scale optimisation with formal Lean 4 proofs (`27` core theorems) |

Table B.2. Extended head-to-head positioning matrix (Part I: Problem Scope, Network Architecture, and Fleet Operations, Criteria 1–10) comparing the three locked fixed-facility VRP key papers against this thesis (`BA-VRP`).

| Criterion | Key Paper 1: Sessomboon et al. (2025) | Key Paper 2: Wang et al. (2023) | Key Paper 3: Ghosh & Roy (2023) | This Thesis (`BA-VRP` — Fixed-Station Biosecure VRP) |
| --- | --- | --- | --- | --- |
| **Title & DOI** | *Multi-depot and product VRP with precedence constraint and selective backhauling in animal feed manufacturing* (`10.1080/21681015.2024.2405113`) | *Routing optimization for medical waste collection considering infectious risk and multiple disposal centers* (`10.1016/j.eswa.2023.121035`) | *Closed-loop multi-objective waste management through VRP in neutrosophic hesitant fuzzy environment* (`10.1016/j.asoc.2023.110854`) | ***A Fuzzy–Neutrosophic Biosecurity-Aware Vehicle Routing Model for Animal-Feed Distribution*** |
| **Year & Venue** | `2025` — *J. Ind. Prod. Eng.* (Q1/Q2) | `2023` — *Expert Syst. Appl.* (Q1) | `2023` — *Appl. Soft Comput.* (Q1) | **`2026` — M.Eng. Thesis (IEM-IU, VNU-HCMC)** |
| **Keywords** | precedence constraint; selective backhauling; pickup and delivery; multi-depot; EAGWO | medical waste collection; routing optimization; infectious risk; multiple disposal centers; ε-constraint | multi-objective waste management; VRP; carbon policy; NHFP; global criterion method and TOPSIS | **vehicle routing problem; animal-feed biosecurity; contamination memory; neutrosophic fuzzy modeling; exact Pareto optimization** |
| **Problem Statement (Fact & Figure)** | Uncoordinated internal feed trucks and 3PL carriers inflate feed/raw-material transport cost; route sequencing & outsourcing cut cost by `38.1%` (`RI`, `1A–11B`) and achieve mean `HP = 97.6%` ($R_{\text{math}}/R_{\text{proposed}} \times 100$ across LINGO-benchmarked `1A–6B`). | Post-COVID-19 medical-waste surges (+40% globally; China 3,233 → 6,200 t/day) amplify public infectious exposure during multi-center collection. | Closed-loop urban waste networks balance economic profit, social workload deviation, and $\text{CO}_2$ cap-and-trade/tax charges under uncertain supply and capacity. | **Feed trucks account for 9.2%–12% of between-farm swine infections (Galvis et al., 2022) and one ASF incursion triggers 100% herd culling; dispatchers must balance daily cost against peak transmission risk over fixed active C&D wash stations ($y_w = \bar{y}$).** |
| **Target Decision-Maker** | Thai commercial animal-feed manufacturer (central mill $\Theta$, 3PL depots $D$, farms $L$, warehouses $B$) | Municipal medical-waste collection operator | Municipal closed-loop solid-waste management operator | **Vietnamese animal-feed producer serving a multi-depot provincial zone under ASF threat** |
| **Multi-Depot (`MD`)** | `✓` (`1` central mill $\Theta$ + external 3PL depots $D$, `2–8` depots) | `—` (single depot $v_0$; `2–5` fixed disposal centers $V_D$) | `n/a` (multi-echelon waste sources, fixed transfer stations $L$, and plants; not comparable to vehicle-dispatch depots) | **`✓` ($|D| \ge 1$; single mill as special case)** |
| **Heterogeneous Fleet & Access (`HF`, `MC/Acc.`)** | `HF: ✓` / `MC/Acc.: —` (internal $K_F$ & 3PL $K_S$ trucks + multi-product $r \in R$; no compartment hoppers or $V_{\text{small}}$ bans) | `—` (homogeneous fleet, uniform capacity $Q$) | `—` (continuous flows; no heterogeneous fleet or compartments) | **`✓` (multi-class `3t/4t/6t`, multi-compartment hoppers + hard $V_{\text{small}}$ road bans)** |
| **Shared Resources** | `—` (shared 3PL depots $D$ & warehouses $B$; no C&D wash stations) | `✓` (shared fixed capacitated disposal centers $V_D$, cap $l_j$) | `✓` (shared transfer stations and treatment/energy plants) | **`✓` (shared active C&D wash stations $\bar{W}$ with daily slot cap `ws_cap` + shared depots/fleet)** |
| **Multi-Trip (`MT`)** | `—` (single-tour VRP with hard time windows $[e_i, \gamma_i]$) | `—` (single trip per vehicle) | `—` (period flow; no timed multi-trip vehicle scheduling) | **`✓` (up to 5 trips/truck/day with 30-min depot reload buffer)** |
| **Split Delivery** | `✓` (allowed on oversubscribed set $U$ when $d_{jr} > b_k$, Eqs. 2–3, 15) | `—` (single visit per hospital, Assumption 2) | `✓` (continuous flows $x_{il}, y_{lm} \ge 0$ split across facilities) | **`—` (exact single visit $\sum_r a_{ir} x_r = 1$ by biosecurity design to avoid repeated gate entries, Eq. 4.12)** |

Table B.3. Extended head-to-head positioning matrix (Part II: Epistemic Uncertainty, Mathematical Formulation, Multi-Scale Solvers, and Verification, Criteria 11–20) comparing the three locked fixed-facility VRP key papers against this thesis (`BA-VRP`).

| Criterion | Key Paper 1: Sessomboon et al. (2025) | Key Paper 2: Wang et al. (2023) | Key Paper 3: Ghosh & Roy (2023) | This Thesis (`BA-VRP` — Fixed-Station Biosecure VRP) |
| --- | --- | --- | --- | --- |
| **Stage 1 — Input & Uncertainty (`I`)** | Deterministic demands ($d_{jr}$), asymmetric $D_{ij}/\text{tra}_{ij}$, TW $[e_i, \gamma_i]$, fuel $E$, and 3PL tariffs ($P_k, H, L$); no uncertainty | Deterministic parameters; VanUlden box + S–I incident exposure engine; no epistemic uncertainty | `TNHFN` on waste supply & plant capacities ($\tilde{\check{a}}, \tilde{\check{b}}$), pre-defuzzified via average ranking $\mathfrak{R} = \frac{a+b+c}{3} s(\tilde{\hat{A}})$ | **Multi-source SVNS $(T,I,F)$ (5 scenarios) $\to$ max-$I$ $\to$ TFN $\to$ right $\alpha$-cut $U_{0.80}$ (Eq. 4.1) + parallel `R4.3` TFN audit, In-Solver Credibility ($\text{Cr} \ge 0.90$), & Late-Defuzzification** |
| **Stage 2 — Mathematical Model (`P`)** | Compact 3-index arc-flow MILP (Eqs. 1–20): binary $X_{ijk}$, dispatch $Y_k$, split load $Z_{jrk}$, precedence (Eq. 11), Big-$M$ TW, DFJ subtours | Two-commodity arc-flow bi-objective MIP across fixed capacitated disposal centers | Multi-echelon closed-loop network-flow MILP with VRP time windows (arc activation $\eta \in \{0,1\}$) | **Fixed-station ($y_w = \bar{y}$) Set-Partitioning master ($x_r$) + C++17 ESPPRC contamination-memory pricing (Eqs. 4.13–4.14), separating transport & biosecurity groups `(G1)–(G9)` (Eqs. 4.6–4.12)** |
| **Decision Outputs (`O`)** | Internal vs. 3PL dispatch ($Y_k$), route sequences ($X_{ijk}$), split loads ($Z_{jrk}$), start times ($h_{ik}$) | Complete Pareto set of collection routes & disposal-center assignments $(f_1^*, f_2^*)$ | Single TOPSIS-selected compromise plan for multi-echelon flows ($x, y, z, E$) and active arcs ($\eta$) | **Verified daily route selections $x_r$, intermediate C&D wash rosters ($w_{hr}$), multi-trip schedules, and complete cost–risk Pareto frontier $\{(Z_{\text{cost}}^*, \Omega^*)\}$** |
| **Compliance & Penalties** | Hard TW $[e_i, \gamma_i]$, delivery-before-pickup precedence (Eq. 11), and 3PL tariffs ($P_k, H, L$); zero biosecurity/C&D rules | Hard peak-risk cap ($\max I_{ij}(T) \le \varepsilon$), vehicle cap $Q$, and disposal cap $l_j$; no wash fee | Soft TW penalty (`PCTW`), uncollected penalty (`PCNW`), carbon cap-and-trade (`CAP`) & plant carbon taxes | **Hard biosecurity barriers (forbidden unwashed red-farm $\to$ depot return via dirty flag $z$, peak cap $\Omega \le \varepsilon$, $V_{\text{small}}$ bans) + C&D wash fee ($c_{\text{wash}} = 30$) & 3PL fee ($F_{\text{out}} = 2000$)** |
| **Risk Definition** | **None** (zero disease, contamination-memory, or C&D metrics) | **Min–Max** peak load-dependent infectious exposure ($\max I_{ij}(T)$ via VanUlden + S–I); memoryless | **None** (hazards addressed only indirectly via time windows and $\text{CO}_2$ emission charges) | **Continuous path-dependent contamination memory** $\rho \in [0,1]$ (Eqs. 4.2–4.5: $\rho \oplus s$, decay $e^{-0.005 d_{ij}}$, imperfect C&D $\delta_h \rho$) + **Min–Max peak arc risk** $\Omega = \max_r \omega_r x_r$ |
| **Objectives** | Single objective (Eq. 1) — minimize total transport expenditure | Bi-objective — min total transport cost vs. min–max peak infectious risk | Tri-objective — max system profit ($Z_1$), min workload deviation ($Z_2$), min carbon charge ($Z_3$) | **Bi-objective** — min daily logistics cost ($\sum c_r x_r$, Eq. 4.6) vs. min–max peak arc biosecurity risk ($\Omega = \max_r \omega_r x_r$, Eq. 4.7) |
| **Solution Method & Pros/Cons Fit** | LINGO 16.0 MILP (`1A–6A` `Glob`, `6B` `Best` at `48 h` [`2,880 min`] cap, `7A–11B` not reported) + `EAGWO` (1-objective cost) | Exact MIPs `A0`/`A1` (`#1–#6`) + $O(mn^4)$ `P3` split (`A2`) in **`A3`** (`18.79%` risk / `16.27%` cost mean gap on `#1–#6`) & no-TSP `A4` + `NSGA-II` (`A5`) | Policy variants `Model 3A`/`3B` solved via `NHFP` (Model 4B), `NLP`, and `GCM`, ranked by **TOPSIS** (`Model 3A` + `NHFP` chosen; 1 compromise point/method) | **Tier 1 Exact `A2-Profile` (`0` MILPs; `0.176 s` Static [`223.1×`], `55/55` QOBLIB `30.2 ms`) & Hybrid Baldacci SP ($n = 20..25$); Tier 2 64/128b `A2-Beam` ($n \in \{35..100\}$); Tier 3 `0`-MILP `Evo-HGS-LNS-9C` + `PostPolish_StrictDom` ($n = 100..600$, `-6.11%`)** |
| **Case Study & Data (`5W1H`)** | `8`-node worked example + `22` Thai feed datasets (`1A–11B`: `2–30` delivery + `2–20` pickup, `2–8` depots, `3–10` trucks; Table 6) | 12 Solomon-derived medical-waste instances (Table 5): `#1–#6` small (`8–13` institutions, `2` sites) & `#7–#12` large (`27, 27, 46, 46, 70, 95` institutions, `3–5` sites) | 2 hypothetical numerical examples (`Ex. 6.1`: `CAP = 1500`, `3` options in `3A`; `Ex. 6.2`: `CAP = 4500`, `6` options across `3A`/`3B`; 8 sources, 2 TS, 5 plants) | **`185` BA-VRP ($n = 6..600$) + `35` addl. QOBLIB `XSH-21..55` (`220` unique synthetic/benchmark instances):** VN `12`-farm grid + `M = 55` + Solomon $n \in \{35, 55, 100\}$ + `56` `vrp9` + `50` multi-depot ($n = 100..600$) |
| **Evaluation & Verification (4 Pillars)** | `10` runs/dataset vs. LINGO (`1A–6B`: mean `HP = 97.6%`, Eq. 32), Current Practice (`1A–11B`: mean `RI = 38.1%`, Eq. 33), `PSO`, `DE`, `ISADE`, `SCSO`, `GWO`; SPSS paired $t$-tests | Small `#1–#6` exact vs. `A0`/`A1`/`A3`/`A4`/`A5` (Wilcoxon 95%, HV); vehicle (`0.75Q`) & center (`0.75/1.25 l_j`) sensitivity | TOPSIS ranking (`Model 3A` + `NHFP = 1.0`) + qualitative Table 13 comparison vs. Xu, Midya, and Giri & Roy; sensitivity on $T_{\max}$, supply, demand & $(\alpha,\beta,\gamma,\delta)$ | **(1) Multi-scale & exactness:** `Exp 2/4`, `M = 55`, `55/55` QOBLIB, Hybrid $n = 20..25$, Solomon $n \in \{35..100\}$ (single-pass $p = 7.35 \times 10^{-7}$ + 10-seed equal-time control), `TestLarge30` (`360/360`), `PostPolish` ($n = 400..600$), 3-layer oracle (`Gurobi 14.0` & `CPLEX 22.2`) + **27 core Lean 4 theorems (`0 sorry`)**; **(2) Sensitivity:** $\alpha \in [0,1]$, `50k × 8` MC (`52.12% → 14.38%` on `224` matched pairs; `52.56%` [`240/240`] vs. `14.38%` [`224/240`]), `B0–B5` (`91` solves); **(3) Impact:** `M0/M2` PoB (`+23.65%`–`+60.32%`); **(4) 3-Regime SOP** |
| **Conclusion & Gap Closed** | Establishes industrial Thai feed-VRP MILP with backhauling & 3PL, but minimizes cost alone, permits split delivery, hits `48 h` LINGO cap on `6B` (`7A–11B` unreported), and omits biosecurity/C&D & uncertainty. | Establishes exact Min–Max infectious-risk VRP over fixed disposal centers, but lacks epistemic fuzzy inputs, path-dependent contamination memory, and C&D washing. | Demonstrates `TNHFN` + `NHFP`/`NLP`/`GCM` + `TOPSIS` (`Model 3A`/`3B`) for closed-loop waste flows, but lacks a biosecurity risk objective, uses non-conservative average ranking, and outputs 1 point. | **Addresses all 4 gaps on Fixed-Station benchmarks ($n = 6..600$): prohibits split delivery (Eq. 4.12), unites SVNS/TFN right $\alpha$-cut & in-solver credibility scoring, continuous C&D memory $\rho$, exact `A2-Profile` + Baldacci Hybrid ($n \le 25$), 64/128b `A2-Beam`, and `Evo-HGS-LNS-9C` + `PostPolish_StrictDom` with 27 core Lean 4 theorems—reserving endogenous station opening ($y_w \in \{0,1\}$) for Companion Paper 2 (`BA-LRP`, Section 6.4).** |

## Appendix C Reproducibility Package

This appendix provides a self-contained reproducibility package linking the mathematical model and worked example in Chapter 4 to exact frozen inputs (`Section C.1`), concise core solver code excerpts (`Section C.2`), verified multi-tier solver outputs and the complete benchmark file provenance index (`Section C.3`, **Table C.4**), commit-pinned companion theoretical review links (`Section C.4`), and a one-page canonical mathematical formulation (`Section C.5`). Complete datasets, raw JSON/CSV archives, build scripts, and offline reference snapshots are packaged outside the manuscript in the accompanying Midterm submission folders so all experiments remain independently verifiable without bloating the printed thesis.

### C.1 Example Input

**Table C.1** summarises the exact input configuration and solver settings used in the Chapter 4 worked example (**Section 4.7**), matching the single-depot continuous contamination-memory `Exp 2B` protocol of Section 5.2 (`experiments/ba_vrp_benchmark/data/ch4_cg_instance.json`). Complete raw dataset files and full experimental logs are packaged inside folder `3. Database and result file/` of the Midterm submission archive rather than printed in full here.

Table C.1. Summary of exact input specification and solver configuration for the Section 4.7 worked example (`ch4_cg_instance`, `Exp 2B`).

| Attribute | Value / Setting | Units & Notes |
|:---|:---|:---|
| **Source File & Runner** | `experiments/ba_vrp_benchmark/data/ch4_cg_instance.json` $\to$ `bavrp_profile_bin` | Invoked identically by `run_exp2_clean.py` (`Exp 2B`) and `verify_ch4_worked_example.py` |
| **Instance ID & Variant** | `ch4_cg_instance` (single-depot `§5.2` reduction, `12` farms, `23` physical nodes) | `Depot 0` at `(50, 50)`; `12` farms on `[10, 90]^2` km (`RAW_COORDS`); distinct from 2-depot `§4.6` |
| **Risk Mode & SVNS Scenario** | `mode = 1` continuous memory; `notebook_baseline` ($\alpha = 0.80$ right $\alpha$-cut) | `s = 0.28 / 0.33 / 0.74`, `GS = 0.1504 / 0.3484 / 0.79692`, `HIGH = {3, 6, 9, 12}` |
| **Peak Risk Threshold ($\varepsilon$)** | Operational target **$\varepsilon = 25.0$** (`eps_max = 120.0` full Pareto sweep) | `0–100` risk scale; $s_{\text{clean}} = 0.150$, $\delta_h = 0.250$, $\lambda = 0.005\text{ km}^{-1}$ |
| **Exogenous Active C&D Set ($\bar{W}$)** | $\bar{W} = \{13, 18, 20, 22\} \equiv \{W_1, W_6, W_8, W_{10}\}$ (`ws_cap = 2`, `w_max = 2`) | Fixed active parameter ($\bar{y}_w = 1$ on $\bar{W}$); `c_wash = 30` units, `t_wash = 20` min |
| **Fleet & Shift Constraints** | Homogeneous $|K| = 10$, $Q = 40$, $H = 800\text{ min}$, `t_service = 10` min | `QF = [0, 15, 0, 15, 0, 15, 0, 15, 0, 15, 0, 15, 0]` (`90` demand units total) |

Below is the verbatim structured excerpt of `ch4_cg_instance.json` (showing schema scalars, demand vector, representative depot/farm/wash rows of `CST`, `TT`, and `DEC`, and the exact `notebook_baseline` SVNS vectors) paired with the 2-line deterministic C++17 `stdin` header:

```json
// C++17 stdin header (run_exp2_clean.py -> bavrp_profile_bin):
// Line 1: mode=1 HOR=800 CAP=40 NVEH=10 wcap=2 allow_dw=0 join=1 eps_max=120.0
// Line 2: n_active_ws=4  active_ws=[13, 18, 20, 22]
{
  "NN": 23, "HOR": 800, "CAP": 40, "NVEH": 10,
  "FARMS": [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12],
  "WS": [13, 14, 15, 16, 17, 18, 19, 20, 21, 22],
  "QF": [0, 15, 0, 15, 0, 15, 0, 15, 0, 15, 0, 15, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0],
  "CST_row0_to_F1..F6": [36, 42, 50, 44, 44, 44],
  "CST_F3_to_F7_and_W1": {"3->7": 20, "7->13": 25, "13->0": 15, "c_wash_add": 30},
  "DEC_sample": {"0->1": 0.8350, "0->6": 0.7996, "6->13": 0.7520, "13->0": 0.9240},
  "scenarios": {
    "notebook_baseline": {
      "S":  [0.0,0.28,0.33,0.74,0.33,0.28,0.74,0.28,0.28,0.74,0.33,0.28,0.74],
      "GS": [0.0, 0.1504, 0.3484, 0.79692, 0.3484, 0.1504, 0.79692, 0.1504, ...],
      "HIGH": [0, 0, 0, 1, 0, 0, 1, 0, 0, 1, 0, 0, 1],
      "sc": 0.15, "dH": 0.25
    }
  }
}
```

### C.2 Core Algorithm Code

Rather than printing full multi-thousand-line C++17 and Python files in the printed thesis, **Table C.2** indexes the core solver routines implemented in `vkas0812-sys/ba-vrp` directly against Section 4.5's pseudocode blocks, followed by concise verbatim code excerpts for all three solver tiers. Complete source trees, `Makefile` build rules, execution commands, and Python dependency manifests are packaged in folder `4. Code/` of the Midterm submission bundle.

Table C.2. Provenance index mapping Chapter 4 solver pseudocode to native C++17 and Python source routines (`vkas0812-sys/ba-vrp`).

| Solver Tier | Ch. 4 Algorithm | Source File Path | Core Function(s) & Lines | Algorithmic Mechanism Shown in Excerpt |
|:---|:---|:---|:---|:---|
| **Tier 1 (Exact)** | `Algorithm 4.1` (`§4.5.2`) | `experiments/ba_vrp_benchmark/bavrp_profile_engine.cpp` | `main()` (`L169–188`, `L374–413`) | `(mask, wcode)` Route Skyline filter & `lsb`-anchored bitmask join |
| **Tier 2 (Matheuristic)** | `Algorithm 4.2` (`§4.5.3`) | `experiments/ba_vrp_benchmark/bavrp_vrp_beam_price.cpp`; `run_vrp_large_n55_benchmark.py` | `price_vrp_beam_64_cpp()` (`L201–237`); `solve_vrp_cover_ip()` (`L728–769`) | Exact-mask 64-bit zero-state 3-SR pricing & 0–1 Set-Partitioning Cover IP |
| **Tier 3 (Metaheuristic)** | `Algorithm 4.3` (`§4.5.4`) | `experiments/full_operational_vrp_benchmark/hgs_lns_9c.py` | `solve_hgs_lns_9c()` (`L1634–1650`, `L1686–1691`) | Adaptive LNS destroy–repair step & zero-MILP anytime Pareto archive return |

*Excerpt C.2.1 — Tier 1 `A2-Profile`: Route Skyline filtering & `lsb`-anchored cover join (`bavrp_profile_engine.cpp`):*

```cpp
// Stage B: Route Skyline filtering within (mask, wcode)
int mw_key = cur.mask * NW_STATES + cur.wcode;
bool dom = false;
for (int o = completed_head[mw_key]; o >= 0; o = pool[o].next_in_bucket) {
    if (pool[o].cost <= c2 && pool[o].omega <= om2 + 1e-11) { dom = true; break; }
}
if (!dom) { /* remove newly dominated endpoints, push end_id to skyline */ }

// Stage C: Symmetry-broken lsb(S_bar) cover join (Theorem 18, 0 MILPs)
for (int mask = 0; mask < FULL_MASK; ++mask) {
    if (dp[mask].empty()) continue;
    int anchor = __builtin_ctz(FULL_MASK ^ mask);
    for (const auto& [scode, sky] : dp[mask]) {
        for (const auto& fr : by_first[anchor]) {
            if ((mask & fr.mask) || any_station_over_cap(scode, fr)) continue;
            int nmask = mask | fr.mask;
            for (const auto& ce : sky) {
                if (ce.n_routes + 1 > nveh) continue;
                int nc = ce.cost + fr.cost;
                double nom = std::max(ce.omega, fr.omega);
                prune_and_insert_skyline(dp[nmask][ncode], nc, nom, ce, fr.id);
            }
        }
    }
}
```

*Excerpt C.2.2 — Tier 2 `A2-Beam-VRP`: Exact-mask 3-SR pricing (`bavrp_vrp_beam_price.cpp`) & Cover IP (`run_vrp_large_n55_benchmark.py`):*

```cpp
// Exact-mask bucket (mask, node, nw): apply 3-SR dual with 0 extra state bits
double nrc = rc + static_cast<double>(CST[node * NN + b]) - pi[b];
for (int64_t s = 0; s < n_sr; ++s) {
    uint64_t tm_s = sr_masks[s];
    if ((tm_s & bit) && __builtin_popcountll(mask & tm_s) == 1)
        nrc -= sr_duals[s];
}
BucketKey key{nm, static_cast<int32_t>(b), static_cast<int32_t>(nw)};
```

```python
# Pure 0-1 Fixed-Station Set-Partitioning VRP Cover IP (solve_vrp_cover_ip)
valid = [c for c in cols_list if c["omega"] <= eps + 1e-9]
c_vec = np.array([c["cost"] + 1e-5 * c["omega"] for c in valid], dtype=np.float64)
# Rows: exact farm cover == 1, active wash <= ws_cap, fleet routes <= nveh
res = milp(c_vec, integrality=np.ones(nC), bounds=Bounds(np.zeros(nC), np.ones(nC)),
           constraints=LinearConstraint(mat, lhs, rhs),
           options={"time_limit": tl, "mip_rel_gap": 0.0, "threads": 1})
chosen = [valid[k] for k in range(nC) if res.x[k] > 0.5]
```

*Excerpt C.2.3 — Tier 3 `Evo-HGS-LNS-9C`: Adaptive LNS destroy–repair loop & zero-MILP archive finalization (`hgs_lns_9c.py`):*

```python
# Core Evo-HGS-LNS-9C inner destroy-repair-VND loop (0 MILP calls)
q = rng.randint(q_lo, min(p.n_farms - 1, q_hi))
victims = _select_destroy_farms(fast, geo, cur, d_op, q, genome, rng,
                                force_bottleneck=is_bn)
partial, unass = _remove_farms_smart(fast, cur, victims, pool)
cand, touched = _repair_state_fast(fast, geo, partial, unass, r_op, eps,
                                   genome, rng, pool)
if genome.use_vnd and time.perf_counter() < deadline:
    cand = _run_biosecurity_vnd(fast, geo, cand, eps, touched, genome, pool,
                                deadline=deadline)
archive.append(cand); tracker.add_record(cand.to_record())
# Finalization (outside inner loop): milp_calls == 0; SP post-polish is optional Tier 3+
fin = tracker.finalize_front(); fin["milp_calls"] = 0
fin["harvested_cols"] = skyline_prune_3d(list(pool.values()), by_group=True)
```

### C.3 Example Output

To prevent mixing numbers across incompatible runs, **Table C.3** pairs exact verification and benchmark outputs for all three tiers strictly from their native provenance runs: (1) exact **`A2-Profile`** from the identical run in **Section 4.7** and **Section C.1**, (2) **`A2-Beam-VRP`** on Solomon $n = 55$ (`sol_c1_n55`, Section 5.5), and (3) **`Evo-HGS-LNS-9C`** on multi-depot `TestLarge30` $n = 400$ (`vrp9_n400_05`, `seed = 42`, contrasting base `0`-MILP `§5.9.2` against the pre- vs. post-`PostPolish_StrictDom` pair in `§5.9.7`).

Table C.3. Verified solver output records across the three-tier `BA-VRP` architecture (worked example `n = 12` and full-scale `n = 55, 400` benchmarks).

| Solver Tier & Provenance | Instance ID & Budget / Seed | Optimal / Best Cost | Peak Risk $\Omega$ | Validator Status | Certification Status |
|:---|:---|:---:|---:|:---:|:---|
| **Tier 1: `A2-Profile`** (exact `§4.7` / `§C.1` run) | `ch4_cg_instance` (`Exp 2B`, `notebook_baseline`, $\varepsilon = 25.0$, 1-thread, deterministic) | **`612`** (`3` routes, `4` washes) | **`24.929893`** (`2→10`) | `PASS` (`validate_bavrp_solution`, `violations=[]`) | **Certified `0.00%` Globally Exact** (`90` Pareto pts, `0` MILPs) |
| **Tier 2: `A2-Beam-VRP`** (`§5.5`, `vrp_large_scale_n55_runs.csv`) | `sol_c1_n55` ($n = 55$, `6` active $\bar{W}$, `laya`, deterministic `budget_s = 30.0`, `wall_s = 18.50 s`) | **`926`** best cost (`0.00%` gap vs. union; HV `0.83184`) | **`10.991`** min $\Omega$ (`6` Pareto pts) | `PASS` (`validate_general_bavrp_solution`) | **Verified Primal-Feasible Matheuristic** (not globally exact) |
| **Tier 3: `Evo-HGS-LNS-9C`** (`§5.9.2`, base `0`-MILP pre-polish) | `vrp9_n400_05` ($n = 400$, clustered, `seed = 42`, `budget_s = 10.0`, `runtime = 10.32 s`, `milp_calls = 0`) | **`10675.0`** (`best_cost`; HV `0.16434`) | **`21.0975`** min $\Omega_{\text{late}}$ (`21` Pareto pts) | `PASS` (`validate_pure_vrp_solution`) | **Verified Primal-Feasible Metaheuristic** (`0` MILPs, pre-polish) |
| **Tier 3 vs. Tier 3+ (`§5.9.7`)** (`audit_sp_polish_part1_8inst.csv`) | `vrp9_n400_05` (`seed = 42`): `HGS_1x` (`10.00 s`, `0` MILP) $\to$ `PostPolish_StrictDom` (`10.22 s`, `185.25 ms` Gurobi SP) | **`10898.0` $\to$ `10020.0`** (`-8.057%`, `171` trips) | **`79.7791` $\to$ `79.7791`** ($\Delta\Omega = 0.0000$) | `PASS` (`feasible = True`, `ws_cap_ok = True`) | `0.0%` MIP gap **over `4,117`-col harvested pool only** (not global exact) |

Below is the verbatim stdout & validator verification output for the exact **`A2-Profile`** worked run (`Section 4.7`), together with the verbatim frontier record for `A2-Beam-VRP` (`sol_c1_n55`):

```text
# 1. Exact A2-Profile stdout (Exp 2B ch4_cg_instance, notebook_baseline, eps=25.0):
STATS 11317184 6425949 230093 36885.511458 6164.943666 90
PARETO 596 26.980914 3 153205 3026 64885    # (#19: above eps=25.0)
PARETO 606 25.122821 3 153205 3026 64886    # (#20: +0.12 over eps=25.0)
PARETO 612 24.929893 3 153189 3026 64886    # (#21: OPTIMAL DISPATCH AT eps=25.0)
PARETO 624 24.599687 3 153405 3026 64884    # (#22: tighter risk ceiling)
ROUTE 153189 2747 20 310 24.929893 12 0 12 22 6 4 8 2 10 5 1 13 0
ROUTE 3026 68 1 140 15.907598 5 0 3 7 13 0
ROUTE 64886 1280 6 162 13.267505 5 0 9 11 18 0
# Independent checker: ValidationReport(feasible=True, routing_cost=612,
#   total_cost=612.0, omega=24.929893, violations=[]) -> CERTIFIED EXACT

# 2. A2-Beam-VRP frontier JSON (sol_c1_n55, wall_s=18.5012, verified=True):
[[926, 25.988], [1064, 24.854], [1395, 19.413], [1690, 14.940], [1957, 12.881], [2473, 10.991]]
```

To keep Chapters 3–5 focused on quantitative conclusions rather than crowded inline path lists, **Table C.4** consolidates every benchmark runner script, native C++17 solver engine, independent zero-solver validator, formal proof module, and frozen output dataset referenced across Chapters 3–5 under the Fixed-Station `BA-VRP` workspace (`experiments/ba_vrp_benchmark/`, `experiments/full_operational_vrp_benchmark/`, and `lean/`).

Table C.4. Complete provenance matrix of benchmark scripts, native C++17 engines, independent validators, and frozen result files supporting Chapters 3–5.

| Thesis Section(s) | Verification / Benchmark Role | Script, Engine, or Validator Path | Frozen Input / Output Data & Reports |
|:---|:---|:---|:---|
| **Ch. 3–5 (Global QA)** | Zero-solver feasibility validators, DOCX audit & Lean 4 proofs | `experiments/ba_vrp_benchmark/independent_validator.py`; `validate_fullspec_n100.py`; `experiments/full_operational_vrp_benchmark/validator.py`; `scripts/audit_docx.py`; `lean/BaVrpProofs.lean` | `6/6` core & `10/10` FullSpec fault tests; `31` Lean 4 declarations (`0 sorry`) |
| **§4.6–4.7, §5.2 (`Exp 2`, `Exp 4`)** | Canonical 12-farm exact worked example & asymmetric fleet | `experiments/ba_vrp_benchmark/run_exp2_clean.py`; `verify_ch4_worked_example.py`; `exp4_asymmetric_fleet_demo.py`; `bavrp_profile_engine.cpp` (`bavrp_profile_bin`) | `experiments/ba_vrp_benchmark/data/ch4_cg_instance.json` (`90` / `147` exact pts) |
| **§5.3 (`M = 55` & `QOBLIB`)** | Multi-size Track 1A/1B scaling, `55/55` QOBLIB ablation & Gurobi cross-check | `experiments/ba_vrp_benchmark/run_scaling_benchmark.py`; `bavrp_profile_gen.cpp` (`bavrp_profile_gen_bin`) | `results/SCALING_BENCHMARK_REPORT.md`; `VRP_SCALING_BENCHMARK_REPORT.md`; `vrp_scaling_summary.csv`; `QOBLIB_XSH20_ABLATION_REPORT.md`; `qoblib_xsh20_ablation_summary.json`; `GUROBI_WLS_VS_A2_BENCHMARK_REPORT.md`; `qoblib_55_gurobi_wls_vs_a2.csv`; `qoblib_rep6_gurobi_l2_60s.csv` |
| **§5.4 (Layers 1–3)** | Independent brute-force, Arc-MILP & SP-MILP exact cross-checks (`HiGHS`, `Gurobi`, `CPLEX`) | `experiments/ba_vrp_benchmark/run_exact_verification.py`; `run_cplex_gurobi_5solver_benchmark.py` | `results/EXACT_VERIFICATION_REPORT.md`; `VRP_EXACT_VERIFICATION_REPORT.md`; `CPLEX_GUROBI_5SOLVER_BENCHMARK_REPORT.md`; `exact_bruteforce_oracle.csv`; `exact_arc_baseline.csv`; `layer2_arc_5solvers_cplex_gurobi.csv`; `exact_sp_milp_check.csv`; `layer3_n16_gurobi_wls_vs_a2.csv`; `layer3_sp_n12_5solvers_cplex_gurobi.csv` |
| **§5.5 (`n = 35, 55`)** | Solomon adaptation single-pass & 10-seed equal-budget benchmarks | `experiments/ba_vrp_benchmark/run_vrp_large_n55_benchmark.py`; `run_vrp_large_n55_equal_budget.py`; `bavrp_vrp_beam_price.cpp` (`libbavrpbeam.so`) | `results/VRP_LARGE_SCALE_N55_REPORT.md`; `vrp_large_scale_n55_runs.csv`; `VRP_LARGE_SCALE_N55_EQUAL_BUDGET_REPORT.md` |
| **§5.6–5.7 (`H4` Sensitivity)** | Policy (`M0` vs. `M2`), right $\alpha$-cut spread & fleet sweeps | `experiments/ba_vrp_benchmark/run_vrp_sensitivity_suite.py` | `results/VRP_SENSITIVITY_REPORT.md`; `sensitivity_policy_m0_m1_m2.csv`; `sensitivity_alpha_cut.csv` |
| **§5.9.1 (`Solomon n = 100`)** | Full 9-constraint (`G1–G9`) Solomon 100 benchmark | `experiments/ba_vrp_benchmark/run_solomon_n100_fullspec_benchmark.py`; `libbavrpfullspec.so` | `results/SOLOMON_N100_FULLSPEC_REPORT.md` |
| **§5.9.2 (`n = 100–400`)** | Multi-depot `TestLarge30` (`360` equal-budget runs) | `experiments/full_operational_vrp_benchmark/hgs_lns_9c.py`; `vrp9c_fast_core.cpp` (`libvrp9c_fast.so`) | `experiments/full_operational_vrp_benchmark/results/LARGESCALE_N100_N400_BENCHMARK_REPORT.md` |
| **§5.9.3 (`50k` MC)** | In-solver TFN propagation vs. pre-MIP scalarisation | `experiments/ba_vrp_benchmark/run_fuzzy_pre_vs_post_benchmark.py`; `run_montecarlo_deep_stress.py`; `bavrp_fuzzy_engine.cpp` | `results/FUZZY_PRE_VS_POST_BENCHMARK_REPORT.md`; `MONTECARLO_DEEP_STRESS_REPORT.md` |
| **§5.9.4–5.9.5 (`9C` & `B0–B5`)** | Exact 9C (`#1–#6`, `ch4_full`) & biosecurity constraint ablation | `experiments/full_operational_vrp_benchmark/run_wang2023_small_9c_benchmark.py`; `run_biosecurity_ablation_benchmark.py`; `generate_benchmark.py` | `results/WANG2023_SMALL_9C_BENCHMARK_REPORT.md`; `LOCAL_A2_BENCHMARK_REPORT.md`; `FULL_CH4_G1_G9_BENCHMARK_REPORT.md`; `BIOSECURITY_ABLATION_REPORT.md`; `data/ch4_full_operational_instance.json` |
| **§5.9.6 (`n = 20–25`)** | Hybrid `A2-Pricing` + Lagrangian RC-fixed Gurobi SP-MILP | `experiments/ba_vrp_benchmark/run_hybrid_a2_gurobi_scaling.py`; `bavrp_profile_gen.cpp` | `results/HYBRID_EXACT_N20_N24_SCALING_REPORT.md` |
| **§5.9.7 (`n = 400–600`)** | Optional `Tier 3+` risk-locked Global SP-Polishing audit | `experiments/full_operational_vrp_benchmark/run_hgs_gurobi_sp_polish_n400plus.py`; `audit_sp_polish_n400plus_validity.py` | `experiments/full_operational_vrp_benchmark/results/LARGESCALE_N400_N600_GUROBI_SP_POLISH_REPORT.md`; `audit_sp_polish_part1_8inst.csv` |

### C.4 Companion Theoretical Review

To keep Chapter 2 focused cleanly on primary peer-reviewed citations and Chapter 4 self-contained, an extended systematic scoping and theoretical synthesis manuscript is maintained in the companion repository `vkas0812-sys/ba-routing-review` at locked commit `c9634a0247e22cb3f07a5786bf29992248acb895`. The three core theoretical chapters can be verified directly at the version-pinned links below, and a static PDF snapshot at that exact commit is archived in folder `5. References list and related files/` of the Midterm submission bundle for offline inspection without GitHub access:

- **Section 3 — Four-Axis Mathematical Taxonomy:** <https://github.com/vkas0812-sys/ba-routing-review/blob/c9634a0247e22cb3f07a5786bf29992248acb895/manuscript/section3_mathematical_taxonomy.md>
- **Section 4 — Formal Modeling Pitfalls and Counterexamples:** <https://github.com/vkas0812-sys/ba-routing-review/blob/c9634a0247e22cb3f07a5786bf29992248acb895/manuscript/section4_formal_modeling_pitfalls.md>
- **Section 5 — Algorithmic Family Synthesis:** <https://github.com/vkas0812-sys/ba-routing-review/blob/c9634a0247e22cb3f07a5786bf29992248acb895/manuscript/section5_algorithmic_synthesis.md>

<!-- pagebreak -->

<!-- compact-onepage-start -->

### C.5 One-Page Mathematical Formulation of the Fixed-Station BA-VRP

This single-page formulation consolidates the complete canonical **arc-flow** Fixed-Station **`BA-VRP`** model from Sections 4.2–4.4 in self-contained OR form. Exogenous facility activation $\bar{y}_w \in \{0, 1\}$ fixes active wash stations $\bar{W} = \{w \in W : \bar{y}_w = 1\}$ as input data (zero endogenous `BA-LRP` opening variables $y_w \in \{0,1\}$, which are reserved for Companion Paper 2), whereas vehicle visit decisions to virtual slots $w^{(s)} \in \mathcal{W}_w^{\text{slot}}$ are routing variables $x_{i, w^{(s)}}^m$ with shorthand $x_{iw}^m := \sum_{w^{(s)} \in \mathcal{W}_w^{\text{slot}}} x_{i, w^{(s)}}^m$.

**Input Data, Sets, and Variables.** *Sets:* $V = V_{\text{depot}} \cup V_{\text{farm}} \cup W$, tiers $V_{\text{farm}} = V_{\text{low}} \cup V_{\text{med}} \cup V_{\text{high}}$, restricted farms $V_{\text{small}} \subseteq V_{\text{farm}}$, pre-activated C&D $\bar{W} \subseteq W$, virtual nodes $N_{\text{virt}}$ (holding $\text{start}(m), \text{end}(m)$ and slots $\mathcal{W}_w^{\text{slot}} = \{w^{(1)}, \dots, w^{(\text{ws\_cap})}\}$), valid arcs $E$, and fleet trips $M_{\text{veh}} = K \times T$. *Exogenous data:* $\bar{y}_w$, $\text{ws\_cap}$, $w_{\max}$, $C_{\max}^{\text{cross}}$, $(d_{ij}, c_{ij}, t_{ij})$, durations $(\tau_i \in \{t_{\text{service}}, t_{\text{wash}}\}, t_{\text{reload}})$, $[a_i, b_i]$, horizon $H$, tight $M_{ij} = \max(0, b_i + \tau_i + t_{ij} - a_j)$, fees $(c_{\text{wash}}, F_{\text{out}})$, capacities $(Q_m^{\text{piglet}}, Q_m^{\text{adult}}, Q_m^{\text{total}})$, demands $(q_i^{\text{piglet}}, q_i^{\text{adult}}, q_i^{\text{backhaul}})$, $\text{AllowedTypes}(j)$, decay $\lambda$, clean load $s_{\text{clean}}$, right $\alpha$-cut vectors $(s_j, g_j, \text{Sus}_j, \delta_w)$ via Eq. `(4.1)`, bound $\Omega_{\max}$, and target ceiling $\varepsilon \in [0, \Omega_{\max}]$. *Variables:* $x_{ij}^m \in \{0,1\}$, loads $(u_{i,m}^c, u_{i,m}^{\text{tot}})$, start times $t_i^m$, contamination $\rho_i^m$, dirty flag $z_i^m$, and peak arc risk $\Omega$.

**Bi-Objective & $\varepsilon$-Constraint Program (at risk limit $\varepsilon$):** The trade-off minimizes $(Z_{\text{cost}}(x),\, \Omega(x))$ where $Z_{\text{cost}}(x)$ sums routing, wash, and outsourced dispatch fees (Eq. `4.6`) and $\Omega(x) = \max_{m, (i,j): x_{ij}^m = 1} R_{ij}(\rho_i^m)$ (Eq. `4.7`). Solving at ceiling $\varepsilon$ yields **Minimize**:

$$
\begin{aligned}
Z_{\text{cost}}(x) &= \sum_{m \in M_{\text{veh}}} \sum_{(i,j) \in E} c_{ij} x_{ij}^m + \sum_{m \in M_{\text{veh}}} \sum_{i \in N_{\text{virt}}} \sum_{w \in \bar{W}} c_{\text{wash}} x_{iw}^m \\
&\quad + \sum_{m \in M_{\text{veh}}:\,\text{out}(m)=1} F_{\text{out}} \sum_{j \in N_{\text{virt}}} x_{\text{start}(m), j}^m
\end{aligned} \tag{C.1}
$$

**Subject to** depot boundary initialization ($\rho_{\text{start}(m)}^m = s_{\text{clean}}$, $z_{\text{start}(m)}^m = 0$, $t_{\text{start}(m)}^m \ge a_{\text{start}(m)}$ $\forall m \in M_{\text{veh}}$), biosecurity & zoning rules `(G1)–(G3), (G6)`:

$$
\begin{aligned}
\text{(G1)} \quad & \sum_{m \in M_{\text{veh}}} \sum_{i \in N_{\text{virt}}} \sum_{w^{(s)} \in \mathcal{W}_w^{\text{slot}}} x_{i, w^{(s)}}^m \le \text{ws\_cap} \cdot \bar{y}_w \;\;\forall w \in W, \quad \sum_{m \in M_{\text{veh}}} \sum_{i \in N_{\text{virt}}} x_{i, w^{(s)}}^m \le \bar{y}_w \;\;\forall w, w^{(s)}, \\
&\quad \sum_{i \in N_{\text{virt}}} \sum_{w \in \bar{W}} \sum_{w^{(s)} \in \mathcal{W}_w^{\text{slot}}} x_{i, w^{(s)}}^m \le w_{\max} \;\;\forall m \in M_{\text{veh}} \quad \text{(Eq. 4.8)} \\
\text{(G2)} \quad & \rho_{\text{arr}}(i \to j) = \rho_i^m e^{-\lambda d_{ij}}, \quad R_{ij}(\rho_i^m) = 100\,\rho_{\text{arr}}\, g_j\,\text{Sus}_j \;\;(j \in V_{\text{farm}}), \quad R_{i,d} = 100\,\rho_{\text{arr}} \;\;(d \in V_{\text{depot}}), \\
&\quad R_{iw} = 0 \;\;(w \in \bar{W}), \quad R_{ij}(\rho_i^m)\, x_{ij}^m \le \varepsilon \le \Omega_{\max}, \quad \Omega \ge R_{ij}(\rho_i^m) - \Omega_{\max}(1 - x_{ij}^m) \;\;\forall (i,j), m \quad \text{(Eqs. 4.2, 4.3, 4.9)} \\
\text{(G3)} \quad & x_{ij}^m = 1 \implies \rho_j^m = s_j + (1 - s_j)\rho_{\text{arr}}(i \to j) \;\;(j \in V_{\text{farm}}), \quad x_{i,w^{(s)}}^m = 1 \implies \rho_{w^{(s)}}^m = \delta_w \rho_{\text{arr}}(i \to w) \;\;(w \in \bar{W}), \\
&\quad z_i^m = 1 \;\;\forall i \in V_{\text{high}}, \quad z_{w^{(s)}}^m = 0 \;\;\forall w \in \bar{W}, w^{(s)}, \quad z_j^m \ge z_i^m - (1 - x_{ij}^m), \quad x_{ud}^m + z_u^m \le 1 \quad \text{(Eqs. 4.4, 4.5, 4.9a)} \\
\text{(G6)} \quad & \sum_{(i,j) \in E:\,\text{zone}(i) \ne \text{zone}(j)} x_{ij}^m \le C_{\max}^{\text{cross}} \;\;\forall m \in M_{\text{veh}}
\end{aligned} \tag{C.2a}
$$

and operational load, time-window, rural-access, multi-trip, & flow-conservation constraints `(G4)–(G5), (G7)–(G9)`:

$$
\begin{aligned}
\text{(G4)} \quad & u_{\text{start}(m),m}^{\text{tot}} \ge \sum_{i \in V_{\text{farm}}} (q_i^{\text{piglet}} + q_i^{\text{adult}}) \sum_{j \in N_{\text{virt}}} x_{ij}^m, \quad u_{j,m}^c \ge u_{i,m}^c + q_j^c - Q_m^c(1 - x_{ij}^m) \;\;(c \in \{\text{piglet}, \text{adult}\}), \\
&\quad u_{j,m}^{\text{tot}} \ge u_{i,m}^{\text{tot}} + q_j^{\text{backhaul}} - (q_j^{\text{piglet}} + q_j^{\text{adult}}) - Q_m^{\text{total}}(1 - x_{ij}^m) \;\;\forall (i,j) \in E,\; m \in M_{\text{veh}} \quad \text{(Eq. 4.10)} \\
\text{(G5)} \quad & t_j^m \ge t_i^m + \tau_i + t_{ij} - M_{ij}(1 - x_{ij}^m) \;\;\forall (i,j), m, \quad a_i \le t_i^m \le b_i \;\;\forall i, m, \quad t_{\text{end}(m)}^m \le H \;\;\forall m \quad \text{(Eq. 4.11)} \\
\text{(G7)} \quad & x_{ij}^m = 0 \;\;\forall j \in V_{\text{small}},\; i \in N_{\text{virt}} \setminus \{j\},\; \text{type}(m) \notin \text{AllowedTypes}(j) \\
\text{(G8)} \quad & t_{\text{start}}^{k,t+1} \ge t_{\text{end}}^{k,t} + t_{\text{reload}} \;\;\forall k, t < |T|, \quad \sum_j x_{\text{start}(k),j}^{k,1} \ge \sum_j x_{\text{start}(k+1),j}^{k+1,1}, \quad \sum_j x_{\text{start}(k),j}^{k,t} \ge \sum_j x_{\text{start}(k),j}^{k,t+1} \\
\text{(G9)} \quad & \sum_{m \in M_{\text{veh}}} \sum_{j \in N_{\text{virt}}} x_{ij}^m = 1 \;\;\forall i \in V_{\text{farm}}, \quad \sum_{j \in N_{\text{virt}}} x_{\text{start}(m), j}^m = \sum_{i \in N_{\text{virt}}} x_{i, \text{end}(m)}^m \le 1 \;\;\forall m, \\
&\quad \sum_{i \in N_{\text{virt}}} x_{ij}^m = \sum_{l \in N_{\text{virt}}} x_{jl}^m \;\;\forall j \in N_{\text{virt}} \setminus \{\text{start}(m), \text{end}(m)\},\; m \in M_{\text{veh}} \quad \text{(Eq. 4.12)}
\end{aligned} \tag{C.2b}
$$

**Variable Domains & Decision Outputs:** $x_{ij}^m \in \{0,1\}\;\forall (i,j) \in E, m$; $z_i^m \in \{0,1\}$, $\rho_i^m \in [0,1]$, $t_i^m \ge 0\;\forall i \in N_{\text{virt}}, m$; $q_i^c \le u_{i,m}^c \le Q_m^c\;(c \in \{\text{piglet}, \text{adult}\})$, $0 \le u_{i,m}^{\text{tot}} \le Q_m^{\text{total}}\;\forall i, m$; $\Omega \in [0, \varepsilon]$. Optimal outputs give daily vehicle routes ($x_{ij}^m$), active wash detours ($x_{iw}^m$), multi-trip schedules ($t_i^m$), and trade-off pair $(Z_{\text{cost}}^*, \Omega^*)$. *Cross-references:* See Section 4.5 (Eqs. `4.13`–`4.14`) for the path-based Set-Partitioning / ESPPRC reformulation (`A2-Profile`, `A2-Beam-VRP`, `Evo-HGS-LNS-9C`), and Section 4.7 (`Tables 4.6–4.7`) for the input-to-dispatch worked example.

<!-- compact-onepage-end -->
