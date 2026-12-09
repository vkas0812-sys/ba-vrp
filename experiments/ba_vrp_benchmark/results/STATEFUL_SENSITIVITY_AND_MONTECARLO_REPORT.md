# Stateful Sensitivity Analysis & Monte Carlo Stress-Testing Report (`BA-VRP`)

Generated automatically by `run_stateful_sensitivity_montecarlo.py` in `46.3 s` ($N_{\text{MC}} = 5,000$ draws per policy/regime, seed `20261209`).

## Part 1 — Stateful Biosecurity Sensitivity (`ba_n12_s01`, Pre-Defuzz vs. In-Solver Fuzzy at $\alpha = 0.80$)

| Study | Parameter | Value | $\varepsilon$ | Pre Cost | Pre Claimed $\Omega$ | Pre True Eff. $\Omega$ | False Feas? | In-Solver Cost | In-Solver Eff. $\Omega$ | TFN Spread $(\Omega_R - \Omega_M)$ |
| :--- | :--- | :---: | :---: | ---: | ---: | ---: | :---: | ---: | ---: | ---: |
| `S1_decay_lambda` | `lambda` | `0.001` | 50 | 634 | 43.685 | 44.546 | `False` | 634 | 44.546 | 23.747 |
| `S1_decay_lambda` | `lambda` | `0.001` | 25 | 706 | 24.786 | 25.382 | `True` | 717 | 24.805 | 18.175 |
| `S1_decay_lambda` | `lambda` | `0.003` | 50 | 634 | 41.997 | 43.044 | `False` | 634 | 43.044 | 23.07 |
| `S1_decay_lambda` | `lambda` | `0.003` | 25 | 696 | 23.671 | 24.242 | `False` | 696 | 24.242 | 17.785 |
| `S1_decay_lambda` | `lambda` | `0.005` | 50 | 634 | 40.424 | 41.607 | `False` | 634 | 41.607 | 22.454 |
| `S1_decay_lambda` | `lambda` | `0.005` | 25 | 696 | 22.606 | 23.154 | `False` | 696 | 23.154 | 17.016 |
| `S1_decay_lambda` | `lambda` | `0.010` | 50 | 634 | 36.922 | 38.273 | `False` | 634 | 38.273 | 21.131 |
| `S1_decay_lambda` | `lambda` | `0.010` | 25 | 693 | 23.394 | 24.653 | `False` | 693 | 24.653 | 15.276 |
| `S1_decay_lambda` | `lambda` | `0.020` | 50 | 617 | 49.792 | 50.013 | `True` | 618 | 47.323 | 23.082 |
| `S1_decay_lambda` | `lambda` | `0.020` | 25 | 659 | 21.298 | 21.496 | `False` | 659 | 21.496 | 9.435 |
| `S2_wash_residual_shift` | `delta_shift` | `-0.10` | 50 | 634 | 40.424 | 41.607 | `False` | 634 | 41.607 | 22.454 |
| `S2_wash_residual_shift` | `delta_shift` | `-0.10` | 25 | 696 | 22.606 | 23.154 | `False` | 696 | 23.154 | 17.016 |
| `S2_wash_residual_shift` | `delta_shift` | `-0.05` | 50 | 634 | 40.424 | 41.607 | `False` | 634 | 41.607 | 22.454 |
| `S2_wash_residual_shift` | `delta_shift` | `-0.05` | 25 | 696 | 22.606 | 23.154 | `False` | 696 | 23.154 | 17.016 |
| `S2_wash_residual_shift` | `delta_shift` | `+0.00` | 50 | 634 | 40.424 | 41.607 | `False` | 634 | 41.607 | 22.454 |
| `S2_wash_residual_shift` | `delta_shift` | `+0.00` | 25 | 696 | 22.606 | 23.154 | `False` | 696 | 23.154 | 17.016 |
| `S2_wash_residual_shift` | `delta_shift` | `+0.05` | 50 | 634 | 40.424 | 41.607 | `False` | 634 | 41.607 | 22.454 |
| `S2_wash_residual_shift` | `delta_shift` | `+0.05` | 25 | 696 | 22.606 | 23.154 | `False` | 696 | 23.154 | 17.016 |
| `S2_wash_residual_shift` | `delta_shift` | `+0.10` | 50 | 634 | 40.424 | 41.607 | `False` | 634 | 41.607 | 22.454 |
| `S2_wash_residual_shift` | `delta_shift` | `+0.10` | 25 | 696 | 24.611 | 25.29 | `True` | 697 | 24.907 | 12.428 |
| `S2_wash_residual_shift` | `delta_shift` | `+0.15` | 50 | 634 | 40.424 | 41.607 | `False` | 634 | 41.607 | 22.454 |
| `S2_wash_residual_shift` | `delta_shift` | `+0.15` | 25 | 759 | 24.51 | 25.527 | `True` | 780 | 24.476 | 16.046 |
| `S3_tfn_spread_kappa` | `kappa` | `0.0` | 50 | 634 | 37.117 | 37.117 | `False` | 634 | 37.117 | — |
| `S3_tfn_spread_kappa` | `kappa` | `0.0` | 35 | 666 | 33.047 | 33.047 | `False` | 666 | 33.047 | — |
| `S3_tfn_spread_kappa` | `kappa` | `0.0` | 25 | 696 | 19.751 | 19.751 | `False` | 696 | 19.751 | — |
| `S3_tfn_spread_kappa` | `kappa` | `0.0` | 20 | 696 | 19.751 | 19.751 | `False` | 696 | 19.751 | — |
| `S3_tfn_spread_kappa` | `kappa` | `0.5` | 50 | 634 | 38.32 | 39.163 | `False` | 634 | 39.163 | 10.23 |
| `S3_tfn_spread_kappa` | `kappa` | `0.5` | 35 | 666 | 34.159 | 34.159 | `False` | 666 | 34.159 | 5.558 |
| `S3_tfn_spread_kappa` | `kappa` | `0.5` | 25 | 696 | 21.146 | 21.278 | `False` | 696 | 21.278 | 7.635 |
| `S3_tfn_spread_kappa` | `kappa` | `0.5` | 20 | 697 | 18.883 | 18.97 | `False` | 697 | 18.97 | 6.574 |
| `S3_tfn_spread_kappa` | `kappa` | `1.0` | 50 | 634 | 40.424 | 41.607 | `False` | 634 | 41.607 | 22.454 |
| `S3_tfn_spread_kappa` | `kappa` | `1.0` | 35 | 674 | 33.256 | 33.64 | `False` | 674 | 33.64 | 13.438 |
| `S3_tfn_spread_kappa` | `kappa` | `1.0` | 25 | 696 | 22.606 | 23.154 | `False` | 696 | 23.154 | 17.016 |
| `S3_tfn_spread_kappa` | `kappa` | `1.0` | 20 | 724 | 19.413 | 19.885 | `False` | 724 | 19.885 | 14.65 |
| `S3_tfn_spread_kappa` | `kappa` | `1.5` | 50 | 634 | 42.321 | 43.633 | `False` | 634 | 43.633 | 32.582 |
| `S3_tfn_spread_kappa` | `kappa` | `1.5` | 35 | 674 | 34.408 | 35.253 | `True` | 678 | 34.408 | 17.275 |
| `S3_tfn_spread_kappa` | `kappa` | `1.5` | 25 | 696 | 24.08 | 25.333 | `True` | 697 | 22.17 | 22.574 |
| `S3_tfn_spread_kappa` | `kappa` | `1.5` | 20 | 736 | 19.761 | 20.501 | `True` | 756 | 19.226 | 15.875 |
| `S3_tfn_spread_kappa` | `kappa` | `2.0` | 50 | 634 | 43.729 | 44.856 | `False` | 634 | 44.856 | 38.695 |
| `S3_tfn_spread_kappa` | `kappa` | `2.0` | 35 | 679 | 34.334 | 35.261 | `True` | 693 | 34.198 | 31.654 |
| `S3_tfn_spread_kappa` | `kappa` | `2.0` | 25 | 697 | 22.5 | 23.693 | `False` | 697 | 23.693 | 30.193 |
| `S3_tfn_spread_kappa` | `kappa` | `2.0` | 20 | 756 | 19.777 | 20.44 | `True` | 778 | 19.819 | 18.839 |

