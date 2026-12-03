# Multi-Parameter Sensitivity, Policy Counterfactuals & Pre-Defuzzification Audit (`BA-VRP`)

## 1. Policy Counterfactuals (`M0` Cost-Only vs. `M2` Full Contamination-Memory `BA-VRP` across 5 SVNS Scenarios)

| Scenario | Policy | $\varepsilon$ Ceiling | Opt. Cost | Ex-Post Peak $\Omega$ | Trucks | Washes | Price of Biosecurity |
| :--- | :--- | :---: | ---: | ---: | :---: | :---: | ---: |
| `notebook_baseline` | `M0_CostOnly_VRP` | `unconstrained` | 499 | 85.00 | 5 | 0 | +0.00% |
| `notebook_baseline` | `M2_BA_VRP_Exact` | `50` | 634 | 40.42 | 5 | 4 | +27.05% |
| `notebook_baseline` | `M2_BA_VRP_Exact` | `25` | 696 | 24.19 | 5 | 5 | +39.48% |
| `notebook_baseline` | `M2_BA_VRP_Exact` | `20` | 736 | 19.85 | 5 | 5 | +47.49% |
| `notebook_baseline` | `M2_BA_VRP_Exact` | `15` | 800 | 14.98 | 5 | 6 | +60.32% |
| `deberta_ft` | `M0_CostOnly_VRP` | `unconstrained` | 499 | 85.00 | 5 | 0 | +0.00% |
| `deberta_ft` | `M2_BA_VRP_Exact` | `50` | 617 | 42.56 | 5 | 3 | +23.65% |
| `deberta_ft` | `M2_BA_VRP_Exact` | `25` | 634 | 23.96 | 5 | 4 | +27.05% |
| `deberta_ft` | `M2_BA_VRP_Exact` | `20` | 667 | 19.51 | 5 | 4 | +33.67% |
| `deberta_ft` | `M2_BA_VRP_Exact` | `15` | 695 | 13.16 | 5 | 5 | +39.28% |
| `bart_mnli` | `M0_CostOnly_VRP` | `unconstrained` | 499 | 85.00 | 5 | 0 | +0.00% |
| `bart_mnli` | `M2_BA_VRP_Exact` | `50` | 617 | 42.41 | 5 | 3 | +23.65% |
| `bart_mnli` | `M2_BA_VRP_Exact` | `25` | 650 | 24.87 | 5 | 3 | +30.26% |
| `bart_mnli` | `M2_BA_VRP_Exact` | `20` | 695 | 10.89 | 5 | 5 | +39.28% |
| `bart_mnli` | `M2_BA_VRP_Exact` | `15` | 695 | 10.89 | 5 | 5 | +39.28% |
| `laya` | `M0_CostOnly_VRP` | `unconstrained` | 499 | 85.00 | 5 | 0 | +0.00% |
| `laya` | `M2_BA_VRP_Exact` | `50` | 617 | 39.12 | 5 | 3 | +23.65% |
| `laya` | `M2_BA_VRP_Exact` | `25` | 695 | 14.20 | 5 | 5 | +39.28% |
| `laya` | `M2_BA_VRP_Exact` | `20` | 695 | 14.20 | 5 | 5 | +39.28% |
| `laya` | `M2_BA_VRP_Exact` | `15` | 695 | 14.20 | 5 | 5 | +39.28% |
| `ensemble` | `M0_CostOnly_VRP` | `unconstrained` | 499 | 85.00 | 5 | 0 | +0.00% |
| `ensemble` | `M2_BA_VRP_Exact` | `50` | 617 | 33.59 | 5 | 3 | +23.65% |
| `ensemble` | `M2_BA_VRP_Exact` | `25` | 667 | 23.35 | 5 | 4 | +33.67% |
| `ensemble` | `M2_BA_VRP_Exact` | `20` | 695 | 13.79 | 5 | 5 | +39.28% |
| `ensemble` | `M2_BA_VRP_Exact` | `15` | 695 | 13.79 | 5 | 5 | +39.28% |

## 2. Right $\alpha$-Cut Sweep & Pre-Defuzzification Information-Loss Audit (Table 4.4 TFNs)

