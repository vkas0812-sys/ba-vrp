#!/usr/bin/env python3
"""Matheuristic Evo-HGS-LNS-9C + Gurobi 14.0.0 WLS Global SP-Polishing Benchmark
at n = 400, 500, 600 (Full 9-Constraint Multi-Depot BA-VRP, Late-Defuzzification alpha=0.80).

Strictly Pure Fixed-Station BA-VRP (`y_bar_w` exogenous, ZERO LRP `y_w`/`f_w`).
Requires an active Gurobi license (`GRB_LICENSE_FILE` in env or standard Gurobi paths).

Evaluates 8 instances (6 unseen TestLarge30 n=400 + generated vrp9_n500_01 + vrp9_n600_01) across:
  - Method A (`Evo-HGS-LNS-9C`): 0-MILP baseline for 100% T_max
  - Method B (`Evo-HGS+Gurobi-SP Equal-Budget`): 75% T_max Evo-HGS + 25% T_max Gurobi SP-Polish (total <= T_max)
  - Method C (`Evo-HGS+Gurobi-SP Post-Polish`): 100% T_max Evo-HGS + extra Delta_t Gurobi SP-Polish
"""
from __future__ import annotations

import os

for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[_v] = "1"

if "SSL_CERT_FILE" in os.environ and "GRB_CAFILE" not in os.environ:
    os.environ["GRB_CAFILE"] = os.environ["SSL_CERT_FILE"]

import argparse
import csv
import json
from pathlib import Path
import statistics
import sys
import time
from typing import Any

import gurobipy as gp
from gurobipy import GRB
import numpy as np
from scipy.sparse import coo_matrix

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from fast_core_bindings import FastVrp9cEngine  # noqa: E402
from generate_benchmark import build_pure_vrp_witness  # noqa: E402
from generate_largescale_benchmark import generate_largescale_instance  # noqa: E402
from hgs_lns_9c import HgsLnsGenome, solve_hgs_lns_9c  # noqa: E402
from largescale_common import (  # noqa: E402
    TIME_BUDGET_BY_COHORT,
    count_outsourced_trips,
    load_largescale_split,
    norm_hv,
    verify_front_with_validator,
)
from route_engine_9c import (  # noqa: E402
    PreparedInstance,
    RouteCol,
    pack_trips_into_vehicles,
    prepare_instance,
)
from solvers_eps_and_a2 import _col_late_omega, _dedup_frontier_solutions  # noqa: E402
from validator import validate_pure_vrp_solution  # noqa: E402


def build_stress_instance_and_witness(cfg: dict[str, Any]) -> tuple[PreparedInstance, dict[str, Any]]:
    inst = generate_largescale_instance(cfg)
    w_cost = build_pure_vrp_witness(
        inst, eps=50.0, prefer_washed_clean_return=False, alpha=0.80, defuzz_method="right_alpha_cut"
    )
    rep_c = validate_pure_vrp_solution(
        inst, w_cost, eps=50.0, alpha=0.80, defuzz_method="right_alpha_cut", defuzz_timing="late"
    )
    assert rep_c.feasible, f"Stress cost witness infeasible on {cfg['id']}: {rep_c.violations}"

    w_risk = None
    rep_r = None
    for target_eps in (20.0, 35.0, 50.0):
        try:
            cand = build_pure_vrp_witness(
                inst, eps=target_eps, prefer_washed_clean_return=True, alpha=0.80, defuzz_method="right_alpha_cut"
            )
            rc = validate_pure_vrp_solution(
                inst, cand, eps=50.0, alpha=0.80, defuzz_method="right_alpha_cut", defuzz_timing="late"
            )
            if rc.feasible:
                w_risk = cand
                rep_r = rc
                break
        except Exception:
            continue
    if w_risk is None or rep_r is None:
        w_risk = w_cost
        rep_r = rep_c
    p = prepare_instance(inst)
    w_entry = {
        "cost_witness": w_cost,
        "biosecure_witness": w_risk,
        "cost_val": {"total_cost": rep_c.total_cost, "omega_defuzz_late": rep_c.omega_defuzz},
        "risk_val": {"total_cost": rep_r.total_cost, "omega_defuzz_late": rep_r.omega_defuzz},
    }
    return p, w_entry


