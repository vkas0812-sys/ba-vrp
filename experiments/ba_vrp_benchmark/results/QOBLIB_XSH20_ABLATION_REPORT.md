# IBM/ZIB QOBLIB `XSH-n20-k4` (20/20) Certification & `SplitMix64Hash + Δ-Slack` Ablation Report

Reproduced sequentially on **1 core** (`OMP_NUM_THREADS=1`) directly from the 20 archived CC-BY-4.0 files in `experiments/ba_vrp_benchmark/data/xsh_n20_k4/` using C++17 `bavrp_profile_gen_bin` and verified from scratch against published Queiroga & Uchoa (2024) optima.

**Reproduction Command:**
```bash
make -C experiments/ba_vrp_benchmark qoblib-xsh20
```

## 1. Controlled 4-Way Single-Core Ablation (`XSH-n20-k4-01`, `XSH-n20-k4-02`; `20.0 s` cap)

| Instance | Config | Binary Flags | Status | Total Time (ms) | Pricing (ms) | Join (ms) | Skyline Routes | Opt Cost | Verified |
| :--- | :--- | :--- | :---: | ---: | ---: | ---: | ---: | ---: | :---: |
| `XSH-n20-k4-01` | `B0_Baseline` | `--no-splitmix --no-delta-prune` | timeout | > 20000 (TO) | — | — | — | — | `False` |
| `XSH-n20-k4-01` | `B1_SplitMix64` | `--no-delta-prune` | completed | 2130.85 | 92.58 | 2038.27 | 25,120 | 646 | `True` |
| `XSH-n20-k4-01` | `B2_DeltaSlack` | `--no-splitmix` | completed | 11080.11 | 11079.70 | 0.41 | 546 | 646 | `True` |
| `XSH-n20-k4-01` | `B3_Both` | `(default)` | completed | 24.90 | 24.50 | 0.39 | 546 | 646 | `True` |
| `XSH-n20-k4-02` | `B0_Baseline` | `--no-splitmix --no-delta-prune` | timeout | > 20000 (TO) | — | — | — | — | `False` |
| `XSH-n20-k4-02` | `B1_SplitMix64` | `--no-delta-prune` | completed | 2550.05 | 158.31 | 2391.74 | 47,168 | 650 | `True` |
| `XSH-n20-k4-02` | `B2_DeltaSlack` | `--no-splitmix` | timeout | > 20000 (TO) | — | — | — | — | `False` |
| `XSH-n20-k4-02` | `B3_Both` | `(default)` | completed | 151.52 | 150.76 | 0.75 | 917 | 650 | `True` |

## 2. Full `20/20` Sequential Single-Core QOBLIB `XSH-n20-k4` Summary (`B3_Both`)

- **Solved to 0.00% Proven Optimality:** `20/20` (`100.0%` independent EUC_2D CVRP verifier match against Queiroga & Uchoa 2024 optima)
- **Sequential Suite Wall Time (incl. Python + subprocess overhead):** `1.350 s` (`1.132 s` cumulative C++17 solver time)
- **Per-Instance Median Time:** `39.51 ms` total (`38.98 ms` pricing + `0.51 ms` bitmask join; slowest: `XSH-n20-k4-02` at `188.93 ms`)

| Instance | `Q` | `sum(d)` | `Δ = KQ - D` | Solver Opt | Published Opt | Total (ms) | Pricing (ms) | Join (ms) | Skyline Routes | Verified | SHA-256 (prefix) |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | :---: | :--- |
| `XSH-n20-k4-01` | 231 | 924 | 0 | 646 | 646 | 31.72 | 31.23 | 0.49 | 546 | `True` | `8627b769f050` |
| `XSH-n20-k4-02` | 194 | 776 | 0 | 650 | 650 | 188.93 | 188.14 | 0.79 | 917 | `True` | `37443d727e73` |
| `XSH-n20-k4-03` | 281 | 1124 | 0 | 508 | 508 | 40.56 | 40.14 | 0.42 | 413 | `True` | `e3ce8f25d32b` |
| `XSH-n20-k4-04` | 299 | 1196 | 0 | 776 | 776 | 23.40 | 22.99 | 0.41 | 359 | `True` | `843ce6e688d6` |
| `XSH-n20-k4-05` | 270 | 1080 | 0 | 702 | 702 | 35.93 | 35.46 | 0.47 | 435 | `True` | `fedbbbe46bf4` |
| `XSH-n20-k4-06` | 210 | 840 | 0 | 690 | 690 | 25.27 | 24.66 | 0.60 | 536 | `True` | `a891dd3b5c45` |
| `XSH-n20-k4-07` | 221 | 884 | 0 | 730 | 730 | 57.24 | 56.76 | 0.48 | 546 | `True` | `0a322b9d518e` |
| `XSH-n20-k4-08` | 180 | 720 | 0 | 718 | 718 | 131.37 | 130.47 | 0.90 | 961 | `True` | `5eee25f1e906` |
| `XSH-n20-k4-09` | 180 | 720 | 0 | 707 | 707 | 131.30 | 130.44 | 0.86 | 938 | `True` | `97df6a96ed97` |
| `XSH-n20-k4-10` | 239 | 956 | 0 | 737 | 737 | 39.20 | 38.62 | 0.58 | 541 | `True` | `0be22cd2b81e` |
| `XSH-n20-k4-11` | 251 | 1004 | 0 | 914 | 914 | 30.75 | 30.34 | 0.42 | 459 | `True` | `37efd5ccb641` |
| `XSH-n20-k4-12` | 249 | 996 | 0 | 709 | 709 | 39.81 | 39.34 | 0.47 | 507 | `True` | `ce6ee06a37e0` |
| `XSH-n20-k4-13` | 194 | 776 | 0 | 628 | 628 | 94.17 | 93.38 | 0.78 | 827 | `True` | `f78a80553b45` |
| `XSH-n20-k4-14` | 267 | 1068 | 0 | 696 | 696 | 39.04 | 38.59 | 0.45 | 455 | `True` | `4d246dec24a4` |
| `XSH-n20-k4-15` | 257 | 1028 | 0 | 780 | 780 | 43.28 | 42.72 | 0.56 | 500 | `True` | `128a9cde2ba6` |
| `XSH-n20-k4-16` | 230 | 920 | 0 | 830 | 830 | 42.67 | 41.80 | 0.87 | 602 | `True` | `e47a2bf4db9b` |
| `XSH-n20-k4-17` | 253 | 1012 | 0 | 605 | 605 | 26.41 | 25.91 | 0.50 | 454 | `True` | `084a6c7563ed` |
| `XSH-n20-k4-18` | 257 | 1028 | 0 | 997 | 997 | 44.04 | 43.52 | 0.52 | 530 | `True` | `c530724d0123` |
| `XSH-n20-k4-19` | 269 | 1076 | 0 | 976 | 976 | 35.11 | 34.62 | 0.49 | 448 | `True` | `561f2d543cb7` |
| `XSH-n20-k4-20` | 276 | 1104 | 0 | 648 | 648 | 31.57 | 31.04 | 0.53 | 426 | `True` | `108c9999098a` |
