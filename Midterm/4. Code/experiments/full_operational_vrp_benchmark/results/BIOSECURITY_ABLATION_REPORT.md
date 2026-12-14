# Exact Biosecurity Constraint-Ablation Study (`B0`–`B5`) on Pure Fixed-Station `BA-VRP`

- **Scope:** Pure Fixed-Station Multi-Depot `BA-VRP` (`7` instances: Wang `#1–#6` `n = 8..13` + Ch. 4 Canonical `n = 12`; `|D| = 2`; `13` regimes = `91` exact Set-Partitioning MILP solves).
- **Verification:** `100%` of feasible solutions passed `0` violations across ALL five Block B transport groups (`G4, G5, G7, G8, G9`) and were audited ex-post against the full 9-constraint reference specification (`eps = 25`, Late-Defuzzification $\alpha = 0.80$) via `validator.py`.

## Aggregate Impact of Block A Biosecurity Constraints (`G1, G2, G3, G6`)

| Regime | Feasible | Mean Cost | $\Delta$Cost vs `B0` | Mean $\Omega_{\text{late}}$ | $\Delta\Omega$ vs `B0` | Mean Washes | Ex-Post `G3` Dirty Viols | Ex-Post `G6` Zone Viols | Ex-Post `G2@25` Viols |
|:---|:---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `B0_CostOnly` (B0: Cost-Only (M0)) | `7/7` | 403.0 | +0.00% | 79.05 | +0.00% | 0.00 | 21 | 1 | 7 |
| `B1_Plus_G3` (B1: +G3 (Dirty-Depot Ban)) | `7/7` | 485.0 | +20.75% | 63.72 | -19.45% | 2.43 | 0 | 2 | 7 |
| `B2_Plus_G3_G6` (B2: +G3+G6 (Zones<=2)) | `7/7` | 489.9 | +21.99% | 63.59 | -19.54% | 2.43 | 0 | 0 | 7 |
| `B2s_Strict_G6` (B2s: +G3+G6 (Zones<=1)) | `0/7` | INFEAS | — | — | — | — | 0 | 0 | 0 |
| `B3_Full_eps50` (B3: Full BA-VRP (eps=50)) | `7/7` | 557.9 | +40.34% | 43.93 | -44.31% | 4.14 | 0 | 0 | 7 |
| `B4_Full_eps25` (B4: Full BA-VRP (eps=25)) | `7/7` | 619.6 | +54.19% | 21.57 | -72.66% | 5.71 | 0 | 0 | 0 |
| `LOO_NoG3_eps25` (LOO: No G3 (eps=25)) | `7/7` | 619.6 | +54.19% | 21.57 | -72.66% | 5.71 | 0 | 0 | 0 |
| `LOO_NoG6_eps25` (LOO: No G6 (eps=25)) | `7/7` | 619.6 | +54.19% | 21.57 | -72.66% | 5.71 | 0 | 0 | 0 |
| `B5_wmax1` (B5: w_max=1 (eps=25)) | `7/7` | 621.1 | +54.57% | 21.57 | -72.66% | 5.57 | 0 | 0 | 0 |
| `B5_wscap1` (B5: ws_cap=1 (eps=25)) | `1/7` | 2575.0 | +597.83% | 24.29 | -71.27% | 4.00 | 0 | 0 | 0 |
| `B5_wscap2` (B5: ws_cap=2 (eps=25)) | `5/7` | 612.8 | +56.38% | 22.03 | -72.01% | 5.20 | 0 | 0 | 0 |
| `B5_wscapInf` (B5: ws_cap=Inf (eps=25)) | `7/7` | 612.0 | +52.65% | 21.57 | -72.66% | 5.71 | 0 | 0 | 0 |
| `B5_halfStations` (B5: Reduced |W_bar| (eps=25)) | `2/7` | 568.5 | +90.18% | 21.48 | -73.78% | 4.50 | 0 | 0 | 0 |

## Visualization

![Biosecurity constraint ablation across B0-B5](fig_biosecurity_ablation.png)
