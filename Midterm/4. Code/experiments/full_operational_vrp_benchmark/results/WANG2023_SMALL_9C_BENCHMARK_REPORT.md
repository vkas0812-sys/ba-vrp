# Wang et al. (2023) Small Exact-Scale Benchmark (#1–#6: `n = 8..13`) on Full 9-Constraint BA-VRP (`G1`–`G9`)

- **Design Alignment:** Mirrors Instances `#1–#6` (`8–13` customers across `R/C/RC` topologies) of Wang et al. (2023, *ESWA* 234, 121035; Fig. 11 & Table 6), upgraded to **Pure Fixed-Station Full 9-Constraint BA-VRP** (`G1`–`G9`, `2` depots, `2–3` fixed active C&D wash stations, heterogeneous 3-class fleet, multi-compartment + backhaul, time windows, GIS zones, `V_small` road bans, multi-trip reloads `t_reload = 30`, SVNS/TFN Late-Defuzzification at $\alpha = 0.80$).
- **Independent Verification:** `100%` of returned Pareto solutions across all `6 × 6` runs passed `validator.validate_pure_vrp_solution(..., defuzz_timing='late')` with zero cost/risk drift.

## Aggregate Summary Across Instances `#1–#6` (`n = 8, 9, 10, 11, 12, 13`)

| Method | Mean Norm HV | Mean Pareto Pts | Total Weakly Dom | Mean Best Cost | Mean Best-Cost Gap | Mean Min $\Omega_{\text{late}}$ | Mean MILP Calls | Mean Time (s) |
|:---|---:|---:|---:|---:|---:|---:|---:|---:|
| `A0-Standard` | 0.4134 | 5.33 | 0 | 494.8 | +0.00% | 16.98 | 8.7 | 0.459 |
| `A0-Lex` | 0.4136 | 5.33 | 0 | 494.8 | +0.00% | 16.98 | 17.2 | 0.836 |
| `A1-Wang2023` | 0.4251 | 27.17 | 0 | 494.8 | +0.00% | 15.29 | 27.8 | 1.557 |
| `A2-Profile-9C` | 0.4251 | 32.67 | 0 | 494.8 | +0.00% | 15.29 | 0.0 | 1.493 |
| `A2-Beam-9C` | 0.4177 | 23.33 | 0 | 495.3 | +0.14% | 16.85 | 23.5 | 0.536 |
| `ALNS-Base-9C` | 0.3944 | 11.17 | 594 | 504.2 | +1.76% | 19.67 | 0.0 | 0.178 |

- **`A2-Profile-9C` vs. `A1-Wang2023` Exactness & Speedup:** `A2-Profile-9C` covers **100% (`6/6`)** of `A1-Wang2023`'s Pareto frontiers across `n = 8..13`, recovers **`+33`** additional dense Pareto points without $\delta$-jump loss, requires **`0.0` MILPs** (vs. `27.8` mean MILPs for `A1-Wang2023`), and runs **`1.04x`** faster on average.

## Per-Instance Breakdown (`#1`–`#6`)