def build_polish_pool(
    p: PreparedInstance,
    fast: FastVrp9cEngine,
    hgs_res: dict[str, Any],
    max_total_cols: int = 35_000,
) -> tuple[list[RouteCol], list[list[RouteCol]]]:
    """Collect 100% of HGS frontier trip columns plus harvested LNS columns."""
    pool_map: dict[tuple[tuple[int, int], tuple[int, ...]], RouteCol] = {}
    frontier_cols_by_sol: list[list[RouteCol]] = []
    frontier_keys: set[tuple[tuple[int, int], tuple[int, ...]]] = set()

    for rec in hgs_res["front_records"]:
        scols = list(rec.get("selected_cols", []))
        if not scols:
            veh_map = {int(v["id"]): v for v in p.raw["vehicles"]}
            scols = []
            for raw_vid, trips in rec["solution"].get("vehicle_trips", {}).items():
                vobj = veh_map[int(raw_vid)]
                dep, vt = int(vobj["home_depot"]), int(vobj["type"])
                for t in trips:
                    rt = t["route"] if isinstance(t, dict) else t
                    c = fast.eval_trip(dep, vt, rt)
                    assert c is not None
                    scols.append(c)
        frontier_cols_by_sol.append(scols)
        for c in scols:
            k = (c.group_key, c.route)
            pool_map[k] = c
            frontier_keys.add(k)

    for c in hgs_res.get("harvested_cols", []):
        k = (c.group_key, c.route)
        if k not in pool_map:
            pool_map[k] = c

    if len(pool_map) > max_total_cols:
        keep_front = [pool_map[k] for k in frontier_keys]
        extras = [c for k, c in pool_map.items() if k not in frontier_keys]
        extras.sort(key=lambda c: (c.cost / max(1, len(c.farms)), c.omega_defuzz))
        rem = max(0, max_total_cols - len(keep_front))
        all_cols = keep_front + extras[:rem]
    else:
        all_cols = list(pool_map.values())

    return all_cols, frontier_cols_by_sol


def choose_eps_targets(
    front_records: list[dict[str, Any]], max_targets: int = 5
) -> list[tuple[float, dict[str, Any]]]:
    """Select min-cost, min-risk, and up to 3 interior Pareto knees with best warm-start record."""
    ordered = sorted(front_records, key=lambda r: (float(r["omega_defuzz"]), float(r["cost"])))
    if not ordered:
        return []
    best_cost_rec = min(ordered, key=lambda r: (float(r["cost"]), float(r["omega_defuzz"])))
    min_risk_rec = ordered[0]
    targets: list[tuple[float, dict[str, Any]]] = [(float("inf"), best_cost_rec)]

    if len(ordered) >= 2 and abs(float(min_risk_rec["omega_defuzz"]) - float(best_cost_rec["omega_defuzz"])) > 1e-4:
        targets.append((float(min_risk_rec["omega_defuzz"]) + 0.01, min_risk_rec))

    interior = [r for r in ordered[1:-1]] if len(ordered) > 2 else []
    n_int = min(max(0, max_targets - len(targets)), len(interior))
    if n_int > 0:
        for i in range(n_int):
            pos = int(round((i + 1) * (len(interior) + 1) / (n_int + 1))) - 1
            pos = max(0, min(len(interior) - 1, pos))
            rec = interior[pos]
            eps_val = float(rec["omega_defuzz"]) + 0.01
            if not any(abs(t[0] - eps_val) < 1e-3 for t in targets):
                targets.append((eps_val, rec))
    return targets


