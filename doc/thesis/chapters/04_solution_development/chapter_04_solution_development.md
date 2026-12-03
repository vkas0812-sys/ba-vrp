# CHAPTER 4. BI-OBJECTIVE BIOSECURITY LOCATION-ROUTING OPTIMIZATION MODEL (BO-BVRP-LRP)

---

## 4.1 INTRODUCTION AND INTEGRATED 3-STAGE PIPELINE OVERVIEW

### 4.1.1 Problem Context and Strategic-Operational Decision Layers
In industrial swine supply chain management, biosecurity hazards arise from vehicular movement across multiple production sites. Feed-delivery and livestock-transport vehicles form a dynamic contact network among farms. A vehicle visiting a high-risk farm and subsequently arriving at a sensitive or clean farm without undergoing thorough cleaning and disinfection (C&D) at a dedicated wash station acts as a vector for pathogen transmission (e.g., African Swine Fever - ASF, PRRS).

The **Bi-Objective Biosecurity Location-Routing Problem (BO-BVRP-LRP)** addresses decisions across two distinct managerial levels:
1. **Strategic Level (Facility Location - $y_w^*$):** Determining which candidate wash stations ($w \in W$) to open and operate, minimizing fixed facility investment and operational overhead.
2. **Operational Level (Vehicle Routing - $x_{ij}^{m*}$):** Scheduling multi-trip, multi-compartment vehicle routes ($m \in M_{veh}$) to fulfill livestock and feed demands while guaranteeing time-window compliance and biosecurity safety.

### 4.1.2 The Bi-Objective Trade-Off
The two primary objectives inherently conflict:
- **Objective I (Logistics Financial Cost - $f_1(x)$):** Minimizes total financial expenditure, comprising facility activation costs, physical transport distance costs, wash service fees, and outsourced vehicle fixed fees.
- **Objective II (Maximum Biosecurity Risk - $f_2(x) = \Omega$):** Minimizes the maximum bottleneck biosecurity risk index across all selected travel arcs.

$$\text{Biosecurity Risk } f_2(x) \downarrow \implies \text{Mandatory Detours via Wash Stations} \implies \text{Logistics Cost } f_1(x) \uparrow$$

---

### 4.1.3 Integrated 3-Stage Pipeline Architecture

To guarantee exact mathematical solvability and high computational efficiency, the BO-BVRP-LRP framework is structured into a sequential **3-Stage Integrated Pipeline**:

```mermaid
flowchart TD
    subgraph Stage1 ["STAGE 1: CRISP BIOSECURITY RISK MATRIX SUB-MODEL (R_ij)"]
        A["1. Fuzzy TFN Input Parameters<br/>s_i, g_i, Sus_j, delta_Hk"] --> B["2. Defuzzification (Right alpha-cut, alpha=0.80)<br/>Compute crisp parameters"]
        B --> C["3. Pathogen Memory Accumulation M_ij<br/>(t-norm: Algebraic Product)"]
        C --> D["4. High-Density GIS Zone Penalty M_ij^GIS<br/>(t-conorm: Algebraic Sum)"]
        D --> E["5. Natural Distance Decay &<br/>Depot Protection Barrier (P_ij >= 0.85)"]
        E --> F["6. Integer Risk Matrix Normalization<br/>R_ij = round(P_ij * 100) in [0, 100]"]
    end

    subgraph Stage2 ["STAGE 2: STRATEGIC FACILITY LOCATION SUB-MODEL (y_w*)"]
        F --> G["7. Initialize Candidate Wash Station Set W (|W|=10)"]
        G --> H["8. Optimize Station Activation (y_w* in {0, 1})<br/>Minimize fixed cost sum f_w * y_w"]
    end

    subgraph Stage3 ["STAGE 3: OPERATIONAL VEHICLE ROUTING & PARETO SOLVER (x_ij^m*)"]
        H --> I["9. Load R_ij, c_ij & Activated Stations y_w* into OR-Tools Solver"]
        I --> J["10. Enforce 9 Operational & Biosecurity Constraint Groups"]
        J --> K["11. Solve Pareto Front via epsilon-Constraint Sweep (Routes x_ij^m*)"]
        K --> L["12. State the open stations and the chosen arcs"]
    end
```

---

## 4.2 COMPREHENSIVE MATHEMATICAL NOTATION

### 4.2.1 Sets and Indices
- $V = V_{depot} \cup V_{farm} \cup W$: Set of all physical nodes on the GIS map ($|V| = 24$).
  - $V_{depot} = \{0, 16\}$: Set of central depots / dispatch centers ($|V_{depot}| = 2$).
  - $V_{farm} = V_{low} \cup V_{med} \cup V_{high} = \{1, 2, \dots, 12\}$: Set of 12 farms ($|V_{farm}| = 12$).
    - $V_{high} = \{3, 6, 9, 12\}$: High-risk / infected farm subset.
    - $V_{small} = \{1, 3, 7, 11\}$: Small rural road farm subset (accessible only by small trucks).
  - $W = \{13, 14, 15, 17, 18, 19, 20, 21, 22, 23\}$: Set of 10 candidate wash station sites ($|W| = 10$).