## Part 1B — Full Chapter 4 `(G1)–(G9)` Operational Sensitivity (`S4: c_wash x ws_cap`, `S5: t_reload x tw_scale`)

| Study | Param A | Param B | $\varepsilon$ | Feasible | Total Cost | Eff. $\Omega$ | Trips | Trucks | Washes |
| :--- | :--- | :--- | :---: | :---: | ---: | ---: | :---: | :---: | :---: |
| `S4_cwash_wscap` | `c_wash=0` | `ws_cap=1` | 50 | `True` | 357 | 49.258 | 8 | 3 | 4 |
| `S4_cwash_wscap` | `c_wash=0` | `ws_cap=1` | 25 | `False` | INFEASIBLE | — | — | — | — |
| `S4_cwash_wscap` | `c_wash=0` | `ws_cap=2` | 50 | `True` | 337 | 40.225 | 7 | 3 | 5 |
| `S4_cwash_wscap` | `c_wash=0` | `ws_cap=2` | 25 | `True` | 371 | 20.012 | 7 | 3 | 8 |
| `S4_cwash_wscap` | `c_wash=0` | `ws_cap=3` | 50 | `True` | 335 | 49.258 | 8 | 3 | 4 |
| `S4_cwash_wscap` | `c_wash=0` | `ws_cap=3` | 25 | `True` | 358 | 20.012 | 7 | 3 | 9 |
| `S4_cwash_wscap` | `c_wash=0` | `ws_cap=4` | 50 | `True` | 335 | 49.258 | 8 | 3 | 4 |
| `S4_cwash_wscap` | `c_wash=0` | `ws_cap=4` | 25 | `True` | 358 | 19.504 | 8 | 3 | 9 |
| `S4_cwash_wscap` | `c_wash=15` | `ws_cap=1` | 50 | `True` | 417 | 49.258 | 8 | 3 | 4 |
| `S4_cwash_wscap` | `c_wash=15` | `ws_cap=1` | 25 | `False` | INFEASIBLE | — | — | — | — |
| `S4_cwash_wscap` | `c_wash=15` | `ws_cap=2` | 50 | `True` | 397 | 49.258 | 8 | 3 | 4 |
| `S4_cwash_wscap` | `c_wash=15` | `ws_cap=2` | 25 | `True` | 491 | 20.012 | 7 | 3 | 8 |
| `S4_cwash_wscap` | `c_wash=15` | `ws_cap=3` | 50 | `True` | 395 | 49.258 | 8 | 3 | 4 |
| `S4_cwash_wscap` | `c_wash=15` | `ws_cap=3` | 25 | `True` | 482 | 20.012 | 7 | 3 | 8 |
| `S4_cwash_wscap` | `c_wash=15` | `ws_cap=4` | 50 | `True` | 395 | 49.258 | 8 | 3 | 4 |
| `S4_cwash_wscap` | `c_wash=15` | `ws_cap=4` | 25 | `True` | 482 | 20.012 | 7 | 3 | 8 |
| `S4_cwash_wscap` | `c_wash=30` | `ws_cap=1` | 50 | `True` | 477 | 49.258 | 8 | 3 | 4 |
| `S4_cwash_wscap` | `c_wash=30` | `ws_cap=1` | 25 | `False` | INFEASIBLE | — | — | — | — |
| `S4_cwash_wscap` | `c_wash=30` | `ws_cap=2` | 50 | `True` | 457 | 49.258 | 8 | 3 | 4 |
| `S4_cwash_wscap` | `c_wash=30` | `ws_cap=2` | 25 | `True` | 607 | 23.466 | 7 | 4 | 7 |
| `S4_cwash_wscap` | `c_wash=30` | `ws_cap=3` | 50 | `True` | 455 | 49.258 | 8 | 3 | 4 |
| `S4_cwash_wscap` | `c_wash=30` | `ws_cap=3` | 25 | `True` | 600 | 23.466 | 7 | 4 | 7 |
| `S4_cwash_wscap` | `c_wash=30` | `ws_cap=4` | 50 | `True` | 455 | 49.258 | 8 | 3 | 4 |
| `S4_cwash_wscap` | `c_wash=30` | `ws_cap=4` | 25 | `True` | 600 | 23.466 | 7 | 4 | 7 |
| `S4_cwash_wscap` | `c_wash=60` | `ws_cap=1` | 50 | `True` | 597 | 49.258 | 8 | 3 | 4 |
| `S4_cwash_wscap` | `c_wash=60` | `ws_cap=1` | 25 | `False` | INFEASIBLE | — | — | — | — |
| `S4_cwash_wscap` | `c_wash=60` | `ws_cap=2` | 50 | `True` | 577 | 49.258 | 8 | 3 | 4 |
| `S4_cwash_wscap` | `c_wash=60` | `ws_cap=2` | 25 | `True` | 817 | 23.466 | 7 | 4 | 7 |
| `S4_cwash_wscap` | `c_wash=60` | `ws_cap=3` | 50 | `True` | 575 | 49.258 | 8 | 3 | 4 |
| `S4_cwash_wscap` | `c_wash=60` | `ws_cap=3` | 25 | `True` | 810 | 23.466 | 7 | 4 | 7 |
| `S4_cwash_wscap` | `c_wash=60` | `ws_cap=4` | 50 | `True` | 575 | 49.258 | 8 | 3 | 4 |
| `S4_cwash_wscap` | `c_wash=60` | `ws_cap=4` | 25 | `True` | 810 | 23.466 | 7 | 4 | 7 |
| `S4_cwash_wscap` | `c_wash=100` | `ws_cap=1` | 50 | `True` | 757 | 49.258 | 8 | 3 | 4 |
| `S4_cwash_wscap` | `c_wash=100` | `ws_cap=1` | 25 | `False` | INFEASIBLE | — | — | — | — |
| `S4_cwash_wscap` | `c_wash=100` | `ws_cap=2` | 50 | `True` | 737 | 49.258 | 8 | 3 | 4 |
| `S4_cwash_wscap` | `c_wash=100` | `ws_cap=2` | 25 | `True` | 1097 | 23.466 | 7 | 4 | 7 |
| `S4_cwash_wscap` | `c_wash=100` | `ws_cap=3` | 50 | `True` | 735 | 49.258 | 8 | 3 | 4 |
| `S4_cwash_wscap` | `c_wash=100` | `ws_cap=3` | 25 | `True` | 1090 | 23.466 | 7 | 4 | 7 |
| `S4_cwash_wscap` | `c_wash=100` | `ws_cap=4` | 50 | `True` | 735 | 49.258 | 8 | 3 | 4 |
| `S4_cwash_wscap` | `c_wash=100` | `ws_cap=4` | 25 | `True` | 1090 | 23.466 | 7 | 4 | 7 |
| `S5_reload_tw` | `tw_scale=0.75` | `t_reload=0` | 50 | `True` | 455 | 49.258 | 8 | 3 | 4 |
| `S5_reload_tw` | `tw_scale=0.75` | `t_reload=0` | 25 | `True` | 600 | 23.466 | 7 | 4 | 7 |
| `S5_reload_tw` | `tw_scale=0.75` | `t_reload=15` | 50 | `True` | 455 | 49.258 | 8 | 4 | 4 |
| `S5_reload_tw` | `tw_scale=0.75` | `t_reload=15` | 25 | `True` | 600 | 23.466 | 7 | 4 | 7 |
| `S5_reload_tw` | `tw_scale=0.75` | `t_reload=30` | 50 | `True` | 455 | 49.258 | 8 | 4 | 4 |
| `S5_reload_tw` | `tw_scale=0.75` | `t_reload=30` | 25 | `True` | 600 | 23.466 | 7 | 5 | 7 |
| `S5_reload_tw` | `tw_scale=0.75` | `t_reload=45` | 50 | `True` | 455 | 49.258 | 8 | 4 | 4 |
| `S5_reload_tw` | `tw_scale=0.75` | `t_reload=45` | 25 | `True` | 600 | 23.466 | 7 | 5 | 7 |
| `S5_reload_tw` | `tw_scale=0.75` | `t_reload=60` | 50 | `True` | 455 | 49.258 | 8 | 4 | 4 |
| `S5_reload_tw` | `tw_scale=0.75` | `t_reload=60` | 25 | `True` | 600 | 23.466 | 7 | 5 | 7 |
| `S5_reload_tw` | `tw_scale=1.00` | `t_reload=0` | 50 | `True` | 455 | 49.258 | 8 | 3 | 4 |
| `S5_reload_tw` | `tw_scale=1.00` | `t_reload=0` | 25 | `True` | 600 | 23.466 | 7 | 4 | 7 |
| `S5_reload_tw` | `tw_scale=1.00` | `t_reload=15` | 50 | `True` | 455 | 49.258 | 8 | 3 | 4 |
| `S5_reload_tw` | `tw_scale=1.00` | `t_reload=15` | 25 | `True` | 600 | 23.466 | 7 | 4 | 7 |
| `S5_reload_tw` | `tw_scale=1.00` | `t_reload=30` | 50 | `True` | 455 | 49.258 | 8 | 3 | 4 |
| `S5_reload_tw` | `tw_scale=1.00` | `t_reload=30` | 25 | `True` | 600 | 23.466 | 7 | 4 | 7 |
| `S5_reload_tw` | `tw_scale=1.00` | `t_reload=45` | 50 | `True` | 455 | 49.258 | 8 | 4 | 4 |
| `S5_reload_tw` | `tw_scale=1.00` | `t_reload=45` | 25 | `True` | 600 | 23.466 | 7 | 4 | 7 |
| `S5_reload_tw` | `tw_scale=1.00` | `t_reload=60` | 50 | `True` | 455 | 49.258 | 8 | 4 | 4 |
| `S5_reload_tw` | `tw_scale=1.00` | `t_reload=60` | 25 | `True` | 600 | 23.466 | 7 | 4 | 7 |
| `S5_reload_tw` | `tw_scale=1.25` | `t_reload=0` | 50 | `True` | 455 | 49.258 | 8 | 3 | 4 |
| `S5_reload_tw` | `tw_scale=1.25` | `t_reload=0` | 25 | `True` | 600 | 23.466 | 7 | 2 | 7 |
| `S5_reload_tw` | `tw_scale=1.25` | `t_reload=15` | 50 | `True` | 455 | 49.258 | 8 | 3 | 4 |
| `S5_reload_tw` | `tw_scale=1.25` | `t_reload=15` | 25 | `True` | 600 | 23.466 | 7 | 4 | 7 |
| `S5_reload_tw` | `tw_scale=1.25` | `t_reload=30` | 50 | `True` | 455 | 49.258 | 8 | 3 | 4 |
| `S5_reload_tw` | `tw_scale=1.25` | `t_reload=30` | 25 | `True` | 600 | 23.466 | 7 | 4 | 7 |
| `S5_reload_tw` | `tw_scale=1.25` | `t_reload=45` | 50 | `True` | 455 | 49.258 | 8 | 3 | 4 |
| `S5_reload_tw` | `tw_scale=1.25` | `t_reload=45` | 25 | `True` | 600 | 23.466 | 7 | 4 | 7 |
| `S5_reload_tw` | `tw_scale=1.25` | `t_reload=60` | 50 | `True` | 455 | 49.258 | 8 | 3 | 4 |
| `S5_reload_tw` | `tw_scale=1.25` | `t_reload=60` | 25 | `True` | 600 | 23.466 | 7 | 4 | 7 |

