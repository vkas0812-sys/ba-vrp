# BA-VRP — Biosecurity-Aware Vehicle Routing Problem (Paper 1 & Master's Thesis)

> **Master's Thesis & Paper 1 Repository** — Fixed-Station Fuzzy–Neutrosophic Biosecurity-Aware Vehicle Routing Problem (**BA-VRP**) for Animal-Feed Distribution under African Swine Fever (ASF) Threat.  
> **Author:** Vương Khả Anh Sơn (`MLSIU24033`) | **Advisor:** Dr. Hà Thị Xuân Chi (IEM-IU, VNU-HCMC)

| Companion Repositories | Scope |
| :--- | :--- |
| **`vkas0812-sys/ba-vrp` (This repo — Paper 1 & Thesis)** | Fixed-Station Biosecure VRP ($y_w = \bar{y}$), continuous contamination memory $\rho \in [0,1]$, SVNS $\to$ TFN $\to$ right $\alpha$-cut + ex-post TFN spread audit, exact zero-MILP **`A2-Profile`** (`14/14` Static Pareto in `0.176 s` [`223.1×` over `A1`]; `147/147` exact Memory Pareto on `laya` [`2.30×` over `A1`]; `M = 55` scaling + 3-layer exact verification) & 64-bit **`A2-Beam-VRP`** (Solomon $n = 35, 55$, $p = 7.35 \times 10^{-7}$), **22 Lean 4 theorems**, positioned against **Raba et al. (2022)**, **Wang et al. (2023)**, and **Ghosh & Roy (2023)**. |
| **`vkas0812-sys/ba-lrp` (Paper 2 Extension)** | Endogenous C&D Location-Routing Problem ($y_w \in \{0,1\}$), persistent-pool Column Generation with zero-state 3-farm Subset-Row cuts **`A2-CG-SR`** (`16.50% → 0.00%` root gap, `M = 55` scaling, Exact B&P & Solomon $n = 55$ `A2-CG-Beam`), maintained separately as Companion Paper 2. |
| **`vkas0812-sys/ba-vrp-thesis` (Original Archive)** | Original combined monorepo preserving full git history of both phases. |

---

## Problem Statement

Animal-feed trucks serving livestock farms form an indirect contact network—accounting for 9.2%–12% of between-farm infections in sow/finisher swine networks (Galvis et al., 2022)—capable of spreading high-consequence pathogens such as African swine fever (ASF), where a single farm incursion triggers mandatory 100% herd culling. Conventional feed VRPs minimize transport cost without pathogen states, and even biosecurity-aware feed routing (Raba et al., 2022) relies on static visit-order heuristics without on-route cleaning and disinfection (C&D). Meanwhile, infectious-risk VRP (Wang et al., 2023) and neutrosophic-fuzzy waste VRP (Ghosh & Roy, 2023) do not capture continuous path-dependent contamination memory $\rho \in [0,1]$, imperfect C&D attenuation, or zero-MILP exact Pareto enumeration.

> **Core Problem Statement:** Given a provincial network of feed depots ($|D| \ge 1$), risk-stratified livestock farms (including controlled high-risk zones requiring feed supply), and **pre-activated C&D wash stations ($y_w = \bar{y}$)** under epistemic ASF uncertainty, determine daily heterogeneous, multi-compartment, time-windowed vehicle routes and intermediate C&D wash detours that simultaneously minimize **total logistics cost** and **peak arc biosecurity risk** $\Omega = \max_r \omega_r x_r$—solved to provable Pareto optimality on small-to-medium networks (**exact `A2-Profile`**) and scaled via beam-guided column generation on large networks (**matheuristic `A2-Beam-VRP`**).

### Research Questions