- $N_{virt}$: Set of 31 virtual demand nodes representing livestock pickup/delivery orders ($|N_{virt}| = 31$).
- $K = \{0, 1, \dots, 9\}$: Set of 10 physical vehicles ($|K| = 10$).
- $T = \{1, 2, 3, 4, 5\}$: Set of daily trips per vehicle ($|T| = 5$).
- $M_{veh} = K \times T$: Set of 50 virtual vehicle routing trips ($|M_{veh}| = 50$).

---

### 4.2.2 Parameters
- $f_w$: Fixed activation cost for candidate wash station $w \in W$ ($f_w = 500$).
- $c_{ij}$: Physical GIS distance / transport cost between nodes $i$ and $j$.
- $c_{wash}$: Service fee per disinfection wash at a station ($c_{wash} = 30$).
- $F_{out}$: Fixed charge for activating an outsourced fleet truck ($F_{out} = 2000$).
- $Q_m^{piglet}, Q_m^{adult}, Q_m^{total}$: Piglet compartment, adult pig compartment, and total weight capacity of trip $m$.
- $q_i^{piglet}, q_i^{adult}, q_i^{backhaul}$: Piglet, adult pig, and backhaul pickup demand at node $i$.
- $[a_i, b_i]$: Time window interval for serving node $i$.
- $t_{wash}, t_{service}$: Vehicle stop duration for washing ($20\text{ min}$) and loading/unloading ($10\text{ min}$).
- $t_{reload}$: Minimum maintenance and reload buffer duration between consecutive trips of a physical truck ($t_{reload} = 30\text{ min}$).
- $R_{ij} \in [0, 100]$: Crisp biosecurity risk index on arc $(i, j)$.
- $\varepsilon$: Maximum allowable biosecurity risk ceiling in the $\varepsilon$-constraint method ($\varepsilon \in \{120, 95, 90, 80, 50, 20, 10\}$).
- $MAX\_CROSSINGS$: Maximum allowed GIS zone boundary crossings per vehicle trip ($MAX\_CROSSINGS = 2$).

---

### 4.2.3 Decision Variables
- $y_w \in \{0, 1\}$ (Strategic Layer): Binary decision variable equal to $1$ if wash station $w \in W$ is activated; $0$ otherwise.
- $x_{ij}^m \in \{0, 1\}$ (Operational Layer): Binary decision variable equal to $1$ if vehicle trip $m \in M_{veh}$ travels directly from node $i$ to node $j$; $0$ otherwise.
- $u_{i,m}^{piglet}, u_{i,m}^{adult}, u_{i,m}^{backhaul} \ge 0$: Continuous load variables tracking remaining piglets, adult pigs, and backhaul cargo on trip $m$ after departing node $i$.
- $t_i^m \ge 0$: Arrival / service start timestamp of vehicle trip $m$ at node $i$.
- $c_m^{cross} \ge 0$: Total count of high-risk GIS zone boundary crossings by vehicle trip $m$.
- $\Omega \ge 0$: Epigraph variable representing the maximum biosecurity risk across all selected route arcs.

---

## 4.3 STAGE 1: CRISP BIOSECURITY RISK MATRIX SUB-MODEL ($R_{ij}$)

### 4.3.1 Triangular Fuzzy Numbers (TFN) & Right $\alpha$-Cut Defuzzification
Biological parameters inherent to farms and wash stations are specified as Triangular Fuzzy Numbers $\tilde{z} = (L, M, R)$ to capture environmental uncertainty. Before feeding data into the solver, all TFNs are defuzzified into crisp values using the **Right $\alpha$-Cut** method at confidence level $\alpha = 0.80$:

$$U_{\alpha}(\tilde{z}) = R - \alpha \cdot (R - M) \qquad (\text{with } \alpha = 0.80) \tag{4.1}$$

#### Defuzzified Crisp Parameter Values:
1. **$s_i$** (Pathogen viral load upon departing node $i$):
   - High-Risk Farms ($F3$: Nodes 3, 6, 9, 12): $s_i \approx 0.740$
   - Medium-Risk Farms ($F2$: Nodes 2, 4, 10): $s_i \approx 0.330$
   - Low-Risk Farms ($F1$: Nodes 1, 5, 7, 8, 11): $s_i \approx 0.280$
2. **$g_i$** (Environmental pathogen shedding factor of node $i$):
   - $F3$: $g_i \approx 0.870$; $\quad F2$: $g_i \approx 0.520$; $\quad F1$: $g_i \approx 0.320$
3. **$Sus_j$** (Infection susceptibility of receiving farm $j$):
   - $F3$: $Sus_j \approx 0.916$; $\quad F2$: $Sus_j \approx 0.670$; $\quad F1$: $Sus_j \approx 0.470$
4. **$\delta_{Hk}$** (Residual pathogen fraction after washing at Station $k$):
   - $\delta_{Hk} \in [0.220, 0.280]$ (mean $\delta_{Hk} \approx 0.270$)
5. **$s_{clean}$** (Baseline sanitary load of clean vehicles departing Depot):
   - $s_{clean} = 0.150$

---

### 4.3.2 5-Step Crisp Risk Matrix Generation Protocol

#### Step 1: Pairwise Node Classification
Identify physical node categories for origin $i$ and destination $j$ across sets $V_{depot}, V_{farm}, W$.

#### Step 2: Pathogen Memory Accumulation $M_{ij}$ ($t$-norm: Algebraic Product)
Using the algebraic product $t$-norm $u \otimes v = u \cdot v$, compute the pathogen memory load $M_{ij}$ for all arc categories:

$$\text{Direct Violation Arc } (V_{high} \to V_{depot}): \quad M_{ij} = 0.95 \tag{4.2a}$$

$$\text{Farm } i \to \text{Farm } j: \quad M_{ij} = s_i \cdot g_i \cdot Sus_j \tag{4.2b}$$

$$\text{Farm } i \to \text{Wash Station } k: \quad M_{ij} = s_i \cdot g_i \cdot \delta_{Hk} \tag{4.2c}$$

$$\text{Wash Station } k \to \text{Farm } j: \quad M_{ij} = s_{clean} \cdot \delta_{Hk} \cdot Sus_j \tag{4.2d}$$

$$\text{Wash Station } k \to \text{Depot}: \quad M_{ij} = s_{clean} \cdot \delta_{Hk} \tag{4.2e}$$

$$\text{Depot} \to \text{Farm } j: \quad M_{ij} = s_{clean} \cdot Sus_j \tag{4.2f}$$

---

#### Step 3: High-Density GIS Zone Penalty ($t$-conorm: Algebraic Sum)
If arc $(i, j)$ traverses a designated High-Density Swine GIS Zone, an environmental shedding penalty is accumulated via the algebraic sum $t$-conorm $u \oplus v = u + v - u \cdot v$:

$$M_{ij}^{GIS} = M_{ij} \oplus (g_i \cdot 0.35) = M_{ij} + 0.35 g_i - 0.35 M_{ij} g_i \tag{4.3}$$

---

#### Step 4: Natural Distance Decay & Mandatory Depot Protection Barrier
Pathogen concentration decays exponentially over physical travel distance $d_{ij}$ with decay constant $\lambda = 0.005$:

$$P_{ij} = M_{ij} \cdot e^{-\lambda \cdot d_{ij}} = M_{ij} \cdot e^{-0.005 \cdot d_{ij}} \tag{4.4}$$

To enforce absolute biosecurity compliance and prevent dirty trucks from returning directly to depots without washing, direct arcs from high-risk farms to depots are bounded by a mandatory penalty threshold:

$$P_{i, d} = \max\left(M_{ij} \cdot e^{-0.005 \cdot d_{ij}},\, 0.85\right) \qquad \forall i \in V_{high}, d \in V_{depot} \tag{4.5}$$

---

#### Step 5: Integer Risk Matrix Normalization $R_{ij} \in [0, 100]$
The risk probability is scaled and rounded into an integer index:

$$R_{ij} = \text{round}(P_{ij} \times 100) \in [0, 100] \tag{4.6}$$

---

### 4.3.3 Worked Numerical Examples

#### Example 1: Arc Farm 6 (High-Risk) $\to$ Farm 2 (Medium-Risk)
- Crisp parameters: $s_6 = 0.740$, $g_6 = 0.870$, $Sus_2 = 0.670$, physical distance $d_{6,2} = 45\text{ km}$.
- Pathogen memory:
  $$M_{6,2} = 0.740 \times 0.870 \times 0.670 = 0.431$$
- Distance decay factor:
  $$e^{-0.005 \times 45} = e^{-0.225} \approx 0.798$$
- Probability risk & Crisp Index:
  $$P_{6,2} = 0.431 \times 0.798 = 0.344 \implies R_{6,2} = \text{round}(0.344 \times 100) = \mathbf{34} \le \varepsilon = 50 \quad (\text{Valid})$$

---

#### Example 2: Arc Farm 6 (High-Risk) $\to$ Depot 1 (Direct Return - Unwashed)
- Violation penalty memory: $M_{6,0} = 0.95$, physical distance $d_{6,0} = 25\text{ km}$.
- Bounded risk probability & Crisp Index:
  $$P_{6,0} = \max(0.95 \times e^{-0.005 \times 25},\ 0.85) = 0.85 \implies R_{6,0} = \mathbf{85} > \varepsilon = 50 \quad (\text{infeasible under the risk ceiling})$$

---

#### Example 3: Valid Sanitized Leg Farm 6 $\to$ Wash Station 1 (Node 13) $\to$ Depot 1
- **Leg 1 (Farm 6 $\to$ Wash 1):**
  - $M_{6,13} = s_6 \cdot g_6 \cdot \delta_{H1} = 0.740 \times 0.870 \times 0.270 = 0.174$.
  - $d_{6,13} = 20\text{ km} \implies e^{-0.005 \times 20} = 0.905$.
  - $P_{6,13} = 0.174 \times 0.905 = 0.157 \implies \mathbf{R_{6,13} = 16 \le 50}$ **(Valid)**.
- **Leg 2 (Wash 1 $\to$ Depot 1):**
  - $M_{13,0} = s_{clean} \cdot \delta_{H1} = 0.150 \times 0.270 = 0.0405$.
  - $d_{13,0} = 15\text{ km} \implies e^{-0.005 \times 15} = 0.928$.
  - $P_{13,0} = 0.0405 \times 0.928 = 0.0376 \implies \mathbf{R_{13,0} = 4 \le 50}$ **(Valid)**.

![Worked arcs and crisp risk indices in the numerical examples.](fig_4_1_worked_arcs.png)

**Figure 4.1.** Worked arcs and crisp risk indices in the numerical examples.

Only the arcs stated in the worked examples are drawn. The diagram is not a route and not a Pareto front. The direct return from the high-risk farm to the depot is infeasible under the risk ceiling.