## Part 2A — Stateful Monte Carlo Stress-Test Across `ba_n12_s01..s10` (10-Instance Means, $N_{\text{MC}} = 5,000$)

### Paired Wilcoxon Tests vs. `A2-PreDefuzz_a080` (across all matched `(instance, regime, eps)` cells)

| In-Solver Fuzzy Policy | Paired Cells | Mean Violation $\Delta$ (pp) | Violation Wilcoxon $p$ | Mean $\text{CVaR}_{95}$ $\Delta$ | $\text{CVaR}_{95}$ Wilcoxon $p$ |
| :--- | :---: | ---: | ---: | ---: | ---: |
| `A2-Fuzzy-InSolver_a080` | 90 | -1.69 pp | `1.19e-07` | -0.375 | `2.38e-07` |
| `A2-Fuzzy-InSolver_cr090` | 84 | -42.94 pp | `5.36e-15` | -9.139 | `5.36e-15` |
| `A2-Fuzzy-InSolver_3cut` | 90 | -35.00 pp | `5.46e-16` | -7.059 | `5.46e-16` |

| Stress Regime | $\varepsilon$ | Policy | Mean Cost | Mean $\Omega_{\text{MC}}$ | Mean $P_{95}$ | Mean $\text{CVaR}_{95}$ | Mean $P(\Omega > \varepsilon)$ | Mean $P(\Omega > 50)$ |
| :--- | :---: | :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| `Triangular_LMR` | 50 | `M0_CostOnly` | 435.4 | 85.26 | 85.67 | 85.74 | 100.00% | 100.00% |
| `Triangular_LMR` | 50 | `A2-PreDefuzz_a080` | 561.9 | 45.26 | 51.16 | 52.71 | 15.07% | 15.07% |
| `Triangular_LMR` | 50 | `A2-Fuzzy-InSolver_a080` | 565.1 | 45.16 | 51.03 | 52.55 | 13.97% | 13.97% |
| `Triangular_LMR` | 50 | `A2-Fuzzy-InSolver_cr090` | 583.2 | 35.27 | 41.22 | 42.39 | 0.10% | 0.10% |
| `Triangular_LMR` | 50 | `A2-Fuzzy-InSolver_3cut` | 580.2 | 36.98 | 42.92 | 44.06 | 0.12% | 0.12% |
| `Triangular_LMR` | 25 | `M0_CostOnly` | 435.4 | 85.26 | 85.67 | 85.74 | 100.00% | 100.00% |
| `Triangular_LMR` | 25 | `A2-PreDefuzz_a080` | 621.4 | 23.26 | 27.73 | 29.06 | 26.07% | 0.00% |
| `Triangular_LMR` | 25 | `A2-Fuzzy-InSolver_a080` | 623.7 | 23.17 | 27.63 | 28.95 | 24.67% | 0.00% |
| `Triangular_LMR` | 25 | `A2-Fuzzy-InSolver_cr090` | 699.6 | 17.88 | 21.58 | 22.39 | 0.01% | 0.00% |
| `Triangular_LMR` | 25 | `A2-Fuzzy-InSolver_3cut` | 680.9 | 18.73 | 22.48 | 23.36 | 0.55% | 0.00% |
| `Triangular_LMR` | 20 | `M0_CostOnly` | 435.4 | 85.26 | 85.67 | 85.74 | 100.00% | 100.00% |
| `Triangular_LMR` | 20 | `A2-PreDefuzz_a080` | 672.8 | 19.17 | 23.00 | 23.96 | 34.88% | 0.00% |
| `Triangular_LMR` | 20 | `A2-Fuzzy-InSolver_a080` | 678.4 | 18.90 | 22.67 | 23.58 | 30.99% | 0.00% |
| `Triangular_LMR` | 20 | `A2-Fuzzy-InSolver_cr090` | 872.1 | 14.76 | 17.61 | 18.24 | 0.01% | 0.00% |
| `Triangular_LMR` | 20 | `A2-Fuzzy-InSolver_3cut` | 734.0 | 16.87 | 20.21 | 20.91 | 6.68% | 0.00% |
| `Outbreak_RightSkew` | 50 | `M0_CostOnly` | 435.4 | 85.62 | 85.89 | 85.92 | 100.00% | 100.00% |
| `Outbreak_RightSkew` | 50 | `A2-PreDefuzz_a080` | 561.9 | 50.87 | 56.05 | 57.26 | 58.73% | 58.73% |
| `Outbreak_RightSkew` | 50 | `A2-Fuzzy-InSolver_a080` | 565.1 | 50.67 | 55.69 | 56.77 | 57.98% | 57.98% |
| `Outbreak_RightSkew` | 50 | `A2-Fuzzy-InSolver_cr090` | 583.2 | 39.58 | 43.89 | 44.52 | 0.64% | 0.64% |
| `Outbreak_RightSkew` | 50 | `A2-Fuzzy-InSolver_3cut` | 580.2 | 41.27 | 45.54 | 46.13 | 1.51% | 1.51% |
| `Outbreak_RightSkew` | 25 | `M0_CostOnly` | 435.4 | 85.62 | 85.89 | 85.92 | 100.00% | 100.00% |
| `Outbreak_RightSkew` | 25 | `A2-PreDefuzz_a080` | 621.4 | 28.09 | 32.23 | 33.20 | 85.83% | 0.00% |
| `Outbreak_RightSkew` | 25 | `A2-Fuzzy-InSolver_a080` | 623.7 | 28.02 | 32.10 | 33.07 | 85.80% | 0.00% |
| `Outbreak_RightSkew` | 25 | `A2-Fuzzy-InSolver_cr090` | 699.6 | 21.01 | 23.86 | 24.36 | 0.66% | 0.00% |
| `Outbreak_RightSkew` | 25 | `A2-Fuzzy-InSolver_3cut` | 680.9 | 22.08 | 25.01 | 25.60 | 8.28% | 0.00% |
| `Outbreak_RightSkew` | 20 | `M0_CostOnly` | 435.4 | 85.62 | 85.89 | 85.92 | 100.00% | 100.00% |
| `Outbreak_RightSkew` | 20 | `A2-PreDefuzz_a080` | 672.8 | 22.75 | 25.95 | 26.68 | 89.92% | 0.00% |
| `Outbreak_RightSkew` | 20 | `A2-Fuzzy-InSolver_a080` | 678.4 | 22.33 | 25.34 | 25.97 | 86.09% | 0.00% |
| `Outbreak_RightSkew` | 20 | `A2-Fuzzy-InSolver_cr090` | 872.1 | 17.34 | 19.46 | 19.85 | 1.37% | 0.00% |
| `Outbreak_RightSkew` | 20 | `A2-Fuzzy-InSolver_3cut` | 734.0 | 19.81 | 22.24 | 22.66 | 47.92% | 0.00% |
| `Correlated_Shock_r06` | 50 | `M0_CostOnly` | 435.4 | 85.28 | 85.79 | 85.87 | 100.00% | 100.00% |
| `Correlated_Shock_r06` | 50 | `A2-PreDefuzz_a080` | 561.9 | 44.75 | 54.58 | 56.84 | 21.15% | 21.15% |
| `Correlated_Shock_r06` | 50 | `A2-Fuzzy-InSolver_a080` | 565.1 | 44.65 | 54.24 | 56.30 | 20.55% | 20.55% |
| `Correlated_Shock_r06` | 50 | `A2-Fuzzy-InSolver_cr090` | 583.2 | 34.68 | 42.18 | 43.51 | 0.16% | 0.16% |
| `Correlated_Shock_r06` | 50 | `A2-Fuzzy-InSolver_3cut` | 580.2 | 36.46 | 43.84 | 45.10 | 0.47% | 0.47% |
| `Correlated_Shock_r06` | 25 | `M0_CostOnly` | 435.4 | 85.28 | 85.79 | 85.87 | 100.00% | 100.00% |
| `Correlated_Shock_r06` | 25 | `A2-PreDefuzz_a080` | 621.4 | 22.61 | 30.81 | 32.70 | 30.08% | 0.00% |
| `Correlated_Shock_r06` | 25 | `A2-Fuzzy-InSolver_a080` | 623.7 | 22.51 | 30.70 | 32.57 | 29.45% | 0.00% |
| `Correlated_Shock_r06` | 25 | `A2-Fuzzy-InSolver_cr090` | 699.6 | 17.20 | 22.69 | 23.72 | 0.51% | 0.00% |
| `Correlated_Shock_r06` | 25 | `A2-Fuzzy-InSolver_3cut` | 680.9 | 17.99 | 23.84 | 25.01 | 2.73% | 0.00% |
| `Correlated_Shock_r06` | 20 | `M0_CostOnly` | 435.4 | 85.28 | 85.79 | 85.87 | 100.00% | 100.00% |
| `Correlated_Shock_r06` | 20 | `A2-PreDefuzz_a080` | 672.8 | 18.49 | 24.77 | 26.14 | 33.34% | 0.00% |
| `Correlated_Shock_r06` | 20 | `A2-Fuzzy-InSolver_a080` | 678.4 | 18.19 | 24.17 | 25.40 | 30.34% | 0.00% |
| `Correlated_Shock_r06` | 20 | `A2-Fuzzy-InSolver_cr090` | 872.1 | 14.12 | 18.61 | 19.41 | 0.93% | 0.00% |
| `Correlated_Shock_r06` | 20 | `A2-Fuzzy-InSolver_3cut` | 734.0 | 16.19 | 21.26 | 22.17 | 11.83% | 0.00% |