- **RQ1 (Biosecurity Routing & Contamination Memory):** How should continuous contamination accumulation ($\rho \oplus s = s + (1-s)\rho$), arc distance decay ($e^{-\lambda d_{ij}}$), imperfect C&D washing ($\delta_h \rho$), and hard dirty-depot blocking ($z$) be formulated consistently in both arc-flow and Set-Partitioning / ESPPRC route models?
- **RQ2 (Epistemic Uncertainty & Pre-Defuzzification Audit):** How can incomplete, conflicting farm and C&D assessments be modeled via SVNS $(T,I,F) \to \text{TFN} \to \text{right }\alpha\text{-cut } U_\alpha$ ($\alpha = 0.80$) while transparently auditing ex-post TFN interval spread $[\Omega_L, \Omega_M, \Omega_R]$ across $\alpha \in [0, 1]$?
- **RQ3 (Multi-Scale Exact vs. Matheuristic Architecture):** How can we eliminate the MILP bottleneck and $\theta$-distortion of standard/weighted $\varepsilon$-constraint (`A0`/`A1`) via zero-MILP exact **`A2-Profile`** ($n \le 18$) and scale to regional Solomon networks ($n \in \{35, 55\}$) via **`A2-Beam-VRP`**?

### Positioning Against Core Key References

> Full publication-grade LaTeX comparison: [`Table 2.2`](doc/thesis/chapters/02_related_works/table_2_2_key_paper_comparison.tex) & [`doc/paper1/paper1_scope_and_comparison.md`](doc/paper1/paper1_scope_and_comparison.md).