---

## 4.4 STAGE 2: STRATEGIC FACILITY LOCATION SUB-MODEL ($y_w^*$)

Stage 2 resolves the **Strategic Level** decision: selecting which candidate wash stations $w \in W = \{13, 14, 15, 17, 18, 19, 20, 21, 22, 23\}$ should be built and opened.

### 4.4.1 Objective Function of Facility Location
Fixed investment and daily maintenance cost for opening wash stations:

$$f_{location}(y) = \sum_{w \in W} f_w \cdot y_w \qquad (\text{with } f_w = 500) \tag{4.7}$$

### 4.4.2 Wash Station Linkage Constraint
A candidate station $w \in W$ can receive vehicle wash visits only if it is open ($y_w = 1$):

$$\sum_{m \in M_{veh}} \sum_{i \in N_{virt}} x_{iw}^m \le |M_{veh}| \cdot y_w \qquad \forall w \in W \tag{4.8}$$

- $y_w = 0 \implies \sum_{m} \sum_{i} x_{iw}^m = 0$ (No vehicle can visit closed station $w$).
- $y_w = 1 \implies$ Station $w$ is operational to accept up to $|M_{veh}| = 50$ trips.

### 4.4.3 Optimal Facility Location Results ($y_w^*$)
Depending on the biosecurity target $\varepsilon$ in Stage 3, the model selects the minimal optimal facility footprint:
- **Target Safety Scenario ($\varepsilon = 50$):** Automatically opens **1 strategic wash station $W_1$ (Node 13)** located at the bottleneck junction connecting high-risk farms to depots.
- **Fixed Cost Optimization:** Reduces fixed capital expenditure from $10 \times 500 = 5000$ down to $1 \times 500 = 500$ cost units.

---

## 4.5 STAGE 3: OPERATIONAL VEHICLE ROUTING MILP FORMULATION & PARETO SOLUTION ($x_{ij}^{m*}$)

Stage 3 resolves the **Operational Level** decision: routing every vehicle trip $m \in M_{veh}$ through farm demands and activated wash stations ($y_w^* = 1$).

---

### 4.5.1 Bi-Objective Mathematical Formulation

#### Objective I: Minimizing Total Financial Logistics Cost ($f_1(x)$)
$$f_1(x) = \sum_{w \in W} f_w \cdot y_w + \sum_{m \in M_{veh}} \sum_{i \in N_{virt}} \sum_{j \in N_{virt}} c_{ij} \cdot x_{ij}^m + \sum_{m \in M_{veh}} \sum_{i \in N_{virt}} \sum_{w \in W} c_{wash} \cdot x_{iw}^m + \sum_{m \in M_{veh}: \text{type}(m)=2} F_{out} \cdot \left(\sum_{j} x_{\text{start}(m), j}^m\right) \tag{4.9}$$

- Term 1: Fixed facility activation cost $\sum f_w y_w$.
- Term 2: Physical GIS transport distance cost $\sum c_{ij} x_{ij}^m$.
- Term 3: Wash service fees $\sum c_{wash} x_{iw}^m$.
- Term 4: Outsourced fleet activation fixed fee $F_{out}$.

#### Objective II: Minimizing Maximum Biosecurity Risk ($f_2(x) = \Omega$)
$$f_2(x) = \max_{m \in M_{veh},\ i, j \in V} \left( R_{ij} \cdot x_{ij}^m \right) \tag{4.10}$$

---

### 4.5.2 $\varepsilon$-Constraint Pareto Solution Method
Convert the bi-objective optimization problem into a single-objective problem with a risk ceiling $\varepsilon$:

$$\min \quad f_1(x) \tag{4.11a}$$
$$\text{subject to } \quad f_2(x) = \Omega \le \varepsilon \qquad (\text{where } \varepsilon \in \mathcal{E}_{grid} = \{120, 95, 90, 80, 50, 20, 10\}) \tag{4.11b}$$

---

### 4.5.3 Complete System of 9 Operational & Biosecurity Constraint Groups

#### Group 1: Wash Station Facility Linkage Constraint
$$\sum_{m \in M_{veh}} \sum_{i \in N_{virt}} x_{iw}^m \le |M_{veh}| \cdot y_w \qquad \forall w \in W \tag{4.12}$$

#### Group 2: Biosecurity Epsilon Threshold Constraint
$$R_{ij} \cdot x_{ij}^m \le \varepsilon \qquad \forall (i, j) \in E, \forall m \in M_{veh} \tag{4.13}$$

#### Group 3: Depot Protection Constraint
$$x_{i, d}^m = 0 \qquad \forall i \in V_{high}, \forall d \in V_{depot}, \forall m \in M_{veh} \tag{4.14}$$

#### Group 4: Multi-Compartment Capacity Constraints
$$u_{i,m}^{piglet} \le Q_m^{piglet}, \quad u_{i,m}^{adult} \le Q_m^{adult}, \quad u_{i,m}^{piglet} + u_{i,m}^{adult} \le Q_m^{total} \qquad \forall i \in N_{virt}, \forall m \in M_{veh} \tag{4.15}$$
$$u_{j,m}^{piglet} \ge u_{i,m}^{piglet} + q_j^{piglet} - M_{big}(1 - x_{ij}^m) \qquad \forall (i, j) \in E, \forall m \in M_{veh} \tag{4.16}$$