| $\alpha$ | $\varepsilon$ | $s_{\text{high}}(\alpha)$ | $\delta_H(\alpha)$ | Opt. Cost | $\Omega(\alpha)$ | Ex-Post TFN $[\Omega_L, \Omega_M, \Omega_R]$ | Spread $(\Omega_R - \Omega_M)$ | Safe at $\Omega_R \le \varepsilon$? |
| :---: | :---: | :---: | :---: | ---: | ---: | :---: | ---: | :---: |
| `0.00` | 50 | 0.900 | 0.350 | 635 | 49.15 | `[29.09, 37.12, 49.15]` | 12.03 | `True` |
| `0.00` | 25 | 0.900 | 0.350 | 797 | 24.01 | `[7.95, 14.86, 24.01]` | 9.14 | `True` |
| `0.25` | 50 | 0.850 | 0.325 | 635 | 46.14 | `[29.09, 37.12, 49.15]` | 12.03 | `True` |
| `0.25` | 25 | 0.850 | 0.325 | 756 | 23.77 | `[8.35, 16.05, 26.51]` | 10.46 | `False` |
| `0.50` | 50 | 0.800 | 0.300 | 634 | 47.35 | `[29.09, 37.12, 59.57]` | 22.45 | `False` |
| `0.50` | 25 | 0.800 | 0.300 | 697 | 24.23 | `[8.99, 17.65, 31.84]` | 14.19 | `False` |
| `0.65` | 50 | 0.770 | 0.285 | 634 | 43.84 | `[29.09, 37.12, 59.57]` | 22.45 | `False` |
| `0.65` | 25 | 0.770 | 0.285 | 696 | 24.92 | `[10.27, 19.75, 36.77]` | 17.02 | `False` |
| `0.80` | 50 | 0.740 | 0.270 | 634 | 40.42 | `[29.09, 37.12, 59.57]` | 22.45 | `False` |
| `0.80` | 25 | 0.740 | 0.270 | 696 | 22.61 | `[10.27, 19.75, 36.77]` | 17.02 | `False` |
| `0.95` | 50 | 0.710 | 0.255 | 634 | 37.72 | `[29.09, 37.12, 59.57]` | 22.45 | `False` |
| `0.95` | 25 | 0.710 | 0.255 | 696 | 20.44 | `[10.27, 19.75, 36.77]` | 17.02 | `False` |
| `1.00` | 50 | 0.700 | 0.250 | 634 | 37.12 | `[29.09, 37.12, 59.57]` | 22.45 | `False` |
| `1.00` | 25 | 0.700 | 0.250 | 696 | 19.75 | `[10.27, 19.75, 36.77]` | 17.02 | `False` |

## 3. Fleet Size ($|K|$) & Vehicle Capacity ($Q$) Sensitivity (`laya`, Active Stations `[13, 14, 15]`)

| Max Vehicles $|K|$ | Capacity $Q$ | Total Cap | $\varepsilon$ | Feasible | Opt. Cost | Peak $\Omega$ | Active Trucks | Washes |
| :---: | :---: | :---: | :---: | :---: | ---: | ---: | :---: | :---: |
| 4 | 75 | 300 | 50 | `False` | — | — | — | — |
| 4 | 75 | 300 | 20 | `False` | — | — | — | — |
| 4 | 100 | 400 | 50 | `True` | 657 | 45.00 | 4 | 2 |
| 4 | 100 | 400 | 20 | `True` | 705 | 13.46 | 4 | 4 |
| 4 | 125 | 500 | 50 | `True` | 580 | 45.42 | 4 | 2 |
| 4 | 125 | 500 | 20 | `True` | 619 | 14.20 | 4 | 4 |
| 5 | 75 | 375 | 50 | `False` | — | — | — | — |
| 5 | 75 | 375 | 20 | `False` | — | — | — | — |
| 5 | 100 | 500 | 50 | `True` | 617 | 39.12 | 5 | 3 |
| 5 | 100 | 500 | 20 | `True` | 695 | 14.20 | 5 | 5 |
| 5 | 125 | 625 | 50 | `True` | 580 | 45.42 | 4 | 2 |
| 5 | 125 | 625 | 20 | `True` | 619 | 14.20 | 4 | 4 |
| 6 | 75 | 450 | 50 | `True` | 709 | 45.36 | 6 | 2 |
| 6 | 75 | 450 | 20 | `True` | 841 | 13.15 | 6 | 6 |
| 6 | 100 | 600 | 50 | `True` | 617 | 39.12 | 5 | 3 |
| 6 | 100 | 600 | 20 | `True` | 695 | 14.20 | 5 | 5 |
| 6 | 125 | 750 | 50 | `True` | 580 | 45.42 | 4 | 2 |
| 6 | 125 | 750 | 20 | `True` | 619 | 14.20 | 4 | 4 |
| 8 | 75 | 600 | 50 | `True` | 709 | 45.36 | 6 | 2 |
| 8 | 75 | 600 | 20 | `True` | 841 | 13.15 | 6 | 6 |
| 8 | 100 | 800 | 50 | `True` | 617 | 39.12 | 5 | 3 |
| 8 | 100 | 800 | 20 | `True` | 695 | 14.20 | 5 | 5 |
| 8 | 125 | 1000 | 50 | `True` | 580 | 45.42 | 4 | 2 |
| 8 | 125 | 1000 | 20 | `True` | 619 | 14.20 | 4 | 4 |