| Criterion | **Key Paper 1:** Raba et al. (2022) | **Key Paper 2:** Wang et al. (2023) | **Key Paper 3:** Ghosh & Roy (2023) | **This Thesis (`BA-VRP`)** |
| :--- | :--- | :--- | :--- | :--- |
| **Year & Journal** | `2022` — *INFORMS J. Appl. Anal.* (Q1) | `2023` — *Expert Syst. Appl.* (Q1) | `2023` — *Appl. Soft Comput.* (Q1) | **`2026` — M.Eng. Thesis (IEM-IU, VNU-HCMC) / Paper 1** |
| **Keywords** | `VRP`; `animal feeding`; `IoT`; `heuristics` | `medical waste`; `infectious risk`; `multi-disposal`; `ε-constraint` | `closed-loop VRP`; `multi-objective`; `neutrosophic hesitant fuzzy` | **`biosecurity VRP`; `contamination memory`; `SVNS/TFN`; `exact Pareto`; `column generation`** |
| **Problem Statement** | High feed-delivery costs and farm-bin stockouts across multi-depot silos under uncertain consumption. | Medical-waste trucks pose acute public infectious exposure if an incident occurs along collection routes. | Waste-collection networks face conflicting cost, risk, and emission goals under imprecise parameters. | **Feed trucks act as an indirect disease vector (accounting for 9.2%–12% of between-farm infections in sow/finisher swine networks; Galvis et al., 2022), where a single ASF incursion risks 100% herd culling; dispatchers must therefore balance daily delivery cost against cross-farm transmission risk using active C&D wash stations.** |
| **Target / Decision-Maker** *(Đối tượng)* | Commercial animal-feed producer (Spain & UK) | Municipal medical-waste collection operator | Municipal closed-loop solid-waste operator | **Vietnamese animal-feed producer serving a provincial zone under ASF threat** |
| **Multi-Depot** | `✓` (multiple feed mills) | `✓` (multiple fixed disposal centers) | `✓` (multi-depot closed-loop) | **`✓` ($|D| \ge 1$; single mill as special case)** |
| **Heterogeneous Fleet** | `✓` (multi-compartment trucks + access rules) | `—` (homogeneous) | `—` (homogeneous) | **`✓` (multi-class, multi-compartment + hard road-access limits)** |
| **Shared Resources** | `—` (no shared C&D facilities) | `✓` (shared fixed disposal centers) | `✓` (shared depots & processing centers) | **`✓` (shared active C&D wash stations $\bar{W}$ with daily slot cap `ws_cap` + shared depots/fleet)** |
| **Multi-Trip** | `—` | `—` | `—` | **`✓` (up to 5 trips/truck/day with 30-min reload buffer)** |
| **Split Delivery** | `—` *(single visit per bin order)* | `—` *(single visit per hospital)* | `—` *(single visit per node)* | **`—` *(exact single visit per farm $\sum_r a_{ir} x_r = 1$ by design to avoid multiple biosecurity entries; multi-compartment mixed feed in 1 visit)*** |
| **Stage 1** *(Input & Uncertainty)* | IoT bin telemetry & stochastic demand forecast *(no disease score)* | Deterministic S–I incident exposure parameters *(no uncertainty layer)* | Neutrosophic hesitant-fuzzy $(T,I,F)$ on cost, demand & risk | **SVNS $(T,I,F)$ (5 NLI/expert scenarios) $\to$ max-Indeterminacy aggregation $\to$ TFN $\to$ right $\alpha$-cut $U_\alpha$ ($\alpha = 0.80$)** |
| **Stage 2** *(Routing & Operations)* | Multi-depot MCVRP with road access & static visit order *(no C&D)* | Homogeneous single-trip waste routing across fixed disposal centers | Multi-depot closed-loop pickup/delivery VRP over fixed facilities | **Fixed-station ($y_w = \bar{y}$) heterogeneous multi-compartment, multi-trip, time-windowed VRP with intermediate C&D wash detours (Set-Partitioning + ESPPRC, $n \le 62$)** |
| **Compliance & Penalties** *(Phạt cam kết)* | Stockout / service-level penalties + static high-concern-last visit order | Hard peak-risk cap ($\max I_{ij} \le \varepsilon$) & capacity/time limits *(no wash/outsourcing fee)* | Soft aspiration deviations ($d^+, d^-$) penalized in Neutrosophic Goal Programming | **Zero-tolerance hard biosecurity barriers** (forbidden unwashed red-farm $\to$ depot return via dirty flag $z$, hard cap $\Omega \le \varepsilon$, road access) + explicit C&D wash fee ($c_{\text{wash}} = 30$) & outsourced truck surcharge ($F_{\text{out}} = 2000$) |
| **Risk** *(Rủi ro)* | Implicit only *(static visit-order rule; no quantitative risk objective)* | **Min–Max** peak load-dependent infectious exposure ($\max I_{ij}(T)$); memoryless | **Min–Sum** aggregate transport risk (+ emissions); no vehicle contamination state | **Continuous path-dependent contamination memory** $\rho \in [0,1]$ ($\rho \oplus s$, decay $e^{-0.005 d_{ij}}$, imperfect C&D $\delta_h \rho$) + **Min–Max peak arc risk** $\Omega = \max_r \omega_r x_r$ |
| **Objectives** | Single objective — min delivery & transport cost | Bi-objective — min transport cost vs. min–max infectious risk | Multi-objective — min cost, min–sum risk & emissions | **Bi-objective** — min daily logistics cost ($\sum c_r x_r$) vs. min–max peak arc biosecurity risk ($\Omega = \max_r \omega_r x_r$) |
| **Solution Method** *(Cách giải)* | Biased-randomised 2-phase simheuristic *(heuristic; no exact bound)* | Weighted $\varepsilon$-constraint MILP (`A1`, exact small) + $O(mn^4)$ split heuristic (`A2`/`A3`) & `NSGA-II` (`A5`) | Neutrosophic Goal Programming (`NGP` compromise MILP; misses non-convex knees) | **Exact** zero-MILP **`A2-Profile`** ($n \le 18$: `14/14` Static in `0.176 s` [`223.1×`], `147/147` Memory [`2.30×`]) + 64-bit **Matheuristic `A2-Beam-VRP`** ($n \in \{35, 55\}$) |
| **Case Study & Scale** | 325 farm bins across commercial feed networks (Spain & UK) | Small exact instances + adapted Solomon instances ($n \le 55$ hospitals) | Small closed-loop municipal waste numerical case study | **Provincial VN feed network (`12` farms, `2` depots, `10` active C&D sites) + `M = 55` scaling ($n \in \{12,16,20\}$) + `12` Solomon instances ($n \in \{35,55\}$)** |
| **Evaluation & Verification** *(Đánh giá)* | Industrial pilot KPIs (Spain & UK) | Small exact & Solomon $n \le 55$ benchmarks; cost–risk & site sensitivity | Small numerical case study & neutrosophic weight sensitivity | **`Exp 2/4`, `M = 55` scaling, Solomon $n \in \{35,55\}$ (Friedman $p = 7.35 \times 10^{-7}$), `M0/M2` policy & $\alpha \in [0,1]$ TFN spread audit, 3-layer exact verification + 22 Lean 4 theorems (`0 sorry`)** |
| **Conclusion / Key Findings** | IoT simheuristic cuts feed logistics cost and stockouts in pilots, but lacks formal risk metrics and C&D wash routing. | Weighted $\varepsilon$-constraint (`A1`) solves small Min–Max fronts and `A2`/`A3` scale to $n=55$, but omit fuzzy inputs, contamination memory, and C&D washing. | Neutrosophic GP models $(T,I,F)$ waste VRP, but relies on additive risk and cannot recover full non-convex Pareto fronts. | **Exact `A2-Profile` runs `223.1×` (Static) / `2.30×` (Memory) faster than `A1` with `0` MILPs; `A2-Beam-VRP` dominates `A3`/`A4`/`NSGA-II` on $n \in \{35,55\}$ ($p = 7.35 \times 10^{-7}$); Price of Biosecurity (`+23.7%` to `+60.3%`) quantifies cost vs. ASF protection.** |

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
| **22/09 & 28/09/2026** | `R2.4` | Do not stop at small-size exact Branch-and-Bound; must handle both small exact and large-scale instances (`Q8`). | Resolved | Two-tier solver suite: exact zero-MILP **`A2-Profile`** ($n \le 18$) + 64-bit matheuristic **`A2-Beam-VRP`** ($n \in \{35, 55\}$). |
| **07/10/2026**<br>*(IEM Defense Committee C1–C6)* | `R3.1` | Narrow key references from 5 papers down to 1–3 closest benchmarks (`C1`). | Resolved | Locked to **3 pure-VRP key papers**: Raba et al. (2022), Wang et al. (2023), and Ghosh & Roy (2023) (`doc/paper1/`, `Table 2.2`). |
| **07/10/2026** | `R3.2` | Fix Chapter 3 numbering (`3.1`, `3.2`…), compare pros/cons of prior methods, and justify chosen method (`C2–C4`). | Resolved | Restructured Ch. 3 with IEM numbering, `Table 3.1` (`A0` vs. `A1` vs. `A2-Profile`), and method justification. |
| **07/10/2026** | `R3.3` | Align Ch. 4 Modeling / Ch. 5 Results / Ch. 6 Conclusions and remove proposal timeline from thesis body (`C5–C6`). | Resolved | Full Ch. 1–6 aligned to IEM guidelines; proposal Gantt timeline replaced by RQ1–RQ3 conclusions & managerial insights (Ch. 6). |