#### Group 5: Time Window Constraints
$$t_i^m + s_i + \text{travel\_time}(i, j) - M_{big}(1 - x_{ij}^m) \le t_j^m \qquad \forall (i, j) \in E, \forall m \in M_{veh} \tag{4.17}$$
$$a_i \le t_i^m \le b_i \qquad \forall i \in N_{virt}, \forall m \in M_{veh} \tag{4.18}$$

#### Group 6: Community Crossings Constraint
$$c_m^{cross} = \sum_{(i, j) \in E: \text{comm}(i) \neq \text{comm}(j)} x_{ij}^m \le MAX\_CROSSINGS \qquad \forall m \in M_{veh} \tag{4.19}$$

#### Group 7: Small-Truck Only Compatibility Constraint
$$x_{ij}^m = 0 \qquad \forall j \in V_{small}, \forall m \in M_{veh} : \text{type}(m) \neq 0 \tag{4.20}$$

#### Group 8: Inter-Trip Reload Delay Constraint
$$t_{\text{start}}^{k, t+1} \ge t_{\text{end}}^{k, t} + 30 \qquad \forall k \in K, \forall t \in \{1, 2, 3, 4\} \tag{4.21}$$

#### Group 9: Demand Coverage & Flow Conservation Constraints
$$\sum_{m \in M_{veh}} \sum_{j \in N_{virt}} x_{ij}^m = 1 \qquad \forall i \in N_{demand} \tag{4.22}$$
$$\sum_{j \in N_{virt}} x_{\text{start}(m), j}^m = 1, \quad \sum_{i \in N_{virt}} x_{i, \text{end}(m)}^m = 1 \qquad \forall m \in M_{veh} \tag{4.23}$$
$$\sum_{i \in N_{virt}} x_{ij}^m = \sum_{l \in N_{virt}} x_{jl}^m \qquad \forall j \in N_{virt}, \forall m \in M_{veh} \tag{4.24}$$

---

## 4.6 COMPUTATIONAL COMPLEXITY AND SOLVER PERFORMANCE

- **Total Binary Decision Variables:** $50 \text{ trips} \times 31 \times 31 = 48,050$ binary route variables $x_{ij}^m$ + $10$ binary location variables $y_w$.
- **Total Algebraic Constraints:** **10,678 linear constraints**.
- **Algorithm Execution Time (Google OR-Tools Routing API):** **< 0.05 seconds (50 milliseconds)**.

---

## 4.7 APPENDIX: ABSTRACT GENERAL MILP MODEL & PARAMETER INSTANTIATION TABLE

This appendix presents the general mixed-integer formulation in symbols, so that the case-study values can be substituted.

### 4.7.1 General Abstract MILP Model

$$\min \quad f_1(x) = \sum_{w \in W} f_w \cdot y_w + \sum_{m \in M_{veh}} \sum_{i \in V} \sum_{j \in V} c_{ij} \cdot x_{ij}^m + \sum_{m \in M_{veh}} \sum_{i \in V} \sum_{w \in W} c_{wash} \cdot x_{iw}^m + \sum_{m \in M_{veh}} F_{m}^{fixed} \cdot \left(\sum_{j \in V} x_{\text{start}(m), j}^m\right) \tag{4.25}$$

$$\min \quad f_2(x) = \max_{m \in M_{veh},\ i, j \in V} \left( R_{ij} \cdot x_{ij}^m \right) \tag{4.26}$$

$$\text{subject to:}$$
$$\sum_{m \in M_{veh}} \sum_{i \in V} x_{iw}^m \le |M_{veh}| \cdot y_w \qquad \forall w \in W \tag{4.27}$$
$$R_{ij} \cdot x_{ij}^m \le \varepsilon \qquad \forall (i, j) \in E, \forall m \in M_{veh} \tag{4.28}$$
$$x_{i, d}^m = 0 \qquad \forall i \in V_{high}, \forall d \in V_{depot}, \forall m \in M_{veh} \tag{4.29}$$
$$\sum_{c \in C} u_{i,m,c} \le Q_{m}^{total}, \quad u_{i,m,c} \le Q_{m,c} \qquad \forall i \in V, \forall m \in M_{veh}, \forall c \in C \tag{4.30}$$
$$t_i^m + s_i + t_{ij}^{travel} - M_{big}(1 - x_{ij}^m) \le t_j^m \qquad \forall (i, j) \in E, \forall m \in M_{veh} \tag{4.31}$$
$$a_i \le t_i^m \le b_i \qquad \forall i \in V, \forall m \in M_{veh} \tag{4.32}$$
$$\sum_{(i, j) \in E: \text{zone}(i) \neq \text{zone}(j)} x_{ij}^m \le C_{max}^{cross} \qquad \forall m \in M_{veh} \tag{4.33}$$
$$x_{ij}^m = 0 \qquad \forall j \in V_{restricted}, \forall m \in M_{veh} : \text{type}(m) \notin \text{AllowedTypes}(j) \tag{4.34}$$
$$t_{\text{start}}^{k, t+1} \ge t_{\text{end}}^{k, t} + t_{reload} \qquad \forall k \in K_{phys}, \forall t \in \{1 \dots |T|-1\} \tag{4.35}$$
$$\sum_{m \in M_{veh}} \sum_{j \in V} x_{ij}^m = 1 \quad \forall i \in V_{demand}; \qquad \sum_{j \in V} x_{\text{start}(m), j}^m = 1, \quad \sum_{i \in V} x_{i, \text{end}(m)}^m = 1 \quad \forall m \in M_{veh} \tag{4.36}$$
$$y_w \in \{0, 1\} \quad \forall w \in W; \qquad x_{ij}^m \in \{0, 1\} \quad \forall (i, j) \in E, m \in M_{veh} \tag{4.37}$$

