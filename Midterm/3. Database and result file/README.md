# Folder 3 — Database and Result Files (`BA-VRP` Midterm Bundle)

- **Locked Midterm Revision:** `main @ 054226520e52d2918474c2078b61028c0bbc0fb1`
- **Scope:** Fixed-Station Biosecurity-Aware Vehicle Routing Problem (`BA-VRP`, $y_w = \bar{y}$)

This folder bundles all **input datasets** (`inputs/`) and **frozen verification/benchmark outputs** (`results/`) corresponding 1-to-1 with every Table and Figure reported in the Midterm thesis (`Folder 1`).

## Directory Structure

| Subfolder | Contents |
| :--- | :--- |
| `inputs/ch1_ch2_scoping_snapshot/` | Literature screening & coding matrix (`83` primary studies, `13` feed-VRP core studies, PRISMA counts) for Chapters 1–2 |
| `inputs/ba_vrp_benchmark_data/` | Canonical GIS instance `ch4_cg_instance.json` (`n = 12`), Track 1A/1B `scaling_suite/` (`M = 55`), archived QOBLIB `xsh_n20_k4/` (`55` `.vrp` + `.sol` + `.opt`), Solomon `n = 35/55` (`vrp_large_n55_suite/`), and Full-Spec Solomon `n = 100` (`solomon_n100_fullspec_suite/`) |
| `inputs/full_operational_vrp_data/` | Full 9-constraint multi-depot benchmark datasets (`data/`, `6` Wang-inspired `#1–#6` exact instances) and ultra-large `TestLarge30` / `n = 400–600` datasets (`data_largescale/`) |
| `results/ba_vrp_benchmark_results/` | Frozen CSV/JSON/Markdown reports for Chapter 4 worked example and Chapter 5 Sections `5.2–5.8, 5.9.1, 5.9.3, 5.9.6` |
| `results/full_operational_vrp_results/` | Frozen CSV/JSON/Markdown reports for Chapter 5 Sections `5.9.2, 5.9.4, 5.9.5, 5.9.7` & Chapter 6 audit (`M1`) |

## Report Table & Figure Provenance Map

