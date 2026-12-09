# First-Principles Epidemiological Sensitivity Audit (`M0` Eq. 4.3 vs `M1` FP-Epi vs `M1-LexTie` / `M1-SoftSum`)

- **Total Wall Time:** `181.82 s` | **Verification:** `100%` `M0` via unmodified `validator.py`, `100%` `M1`/`M1-LexTie`/`M1-SoftSum` via independent `G1–G9` + `M1` replay.
- **`M0` (Canonical Eq. 4.3):** `R = 100 * rho * g_j * Sus_j` (`F3=0.797 > F2=0.348 > F1=0.150`), `rho (+) s_j`.
- **`M1` (`FP-Epi`):** Source shedding stays with source `rho (+) (s_j * g_j)` (`0.644 / 0.172 / 0.090`); naive clean-herd protection vulnerability at receiver `v_j` (`F1=0.916 > F2=0.670 > F3=0.470`).
- **Cumulative Daily Outbreak Metrics:** `SumRisk = sum_e R_e`, `P_out_raw = 1 - prod_e (1 - clip(R_e/100))`, and calibrated `P_out_cal = 1 - prod_e (1 - clip(0.10*R_e/100))` (`beta = 0.10` per-exposure transmission factor).
- **Tyranny-of-the-Max Treatments (`M1` Pool):** `M1-PureMax` (`lex=0.0`), `M1-LexTie` (`lex=1e-4`, zero integer cost loss), and `M1-SoftSum` (`lex=0.15`, secondary `SumRisk` pressure).

## 1. Part A — Exact Zero-MILP (`A2-Profile-9C`, `n = 12`, `7` Instances)

### 1A. Cross-Evaluation Mis-Specification Regret & Route Biosecurity Ordering (`M0` Evaluated Under `M1` vs True `M1`)

| Instance | M0→M1 Min $\Omega$ | True M1 Min $\Omega$ | M0→M1 $\Sigma R$ | True M1 $\Sigma R$ | M0→M1 $P_{\text{cal}}$ | True M1 $P_{\text{cal}}$ | Dirty→Clean (M0 vs M1) | Monotone Trips % (M0 vs M1) |
|:---|---:|---:|---:|---:|---:|---:|---:|---:|
| `vrp9_ch4_canonical_n12` | 26.57 | 15.60 | 297.7 | 246.7 | 0.2587 | 0.2189 | 1.19 vs 0.00 | 62.3% vs 95.6% |
| `vrp9_n12_01` | 33.99 | 15.65 | 304.0 | 243.6 | 0.2642 | 0.2165 | 0.19 vs 0.00 | 70.1% vs 94.4% |
| `vrp9_n12_02` | 15.53 | 11.84 | 314.3 | 214.5 | 0.2697 | 0.1929 | 1.54 vs 0.00 | 63.6% vs 99.4% |
| `vrp9_n12_03` | 24.43 | 10.88 | 288.6 | 220.2 | 0.2518 | 0.1963 | 0.94 vs 0.00 | 71.4% vs 96.6% |
| `vrp9_n12_04` | 22.22 | 11.64 | 270.6 | 216.9 | 0.2379 | 0.1949 | 0.56 vs 0.00 | 77.8% vs 98.2% |
| `vrp9_n12_05` | 23.12 | 14.58 | 293.2 | 249.9 | 0.2544 | 0.2207 | 0.78 vs 0.03 | 64.7% vs 89.6% |
| `vrp9_n12_06` | 23.59 | 11.76 | 290.5 | 216.2 | 0.2541 | 0.1938 | 0.93 vs 0.00 | 70.8% vs 95.6% |

- **Part A Mean (`7` exact instances):** `M0->M1 Min Omega = 24.21` vs `M1 Min Omega = 13.14` | `M0->M1 SumRisk = 294.1` vs `M1 SumRisk = 229.7` | `P_cal = 0.2558 -> 0.2048` | `Dirty->Clean = 0.88 -> 0.00` | `Monotone Trips = 68.7% -> 95.6%`.