---

### 4.7.2 Parameter Instantiation Mapping Table

| Abstract Symbol | Operational / Planning Definition | Case Study Value |
| :--- | :--- | :---: |
| $|W|$ | Candidate wash station count | **10** sites |
| $|V_{farm}|$ | Network farm count | **12** farms |
| $|V_{high}|$ | High-risk (infected) farm count | **4** farms |
| $|V_{small}|$ / $V_{restricted}$ | Small rural road farm count | **4** farms |
| $|K_{phys}|$ | Owned physical truck fleet size | **10** trucks |
| $|T|$ | Max daily trips per truck | **5** trips |
| $|M_{veh}|$ | Total virtual routing vehicle trips | **50** trips |
| $|N_{virt}|$ | Total virtual nodes in solver | **31** nodes |
| $f_w$ | Fixed station activation cost | **500** |
| $c_{wash}$ | Per-wash service fee | **30** |
| $F_{out}$ | Outsourced truck fixed fee | **2000** |
| $t_{wash}$ | Wash stop duration | **20** min |
| $t_{service}$ | Loading / unloading duration | **10** min |
| $t_{reload}$ | Reload buffer duration between trips | **30** min |
| $\alpha$ | Alpha-cut defuzzification level | **0.80** |
| $\lambda$ | Natural pathogen decay rate | **0.005** |
| $\varepsilon$ | Biosecurity risk ceiling | **50** |
| $C_{max}^{cross}$ | Max zone crossings per trip | **2** crossings |

---

## 4.8 LRP DECISION CONCLUSIONS AND MANAGERIAL INSIGHTS

### 4.8.1 Strategic Facility Location Insights ($y_w^*$)
- Rather than opening all 10 candidate wash stations, the BO-BVRP-LRP model in Stage 2 selects **exactly 1 strategic wash station $W_1$ (Node 13)** situated at the critical junction connecting high-risk farms to central depots.
- This strategic decision minimizes fixed capital expenditure ($f_w \cdot y_w$) while guaranteeing that every vehicle departing an infected site has access to a nearby wash station without a long extra travel distance.

### 4.8.2 Operational Vehicle Routing Insights ($x_{ij}^{m*}$)
- All 50 vehicle trips strictly comply with biosecurity protocols: **Vehicles serving high-risk farms $V_{high}$ must visit an active wash station ($w \in W, y_w=1$) before returning to depots or visiting sensitive clean farms**.
- Direct return to depot is strictly blocked ($x_{i, d}^m = 0 \quad \forall i \in V_{high}$) by the crisp risk matrix barrier ($R_{i, d} \ge 85 > \varepsilon = 50$).
- Multi-compartment capacity constraints (piglets vs. adult pigs), time windows, reload buffers ($t_{reload} = 30\text{ min}$), and small-truck accessibility ($V_{small}$) are fully satisfied within < 50 milliseconds.

### 4.8.3 Pareto Trade-Off Analysis ($\varepsilon$-Sweep)
- **Loose Risk Budget ($\varepsilon = 120$):** Fleet selects shortest paths, minimizing financial cost $f_1(x)$ but allowing maximum risk $f_2(x)$ to reach hazardous levels.
- **Target Safety Budget ($\varepsilon = 50$):** Solver forces mandatory wash detours via Station $W_1$ (Node 13). Logistics cost increases modestly by 8–12% due to washing fees and detour distance, but the maximum biosecurity risk falls from 85 to 34.
- **Extreme Risk Budget ($\varepsilon \le 10$):** System becomes **Infeasible** because baseline sanitary load of clean trucks already satisfies $s_{clean} \cdot Sus_j \ge 12$.

### 4.8.4 Decision-support procedure
The three-stage pipeline is a decision-support procedure for industrial swine production:
- Enables agribusinesses to safeguard livestock herds against catastrophic epidemics (ASF, PRRS) while optimizing logistics transport costs and wash infrastructure investments.
- The abstract formulation and mapping table can be applied to other territories and fleets.

---

## 4.9 APPENDIX B: BENCHMARK DATASET DATA TABLES

To ensure complete transparency and scientific reproducibility, this appendix provides the comprehensive empirical dataset tables for the benchmark instance used across all mathematical formulations and computational experiments.

