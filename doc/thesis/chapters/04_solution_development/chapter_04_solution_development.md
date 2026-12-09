# Chapter 4 Mathematical Formulation and Multi-Scale Solution Development for Fixed-Station BA-VRP

This chapter develops the complete mathematical formulation and multi-scale solution architecture for the **Fixed-Station Biosecurity-Aware Vehicle Routing Problem (`BA-VRP`)** ($y_w = \bar{y}$). Section 4.1 defines the sequential three-phase Input–Process–Output (I–P–O) pipeline. Section 4.2 establishes sets, parameters, and decision variables. Section 4.3 formalises Stage 1 (SVNS-to-TFN epistemic risk scoring, conservative right $\alpha$-cut justification across Low/Medium/High tiers, and an explicit audit of pre-MIP defuzzification information compression). Section 4.4 presents the canonical fixed-station operational arc-flow specification across nine constraint groups—including controlled red-farm service and mandatory intermediate C&D washing. Section 4.5 derives the path-based Set-Partitioning reformulation with continuous contamination memory $\rho \in [0,1]$, the exact zero-MILP **`A2-Profile`** engine for small-to-medium instances, and the **`A2-Beam-VRP`** column-guided matheuristic for large-scale networks ($n \in \{35, 55\}$). Section 4.6 documents the canonical benchmark dataset tables.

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
- $N_{\text{virt}}$: Virtual node expansion duplicating each active station $w \in \bar{W}$ up to $\text{ws\_cap}$ visit slots so a vehicle or fleet can revisit an active wash station without MTZ subtour-elimination conflict (Lean 4 Theorem 7).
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

### 4.3.1 Epistemic Uncertainty Representation (`NLI → SVNS → TFN`) and Three-Tier Farm Stratification

During active ASF waves, farm infection status is rarely binary certainty: suspect farms awaiting PCR confirmation or neighbouring outbreak buffers carry substantial epistemic indeterminacy. Stage 1 converts $S$ epidemiological evidence sources (veterinary field audits paired with NLP/NLI classifiers across five benchmark scenarios: `notebook_baseline`, `deberta_ft`, `bart_mnli`, `laya`, and `ensemble`) with normalised class probabilities $(p_k^{\text{ent}}, p_k^{\text{neu}}, p_k^{\text{con}}) \in [0,1]^3$ directly into Single-Valued Neutrosophic Sets $(T_k, I_k, F_k) = (p_k^{\text{ent}}, p_k^{\text{neu}}, p_k^{\text{con}})$, aggregates conflicting sources via the disagreement-sensitive max-indeterminacy operator (Lean 4 Theorem 12):

$$(T, I, F) = \left(\frac{1}{S}\sum_{k=1}^{S} T_k,\;\; \max_{k=1,\dots,S} I_k,\;\; \frac{1}{S}\sum_{k=1}^{S} F_k\right) \in [0,1]^3,$$

and projects the aggregated SVNS tuple onto a normalised Triangular Fuzzy Number $\tilde{z} = (z^L, z^M, z^R)$ ($0 \le z^L \le z^M \le z^R \le 1$) anchored on tier modal score $z^M = \operatorname{clip}\!\bigl(\frac{T + (1 - F)}{2}, 0, 1\bigr)$ with half-spread modulated by epistemic indeterminacy $\Delta_I = \eta_I I$ ($z^L = \max(0, z^M - \Delta_I^-)$ and $z^R = \min(1, z^M + \Delta_I^+)$). To preserve veterinary interpretability, farms remain grouped into three operational tiers:
- **Low Risk (`F1` — Clean / Unconfirmed Baseline):** No clinical signs, but non-zero epistemic uncertainty remains ($s_{\text{low}} = (0.15, 0.25, 0.40)$).
- **Medium Risk (`F2` — Buffer / Suspect Zone):** Elevated exposure or unverified neighbouring cases ($s_{\text{med}} = (0.20, 0.30, 0.45)$).
- **High Risk (`F3` — Confirmed / Active "Red" Zone):** High viral shedding ($s_{\text{high}} = (0.60, 0.70, 0.90)$), requiring controlled biosecure delivery rather than uncontrolled exclusion.

### 4.3.2 Theoretical Justification of the Conservative Right $\alpha$-Cut and Choice of $\alpha = 0.80$

Each risk-increasing TFN $\tilde{z} = (z^L, z^M, z^R)$ is reduced to a crisp parameter via the **right (upper) $\alpha$-cut**:

$$U_{\alpha}(\tilde{z}) = z^R - \alpha \cdot (z^R - z^M) = \alpha z^M + (1 - \alpha) z^R, \qquad \alpha \in [0, 1] \tag{4.1}$$

Three domain and mathematical arguments justify Eq. `(4.1)` and the benchmark setting $\alpha = 0.80$:

1. **Asymmetric Catastrophe Loss Justifies the Right Branch ($U_\alpha$ vs. Centroid / Left Branch):** In cost-only fuzzy routing, centroid averaging $\frac{1}{3}(z^L + z^M + z^R)$ balances over- and under-estimation symmetrically. Under ASF biosecurity, errors are **severely asymmetric**: over-estimating contamination adds a modest wash detour ($+30$ cost units), whereas under-estimating right-tail viral load ($z^R$) permits cross-farm transmission and **100% herd culling**. Selecting the **right $\alpha$-cut** guarantees $U_\alpha(\tilde{z}) \ge z^M$ for all $\alpha \in [0, 1]$ and strictly penalises wider right-side epistemic spread $(z^R - z^M)$ (Lean 4 Theorems 9–10). Moreover, applying $U_\alpha$ directly to the *residual fraction* $\delta_h$ (rather than wash efficacy $1 - \delta_h$ without dual inversion) prevents the anti-conservatism sanitation sign-inversion trap (Theorem 11).
2. **Operational Meaning of $\alpha = 0.80$ Within Each Risk Tier (`Low / Medium / High`):** At $\alpha = 1.00$, $U_{1.00}(\tilde{z}) = z^M$ ignores epistemic spread altogether; at $\alpha = 0.00$, $U_{0.00}(\tilde{z}) = z^R$ assumes every farm simultaneously realises its worst theoretical bound, causing excessive infeasibility. Setting $\alpha = 0.80$ selects a **controlled upper-envelope representative** ($80\%$ modal anchor $+ 20\%$ worst-case right tail) *within each tier*—for example, even within the Low-risk tier `F1`, $U_{0.80}(s_{\text{low}}) = 0.280 > 0.250 = z^M$ guards against subclinical unconfirmed shedding while preserving strict tier separation ($0.280 < 0.330 < 0.740$).
3. **Explicit Audit of Pre-MIP Defuzzification vs. In-Solver TFN Propagation:** Reducing $\tilde{z} = (z^L, z^M, z^R)$ to a scalar $U_\alpha(\tilde{z})$ *before* solving the routing model is a deliberate tractability-versus-distributional-detail trade-off. **What is lost:** compressing $\tilde{z}$ prior to routing discards intra-solver propagation of the three-component intervals across multi-hop farm sequences, causing nonlinear TFN product gaps (Lean 4 Theorem 11). While Theorem 19 proves that single-arc monotone upper $\alpha$-cuts reduce isomorphically to a scalar bottleneck bound, path-dependent contamination memory requires an explicit comparison against true in-solver fuzzy routing. Chapter 5 addresses this through three complementary audits: Section 5.6.2 sweeps $\alpha \in [0, 1]$ with ex-post $[\Omega_L, \Omega_M, \Omega_R]$ spread evaluation, Section 5.9.2 applies **Late-Defuzzification** inside `Evo-HGS-LNS-9C` ($n = 100..400$), and Section 5.9.3 benchmarks exact pre-MIP defuzzification (`A2-PreDefuzz`) directly against native in-solver TFN propagation (`A2-Fuzzy-InSolver`, `bavrp_fuzzy_engine.cpp`) across `50,000`-draw eight-regime Monte Carlo stress scenarios.

### 4.3.3 Continuous Path-Dependent Contamination Dynamics vs. Static Pairwise Baseline

Along any route $r = (v_0, v_1, \dots, v_L)$ with $v_0, v_L \in V_{\text{depot}}$, **BA-VRP** models vehicle contamination as a **continuous path-dependent state** $\rho \in [0, 1]$ paired with a binary high-risk dirty flag $z \in \{0, 1\}$:

1. **Depot Departure:** $\rho_0 = s_{\text{clean}} = 0.150$, $z_0 = 0$.
2. **Natural Exponential Decay Along Travel Arc $(u, v)$:**
   $$\rho_{\text{arr}}(u \to v) = \rho_u \cdot e^{-\lambda d_{uv}}, \qquad \lambda = 0.005 \tag{4.2}$$
   *(Under steady regional average truck operating speed $\bar{v}$, distance-indexed attenuation $e^{-\lambda d_{uv}}$ is mathematically isomorphic to transit-time pathogen decay $e^{-\tilde{\lambda} t_{uv}}$ with $\tilde{\lambda} = \lambda \bar{v}$.)*