def solve_gurobi_sp_single(
    p: PreparedInstance,
    valid: list[RouteCol],
    eps: float,
    alpha: float,
    warm_cols: list[RouteCol],
    grb_env: gp.Env,
    time_limit_s: float,
    mode: str = "A1",
    max_lazy_cuts: int = 2,
) -> tuple[dict[str, Any] | None, int, float]:
    n_f = p.n_farms
    n_ws = p.n_active_ws
    nC = len(valid)
    idx_omM = nC
    idx_omR = nC + 1
    nVars = nC + 2
    theta = 1e-4

    c_vec = np.zeros(nVars, dtype=np.float64)
    lb = np.zeros(nVars, dtype=np.float64)
    ub = np.full(nVars, GRB.INFINITY, dtype=np.float64)
    vtypes = np.array([GRB.BINARY] * nC + [GRB.CONTINUOUS, GRB.CONTINUOUS])

    for k, col in enumerate(valid):
        ub[k] = 1.0
        c_vec[k] = float(col.cost)
    if mode == "A1":
        c_vec[idx_omM] = theta * alpha
        c_vec[idx_omR] = theta * (1.0 - alpha)

    rows_i: list[int] = []
    cols_i: list[int] = []
    vals: list[float] = []
    senses: list[str] = []
    rhs_list: list[float] = []
    rid = 0

    def add_row(entries: list[tuple[int, float]], sense: str, rhs_val: float) -> None:
        nonlocal rid
        for cl, vl in entries:
            rows_i.append(rid)
            cols_i.append(cl)
            vals.append(vl)
        senses.append(sense)
        rhs_list.append(float(rhs_val))
        rid += 1

    # G9 farm coverage + map for epigraph
    farm_cols: list[list[int]] = [[] for _ in range(n_f)]
    col_key_to_idx: dict[tuple[tuple[int, int], tuple[int, ...]], int] = {}
    for k, col in enumerate(valid):
        col_key_to_idx[(col.group_key, col.route)] = k
        for f in col.farms:
            farm_cols[p.farm_to_idx[f]].append(k)

    for fi in range(n_f):
        if not farm_cols[fi]:
            return None, 0, 0.0
        add_row([(k, 1.0) for k in farm_cols[fi]], "=", 1.0)

    # G1 station capacities
    for wi in range(n_ws):
        ent = [(k, float(valid[k].wuse[wi])) for k in range(nC) if valid[k].wuse[wi] > 0]
        if ent:
            add_row(ent, "<", float(p.ws_cap))

    # G8 group trip-count and shift-duration relaxations
    for gk in sorted(p.group_specs):
        vehs = p.vehicles_by_group[gk]
        k_cnt = len(vehs)
        gk_cols = [k for k in range(nC) if valid[k].group_key == gk]
        if gk_cols:
            add_row([(k, 1.0) for k in gk_cols], "<", float(k_cnt * p.max_trips_per_vehicle))
            dep = gk[0]
            dur_ent = [(k, float(valid[k].min_end_time - p.tw_open[dep] + p.reload_time)) for k in gk_cols]
            add_row(
                dur_ent, "<", float(k_cnt) * (min(p.tw_close[dep], p.horizon) - p.tw_open[dep] + p.reload_time)
            )

    # G2 degree-aggregated Late-Defuzz epigraph
    for fi in range(n_f):
        ent_M = [(k, float(valid[k].omega_tfn[1])) for k in farm_cols[fi] if valid[k].omega_tfn[1] > 0.0]
        if ent_M:
            add_row(ent_M + [(idx_omM, -1.0)], "<", 0.0)
        ent_R = [(k, float(valid[k].omega_tfn[2])) for k in farm_cols[fi] if valid[k].omega_tfn[2] > 0.0]
        if ent_R:
            add_row(ent_R + [(idx_omR, -1.0)], "<", 0.0)

    if np.isfinite(eps):
        add_row([(idx_omM, alpha), (idx_omR, 1.0 - alpha)], "<", float(eps) + 1e-6)

    mat = coo_matrix((vals, (rows_i, cols_i)), shape=(rid, nVars)).tocsr()
    senses_a = np.array(senses)
    rhs_a = np.array(rhs_list, dtype=float)

    m = gp.Model(env=grb_env)
    m.setParam("TimeLimit", max(0.20, float(time_limit_s)))
    m.setParam("MIPGap", 0.0)
    m.setParam("MIPGapAbs", 0.0)
    m.setParam("Threads", 1)

    x = m.addMVar(shape=nVars, lb=lb, ub=ub, obj=c_vec, vtype=vtypes)
    eq_m = senses_a == "="
    le_m = senses_a == "<"
    if np.any(eq_m):
        m.addMConstr(mat[eq_m], x, GRB.EQUAL, rhs_a[eq_m])
    if np.any(le_m):
        m.addMConstr(mat[le_m], x, GRB.LESS_EQUAL, rhs_a[le_m])

    # Warm-start from HGS solution if every trip is in `valid`
    warm_indices = [col_key_to_idx.get((c.group_key, c.route)) for c in warm_cols]
    if warm_indices and all(wi is not None for wi in warm_indices):
        start_vec = np.zeros(nVars, dtype=np.float64)
        for wi in warm_indices:
            assert wi is not None
            start_vec[wi] = 1.0
        start_vec[idx_omM] = max(c.omega_tfn[1] for c in warm_cols)
        start_vec[idx_omR] = max(c.omega_tfn[2] for c in warm_cols)
        x.Start = start_vec

    solves = 0
    pure_s = 0.0
    out_rec = None
    try:
        for _ in range(max_lazy_cuts):
            t_o = time.perf_counter()
            m.optimize()
            pure_s += time.perf_counter() - t_o
            solves += 1
            if m.SolCount == 0:
                break
            x_sol = x.X.copy()
            sel_idx = [k for k in range(nC) if x_sol[k] > 0.5]
            sel_cols = [valid[k] for k in sel_idx]
            sol = pack_trips_into_vehicles(p, sel_cols)
            if sol is not None:
                out_rec = {
                    "cost": float(sum(c.cost for c in sel_cols)),
                    "omega_defuzz": _col_late_omega(sel_cols, alpha=alpha),
                    "omega_tfn": (
                        max(c.omega_tfn[0] for c in sel_cols),
                        max(c.omega_tfn[1] for c in sel_cols),
                        max(c.omega_tfn[2] for c in sel_cols),
                    ),
                    "solution": sol,
                    "selected_cols": sel_cols,
                    "optimal_milp": (m.Status == GRB.OPTIMAL),
                }
                break
            # Lazy G8 no-good cut
            m.addConstr(gp.quicksum(x[k] for k in sel_idx) <= float(len(sel_idx) - 1))
    finally:
        m.dispose()

    return out_rec, solves, pure_s * 1000.0