| Instance | $n$ | Topology | Method | Norm HV | Pareto Pts | Best Cost | Cost Gap | Min $\Omega_{\text{late}}$ | MILPs | Time (s) | Validated |
|:---|---:|:---|:---|---:|---:|---:|---:|---:|---:|---:|:---:|
| Instance #1 | 8 | R-Uniform | `A0-Standard` | 0.5747 | 6 | 311.0 | +0.00% | 9.71 | 10 | 0.380 | 6/6 |
| Instance #1 | 8 | R-Uniform | `A0-Lex` | 0.5747 | 6 | 311.0 | +0.00% | 9.71 | 20 | 0.680 | 6/6 |
| Instance #1 | 8 | R-Uniform | `A1-Wang2023` | 0.5872 | 28 | 311.0 | +0.00% | 9.71 | 29 | 1.529 | 28/28 |
| Instance #1 | 8 | R-Uniform | `A2-Profile-9C` | 0.5873 | 33 | 311.0 | +0.00% | 9.67 | 0 | 0.018 | 33/33 |
| Instance #1 | 8 | R-Uniform | `A2-Beam-9C` | 0.5524 | 17 | 313.0 | +0.64% | 17.77 | 17 | 0.436 | 17/17 |
| Instance #1 | 8 | R-Uniform | `ALNS-Base-9C` | 0.5451 | 10 | 311.0 | +0.00% | 18.57 | 0 | 0.148 | 71/71 |
| Instance #2 | 9 | R-Uniform | `A0-Standard` | 0.3668 | 4 | 439.0 | +0.00% | 19.46 | 8 | 0.195 | 4/4 |
| Instance #2 | 9 | R-Uniform | `A0-Lex` | 0.3668 | 4 | 439.0 | +0.00% | 19.46 | 16 | 0.301 | 4/4 |
| Instance #2 | 9 | R-Uniform | `A1-Wang2023` | 0.3760 | 13 | 439.0 | +0.00% | 17.84 | 14 | 0.248 | 13/13 |
| Instance #2 | 9 | R-Uniform | `A2-Profile-9C` | 0.3760 | 14 | 439.0 | +0.00% | 17.84 | 0 | 0.025 | 14/14 |
| Instance #2 | 9 | R-Uniform | `A2-Beam-9C` | 0.3730 | 11 | 439.0 | +0.00% | 17.84 | 11 | 0.224 | 11/11 |
| Instance #2 | 9 | R-Uniform | `ALNS-Base-9C` | 0.3713 | 11 | 439.0 | +0.00% | 18.16 | 0 | 0.122 | 95/95 |
| Instance #3 | 10 | C-Clustered | `A0-Standard` | 0.3054 | 5 | 572.0 | +0.00% | 19.87 | 9 | 0.276 | 5/5 |
| Instance #3 | 10 | C-Clustered | `A0-Lex` | 0.3055 | 5 | 572.0 | +0.00% | 19.87 | 17 | 0.476 | 5/5 |
| Instance #3 | 10 | C-Clustered | `A1-Wang2023` | 0.3128 | 18 | 572.0 | +0.00% | 18.66 | 19 | 0.545 | 18/18 |
| Instance #3 | 10 | C-Clustered | `A2-Profile-9C` | 0.3128 | 18 | 572.0 | +0.00% | 18.66 | 0 | 0.150 | 18/18 |
| Instance #3 | 10 | C-Clustered | `A2-Beam-9C` | 0.3096 | 17 | 573.0 | +0.17% | 19.87 | 17 | 0.424 | 17/17 |
| Instance #3 | 10 | C-Clustered | `ALNS-Base-9C` | 0.2830 | 8 | 581.0 | +1.57% | 20.93 | 0 | 0.144 | 64/64 |
| Instance #4 | 11 | C-Clustered | `A0-Standard` | 0.3682 | 5 | 498.0 | +0.00% | 19.17 | 8 | 0.340 | 5/5 |
| Instance #4 | 11 | C-Clustered | `A0-Lex` | 0.3690 | 5 | 498.0 | +0.00% | 19.17 | 16 | 0.629 | 5/5 |
| Instance #4 | 11 | C-Clustered | `A1-Wang2023` | 0.3780 | 16 | 498.0 | +0.00% | 17.46 | 16 | 0.763 | 16/16 |
| Instance #4 | 11 | C-Clustered | `A2-Profile-9C` | 0.3780 | 16 | 498.0 | +0.00% | 17.46 | 0 | 0.340 | 16/16 |
| Instance #4 | 11 | C-Clustered | `A2-Beam-9C` | 0.3771 | 18 | 498.0 | +0.00% | 17.46 | 18 | 0.496 | 18/18 |
| Instance #4 | 11 | C-Clustered | `ALNS-Base-9C` | 0.3575 | 10 | 525.0 | +5.42% | 18.96 | 0 | 0.167 | 117/117 |
| Instance #5 | 12 | RC-Mixed | `A0-Standard` | 0.3465 | 5 | 585.0 | +0.00% | 18.68 | 8 | 1.278 | 5/5 |
| Instance #5 | 12 | RC-Mixed | `A0-Lex` | 0.3466 | 5 | 585.0 | +0.00% | 18.68 | 16 | 2.161 | 5/5 |
| Instance #5 | 12 | RC-Mixed | `A1-Wang2023` | 0.3586 | 26 | 585.0 | +0.00% | 15.81 | 26 | 4.640 | 26/26 |
| Instance #5 | 12 | RC-Mixed | `A2-Profile-9C` | 0.3586 | 34 | 585.0 | +0.00% | 15.81 | 0 | 3.906 | 34/34 |
| Instance #5 | 12 | RC-Mixed | `A2-Beam-9C` | 0.3580 | 26 | 585.0 | +0.00% | 15.81 | 26 | 0.679 | 26/26 |
| Instance #5 | 12 | RC-Mixed | `ALNS-Base-9C` | 0.3483 | 15 | 585.0 | +0.00% | 17.47 | 0 | 0.197 | 152/152 |
| Instance #6 | 13 | RC-Mixed | `A0-Standard` | 0.5190 | 7 | 564.0 | +0.00% | 14.99 | 9 | 0.287 | 7/7 |
| Instance #6 | 13 | RC-Mixed | `A0-Lex` | 0.5190 | 7 | 564.0 | +0.00% | 14.99 | 18 | 0.769 | 7/7 |
| Instance #6 | 13 | RC-Mixed | `A1-Wang2023` | 0.5378 | 62 | 564.0 | +0.00% | 12.28 | 63 | 1.617 | 62/62 |
| Instance #6 | 13 | RC-Mixed | `A2-Profile-9C` | 0.5378 | 81 | 564.0 | +0.00% | 12.28 | 0 | 4.517 | 81/81 |
| Instance #6 | 13 | RC-Mixed | `A2-Beam-9C` | 0.5358 | 51 | 564.0 | +0.00% | 12.36 | 52 | 0.955 | 51/51 |
| Instance #6 | 13 | RC-Mixed | `ALNS-Base-9C` | 0.4612 | 13 | 584.0 | +3.55% | 23.95 | 0 | 0.288 | 162/162 |

## Frontier Visualization

![Pareto frontiers across Instances #1-#6 (n=8..13) on full 9-constraint BA-VRP](fig_wang2023_small_9c_frontiers.png)