3. **Arc Biosecurity Exposure Entering Farm $j \in V_{\text{farm}}$ and Depot Return Risk:**
   $$R_{uj}(\rho_u) = 100 \cdot \rho_{\text{arr}}(u \to j) \cdot g_j \cdot \text{Sus}_j, \qquad R_{u,d}(\rho_u) = 100 \cdot \rho_{\text{arr}}(u \to d) \tag{4.3}$$
   *(In the continuous memory model `(4.3)`, upstream viral load is already carried by $\rho_{\text{arr}}(u \to j)$, so the destination transmission multiplier uses receiving-farm factors $g_j \cdot \text{Sus}_j$—matching `GS_vec[j]` in `independent_validator.py`—whereas the memoryless static ablation below pairs departing-farm shedding $s_i g_i$ with receiving susceptibility $\text{Sus}_j$.)*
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

- **Worked Arc Comparison ($\alpha = 0.80$, Static Ablation vs. Continuous Memory):** Direct transition Farm 6 (`F3`) $\to$ Farm 2 (`F2`, $45\text{ km}$) yields $R_{6,2}^{\text{stat}} = 34 \le 50$; direct unwashed return Farm 6 $\to$ Depot 0 ($25\text{ km}$) triggers the depot barrier $R_{6,0}^{\text{stat}} = 85 > 50$ (**infeasible**); inserting active Wash Station $W_1$ (Node 13) yields Farm 6 $\to W_1$ ($R_{6,13}^{\text{stat}} = 16$ in the static ablation matrix, whereas $R_{6,13}(\rho) = 0$ in the continuous contamination-memory model Eq. `(4.5)`) followed by $W_1 \to$ Depot 0 ($R_{13,0}^{\text{stat}} = 4$), restoring biosecure feasibility.

![Worked arcs and crisp risk indices in the numerical examples.](fig_4_1_worked_arcs.png)

**Figure 4.1.** Worked arcs and crisp risk indices illustrating mandatory intermediate C&D washing before depot return.

---

## 4.4 Canonical Fixed-Station Operational Specification (`9` Constraint Groups)

To verify that every logistics and veterinary rule is stated unambiguously, the operational **Fixed-Station BA-VRP** is specified across two objectives and nine constraint groups over exogenous active stations $\bar{y}_w \in \{0, 1\}$:

$$
\begin{aligned}
\min \quad Z_{\text{cost}}(x) &= \sum_{m \in M_{\text{veh}}} \sum_{(i,j) \in E} c_{ij} x_{ij}^m
+ \sum_{m \in M_{\text{veh}}} \sum_{i \in N_{\text{virt}}} \sum_{w \in \bar{W}} c_{\text{wash}} x_{iw}^m \\
&\quad + \sum_{m \in M_{\text{veh}}:\,\text{out}(m)=1} F_{\text{out}} \sum_{j \in N_{\text{virt}}} x_{\text{start}(m), j}^m
\end{aligned} \tag{4.6}
$$

$$\min \quad \Omega(x) = \max_{m \in M_{\text{veh}},\, (i,j) \in E:\, x_{ij}^m = 1} R_{ij}(\rho_i^m) \tag{4.7}$$

subject to:

1. **Group 1 — Fixed Active C&D Station Access & Slot Capacity ($\bar{y}_w$ Exogenous):** Vehicles may only visit pre-activated wash stations ($\bar{y}_w = 1$), and total daily visits at each active station $w \in \bar{W}$ cannot exceed $\text{ws\_cap}$:
   $$\sum_{m \in M_{\text{veh}}} \sum_{i \in N_{\text{virt}}} x_{iw}^m \le \text{ws\_cap} \cdot \bar{y}_w \qquad \forall w \in W \tag{4.8}$$
