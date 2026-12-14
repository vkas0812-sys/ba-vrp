# Large-Scale (`n = 400..600`) Matheuristic Study: `Evo-HGS-LNS-9C` + Global Gurobi Set-Partitioning Polishing

> **Draft-PR Research Archive (Experimental Extension beyond Thesis Core `n <= 400`):**  
> This study extends the locked `0`-MILP Tier-3 architecture (`Evo-HGS-LNS-9C`, `Ch. 4 §4.5.4` & `Ch. 5 §5.9.2`) to an optional Tier-3+ matheuristic coupling **`Evo-HGS-LNS-9C` + Gurobi `14.0.0` Set-Partitioning Polishing** across `n = 400, 500, 600` farms (`5` depots, `13–18` active C&D wash stations, `110–160` heterogeneous trucks) under **strictly Pure Fixed-Station 9-Constraint BA-VRP (`y_bar_w` exogenous, ZERO LRP)** and **Late-Defuzzification ($\alpha = 0.80$)**.  
> For the companion exact-regime extension pushing certified `A2-Pricing + Baldacci RC-Fixed Gurobi WLS SP-MILP` from `n = 16` up to `n = 24` (`mode = 0`) and `n = 20` (`mode = 1`), see [`HYBRID_EXACT_N20_N24_SCALING_REPORT.md`](../../ba_vrp_benchmark/results/HYBRID_EXACT_N20_N24_SCALING_REPORT.md).

---

## 1. Executive Summary & Scope Guard