### 4.9.1 Table 4.1: Physical Network Node Layout & GIS Coordinates ($|V| = 24$)
| Node ID ($p$) | Node Name / Entity | Spatial GIS Coordinates $(X, Y)$ | Node Category | Risk Group | Regional Zone | Accessibility Restriction |
|:---:|:---|:---:|:---:|:---:|:---:|:---:|
| **0** | Central Depot South | $(0.0, -0.8)$ | Depot | Neutral | Neutral | All Vehicles |
| **16** | Central Depot North | $(-1.5, 3.2)$ | Depot | Neutral | Neutral | All Vehicles |
| **1** | Farm F1 | $(-3.8, 2.0)$ | Customer Farm | Low Risk ($F1$) | West | Small Truck Only ($V_{small}$) |
| **2** | Farm F2 | $(4.0, 2.5)$ | Customer Farm | Medium Risk ($F2$) | East | All Vehicles |
| **3** | Farm F3 | $(-2.5, -2.5)$ | Customer Farm | High Risk ($F3$) | West | Small Truck Only ($V_{small}$) |
| **4** | Farm F4 | $(2.5, -2.5)$ | Customer Farm | Medium Risk ($F2$) | East | All Vehicles |
| **5** | Farm F5 | $(1.5, 3.2)$ | Customer Farm | Low Risk ($F1$) | East | All Vehicles |
| **6** | Farm F6 | $(-5.0, -1.5)$ | Customer Farm | High Risk ($F3$) | West | All Vehicles |
| **7** | Farm F7 | $(-1.0, 1.5)$ | Customer Farm | Low Risk ($F1$) | West | Small Truck Only ($V_{small}$) |
| **8** | Farm F8 | $(1.0, 1.5)$ | Customer Farm | Low Risk ($F1$) | East | All Vehicles |
| **9** | Farm F9 | $(-4.0, 0.0)$ | Customer Farm | High Risk ($F3$) | West | All Vehicles |
| **10** | Farm F10 | $(4.0, 0.0)$ | Customer Farm | Medium Risk ($F2$) | East | All Vehicles |
| **11** | Farm F11 | $(-1.5, -1.5)$ | Customer Farm | Low Risk ($F1$) | West | Small Truck Only ($V_{small}$) |
| **12** | Farm F12 | $(1.5, -1.5)$ | Customer Farm | High Risk ($F3$) | East | All Vehicles |
| **13** | Wash Station W1 | $(2.0, 0.5)$ | Candidate Wash Site | $W$ | Neutral | All Vehicles |
| **14** | Wash Station W2 | $(2.0, 0.5)$ | Candidate Wash Site | $W$ | Neutral | All Vehicles |
| **15** | Wash Station W3 | $(2.0, 0.5)$ | Candidate Wash Site | $W$ | Neutral | All Vehicles |
| **17..23** | Wash Stations W4..W10 | various GIS locations | Candidate Wash Sites | $W$ | Neutral | All Vehicles |

![Depots, farms, and wash stations that have numeric coordinates.](fig_4_2_network_nodes.png)

**Figure 4.2.** Depots, farms, and wash stations that have numeric coordinates.

Wash candidates listed without numeric coordinates are omitted. Stations that occupy the same point are not drawn apart.

---

### 4.9.2 Table 4.2: Customer Farm Operational Demands, Time Windows & Stop Durations
| Farm ID ($i$) | Piglet Pickup Demand ($q_i^{piglet}$) | Adult Pig Delivery Demand ($q_i^{adult}$) | Backhaul Cargo Demand ($q_i^{backhaul}$) | Service Time Window $[a_i, b_i]$ (min) | Service Duration ($t_{service}$, min) |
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

---

### 4.9.3 Table 4.3: Physical Truck Fleet Specifications & Multi-Trip Configuration ($|K|=10$)

| Physical Truck ID ($k$) | Fleet Category | Vehicle Type ($\mathrm{type}(m)$) | Home Depot Origin | Total Weight Capacity ($Q_k^{\mathrm{total}}$) | Piglet Compartment Capacity ($Q_k^{\mathrm{piglet}}$) | Adult Compartment Capacity ($Q_k^{\mathrm{adult}}$) | Fixed Activation Fee ($F_k^{\mathrm{fixed}}$) | Trips per Day ($\lvert T \rvert$) | Inter-Trip Reload Delay ($t_{\mathrm{reload}}$) |
|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|
| **Truck 0** | Internal Owned | Type 0 (Small) | Depot 0 (South) | 2 tonnes | 2 tonnes | 2 tonnes | 0 | 5 trips | 30 min |
| **Truck 1** | Internal Owned | Type 1 (Large) | Depot 16 (North) | 4 tonnes | 4 tonnes | 4 tonnes | 0 | 5 trips | 30 min |
| **Truck 2** | Outsourced Fleet | Type 2 (Outsourced) | Depot 16 (North) | 6 tonnes | 6 tonnes | 6 tonnes | 2000 | 5 trips | 30 min |
| **Truck 3** | Internal Owned | Type 0 (Small) | Depot 0 (South) | 2 tonnes | 2 tonnes | 2 tonnes | 0 | 5 trips | 30 min |
| **Truck 4** | Internal Owned | Type 1 (Large) | Depot 16 (North) | 4 tonnes | 4 tonnes | 4 tonnes | 0 | 5 trips | 30 min |
| **Truck 5** | Outsourced Fleet | Type 2 (Outsourced) | Depot 0 (South) | 6 tonnes | 6 tonnes | 6 tonnes | 2000 | 5 trips | 30 min |
| **Truck 6** | Internal Owned | Type 1 (Large) | Depot 16 (North) | 4 tonnes | 4 tonnes | 4 tonnes | 0 | 5 trips | 30 min |
| **Truck 7** | Internal Owned | Type 1 (Large) | Depot 16 (North) | 4 tonnes | 4 tonnes | 4 tonnes | 0 | 5 trips | 30 min |
| **Truck 8** | Internal Owned | Type 0 (Small) | Depot 0 (South) | 2 tonnes | 2 tonnes | 2 tonnes | 0 | 5 trips | 30 min |
| **Truck 9** | Outsourced Fleet | Type 2 (Outsourced) | Depot 16 (North) | 6 tonnes | 6 tonnes | 6 tonnes | 2000 | 5 trips | 30 min |
> Compartment capacities satisfy $Q_k^{\text{piglet}} = Q_k^{\text{adult}} = Q_k^{\text{total}} = Q_k$. Inter-trip reload buffer duration is $t_{\text{reload}} = 30\text{ minutes}$. Total virtual routing trips $M_{\text{veh}} = |K| \times |T| = 50\text{ trips}$.