2. **Group 2 — Peak Arc Biosecurity Risk Ceiling ($\Omega \le \varepsilon$) & Controlled Red-Farm Service:** High-risk ("red") farms $V_{\text{high}}$ are not instantaneously depopulated across an entire province and still require feed delivery, but every inbound and outbound leg must obey the risk cap $\varepsilon$:
   $$
   \begin{aligned}
   R_{ij}(\rho_i^m) \cdot x_{ij}^m &\le \varepsilon \le \Omega_{\max}, \qquad \Omega \ge R_{ij}(\rho_i^m) \cdot x_{ij}^m \\
   &\forall (i,j) \in E,\; m \in M_{\text{veh}}
   \end{aligned} \tag{4.9}
   $$
   *(In arc-flow MILP form, the bilinear indicator product is linearised via $R_{ij}(\rho_i^m) - \Omega_{\max}(1 - x_{ij}^m) \le \Omega$, whereas the path-based Set-Partitioning reformulation in Section 4.5 eliminates bilinear risk products completely by pricing exact route peaks $\omega_r$ inside ESPPRC.)*
3. **Group 3 — Mandatory Intermediate C&D Wash & Dirty-Depot Protection:** Visiting any red farm $i \in V_{\text{high}}$ sets $z_i^m = 1$; direct unwashed return to any depot $d \in V_{\text{depot}}$ while $z_u^m = 1$ is strictly forbidden ($x_{ud}^m = 0$ if $z_u^m = 1$, and in particular $x_{id}^m = 0\ \forall i \in V_{\text{high}}, d \in V_{\text{depot}}$), forcing the truck through an active wash station $w \in \bar{W}$ ($z_w^m \leftarrow 0$, $\rho_w^m = \delta_w \rho_{\text{arr}}$) before returning to a mill or entering a sensitive farm whose susceptibility would breach $\varepsilon$.
4. **Group 4 — Multi-Compartment, Backhaul & Total Vehicle Payload Capacities:** Using tight compartment-specific bounds $Q_m^c$ (matching Lean 4 Theorem 25) and tracking cumulative running load with backhaul pickup $q_j^{\text{backhaul}}$:
   $$
   \begin{aligned}
   q_i^c \le u_{i,m}^c &\le Q_m^c \quad (c \in \{\text{piglet}, \text{adult}\}), \qquad 0 \le u_{i,m}^{\text{tot}} \le Q_m^{\text{total}}, \\
   u_{j,m}^c &\ge u_{i,m}^c + q_j^c - Q_m^c(1 - x_{ij}^m), \\
   u_{j,m}^{\text{tot}} &\ge u_{i,m}^{\text{tot}} + q_j^{\text{backhaul}} - (q_j^{\text{piglet}} + q_j^{\text{adult}}) - Q_m^{\text{total}}(1 - x_{ij}^m)
   \end{aligned} \tag{4.10}
   $$
5. **Group 5 — Service Time Windows, Wash Duration, and Shift Horizon:** Using tight per-arc Big-$M$ constants $M_{ij} = \max(0, b_i + \tau_i + t_{ij} - a_j)$:
   $$t_j^m \ge t_i^m + \tau_i + t_{ij} - M_{ij}(1 - x_{ij}^m), \qquad a_i \le t_i^m \le b_i, \qquad t_{\text{end}(m)}^m \le H \tag{4.11}$$
   where stop duration $\tau_i = t_{\text{service}}$ at farms and $\tau_w = t_{\text{wash}} = 20\text{ min}$ at active C&D stations.
6. **Group 6 — Biosecurity Zone-Crossing Limit:** $\sum_{(i,j):\,\text{zone}(i) \ne \text{zone}(j)} x_{ij}^m \le C_{\max}^{\text{cross}}$ ($\forall m \in M_{\text{veh}}$).
7. **Group 7 — Farm Road-Access & Truck-Class Compatibility:** $x_{ij}^m = 0$ for all $j \in V_{\text{small}}$ whenever $\text{type}(m) \notin \text{AllowedTypes}(j)$.
8. **Group 8 — Fleet Size Limit ($|K|$), Inter-Trip Reload Buffer & Symmetry Breaking:** Active routes cannot exceed available fleet trips, and consecutive trips of physical truck $k \in K$ satisfy $t_{\text{start}}^{k,t+1} \ge t_{\text{end}}^{k,t} + t_{\text{reload}}$ ($t_{\text{reload}} = 30\text{ min}$). To suppress duplicate-vehicle and trip-slot permutations in the 3-index arc-flow MILP, symmetry-breaking constraints order vehicle activation within each identical truck class ($\sum_j x_{\text{start}(k),j}^{k,1} \ge \sum_j x_{\text{start}(k+1),j}^{k+1,1}$) and enforce sequential trip usage ($\sum_j x_{\text{start}(k),j}^{k,t} \ge \sum_j x_{\text{start}(k),j}^{k,t+1}$).
9. **Group 9 — Exact Farm Demand Coverage & Flow Conservation:**
   $$
   \begin{aligned}
   \sum_{m \in M_{\text{veh}}} \sum_{j \in N_{\text{virt}}} x_{ij}^m &= 1 \quad \forall i \in V_{\text{farm}}, \\
   \sum_{i \in N_{\text{virt}}} x_{ij}^m &= \sum_{l \in N_{\text{virt}}} x_{jl}^m \quad \forall j \in N_{\text{virt}},\, m \in M_{\text{veh}}
   \end{aligned} \tag{4.12}
   $$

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