## Part 2B — Stateful Monte Carlo Stress-Test on Full Chapter 4 `(G1)–(G9)` 24-Node Model ($N_{\text{MC}} = 5,000$)

| Stress Regime | $\varepsilon$ | Policy | Cost | Ana. $\Omega$ | Mean $\Omega_{\text{MC}}$ | $P_{95}$ | $\text{CVaR}_{95}$ | $P_{99}$ | $P(\Omega > \varepsilon)$ | $P(\Omega > 50)$ |
| :--- | :---: | :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `Triangular_LMR` | 50 | `M0_CostOnly` | 301 | 85.00 | 85.03 | 85.00 | 85.03 | 86.06 | 100.00% | 100.00% |
| `Triangular_LMR` | 50 | `FullCh4-PreDefuzz_a080` | 455 | 49.51 | 48.28 | 54.32 | 55.70 | 56.73 | 32.00% | 32.00% |
| `Triangular_LMR` | 50 | `FullCh4-InSolver_a080` | 455 | 49.26 | 48.28 | 54.32 | 55.70 | 56.73 | 32.00% | 32.00% |
| `Triangular_LMR` | 50 | `FullCh4-InSolver_cr090` | 474 | 49.60 | 40.71 | 45.86 | 46.71 | 47.29 | 0.00% | 0.00% |
| `Triangular_LMR` | 50 | `FullCh4-InSolver_3cut` | 469 | 49.11 | 40.71 | 45.86 | 46.71 | 47.29 | 0.00% | 0.00% |
| `Outbreak_RightSkew` | 50 | `M0_CostOnly` | 301 | 85.00 | 85.20 | 86.39 | 86.78 | 87.04 | 100.00% | 100.00% |
| `Outbreak_RightSkew` | 50 | `FullCh4-PreDefuzz_a080` | 455 | 49.51 | 53.24 | 57.75 | 58.46 | 58.91 | 85.16% | 85.16% |
| `Outbreak_RightSkew` | 50 | `FullCh4-InSolver_a080` | 455 | 49.26 | 53.24 | 57.75 | 58.46 | 58.91 | 85.16% | 85.16% |
| `Outbreak_RightSkew` | 50 | `FullCh4-InSolver_cr090` | 474 | 49.60 | 44.19 | 47.41 | 47.91 | 48.19 | 0.00% | 0.00% |
| `Outbreak_RightSkew` | 50 | `FullCh4-InSolver_3cut` | 469 | 49.11 | 44.19 | 47.41 | 47.91 | 48.19 | 0.00% | 0.00% |
| `Correlated_Shock_r06` | 50 | `M0_CostOnly` | 301 | 85.00 | 85.04 | 85.00 | 85.04 | 86.45 | 100.00% | 100.00% |
| `Correlated_Shock_r06` | 50 | `FullCh4-PreDefuzz_a080` | 455 | 49.51 | 48.03 | 56.29 | 57.60 | 58.32 | 34.60% | 34.60% |
| `Correlated_Shock_r06` | 50 | `FullCh4-InSolver_a080` | 455 | 49.26 | 48.03 | 56.29 | 57.60 | 58.32 | 34.60% | 34.60% |
| `Correlated_Shock_r06` | 50 | `FullCh4-InSolver_cr090` | 474 | 49.60 | 39.43 | 46.22 | 47.37 | 48.01 | 0.12% | 0.12% |
| `Correlated_Shock_r06` | 50 | `FullCh4-InSolver_3cut` | 469 | 49.11 | 39.43 | 46.22 | 47.37 | 48.01 | 0.12% | 0.12% |
| `Triangular_LMR` | 25 | `M0_CostOnly` | 301 | 85.00 | 85.03 | 85.00 | 85.03 | 86.06 | 100.00% | 100.00% |
| `Triangular_LMR` | 25 | `FullCh4-PreDefuzz_a080` | 600 | 23.07 | 20.82 | 25.95 | 27.31 | 28.08 | 9.44% | 0.00% |
| `Triangular_LMR` | 25 | `FullCh4-InSolver_a080` | 600 | 23.47 | 20.82 | 25.95 | 27.31 | 28.08 | 9.44% | 0.00% |
| `Triangular_LMR` | 25 | `FullCh4-InSolver_cr090` | 664 | 24.95 | 11.71 | 13.74 | 14.56 | 15.12 | 0.00% | 0.00% |
| `Triangular_LMR` | 25 | `FullCh4-InSolver_3cut` | 602 | 24.33 | 11.71 | 13.74 | 14.56 | 15.12 | 0.00% | 0.00% |
| `Outbreak_RightSkew` | 25 | `M0_CostOnly` | 301 | 85.00 | 85.20 | 86.39 | 86.78 | 87.04 | 100.00% | 100.00% |
| `Outbreak_RightSkew` | 25 | `FullCh4-PreDefuzz_a080` | 600 | 23.07 | 25.79 | 30.61 | 31.53 | 32.20 | 60.28% | 0.00% |
| `Outbreak_RightSkew` | 25 | `FullCh4-InSolver_a080` | 600 | 23.47 | 25.79 | 30.61 | 31.53 | 32.20 | 60.28% | 0.00% |
| `Outbreak_RightSkew` | 25 | `FullCh4-InSolver_cr090` | 664 | 24.95 | 14.00 | 16.54 | 17.15 | 17.57 | 0.00% | 0.00% |
| `Outbreak_RightSkew` | 25 | `FullCh4-InSolver_3cut` | 602 | 24.33 | 14.00 | 16.54 | 17.15 | 17.57 | 0.00% | 0.00% |
| `Correlated_Shock_r06` | 25 | `M0_CostOnly` | 301 | 85.00 | 85.04 | 85.00 | 85.04 | 86.45 | 100.00% | 100.00% |
| `Correlated_Shock_r06` | 25 | `FullCh4-PreDefuzz_a080` | 600 | 23.07 | 21.03 | 29.34 | 31.18 | 32.30 | 20.04% | 0.00% |
| `Correlated_Shock_r06` | 25 | `FullCh4-InSolver_a080` | 600 | 23.47 | 21.03 | 29.34 | 31.18 | 32.30 | 20.04% | 0.00% |
| `Correlated_Shock_r06` | 25 | `FullCh4-InSolver_cr090` | 664 | 24.95 | 11.66 | 15.76 | 16.92 | 17.63 | 0.00% | 0.00% |
| `Correlated_Shock_r06` | 25 | `FullCh4-InSolver_3cut` | 602 | 24.33 | 11.66 | 15.76 | 16.92 | 17.63 | 0.00% | 0.00% |
| `Triangular_LMR` | 20 | `M0_CostOnly` | 301 | 85.00 | 85.03 | 85.00 | 85.03 | 86.06 | 100.00% | 100.00% |
| `Triangular_LMR` | 20 | `FullCh4-PreDefuzz_a080` | 602 | 19.90 | 11.71 | 13.74 | 14.56 | 15.12 | 0.00% | 0.00% |
| `Triangular_LMR` | 20 | `FullCh4-InSolver_a080` | 616 | 19.14 | 11.71 | 13.74 | 14.56 | 15.12 | 0.00% | 0.00% |
| `Triangular_LMR` | 20 | `FullCh4-InSolver_cr090` | 764 | 18.20 | 11.44 | 13.17 | 14.06 | 14.67 | 0.00% | 0.00% |
| `Triangular_LMR` | 20 | `FullCh4-InSolver_3cut` | 733 | 19.26 | 11.54 | 13.39 | 14.29 | 14.82 | 0.00% | 0.00% |
| `Outbreak_RightSkew` | 20 | `M0_CostOnly` | 301 | 85.00 | 85.20 | 86.39 | 86.78 | 87.04 | 100.00% | 100.00% |
| `Outbreak_RightSkew` | 20 | `FullCh4-PreDefuzz_a080` | 602 | 19.90 | 14.00 | 16.54 | 17.15 | 17.57 | 0.00% | 0.00% |
| `Outbreak_RightSkew` | 20 | `FullCh4-InSolver_a080` | 616 | 19.14 | 14.00 | 16.54 | 17.15 | 17.57 | 0.00% | 0.00% |
| `Outbreak_RightSkew` | 20 | `FullCh4-InSolver_cr090` | 764 | 18.20 | 13.14 | 15.80 | 16.49 | 16.97 | 0.00% | 0.00% |
| `Outbreak_RightSkew` | 20 | `FullCh4-InSolver_3cut` | 733 | 19.26 | 13.44 | 16.14 | 16.80 | 17.25 | 0.00% | 0.00% |
| `Correlated_Shock_r06` | 20 | `M0_CostOnly` | 301 | 85.00 | 85.04 | 85.00 | 85.04 | 86.45 | 100.00% | 100.00% |
| `Correlated_Shock_r06` | 20 | `FullCh4-PreDefuzz_a080` | 602 | 19.90 | 11.66 | 15.76 | 16.92 | 17.63 | 0.00% | 0.00% |
| `Correlated_Shock_r06` | 20 | `FullCh4-InSolver_a080` | 616 | 19.14 | 11.66 | 15.76 | 16.92 | 17.63 | 0.00% | 0.00% |
| `Correlated_Shock_r06` | 20 | `FullCh4-InSolver_cr090` | 764 | 18.20 | 11.42 | 15.10 | 16.26 | 17.01 | 0.00% | 0.00% |
| `Correlated_Shock_r06` | 20 | `FullCh4-InSolver_3cut` | 733 | 19.26 | 11.49 | 15.34 | 16.56 | 17.28 | 0.00% | 0.00% |