### 1B. Tyranny of the Max Quantification (`M1-PureMax` vs `M1-LexTie` vs `M1-SoftSum`)

| Instance | PureMax $\Sigma R$ | LexTie $\Sigma R$ | SoftSum $\Sigma R$ (Cost $\Delta\%$) | PureMax $P_{\text{cal}}$ | SoftSum $P_{\text{cal}}$ | Anchor $\Sigma R$ Range (≤1% Cost) |
|:---|---:|---:|:---:|---:|---:|:---:|
| `vrp9_ch4_canonical_n12` | 246.7 | 246.3 | 233.1 (+3.08%) | 0.2189 | 0.2083 | [158.7, 201.7] |
| `vrp9_n12_01` | 243.6 | 243.3 | 242.8 (-0.49%) | 0.2165 | 0.2157 | [172.7, 213.8] |
| `vrp9_n12_02` | 214.5 | 214.4 | 210.6 (+1.44%) | 0.1929 | 0.1898 | [147.5, 153.7] |
| `vrp9_n12_03` | 220.2 | 219.3 | 210.6 (+2.59%) | 0.1963 | 0.1889 | [143.5, 158.2] |
| `vrp9_n12_04` | 216.9 | 216.3 | 211.6 (+1.47%) | 0.1949 | 0.1907 | [134.1, 163.9] |
| `vrp9_n12_05` | 249.9 | 247.1 | 229.3 (+3.27%) | 0.2207 | 0.2051 | [166.2, 174.1] |
| `vrp9_n12_06` | 216.2 | 215.4 | 213.6 (+0.38%) | 0.1938 | 0.1918 | [146.0, 161.2] |

### 1C. Early-vs-Late Defuzzification Survival Under `M1` (`alpha = 0.80`)

| Uncertainty Regime | Samples | Mean `Omega_late - Omega_early` | Min Gap | Max Gap |
|:---|---:|---:|---:|---:|
| `ch4_table_4_4_tfn` | 49 | +0.2953 | +0.0492 | +0.5159 |
| `consensus_low_spread` | 69 | +0.0503 | +0.0000 | +0.2810 |
| `moderate_epistemic` | 83 | +0.1273 | -0.0259 | +0.5107 |
| `high_conflict_svns` | 135 | +0.3267 | -0.0013 | +1.0528 |

## 2. Part B — Equal-Budget (`3.0s`) Multi-Depot Verification (`n = 25, 50`, `4` Instances)

| Instance | M0→M1 Min $\Omega$ | True M1 Min $\Omega$ | M0→M1 $\Sigma R$ | True M1 $\Sigma R$ | M0→M1 $P_{\text{cal}}$ | True M1 $P_{\text{cal}}$ | Dirty→Clean (M0 vs M1) | Monotone Trips % (M0 vs M1) | Time (M0 / M1 s) |
|:---|---:|---:|---:|---:|---:|---:|---:|---:|:---:|
| `vrp9_n25_01` | 39.74 | 24.17 | 693.7 | 637.6 | 0.5039 | 0.4740 | 0.88 vs 0.00 | 80.5% vs 96.1% | 0.55 / 0.50 |
| `vrp9_n25_02` | 48.57 | 25.46 | 812.5 | 704.1 | 0.5617 | 0.5078 | 2.06 vs 0.00 | 60.9% vs 89.4% | 0.96 / 0.58 |
| `vrp9_n50_01` | 52.39 | 31.37 | 1523.3 | 1426.6 | 0.7866 | 0.7638 | 1.50 vs 0.00 | 72.1% vs 86.6% | 2.58 / 2.61 |
| `vrp9_n50_02` | 57.09 | 33.01 | 1648.3 | 1529.4 | 0.8122 | 0.7872 | 2.65 vs 0.00 | 73.5% vs 84.3% | 3.01 / 2.51 |
