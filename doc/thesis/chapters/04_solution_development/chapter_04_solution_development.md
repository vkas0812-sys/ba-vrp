# Chapter 4 Mathematical Formulation and Multi-Scale Solution Development for Fixed-Station BA-VRP

This chapter develops the complete mathematical formulation and multi-scale solution architecture for the **Fixed-Station Biosecurity-Aware Vehicle Routing Problem (`BA-VRP`)** ($y_w = \bar{y}$). Section 4.1 defines the sequential three-phase Input–Process–Output (I–P–O) pipeline. Section 4.2 establishes sets, parameters, and decision variables. Section 4.3 formalises Stage 1 (SVNS-to-TFN epistemic risk scoring, conservative right $\alpha$-cut justification across Low/Medium/High tiers, and an explicit audit of pre-MIP defuzzification information compression). Section 4.4 presents the canonical fixed-station operational arc-flow specification partitioned into biosecurity and operational transport constraint blocks across nine constraint groups (`G1`–`G9`), including full algebraic closure for virtual wash slots, stateful dirty-flag propagation, and home-depot trip gating, followed by a formal generality and boundary positioning against the four-axis biosecurity routing taxonomy. Section 4.5 derives the path-based Set-Partitioning reformulation with continuous contamination memory $\rho \in [0,1]$ and provides implementation-aligned pseudocode for all three solver tiers: exact zero-MILP **`A2-Profile`** (`Algorithm 4.1`), column-guided matheuristic **`A2-Beam-VRP`** (`Algorithm 4.2`), and zero-MILP metaheuristic **`Evo-HGS-LNS-9C`** (`Algorithm 4.3`, keeping optional Set-Partitioning post-polishing strictly separate). Section 4.6 documents the canonical benchmark dataset tables. Section 4.7 traces a complete worked example from raw input through candidate route pruning and skyline cover join to an independently verified `A2-Profile` dispatch plan, linking directly to the standalone reproducibility package in Appendix C.

---

## 4.1 Operational Problem Context and Sequential 3-Phase I–P–O Architecture

### 4.1.1 Fixed-Station Dispatch Boundary and the Bi-Objective Trade-Off

On one planning day, an animal-feed producer dispatches vehicles from central depots ($V_{\text{depot}}$) to risk-stratified livestock farms ($V_{\text{farm}} = V_{\text{low}} \cup V_{\text{med}} \cup V_{\text{high}}$) over a **pre-activated operational set of C&D wash stations** $\bar{W} = \{w \in W : \bar{y}_w = 1\}$, where $\bar{y}_w \in \{0,1\}$ is an **exogenous operational parameter** (zero daily station-opening decision variables; endogenous station activation $y_w \in \{0,1\}$ is treated as a separate Location-Routing Problem in companion Paper 2 `BA-LRP`).

Two conflicting operational objectives govern daily dispatch:

- **Objective I — Total Daily Logistics Cost ($Z_{\text{cost}}$):** Minimises total transport distance cost, on-route C&D wash service fees ($c_{\text{wash}}$), and outsourced vehicle dispatch charges ($F_{\text{out}}$).
- **Objective II — Catastrophe-Avoiding Peak Arc Biosecurity Risk ($\Omega$):** Minimises the maximum biosecurity transmission risk across every traversed route leg:

$$
\begin{aligned}
\text{Tighter Peak Risk Ceiling } \varepsilon \downarrow &\;\implies\; \text{Mandatory Intermediate C\&D Wash Detours} \\
&\;\implies\; \text{Logistics Cost } Z_{\text{cost}} \uparrow
\end{aligned}
$$

### 4.1.2 Sequential 3-Phase Input–Process–Output (I–P–O) Pipeline

Each phase consumes the exact mathematical output of its predecessor:

1. **Phase 1 — Epistemic SVNS-to-TFN Risk Parameterisation (Input $\to$ Crisp Risk Vectors):**
   - *Input:* Multi-source expert/NLI SVNS assessments $(T, I, F)$ and TFN triples $\tilde{z} = (L, M, R)$ across Low (`F1`), Medium (`F2`), and High (`F3`) farm tiers and C&D stations.
   - *Process:* Disagreement-sensitive SVNS aggregation (Lean 4 Theorem 12) followed by conservative right $\alpha$-cut reduction $U_\alpha(\tilde{z}) = R - \alpha(R - M)$ at $\alpha = 0.80$ (Theorems 9–11).
   - *Output:* Crisp node contamination vectors $(s_i, g_i, \text{Sus}_j, \delta_h, s_{\text{clean}})$ (plus pairwise static ablation matrix $R_{ij}^{\text{stat}}$).
2. **Phase 2 — Biosecure Route Pricing under Continuous Contamination Memory (Vectors $\to$ Skyline Route Pool):**
   - *Input:* Phase-1 vectors, exogenous active station set $\bar{W}$ ($\bar{y}_w = 1$), fleet capacities, demands, road-access rules, and time windows.
   - *Process:* Exact label-setting ESPPRC propagation tracking continuous truck contamination $\rho \in [0,1]$, dirty-depot flag $z \in \{0,1\}$, load, time, visited-farm bitmask $M_r$, and per-station wash counts $W_r$.
   - *Output:* Non-dominated route skyline pool $\mathcal{R}_{\text{sky}}$ carrying exact tuple $(M_r, W_r, c_r, \omega_r)$ for every elementary biosecure route $r$.
3. **Phase 3 — Multi-Scale Bi-Objective Frontier Computation (Route Pool $\to$ Verified Pareto Front):**
   - *Small-to-Medium Scale ($n \le 16$, tested up to $n = 20$):* **`A2-Profile`** executes a symmetry-broken bitmask Pareto-profile cover join over $\mathcal{R}_{\text{sky}}$ (`0` MILPs) to enumerate **100% of the exact non-dominated frontier**.
   - *Large Scale ($n \in \{35, 55\}$):* **`A2-Beam-VRP`** couples multi-start biosecure split harvesting, 64-bit beam ESPPRC pricing with zero-state 3-farm Subset-Row cuts, and a pure 0–1 Fixed-Station Set-Partitioning Cover IP.
   - *Output:* Complete Pareto frontier $\{(Z_{\text{cost}}^*, \Omega^*)\}$ independently certified by `independent_validator.py`.

---

## 4.2 Mathematical Notation

### 4.2.1 Sets and Indices

- $V = V_{\text{depot}} \cup V_{\text{farm}} \cup W$: Physical network nodes ($|V| = 24$ in the full GIS layout; $|V| = 23$ single-depot equivalent in `ch4_cg_instance`).
  - $V_{\text{depot}}$: Feed mill / dispatch depots ($|V_{\text{depot}}| \ge 1$).
  - $V_{\text{farm}} = V_{\text{low}} \cup V_{\text{med}} \cup V_{\text{high}} = \{1, \dots, n\}$: Customer livestock farms stratified into Low (`F1`), Medium (`F2`), and High (`F3`, "red") biosecurity risk tiers.
  - $V_{\text{small}} \subseteq V_{\text{farm}}$: Rural-road farms accessible only by small-class trucks.
  - $W$: Pre-screened C&D wash-station sites, with **fixed active subset** $\bar{W} = \{w \in W : \bar{y}_w = 1\}$ operational on the planning day.
- $N_{\text{virt}}$: Virtual node expansion separating each trip's home-depot departure and return copies $\text{start}(m), \text{end}(m) \in N_{\text{virt}}$ and duplicating each candidate station $w \in W$ into indexed visit-slot copies $\mathcal{W}_w^{\text{slot}} = \{w^{(1)}, \dots, w^{(\text{ws\_cap})}\}$ (active whenever $\bar{y}_w = 1$) so a vehicle or fleet can revisit an active wash station without single-node MTZ subtour-elimination conflict (Lean 4 Theorems 6–7).
- $K = \{1, \dots, |K|\}$: Available physical trucks, partitioned into owned internal types and optional outsourced trucks; $T = \{1, \dots, |T|\}$: daily trip slots per truck; $M_{\text{veh}} = K \times T$: virtual vehicle trips.
- $\mathcal{R}$: Set of all elementary biosecure vehicle routes satisfying operational and contamination-memory rules over $\bar{W}$.

### 4.2.2 Exogenous Parameters

- $\bar{y}_w \in \{0, 1\}$: **Fixed operational indicator** equal to $1$ if C&D station $w \in W$ is active on the planning day ($w \in \bar{W}$), and $0$ otherwise (**no facility activation cost $f_w$ enters `BA-VRP`**).
- $\text{ws\_cap} \in \mathbb{Z}_+$: Maximum daily wash-visit slot capacity at each active station $w \in \bar{W}$, and $w_{\max} = 2$: maximum C&D washes per route.
- $d_{ij}, c_{ij}, t_{ij}$: Physical Euclidean/GIS distance, travel cost, and travel time on arc $(i, j)$.
- $c_{\text{wash}}$: On-route disinfection service fee per wash visit ($c_{\text{wash}} = 30$); $t_{\text{wash}} = 20\text{ min}$: mandatory C&D wash duration.
- $F_{\text{out}}$: Fixed dispatch surcharge per outsourced vehicle trip ($F_{\text{out}} = 2000$).
- $Q_m^{\text{piglet}}, Q_m^{\text{adult}}, Q_m^{\text{total}}$: Compartment and total payload capacities of vehicle trip $m \in M_{\text{veh}}$.
- $q_i^{\text{piglet}}, q_i^{\text{adult}}, q_i^{\text{backhaul}}$: Compartment feed/livestock demand at farm $i \in V_{\text{farm}}$.
- $[a_i, b_i], t_{\text{service}}, t_{\text{reload}}, H$: Farm service time window, unloading duration ($10\text{ min}$), inter-trip depot reload buffer ($30\text{ min}$), and shift horizon ($H \in [800, 900]\text{ min}$).
- $s_i, g_i, \text{Sus}_j \in [0, 1]$: Crisp right-$\alpha$-cut viral load upon leaving farm $i$, environmental shedding factor, and receiving-farm susceptibility; $\delta_h \in (0, 1)$: post-wash residual contamination fraction at station $h \in \bar{W}$; $s_{\text{clean}} = 0.150$: baseline sanitary load departing a depot; $\lambda = 0.005\text{ km}^{-1}$: natural exponential decay rate.
- $\varepsilon \ge 0$: Peak arc biosecurity risk ceiling in $\varepsilon$-constraint / profile evaluation, bounded above by the absolute veterinary risk limit $\Omega_{\max} > 0$ ($\varepsilon \le \Omega_{\max}$).
- $C_{\max}^{\text{cross}} \in \mathbb{Z}_+$: Maximum permissible number of inter-zone biosecurity boundary crossings per vehicle trip.

### 4.2.3 Decision Variables

- **Operational Arc-Flow Specification (Section 4.4):**
  - $x_{ij}^m \in \{0, 1\}$: $1$ if trip $m \in M_{\text{veh}}$ traverses directed arc $(i, j)$, and $0$ otherwise.
  - $u_{i,m}^c \ge 0$: Cumulative load in compartment $c$ upon departing node $i$ on trip $m$.
  - $t_i^m \ge 0$: Service start time at node $i$ on trip $m$.
  - $\rho_i^m \in [0, 1], z_i^m \in \{0, 1\}$: Vehicle contamination state and binary high-risk dirty flag upon departing node $i$ on trip $m$.
  - $\Omega \ge 0$: Bottleneck peak biosecurity risk across all traversed arcs.