| Thesis Section | Tables / Figures | Input Data (`inputs/...`) | Result / Report Files (`results/...`) |
| :--- | :--- | :--- | :--- |
| **§1.1, §2.1–2.4** | `Figs. 1.1–1.3`, `Tables 2.1–2.2`, `Figs. 2.1–2.5` | `inputs/ch1_ch2_scoping_snapshot/prisma_summary.json`, `wave2_primary_coded_83.csv`, `core_feed_vrp_deep_matrix.csv`, `table_geography_commodity.csv`, `table_temporal_trends.csv` | Generated deterministically via `Code/doc/thesis/scripts/generate_ch1_ch2_figures.py` |
| **§3.2–3.4** | `Tables 3.1–3.2`, `Figs. 3.1–3.2` | System I–P–O & algorithm flow specifications (`Code/doc/thesis/chapters/03_methodology/`) | `Code/doc/thesis/scripts/generate_fig_3_1_system_ipo.py`, `generate_fig_3_2_algorithm_flowcharts.py` |
| **§4.3–4.7** | `Tables 4.1–4.7`, `Figs. 4.1–4.3` | `inputs/ba_vrp_benchmark_data/ch4_cg_instance.json` | Verified via `verify_ch4_worked_example.py`; `results/ba_vrp_benchmark_results/sensitivity_alpha_cut.csv` (`Fig. 4.3`) |
| **§5.2** | `Tables 5.1–5.2`, `Fig. 5.1` | `inputs/ba_vrp_benchmark_data/ch4_cg_instance.json` | Head-to-head Static & Memory `Exp 2` (`A0` vs. `A1` vs. `A2-Profile`) via `run_exp2_clean.py` |
| **§5.3** | `Table 5.3`, `Fig. 5.2` | `inputs/ba_vrp_benchmark_data/scaling_suite/`, `inputs/ba_vrp_benchmark_data/xsh_n20_k4/` (`55` `.vrp` files) | `results/ba_vrp_benchmark_results/vrp_scaling_summary.csv`, `scaling_summary.json`, `VRP_SCALING_BENCHMARK_REPORT.md`, `QOBLIB_XSH20_ABLATION_REPORT.md`, `qoblib_xsh20_runs.csv`, `qoblib_55_gurobi_wls_vs_a2.csv`, `qoblib_rep6_gurobi_l2_60s.csv`, `qoblib55_hybrid_nodelta_results.csv` |
| **§5.4** | `Table 5.4`, `Fig. 5.2` | `inputs/ba_vrp_benchmark_data/scaling_suite/` (`n = 12, 16`) | `results/ba_vrp_benchmark_results/exact_bruteforce_oracle.csv`, `exact_arc_baseline.csv`, `layer2_arc_5solvers_cplex_gurobi.csv`, `exact_sp_milp_check.csv`, `layer3_n16_gurobi_wls_vs_a2.csv`, `layer3_sp_n12_5solvers_cplex_gurobi.csv`, `EXACT_VERIFICATION_REPORT.md`, `CPLEX_GUROBI_5SOLVER_BENCHMARK_REPORT.md` |
| **§5.5** | `Tables 5.5–5.6`, `Fig. 5.3` | `inputs/ba_vrp_benchmark_data/vrp_large_n55_suite/` (`n = 35, 55` adapted Solomon) | `results/ba_vrp_benchmark_results/vrp_large_scale_n55_runs.csv`, `vrp_large_scale_n55_equal_budget_runs.csv`, `VRP_LARGE_SCALE_N55_REPORT.md`, `VRP_LARGE_SCALE_N55_EQUAL_BUDGET_REPORT.md` |
| **§5.6–5.8** | `Tables 5.7–5.10`, `Fig. 5.4` | `inputs/ba_vrp_benchmark_data/ch4_cg_instance.json` | `results/ba_vrp_benchmark_results/sensitivity_policy_m0_m1_m2.csv`, `sensitivity_alpha_cut.csv`, `sensitivity_fleet_capacity.csv`, `VRP_SENSITIVITY_REPORT.md`, `stateful_sensitivity_*.csv` |
| **§5.9.1** | `Table 5.11`, `Fig. 5.5a` | `inputs/ba_vrp_benchmark_data/solomon_n100_fullspec_suite/` | `results/ba_vrp_benchmark_results/solomon_n100_fullspec_runs.csv`, `SOLOMON_N100_FULLSPEC_REPORT.md` |
| **§5.9.2** | `Table 5.12`, `Fig. 5.5b` | `inputs/full_operational_vrp_data/data_largescale/` (`TestLarge30`, `n = 100–400`) | `results/full_operational_vrp_results/largescale_test30_runs.csv`, `largescale_test30_instance_means.csv`, `LARGESCALE_N100_N400_BENCHMARK_REPORT.md` |
| **§5.9.3** | `Table 5.13`, `Fig. 5.6–5.7` | `inputs/ba_vrp_benchmark_data/scaling_suite/` (`n = 12`) & `ch4_full_operational_instance.json` | `results/ba_vrp_benchmark_results/fuzzy_pre_vs_post_runs.csv`, `montecarlo_deep_n12_50k.csv`, `montecarlo_deep_full_ch4_50k.csv`, `MONTECARLO_DEEP_STRESS_REPORT.md` |
| **§5.9.4** | `Table 5.14`, `Fig. 5.8` | `inputs/full_operational_vrp_data/data/` (`#1–#6`, `n = 8–13`) | `results/full_operational_vrp_results/wang2023_small_9c_summary.csv`, `WANG2023_SMALL_9C_BENCHMARK_REPORT.md` |
| **§5.9.5** | `Table 5.15`, `Fig. 5.9` | `inputs/full_operational_vrp_data/data/` (`B0–B5`) | `results/full_operational_vrp_results/biosecurity_ablation_runs.csv`, `BIOSECURITY_ABLATION_REPORT.md` |
| **§5.9.6** | `Table 5.16`, `Fig. 5.10` | `inputs/ba_vrp_benchmark_data/scaling_suite/` (`n = 20–25`) | `results/ba_vrp_benchmark_results/hybrid_exact_block1_n20_xsh20.csv`, `hybrid_exact_block2_n20_n24.csv`, `hybrid_exact_block3_memory_n20.csv`, `hybrid_exact_block4_n25_probe.csv`, `HYBRID_EXACT_N20_N24_SCALING_REPORT.md` |
| **§5.9.7** | `Table 5.17`, `Fig. 5.11` | `inputs/full_operational_vrp_data/data_largescale/` (`n = 400–600`) | `results/full_operational_vrp_results/hgs_gurobi_sp_polish_n400plus_runs.csv`, `audit_sp_polish_part1_8inst.csv`, `LARGESCALE_N400_N600_GUROBI_SP_POLISH_REPORT.md` |
| **§6.3.3, App. A–C** | `Tables A.1, B.1, C.1–C.4` | `inputs/ba_vrp_benchmark_data/ch4_cg_instance.json` & `inputs/full_operational_vrp_data/` | `results/full_operational_vrp_results/epidemiological_fp_audit.json`, `EPIDEMIOLOGICAL_FIRST_PRINCIPLES_AUDIT.md` |
