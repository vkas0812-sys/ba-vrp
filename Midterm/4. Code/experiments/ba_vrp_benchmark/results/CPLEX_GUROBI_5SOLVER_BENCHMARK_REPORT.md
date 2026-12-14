# Five-Solver Exact Comparison Report: `A2-Profile` vs. `HiGHS`, `Gurobi 14.0.0`, and `IBM CPLEX 22.2.0`

All solvers were executed strictly single-threaded (`Threads = 1`; `OMP_NUM_THREADS=1`) on frozen repository instances (`scaling_suite/`): `A2-Profile (V0)`, `A2-Profile (PR #49 SplitMix64 + Delta)`, `HiGHS (SciPy)`, **`Gurobi 14.0.0`** (Free `<= 2,000` vars), and **`IBM CPLEX 22.2.0.0`** (Community Edition ARM64 `<= 1,000` vars).

**Reproduction Commands:**
```bash
# Requires compiled bavrp_profile_gen_bin + optional gurobipy & IBM CPLEX Python API
make -C experiments/ba_vrp_benchmark cplex-gurobi
python3 experiments/ba_vrp_benchmark/run_cplex_gurobi_5solver_benchmark.py --skip-commercial --dry-run-ci
```

---

## Part 1 — Layer 2: 2-Index Arc-Flow MILP (`20` Cases Across `n = 12, 16` × $\varepsilon \in \{50, 20\}$, `TL = 15 s/pt`)

All `20/20` cases have `252–449` variables and `449–828` constraints, fitting 100% inside both commercial licenses without variable limits:

| Cohort / Statistic | `A2-Profile PR #49` *(Full Pareto Front)* | `HiGHS` *(1 pt $\varepsilon$)* | **`Gurobi 14.0.0`** *(1 pt $\varepsilon$)* | **`IBM CPLEX 22.2.0`** *(1 pt $\varepsilon$)* |
| :--- | :---: | :---: | :---: | :---: |
| **`n = 12` (`12` cases, median)** | **`0.0167 s`** *(all `8–11` pts)* | `2.442 s` (`10/12` cert) | **`0.726 s`** (`11/12` cert) | **`0.895 s`** (**`12/12` cert**) |
| **`n = 16` (`8` cases, median)** | **`3.034 s`** *(all `10–17` pts)* | `15.005 s` (`3/8` cert) | **`6.134 s`** (`6/8` cert) | **`7.327 s`** (`5/8` cert) |
| **`n = 16` (`6` feasible only, median)** | **`3.034 s`** *(all `10–17` pts)* | `15.006 s` (`1/6` cert) | **`11.017 s`** (`4/6` cert) | **`11.777 s`** (`3/6` cert) |
| **Certified `0.00%` (`out of 20`)** | **`20/20`** (`0` contradictions) | `13/20` (`0` contradictions) | **`17/20`** (`0` contradictions) | **`17/20`** (`0` contradictions) |

- **Independent Commercial Certification (`18/20` = `90%` Union):** **`Gurobi 14.0.0 ∪ IBM CPLEX 22.2.0`** independently certify `18/20` cases to exact `0.00%` agreement with `A2-Profile` and `0` dual-bound contradictions (notably, CPLEX closes `ba_n12_s10 ε=20` in `9.502 s` / `30,357` nodes where both HiGHS and Gurobi hit the `15.0 s` cap, while Gurobi closes `ba_n16_s02 ε=20` in `14.059 s` where CPLEX hits `15.0 s`; both hard feasible cases `ba_n16_s04` and `ba_n16_s06` at $\varepsilon = 50$ time out at `15.0 s` across HiGHS, Gurobi, and CPLEX).
- **Speedup:** `A2-Profile PR #49` computes the *entire* `8–11`-point Pareto frontier on `n = 12` **`43.5×` faster than Gurobi 14.0** and **`53.6×` faster than IBM CPLEX 22.2** solving a single $\varepsilon$-breakpoint (`3.6×` and `3.9×` faster than feasible Gurobi/CPLEX single points on `n = 16`).

---

## Part 2 — Layer 3: Exact Set-Partitioning MILP Full Pareto Sweep (`10/10` `n = 12`, `99` Breakpoints)

Evaluated over the identical `A2-Profile` skyline column pool (`1,505–1,902` routes):

| Solver (`Threads = 1`) | Exact Front Match | Median Join / Pure `solve()` | Median Total Sweep | `A2-PR49` Speedup |
| :--- | :---: | ---: | ---: | :---: |
| **`A2-Profile (PR #49)`** | **`10/10` (`99/99` pts)** | **`28.75 ms`** | **`30.8 ms`** *(incl. Pricing)* | Baseline (`1.00×`) |
| `A2-Profile (V0)` | `10/10` (`99/99` pts) | `30.20 ms` | `32.4 ms` | `1.05×` |
| **`Gurobi 14.0.0` (SP-MILP)** | **`10/10` (`99/99` pts)** | `198.08 ms` | `294.88 ms` | **`6.65×` (pure) / `9.76×` (total)** (`10/10` wins) |
| `HiGHS` (SP-MILP) | `10/10` (`99/99` pts) | `736.36 ms` | `845.1 ms` | **`25.6×` (pure)** |
| `IBM CPLEX 22.2.0` (`<= 1,000` cols) | `100%` exact on eligible step | `12.39 ms` vs. Gurobi `11.61 ms` | *(CE `<= 1,000`-var cap on larger steps)* | Near-identical to Gurobi (`~1.07×`) |

---

## Part 3 — PR #49 Invariance & Speedup Across All `10/10` `n = 16` Instances (`n16_v0_vs_pr49`)

Across `10/10` loose-slack (`Δ >= Q`) `ba_n16_s01..10` instances, PR #49 (`SplitMix64Hash` + exact fleet-slack $\Delta$-pruning) preserves `100%` exact frontier agreement with zero unintended route loss while providing a consistent **`1.05×` median speedup** (`3,308.14 ms -> 3,189.17 ms`).

*Data files:* [`layer2_arc_5solvers_cplex_gurobi.csv`](layer2_arc_5solvers_cplex_gurobi.csv), [`layer3_sp_n12_5solvers_cplex_gurobi.csv`](layer3_sp_n12_5solvers_cplex_gurobi.csv), and [`cplex_gurobi_5solver_summary.json`](cplex_gurobi_5solver_summary.json).
