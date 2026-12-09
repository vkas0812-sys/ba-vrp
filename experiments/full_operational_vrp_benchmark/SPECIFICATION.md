# Canonical Specification: Pure Fixed-Station Full Operational BA-VRP (`M = 56`)

This document is the **Single Source of Truth (SSOT)** for the standardized **Pure Fixed-Station Full Operational Biosecurity-Aware Vehicle Routing Problem (`BA-VRP`)** benchmark under [`experiments/full_operational_vrp_benchmark/`](./).

It closes the Chapter 4 operational gap in three exact respects:
1. **Strict Pure VRP Scope (`y_bar_w` Exogenous, ZERO LRP):** C&D wash stations have fixed daily active status $\bar{y}_w \in \{0, 1\}$ (`active_stations` $\bar{W} \subseteq W$). Solutions **must not** contain station-opening decisions (`open_stations`), and **zero** facility opening costs ($f_w y_w$) enter the objective. (Endogenous Location-Routing `BA-LRP` belongs exclusively to companion repo `vkas0812-sys/ba-lrp`.)
2. **All 9 Operational & Biosecurity Constraint Groups (`G1`–`G9`) + Lean 4 Repairs:** Unifies multi-depot, multi-trip + `30 min` reload buffer, 3-compartment + dynamic onboard capacities, per-farm service time windows, GIS zone crossing limits, rural road-access truck compatibility, fixed-station slot limits, continuous contamination memory $\rho \in [0,1]$, dirty-depot protection, and per-trip gated outsourced fees (`BaVrpProofs.lean`).
3. **Fuzzy-In, Defuzzify-Last Pipeline:** Multi-expert Single-Valued Neutrosophic Set (SVNS) or Triangular Fuzzy Number (TFN) uncertainty propagates as **full TFN triples $(L, M, R)$ end-to-end across every arc and trip**, and is **defuzzified ONLY at the final step** on the solution bottleneck peak $\widetilde{\Omega}$.

---

## 1. Bi-Objective Formulation

On a planning day with fixed active wash stations $\bar{W} = \{w \in W : \bar{y}_w = 1\}$:

$$
\min \; Z_{\text{cost}}(x) = \sum_{k \in K}\sum_{t \in \mathcal{T}_k}\sum_{(i,j)\in r_{k,t}} \lfloor d_{ij} \rfloor
\;+\; c_{\text{wash}} \sum_{k \in K}\sum_{t \in \mathcal{T}_k} |r_{k,t} \cap \bar{W}|
\;+\; \sum_{k \in K} \sum_{t \in \mathcal{T}_k} F_k^{\text{trip}} \, \mathbb{I}\!\left(|r_{k,t} \cap V_{\text{farm}}| \ge 1\right)
$$

$$
\min \; \Omega_{\text{defuzz}}(x) = \mathcal{D}_{\text{final}}\!\left(\widetilde{\Omega}(x)\right), \qquad \widetilde{\Omega}(x) = \max^{\text{comp}}_{k \in K,\; t \in \mathcal{T}_k,\; (i,j)\in r_{k,t}} \widetilde{R}_{ij}(\tilde{\rho}_i^{k,t})
$$

- **No facility cost term $f_w y_w$:** Strictly zero facility investment variables.
- **Per-trip outsourced surcharge (Chapter 4.4 Eq. 4.6 & Lean Theorem 8):** Owned trucks (Type 0 `small_2t_owned`, Type 1 `medium_4t_owned`) have $F_k^{\text{trip}} = 0$; outsourced Type 2 trucks (`heavy_6t_outsourced`) incur $F_k^{\text{trip}} = 2000$ per productive trip ($|r_{k,t} \cap V_{\text{farm}}| \ge 1$) and `0` when idle.
- **Pareto & $\varepsilon$-Constraint Usage:** Both $\varepsilon$-constrained verification ($\Omega_{\text{defuzz}} \le \varepsilon$, standard `eps_grid = [50.0, 35.0, 20.0]`) and 2D Pareto frontier / Hypervolume evaluation over `(Z_cost, Omega_defuzz)` are supported natively in [`validator.py`](./validator.py).

---

## 2. Complete 9 Operational & Biosecurity Constraint Groups