def run_gurobi_polish_stage(
    p: PreparedInstance,
    fast: FastVrp9cEngine,
    hgs_res: dict[str, Any],
    grb_env: gp.Env,
    polish_budget_s: float,
    alpha: float = 0.80,
) -> dict[str, Any]:
    t0 = time.perf_counter()
    deadline = t0 + polish_budget_s
    all_cols, _ = build_polish_pool(p, fast, hgs_res, max_total_cols=35_000)
    targets = choose_eps_targets(hgs_res["front_records"], max_targets=5)

    merged_recs = list(hgs_res["front_records"])
    total_solves = 0
    pure_ms_sum = 0.0
    improved_pts = 0

    for idx_t, (eps, warm_rec) in enumerate(targets):
        rem_s = deadline - time.perf_counter()
        if rem_s < 0.25:
            break
        n_rem = len(targets) - idx_t
        per_t = max(0.30, rem_s / max(1, n_rem))
        valid = [c for c in all_cols if c.omega_defuzz <= eps + 1e-6]
        warm_cols = list(warm_rec.get("selected_cols", []))
        rec, n_s, p_ms = solve_gurobi_sp_single(
            p, valid, eps=eps, alpha=alpha, warm_cols=warm_cols, grb_env=grb_env, time_limit_s=per_t
        )
        total_solves += n_s
        pure_ms_sum += p_ms
        if rec is not None:
            merged_recs.append(rec)
            if rec["cost"] < float(warm_rec["cost"]) - 1e-4 or rec["omega_defuzz"] < float(warm_rec["omega_defuzz"]) - 1e-4:
                improved_pts += 1

    front, _, _ = _dedup_frontier_solutions(merged_recs, tol=1e-6)
    return {
        "front_records": front,
        "pool_cols": len(all_cols),
        "sp_solves": total_solves,
        "sp_improved_pts": improved_pts,
        "grb_pure_ms": pure_ms_sum,
        "polish_wall_s": time.perf_counter() - t0,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run n=400..600 Evo-HGS + Gurobi SP-Polishing benchmark")
    parser.add_argument("--out-dir", type=Path, default=HERE / "results", help="Output directory for CSV/JSON")
    args = parser.parse_args(argv)
    out_dir = args.out_dir
    out_dir.mkdir(parents=True, exist_ok=True)

    evo_blob = json.loads((HERE / "results" / "evolved_largescale_hgs_best.json").read_text(encoding="utf-8"))
    evo_genome = HgsLnsGenome.from_dict(evo_blob["genome"])

    entries_test, preps_test, wits_test, _ = load_largescale_split("test")
    n400_items: list[tuple[str, str, PreparedInstance, dict[str, Any], float]] = []
    for e in entries_test:
        if e["cohort"] == "n400":
            iid = e["instance_id"]
            n400_items.append((iid, "n400", preps_test[iid], wits_test[iid], float(TIME_BUDGET_BY_COHORT["n400"])))
    assert len(n400_items) == 6

    stress_cfgs = [
        {
            "id": "vrp9_n500_01",
            "cohort": "n500",
            "split": "stress",
            "layout": "mixed",
            "fuzzy_regime": "moderate_epistemic",
            "seed": 6501,
            "n_depots": 5,
            "n_farms": 500,
            "n_ws": 28,
            "n_active_ws": 16,
            "n_zones": 9,
            "fleet": (50, 50, 32),
            "budget_s": 14.0,
        },
        {
            "id": "vrp9_n600_01",
            "cohort": "n600",
            "split": "stress",
            "layout": "clustered",
            "fuzzy_regime": "high_conflict_svns",
            "seed": 6601,
            "n_depots": 5,
            "n_farms": 600,
            "n_ws": 30,
            "n_active_ws": 18,
            "n_zones": 9,
            "fleet": (60, 60, 40),
            "budget_s": 18.0,
        },
    ]
    stress_items: list[tuple[str, str, PreparedInstance, dict[str, Any], float]] = []
    for cfg in stress_cfgs:
        print(f"Generating & verifying witness for {cfg['id']} (n={cfg['n_farms']})...", flush=True)
        p_s, w_s = build_stress_instance_and_witness(cfg)
        stress_items.append((cfg["id"], cfg["cohort"], p_s, w_s, float(cfg["budget_s"])))

    all_items = n400_items + stress_items

    grb_env = gp.Env(empty=True)
    grb_env.setParam("OutputFlag", 0)
    grb_env.setParam("Threads", 1)
    grb_env.setParam("WLSTokenDuration", 5)
    grb_env.start()

    try:
        seed = 42
        raw_rows: list[dict[str, Any]] = []
        pts_by_iid: dict[str, list[tuple[float, float]]] = {}

        print("\n=== Evo-HGS-LNS-9C vs Evo-HGS+Gurobi-SP-Polish (n = 400, 500, 600; Threads = 1) ===", flush=True)
        for idx, (iid, cohort, p, w_entry, budget_s) in enumerate(all_items, 1):
            pts_by_iid[iid] = []
            fast = FastVrp9cEngine(p, alpha=0.80)
            post_delta_s = 3.0 if cohort == "n400" else (4.5 if cohort == "n500" else 6.0)
            eq_hgs_s = 0.75 * budget_s
            eq_grb_s = 0.25 * budget_s

            print(f"\n[{idx}/8] {iid} ({cohort}, n={p.n_farms}, T_max={budget_s:.1f}s)", flush=True)

            res_a = solve_hgs_lns_9c(p, fast, w_entry, budget_s, seed=seed + idx, genome=evo_genome)
            ok_a, errs_a, cd_a, od_a = verify_front_with_validator(p, res_a["front_records"], alpha=0.80)
            assert ok_a, f"Method A validator fail on {iid}: {errs_a[:3]}"

            pol_c = run_gurobi_polish_stage(p, fast, res_a, grb_env, polish_budget_s=post_delta_s, alpha=0.80)
            ok_c, errs_c, cd_c, od_c = verify_front_with_validator(p, pol_c["front_records"], alpha=0.80)
            assert ok_c, f"Method C validator fail on {iid}: {errs_c[:3]}"

            t_b0 = time.perf_counter()
            res_b_hgs = solve_hgs_lns_9c(p, fast, w_entry, eq_hgs_s, seed=seed + idx, genome=evo_genome)
            pol_b = run_gurobi_polish_stage(p, fast, res_b_hgs, grb_env, polish_budget_s=eq_grb_s, alpha=0.80)
            b_total_s = time.perf_counter() - t_b0
            ok_b, errs_b, cd_b, od_b = verify_front_with_validator(p, pol_b["front_records"], alpha=0.80)
            assert ok_b, f"Method B validator fail on {iid}: {errs_b[:3]}"

            records_by_method = [
                ("Evo-HGS-LNS-9C", res_a["front_records"], float(res_a["runtime_s"]), 0, 0, 0, 0.0, max(cd_a, od_a)),
                ("Evo-HGS+Gurobi-SP (EqBudget)", pol_b["front_records"], b_total_s, pol_b["pool_cols"], pol_b["sp_solves"], pol_b["sp_improved_pts"], pol_b["grb_pure_ms"], max(cd_b, od_b)),
                ("Evo-HGS+Gurobi-SP (PostPolish)", pol_c["front_records"], float(res_a["runtime_s"]) + pol_c["polish_wall_s"], pol_c["pool_cols"], pol_c["sp_solves"], pol_c["sp_improved_pts"], pol_c["grb_pure_ms"], max(cd_c, od_c)),
            ]

            for mname, f_recs, rt_s, p_cols, n_sp, n_imp, grb_ms, max_dr in records_by_method:
                f_pts = [(float(r["cost"]), float(r["omega_defuzz"])) for r in f_recs]
                pts_by_iid[iid].extend(f_pts)
                best_c = min(f_recs, key=lambda r: (float(r["cost"]), float(r["omega_defuzz"])))
                min_r = min(f_recs, key=lambda r: (float(r["omega_defuzz"]), float(r["cost"])))
                out_t = count_outsourced_trips(p, best_c["solution"])
                raw_rows.append(
                    {
                        "instance_id": iid,
                        "cohort": cohort,
                        "n_farms": p.n_farms,
                        "method": mname,
                        "budget_s": budget_s,
                        "runtime_s": round(rt_s, 3),
                        "best_cost": round(float(best_c["cost"]), 2),
                        "min_omega_late": round(float(min_r["omega_defuzz"]), 4),
                        "n_pareto_pts": len(f_recs),
                        "outsourced_trips": out_t,
                        "pool_cols": p_cols,
                        "sp_mip_solves": n_sp,
                        "sp_improved_pts": n_imp,
                        "grb_pure_ms": round(grb_ms, 2),
                        "max_drift": round(max_dr, 7),
                        "front_pts": f_pts,
                    }
                )

        ref_by_iid: dict[str, tuple[float, float]] = {}
        for iid, pts in pts_by_iid.items():
            ref_by_iid[iid] = (round(max(c for c, _ in pts) * 1.05 + 1.0, 2), round(max(o for _, o in pts) * 1.05 + 1.0, 2))

        base_cost_by_iid = {r["instance_id"]: r["best_cost"] for r in raw_rows if r["method"] == "Evo-HGS-LNS-9C"}
        csv_rows: list[dict[str, Any]] = []
        for r in raw_rows:
            hv = norm_hv(r["front_pts"], ref_by_iid[r["instance_id"]])
            bc0 = base_cost_by_iid[r["instance_id"]]
            csv_rows.append(
                {
                    "instance_id": r["instance_id"],
                    "cohort": r["cohort"],
                    "n_farms": r["n_farms"],
                    "method": r["method"],
                    "budget_s": r["budget_s"],
                    "runtime_s": r["runtime_s"],
                    "norm_hv": round(hv, 5),
                    "best_cost": r["best_cost"],
                    "cost_delta_vs_hgs_pct": round((r["best_cost"] - bc0) / bc0 * 100.0, 3),
                    "min_omega_late": r["min_omega_late"],
                    "n_pareto_pts": r["n_pareto_pts"],
                    "outsourced_trips": r["outsourced_trips"],
                    "pool_cols": r["pool_cols"],
                    "sp_mip_solves": r["sp_mip_solves"],
                    "sp_improved_pts": r["sp_improved_pts"],
                    "grb_pure_ms": r["grb_pure_ms"],
                    "max_drift": r["max_drift"],
                }
            )

        with (out_dir / "hgs_gurobi_sp_polish_n400plus_runs.csv").open("w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=list(csv_rows[0].keys()))
            w.writeheader()
            w.writerows(csv_rows)

        summary: dict[str, Any] = {"instances": len(all_items), "validator_pass_runs": len(csv_rows), "by_method": {}, "by_cohort": {}}
        for mname in ("Evo-HGS-LNS-9C", "Evo-HGS+Gurobi-SP (EqBudget)", "Evo-HGS+Gurobi-SP (PostPolish)"):
            sub = [r for r in csv_rows if r["method"] == mname]
            summary["by_method"][mname] = {
                "mean_hv": round(statistics.mean(r["norm_hv"] for r in sub), 5),
                "mean_best_cost": round(statistics.mean(r["best_cost"] for r in sub), 2),
                "mean_cost_delta_pct": round(statistics.mean(r["cost_delta_vs_hgs_pct"] for r in sub), 3),
                "mean_min_omega": round(statistics.mean(r["min_omega_late"] for r in sub), 3),
                "mean_runtime_s": round(statistics.mean(r["runtime_s"] for r in sub), 3),
                "wins_best_cost_vs_hgs": sum(1 for r in sub if r["best_cost"] < base_cost_by_iid[r["instance_id"]] - 1e-4),
                "losses_best_cost_vs_hgs": sum(1 for r in sub if r["best_cost"] > base_cost_by_iid[r["instance_id"]] + 1e-4),
            }
        for coh in ("n400", "n500", "n600"):
            summary["by_cohort"][coh] = {}
            for mname in ("Evo-HGS-LNS-9C", "Evo-HGS+Gurobi-SP (EqBudget)", "Evo-HGS+Gurobi-SP (PostPolish)"):
                sub = [r for r in csv_rows if r["cohort"] == coh and r["method"] == mname]
                summary["by_cohort"][coh][mname] = {
                    "n": len(sub),
                    "mean_hv": round(statistics.mean(r["norm_hv"] for r in sub), 5),
                    "mean_best_cost": round(statistics.mean(r["best_cost"] for r in sub), 2),
                    "mean_cost_delta_pct": round(statistics.mean(r["cost_delta_vs_hgs_pct"] for r in sub), 3),
                    "mean_min_omega": round(statistics.mean(r["min_omega_late"] for r in sub), 3),
                    "mean_pool_cols": round(statistics.mean(r["pool_cols"] for r in sub), 1),
                    "mean_grb_pure_ms": round(statistics.mean(r["grb_pure_ms"] for r in sub), 1),
                }

        (out_dir / "hgs_gurobi_sp_polish_n400plus_summary.json").write_text(
            json.dumps(summary, indent=2) + "\n", encoding="utf-8"
        )
        print(json.dumps(summary, indent=2), flush=True)
        return 0
    finally:
        grb_env.dispose()


if __name__ == "__main__":
    raise SystemExit(main())