- **Set-Partitioning & `A2-Profile` / `A2-Beam-VRP` Reformulation (Section 4.5):**
  - $x_r \in \{0, 1\}$: $1$ if elementary biosecure route $r \in \mathcal{R}$ (with exact cost $c_r$, farm bitmask $M_r$, active-station usage vector $W_r$, and peak arc risk $\omega_r$) is selected in the daily dispatch plan, and $0$ otherwise.

---

## 4.3 Stage 1: Fuzzy–Neutrosophic Risk Scoring, Right $\alpha$-Cut Justification, and Pre-Defuzzification Audit

### 4.3.1 Epistemic Uncertainty Representation (`SVNS` $\to$ `TFN`) and Three-Tier Farm Stratification

During active ASF waves, farm infection status is rarely binary certainty: suspect farms awaiting PCR confirmation or neighbouring outbreak buffers carry substantial epistemic indeterminacy. Stage 1 represents multi-source assessments (veterinary field audits and NLP/NLI epidemiological evidence across five scenarios: `notebook_baseline`, `deberta_ft`, `bart_mnli`, `laya`, and `ensemble`) as Single-Valued Neutrosophic Sets $(T_k, I_k, F_k) \in [0,1]^3$, where each NLI classifier maps its normalised `(entailment, neutral, contradiction)` probabilities directly to truth, indeterminacy, and falsity $(T_k, I_k, F_k) = (p_{\text{ent}}^{(k)}, p_{\text{neu}}^{(k)}, p_{\text{con}}^{(k)})$. Conflicting sources $k \in \{1, \dots, K_{\text{src}}\}$ are fused via the disagreement-sensitive max-indeterminacy operator (Lean 4 Theorem 12) and mapped deterministically to a Triangular Fuzzy Number $\tilde{z} = (z^L, z^M, z^R)$ with $0 \le z^L \le z^M \le z^R \le 1$:

$$
\begin{aligned}
T_{\text{agg}} &= \frac{1}{K_{\text{src}}} \sum_{k=1}^{K_{\text{src}}} T_k, \qquad
F_{\text{agg}} = \frac{1}{K_{\text{src}}} \sum_{k=1}^{K_{\text{src}}} F_k, \\
I_{\text{agg}} &= \min\!\Bigl(1,\; \max_{k} I_k + \tfrac{1}{2}\max_{a,b}\bigl(|T_a - T_b| + |F_a - F_b|\bigr)\Bigr), \\
z^M &= \tfrac{1}{2}\bigl(T_{\text{agg}} + 1 - F_{\text{agg}}\bigr), \qquad
h = \tfrac{1}{2}\gamma\, I_{\text{agg}}, \\
\tilde{z} &= \bigl(\max(0,\, z^M - h),\; z^M,\; \min(1,\, z^M + h)\bigr), \qquad \gamma \in (0, 1]
\end{aligned} \tag{4.1a}
$$

where spread scaling $\gamma = 0.50$ converts aggregated epistemic indeterminacy $I_{\text{agg}}$ into bounded fuzzy support width (for C&D sanitation effectiveness $\tilde{\eta}_w$, dual complement $\tilde{\delta}_w = (1 - \eta_w^R, 1 - \eta_w^M, 1 - \eta_w^L)$ preserves sign conservatism per Theorem 9).

To preserve veterinary interpretability, farms remain grouped into three operational tiers:
- **Low Risk (`F1` — Clean / Unconfirmed Baseline):** No clinical signs, but non-zero epistemic uncertainty remains ($s_{\text{low}} = (0.15, 0.25, 0.40)$).
- **Medium Risk (`F2` — Buffer / Suspect Zone):** Elevated exposure or unverified neighbouring cases ($s_{\text{med}} = (0.20, 0.30, 0.45)$).
- **High Risk (`F3` — Confirmed / Active "Red" Zone):** High viral shedding ($s_{\text{high}} = (0.60, 0.70, 0.90)$), requiring controlled biosecure delivery rather than uncontrolled exclusion.

### 4.3.2 Theoretical Justification of the Conservative Right $\alpha$-Cut and Choice of $\alpha = 0.80$

Each risk-increasing TFN $\tilde{z} = (z^L, z^M, z^R)$ is reduced to a crisp parameter via the **right (upper) $\alpha$-cut**:

$$U_{\alpha}(\tilde{z}) = z^R - \alpha \cdot (z^R - z^M) = \alpha z^M + (1 - \alpha) z^R, \qquad \alpha \in [0, 1] \tag{4.1}$$

Three domain and mathematical arguments justify Eq. `(4.1)` and the benchmark setting $\alpha = 0.80$:

1. **Asymmetric Catastrophe Loss Justifies the Right Branch ($U_\alpha$ vs. Centroid / Left Branch):** In cost-only fuzzy routing, centroid averaging $\frac{1}{3}(z^L + z^M + z^R)$ balances over- and under-estimation symmetrically. Under ASF biosecurity, errors are **severely asymmetric**: over-estimating contamination adds a modest wash detour ($+30$ cost units), whereas under-estimating right-tail viral load ($z^R$) permits cross-farm transmission and **100% herd culling**. Selecting the **right $\alpha$-cut** guarantees $U_\alpha(\tilde{z}) \ge z^M$ for all $\alpha \in [0, 1]$ and strictly penalises wider right-side epistemic spread $(z^R - z^M)$ (Lean 4 Theorems 9–10). Moreover, applying $U_\alpha$ directly to the *residual fraction* $\delta_h$ (rather than wash efficacy $1 - \delta_h$ without dual inversion) prevents the anti-conservatism sanitation sign-inversion trap (Theorem 11).
2. **Operational Meaning of $\alpha = 0.80$ Within Each Risk Tier (`Low / Medium / High`):** At $\alpha = 1.00$, $U_{1.00}(\tilde{z}) = z^M$ ignores epistemic spread altogether; at $\alpha = 0.00$, $U_{0.00}(\tilde{z}) = z^R$ assumes every farm simultaneously realises its worst theoretical bound, causing excessive infeasibility. Setting $\alpha = 0.80$ selects a **controlled upper-envelope representative** ($80\%$ modal anchor $+ 20\%$ worst-case right tail) *within each tier*—for example, even within the Low-risk tier `F1`, $U_{0.80}(s_{\text{low}}) = 0.280 > 0.250 = z^M$ guards against subclinical unconfirmed shedding while preserving strict tier separation ($0.280 < 0.330 < 0.740$).
3. **Explicit Audit of Pre-MIP Defuzzification Information Compression:** Reducing $\tilde{z} = (z^L, z^M, z^R)$ to a scalar $U_\alpha(\tilde{z})$ *before* solving the routing model is a deliberate tractability-versus-distributional-detail trade-off. **What is lost:** compressing $\tilde{z}$ prior to routing discards the intra-solver propagation of the lower branch $z^L$ and full fuzzy support width $[z^L, z^R]$, so two arcs with identical $U_\alpha$ but different left skewness become indistinguishable inside the ESPPRC label dominance test. **Why structural optimality is preserved and how compression is audited:** Lean 4 **Theorem 19** proves that under monotone upper $\alpha$-cuts, multi-point fuzzy $\varepsilon$-ceiling constraints collapse isomorphically to a single scalar bottleneck bound without altering feasibility rank. To ensure full transparency, Chapter 5 (Section 5.6.2) sweeps $\alpha \in \{0.00, 0.25, 0.50, 0.65, 0.80, 0.95, 1.00\}$ and evaluates the **ex-post 3-point TFN risk interval $[\Omega_L, \Omega_M, \Omega_R]$** on every resulting route plan, quantifying the exact compressed right spread $(\Omega_R - \Omega_M)$.

### 4.3.3 Continuous Path-Dependent Contamination Dynamics vs. Static Pairwise Baseline

Along any route $r = (v_0, v_1, \dots, v_L)$ with $v_0, v_L \in V_{\text{depot}}$, **BA-VRP** models vehicle contamination as a **continuous path-dependent state** $\rho \in [0, 1]$ paired with a binary high-risk dirty flag $z \in \{0, 1\}$:

1. **Depot Departure:** $\rho_0 = s_{\text{clean}} = 0.150$, $z_0 = 0$.
2. **Natural Exponential Decay Along Travel Arc $(u, v)$:**
   $$\rho_{\text{arr}}(u \to v) = \rho_u \cdot e^{-\lambda d_{uv}}, \qquad \lambda = 0.005 \tag{4.2}$$
   *(Under constant average provincial truck speed $\bar{v}$, distance-indexed decay $e^{-\lambda d_{uv}}$ is isomorphic to exposure-time decay $e^{-\tilde{\lambda} t_{uv}}$ with $\tilde{\lambda} = \lambda \bar{v}$; explicit idle/dwell-time inactivation is noted in Section 6.3. In the extended multi-depot nine-constraint suites of Sections 5.9.2 and 5.9.4–5.9.5 (`route_engine_9c.py` / `validator.py`), arcs departing a farm $u \in V_{\text{farm}}$ whose origin or destination zone belongs to a high-density swine corridor apply an additional corridor uplift $\rho \leftarrow \rho \oplus \min(1, \kappa_{\text{GIS}}\, g_u)$ with $\kappa_{\text{GIS}} = 0.35$, whereas canonical single-mill benchmarks in Sections 5.2–5.9.1 set $\kappa_{\text{GIS}} = 0$.)*
3. **Arc Biosecurity Exposure Entering Farm $j \in V_{\text{farm}}$ and Depot Return Risk:**
   $$R_{uj}(\rho_u) = 100 \cdot \rho_{\text{arr}}(u \to j) \cdot g_j \cdot \text{Sus}_j, \qquad R_{u,d}(\rho_u) = 100 \cdot \rho_{\text{arr}}(u \to d) \tag{4.3}$$
   *(In the continuous memory model `(4.3)`, upstream viral load is already carried by $\rho_{\text{arr}}(u \to j)$, so the destination transmission multiplier uses receiving-farm factors $g_j \cdot \text{Sus}_j$—matching `GS_vec[j]` in `independent_validator.py`—whereas $R_{u,d}(\rho_u)$ sets $g_d \cdot \text{Sus}_d \equiv 1$ to enforce maximal contamination protection at the central feed mill, and the memoryless static ablation below pairs departing-farm shedding $s_i g_i$ with receiving susceptibility $\text{Sus}_j$. The epidemiological trade-off between this receiving-farm multiplier and a source-separated risk kernel (`M1`) is audited quantitatively in Section 6.3.3.)*
4. **Bounded Algebraic-Sum Contamination Accumulation at Visited Farm $j \in V_{\text{farm}}$ (Lean 4 Theorem 13):**
   $$
   \begin{aligned}
   \rho_j &= \rho_{\text{arr}}(u \to j) \oplus s_j = s_j + \bigl(1 - s_j\bigr)\rho_{\text{arr}}(u \to j) \in [0, 1], \\
   z_j &= \max\!\bigl(z_u, \mathbb{I}[j \in V_{\text{high}}]\bigr)
   \end{aligned} \tag{4.4}
   $$