where $a_{ir} \in \{0,1\}$ indicates whether route $r$ serves farm $i$, $w_{hr} \in \{0,1,2\}$ counts wash visits of route $r$ at active station $h \in \bar{W}$, $c_r$ is the exact route cost, and $\omega_r = \max_{(u,v) \in r} R_{uv}(\rho_u)$ is its exact peak arc biosecurity risk.

### 4.5.2 Exact Zero-MILP Solver for Small-to-Medium Instances (`A2-Profile`)

For $n \le 16$ farms (tested up to $n = 20$; `bavrp_profile_engine.cpp`, `bavrp_profile_gen.cpp`), **`A2-Profile`** computes **100% of the exact non-dominated Pareto frontier** in one pass with **`0` MILP calls**:

1. **One-Pass Contamination-Memory ESPPRC & Route Skyline Pruning (Lean 4 Theorem 18):** Labels $L = (\text{node}, M, W, \text{load}, t_{\text{eff}}, \rho, \omega, z, c)$ are extended with exact load-based completion-slack time clamping ($t_{\text{eff}} = 0$ whenever remaining horizon guarantees completion). Completed depot-returning routes ($z = 0$) sharing identical $(M_r, W_r)$ retain only their strict $(c_r, \omega_r)$ Pareto skyline $\mathcal{R}_{\text{sky}}$, which is provably sufficient for *every* risk ceiling $\varepsilon \ge 0$.
2. **Symmetry-Broken Bitmask Pareto-Profile Cover Join (Theorem 18 & Canonical `lsb` Ordering):** Layering subsets $S \subseteq \{1, \dots, n\}$ by cardinality $|S|$ and anchoring transitions on the lowest-index uncovered farm $\text{lsb}(\bar{S})$ eliminates all $k!$ route-permutation duplicates over the exact sufficient route skyline $\mathcal{R}_{\text{sky}}$ (Theorem 18). At $S_{\text{full}} = 2^n - 1$, strict dominance filtering returns every exact Pareto-optimal dispatch plan $(Z_{\text{cost}}^*, \Omega^*)$ simultaneously without $\theta$-perturbation weights or iterative MILP restarts (whereas Theorem 26 proves strict Pareto optimality of two-stage lexicographic $\varepsilon$-constraint baselines and Theorem 27 certifies strict cost–risk conflict under positive C&D wash costs).

### 4.5.3 Column-Guided Beam Matheuristics for Medium-Large Instances (`A2-Beam-VRP` & `A2-Beam-FullSpec`, $n \in \{35, 55, 100\}$)

When $n \ge 20$ exceeds the $O(2^n)$ bitmask cover-join memory/time envelope, **`A2-Beam-VRP`** (`bavrp_vrp_beam_price.cpp`, 64-bit mask $n \le 62$) and **`A2-Beam-FullSpec`** (`bavrp_fullspec_beam_price.cpp`, 128-bit mask $n \le 126$ enforcing all nine groups `(G1)–(G9)` on Full SINTEF Solomon $n = 100$) scale the same Set-Partitioning formulation `(4.13)`–`(4.14)`:

1. **Stage 1 — Multi-Start Biosecure Split Column Harvesting:** Generates diverse Nearest-Neighbour + 2-Opt + biosecurity-sorted giant tours and splits them over active stations $\bar{W}$ to seed a feasible monotone column pool across $\varepsilon$.
2. **Stage 2 — Beam ESPPRC Pricing & Zero-State-Overhead 3-Farm Subset-Row Cuts:** Solves the LP relaxation of `(4.14)`, extracts duals $(\pi_i, \mu_h, \sigma)$, separates violated 3-farm Subset-Row inequalities $\sum_{r: |M_r \cap T| \ge 2} x_r \le 1$ on fractional columns, and prices negative-reduced-cost routes via beam ESPPRC. Crucially, unlike classical subset-inclusion dominance in Jepsen et al. (2008)—which requires adding one binary parity resource bit per separated Subset-Row triple $T$—label dominance in both C++17 beam pricers compares only labels sharing an **identical visited-farm bitmask** (`BucketKey{mask, node, nw}`), guaranteeing identical subset intersection counts $|M_r \cap T|$ within every bucket and exact reduced-cost validity at **zero dominance state expansion**.
3. **Stage 3 — Reduced-Cost Filtered Pure 0–1 Set-Partitioning Cover IP:** Solves `(4.13)`–`(4.14)` with lexicographic tie-breaker $c_r + 10^{-5}\omega_r$ over the top reduced-cost columns (paired with exact 30-min multi-trip reload packing in `A2-Beam-FullSpec`), jumping adaptively $\varepsilon \leftarrow \min(\varepsilon_{\text{next}}, \Omega^* - \delta)$.

### 4.5.4 Zero-MILP Evolutionary Hybrid Genetic Search for Ultra-Large Multi-Depot Networks (`Evo-HGS-LNS-9C`, $n \in \{100..400\}$)

Under strict equal wall-clock time budgets beyond $n = 100$, repeated Set-Partitioning LP/MILP cover solves consume over $90\%$ of available runtime and restrict Pareto density (observed directly on Solomon $n = 35, 55$ equal-budget controls in Section 5.5.2). For ultra-large multi-depot nine-constraint networks ($n \in \{100, 200, 300, 400\}$), **`Evo-HGS-LNS-9C`** eliminates MILP cover calls entirely (`0` MILPs) by coupling Giant-Tour Order-Crossover / Biased-Fitness Hybrid Genetic Search with biosecurity-aware Destroy-and-Repair Large Neighborhood Search (`hgs_lns_9c.py` backed by the compiled C++17 evaluator `vrp9c_fast_core.cpp`), operating directly under **Late-Defuzzification** across all nine operational groups `(G1)–(G9)`.

---

## 4.6 Canonical Benchmark Dataset Tables

Tables 4.1–4.5 document the canonical 12-farm provincial benchmark parameters (`ch4_cg_instance.json` on a **calibrated synthetic provincial grid**) used alongside the expanded $M = 55$ (`n = 12, 16, 20`), Solomon (`n = 35, 55, 100`), and multi-depot `TestLarge30` (`n = 100..400`) suites in Chapter 5. For head-to-head solver benchmarking in Chapter 5 (`Exp 2` and `Track 1A/1B`), the canonical instance uses the single-mill reduction ($|D| = 1$, capacity $Q = 40$ or $Q = 100$ on `ba_n12_s01`), while multi-depot coordination and heterogeneous fleet capacities (`3 t / 4 t / 6 t`) are evaluated directly in `Exp 4`, Section 5.6, `Section 5.9`, and independent validators.

Table 4.1. Physical network node layout, biosecurity risk tiers, and rural road-access rules.

| Node ID ($p$) | Node Name / Entity | Spatial GIS Coordinates $(X, Y)$ | Node Category | Risk Tier | Regional Zone | Accessibility Restriction |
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
| Medium-Risk Shedding | $g_{\text{med}}$ | Environmental shedding factor (`F2`) | $(0.35, 0.48, 0.60)$ | $0.60 - 0.80 \times (0.60 - 0.48)$ | **0.520** |
| Low-Risk Shedding | $g_{\text{low}}$ | Environmental shedding factor (`F1`) | $(0.18, 0.28, 0.40)$ | $0.40 - 0.80 \times (0.40 - 0.28)$ | **0.320** |
| High-Risk Susceptibility | $\text{Sus}_{\text{high}}$ | Vulnerability of receiving `F3` farm | $(0.80, 0.90, 0.98)$ | $0.98 - 0.80 \times (0.98 - 0.90)$ | **0.916** |
| Medium-Risk Susceptibility | $\text{Sus}_{\text{med}}$ | Vulnerability of receiving `F2` farm | $(0.50, 0.62, 0.75)$ | $0.75 - 0.80 \times (0.75 - 0.62)$ | **0.670** |
| Low-Risk Susceptibility | $\text{Sus}_{\text{low}}$ | Vulnerability of receiving `F1` farm | $(0.30, 0.42, 0.55)$ | $0.55 - 0.80 \times (0.55 - 0.42)$ | **0.470** |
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
| $\alpha$ | Default right $\alpha$-cut level (swept over $[0, 1]$ in Ch. 5) | **0.80** | Credibility / upper-cut parameter |