- **Primary Question:** Can a brief global Set-Partitioning MILP post-polish (`Gurobi 14.0.0` SP-MILP over trip columns already discovered on `Evo-HGS-LNS-9C`'s Pareto frontier and LNS harvest pool) unlock substantial structural cost reductions on ultra-large multi-depot networks (`n = 400–600`) without breaking any `G1`–`G9` constraints or inflating biosecurity risk $\Omega_{\text{late}}$?
- **Headline Verified Answer:**
  1. **Full Pareto Archive (`Experiment A`, `M = 8` instances, `24` runs):** Adding `PostPolish` improves mean normalized 2D Hypervolume from **`0.15038` → `0.19206` (`+27.7%`)** and reduces best-cost by **`-6.214%`** on average (exact range: **`-3.988%` to `-8.387%`**, `8/8` wins). Even under an equal total wall-clock budget (**`EqBudget`**: `75% T_max` HGS + `25% T_max` SP-Polish, mean runtime `10.663 s` vs `11.510 s`), the hybrid improves HV by **`+23.3%`** (`0.15038` → `0.18537`) and cuts best-cost by **`-3.653%`** (`8/8` wins).
  2. **Forensic Causal Audit (`Experiment B`, `4` adversarial hypotheses `H1`–`H4`, `82` distinct single-threaded runs / `91` table records across Exp A + Exp B):**
     - **`H1` (Extra Time) Rejected:** Giving pure `Evo-HGS-LNS-9C` the same extended time (`HGS_SameTime`, `T_max + Δt = 13.0–24.0 s`) achieves only **`-1.327%`**. Risk-locked **`PostPolish_StrictDom`** (`-6.109%`) beats `HGS_SameTime` on **`8/8` instances** (`-4.838%` net advantage) and beats **`HGS_2x` (`20–36 s`, `-3.596%`) on `7/8` instances** (`-2.580%` net advantage).
     - **`H2` (Risk Creep) Isolated & Eliminated:** Unconstrained SP-Polishing (`PostPolish_Free`, $\varepsilon = \infty$) does allow mild-to-notable peak-risk creep on `3/8` instances (reaching **`+3.1232`** on `vrp9_n500_01`). Locking the ceiling to **`PostPolish_StrictDom`** ($\varepsilon = \Omega_{1\times} + 10^{-4}$) eliminates **100% of risk creep** (`max ΔΩ = 0.0000`, `mean ΔΩ = -0.5729`) while preserving **99.8% of the cost reduction** (`-6.119%` → **`-6.109%`**, exact range **`-4.413%` to `-8.057%`**).
     - **`H3` (Single-Seed Luck) Rejected:** Across `3` seeds (`42, 142, 242`) on `vrp9_n400_05`, `vrp9_n500_01`, and `vrp9_n600_01`, `PostPolish_StrictDom` wins **`9/9` (`100%`)** against `HGS_SameTime` with mean **`-5.993%`** vs `HGS_1x` (`-4.675%` vs `HGS_SameTime`, `max ΔΩ = 0.0000`).
     - **`H4` (Feasibility & Drift) Verified Clean:** **`100%`** of all evaluated solutions (`24/24` Exp A + `40/40` Audit Part 1 + `27/27` Audit Part 2) pass `validator.validate_pure_vrp_solution(..., defuzz_timing='late')` with **`0` violations across `G1`–`G9`**, **`0` outsourced trips**, exact `400/500/600` 1-visit farm coverage, `max_ws_used <= ws_cap`, and **`0.0` cost/risk drift**.

---

## 2. Experimental Protocol & Ultra-Large Network Geometry

All runs execute sequentially on **1 CPU thread** (`Threads = 1`, `OMP/OPENBLAS/MKL/NUMEXPR = 1`) using `FastVrp9cEngine` (`libvrp9c_fast.so`, zero bitwidth limit) and `Gurobi 14.0.0` Academic WLS with `Right α-Cut` Late-Defuzzification ($\alpha = 0.80$).

| Cohort / Instance | Scale `(n_farms)` | Depots | Active C&D / Total | Fleet `(Small, Medium, Large)` | Zones | `T_max` (HGS) | `Δt` (Polish Budget) | Source |
| :--- | ---: | ---: | :---: | :---: | ---: | ---: | ---: | :--- |
| `vrp9_n400_05..10` (`6` inst) | `400` | `4–5` | `13–15` / `~22` | `TestLarge30` unseen spec | `8–9` | `10.0 s` | `3.0 s` | `load_largescale_split("test")` |
| `vrp9_n500_01` (`seed=6501`) | `500` | `5` | `16` / `28` | `(50, 50, 32)` = **`132` trucks** | `9` | `14.0 s` | `4.5 s` | `generate_largescale_instance` (`mixed`, `moderate_epistemic`) |
| `vrp9_n600_01` (`seed=6601`) | `600` | `5` | `18` / `30` | `(60, 60, 40)` = **`160` trucks** | `9` | `18.0 s` | `6.0 s` | `generate_largescale_instance` (`clustered`, `high_conflict_svns`) |

---

## 3. Experiment A — Full Bi-Objective Pareto Archive (`hgs_gurobi_sp_polish_n400plus_runs.csv`)

In Experiment A ([`run_hgs_gurobi_sp_polish_n400plus.py`](../run_hgs_gurobi_sp_polish_n400plus.py)), SP-Polishing solves up to `5` $\varepsilon$-targets selected across the `Evo-HGS-LNS-9C` Pareto frontier (`inf`, `min_omega`, and 3 interior knees) over up to `35,000` harvested/frontier columns (`seed = 42 + idx`).

### 3.1 Aggregate Performance (`M = 8`, `24/24` Validator Pass)

| Method | Mean Norm HV | HV Gain vs HGS | Mean Best Cost | Mean ΔCost vs HGS | Mean Min $\Omega_{\text{late}}$ | Mean Runtime | Best-Cost W / L |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | :---: |
| `Evo-HGS-LNS-9C` (`0`-MILP) | `0.15038` | baseline | `11,184.12` | `0.000%` | `21.744` | `11.510 s` | — |
| `Evo-HGS+Gurobi-SP (EqBudget 75/25)` | `0.18537` | **`+23.27%`** | `10,790.88` | **`-3.653%`** | `21.728` | `10.663 s` | **`8 / 0`** |
| `Evo-HGS+Gurobi-SP (PostPolish)` | **`0.19206`** | **`+27.72%`** | **`10,492.75`** | **`-6.214%`** | `21.733` | `14.131 s` | **`8 / 0`** |

### 3.2 Cohort Breakdown & Per-Instance Results

| Cohort | Method | Mean HV | Mean Best Cost | Mean ΔCost | Mean Pool Cols | Mean Pure Gurobi Time |
| :--- | :--- | ---: | ---: | ---: | ---: | ---: |
| `n400` (`n=6`) | `Evo-HGS-LNS-9C` | `0.15186` | `10,206.50` | `0.000%` | `0` | `0.0 ms` |
| `n400` (`n=6`) | `EqBudget (75/25)` | `0.18943` | `9,772.17` | `-4.195%` | `3,723.3` | `1,694.8 ms` |
| `n400` (`n=6`) | `PostPolish` | `0.19646` | `9,543.50` | **`-6.422%`** | `4,601.0` | `2,264.0 ms` |
| `n500` (`n=1`) | `Evo-HGS-LNS-9C` | `0.15750` | `12,859.00` | `0.000%` | `0` | `0.0 ms` |
| `n500` (`n=1`) | `EqBudget (75/25)` | `0.18306` | `12,433.00` | `-3.313%` | `4,146.0` | `1,221.8 ms` |
| `n500` (`n=1`) | `PostPolish` | `0.19130` | `12,009.00` | **`-6.610%`** | `5,367.0` | `2,347.5 ms` |
| `n600` (`n=1`) | `Evo-HGS-LNS-9C` | `0.13433` | `15,375.00` | `0.000%` | `0` | `0.0 ms` |
| `n600` (`n=1`) | `EqBudget (75/25)` | `0.16329` | `15,261.00` | `-0.741%` | `4,763.0` | `2,402.6 ms` |
| `n600` (`n=1`) | `PostPolish` | `0.16638` | `14,672.00` | **`-4.572%`** | `5,812.0` | `3,834.0 ms` |

Across all 8 instances in [`hgs_gurobi_sp_polish_n400plus_runs.csv`](hgs_gurobi_sp_polish_n400plus_runs.csv), `PostPolish` reductions span **`-3.988%` (`vrp9_n400_09`: `9,630 → 9,246`) to `-8.387%` (`vrp9_n400_05`: `10,898 → 9,984`)**, with `0` drift and `0` outsourced trips across all 24 runs.

---

## 4. Experiment B — Forensic Audit of 4 Adversarial Hypotheses (`H1`–`H4`)

To verify whether the `-6.21%` reduction holds up under strict scientific controls, [`audit_sp_polish_n400plus_validity.py`](../audit_sp_polish_n400plus_validity.py) executed an independent audit comparing:
1. **`HGS_1x`** (`T_max`)
2. **`HGS_SameTime`** (`T_max + Δt`, exact wall-clock match)
3. **`HGS_2x`** (`2 × T_max`, double budget = `20 / 28 / 36 s`)
4. **`PostPolish_Free`** (`eps = inf`, single global SP-MILP polish)
5. **`PostPolish_StrictDom`** (`eps = omega_1x_best_cost + 1e-4`, strictly prohibiting risk increase)

### 4.1 Part 1 Summary (`8` Instances, `40/40` Validator Pass, `seed = 42`)

| Variant | Mean Cost | ΔCost vs `1x` (Range) | ΔCost vs `SameTime` | ΔCost vs `2x` | Mean Δ$\Omega$ (`Max Rise`) | Wins vs `SameTime` / `2x` | Mean Trips / Washes | Recombined Trips | Pool MIPGap |
| :--- | ---: | ---: | ---: | ---: | ---: | :---: | :---: | ---: | ---: |
| `HGS_1x` | `11,217.50` | `0.000%` | `+1.357%` | `+3.781%` | `0.0000` (`0.0000`) | `0/8` / `0/8` | `180.38` / `97.12` | `0.00%` | — |
| `HGS_SameTime` | `11,061.25` | `-1.327%` (`-3.24%..0.00%`) | `0.000%` | `+2.393%` | `-0.4712` (`+0.2343`) | `—` / `0/8` | `178.75` / `94.25` | `22.31%` | — |
| `HGS_2x` | `10,810.38` | `-3.596%` (`-6.17%..-0.58%`) | `-2.298%` | `0.000%` | `-0.8120` (`+6.7323`) | `7/8` / `—` | `176.62` / `89.62` | `47.65%` | — |
| `PostPolish_Free` | `10,537.25` | **`-6.119%`** (`-8.06%..-4.41%`) | `-4.848%` | `-2.591%` | `+0.2748` (`+3.1232`) | **`8/8`** / **`7/8`** | `184.50` / `88.88` | `51.99%` | **`0.0%`** |
| `PostPolish_StrictDom` | **`10,538.75`** | **`-6.109%`** (`-8.06%..-4.41%`) | **`-4.838%`** | **`-2.580%`** | **`-0.5729` (`0.0000`)** | **`8/8`** / **`7/8`** | `185.00` / `89.12` | `51.43%` | **`0.0%`** |

### 4.2 Per-Instance Forensic Detail (`audit_sp_polish_part1_8inst.csv`)

| Instance | `HGS_1x` Cost ($\Omega$) | `SameTime` ΔCost | `HGS_2x` ΔCost (Δ$\Omega$) | `Free` ΔCost (Δ$\Omega$) | `StrictDom` ΔCost (Δ$\Omega$) | `StrictDom` Pure Gurobi (Pool) | `StrictDom` Recomb |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `vrp9_n400_05` | `10,898` (`79.779`) | `+0.000%` | `-5.340%` (`-2.251`) | `-8.057%` (`0.000`) | **`-8.057%`** (`0.000`) | `185.3 ms` (`4,117`) | `59.65%` |
| `vrp9_n400_06` | `9,699` (`78.887`) | `+0.000%` | `-0.577%` (`-4.114`) | `-4.464%` (`+0.060`) | **`-4.454%`** (`-0.365`) | `204.9 ms` (`4,218`) | `41.21%` |
| `vrp9_n400_07` | `10,760` (`79.895`) | `-3.243%` | `-4.638%` (`-3.319`) | `-7.825%` (`0.000`) | **`-7.825%`** (`0.000`) | `338.6 ms` (`4,522`) | `56.10%` |
| `vrp9_n400_08` | `10,006` (`79.075`) | `-1.829%` | `-5.996%` (`-1.167`) | `-6.616%` (`0.000`) | **`-6.616%`** (`0.000`) | `268.3 ms` (`4,661`) | `51.52%` |
| `vrp9_n400_09` | `9,630` (`82.781`) | `-0.768%` | `-0.883%` (`-2.372`) | `-4.413%` (`-0.986`) | **`-4.413%`** (`-0.986`) | `236.2 ms` (`4,931`) | `51.81%` |
| `vrp9_n400_10` | `10,246` (`75.101`) | `-0.878%` | `-3.299%` (`-0.006`) | `-7.418%` (`0.000`) | **`-7.418%`** (`0.000`) | `256.1 ms` (`4,870`) | `57.99%` |
| `vrp9_n500_01` | `13,126` (`76.717`) | `-2.034%` | `-6.171%` (`+6.732`) | `-5.348%` (`+3.123`) | **`-5.333%`** (`-2.208`) | `140.3 ms` (`4,208`) | `45.25%` |
| `vrp9_n600_01` | `15,375` (`81.441`) | `-1.867%` | `-1.867%` (`0.000`) | `-4.813%` (`+0.001`) | **`-4.754%`** (`-1.024`) | `967.2 ms` (`5,949`) | `47.88%` |

### 4.3 Multi-Seed Stability (`audit_sp_polish_part2_3seeds.csv`, Seeds `42, 142, 242`)

| Variant (`M = 3 × 3 = 9` runs) | Mean Cost | Mean ΔCost vs `1x` | Mean ΔCost vs `SameTime` | Mean Δ$\Omega$ (`Max Rise`) | Wins vs `SameTime` | Mean Recomb | Pool MIPGap |
| :--- | ---: | ---: | ---: | ---: | :---: | ---: | ---: |
| `HGS_1x` | `13,238.00` | `0.000%` | `+1.399%` | `0.0000` (`0.0000`) | `0/9` | `0.00%` | — |
| `HGS_SameTime` | `13,046.33` | `-1.368%` | `0.000%` | `-0.3588` (`+2.2583`) | `—` | `19.44%` | — |
| `PostPolish_StrictDom` | **`12,446.89`** | **`-5.993%`** | **`-4.675%`** | **`-0.3944` (`0.0000`)** | **`9/9` (`100%`)** | `51.20%` | **`0.0%`** |

Individual `StrictDom` vs `HGS_SameTime` gains across seeds `(42, 142, 242)`:
- `vrp9_n400_05`: `-8.057%`, `-4.967%`, `-6.115%`
- `vrp9_n500_01`: `-3.367%`, `-3.532%`, `-2.331%`
- `vrp9_n600_01`: `-2.943%`, `-6.433%`, `-4.326%`

---

## 5. Deep-Dive Physical & Algorithmic Mechanism

Why does a `< 1 s` SP-MILP solve cut `~6.11%` (`-678.75` mean cost) when giving `Evo-HGS` even `2×` more time (`HGS_2x`) only recovers `-3.60%`?

1. **Physical Cost Decomposition (`Travel 64.6%` + `Wash 35.4%`):**
   - `travel_cost` drops **`8,303.75 → 7,865.00` (`-438.75`)** (`64.6%` of total savings).
   - `wash_cost` drops **`2,913.75 → 2,673.75` (`-240.00`)** (`35.4%` of total savings), eliminating **`8.0` C&D wash visits per instance** on average (`97.12 → 89.12` washes at `30.0/wash`).
   - Meanwhile, total trip count rises slightly from **`180.38 → 185.00` (`+4.62` shorter, cleaner trips)** — replacing inefficient chained/high-detour trips with tighter single-wash or zero-wash trips.
2. **Global Cross-Solution & Harvest-Pool Recombination (`51.43%` Replaced Routes):**
   - Across `5` depots, `9` vehicle groups, and `13–18` shared C&D stations (`ws_cap` coupling), local LNS moves mutate only small neighborhoods sequentially and frequently discard strong individual trips generated along suboptimal whole-solution states.
   - Gurobi SP-MILP simultaneously solves exact Set Partitioning over the `3,079–5,949`-column union of: (i) trips from *other* points along HGS's Pareto front (`~15.0%` of the final `StrictDom` solution) and (ii) orphaned trips sitting in `harvested_cols` (`~36.5%` of the final `StrictDom` solution) — closing **`0.0%` pool-relative MIPGap in `93.8 ms – 967.2 ms`**.

---

## 6. Positioning Relative to the Locked Thesis Tier-3 Spine

- **Open-Source `0`-MILP Thesis Spine Unchanged:** `Evo-HGS-LNS-9C` remains the official **Tier-3** baseline in `Ch. 4 §4.5.4` and `Ch. 5 §5.9.2` because it requires **zero commercial solvers** and delivers strong anytime convergence within `4–10 s`.
- **Recommended Tier-3+ Extension (`StrictDom` Matheuristic):** When commercial MILP licensing (`Gurobi WLS`) is available in production dispatch (`n >= 400`, multi-depot feed mills with `13–18` C&D stations), appending a **`1 s` `PostPolish_StrictDom` pass** (`eps = omega_hgs + 1e-4`) acts as a strictly Pareto-improving post-optimizer (**`0.0` risk rise**, **`-4.84%` to `-6.11%`** additional cost reduction).

---

## 7. Threats to Validity & Honest Scientific Boundaries

1. **Pool-Restricted vs. Global Exponential Optimality:** Reported `mip_gap_pct = 0.0%` certifies exact optimality **conditioned on the `3.1k–5.9k` harvested/frontier column pool**, not over the full $O(2^n)$ exponential route space.
2. **Wall-Clock Timer Sensitivity in Heuristic Baselines:** Because `solve_hgs_lns_9c` terminates on wall-clock `T_max`, tiny OS scheduling differences between independent runs alter the last LNS iteration before cutoff (for example, `vrp9_n500_01` reached `12,859.0` at `14.005 s` in Exp A vs. `13,126.0` at `14.001 s` in Audit Part 1 before dropping to `12,859.0` at `18.519 s`). Part 1 therefore strictly compares all five variants paired within the same benchmark process.
3. **Sample Size at `n = 500, 600` & Synthetic Geometry:** `n500` and `n600` each consist of `M = 1` stress instance (tested across `3` seeds in Part 2), generated on synthetic planar coordinates (`generate_largescale_benchmark.py`). Confirming identical margins on real GPS/OSRM enterprise dispatch logs remains future work.
4. **Commercial License Dependency:** Re-running [`run_hgs_gurobi_sp_polish_n400plus.py`](../run_hgs_gurobi_sp_polish_n400plus.py) or [`audit_sp_polish_n400plus_validity.py`](../audit_sp_polish_n400plus_validity.py) requires `gurobipy` with a valid `GRB_LICENSE_FILE` (unrestricted WLS or equivalent); CI continues to run the dependency-free `0`-MILP `test` and `test-large` suites cleanly.

---

## 8. Diagnostic Figures & Reproducibility

![Forensic Audit of Matheuristic Evo-HGS-LNS-9C + Gurobi SP-Polishing](fig_sp_polish_n400_n600_audit.png)

![Pareto Hypervolume & Risk-Ceiling Verification](fig_sp_polish_hv_tradeoff_n400_n600.png)

```bash
# Re-generate plots cleanly from committed CSV/JSON artifacts (requires matplotlib + numpy)
python3 experiments/full_operational_vrp_benchmark/plot_sp_polish_n400plus_analysis.py

# Re-run full Experiment A & Experiment B (requires gurobipy + active Gurobi WLS license + compiled libvrp9c_fast.so)
make -C experiments/full_operational_vrp_benchmark build-fast
GRB_LICENSE_FILE=/path/to/gurobi.lic python3 experiments/full_operational_vrp_benchmark/run_hgs_gurobi_sp_polish_n400plus.py
GRB_LICENSE_FILE=/path/to/gurobi.lic python3 experiments/full_operational_vrp_benchmark/audit_sp_polish_n400plus_validity.py
```