5. **Imperfect C&D Wash Attenuation at Active Station $w \in \bar{W}$ (Lean 4 Theorem 14):**
   $$\rho_w = \delta_w \cdot \rho_{\text{arr}}(u \to w) < \rho_{\text{arr}}(u \to w), \qquad z_w = 0, \qquad R_{uw}(\rho_u) = 0 \tag{4.5}$$

For controlled ablation (`Exp 2A`), a memoryless **static pairwise matrix** $R_{ij}^{\text{stat}} = \text{round}(100 \cdot P_{ij}^{\text{stat}})$ is also defined by evaluating single-step transitions ($P_{ij}^{\text{stat}} = s_i g_i \text{Sus}_j e^{-\lambda d_{ij}}$ on farm–farm arcs and $\max(0.95 e^{-\lambda d_{id}}, 0.85)$ on direct unwashed high-risk-to-depot arcs):

- **Illustrative Arc Scoring Calculation ($\alpha = 0.80$, Static Matrix vs. Continuous Memory — Not a Solver Output):** Consider a single truck departing Depot 0 along the isolated local sequence `Depot 0 -> Farm 6 (High F3) -> Farm 2 (Med F2)` versus returning to Depot 0 with or without C&D Station $W_1$ (Node 13). Under the memoryless **static pairwise matrix** ($R_{ij}^{\text{stat}}$), the direct leg `Farm 6 -> Farm 2` ($45\text{ km}$) scores $R_{6,2}^{\text{stat}} = 34 \le 50$, whereas direct unwashed return `Farm 6 -> Depot 0` ($25\text{ km}$) hits the depot barrier $R_{6,0}^{\text{stat}} = 85 > 50$ (**infeasible**); inserting active Wash Station $W_1$ (Node 13) yields `Farm 6 -> W1` ($R_{6,13}^{\text{stat}} = 16$ in the static ablation matrix) followed by `W1 -> Depot 0` ($R_{13,0}^{\text{stat}} = 4$). Under the **continuous contamination-memory model** Eqs. `(4.2)`–`(4.5)` (using `ch4_cg_instance` parameters $s_{\text{clean}} = 0.150$, $s_6 = 0.740$, $GS_6 = 0.7969$, $\text{DEC}_{0,6} = 0.7996$, $\text{DEC}_{6,13} = 0.7520$, $\text{DEC}_{13,0} = 0.9240$, and $\delta_h = 0.250$), the truck arrives at Farm 6 with $\rho_{\text{arr}} = 0.1199$ ($R_{0,6}(\rho_0) = 9.56$), updates to $\rho_6 = 0.7712$ with dirty flag $z_6 = 1$, would incur $R_{6,0}(\rho_6) = 61.67 > 50$ and violate `G3` ($x_{6,0} + z_6 = 2 > 1$) if returning directly, whereas detouring via $W_1$ scores **$R_{6,13}(\rho_6) = 0$** per Eq. `(4.5)`, resets $z_{13} = 0$ and $\rho_{13} = 0.250 \times 0.7712 \times 0.7520 = 0.1450$, and enters Depot 0 cleanly at $R_{13,0}(\rho_{13}) = 13.40$ ($14.47$ at Table 4.4's $\delta_h = 0.270$). **Figure 4.1** strictly depicts these local arc-level scoring formulas and wash rules on a single illustrative segment—it is **not** the output of a complete 12-farm solver optimization (see **Section 4.7** for a complete end-to-end solver run).

![Worked arcs and crisp risk indices in the numerical examples.](fig_4_1_worked_arcs.png)

**Figure 4.1.** Local arc-level scoring and mandatory intermediate C&D wash-rule illustration contrasting static pairwise risk ($R_{ij}^{\text{stat}}$) and continuous contamination-memory risk ($R_{ij}(\rho)$); not a complete solver dispatch plan.

---

## 4.4 Canonical Fixed-Station Operational Specification (`9` Constraint Groups)

To verify that every veterinary and logistics rule is stated unambiguously and without algebraic loopholes, the operational **Fixed-Station BA-VRP** is specified across two conflicting objectives (Section 4.4.1) and nine constraint groups cleanly partitioned into **Block A — Biosecurity and C&D Wash Constraints (`G1, G2, G3, G6`)** (Section 4.4.2) and **Block B — Operational Transport and Fleet-Routing Constraints (`G4, G5, G7, G8, G9`)** (Section 4.4.3), followed by a generality and scope-boundary positioning (Section 4.4.4). For compactness in Eq. `(4.6)`, $x_{iw}^m$ denotes aggregate inflow across the virtual visit-slot copies $\mathcal{W}_w^{\text{slot}} = \{w^{(1)}, \dots, w^{(\text{ws\_cap})}\} \subset N_{\text{virt}}$ of station $w$, i.e., $x_{iw}^m := \sum_{w^{(s)} \in \mathcal{W}_w^{\text{slot}}} x_{i, w^{(s)}}^m$.

### 4.4.1 Bi-Objective Operational Functions

$$
\begin{aligned}
\min \quad Z_{\text{cost}}(x) &= \sum_{m \in M_{\text{veh}}} \sum_{(i,j) \in E} c_{ij} x_{ij}^m
+ \sum_{m \in M_{\text{veh}}} \sum_{i \in N_{\text{virt}}} \sum_{w \in \bar{W}} c_{\text{wash}} x_{iw}^m \\
&\quad + \sum_{m \in M_{\text{veh}}:\,\text{out}(m)=1} F_{\text{out}} \sum_{j \in N_{\text{virt}}} x_{\text{start}(m), j}^m
\end{aligned} \tag{4.6}
$$

$$\min \quad \Omega(x) = \max_{m \in M_{\text{veh}},\, (i,j) \in E:\, x_{ij}^m = 1} R_{ij}(\rho_i^m) \tag{4.7}$$

### 4.4.2 Block A — Biosecurity, Contamination-Memory and C&D Wash Constraints (`G1, G2, G3, G6`)

1. **Group 1 (`G1`) — Fixed Active C&D Station Access, Virtual Wash-Slot Uniqueness & Per-Route Wash Cap ($\bar{y}_w$ Exogenous):** Vehicles may only visit pre-activated wash stations ($\bar{y}_w = 1$), total daily visits at each station $w \in W$ cannot exceed $\text{ws\_cap}$, each virtual visit-slot copy $w^{(s)} \in \mathcal{W}_w^{\text{slot}}$ can be entered at most once (eliminating single-node MTZ revisit cycles per Lean 4 Theorems 6–7), and each individual trip $m \in M_{\text{veh}}$ performs at most $w_{\max}$ washes:
   $$
   \begin{aligned}
   \sum_{m \in M_{\text{veh}}} \sum_{i \in N_{\text{virt}}} \sum_{w^{(s)} \in \mathcal{W}_w^{\text{slot}}} x_{i, w^{(s)}}^m &\le \text{ws\_cap} \cdot \bar{y}_w \qquad \forall w \in W, \\
   \sum_{m \in M_{\text{veh}}} \sum_{i \in N_{\text{virt}}} x_{i, w^{(s)}}^m &\le \bar{y}_w \qquad \forall w \in W,\; w^{(s)} \in \mathcal{W}_w^{\text{slot}}, \\
   \sum_{i \in N_{\text{virt}}} \sum_{w \in \bar{W}} \sum_{w^{(s)} \in \mathcal{W}_w^{\text{slot}}} x_{i, w^{(s)}}^m &\le w_{\max} \qquad \forall m \in M_{\text{veh}}
   \end{aligned} \tag{4.8}
   $$
2. **Group 2 (`G2`) — Peak Arc Biosecurity Risk Ceiling ($\Omega \le \varepsilon$) & Controlled Red-Farm Service:** High-risk ("red") farms $V_{\text{high}}$ are not instantaneously depopulated across an entire province and still require feed delivery, but every inbound and outbound leg must obey the risk cap $\varepsilon$:
   $$
   \begin{aligned}
   R_{ij}(\rho_i^m) \cdot x_{ij}^m &\le \varepsilon \le \Omega_{\max}, \qquad \Omega \ge R_{ij}(\rho_i^m) \cdot x_{ij}^m \\
   &\forall (i,j) \in E,\; m \in M_{\text{veh}}
   \end{aligned} \tag{4.9}
   $$
   *(In arc-flow MILP form, the bilinear indicator product is linearised via $R_{ij}(\rho_i^m) - \Omega_{\max}(1 - x_{ij}^m) \le \Omega$, whereas the path-based Set-Partitioning reformulation in Section 4.5 eliminates bilinear risk products completely by pricing exact continuous-memory route peaks $\omega_r$ inside ESPPRC via Eqs. `(4.2)`–`(4.5)`.)*
3. **Group 3 (`G3`) — Mandatory Intermediate C&D Wash & Stateful Dirty-Depot Protection:** Visiting any red farm $i \in V_{\text{high}}$ latches the binary dirty flag $z_i^m = 1$, which propagates monotonically across all downstream farm visits until reset at an active wash station $w^{(s)} \in \mathcal{W}_w^{\text{slot}}$ ($w \in \bar{W}$, where $\rho_w^m = \delta_w \rho_{\text{arr}}$ and $z_{w^{(s)}}^m = 0$), and strictly forbids any unwashed return to a feed depot $d \in V_{\text{depot}}$ (closing the low-risk-farm laundering loophole proved in Lean 4 Theorems 3–4):
   $$
   \begin{aligned}
   z_i^m &= 1 \qquad \forall i \in V_{\text{high}},\; m \in M_{\text{veh}}, \\
   z_{w^{(s)}}^m &= 0 \qquad \forall w \in \bar{W},\; w^{(s)} \in \mathcal{W}_w^{\text{slot}},\; m \in M_{\text{veh}}, \\
   z_j^m &\ge z_i^m - \bigl(1 - x_{ij}^m\bigr) \qquad \forall i \in N_{\text{virt}},\; j \in V_{\text{farm}},\; m \in M_{\text{veh}}, \\
   x_{ud}^m + z_u^m &\le 1 \qquad \forall u \in V_{\text{farm}},\; d \in V_{\text{depot}},\; m \in M_{\text{veh}}
   \end{aligned} \tag{4.9a}
   $$
   *(In particular, $z_i^m = 1$ for $i \in V_{\text{high}}$ immediately forces $x_{id}^m = 0$ on every direct high-risk-to-depot leg, while inductive propagation prevents dirty vehicles from laundering contamination through clean farms before returning to a mill.)*
4. **Group 6 (`G6`) — Biosecurity Zone-Crossing Limit:** Each vehicle trip may cross regional biosecurity zone boundaries at most $C_{\max}^{\text{cross}}$ times: $\sum_{(i,j) \in E:\,\text{zone}(i) \ne \text{zone}(j)} x_{ij}^m \le C_{\max}^{\text{cross}}$ ($\forall m \in M_{\text{veh}}$).

### 4.4.3 Block B — Operational Transport and Fleet-Routing Constraints (`G4, G5, G7, G8, G9`)

5. **Group 4 (`G4`) — Multi-Compartment, Backhaul & Total Vehicle Payload Capacities:** Using tight compartment-specific bounds $Q_m^c$ and tracking cumulative running load with backhaul pickup $q_j^{\text{backhaul}}$ (Lean 4 Theorem 25):
   $$
   \begin{aligned}
   q_i^c \le u_{i,m}^c &\le Q_m^c \quad (c \in \{\text{piglet}, \text{adult}\}), \qquad 0 \le u_{i,m}^{\text{tot}} \le Q_m^{\text{total}}, \\
   u_{\text{start}(m), m}^{\text{tot}} &\ge \sum_{i \in V_{\text{farm}}} \bigl(q_i^{\text{piglet}} + q_i^{\text{adult}}\bigr) \sum_{j \in N_{\text{virt}}} x_{ij}^m, \\
   u_{j,m}^c &\ge u_{i,m}^c + q_j^c - Q_m^c(1 - x_{ij}^m), \\
   u_{j,m}^{\text{tot}} &\ge u_{i,m}^{\text{tot}} + q_j^{\text{backhaul}} - (q_j^{\text{piglet}} + q_j^{\text{adult}}) - Q_m^{\text{total}}(1 - x_{ij}^m)
   \end{aligned} \tag{4.10}
   $$
6. **Group 5 (`G5`) — Service Time Windows, Wash Duration, and Shift Horizon:** Using tight per-arc Big-$M$ constants $M_{ij} = \max(0, b_i + \tau_i + t_{ij} - a_j)$:
   $$t_j^m \ge t_i^m + \tau_i + t_{ij} - M_{ij}(1 - x_{ij}^m), \qquad a_i \le t_i^m \le b_i, \qquad t_{\text{end}(m)}^m \le H \tag{4.11}$$
   where stop duration $\tau_i = t_{\text{service}}$ at farms and $\tau_w = t_{\text{wash}} = 20\text{ min}$ at active C&D stations.
7. **Group 7 (`G7`) — Farm Road-Access & Truck-Class Compatibility:** $x_{ij}^m = 0$ for all $j \in V_{\text{small}}$, $i \in N_{\text{virt}} \setminus \{j\}$, and $m \in M_{\text{veh}}$ whenever $\text{type}(m) \notin \text{AllowedTypes}(j)$.
8. **Group 8 (`G8`) — Fleet Size Limit ($|K|$), Inter-Trip Reload Buffer & Symmetry Breaking:** Active routes cannot exceed available fleet trips, and consecutive trips of physical truck $k \in K$ satisfy $t_{\text{start}}^{k,t+1} \ge t_{\text{end}}^{k,t} + t_{\text{reload}}$ ($t_{\text{reload}} = 30\text{ min}$). To suppress duplicate-vehicle and trip-slot permutations in the 3-index arc-flow MILP, symmetry-breaking constraints order vehicle activation within each identical truck class ($\sum_j x_{\text{start}(k),j}^{k,1} \ge \sum_j x_{\text{start}(k+1),j}^{k+1,1}$) and enforce sequential trip usage ($\sum_j x_{\text{start}(k),j}^{k,t} \ge \sum_j x_{\text{start}(k),j}^{k,t+1}$).
9. **Group 9 (`G9`) — Exact Farm Demand Coverage, Home-Depot Trip Gating & Flow Conservation:** Every farm is visited exactly once, each virtual trip slot $m \in M_{\text{veh}}$ departs its home depot at most once (allowing idle trip slots while gating outsourced dispatch surcharges $F_{\text{out}}$ in Eq. `(4.6)` per Lean 4 Theorem 8), and arc flow is conserved at every virtual vertex:
   $$
   \begin{aligned}
   \sum_{m \in M_{\text{veh}}} \sum_{j \in N_{\text{virt}}} x_{ij}^m &= 1 \qquad \forall i \in V_{\text{farm}}, \\
   \sum_{j \in N_{\text{virt}}} x_{\text{start}(m), j}^m &= \sum_{i \in N_{\text{virt}}} x_{i, \text{end}(m)}^m \le 1 \qquad \forall m \in M_{\text{veh}}, \\
   \sum_{i \in N_{\text{virt}}} x_{ij}^m &= \sum_{l \in N_{\text{virt}}} x_{jl}^m \qquad \forall j \in N_{\text{virt}} \setminus \{\text{start}(m), \text{end}(m)\},\; m \in M_{\text{veh}}
   \end{aligned} \tag{4.12}
   $$

### 4.4.4 Generality, Formulation Scale, and Scope-Boundary Positioning

Positioned against the unified four-axis biosecurity routing taxonomy maintained in the companion systematic review (`vkas0812-sys/ba-routing-review`), the nine constraint groups `(G1)`–`(G9)` provide a **closed, general canonical formulation for single-day Fixed-Station Biosecure VRP** at coordinate **`(D3, N3, O2, U2b)`**:

- **Operational & Biosecurity Superset Coverage:** Block B (`G4, G5, G7, G8, G9`) unifies the operational rules encountered separately across animal-feed and livestock routing models—multi-depot dispatch, heterogeneous multi-trip fleets with 3PL outsourcing (Sessomboon et al., 2025), multi-compartment and backhaul loads (Oppen, Løkketangen, & Desrosiers, 2010; Guitián de Frutos & Casas-Méndez, 2019), time windows, and narrow rural road-access bans (Raba et al., 2022)—while Block A (`G1, G2, G3, G6`) overlays path-dependent contamination carryover (`D3`), imperfect fixed-station C&D attenuation (`N3`), catastrophe-avoiding Min–Max peak risk (`O2`, generalising Wang et al., 2023), and conservative right $\alpha$-cut uncertainty (`U2b`). Classical cost-only or static-risk variants (`D0`–`D2`, `N1`, single-day `N2`) arise directly as degenerate parameter limits ($\lambda = 0$, $\delta_w = 0$, $\bar{W} = \emptyset$, or $\varepsilon \to \infty$).
- **Explicit Out-of-Scope Boundaries:** Five extension classes catalogued in `ba-routing-review` remain deliberately outside single-day Fixed-Station `BA-VRP`: (i) **Split Delivery (`SD`)**, excluded by `G9` (`Eq. 4.12`) under the assumption $q_i^c \le \max_{k \in \text{Allowed}(i)} Q_k^c$ because splitting orders across multiple vehicles raises cross-farm contact degree under ASF threat (cf. Sessomboon et al., 2025; Ghosh & Roy, 2023); (ii) **Endogenous Facility Siting (`N4` Location-Routing)**, excluded by keeping $\bar{y}_w$ exogenous in `G1` (`Eq. 4.8`) and reserved as Companion Paper 2 (`BA-LRP`, Section 6.4); (iii) **Multi-Period Silo Inventory / Production Coupling (`N2` IRP/PRP)**, excluded because planning is single-day operational dispatch (cf. Raba et al., 2022); (iv) **Flexible Feed-to-Compartment Assignment & Multi-Echelon Closed-Loop Reverse Flows (`N5`)**, omitted beyond fixed compartment limits (`G4`; cf. Guitián de Frutos & Casas-Méndez, 2019; Ghosh & Roy, 2023); and (v) **Coupled Multi-Week Population Outbreak Feedback (`D4` SEIR/ABM)**, decoupled from daily vehicle-level optimization to preserve exact tractability (cf. Galvis et al., 2024, 2025; Martinez et al., 2025).
- **Direct Motivation for Path-Based Reformulation (Section 4.5):** On the canonical 12-farm operational instance (`2` depots, `4` active stations $\times$ `ws_cap = 3` $\Rightarrow |N_{\text{virt}}| = 26$, $|E| = 624$ valid arcs, $|M_{\text{veh}}| = 50$ trips), instantiating the closed 3-index arc-flow specification `(4.8)`–`(4.12)` generates **`173,912` functional linear constraints** (excluding variable fixings and box bounds; `89.7%` concentrated in the $O(|E|\cdot|M_{\text{veh}}|)$ groups `G2`, `G4`, and `G5`, and `98.3%` once `G3` dirty-flag propagation is included), alongside weak Big-$M$ LP relaxations. Section 4.5 embeds `G2`–`G8` inside exact C++17 ESPPRC pricing, collapsing the master problem to **`17`–`24` base linear rows** (and **`0` MILP rows** in exact `A2-Profile`) while preserving 100% of `(G1)`–`(G9)`.

---

## 4.5 Path-Based Set-Partitioning Reformulation, Exact `A2-Profile`, and Large-Scale `A2-Beam-VRP`

### 4.5.1 Set-Partitioning Master Formulation Over Fixed Active C&D Stations

Because continuous contamination $\rho_j = s_j + (1 - s_j)\rho_i e^{-\lambda d_{ij}}$ is nonlinear and path-dependent, Big-$M$ arc-flow linearisations suffer `52%–87%` LP relaxation gaps on 12-farm instances. By embedding Eqs. `(4.2)`–`(4.5)` and Constraint Groups `(G2)`–`(G8)` directly inside elementary route generation, **BA-VRP** reformulates cleanly as a **Fixed-Station Set-Partitioning Problem**:

$$\min_{x_r \in \{0,1\}} \quad Z_{\text{cost}}(x) = \sum_{r \in \mathcal{R}} c_r x_r \qquad \text{and} \qquad \min_{x_r \in \{0,1\}} \quad \Omega(x) = \max_{r \in \mathcal{R}:\, x_r = 1} \omega_r \tag{4.13}$$

$$
\begin{aligned}
\text{subject to:} \quad &\sum_{r \in \mathcal{R}} a_{ir} x_r = 1 \;\;\forall i \in V_{\text{farm}}, \\
&\sum_{r \in \mathcal{R}} w_{hr} x_r \le \text{ws\_cap} \;\;\forall h \in \bar{W}, \qquad \sum_{r \in \mathcal{R}} x_r \le |M_{\text{veh}}|
\end{aligned} \tag{4.14}
$$

where $a_{ir} \in \{0,1\}$ indicates whether route $r$ serves farm $i$, $w_{hr} \in \{0,1,2\}$ counts wash visits of route $r$ at active station $h \in \bar{W}$, $c_r$ is the exact route cost, and $\omega_r = \max_{(u,v) \in r} R_{uv}(\rho_u)$ is its exact peak arc biosecurity risk. For multi-depot, multi-trip instances (`Sections 5.9.2, 5.9.4–5.9.5`), the master problem additionally enforces per-vehicle-group trip-count and shift-duration bounds alongside exact `G8` multi-trip reload packing verification (via lazy no-good cuts in SP-MILP and exact multi-trip packing backup in `A2-Profile-9C`, `solvers_eps_and_a2.py`).

### 4.5.2 Exact Zero-MILP Solver for Small-to-Medium Instances (`A2-Profile`)

For $n \le 16$ farms (tested up to $n = 20$ on pure-CVRP QOBLIB `XSH` and extended up to $n = 25$ via hybrid pricing; `bavrp_profile_engine.cpp`, `bavrp_profile_gen.cpp`), **`A2-Profile`** computes **100% of the exact non-dominated Pareto frontier** in one pass with **`0` MILP calls**:

1. **One-Pass Contamination-Memory ESPPRC & Route Skyline Pruning (Lean 4 Theorem 18):** Labels $L = (\text{node}, M, W, \text{load}, t_{\text{eff}}, \rho, \omega, z, c)$ are extended with exact load-based completion-slack time clamping ($t_{\text{eff}} = 0$ whenever remaining horizon guarantees completion). Completed depot-returning routes ($z = 0$) sharing identical $(M_r, W_r)$ retain only their strict $(c_r, \omega_r)$ Pareto skyline $\mathcal{R}_{\text{sky}}$, which is provably sufficient for *every* risk ceiling $\varepsilon \ge 0$.
2. **Symmetry-Broken Bitmask Pareto-Profile Cover Join (Theorem 18; contrasted with two-stage lexicographic $\varepsilon$-constraint in Theorem 26 and strict bi-objective conflict in Theorem 27):** Layering subsets $S \subseteq \{1, \dots, n\}$ by cardinality $|S|$ and anchoring transitions on the lowest-index uncovered farm $\text{lsb}(\bar{S})$ eliminates all $k!$ route-permutation duplicates. At $S_{\text{full}} = 2^n - 1$, strict dominance filtering returns every exact Pareto-optimal dispatch plan $(Z_{\text{cost}}^*, \Omega^*)$ simultaneously without $\theta$-perturbation weights or iterative MILP restarts.
3. **`SplitMix64Hash` Sparse Key Bijection and Exact Global Fleet-Slack $\Delta$-Pruning (`bavrp_profile_gen.cpp`, Lean 4 Theorems 28–31):** In sparse hash mode (`n_dense_keys > 2e7`, guarded by `n_w_states <= 2^20`), packed 64-bit DP keys `(node << 50) | (mask << 20) | wcode` support up to `30`-bit farm masks for pricing (`n <= 24` when the $2^n$ cover join is enabled) and carry 20 trailing zero bits whenever no wash stations are used (`wcode = 0`), collapsing every zero-wash label into bucket `0` under power-of-2 identity hashing (`Theorem 28a`); applying the bijective 64-bit `SplitMix64Hash` mixer (`Theorem 28b`) restores $O(1)$ bucket dispersion. Additionally, for fixed-fleet homogeneous cover joins with non-negative demands (`QF[f] >= 0`) and total demand $D = \sum_{i=1}^n q_i$, fleet slack $\Delta = K Q - D$ implies that every active route must carry at least $L_r \ge D - (K - 1)Q = Q - \Delta$ (`Theorem 29`), enabling sound prefix lookahead pruning via residual-capacity demand summation (`can_reach_min_load`, `Theorem 30`) while preserving exact-mask bucket dominance invariance and compressing cover-join transitions multiplicatively (`Theorem 31`).
4. **Hybrid Exact Boundary Extension (`A2-Pricing + Lagrangian Reduced-Cost Fixed SP-MILP`, $n = 20..25$):** When multi-station networks exceed the $O(2^n \cdot (\text{ws\_cap}+1)^{|\bar{W}|})$ bitmask join envelope, decoupling zero-copy streaming C++17 pricing (`run_fixed_join = 0`) from the cover join and collapsing completed trips per `(mask, wcode)` profile into a pure-binary Set-Partitioning MILP accelerated by Lagrangian reduced-cost variable elimination pushes certified exactness up to `56.3M–63.5M` DP labels (`4.16–4.99 GiB` RAM at $n = 25$; Section 5.9.6).

**Algorithm 4.1 (`A2-Profile` Exact Zero-MILP Solver).** *Inputs:* Single-depot instance $(V, E, q, Q, H, |K|, \bar{W}, \text{ws\_cap}, w_{\max})$, risk `mode` $\in \{0,1\}$, crisp Stage-1 parameters $(s, g\cdot\text{Sus}, \delta_h, s_{\text{clean}}, \lambda, R^{\text{stat}})$, nadir cutoff $\varepsilon_{\max}$. *Output:* Complete certified globally exact Pareto frontier $\mathcal{P}^* = \{(Z_{\text{cost}}^*, \Omega^*, \mathcal{R}^*)\}$ (guaranteed exact whenever ESPPRC finishes with zero label-cap truncation, `run_fixed_join = 1`, $n \le 24$, non-negative demands $q_i \ge 0$, monotone Eqs. `4.2`–`4.5`, and exact-bucket dominance per Lean 4 Theorems 15, 18, and 28–31).

```text
Algorithm 4.1: A2-Profile (bavrp_profile_engine.cpp / bavrp_profile_gen.cpp)
------------------------------------------------------------------------------
Input : Single-depot graph, active_ws, ws_cap, QF>=0, CAP, HOR, NVEH, eps_max
Output: Exact non-dominated Pareto set P* = {(Z_cost*, Omega*, route_ids*)}

1. [Feasible Route Generation & Bucket Dominance]
   Init pool <- {L0=(node=0, M=0, wcode=0, load=0, tm=0, eff=0, rho=sc, z=0)}
   front <- [L0]; completed_head[mask, wcode] <- EMPTY
   while front is non-empty:
     nxt <- []
     for cur in front (skip if cur.dominated):
       // Stage B: Close feasible biosecure route to depot 0 (z == 0 required)
       if cur.node != 0 and cur.mask != 0 and (mode == 0 or cur.dirty == 0):
         t2 <- cur.tm + TT[cur.node][0]
         r0 <- (mode == 0) ? Rmat[cur.node][0] : 100*cur.rho*DEC[cur.node][0]
         if t2 <= HOR and r0 <= eps_max:
           (c2, om2) <- (cur.cost + CST[cur.node][0], max(cur.omega, r0))
           Insert/prune strict (c2, om2) skyline in completed_head[cur.mask,
             cur.wcode] (discard any route strictly dominated within group)
       // Extend to unvisited farm b in 1..n (check CAP, HOR, eps_max)
       for b in 1..n with ((cur.mask >> (b-1)) & 1) == 0 and load+QF[b] <= CAP:
         Compute t2, eff2=compute_eff_tm(...), rho_next=S[b]+(1-S[b])*rr,
           r_arc=100*rr*GS[b], dirty_next=cur.dirty|HIGH[b]; skip if r_arc>eps_max
         Prune by dominance inside bucket (b, cur.mask|(1<<(b-1)), cur.wcode)
       // Extend to active C&D wash station h in active_ws (nw < w_max)
       if cur.nw < w_max and cur.node in 1..n:
         for h in active_ws with w_count(h) < min(2, ws_cap):
           Update rho_next <- rr * dH, dirty_next <- 0, increment nw & wcode
           Prune by dominance inside bucket (h, cur.mask, nwcode)
     front <- nxt
2. [Route Skyline Collection -> R_sky]
   Extract all surviving endpoints in completed_head[mask, wcode] -> R_sky
   Bucket by_first[ctz(r.mask)] <- nondominated (cost, omega) per (mask, wcode)
3. [Symmetry-Broken Bitmask Pareto-Profile Cover Join]
   dp[0][0] <- {(cost=0, omega=0, n_routes=0, rids=[])}
   for mask = 0 .. (1 << n) - 2:
     if dp[mask] is empty: continue
     anchor <- ctz(((1 << n) - 1) ^ mask)       // Lowest uncovered farm index
     for (scode, sky) in dp[mask], route fr in by_first[anchor]:
       if (mask & fr.mask) != 0: continue
       if any cur_w[s] + fr.wuse[s] > ws_cap: continue
       nmask <- mask | fr.mask; ncode <- scode + encode(fr.wuse)
       for ce in sky with ce.n_routes + 1 <= NVEH:
         (nc, nom) <- (ce.cost + fr.cost, max(ce.omega, fr.omega))
         Update (nc, nom, rids + [fr.id]) strictly on dp[nmask][ncode] skyline
4. [Exact Frontier Return]
   Filter all entries in dp[(1 << n) - 1][*] by strict (cost, omega) skyline
   return P*                                    // 0 MILPs, certified 0.00% exact
```

### 4.5.3 Scalable Column-Guided Matheuristic for Large Instances (`A2-Beam-VRP`, $n \in \{35, 55\}$)

When $n \ge 20$ exceeds the $O(2^n)$ bitmask cover-join memory/time envelope, **`A2-Beam-VRP`** (`bavrp_vrp_beam_price.cpp` / `run_vrp_large_n55_benchmark.py`) scales the same Set-Partitioning formulation `(4.13)`–`(4.14)` to $n = 55$ farms:

1. **Stage 1 — Multi-Start Biosecure Split Column Harvesting:** Generates diverse Nearest-Neighbour + 2-Opt + biosecurity-sorted giant tours and splits them over active stations $\bar{W}$ to seed a feasible monotone column pool across $\varepsilon$.
2. **Stage 2 — 64-Bit Beam ESPPRC Pricing & Zero-State 3-Farm Subset-Row Cuts:** Solves the LP relaxation of `(4.14)`, extracts duals $(\pi_i, \mu_h, \sigma)$, separates violated 3-farm Subset-Row inequalities $\sum_{r: |M_r \cap T| \ge 2} x_r \le 1$ on fractional columns, and prices negative-reduced-cost routes via a 64-bit `uint64_t` bitmask beam ESPPRC pricer (`n <= 62`) with zero state-space expansion. Specifically, whereas classic Branch-Cut-and-Price dominance across subset masks $M_1 \subseteq M_2$ requires one parity bit per active 3-SR cut, `bavrp_vrp_beam_price.cpp` buckets dominance strictly among labels sharing an identical farm bitmask $M$; because $|M \cap T|$ is identical for every label pair compared in the same bucket, 3-SR dual penalties apply directly without adding extra state dimensions (and `A2-Beam-FullSpec` extends this exact-mask bucket to 128-bit `uint128` for $n = 100$).
3. **Stage 3 — Reduced-Cost Filtered Pure 0–1 Set-Partitioning Cover IP:** Solves `(4.13)`–`(4.14)` with lexicographic tie-breaker $c_r + 10^{-5}\omega_r$ over the top reduced-cost columns (retaining Stage-1 primal incumbent columns for guaranteed monotonicity), jumping adaptively $\varepsilon \leftarrow \min(\varepsilon_{\text{next}}, \Omega^* - \delta)$ across the frontier.

**Algorithm 4.2 (`A2-Beam-VRP` Column-Guided Matheuristic).** *Inputs:* Fixed-station instance ($n \le 62$), beam width $B$, adaptive $\varepsilon$-schedule, Cover-IP limit $t_{\text{IP}}$, total wall-clock budget $T_{\max}$. *Output:* Independently verified primal-feasible Pareto frontier $\widehat{\mathcal{P}}$ (matheuristic upper bound; not certified globally exact because beam truncation $B$ and IP column cap `<= 550` omit ungenerated columns).

```text
Algorithm 4.2: A2-Beam-VRP (bavrp_vrp_beam_price.cpp & run_a2_beam_vrp)
------------------------------------------------------------------------------
Input : Instance with active_ws, beam B=550, schedule, t_IP, budget T_max
Output: Verified non-dominated Pareto approximation P_hat (upper bound)

1. [Seed Route Pool Initialization -> by_sig]
   Insert singletons (0, f, 0) & (0, f, w*, 0) per farm into by_sig[(M, W)]
   tours <- build_diverse_tsp_bank(inst, multi_tsp=True) // NN+2Opt+BioRank
   raw_pts <- []
2. [Outer Adaptive Epsilon Sweep]
   for eps_cand in [100, 75, 55, 42, 32, 25, 20, 15, 13, 11]:
     if elapsed >= T_max: break
     eps <- min(eps_cand, last_omega - 0.15) if last_omega < INF else eps_cand
     if eps < 9.0: break
     Decode all tours via split_biosecure_fixed_vrp(..., eps) -> by_sig, inc
3. [Column Generation + Zero-State 3-SR Cuts]
     for cg_iter = 1..9 (and 4 more after 3-SR cut separation):
       P <- [c in by_sig.values() if c.omega <= eps]
       (lp, pi, mu, sig, sr_duals) <- solve_vrp_master_lp(P, sr_masks)
       if lp infeasible or cg_iter == 9:
         if |sr_masks| < 16: add up to 4 cuts sum_{|M_r & T|>=2} x_r <= 1
       cand <- price_vrp_beam_64_cpp(eps, pi, mu, sig, sr_masks, sr_duals, B)
         // Exact-mask bucket (mask, node, nw): apply -sr_duals[s] when
         // popcount(mask & T) == 1 (zero extra DP bits); retain top-B/layer
       Add up to 40 negative-RC elementary routes to by_sig; stop if 0 added
4. [Set-Partitioning Cover IP Route Selection]
     Select <= 550 cols in P prioritizing (LP_active | inc | singletons) & low RC
     sol <- solve_vrp_cover_ip(P_ip, eps, tl=t_IP) // min sum (c_r + 1e-5*om_r)x_r
     Keep inc if superior; verify sol via validate_general_bavrp_solution
     if sol is None: break
     Append (sol.cost, sol.omega) to raw_pts; last_omega <- sol.omega
5. return P_hat <- nondominated_front(raw_pts)
```

### 4.5.4 Ultra-Large Multi-Depot Metaheuristic (`Evo-HGS-LNS-9C`) and Global Set-Partitioning Post-Polishing ($n = 100..600$)

Above $n = 100$ multi-depot farms (`G1`–`G9` + Late-Defuzzification), both exhaustive bitmask enumeration and fixed-bitwidth `128`-bit pricing hit combinatorial limits. **Tier 3 (`Evo-HGS-LNS-9C`)** (`hgs_lns_9c.py`, compiled C++17 core `vrp9c_fast_core.cpp` / `libvrp9c_fast.so`) discards column generation and MILP cover calls altogether (`0.0` MILPs), maintaining an evolving multi-objective population across the $(Z_{\text{cost}}, \Omega_{\text{late}})$ Pareto archive via Hybrid Genetic Search crossover, Large Neighborhood Search (`Destroy & Repair`) operators, and biosecurity wash-station insertion/removal moves verified natively in $O(n)$ C++.

**Algorithm 4.3 (`Evo-HGS-LNS-9C` Zero-MILP Metaheuristic).** *Inputs:* Prepared full-9C multi-depot instance (`G1`–`G9`, fixed $\bar{W}$), initial feasible witnesses, TFN right $\alpha$-cut level $\alpha = 0.80$, random seed, wall-clock budget $T_{\max}$. *Output:* Verified feasible Pareto frontier $\widehat{\mathcal{P}}_{\text{HGS}}$ (`0` MILPs; primal-feasible anytime heuristic archive, not certified globally exact) and harvested 3D-skyline column pool $\mathcal{R}_{\text{harv}}$.

```text
Algorithm 4.3: Evo-HGS-LNS-9C (hgs_lns_9c.py / vrp9c_fast_core.cpp)
------------------------------------------------------------------------------
Input : PreparedInstance p (G1-G9, fixed W_bar), witnesses, budget T_max, seed
Output: Verified feasible front P_HGS (0 MILPs) + harvested pool R_harv

1. [Population & Archive Initialization]
   Load cost & biosecure witnesses into archive + AnytimeArchive; init R_harv
   Run V_small-first CW savings packer (_build_greedy_clustered_state),
     outsourced-trip compression, and warm-up biosecurity VND (within 0.28*T_max)
2. [Main Anytime Search Loop Until Budget Stopping Criterion]
   while perf_counter() < t0 + T_max:
     Select adaptive eps (cost-anchor eps=100 / floor-push / HV-gap bisection)
     cur <- best feasible state in archive for eps (else min-omega fallback)
     for it = 0..11 (stop early if time >= deadline):
       if it == 0 and round % crossover_period == 0:
         x_child <- _pareto_set_cover_crossover(p1_cost, p2_risk, eps)
         Insert x_child into archive & tracker
       Select (d_op, r_op) by adaptive roulette weights; set q ~ sqrt(n)
       victims <- _select_destroy_farms(cur, d_op, q, force_bottleneck)
       (partial, unass) <- _remove_farms_smart(cur, victims) // preserve z=0
       cand <- _repair_state_fast(partial, unass, r_op, eps) // C++17 delta-cache
       Periodically compress outsourced trips & run _run_biosecurity_vnd
       // Native G1-G9 check (_check_schedule_fast, QF, ws_cap) & Late-Defuzz
       Update AnytimeArchive with (cand.cost, Omega_late); update cur & weights
3. [Stop & Finalize]
   return (tracker.finalize_front(), R_harv <- skyline_prune_3d(pool))
```

**Optional `Tier 3+` Post-Processing (Risk-Locked Global Set-Partitioning Post-Polishing, Separate from Core `Evo-HGS-LNS-9C`).** Whenever a commercial MILP solver is available at ultra-large scale ($n = 400..600$), an optional post-processing wrapper (**`PostPolish_StrictDom`**, implemented separately in `run_hgs_gurobi_sp_polish_n400plus.py`) can be invoked *after* Algorithm 4.3 completes to recombine the finite `3.1k–5.9k` trip pool $\mathcal{R}_{\text{harv}}$ harvested across HGS's Pareto frontier and transient LNS states, locking every selected column to $\omega_r \le \Omega_{\text{HGS}} + 10^{-4}$ so biosecurity risk never creeps upward (Section 5.9.7). This Set-Partitioning pass is strictly an optional **`Tier 3+` hybrid post-processing stage** outside core zero-MILP `Evo-HGS-LNS-9C`; furthermore, `0.0%` MIP gap on `PostPolish_StrictDom` certifies optimality *over the finite harvested pool $\mathcal{R}_{\text{harv}}$*, not global optimality over all elementary routes.

**Exact Certification Versus Heuristic Boundaries Across Tiers 1–3.** Across Section 4.5, only **Tier 1 `A2-Profile`** (when `complete == true`, `run_fixed_join = 1`, $n \le 24$) and its hybrid reduced-cost SP-MILP extension ($n = 20..25$) return **certified global Pareto optima** verified by Lean 4 Theorems 18 and 28–31 and three-layer cross-checks. **Tier 2 (`A2-Beam-VRP`)** and **Tier 3 (`Evo-HGS-LNS-9C`)** deliver **independently feasibility-verified heuristic / matheuristic frontiers** rather than global optimality proofs; small worked illustrations in Section 4.7 clarify operator mechanics only, whereas all quantitative runtime and solution-quality evaluations reside exclusively in Chapter 5.

---

## 4.6 Canonical Benchmark Dataset Tables

Tables 4.1–4.5 document the canonical 12-farm provincial benchmark parameters (`ch4_cg_instance.json`, represented on a **calibrated synthetic planar provincial grid** preserving realistic Vietnamese regional distances and East/West biosecurity zoning rather than raw road-network GPS telemetry) used alongside the expanded $M = 55$ (`n = 12, 16, 20`) and Solomon `n = 35, 55, 100` suites in Chapter 5. For head-to-head solver benchmarking in Chapter 5 (`Exp 2` and `Track 1A/1B`), the canonical instance uses the single-mill reduction ($|D| = 1$, capacity $Q = 40$ or $Q = 100$ on `ba_n12_s01`), while multi-depot coordination and heterogeneous fleet capacities (`3 t / 4 t / 6 t`) are evaluated directly in `Exp 4`, Section 5.5.3, Section 5.6, and `independent_validator.py`. In the full multi-depot nine-constraint suite (`vrp9_ch4_canonical_n12`, `generate_benchmark.py`), Table 4.1's normalised planar coordinates $(X, Y)$ are mapped onto a `[0, 100]^2` km provincial grid via $(\text{round}(50 + 8X),\, \text{round}(50 + 10Y))$, with travel cost and transit duration evaluated using integer-truncated Euclidean distances $\lfloor d_{uv} \rfloor$ while exponential pathogen decay $e^{-\lambda d_{uv}}$ uses exact continuous $d_{uv}$. Table 4.4 and Figure 4.3 report the exact three-decimal right $\alpha$-cut evaluations $(g_{\text{med}}, g_{\text{low}}, \text{Sus}_{\text{med}}, \text{Sus}_{\text{low}}) = (0.504, 0.304, 0.646, 0.446)$ used across the Stage-1 sensitivity, `FullSpec` $n = 100$, and `50,000`-draw Monte Carlo suites, whereas the locked legacy `notebook_baseline` parameter file (`ch4_cg_instance.json` in `Exp 1–2`) retains two-decimal rounded constants $(0.520, 0.320, 0.670, 0.470)$ for bit-exact historical comparability.

Table 4.1. Calibrated synthetic planar provincial network layout, biosecurity risk tiers, and rural road-access rules.

| Node ID ($p$) | Node Name / Entity | Calibrated Planar Coordinates $(X, Y)$ | Node Category | Risk Tier | Regional Zone | Accessibility Restriction |
|:---:|:---|:---:|:---:|:---:|:---:|:---:|
| **0** | Central Depot South | $(0.0, -0.8)$ | Depot | Neutral | Neutral | All Vehicles |
| **16** | Central Depot North | $(-1.5, 3.2)$ | Depot | Neutral | Neutral | All Vehicles |
| **1** | Farm F1 | $(-3.8, 2.0)$ | Customer Farm | Low Risk (`F1`) | West | Small Truck Only ($V_{\text{small}}$) |
| **2** | Farm F2 | $(4.0, 2.5)$ | Customer Farm | Medium Risk (`F2`) | East | All Vehicles |
| **3** | Farm F3 | $(-2.5, -2.5)$ | Customer Farm | High Risk (`F3`) | West | Small Truck Only ($V_{\text{small}}$) |
| **4** | Farm F4 | $(2.5, -2.5)$ | Customer Farm | Medium Risk (`F2`) | East | All Vehicles |
| **5** | Farm F5 | $(1.5, 3.2)$ | Customer Farm | Low Risk (`F1`) | East | All Vehicles |
| **6** | Farm F6 | $(-5.0, -1.5)$ | Customer Farm | High Risk (`F3`) | West | All Vehicles |
| **7** | Farm F7 | $(-1.0, 1.5)$ | Customer Farm | Low Risk (`F1`) | West | Small Truck Only ($V_{\text{small}}$) |
| **8** | Farm F8 | $(1.0, 1.5)$ | Customer Farm | Low Risk (`F1`) | East | All Vehicles |
| **9** | Farm F9 | $(-4.0, 0.0)$ | Customer Farm | High Risk (`F3`) | West | All Vehicles |
| **10** | Farm F10 | $(4.0, 0.0)$ | Customer Farm | Medium Risk (`F2`) | East | All Vehicles |
| **11** | Farm F11 | $(-1.5, -1.5)$ | Customer Farm | Low Risk (`F1`) | West | Small Truck Only ($V_{\text{small}}$) |
| **12** | Farm F12 | $(1.5, -1.5)$ | Customer Farm | High Risk (`F3`) | East | All Vehicles |
| **13..15, 17..23** | C&D Wash Stations $W_1..W_{10}$ | Corridor GIS sites | C&D Wash Site | Active subset $\bar{W}$ ($\bar{y}_w = 1$) | Neutral | All Vehicles |

![Depots, farms, and wash stations that have numeric coordinates.](fig_4_2_network_nodes.png)

**Figure 4.2.** Spatial layout of depots, risk-stratified farms, and C&D wash stations on the canonical provincial benchmark.

Table 4.2. Customer farm compartment demands, service time windows, and stop durations.

| Farm ID ($i$) | Piglet Demand ($q_i^{\text{piglet}}$) | Adult Demand ($q_i^{\text{adult}}$) | Backhaul Demand ($q_i^{\text{backhaul}}$) | Service Time Window $[a_i, b_i]$ (min) | Service Duration ($t_{\text{service}}$, min) |
|:---:|:---:|:---:|:---:|:---:|:---:|
| **1** | 3 | 0 | 0 | $[0, 300]$ | 10 |
| **2** | 0 | 1 | 1 | $[10, 150]$ | 10 |
| **3** | 1 | 0 | 0 | $[0, 300]$ | 10 |
| **4** | 0 | 3 | 0 | $[30, 200]$ | 10 |
| **5** | 1 | 0 | 0 | $[0, 300]$ | 10 |
| **6** | 0 | 2 | 1 | $[0, 300]$ | 10 |
| **7** | 2 | 0 | 0 | $[0, 300]$ | 10 |
| **8** | 0 | 1 | 0 | $[0, 300]$ | 10 |
| **9** | 1 | 0 | 0 | $[0, 300]$ | 10 |
| **10** | 0 | 2 | 1 | $[0, 300]$ | 10 |
| **11** | 1 | 0 | 0 | $[0, 300]$ | 10 |
| **12** | 0 | 1 | 1 | $[0, 300]$ | 10 |

Table 4.3. Heterogeneous physical truck fleet specifications and multi-trip configuration ($|K| = 10$).

| Physical Truck ID ($k$) | Fleet Category | Vehicle Class | Home Depot | Total Capacity ($Q_k^{\text{total}}$) | Compartment Cap. ($Q_k^c$) | Outsourced Fee ($F_k^{\text{fixed}}$) | Max Daily Trips ($|T|$) | Reload Buffer ($t_{\text{reload}}$) |
|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|
| **Trucks 0, 3, 8** | Internal Owned | Type 0 (Small) | Depot 0 | 3 tonnes | 3 tonnes | 0 | 5 trips | 30 min |
| **Trucks 1, 4, 6, 7** | Internal Owned | Type 1 (Large) | Depot 16 | 4 tonnes | 4 tonnes | 0 | 5 trips | 30 min |
| **Trucks 2, 9** | Outsourced Fleet | Type 2 (Outsourced) | Depot 16 | 6 tonnes | 6 tonnes | 2000 | 5 trips | 30 min |
| **Truck 5** | Outsourced Fleet | Type 2 (Outsourced) | Depot 0 | 6 tonnes | 6 tonnes | 2000 | 5 trips | 30 min |

Table 4.4. Stage-1 Triangular Fuzzy Number (TFN) inputs and conservative right $\alpha$-cut parameters ($\alpha = 0.80$).

| Parameter Name | Symbol | Biological Meaning | Input TFN $\tilde{z} = (z^L, z^M, z^R)$ | Right $\alpha$-Cut Formula ($\alpha = 0.80$) | Crisp Value ($U_{0.80}$) |
|:---|:---:|:---|:---:|:---:|:---:|
| High-Risk Viral Load | $s_{\text{high}}$ | Departure contamination from `F3` farm | $(0.60, 0.70, 0.90)$ | $0.90 - 0.80 \times (0.90 - 0.70)$ | **0.740** |
| Medium-Risk Viral Load | $s_{\text{med}}$ | Departure contamination from `F2` farm | $(0.20, 0.30, 0.45)$ | $0.45 - 0.80 \times (0.45 - 0.30)$ | **0.330** |
| Low-Risk Viral Load | $s_{\text{low}}$ | Departure contamination from `F1` farm | $(0.15, 0.25, 0.40)$ | $0.40 - 0.80 \times (0.40 - 0.25)$ | **0.280** |
| High-Risk Shedding | $g_{\text{high}}$ | Environmental shedding factor (`F3`) | $(0.70, 0.85, 0.95)$ | $0.95 - 0.80 \times (0.95 - 0.85)$ | **0.870** |
| Medium-Risk Shedding | $g_{\text{med}}$ | Environmental shedding factor (`F2`) | $(0.35, 0.48, 0.60)$ | $0.60 - 0.80 \times (0.60 - 0.48)$ | **0.504** |
| Low-Risk Shedding | $g_{\text{low}}$ | Environmental shedding factor (`F1`) | $(0.18, 0.28, 0.40)$ | $0.40 - 0.80 \times (0.40 - 0.28)$ | **0.304** |
| High-Risk Susceptibility | $\text{Sus}_{\text{high}}$ | Vulnerability of receiving `F3` farm | $(0.80, 0.90, 0.98)$ | $0.98 - 0.80 \times (0.98 - 0.90)$ | **0.916** |
| Medium-Risk Susceptibility | $\text{Sus}_{\text{med}}$ | Vulnerability of receiving `F2` farm | $(0.50, 0.62, 0.75)$ | $0.75 - 0.80 \times (0.75 - 0.62)$ | **0.646** |
| Low-Risk Susceptibility | $\text{Sus}_{\text{low}}$ | Vulnerability of receiving `F1` farm | $(0.30, 0.42, 0.55)$ | $0.55 - 0.80 \times (0.55 - 0.42)$ | **0.446** |
| Wash Residual Fraction | $\delta_h$ | Surviving pathogen fraction after C&D wash | $(0.15, 0.25, 0.35)$ | $0.35 - 0.80 \times (0.35 - 0.25)$ | **0.270** |
| Clean Baseline Load | $s_{\text{clean}}$ | Sanitary load departing depot | Crisp baseline | Exact baseline constant | **0.150** |

![Right alpha-cut of each triangular fuzzy number in Table 4.4.](fig_4_3_tfn_alpha_cut.png)

**Figure 4.3.** Conservative right $\alpha$-cut ($\alpha = 0.80$) across all ten triangular fuzzy biosecurity parameters in Table 4.4.

Table 4.5. Operational cost, time, and biosecurity system constants for Fixed-Station `BA-VRP`.

| Parameter Symbol | Operational Description | Benchmark Value | Units / Scope Note |
|:---:|:---|:---:|:---|
| $\bar{y}_w$ | Exogenous active C&D wash-station indicator | **Fixed ($\bar{W} \subset W$)** | No $f_w y_w$ opening cost in `BA-VRP` (`BA-LRP` reserved for Paper 2) |
| $c_{\text{wash}}$ | On-route C&D wash service fee | **30** | Monetary units / wash visit |
| $F_{\text{out}}$ | Outsourced truck trip dispatch fee | **2000** | Monetary units / trip |
| $t_{\text{wash}}, t_{\text{service}}, t_{\text{reload}}$ | Wash stop, farm service, and depot reload buffer | **20, 10, 30** | Minutes |
| $\text{ws\_cap}, w_{\max}$ | Per-station slot cap & max washes per route | **2–4, 2** | Visits / station & washes / route |
| $\lambda$ | Natural exponential pathogen decay rate | **0.005** | $\text{km}^{-1}$ |
| $\kappa_{\text{GIS}}$ | Optional high-density zone corridor uplift factor | **0** / **0.35** | `0` canonical `§5.2–5.9.1`; `0.35` multi-depot 9C `§5.9.2, §5.9.4–5.9.5` |
| $\alpha$ | Default right $\alpha$-cut level (swept over $[0, 1]$ in Ch. 5) | **0.80** | Credibility / upper-cut parameter |

## 4.7 Worked Example: From Input Data to Dispatch Plan

While Section 4.3.3 illustrates local arc-level risk calculation on isolated segments, this section traces one **complete, verified end-to-end execution of exact `A2-Profile`** (`bavrp_profile_engine.cpp` / `bavrp_profile_bin`) on the canonical 12-farm dataset already benchmarked in Section 5.2, linking raw inputs directly to candidate pruning, skyline cover join, the selected dispatch roster, and independent feasibility verification (with raw machine-readable artifacts archived in **Appendix C, Sections C.1–C.3**).

### 4.7.1 Instance Configuration and Scope Alignment with Section 5.2

- **Instance & Run Provenance:** File `experiments/ba_vrp_benchmark/data/ch4_cg_instance.json`, instance ID `ch4_cg_instance` (`Exp 2B` continuous contamination-memory protocol from `run_exp2_clean.py`, Section 5.2), `mode = 1` continuous memory, SVNS scenario `notebook_baseline` at conservative right $\alpha$-cut $\alpha = 0.80$, target operational peak-risk ceiling **$\varepsilon = 25.0$** within full sweep $\varepsilon_{\max} = 120.0$.
- **Single-Depot Homogeneous `§5.2` Reduction (Distinct from `§4.6` Full Multi-Depot Layout):** To establish a clean, exact baseline against `A0` and `A1` in Section 5.2, this `Exp 2B` run adopts the single-depot homogeneous reduction: one central `Depot 0` at planar coordinate `(50, 50)` km, `12` customer farms `1..12` on $[10, 90]^2$ km (`RAW_COORDS` in `independent_validator.py`) stratified into Low `{1, 5, 7, 8, 11}` ($s = 0.280, GS = 0.1504$), Medium `{2, 4, 10}` ($s = 0.330, GS = 0.3484$), and High/red `{3, 6, 9, 12}` ($s = 0.740, GS = 0.79692$), odd-farm single-compartment demand `QF = [0, 15, 0, 15, 0, 15, 0, 15, 0, 15, 0, 15, 0]` (`90` units total), homogeneous truck capacity $Q = 40$, max fleet $|K| = 10$, shift horizon $H = 800\text{ min}$, farm service duration $10\text{ min}$, wash duration $20\text{ min}$, wash fee $c_{\text{wash}} = 30$, clean departure load $s_{\text{clean}} = 0.150$, post-wash residual $\delta_h = 0.250$, and exponential travel decay $\lambda = 0.005\text{ km}^{-1}$. It therefore omits the second depot (`Depot 16`), three-class fleet (`3 t / 4 t / 6 t`), backhaul loads, farm time windows, zone-crossing bounds, and `V_small` road bans of the full Section 4.6 dataset (`Tables 4.1–4.3`), which are activated jointly in Section 5.9.
- **Exogenous Active C&D Wash Stations:** The active C&D station set is fixed exogenously to **$\bar{W} = \{13, 18, 20, 22\} \equiv \{W_1, W_6, W_8, W_{10}\}$** ($\bar{y}_w = 1$ for $w \in \bar{W}$, $\bar{y}_w = 0$ otherwise; per-station daily slot limit $\text{ws\_cap} = 2$, per-route wash cap $w_{\max} = 2$). No wash-station opening decisions enter the model.

### 4.7.2 Candidate Route Tracing and Route Skyline Filtering

Executing exact `A2-Profile` (`Algorithm 4.1`) in single-thread C++17 enumerates `11,317,184` DP labels, closes `6,425,949` raw biosecure depot-returning routes satisfying Eqs. `(4.2)`–`(4.5)` and `z = 0`, and compresses them via within-group `(mask, wcode)` Pareto filtering (`96.42%` pruning) into **`230,093` non-dominated Route Skyline columns** $\mathcal{R}_{\text{sky}}$. **Table 4.6** traces representative candidate routes sharing identical farm bitmasks $(M_r, W_r)$ from this exact run to illustrate why infeasible routes are blocked, suboptimal sequences are pruned, and distinct trade-off routes survive onto the skyline.

Table 4.6. Representative candidate routes illustrating `G3` dirty-depot blocking and $(c_r, \omega_r)$ Route Skyline filtering on the 12-farm `Exp 2B` worked example (`ch4_cg_instance`, `notebook_baseline`).

| Candidate Stop Sequence ($v_0 \to \dots \to v_L$) | Mask $M_r$ (Farms) | Wash $w$ | Load / Time | Cost $c_r$ | Peak $\omega_r$ (Peak Arc) | Skyline Status & Reason |
|:---|:---:|:---:|:---:|---:|---:|:---|
| `0→3→7→0` | `68` (`{F3, F7}`) | `—` | `30 / 150` | `102` | `70.11` (`7→0`) | **Rejected (`G3`)**: `F3` latches $z = 1$; unwashed depot return `7→0` forbidden |
| `0→3→7→13→0` (**`rid 3026`**) | `68` (`{F3, F7}`) | `W1` (`13`) | `30 / 150` | **140** | **15.91** (`13→0`) | **Kept (Skyline)**: unique Pareto winner in `(68, wcode=1)`; selected at $\varepsilon = 25$ |
| `0→7→3→13→0` | `68` (`{F3, F7}`) | `W1` (`13`) | `30 / 150` | `144` | `26.60` (`7→3`) | **Pruned**: dominated by `rid 3026` ($140 < 144$ and $15.91 < 26.60$) |
| `0→3→13→7→0` | `68` (`{F3, F7}`) | `W1` (`13`) | `30 / 150` | `184` | `31.57` (`7→0`) | **Pruned**: washing before `F7` leaves high residual (Thm. 14); dominated by `rid 3026` |
| `0→11→9→18→0` (**`rid 64885`**) | `1280` (`{F9, F11}`) | `W6` (`18`) | `30 / 162` | **152** | **26.98** (`11→9`) | **Kept (Skyline)**: cheapest `(1280, wcode=6)` point; valid for $\varepsilon \ge 27$, excluded at $\varepsilon = 25$ |
| `0→9→11→18→0` (**`rid 64886`**) | `1280` (`{F9, F11}`) | `W6` (`18`) | `30 / 172` | **162** | **13.27** (`18→0`) | **Kept (Skyline)**: visits red `F9` before clean `F11` (`+10` cost cuts $\omega$ by `-50.8%`); selected at $\varepsilon = 25$ |
| `0→9→18→11→0` | `1280` (`{F9, F11}`) | `W6` (`18`) | `30 / 166` | `196` | `30.70` (`11→0`) | **Pruned**: strictly dominated by `rid 64885` ($152 < 196$ and $26.98 < 30.70$) |
| `0→6→22→12→4→8→2→10→5→1→13→0` (**`rid 153205`**) | `2747` (`8` farms) | `W10, W1` | `30 / 364` | **304** | **25.12** (`2→10`) | **Kept (30-pt Skyline)**: achieves `(606, 25.12)` globally (`#19`), just `+0.12` over $\varepsilon = 25.0$ |
| `0→12→22→6→4→8→2→10→5→1→13→0` (**`rid 153189`**) | `2747` (`8` farms) | `W10, W1` | `30 / 370` | **310** | **24.93** (`2→10`) | **Kept (30-pt Skyline)**: swaps `F12` before `F6` (`+6` cost) to push $\omega = 24.93 \le 25.0$; selected at $\varepsilon = 25$ |

### 4.7.3 Symmetry-Broken Cover Join, Dispatch Plan at $\varepsilon = 25$, and Independent Feasibility Scope

Starting from $S_0 = \emptyset$ (`cost = 0, omega = 0`), Stage C of `Algorithm 4.1` joins disjoint skyline columns strictly at the lowest uncovered farm anchor `lsb(S_bar)` so the three selected routes are explored in exactly one canonical order (`0x000 -> 0xabb -> 0xaff -> 0xfff`, avoiding all $3! = 6$ route permutations):

1. **Step 1 (`mask = 0x000`, `anchor = F1`):** Extend by `rid = 153189` (`mask = 0xabb = {F1, F2, F4, F5, F6, F8, F10, F12}`, `wuse = (1, 0, 0, 1)` at `W1, W10`) $\to S_1 = \text{0xabb}$, running `(cost = 310, omega = 24.93, n_routes = 1)`.
2. **Step 2 (`mask = 0xabb`, `anchor = F3`):** Extend by `rid = 3026` (`mask = 0x044 = {F3, F7}`, `wuse = (1, 0, 0, 0)` at `W1`) $\to S_2 = \text{0xaff}$, running `(cost = 450, omega = 24.93, wuse = (2, 0, 0, 1), n_routes = 2)` (`W1` reaches `2/2` slots).
3. **Step 3 (`mask = 0xaff`, `anchor = F9`):** Extend by `rid = 64886` (`mask = 0x500 = {F9, F11}`, `wuse = (0, 1, 0, 0)` at `W6`) $\to S_3 = \text{0xfff} = 4095$ (all `12/12` farms covered), obtaining **`cost = 612, omega = 24.929893, wuse = (2, 1, 0, 1) <= (2, 2, 2, 2)`**.

Across the complete `90`-point exact Pareto frontier (`cost` spanning `[465..1425]`, $\Omega \in [9.37, 72.59]$), filtering by $\varepsilon = 25.0$ selects breakpoint `#21` (`PARETO 612 24.929893 3 153189 3026 64886`), detailed in **Table 4.7**. Notice how tightening from $\varepsilon = 26.0$ (where `rid 153205 + rid 3026 + rid 64886` achieves `(606, 25.12)` and `rid 153205 + rid 3026 + rid 64885` achieves `(596, 26.98)`) adds `+6` cost units solely to swap `F12 -> W10 -> F6` in `Trip 1` so arc `(2 -> 10)` stays below `25.0`.

Table 4.7. Complete exact `A2-Profile` dispatch plan at $\varepsilon = 25.0$ (`ch4_cg_instance`, `Exp 2B`, `notebook_baseline`, `mode = 1`), verified independently by `validate_bavrp_solution`.

| Vehicle / Trip | Route ID & Mask | Exact Stop Sequence (`0 = Depot`; `1..12 = Farms`; `13, 18, 22 = W1, W6, W10`) | Load / Cap | Dur. (min) | Active Washes | Route Cost | Peak Arc Risk $\omega_r$ | Independent Verification |
|:---|:---:|:---|---:|---:|:---:|---:|---:|:---:|
| **Truck 1 / Trip 1** | `rid 153189` (`0xabb`) | `0→12→22→6→4→8→2→10→5→1→13→0` | `30 / 40` | `370` | `2` (`W10, W1`) | `310` | **24.93** (`2→10`) | `PASS` |
| **Truck 2 / Trip 1** | `rid 3026` (`0x044`) | `0→3→7→13→0` | `30 / 40` | `150` | `1` (`W1`) | `140` | `15.91` (`13→0`) | `PASS` |
| **Truck 3 / Trip 1** | `rid 64886` (`0x500`) | `0→9→11→18→0` | `30 / 40` | `172` | `1` (`W6`) | `162` | `13.27` (`18→0`) | `PASS` |
| **Daily Plan Total** | **3 Routes** (`0xfff`) | **12/12 farms exact single cover**; C&D slots: `W1=2, W6=1, W8=0, W10=1` | **`90 / 120`** | `<= 370` | **4 / 8 slots** | **`612`** | **`24.93 <= 25.0`** | **`feasible = True`** |

- **Exact Scope of the Independent Verification (`validate_bavrp_solution`):** Calling the zero-solver-dependency checker `validate_bavrp_solution` (`experiments/ba_vrp_benchmark/independent_validator.py`) confirms `ValidationReport(feasible=True, routing_cost=612, total_cost=612.0, omega=24.929893, violations=[])`: exact `12/12` farm coverage, single-compartment vehicle load `<= 40`, route duration `<= 800 min`, exogenous wash-station membership (`subseteq {13, 18, 20, 22}`), slot capacity `<= 2`, route wash cap `<= 2`, stateful dirty-flag reset (`z = 0` prior to `Depot 0`), and continuous contamination-memory peak risk `24.929893 <= 25.0`. Because this worked example uses the single-depot homogeneous `§5.2` reduction (`Exp 2B`), this check certifies the reduced specification only and **is not extrapolated** to multi-depot dispatch, backhaul compartments (`G4`), time-window waits (`G5`), zone-crossing caps (`G6`), `V_small` road bans (`G7`), or multi-trip reloads (`G8`), nor does a 12-farm example verify large-scale `A2-Beam-VRP` or `Evo-HGS-LNS-9C` performance (evaluated separately across `n = 8..600` in Chapter 5).

### 4.7.4 Operator Mechanics Illustration for `A2-Beam-VRP` and `Evo-HGS-LNS-9C`

Without solving the full instance across Tiers 2–3, two isolated operator calculations on the same routes above illustrate how `Algorithm 4.2` and `Algorithm 4.3` scale when $n > 25$:

1. **One `A2-Beam-VRP` Pricing & 3-SR Cut Dual Step (`Algorithm 4.2`):** Suppose Master LP duals on the reduced-cost check are $(\pi_3, \pi_7, \mu_{13}, \sigma) = (75, 68, -4, -10)$ and one active 3-farm Subset-Row cut covers triple $T = \{F3, F7, F11\}$ with dual $\psi_T = -8 \le 0$. Because route `rid 3026` (`0 -> 3 -> 7 -> 13 -> 0`, $c_r = 140$) visits `2 >= 2` farms in $T$, `price_vrp_beam_64_cpp` subtracts $\psi_T$ upon adding the second farm (`popcount(mask & T) == 1`) inside its exact-mask bucket `(mask=68, node=7)` with zero extra state bits, yielding reduced cost $\bar{c}_r = 140 - (-10) - (75 + 68) - (-4) - (-8) = +19 > 0$ (preventing re-entry; conversely, if $(\pi_3, \pi_7) = (90, 82)$, $\bar{c}_r = -10 < 0$ enters the column pool).
2. **One `Evo-HGS-LNS-9C` Bottleneck `Destroy & Repair` Move (`Algorithm 4.3`):** Selecting `worst_risk` destroy on `Trip 1` (`rid 153189`, bottleneck arc `2 -> 10` at $R_{2,10} = 24.93$) ejects farm `F10` into the unassigned pool `unass = [F10]` while preserving wash `W1` so `z = 0` holds before `Depot 0`; `biosecure_wash` repair (`vehicle_best_insertions`) evaluates inserting `F10` after `W1` or onto `Trip 2` (`0 -> 3 -> 7 -> 13 -> F10 -> 0`) natively in $O(1)$ C++ arc-evaluation without invoking any MILP solver.