| Group | Name | Exact Rule & Lean 4 Guarantee |
| :--- | :--- | :--- |
| **`G1`** | `G1_fixed_station_access` | Only exogenous active stations $w \in \bar{W}$ ($\bar{y}_w = 1$) may be visited; visits to $w \notin \bar{W}$ fail; total fleet visits at each $w \in \bar{W}$ satisfy $\le \text{ws\_cap}$ (Theorem 7); per-trip washes $\le w_{\max} = 2$; solutions with `"open_stations"` or instances with `"station_fixed_costs"` are rejected. |
| **`G2`** | `G2_biosecurity_ceiling` | Under default `defuzz_timing="late"`, TFN contamination state $\tilde{\rho} = (\rho^L, \rho^M, \rho^R)$ propagates along every arc; solution peak $\widetilde{\Omega} = (\Omega^L, \Omega^M, \Omega^R)$ is defuzzified **at the final step** and verified $\Omega_{\text{defuzz}} \le \varepsilon$. |
| **`G3`** | `G3_dirty_depot_protection` | Binary dirty flag $z \in \{0, 1\}$ becomes $1$ upon visiting any high-risk farm $i \in V_{\text{high}}$, stays $1$ across low/medium farms (blocking clean-farm laundering, Theorems 3–5), resets to $0$ only at $w \in \bar{W}$, and forbids depot entry while $z = 1$ even when $\varepsilon = \infty$. |
| **`G4`** | `G4_compartment_capacity` | Per-trip totals satisfy $\sum q^{\text{piglet}} \le Q_k^{\text{piglet}}$, $\sum q^{\text{adult}} \le Q_k^{\text{adult}}$, $\sum q^{\text{backhaul}} \le Q_k^{\text{backhaul}}$; dynamic onboard load starting at $\sum(q^{\text{piglet}} + q^{\text{adult}})$ updates by $-q_j^{\text{piglet}} - q_j^{\text{adult}} + q_j^{\text{backhaul}}$ after each farm $j$ and stays $\le Q_k^{\text{total}}$. |
| **`G5`** | `G5_time_windows` | Service starts at $t_{\text{start}}(j) = \max(t_{\text{arr}}(j), a_j) \le b_j$; dwell is $t_{\text{service}} = 10$ at farms and $t_{\text{wash}} = 20$ at stations; final depot arrival satisfies $t_{\text{arr}}(d) \le \min(b_d, H)$ ($H = 800$). |
| **`G6`** | `G6_gis_crossings` | Per-trip GIS zone crossings $|\{(i, j) \in r_{k,t} : \text{zone}(i) \ne \text{zone}(j)\}| \le C_{\max}^{\text{cross}} = 2$. |
| **`G7`** | `G7_road_access` | Truck $k$ may serve farm $j$ only if $\text{type}(k) \in \text{AllowedTypes}(j)$ (e.g., rural farms $V_{\text{small}}$ permit only Type 0 small trucks). |
| **`G8`** | `G8_multidepot_multitrip` | Every truck executes $\le T_{\max} = 5$ trips anchored at its assigned `home_depot`; consecutive trips obey $t_{\text{start}}^{k, t+1} \ge t_{\text{end}}^{k, t} + t_{\text{reload}}$ ($t_{\text{reload}} = 30$). |
| **`G9`** | `G9_coverage_and_flow` | Node sets $V_{\text{depot}}, V_{\text{farm}}, W$ are pairwise disjoint; every trip serves $\ge 1$ farm with no self-loops and no intermediate depot visits; every farm $j \in V_{\text{farm}}$ is served **exactly once** fleet-wide. |

---

## 3. Fuzzy-In, Defuzzify-Last Pipeline (`fuzzy_late_engine.py`)

1. **SVNS Multi-Expert Aggregation (Lean Theorem 12):**
   Given $E$ experts $(T_e, I_e, F_e) \in [0, 1]^3$:
   $$T^* = \frac{1}{E}\sum_{e=1}^E T_e, \quad F^* = \frac{1}{E}\sum_{e=1}^E F_e, \quad I^* = \min\!\left(1,\; \max_e I_e + \frac{1}{2}\max_{a,b}\left(|T_a - T_b| + |F_a - F_b|\right)\right)$$