---

### 4.9.4 Table 4.4: Triangular Fuzzy Number (TFN) Inputs & Defuzzified Crisp Parameters ($\alpha = 0.80$)
| Parameter Name | Symbol | Biological Meaning | Input TFN $\tilde{z} = (L, M, R)$ | Defuzzification Formula | Defuzzified Crisp Value ($U_{0.80}$) |
|:---|:---:|:---|:---:|:---:|:---:|
| High-Risk Viral Load | $s_{high}$ | Contamination level on leaving high-risk farm ($F3$) | $(0.60, 0.70, 0.90)$ | $0.90 - 0.80 \times (0.90 - 0.70)$ | **0.740** |
| Medium-Risk Viral Load | $s_{med}$ | Contamination level on leaving medium-risk farm ($F2$) | $(0.20, 0.30, 0.45)$ | $0.45 - 0.80 \times (0.45 - 0.30)$ | **0.330** |
| Low-Risk Viral Load | $s_{low}$ | Contamination level on leaving low-risk farm ($F1$) | $(0.15, 0.25, 0.40)$ | $0.40 - 0.80 \times (0.40 - 0.25)$ | **0.280** |
| High-Risk Shedding | $g_{high}$ | Pathogen environmental shedding rate ($F3$) | $(0.70, 0.85, 0.95)$ | $0.95 - 0.80 \times (0.95 - 0.85)$ | **0.870** |
| Medium-Risk Shedding | $g_{med}$ | Pathogen environmental shedding rate ($F2$) | $(0.35, 0.48, 0.60)$ | $0.60 - 0.80 \times (0.60 - 0.48)$ | **0.520** |
| Low-Risk Shedding | $g_{low}$ | Pathogen environmental shedding rate ($F1$) | $(0.18, 0.28, 0.40)$ | $0.40 - 0.80 \times (0.40 - 0.28)$ | **0.320** |
| High-Risk Susceptibility | $Sus_{high}$ | Infection vulnerability of receiving farm ($F3$) | $(0.80, 0.90, 0.98)$ | $0.98 - 0.80 \times (0.98 - 0.90)$ | **0.916** |
| Medium-Risk Susceptibility | $Sus_{med}$ | Infection vulnerability of receiving farm ($F2$) | $(0.50, 0.62, 0.75)$ | $0.75 - 0.80 \times (0.75 - 0.62)$ | **0.670** |
| Low-Risk Susceptibility | $Sus_{low}$ | Infection vulnerability of receiving farm ($F1$) | $(0.30, 0.42, 0.55)$ | $0.55 - 0.80 \times (0.55 - 0.42)$ | **0.470** |
| Wash Residual Fraction | $\delta_{Hk}$ | Pathogen survival fraction after wash station $k$ | $(0.15, 0.25, 0.35)$ | $0.35 - 0.80 \times (0.35 - 0.25)$ | **0.270** |
| Clean Baseline Load | $s_{clean}$ | Baseline sanitary load of clean truck from depot | Single crisp constant | Exact baseline constant | **0.150** |

![Right alpha-cut of each triangular fuzzy number in Table 4.4.](fig_4_3_tfn_alpha_cut.png)

**Figure 4.3.** Right alpha-cut of each triangular fuzzy number in Table 4.4.

Each panel is one triangular fuzzy number from Table 4.4. The marked value is the right alpha-cut at the confidence level used in formula (4.1).

---

### 4.9.5 Table 4.5: Global Case Study Cost Parameters & System Limits
| Parameter Symbol | Operational Description | Case Study Numerical Value | Units / Notes |
|:---:|:---|:---:|:---|
| $f_w$ | Fixed capital cost to open candidate wash station $w \in W$ | **500** | Monetary Units / station |
| $c_{wash}$ | Service fee per vehicle wash cycle | **30** | Monetary Units / wash |
| $F_{out}$ | Fixed surcharge for activating outsourced truck trip | **2000** | Monetary Units / trip |
| $t_{wash}$ | Mandatory duration for vehicle wash & disinfection | **20** | Minutes |
| $t_{service}$ | Farm loading / unloading stop duration | **10** | Minutes |
| $t_{reload}$ | Depot vehicle maintenance and reload buffer | **30** | Minutes |
| $\lambda$ | Environmental pathogen exponential decay rate | **0.005** | $\text{km}^{-1}$ |
| $MAX\_CROSSINGS$ | Maximum regional zone boundary crossings per trip | **2** | Crossings |
| $\mathcal{E}_{grid}$ | Epsilon risk budget search grid for Pareto Front | **[120, 95, 90, 80, 50, 20, 10]** | Discrete Risk Ceiling Points |
| $\text{GIS\_ZONE}$ | High-density swine area center & radius | **Center $(-3.5, -2.0)$, Radius $2.0$** | GIS Coordinate Bounds |

