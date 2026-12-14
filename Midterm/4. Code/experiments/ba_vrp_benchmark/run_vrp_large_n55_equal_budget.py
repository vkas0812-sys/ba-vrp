#!/usr/bin/env python3
"""Equal-Time-Budget 10-Seed Solomon n = 35, 55 Control Benchmark for Fixed-Station BA-VRP.

Eliminates the Table 5.6 compute asymmetry flagged by REF-BENCHMARK-FAIRNESS:
runs Wang2023-A4, Wang2023-A3, and NSGA2-VRP under equal wall-clock time budgets
matched to A2-Beam-VRP (18.0 s on n35; 28.5 s on n55) across 10 independent seeds (0..9)
on the same Apple M-series architecture, validates 100% of returned Pareto points via
independent_validator.py, and computes Normalized Hypervolume and Best-Cost Gap for ALL
four algorithms (including A2-Beam-VRP) on a single common unified box (c_min_union, c_ref_union)
with zero lower/upper clamping bias. Keeps vrp_large_scale_n55_summary.json untouched as
the frozen single-pass reference.
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
import time
from pathlib import Path
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from generate_vrp_large_n55_instances import LARGE_SUITE_DIR
from independent_validator import validate_general_bavrp_solution
from parallel_utils import pin_single_thread_env, pool_workers, run_parallel_ordered
from run_vrp_large_n55_benchmark import (
    RESULTS_DIR,
    SWEEP_EPS_GRID,
    build_nn_tour,
    compute_normalized_hv,
    fast_nondominated_sort_and_crowding,
    improve_2opt,
    order_crossover,
    split_biosecure_fixed_vrp,
)
from run_vrp_scaling_benchmark import nondominated_front
from summarize_vrp_scaling_stats import format_p, friedman_and_holm, paired_wilcoxon_report, quantiles

pin_single_thread_env()

BUDGET_BY_COHORT = {"n35": 18.0, "n55": 28.5}
SEEDS = list(range(10))
BASELINES = ["Wang2023-A4", "Wang2023-A3", "NSGA2-VRP"]


def randomized_nn_tour(inst: dict, start_farm: int, rng: np.random.Generator, rcl_k: int = 3) -> list[int]:
    """Stochastic nearest-neighbor tour with restricted candidate list (size rcl_k)."""
    nf = int(inst["n_farms"])
    CST = inst["CST"]
    unvisited = set(range(1, nf + 1))
    tour = [start_farm]
    unvisited.remove(start_farm)
    cur = start_farm
    while unvisited:
        if rng.random() < 0.80:
            nxt = min(unvisited, key=lambda j: (CST[cur][j], j))
        else:
            cands = sorted(unvisited, key=lambda j: (CST[cur][j], j))[:min(rcl_k, len(unvisited))]
            nxt = int(cands[int(rng.integers(0, len(cands)))])
        tour.append(nxt)
        unvisited.remove(nxt)
        cur = nxt
    return tour


def bio_priority_tour(inst: dict, rng: np.random.Generator) -> list[int]:
    nf = int(inst["n_farms"])
    CST = inst["CST"]
    low_set = set(inst["low_farms"])
    med_set = set(inst["med_farms"])
    bio_rank = lambda f: (0 if f in low_set else (1 if f in med_set else 2))
    rem = set(range(1, nf + 1))
    tour = []
    cur = 0
    while rem:
        if rng.random() < 0.85:
            nxt = min(rem, key=lambda f: (bio_rank(f), CST[cur][f], f))
        else:
            cands = sorted(rem, key=lambda f: (bio_rank(f), CST[cur][f], f))[:min(3, len(rem))]
            nxt = int(cands[int(rng.integers(0, len(cands)))])
        tour.append(nxt)
        rem.remove(nxt)
        cur = nxt
    return tour


def validate_front_solutions(
    inst: dict,
    active_ws: list[int],
    sol_map: dict[tuple[int, float], dict],
    sc_name: str = "laya",
) -> list[tuple[int, float]]:
    raw_pts = list(sol_map.keys())
    nd_front = nondominated_front(raw_pts, om_tol=0.05)
    for c_val, om_val in nd_front:
        sol = sol_map.get((c_val, om_val))
        if sol is None:
            sol = min(
                (s for (ck, ok), s in sol_map.items() if ck == c_val and abs(ok - om_val) < 1e-4),
                key=lambda s: s["omega"],
            )
        rep = validate_general_bavrp_solution(
            inst, sol["routes"], set(active_ws), sol["omega"] + 1e-6,
            mode="memory", c_fac=0.0, scenario=sc_name, max_washes_per_route=2,
        )
        assert rep.feasible and abs(rep.total_cost - c_val) < 1e-5, rep
    return nd_front


def run_a4_equal_budget(inst: dict, active_ws: list[int], budget_s: float, seed: int, sc_name: str = "laya") -> dict:
    """Multi-start randomized Nearest-Neighbor + Split (no 2-Opt, matching Wang A4) for full budget_s."""
    t0 = time.perf_counter()
    nf = int(inst["n_farms"])
    sc_dict = inst["scenarios"][sc_name]
    rng = np.random.default_rng(int(inst["seed"]) * 100 + seed + 11)
    sol_map: dict[tuple[int, float], dict] = {}
    tours_tried = 0

    while time.perf_counter() - t0 < budget_s:
        if tours_tried == 0:
            nearest_f = min(range(1, nf + 1), key=lambda f: (inst["CST"][0][f], f))
            tour = build_nn_tour(inst, nearest_f)
        elif tours_tried <= nf:
            tour = build_nn_tour(inst, ((tours_tried - 1) % nf) + 1)
        elif tours_tried % 5 == 0:
            tour = bio_priority_tour(inst, rng)
        else:
            sf = int(rng.integers(1, nf + 1))
            tour = randomized_nn_tour(inst, sf, rng, rcl_k=3)
        tours_tried += 1

        for eps in SWEEP_EPS_GRID:
            if time.perf_counter() - t0 >= budget_s:
                break
            sol = split_biosecure_fixed_vrp(tour, active_ws, inst, sc_dict, eps)
            if sol is not None:
                key = (int(sol["objective"]), round(float(sol["omega"]), 3))
                if key not in sol_map:
                    sol_map[key] = sol

    elapsed = time.perf_counter() - t0
    nd_front = validate_front_solutions(inst, active_ws, sol_map, sc_name)
    return {"wall_s": elapsed, "front": nd_front, "evals": tours_tried}


def run_a3_equal_budget(inst: dict, active_ws: list[int], budget_s: float, seed: int, sc_name: str = "laya") -> dict:
    """Multi-start randomized NN + 2-Opt + Split (Wang A3) for full budget_s."""
    t0 = time.perf_counter()
    nf = int(inst["n_farms"])
    CST = inst["CST"]
    sc_dict = inst["scenarios"][sc_name]
    rng = np.random.default_rng(int(inst["seed"]) * 100 + seed + 29)
    sol_map: dict[tuple[int, float], dict] = {}
    tours_tried = 0

    while time.perf_counter() - t0 < budget_s:
        if tours_tried < nf:
            raw_t = build_nn_tour(inst, (tours_tried % nf) + 1)
            tour = improve_2opt(raw_t, CST, max_passes=2)
        elif tours_tried == nf:
            tour = improve_2opt(bio_priority_tour(inst, rng), CST, max_passes=2)
        else:
            sf = int(rng.integers(1, nf + 1))
            raw_t = randomized_nn_tour(inst, sf, rng, rcl_k=4)
            tour = improve_2opt(raw_t, CST, max_passes=2)
        tours_tried += 1

        for eps in SWEEP_EPS_GRID:
            if time.perf_counter() - t0 >= budget_s:
                break
            sol = split_biosecure_fixed_vrp(tour, active_ws, inst, sc_dict, eps)
            if sol is not None:
                key = (int(sol["objective"]), round(float(sol["omega"]), 3))
                if key not in sol_map:
                    sol_map[key] = sol

    elapsed = time.perf_counter() - t0
    nd_front = validate_front_solutions(inst, active_ws, sol_map, sc_name)
    return {"wall_s": elapsed, "front": nd_front, "evals": tours_tried}


def run_nsga2_equal_budget(
    inst: dict,
    active_ws: list[int],
    budget_s: float,
    seed: int,
    sc_name: str = "laya",
    pop_size: int = 36,
) -> dict:
    """Time-budgeted Bi-Objective NSGA-II over (farm permutation, risk cap) for full budget_s."""
    t0 = time.perf_counter()
    nf = int(inst["n_farms"])
    sc_dict = inst["scenarios"][sc_name]
    rng = np.random.default_rng(int(inst["seed"]) * 100 + seed + 777)
    eps_levels = SWEEP_EPS_GRID
    sol_map: dict[tuple[int, float], dict] = {}
    gens = 0

    def decode_ind(perm: list[int], eps_cap: float) -> tuple[float, float]:
        sol = split_biosecure_fixed_vrp(perm, active_ws, inst, sc_dict, eps_cap)
        if sol is None:
            return (1e8, 1e4)
        key = (int(sol["objective"]), round(float(sol["omega"]), 3))
        if key not in sol_map:
            sol_map[key] = sol
        return (float(sol["objective"]), float(sol["omega"]))

    pop: list[tuple[list[int], float]] = []
    for i in range(pop_size):
        if i < 6:
            sf = int(rng.integers(1, nf + 1))
            perm = build_nn_tour(inst, sf)
        else:
            perm = [int(x) for x in (rng.permutation(nf) + 1)]
        eps_cap = float(eps_levels[i % len(eps_levels)])
        pop.append((perm, eps_cap))

    objs = [decode_ind(*ind) for ind in pop]

    while time.perf_counter() - t0 < budget_s:
        ranks, crowd = fast_nondominated_sort_and_crowding(objs)

        def tour_select() -> int:
            i, j = int(rng.integers(0, len(pop))), int(rng.integers(0, len(pop)))
            if ranks[i] != ranks[j]:
                return i if ranks[i] < ranks[j] else j
            return i if crowd[i] >= crowd[j] else j

        offspring = []
        while len(offspring) < pop_size:
            if time.perf_counter() - t0 >= budget_s:
                break
            p1 = pop[tour_select()]
            p2 = pop[tour_select()]
            c_perm = order_crossover(p1[0], p2[0], rng) if rng.random() < 0.85 else list(p1[0])
            if rng.random() < 0.35:
                a, b = sorted(int(x) for x in rng.choice(nf, size=2, replace=False))
                c_perm[a:b + 1] = reversed(c_perm[a:b + 1])
            c_eps = float(eps_levels[int(rng.integers(0, len(eps_levels)))]) if rng.random() < 0.3 else p1[1]
            offspring.append((c_perm, c_eps))

        if not offspring:
            break
        off_objs = []
        for ind in offspring:
            if time.perf_counter() - t0 >= budget_s:
                break
            off_objs.append(decode_ind(*ind))
        if len(off_objs) < len(offspring):
            offspring = offspring[:len(off_objs)]
        if not offspring:
            break

        comb_pop = pop + offspring
        comb_objs = objs + off_objs
        c_ranks, c_crowd = fast_nondominated_sort_and_crowding(comb_objs)
        order = sorted(range(len(comb_pop)), key=lambda idx: (c_ranks[idx], -c_crowd[idx]))[:pop_size]
        pop = [comb_pop[idx] for idx in order]
        objs = [comb_objs[idx] for idx in order]
        gens += 1

    elapsed = time.perf_counter() - t0
    nd_front = validate_front_solutions(inst, active_ws, sol_map, sc_name)
    return {"wall_s": elapsed, "front": nd_front, "evals": gens}


def load_frozen_reference_bounds() -> dict[str, dict]:
    """Load exact frozen c_min, c_ref, and A2-Beam-VRP metrics from vrp_large_scale_n55_*."""
    frontiers = json.loads((RESULTS_DIR / "vrp_large_scale_n55_frontiers.json").read_text(encoding="utf-8"))
    with (RESULTS_DIR / "vrp_large_scale_n55_runs.csv").open(encoding="utf-8") as f:
        run_rows = list(csv.DictReader(f))
    beam_rows = {r["instance_id"]: r for r in run_rows if r["algorithm"] == "A2-Beam-VRP"}

    ref_bounds: dict[str, dict] = {}
    for iid, fd in frontiers.items():
        all_costs = []
        for k, pts in fd.items():
            for c, _ in pts:
                all_costs.append(int(c))
        c_min = float(min(all_costs))
        c_ref = float(max(max(all_costs) * 1.15, c_min * 1.60))
        br = beam_rows[iid]
        beam_front = [(int(c), float(o)) for c, o in fd["A2-Beam-VRP"]]
        hv_check = compute_normalized_hv(beam_front, c_min=c_min, c_ref=c_ref, om_ref=100.0)
        assert abs(hv_check - float(br["norm_hv"])) < 1e-4, (iid, hv_check, br["norm_hv"])
        ref_bounds[iid] = {
            "c_min_frozen": c_min,
            "c_ref_frozen": c_ref,
            "all_frozen_costs": all_costs,
            "beam_row": br,
            "beam_front": beam_front,
        }
    return ref_bounds


def run_single_task(task: tuple[str, str, int]) -> dict:
    pin_single_thread_env()
    inst_path_str, algo, seed = task
    inst = json.loads(Path(inst_path_str).read_text(encoding="utf-8"))
    iid = inst["instance_id"]
    cohort = inst["cohort"]
    active_ws = list(inst["fixed_active_ws"])
    budget_s = BUDGET_BY_COHORT[cohort]

    if algo == "Wang2023-A4":
        res = run_a4_equal_budget(inst, active_ws, budget_s, seed)
    elif algo == "Wang2023-A3":
        res = run_a3_equal_budget(inst, active_ws, budget_s, seed)
    elif algo == "NSGA2-VRP":
        res = run_nsga2_equal_budget(inst, active_ws, budget_s, seed)
    else:
        raise ValueError(algo)

    fr = [(int(c), float(o)) for c, o in res["front"]]
    return {
        "instance_id": iid,
        "cohort": cohort,
        "n_farms": int(inst["n_farms"]),
        "algorithm": algo,
        "seed": seed,
        "budget_s": budget_s,
        "wall_s": round(float(res["wall_s"]), 4),
        "pareto_points": len(fr),
        "front": fr,
        "evals": int(res["evals"]),
        "verified": True,
    }


def summarize_and_write(raw_runs: list[dict], ref_bounds: dict[str, dict]) -> tuple[list[dict], dict]:
    iids = sorted(ref_bounds.keys())
    # Build a single common unified normalization box (c_min_union, c_ref_union) per instance
    # across A2-Beam-VRP, all frozen 1-pass fronts, AND all 10-seed equal-budget fronts (ZERO clamping!).
    unified_boxes: dict[str, tuple[float, float]] = {}
    for iid in iids:
        all_c = list(ref_bounds[iid]["all_frozen_costs"])
        for r in raw_runs:
            if r["instance_id"] == iid:
                all_c.extend(c for c, _ in r["front"])
        c_min_u = float(min(all_c))
        c_ref_u = float(max(max(all_c) * 1.15, c_min_u * 1.60))
        unified_boxes[iid] = (c_min_u, c_ref_u)

    # Evaluate every equal-budget baseline run on its instance's unified box
    run_rows: list[dict] = []
    for r in raw_runs:
        iid = r["instance_id"]
        c_min_u, c_ref_u = unified_boxes[iid]
        fr = r["front"]
        min_c = min(c for c, _ in fr)
        max_c = max(c for c, _ in fr)
        assert c_min_u <= min_c and max_c <= c_ref_u, (iid, r["algorithm"], min_c, max_c, c_min_u, c_ref_u)
        hv = compute_normalized_hv(fr, c_min=c_min_u, c_ref=c_ref_u, om_ref=100.0)
        min_om = min(o for _, o in fr)
        best_cost_gap = 100.0 * (min_c - c_min_u) / c_min_u
        run_rows.append({
            "instance_id": iid,
            "cohort": r["cohort"],
            "n_farms": r["n_farms"],
            "algorithm": r["algorithm"],
            "seed": r["seed"],
            "budget_s": r["budget_s"],
            "wall_s": r["wall_s"],
            "pareto_points": r["pareto_points"],
            "norm_hv": round(float(hv), 5),
            "best_vrp_cost": int(min_c),
            "best_cost_gap_pct": round(float(best_cost_gap), 3),
            "min_omega": round(float(min_om), 3),
            "evals": r["evals"],
            "verified": True,
        })

    # Re-evaluate A2-Beam-VRP's exact front on the IDENTICAL unified box (zero clamping, fair HV & gap >= 0%)
    inst_means: dict[tuple[str, str], dict] = {}
    for iid in iids:
        c_min_u, c_ref_u = unified_boxes[iid]
        br = ref_bounds[iid]["beam_row"]
        bfr = ref_bounds[iid]["beam_front"]
        b_min_c = min(c for c, _ in bfr)
        b_max_c = max(c for c, _ in bfr)
        assert c_min_u <= b_min_c and b_max_c <= c_ref_u, (iid, "A2-Beam-VRP", b_min_c, b_max_c, c_min_u, c_ref_u)
        b_hv = compute_normalized_hv(bfr, c_min=c_min_u, c_ref=c_ref_u, om_ref=100.0)
        b_gap = 100.0 * (b_min_c - c_min_u) / c_min_u
        b_min_om = min(o for _, o in bfr)
        inst_means[(iid, "A2-Beam-VRP")] = {
            "instance_id": iid,
            "cohort": br["cohort"],
            "n_farms": int(br["n_farms"]),
            "algorithm": "A2-Beam-VRP",
            "hv_mean": float(b_hv),
            "hv_std": 0.0,
            "pts_mean": float(len(bfr)),
            "gap_mean": float(b_gap),
            "omega_mean": float(b_min_om),
            "wall_median": float(br["wall_s"]),
        }
        for algo in BASELINES:
            sub = [r for r in run_rows if r["instance_id"] == iid and r["algorithm"] == algo]
            hvs = [float(r["norm_hv"]) for r in sub]
            pts = [float(r["pareto_points"]) for r in sub]
            gaps = [float(r["best_cost_gap_pct"]) for r in sub]
            oms = [float(r["min_omega"]) for r in sub]
            ws = [float(r["wall_s"]) for r in sub]
            inst_means[(iid, algo)] = {
                "instance_id": iid,
                "cohort": sub[0]["cohort"],
                "n_farms": int(sub[0]["n_farms"]),
                "algorithm": algo,
                "hv_mean": float(np.mean(hvs)),
                "hv_std": float(np.std(hvs, ddof=1)) if len(hvs) > 1 else 0.0,
                "pts_mean": float(np.mean(pts)),
                "gap_mean": float(np.mean(gaps)),
                "omega_mean": float(np.mean(oms)),
                "wall_median": float(np.median(ws)),
            }

    algo_order = ["Wang2023-A4", "Wang2023-A3", "NSGA2-VRP", "A2-Beam-VRP"]
    cohort_rows = []
    for cohort in ("n35", "n55", "ALL"):
        c_iids = [i for i in iids if cohort == "ALL" or ref_bounds[i]["beam_row"]["cohort"] == cohort]
        for algo in algo_order:
            grp = [inst_means[(i, algo)] for i in c_iids]
            seed_sub = [r for r in run_rows if (cohort == "ALL" or r["cohort"] == cohort) and r["algorithm"] == algo]
            hv_vals = [g["hv_mean"] for g in grp]
            within_stds = [g["hv_std"] for g in grp]
            _, t_med, _ = quantiles([float(r["wall_s"]) for r in seed_sub] if seed_sub else [g["wall_median"] for g in grp])
            cohort_rows.append({
                "cohort": cohort,
                "n_instances": len(c_iids),
                "n_seeds": len(SEEDS) if algo != "A2-Beam-VRP" else 1,
                "algorithm": algo,
                "mean_hv": round(float(np.mean(hv_vals)), 4),
                "mean_within_seed_std": round(float(np.mean(within_stds)), 4),
                "mean_pts": round(float(np.mean([g["pts_mean"] for g in grp])), 2),
                "mean_cost_gap_pct": round(float(np.mean([g["gap_mean"] for g in grp])), 2),
                "mean_min_omega": round(float(np.mean([g["omega_mean"] for g in grp])), 2),
                "median_time_s": round(float(t_med), 3),
            })

    # Friedman + paired Wilcoxon with Holm-Bonferroni on ALL 12 instances
    hv_mat = {a: np.array([inst_means[(i, a)]["hv_mean"] for i in iids], dtype=np.float64) for a in algo_order}
    fr_hv = friedman_and_holm(hv_mat, "A2-Beam-VRP", lower_better=False)

    wilcoxon_rows = []
    for metric_label, field, lower_better in [
        ("Normalized Hypervolume", "hv_mean", False),
        ("Best VRP Cost Gap (%)", "gap_mean", True),
        ("Minimum Achievable Risk Omega", "omega_mean", True),
    ]:
        bm = np.array([inst_means[(i, "A2-Beam-VRP")][field] for i in iids], dtype=np.float64)
        raw_list = []
        for base in BASELINES:
            bs = np.array([inst_means[(i, base)][field] for i in iids], dtype=np.float64)
            rep = paired_wilcoxon_report(bm, bs, "A2-Beam-VRP", base, lower_better=lower_better)
            raw_list.append((base, rep))
        indexed = sorted(enumerate(raw_list), key=lambda z: z[1][1]["wilcoxon_p"])
        prev_adj = 0.0
        adj_map: dict[str, float] = {}
        m = len(indexed)
        for rank_idx, (_, (base, rep)) in enumerate(indexed):
            adj = min(1.0, max(prev_adj, rep["wilcoxon_p"] * (m - rank_idx)))
            prev_adj = adj
            adj_map[base] = adj
        for base, rep in raw_list:
            rep["p_holm"] = adj_map[base]
            wilcoxon_rows.append({"metric": metric_label, **rep})

    payload = {
        "hardware": "Apple M4 (10-core, 16 GB RAM, macOS)",
        "normalization": "common_unified_box_zero_clamping",
        "unified_boxes": {k: {"c_min_union": v[0], "c_ref_union": v[1]} for k, v in unified_boxes.items()},
        "budgets_s": BUDGET_BY_COHORT,
        "seeds": SEEDS,
        "cohort_summary": cohort_rows,
        "friedman_hv": fr_hv,
        "wilcoxon_all12": wilcoxon_rows,
    }
    summary_path = RESULTS_DIR / "vrp_large_scale_n55_equal_budget_summary.json"
    summary_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    md = [
        "# Equal-Time-Budget 10-Seed Solomon `n = 35, 55` Control Benchmark (Common Unified HV Box)",
        "",
        f"- **Hardware:** Apple M4 (16 GB RAM, macOS; matching Apple M-series `A2-Beam-VRP` provenance).",
        f"- **Normalization:** Common unified box `(c_min_union, c_ref_union)` across all 4 algorithms (zero lower/upper clamping; all Best-Cost Gaps $\\ge 0.00\\%$).",
        f"- **Budgets:** `n35 = {BUDGET_BY_COHORT['n35']:.1f} s`, `n55 = {BUDGET_BY_COHORT['n55']:.1f} s`; **Seeds:** `{len(SEEDS)}` (`0..9`); **Total validated baseline runs:** `{len(run_rows)}/{len(run_rows)}`.",
        f"- **Friedman HV ($\\chi^2 = {fr_hv['friedman_chi2']:.4f}$):** $p = {format_p(fr_hv['friedman_p'])}$ (Iman–Davenport $F = {fr_hv['iman_davenport_F']:.2f}$, $p = {format_p(fr_hv['iman_davenport_p'])}$).",
        "",
        "| Cohort | Algorithm | Seeds | Mean Norm. HV (± seed std) | Mean Pts | Best-Cost Gap (%) | Mean Min $\\Omega$ | Median Time (s) |",
        "| :---: | :--- | :---: | :---: | ---: | ---: | ---: | ---: |",
    ]
    for r in cohort_rows:
        hv_s = f"{r['mean_hv']:.4f}" + (f" ± {r['mean_within_seed_std']:.4f}" if r["n_seeds"] > 1 else "")
        md.append(
            f"| `{r['cohort']}` | `{r['algorithm']}` | {r['n_seeds']} | {hv_s} | {r['mean_pts']:.2f} | "
            f"{r['mean_cost_gap_pct']:.2f}% | {r['mean_min_omega']:.2f} | {r['median_time_s']:.3f} |"
        )
    md.extend([
        "",
        "## Paired Wilcoxon Signed-Rank Tests with Holm–Bonferroni Adjustment (`ALL` 12 Instances)",
        "",
        "| Metric | Comparison | W/T/L (`A2-Beam-VRP`) | $p_{\\text{raw}}$ | $p_{\\text{Holm}}$ | Rank-Biserial $r$ |",
        "| :--- | :--- | :---: | ---: | ---: | ---: |",
    ])
    for w in wilcoxon_rows:
        md.append(
            f"| {w['metric']} | `{w['comparison']}` | {w['wins_proposed']}/{w['ties']}/{w['wins_baseline']} | "
            f"{format_p(w['wilcoxon_p'])} | {format_p(w['p_holm'])} | {w['rank_biserial']:+.3f} |"
        )
    (RESULTS_DIR / "VRP_LARGE_SCALE_N55_EQUAL_BUDGET_REPORT.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    return run_rows, payload


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=1)
    ap.add_argument("--seeds", type=int, default=10)
    args = ap.parse_args()

    global SEEDS
    SEEDS = list(range(args.seeds))

    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    ref_bounds = load_frozen_reference_bounds()
    manifest = json.loads((LARGE_SUITE_DIR / "manifest.json").read_text(encoding="utf-8"))
    inst_paths = {item["instance_id"]: str(LARGE_SUITE_DIR / item["file"]) for item in manifest["instances"]}

    tasks = []
    for iid in sorted(inst_paths.keys()):
        for algo in BASELINES:
            for seed in SEEDS:
                tasks.append((inst_paths[iid], algo, seed))

    workers = pool_workers(args.workers)
    print(f"Running {len(tasks)} equal-budget baseline evaluations (workers={workers})...")
    t0 = time.perf_counter()
    if workers <= 1:
        raw_runs = [run_single_task(t) for t in tasks]
    else:
        raw_runs = run_parallel_ordered(run_single_task, tasks, workers=workers)
    print(f"Completed {len(raw_runs)} validated runs in {time.perf_counter() - t0:.1f}s.")

    run_rows, payload = summarize_and_write(raw_runs, ref_bounds)
    runs_csv = RESULTS_DIR / "vrp_large_scale_n55_equal_budget_runs.csv"
    with runs_csv.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(run_rows[0].keys()))
        w.writeheader()
        w.writerows(run_rows)

    print(json.dumps(payload["cohort_summary"], indent=2))


if __name__ == "__main__":
    main()
