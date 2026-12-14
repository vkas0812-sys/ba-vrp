# IBM/ZIB QOBLIB `09-routing` (`XSH-n20-k4-01..55`) Benchmark Archive

- **Source:** IBM & Zuse Institute Berlin (ZIB) Quantum Optimization Benchmarking Library (**QOBLIB**, `09-routing/instances`)
- **Instance Authors:** Eduardo Queiroga & Eduardo Uchoa (2024), tight CVRP instances with $n = 20$ customers, $k = 4$ vehicles, and zero fleet capacity slack ($\Delta = KQ - D = 0$)
- **License:** Creative Commons Attribution 4.0 International (**CC-BY-4.0**)
- **Inventory (`55` files):** `XSH-n20-k4-01.vrp` through `XSH-n20-k4-55.vrp`
  - Subset `01..20` additionally seeds Track 1A/scaling `ba_n20_xsh01..20` in `generate_scaling_instances.py`.
  - Full `01..55` suite certifies `A2-Profile` (`SplitMix64Hash + Δ-Slack`), `Gurobi 14.0.0 WLS` (`Track Q-L3` & `Track Q-L2`), and standalone TSPLIB `EUC_2D` / QOBLIB `check_cvrp` optimality in `run_qoblib_xsh20_ablation.py` and `run_gurobi_wls_benchmark.py`.
