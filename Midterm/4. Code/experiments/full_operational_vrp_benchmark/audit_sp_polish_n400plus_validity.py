#!/usr/bin/env python3
"""Forensic Scientific Audit of Evo-HGS-LNS-9C + Gurobi SP-Polishing
on n = 400, 500, 600 (5 depots, 13-18 active C&D wash stations, up to 160 heterogeneous trucks).

Strictly Pure Fixed-Station BA-VRP (`y_bar_w` exogenous, ZERO LRP `y_w`/`f_w`).
Requires an active Gurobi license (`GRB_LICENSE_FILE` in env or standard Gurobi paths).

Audits 4 adversarial hypotheses against the SP-Polishing cost savings:
  H1 (Extra Wall-Clock Time): Compare PostPolish (T_max + Delta_t) vs HGS_SameTime (T_max + Delta_t) and HGS_2x (2*T_max).
  H2 (Risk-Ceiling Creep): Compare PostPolish_Free (eps = inf) vs PostPolish_StrictDom (eps = omega_1x_best_cost + 1e-4).
  H3 (Single-Seed Luck): Evaluate 3 seeds (42, 142, 242) across n400/n500/n600 representatives.
  H4 (G1-G9 Constraint Leak / Accounting Drift): Independent validate_pure_vrp_solution check on 100% of runs,
     plus exact farm coverage, max_ws <= ws_cap, trip/travel/wash cost decomposition, and % recombined routes.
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
import math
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
from hgs_lns_9c import HgsLnsGenome, solve_hgs_lns_9c  # noqa: E402
from largescale_common import TIME_BUDGET_BY_COHORT, count_outsourced_trips, load_largescale_split  # noqa: E402
from route_engine_9c import PreparedInstance, RouteCol, pack_trips_into_vehicles  # noqa: E402
from run_hgs_gurobi_sp_polish_n400plus import (  # noqa: E402
    build_polish_pool,
    build_stress_instance_and_witness,
)
from solvers_eps_and_a2 import _col_late_omega  # noqa: E402
from validator import validate_pure_vrp_solution  # noqa: E402


def _trip_keys_from_record(rec: dict[str, Any]) -> set[tuple[tuple[int, int], tuple[int, ...]]]:
    scols = list(rec.get("selected_cols", []))
    if scols:
        return {(c.group_key, c.route) for c in scols}
    raise ValueError("Record missing selected_cols")


def solve_gurobi_sp_single_audited(
    p: PreparedInstance,
    valid: list[RouteCol],
    eps: float,
    alpha: float,
    warm_cols: list[RouteCol],
    grb_env: gp.Env,
    time_limit_s: float,
    mode: str = "A1",
    max_lazy_cuts: int = 3,
) -> dict[str, Any]:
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

    farm_cols: list[list[int]] = [[] for _ in range(n_f)]
    col_key_to_idx: dict[tuple[tuple[int, int], tuple[int, ...]], int] = {}
    for k, col in enumerate(valid):
        col_key_to_idx[(col.group_key, col.route)] = k
        for f in col.farms:
            farm_cols[p.farm_to_idx[f]].append(k)

    for fi in range(n_f):
        if not farm_cols[fi]:
            return {"rec": None, "solves": 0, "pure_ms": 0.0, "mip_gap_pct": None, "obj_bound": None, "status": -1}
        add_row([(k, 1.0) for k in farm_cols[fi]], "=", 1.0)

    for wi in range(n_ws):
        ent = [(k, float(valid[k].wuse[wi])) for k in range(nC) if valid[k].wuse[wi] > 0]
        if ent:
            add_row(ent, "<", float(p.ws_cap))

    for gk in sorted(p.group_specs):
        vehs = p.vehicles_by_group[gk]
        k_cnt = len(vehs)
        gk_cols = [k for k in range(nC) if valid[k].group_key == gk]
        if gk_cols:
            add_row([(k, 1.0) for k in gk_cols], "<", float(k_cnt * p.max_trips_per_vehicle))
            dep = gk[0]
            dur_ent = [(k, float(valid[k].min_end_time - p.tw_open[dep] + p.reload_time)) for k in gk_cols]
            add_row(dur_ent, "<", float(k_cnt) * (min(p.tw_close[dep], p.horizon) - p.tw_open[dep] + p.reload_time))

    for fi in range(n_f):
        ent_M = [(k, float(valid[k].omega_tfn[1])) for k in farm_cols[fi] if valid[k].omega_tfn[1] > 0.0]
        if ent_M:
            add_row(ent_M + [(idx_omM, -1.0)], "<", 0.0)
        ent_R = [(k, float(valid[k].omega_tfn[2])) for k in farm_cols[fi] if valid[k].omega_tfn[2] > 0.0]
        if ent_R:
            add_row(ent_R + [(idx_omR, -1.0)], "<", 0.0)

    if math.isfinite(eps):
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
    mip_gap_pct = None
    obj_bound = None
    status = -1

    try:
        for _ in range(max_lazy_cuts):
            t_o = time.perf_counter()
            m.optimize()
            pure_s += time.perf_counter() - t_o
            solves += 1
            status = int(m.Status)
            if m.SolCount == 0:
                break
            if math.isfinite(m.MIPGap):
                mip_gap_pct = float(m.MIPGap) * 100.0
            if math.isfinite(m.ObjBound):
                obj_bound = float(m.ObjBound)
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
            m.addConstr(gp.quicksum(x[k] for k in sel_idx) <= float(len(sel_idx) - 1))
    finally:
        m.dispose()

    return {
        "rec": out_rec,
        "solves": solves,
        "pure_ms": pure_s * 1000.0,
        "mip_gap_pct": mip_gap_pct,
        "obj_bound": obj_bound,
        "status": status,
    }


def audit_solution_details(
    p: PreparedInstance,
    fast: FastVrp9cEngine,
    rec: dict[str, Any],
    hgs1x_trip_keys: set[tuple[tuple[int, int], tuple[int, ...]]],
    hgs1x_front_keys: set[tuple[tuple[int, int], tuple[int, ...]]],
) -> dict[str, Any]:
    sol = rec["solution"]
    rep = validate_pure_vrp_solution(
        p.raw, sol, eps=float("inf"), alpha=0.80, defuzz_method="right_alpha_cut", defuzz_timing="late"
    )
    cost_drift = abs(float(rep.total_cost) - float(rec["cost"]))
    omega_drift = abs(float(rep.omega_defuzz) - float(rec["omega_defuzz"]))

    farm_set = set(p.farms)
    ws_set = set(p.active_stations)
    farm_visits: dict[int, int] = {f: 0 for f in farm_set}
    ws_visits: dict[int, int] = {w: 0 for w in ws_set}
    for _vid, trips in sol.get("vehicle_trips", {}).items():
        for t in trips:
            rt = t["route"] if isinstance(t, dict) else t
            for node in rt:
                if node in farm_visits:
                    farm_visits[node] += 1
                elif node in ws_visits:
                    ws_visits[node] += 1

    exact_coverage_ok = all(cnt == 1 for cnt in farm_visits.values()) and len(farm_visits) == p.n_farms
    max_ws_used = max(ws_visits.values()) if ws_visits else 0
    ws_cap_ok = max_ws_used <= p.ws_cap

    assert rep.feasible, f"Validator failed: {rep.violations[:3]}"
    assert exact_coverage_ok, "Farm coverage check failed"
    assert ws_cap_ok, f"Wash station capacity violated: {max_ws_used} > {p.ws_cap}"
    assert cost_drift < 1e-4 and omega_drift < 1e-4, f"Accounting drift: cost={cost_drift}, omega={omega_drift}"

    scols = list(rec.get("selected_cols", []))
    if scols:
        trip_keys = {(c.group_key, c.route) for c in scols}
    else:
        veh_map = {int(v["id"]): v for v in p.raw["vehicles"]}
        trip_keys = set()
        for raw_vid, trips in sol.get("vehicle_trips", {}).items():
            vobj = veh_map[int(raw_vid)]
            dep, vt = int(vobj["home_depot"]), int(vobj["type"])
            for t in trips:
                rt = tuple(t["route"] if isinstance(t, dict) else t)
                c = fast.eval_trip(dep, vt, list(rt))
                assert c is not None
                trip_keys.add((c.group_key, c.route))

    n_trips = len(rep.trip_summaries)
    n_washes = sum(int(t["washes"]) for t in rep.trip_summaries)
    out_trips = count_outsourced_trips(p, sol)

    new_vs_1x = [k for k in trip_keys if k not in hgs1x_trip_keys]
    from_other_front = [k for k in new_vs_1x if k in hgs1x_front_keys]
    from_harvested = [k for k in new_vs_1x if k not in hgs1x_front_keys]

    return {
        "feasible": True,
        "exact_coverage_ok": exact_coverage_ok,
        "ws_cap_ok": ws_cap_ok,
        "max_ws_used": max_ws_used,
        "ws_cap": p.ws_cap,
        "total_cost": round(float(rep.total_cost), 2),
        "travel_cost": round(float(rep.travel_cost), 2),
        "wash_cost": round(float(rep.wash_cost), 2),
        "fleet_fixed_cost": round(float(rep.fleet_fixed_cost), 2),
        "omega_defuzz": round(float(rep.omega_defuzz), 4),
        "cost_drift": round(cost_drift, 7),
        "omega_drift": round(omega_drift, 7),
        "n_trips": n_trips,
        "n_washes": n_washes,
        "outsourced_trips": out_trips,
        "recombined_trips": len(new_vs_1x),
        "recombined_pct": round(100.0 * len(new_vs_1x) / max(1, n_trips), 2),
        "from_other_front_trips": len(from_other_front),
        "from_harvested_trips": len(from_harvested),
    }


def _best_cost_rec(front_records: list[dict[str, Any]]) -> dict[str, Any]:
    return min(front_records, key=lambda r: (float(r["cost"]), float(r["omega_defuzz"])))


def run_postpolish_variant(
    p: PreparedInstance,
    all_cols: list[RouteCol],
    base_rec: dict[str, Any],
    grb_env: gp.Env,
    eps: float,
    budget_s: float,
) -> tuple[dict[str, Any], dict[str, Any]]:
    t0 = time.perf_counter()
    valid = [c for c in all_cols if c.omega_defuzz <= eps + 1e-6]
    warm_cols = list(base_rec.get("selected_cols", []))
    res_sp = solve_gurobi_sp_single_audited(
        p, valid, eps=eps, alpha=0.80, warm_cols=warm_cols, grb_env=grb_env, time_limit_s=budget_s
    )
    wall_s = time.perf_counter() - t0
    rec = res_sp["rec"] if res_sp["rec"] is not None else base_rec
    if (float(rec["cost"]), float(rec["omega_defuzz"])) > (float(base_rec["cost"]), float(base_rec["omega_defuzz"])):
        rec = base_rec
    meta = {
        "pool_cols": len(all_cols),
        "valid_cols": len(valid),
        "sp_solves": res_sp["solves"],
        "grb_pure_ms": round(res_sp["pure_ms"], 2),
        "polish_wall_s": round(wall_s, 3),
        "mip_gap_pct": round(res_sp["mip_gap_pct"], 3) if res_sp["mip_gap_pct"] is not None else None,
        "optimal_milp": bool(res_sp["rec"] is not None and res_sp["rec"].get("optimal_milp", False)),
    }
    return rec, meta


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Forensic validity audit of n=400..600 Evo-HGS + Gurobi SP-Polishing")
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
        p_s, w_s = build_stress_instance_and_witness(cfg)
        stress_items.append((cfg["id"], cfg["cohort"], p_s, w_s, float(cfg["budget_s"])))

    all_items = n400_items + stress_items

    grb_env = gp.Env(empty=True)
    grb_env.setParam("OutputFlag", 0)
    grb_env.setParam("Threads", 1)
    grb_env.setParam("WLSTokenDuration", 5)
    grb_env.start()

    try:
        part1_rows: list[dict[str, Any]] = []
        part2_rows: list[dict[str, Any]] = []
        rep_part2_ids = {"vrp9_n400_05", "vrp9_n500_01", "vrp9_n600_01"}
        cached_seed42_part2: list[dict[str, Any]] = []

        print("=== AUDIT PART 1: 8 Instances x 5 Variants (Seed = 42, Threads = 1) ===", flush=True)
        for idx, (iid, cohort, p, w_entry, t_max) in enumerate(all_items, 1):
            delta_t = 3.0 if cohort == "n400" else (4.5 if cohort == "n500" else 6.0)
            fast = FastVrp9cEngine(p, alpha=0.80)
            seed_val = 42 + idx

            res_1x = solve_hgs_lns_9c(p, fast, w_entry, t_max, seed=seed_val, genome=evo_genome)
            best_1x = _best_cost_rec(res_1x["front_records"])
            hgs1x_keys = _trip_keys_from_record(best_1x)
            all_cols, _ = build_polish_pool(p, fast, res_1x, max_total_cols=35_000)
            hgs1x_front_keys = {(c.group_key, c.route) for rec in res_1x["front_records"] for c in rec.get("selected_cols", [])}
            aud_1x = audit_solution_details(p, fast, best_1x, hgs1x_keys, hgs1x_front_keys)

            res_same = solve_hgs_lns_9c(p, fast, w_entry, t_max + delta_t, seed=seed_val, genome=evo_genome)
            best_same = _best_cost_rec(res_same["front_records"])
            aud_same = audit_solution_details(p, fast, best_same, hgs1x_keys, hgs1x_front_keys)

            res_2x = solve_hgs_lns_9c(p, fast, w_entry, 2.0 * t_max, seed=seed_val, genome=evo_genome)
            best_2x = _best_cost_rec(res_2x["front_records"])
            aud_2x = audit_solution_details(p, fast, best_2x, hgs1x_keys, hgs1x_front_keys)

            best_free, meta_free = run_postpolish_variant(
                p, all_cols, best_1x, grb_env, eps=float("inf"), budget_s=delta_t
            )
            aud_free = audit_solution_details(p, fast, best_free, hgs1x_keys, hgs1x_front_keys)

            strict_eps = float(best_1x["omega_defuzz"]) + 1e-4
            best_strict, meta_strict = run_postpolish_variant(
                p, all_cols, best_1x, grb_env, eps=strict_eps, budget_s=delta_t
            )
            aud_strict = audit_solution_details(p, fast, best_strict, hgs1x_keys, hgs1x_front_keys)

            c_1x = aud_1x["total_cost"]
            o_1x = aud_1x["omega_defuzz"]
            c_same = aud_same["total_cost"]
            c_2x = aud_2x["total_cost"]

            variants = [
                ("HGS_1x", t_max, float(res_1x["runtime_s"]), aud_1x, {"pool_cols": 0, "valid_cols": 0, "sp_solves": 0, "grb_pure_ms": 0.0, "mip_gap_pct": None, "optimal_milp": False}),
                ("HGS_SameTime", t_max + delta_t, float(res_same["runtime_s"]), aud_same, {"pool_cols": 0, "valid_cols": 0, "sp_solves": 0, "grb_pure_ms": 0.0, "mip_gap_pct": None, "optimal_milp": False}),
                ("HGS_2x", 2.0 * t_max, float(res_2x["runtime_s"]), aud_2x, {"pool_cols": 0, "valid_cols": 0, "sp_solves": 0, "grb_pure_ms": 0.0, "mip_gap_pct": None, "optimal_milp": False}),
                ("PostPolish_Free", t_max + delta_t, float(res_1x["runtime_s"]) + meta_free["polish_wall_s"], aud_free, meta_free),
                ("PostPolish_StrictDom", t_max + delta_t, float(res_1x["runtime_s"]) + meta_strict["polish_wall_s"], aud_strict, meta_strict),
            ]

            for vname, bud_s, rt_s, aud, meta in variants:
                row = {
                    "instance_id": iid,
                    "cohort": cohort,
                    "n_farms": p.n_farms,
                    "seed_base": 42,
                    "idx": idx,
                    "variant": vname,
                    "budget_s": round(bud_s, 2),
                    "runtime_s": round(rt_s, 3),
                    "total_cost": aud["total_cost"],
                    "travel_cost": aud["travel_cost"],
                    "wash_cost": aud["wash_cost"],
                    "fleet_fixed_cost": aud["fleet_fixed_cost"],
                    "omega_defuzz": aud["omega_defuzz"],
                    "delta_cost_vs_1x_pct": round((aud["total_cost"] - c_1x) / c_1x * 100.0, 3),
                    "delta_cost_vs_sametime_pct": round((aud["total_cost"] - c_same) / c_same * 100.0, 3),
                    "delta_cost_vs_2x_pct": round((aud["total_cost"] - c_2x) / c_2x * 100.0, 3),
                    "delta_omega_vs_1x": round(aud["omega_defuzz"] - o_1x, 4),
                    "n_trips": aud["n_trips"],
                    "n_washes": aud["n_washes"],
                    "outsourced_trips": aud["outsourced_trips"],
                    "recombined_trips": aud["recombined_trips"],
                    "recombined_pct": aud["recombined_pct"],
                    "from_other_front_trips": aud["from_other_front_trips"],
                    "from_harvested_trips": aud["from_harvested_trips"],
                    "pool_cols": meta["pool_cols"],
                    "valid_cols": meta["valid_cols"],
                    "grb_pure_ms": meta["grb_pure_ms"],
                    "mip_gap_pct": meta["mip_gap_pct"],
                    "optimal_milp": meta["optimal_milp"],
                    "feasible": aud["feasible"],
                    "exact_coverage_ok": aud["exact_coverage_ok"],
                    "ws_cap_ok": aud["ws_cap_ok"],
                    "max_ws_used": aud["max_ws_used"],
                    "ws_cap": aud["ws_cap"],
                    "cost_drift": aud["cost_drift"],
                    "omega_drift": aud["omega_drift"],
                }
                part1_rows.append(row)
                if iid in rep_part2_ids and vname in {"HGS_1x", "HGS_SameTime", "PostPolish_StrictDom"}:
                    cached_seed42_part2.append(dict(row))

        print("\n=== AUDIT PART 2: 3 Representatives x 2 Extra Seeds (142, 242; Seed 42 Reused Exact) ===", flush=True)
        part2_rows.extend(cached_seed42_part2)
        rep_items = [(idx, item) for idx, item in enumerate(all_items, 1) if item[0] in rep_part2_ids]
        for seed_base in (142, 242):
            for idx, (iid, cohort, p, w_entry, t_max) in rep_items:
                delta_t = 3.0 if cohort == "n400" else (4.5 if cohort == "n500" else 6.0)
                fast = FastVrp9cEngine(p, alpha=0.80)
                seed_val = seed_base + idx

                res_1x = solve_hgs_lns_9c(p, fast, w_entry, t_max, seed=seed_val, genome=evo_genome)
                best_1x = _best_cost_rec(res_1x["front_records"])
                hgs1x_keys = _trip_keys_from_record(best_1x)
                all_cols, _ = build_polish_pool(p, fast, res_1x, max_total_cols=35_000)
                hgs1x_front_keys = {(c.group_key, c.route) for rec in res_1x["front_records"] for c in rec.get("selected_cols", [])}
                aud_1x = audit_solution_details(p, fast, best_1x, hgs1x_keys, hgs1x_front_keys)

                res_same = solve_hgs_lns_9c(p, fast, w_entry, t_max + delta_t, seed=seed_val, genome=evo_genome)
                best_same = _best_cost_rec(res_same["front_records"])
                aud_same = audit_solution_details(p, fast, best_same, hgs1x_keys, hgs1x_front_keys)

                strict_eps = float(best_1x["omega_defuzz"]) + 1e-4
                best_strict, meta_strict = run_postpolish_variant(
                    p, all_cols, best_1x, grb_env, eps=strict_eps, budget_s=delta_t
                )
                aud_strict = audit_solution_details(p, fast, best_strict, hgs1x_keys, hgs1x_front_keys)

                c_1x = aud_1x["total_cost"]
                o_1x = aud_1x["omega_defuzz"]
                c_same = aud_same["total_cost"]

                for vname, bud_s, rt_s, aud, meta in (
                    ("HGS_1x", t_max, float(res_1x["runtime_s"]), aud_1x, {"pool_cols": 0, "valid_cols": 0, "sp_solves": 0, "grb_pure_ms": 0.0, "mip_gap_pct": None, "optimal_milp": False}),
                    ("HGS_SameTime", t_max + delta_t, float(res_same["runtime_s"]), aud_same, {"pool_cols": 0, "valid_cols": 0, "sp_solves": 0, "grb_pure_ms": 0.0, "mip_gap_pct": None, "optimal_milp": False}),
                    ("PostPolish_StrictDom", t_max + delta_t, float(res_1x["runtime_s"]) + meta_strict["polish_wall_s"], aud_strict, meta_strict),
                ):
                    part2_rows.append(
                        {
                            "instance_id": iid,
                            "cohort": cohort,
                            "n_farms": p.n_farms,
                            "seed_base": seed_base,
                            "idx": idx,
                            "variant": vname,
                            "budget_s": round(bud_s, 2),
                            "runtime_s": round(rt_s, 3),
                            "total_cost": aud["total_cost"],
                            "travel_cost": aud["travel_cost"],
                            "wash_cost": aud["wash_cost"],
                            "fleet_fixed_cost": aud["fleet_fixed_cost"],
                            "omega_defuzz": aud["omega_defuzz"],
                            "delta_cost_vs_1x_pct": round((aud["total_cost"] - c_1x) / c_1x * 100.0, 3),
                            "delta_cost_vs_sametime_pct": round((aud["total_cost"] - c_same) / c_same * 100.0, 3),
                            "delta_cost_vs_2x_pct": None,
                            "delta_omega_vs_1x": round(aud["omega_defuzz"] - o_1x, 4),
                            "n_trips": aud["n_trips"],
                            "n_washes": aud["n_washes"],
                            "outsourced_trips": aud["outsourced_trips"],
                            "recombined_trips": aud["recombined_trips"],
                            "recombined_pct": aud["recombined_pct"],
                            "from_other_front_trips": aud["from_other_front_trips"],
                            "from_harvested_trips": aud["from_harvested_trips"],
                            "pool_cols": meta["pool_cols"],
                            "valid_cols": meta["valid_cols"],
                            "grb_pure_ms": meta["grb_pure_ms"],
                            "mip_gap_pct": meta["mip_gap_pct"],
                            "optimal_milp": meta["optimal_milp"],
                            "feasible": aud["feasible"],
                            "exact_coverage_ok": aud["exact_coverage_ok"],
                            "ws_cap_ok": aud["ws_cap_ok"],
                            "max_ws_used": aud["max_ws_used"],
                            "ws_cap": aud["ws_cap"],
                            "cost_drift": aud["cost_drift"],
                            "omega_drift": aud["omega_drift"],
                        }
                    )

        for fname, rows in (
            ("audit_sp_polish_part1_8inst.csv", part1_rows),
            ("audit_sp_polish_part2_3seeds.csv", part2_rows),
        ):
            with (out_dir / fname).open("w", newline="", encoding="utf-8") as fh:
                w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
                w.writeheader()
                w.writerows(rows)

        summary: dict[str, Any] = {
            "part1_total_rows": len(part1_rows),
            "part1_all_feasible": all(r["feasible"] and r["exact_coverage_ok"] and r["ws_cap_ok"] for r in part1_rows),
            "part2_total_rows": len(part2_rows),
            "part2_all_feasible": all(r["feasible"] and r["exact_coverage_ok"] and r["ws_cap_ok"] for r in part2_rows),
            "part1_by_variant": {},
            "part2_by_variant": {},
        }
        for vname in ("HGS_1x", "HGS_SameTime", "HGS_2x", "PostPolish_Free", "PostPolish_StrictDom"):
            sub = [r for r in part1_rows if r["variant"] == vname]
            gaps = [r["mip_gap_pct"] for r in sub if r["mip_gap_pct"] is not None]
            summary["part1_by_variant"][vname] = {
                "n": len(sub),
                "mean_cost": round(statistics.mean(r["total_cost"] for r in sub), 2),
                "mean_delta_vs_1x_pct": round(statistics.mean(r["delta_cost_vs_1x_pct"] for r in sub), 3),
                "min_delta_vs_1x_pct": round(min(r["delta_cost_vs_1x_pct"] for r in sub), 3),
                "max_delta_vs_1x_pct": round(max(r["delta_cost_vs_1x_pct"] for r in sub), 3),
                "mean_delta_vs_sametime_pct": round(statistics.mean(r["delta_cost_vs_sametime_pct"] for r in sub), 3),
                "mean_delta_vs_2x_pct": round(statistics.mean(r["delta_cost_vs_2x_pct"] for r in sub), 3),
                "mean_delta_omega_vs_1x": round(statistics.mean(r["delta_omega_vs_1x"] for r in sub), 4),
                "max_omega_rise_vs_1x": round(max(r["delta_omega_vs_1x"] for r in sub), 4),
                "mean_trips": round(statistics.mean(r["n_trips"] for r in sub), 2),
                "mean_washes": round(statistics.mean(r["n_washes"] for r in sub), 2),
                "mean_outsourced": round(statistics.mean(r["outsourced_trips"] for r in sub), 2),
                "mean_travel_cost": round(statistics.mean(r["travel_cost"] for r in sub), 2),
                "mean_wash_cost": round(statistics.mean(r["wash_cost"] for r in sub), 2),
                "mean_recombined_pct": round(statistics.mean(r["recombined_pct"] for r in sub), 2),
                "mean_mip_gap_pct": round(statistics.mean(gaps), 3) if gaps else None,
                "wins_vs_sametime": sum(1 for r in sub if r["delta_cost_vs_sametime_pct"] < -1e-4),
                "wins_vs_2x": sum(1 for r in sub if r["delta_cost_vs_2x_pct"] < -1e-4),
            }
        for vname in ("HGS_1x", "HGS_SameTime", "PostPolish_StrictDom"):
            sub = [r for r in part2_rows if r["variant"] == vname]
            gaps = [r["mip_gap_pct"] for r in sub if r["mip_gap_pct"] is not None]
            summary["part2_by_variant"][vname] = {
                "n": len(sub),
                "mean_cost": round(statistics.mean(r["total_cost"] for r in sub), 2),
                "mean_delta_vs_1x_pct": round(statistics.mean(r["delta_cost_vs_1x_pct"] for r in sub), 3),
                "mean_delta_vs_sametime_pct": round(statistics.mean(r["delta_cost_vs_sametime_pct"] for r in sub), 3),
                "mean_delta_omega_vs_1x": round(statistics.mean(r["delta_omega_vs_1x"] for r in sub), 4),
                "max_omega_rise_vs_1x": round(max(r["delta_omega_vs_1x"] for r in sub), 4),
                "mean_recombined_pct": round(statistics.mean(r["recombined_pct"] for r in sub), 2),
                "mean_mip_gap_pct": round(statistics.mean(gaps), 3) if gaps else None,
                "wins_vs_sametime": sum(1 for r in sub if r["delta_cost_vs_sametime_pct"] < -1e-4),
            }

        (out_dir / "audit_sp_polish_summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
        print(json.dumps(summary, indent=2), flush=True)
        return 0
    finally:
        grb_env.dispose()


if __name__ == "__main__":
    raise SystemExit(main())