2. **SVNS $\to$ Unit TFN Mapping:**
   $$M = \mathrm{clamp}_{[0,1]}\!\left(\frac{T^* + (1 - F^*)}{2}\right), \quad h = \frac{\gamma I^*}{2}, \quad \tilde{z} = (\max(0, M - h),\; M,\; \min(1, M + h))$$
3. **Sign-Locked Residual Wash Effectiveness (Lean Theorem 9):**
   $$\tilde{\delta}_w = \mathbf{1} - \tilde{\eta}_w = (1 - \eta_w^R,\; 1 - \eta_w^M,\; 1 - \eta_w^L)$$
4. **End-to-End Componentwise TFN Contamination-Memory Propagation:**
   Starting each trip at depot baseline $\tilde{\rho}_0 = \tilde{s}_{\text{clean}}$ (`z = 0`):
   - **Natural exponential decay:** $\tilde{\rho} \leftarrow e^{-\lambda d_{ij}} \cdot \tilde{\rho}$ ($\lambda = 0.005$).
   - **GIS high-density uplift:** when $i \in V_{\text{farm}}$ and $\text{zone}(i) \in Z_{\text{high}}$ or $\text{zone}(j) \in Z_{\text{high}}$, $\tilde{\rho} \leftarrow \tilde{\rho} \oplus_u \min(\mathbf{1}, 0.35\,\tilde{g}_i)$, where $\tilde{a} \oplus_u \tilde{b} := \tilde{a} + \tilde{b} - \tilde{a} \otimes \tilde{b}$ is applied componentwise (monotone on $[0, 1]^2$, preserving $0 \le L \le M \le R \le 1$).
   - **Transition at destination $j$:**
     - **Farm $j \in V_{\text{farm}}$:** $\widetilde{R}_{ij} = 100\,\tilde{\rho} \otimes \tilde{g}_j \otimes \widetilde{\text{Sus}}_j$; update $\tilde{\rho} \leftarrow \tilde{\rho} \oplus_u \tilde{s}_j$; set $z \leftarrow 1$ if $j \in V_{\text{high}}$.
     - **Active Station $j \in \bar{W}$:** $\widetilde{R}_{ij} = (0, 0, 0)$; attenuate $\tilde{\rho} \leftarrow \tilde{\delta}_j \otimes \tilde{\rho}$; reset $z \leftarrow 0$.
     - **Home Depot $j \in V_{\text{depot}}$:** infeasible if $z = 1$; else $\widetilde{R}_{ij} = 100\,\tilde{\rho}$.
5. **Solution Peak & Final-Step Defuzzification:**
   $$\widetilde{\Omega} = \left(\max r_{ij}^L,\; \max r_{ij}^M,\; \max r_{ij}^R\right)$$
   Defuzzified **once at the very end** (`alpha_default = 0.80`):
   - **`right_alpha_cut` (default):** $U_\alpha(\widetilde{\Omega}) = \Omega^R - \alpha(\Omega^R - \Omega^M) \ge \Omega^M$.
   - **`gmir`:** $(\Omega^L + 4\Omega^M + \Omega^R)/6$.
   - **`centroid`:** $(\Omega^L + \Omega^M + \Omega^R)/3$.
   - **`three_cut` (Lean Theorem 19):** $\max(\Omega^L + d_L,\; \Omega^M,\; \Omega^R - d_R)$.
   At corners $\alpha \in \{0.0, 1.0\}$, `late` and `early` defuzzification agree identically; for $\alpha \in (0, 1)$, `late` captures intra-chain bilinear uncertainty interactions audited by `compare_early_vs_late_defuzz(...)`.

---

## 4. Solver / Heuristic Evaluator Interface (Pure VRP Solution JSON)

Every baseline solver, exact solver, ALNS, or LLM-evolved metaheuristic must return:
```json
{
  "vehicle_trips": {
    "0": [
      {"route": [0, 4, 14, 0], "departure_time": 0.0},
      {"route": [0, 8, 0], "departure_time": 140.0}
    ],
    "3": [
      {"route": [1, 5, 3, 15, 1], "departure_time": 0.0}
    ]
  }
}
```
Notice `"open_stations"` is **omitted** (and rejected if present). Validate any solution deterministically via:
```python
from validator import validate_pure_vrp_solution
report = validate_pure_vrp_solution(instance, solution, eps=50.0, alpha=0.80, defuzz_method="right_alpha_cut", defuzz_timing="late")
```
