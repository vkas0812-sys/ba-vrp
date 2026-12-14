# Large-Scale Pure VRP (`n = 100..400`, 9C + Late-Defuzz) Research Loop Log

- **Validation Split (`M = 10`):** `3 n100 + 3 n200 + 2 n300 + 2 n400` (`ZERO test leakage`)
- **Equal Time Budgets:** `n100=4.0s, n200=6.0s, n300=8.0s, n400=10.0s` | **Validator:** `100%` independent `validator.py` verification
- **Fixed Val HV Reference Point:** `(1.15 * WitnessCost, 65.0)` per instance across all loops.

## Phase 0 — Equal-Time Baseline on `10 val`

| Method | Val Mean Norm HV | Best Cost | Min Omega_late | Pareto Pts | Outsourced Trips | MILP Calls | Time (s) |
|:---|---:|---:|---:|---:|---:|---:|---:|
| `Witness-Base` | 0.03064 | 9934.1 | 49.63 | 1.30 | 0.0 | 0.0 | 0.000 |
| `ALNS-Base-9C` | 0.06416 | 7419.1 | 45.07 | 9.50 | 0.0 | 0.0 | 6.919 |
| `A2-Beam-9C` | 0.17990 | 5863.8 | 20.23 | 9.90 | 0.0 | 10.3 | 6.511 |

## Loop 1 — C++17 Delta Cache, Outsourced Fleet Compression & Biosecurity VND (`10 val`)

| Method | Val Mean Norm HV | Best Cost | Min Omega_late | Pareto Pts | Outsourced Trips | MILP Calls | Time (s) |
|:---|---:|---:|---:|---:|---:|---:|---:|
| `L1-FastCache` | 0.10866 | 7226.9 | 32.75 | 17.50 | 0.0 | 0.0 | 6.621 |
| `L1-FleetCompress` | 0.11531 | 6708.2 | 31.15 | 16.70 | 0.0 | 0.0 | 6.653 |
| `L1-FullVND` | 0.16760 | 5926.6 | 21.64 | 17.80 | 0.0 | 0.0 | 6.609 |

## Loop 2 — Adaptive HV-Gap Targeting, Bottleneck Ruin & Set-Cover Crossover (`10 val`)

| Method | Val Mean Norm HV | Best Cost | Min Omega_late | Pareto Pts | Outsourced Trips | MILP Calls | Time (s) |
|:---|---:|---:|---:|---:|---:|---:|---:|
| `L2-AdaptiveHV` | 0.16126 | 5840.7 | 21.26 | 40.80 | 0.0 | 0.0 | 6.604 |
| `L2-HGS-LNS-9C` | 0.16075 | 5816.5 | 20.74 | 44.20 | 0.0 | 0.0 | 6.602 |

## Track 3A — Structural Evolution `Evo-HGS-LNS-9C` (`10 train / 10 val`, 2-seed Val Selection)

- **Selected Champion:** `Evo-G3-Cross` $\to$ frozen as `Evo-HGS-LNS-9C` (wall time `1136.1 s`)
- **Genome Highlights:** `destroy_scale_mode=linear_capped`, `destroy_coeff=1.333`, `k_nn=21`, `vnd_mode=touched_plus_bottleneck`, `vnd_max_inter_moves=22`, `crossover_period=6`, `bottleneck_ruin_prob=0.162`

| Candidate | Val Mean Norm HV (2 seeds) | Best Cost | Min Omega_late | Pareto Pts | Outsourced Trips | Time (s) |
|:---|---:|---:|---:|---:|---:|---:|
| `Evo-G3-Cross` | 0.16711 | 5982.4 | 20.35 | 22.60 | 0.0 | 6.611 |
| `Evo-G2-MutB` | 0.16706 | 5988.6 | 20.88 | 23.60 | 0.0 | 6.624 |
| `Evo-G3-MutC` | 0.16621 | 5957.9 | 20.66 | 23.45 | 0.0 | 6.619 |
| `HGS-Base` | 0.16304 | 5813.4 | 20.62 | 42.85 | 0.0 | 6.606 |

## Track 3B — Corridor Matheuristic `Corridor-A2-LNS-9C` Calibration (`10 val`)

- **Selected Config:** `Corr-K28-Hybrid` $\to$ frozen as `Corridor-A2-LNS-9C` (`K_sub=28`, `mode=hybrid_bottleneck_spatial`, `sp_milp_cap=0.2s`)

| Config | Val Mean Norm HV | Best Cost | Min Omega_late | Pareto Pts | Outsourced Trips | MILP Calls | Time (s) |
|:---|---:|---:|---:|---:|---:|---:|---:|
| `Corr-K28-Hybrid` | 0.18250 | 7111.3 | 18.68 | 24.00 | 0.0 | 102.5 | 6.561 |
| `Corr-K28-Spatial` | 0.18168 | 7027.2 | 18.75 | 20.70 | 0.0 | 90.6 | 6.540 |
| `Corr-K48-Hybrid` | 0.17576 | 7074.9 | 19.18 | 15.20 | 0.0 | 49.0 | 6.574 |
| `Corr-K38-Hybrid` | 0.17217 | 7104.8 | 19.00 | 16.80 | 0.0 | 59.2 | 6.584 |