### 2. Latest Advisor Review (`04/11/2026` — Dr. Hà Thị Xuân Chi, 36-min Audio Transcript)

| ID | Timestamp | Advisor Review Point (`04/11/2026`) | Status | Resolution & Verification in `ba-vrp` |
| :---: | :---: | :--- | :---: | :--- |
| `R4.1` | `00:00–12:20` | Sharpen Problem Statement (*why solve it*), explicit I–P–O System Design answering *where / what / how / how many* from the model, and phase-to-phase linkage. | Resolved | Updated Ch. 1.2 + Ch. 3 I–P–O handshake & `Table 3.2` (`Where–What–How–How Many` symbol/constraint mapping, PR #5). |
| `R4.2` | `12:00–18:30` | Make the ASF catastrophe chain explicit ($\rho > 0 \to \text{ASF} \to 100\%$ culling $\to$ loss) and separate transport constraints (fleet, capacity, demand, TW) from biosecurity constraints (arc risk, controlled red-farm supply, C&D detours). | Resolved | Added causal chain in Ch. 1.1 and explicit constraint groups `(G1)–(G9)` in Ch. 4 alongside 22 Lean 4 theorems (`0 sorry`). |
| `R4.3` | `18:30–23:40` | Justify right $\alpha$-cut (upper-tail worst-case risk) and $\alpha$ selection on Low–Medium–High tiers; **warning (`22:48–23:26`)**: pre-defuzzifying inputs before the model can lose fuzzy interval information. | Audited / Monitor | Formalized `Table 4.4` + Lean 4 Thms 9–11 & 19 + `Section 5.6.2 / Table 5.7` ex-post 3-point TFN spread audit $[\Omega_L, \Omega_M, \Omega_R]$ across $\alpha \in [0, 1]$ *(note: Stage 2 still consumes crisp $U_\alpha$; defense justification prepared)*. |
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
│   ├── references/                 # SSOT bibliography (40 Q1/Q2 VRP/Biosecurity/Fuzzy/ε-C entries, 20 <citekey>.pdf files, 100% Q1/Q2)
│   └── thesis/                     # Complete 6-Chapter Master's Thesis (Markdown -> IEM Word .docx & XeLaTeX .pdf)
├── experiments/
│   └── ba_vrp_benchmark/           # C++17 A2-Profile (Static + exact mode=1 Memory) & A2-Beam-VRP engines, Exp 2/4, Scaling, Solomon n=55, 3-Layer Exact & Sensitivity
├── lean/
│   └── BaVrpProofs.lean            # 22 machine-checked Lean 4 (v4.36.0) VRP theorems (0 sorry)
├── scripts/
│   └── audit_references/           # 3-layer Crossref/DOI, SSOT sync & PDF verification toolkit
├── .agents/                        # Workspace agent skills (IEM-IU & Advisor rubric pre-flight auditor)
├── AGENTS.md                       # Repository PR-only trunk-based workflow & Fixed-Station scope rules
├── AI_POLICY.md                    # Transparent AI usage, 3-tier disclosure & human-merge-only governance (adapted from QOBLIB)
└── .github/                        # Automated CI workflows & PR template with mandatory AI disclosure
```

## Quick Verification

```bash
# 1. Machine-check all 22 Lean 4 VRP theorems (0 sorry)
lean -DwarningAsError=true lean/BaVrpProofs.lean

# 2. Build C++17 engines (-Wall -Wextra -Werror) & run fault-injection + Pareto + brute-force oracle tests
make -C experiments/ba_vrp_benchmark test

# 3. Audit 40-entry Q1/Q2 SSOT bibliography & PDF sync
python3 scripts/audit_references/build_ref_views.py doc/references --check
python3 scripts/audit_references/audit_local_pdfs_and_sync.py doc/references --strict

# 4. Render Master's Thesis to Word (.docx) & XeLaTeX PDF (.pdf)
make -C doc/thesis all
```

## AI Policy & Disclosure

This repository enforces transparent AI usage, uniform verification standards, and human-only PR merges — see [`AI_POLICY.md`](AI_POLICY.md) for full rules (adapted from QOBLIB).

- **Repository disclosure:** `assisted` — research design, mathematical modeling, academic responsibility, and final PR merges are owned by **Vương Khả Anh Sơn** (`MLSIU24033`), with AI coding, Lean 4 formalization, and editing assistance independently verified via `lean` (`0 sorry`), C++17 brute-force/MILP checks, and 3-layer DOI audits.
- **Methodological AI components:** Stage-1 NLI/NLP risk-scoring scenarios (`deberta_ft`, `bart_mnli`, `laya`, `ensemble`) are documented separately as methodological components in Chapters 3–5.

## Branching & PR Workflow

- `main`: Single canonical trunk for Paper 1 & Master's Thesis (`BA-VRP`). All changes land via short-lived feature branches (`feat/*`, `fix/*`, `docs/*`, `chore/*`) and human-merged Pull Requests (with automatic head-branch cleanup on merge).
