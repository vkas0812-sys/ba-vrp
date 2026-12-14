# Full Solomon `n = 100` 9-Constraint Fixed-Station BA-VRP Benchmark Report (`G1–G9`)

Full-Spec operational benchmark over all 6 SINTEF Solomon 100 families (`C101, C201, R101, R201, RC101, RC201`), strictly enforcing **all 9 Chapter 4.4 constraint groups (`G1–G9`)** under Fixed-Station scope ($y_w = \bar{y}_w$, $c_{\text{fac}} = 0$): 8 active / 2 inactive C&D stations (`ws_cap = 8`), continuous contamination memory $\rho$ (`laya`, $\alpha = 0.80$), dirty-depot blocking $z$, 2-compartment demands (`piglet`, `adult`), exact SINTEF time windows $[a_i, b_i]$, 4 biosecurity zones ($C_{\max}^{\text{cross}} = 2$), 3 heterogeneous truck classes + `V_small` road-access bans, multi-trip scheduling ($t_{\text{reload}} = 30\text{ min}$, max 5 trips/truck), and exact single-visit coverage.

Every single Pareto solution is independently audited from scratch by `validate_fullspec_n100.py` (`10/10` fault-injection tests PASS).

## 1. Aggregate Summary Across All 6 Full Solomon `n = 100` Families

| Algorithm | Verified (`G1–G9`) | Mean HV | Mean Best Cost | Mean Cost Gap (%) | Best-Cost Wins | Mean Min $\Omega$ | Mean Pareto Pts | Mean Time (s) |
| :--- | :---: | :---: | ---: | ---: | :---: | ---: | ---: | ---: |
| `Wang2023-A4-FullSpec` | `6/6` | `0.4954` | `3428.7` | `22.59%` | `0/6` | `19.64` | `4.00` | `0.10` |
| `Wang2023-A3-FullSpec` | `6/6` | `0.7611` | `2913.5` | `3.74%` | `1/6` | `18.51` | `4.33` | `1.97` |
| `A2-Beam-FullSpec` | `6/6` | `0.8150` | `2804.5` | `0.00%` | `6/6` | `19.65` | `4.33` | `5.86` |

## 2. Per-Instance Detailed Results (`n = 100`, `G1–G9` Verified + `R4.3` Ex-Post TFN Spread)

| Instance | Algorithm | HV | Best Cost | Gap (%) | Min $\Omega$ | Pts | Routes / Trucks (Multi-Trip) | Washes | Ex-Post TFN `[Ω_L, Ω_M, Ω_R]` | Time (s) |
| :--- | :--- | :---: | ---: | ---: | ---: | :-: | :---: | :-: | :---: | ---: |
| `sol_c1_n100_fullspec` | `Wang2023-A4-FullSpec` | `0.5567` | `3565` | `+28.61%` | `13.95` | `6` | `22 / 18 (MT=4)` | `15` | `[45.07, 68.31, 89.70]` | `0.08` |
| `sol_c1_n100_fullspec` | `Wang2023-A3-FullSpec` | `0.8116` | `2976` | `+7.36%` | `13.93` | `6` | `21 / 18 (MT=3)` | `17` | `[43.67, 67.04, 89.55]` | `1.53` |
| `sol_c1_n100_fullspec` | `A2-Beam-FullSpec` | `0.8490` | `2772` | `+0.00%` | `17.56` | `5` | `23 / 17 (MT=5)` | `15` | `[48.05, 70.09, 89.55]` | `8.21` |
| `sol_c2_n100_fullspec` | `Wang2023-A4-FullSpec` | `0.6514` | `2797` | `+28.78%` | `13.99` | `5` | `15 / 8 (MT=5)` | `14` | `[51.64, 72.09, 89.39]` | `0.10` |
| `sol_c2_n100_fullspec` | `Wang2023-A3-FullSpec` | `0.8456` | `2172` | `+0.00%` | `13.96` | `5` | `15 / 11 (MT=4)` | `14` | `[51.86, 72.16, 90.32]` | `2.08` |
| `sol_c2_n100_fullspec` | `A2-Beam-FullSpec` | `0.8480` | `2172` | `+0.00%` | `13.96` | `5` | `15 / 12 (MT=3)` | `14` | `[51.86, 72.16, 90.32]` | `2.33` |
| `sol_r1_n100_fullspec` | `Wang2023-A4-FullSpec` | `0.0468` | `3202` | `+8.21%` | `44.42` | `2` | `26 / 26 (MT=0)` | `18` | `[47.75, 67.91, 86.42]` | `0.12` |
| `sol_r1_n100_fullspec` | `Wang2023-A3-FullSpec` | `0.4183` | `3124` | `+5.58%` | `41.39` | `2` | `28 / 28 (MT=0)` | `20` | `[44.95, 66.14, 86.97]` | `2.20` |
| `sol_r1_n100_fullspec` | `A2-Beam-FullSpec` | `0.5437` | `2959` | `+0.00%` | `44.42` | `2` | `29 / 28 (MT=1)` | `17` | `[48.27, 68.99, 87.10]` | `10.01` |
| `sol_r2_n100_fullspec` | `Wang2023-A4-FullSpec` | `0.6763` | `2972` | `+21.90%` | `13.96` | `5` | `13 / 10 (MT=3)` | `11` | `[49.46, 69.77, 87.76]` | `0.11` |
| `sol_r2_n100_fullspec` | `Wang2023-A3-FullSpec` | `0.8370` | `2505` | `+2.75%` | `13.96` | `4` | `12 / 9 (MT=3)` | `9` | `[47.73, 67.96, 87.66]` | `1.75` |
| `sol_r2_n100_fullspec` | `A2-Beam-FullSpec` | `0.8658` | `2438` | `+0.00%` | `13.96` | `4` | `12 / 10 (MT=2)` | `9` | `[47.75, 68.22, 87.66]` | `5.55` |
| `sol_rc1_n100_fullspec` | `Wang2023-A4-FullSpec` | `0.4427` | `4121` | `+29.63%` | `17.67` | `1` | `26 / 26 (MT=0)` | `27` | `[35.84, 55.70, 79.35]` | `0.11` |
| `sol_rc1_n100_fullspec` | `Wang2023-A3-FullSpec` | `0.7626` | `3322` | `+4.50%` | `13.99` | `5` | `24 / 23 (MT=1)` | `19` | `[48.14, 69.51, 87.71]` | `2.43` |
| `sol_rc1_n100_fullspec` | `A2-Beam-FullSpec` | `0.8691` | `3179` | `+0.00%` | `14.00` | `6` | `22 / 21 (MT=1)` | `18` | `[48.14, 69.51, 87.71]` | `6.80` |
| `sol_rc2_n100_fullspec` | `Wang2023-A4-FullSpec` | `0.5988` | `3915` | `+18.39%` | `13.86` | `5` | `15 / 11 (MT=4)` | `10` | `[47.24, 69.42, 89.50]` | `0.11` |
| `sol_rc2_n100_fullspec` | `Wang2023-A3-FullSpec` | `0.8917` | `3382` | `+2.27%` | `13.83` | `4` | `14 / 11 (MT=3)` | `13` | `[43.65, 64.73, 84.89]` | `1.80` |
| `sol_rc2_n100_fullspec` | `A2-Beam-FullSpec` | `0.9143` | `3307` | `+0.00%` | `13.98` | `4` | `14 / 12 (MT=2)` | `10` | `[45.39, 66.72, 86.23]` | `2.27` |
