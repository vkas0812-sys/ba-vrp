#!/usr/bin/env python3
"""Hybrid Exact Solver Scaling Experiment:
  A2-Pricing (C++17 DP in bavrp_profile_gen_bin, run_fixed_join=0)
  + Gurobi 14.0.0 WLS Academic (Profile-Collapsed Pure-Binary SP-MILP + Baldacci RC-Fixing, Threads=1)

Requires an active Gurobi license (`GRB_LICENSE_FILE` in env or standard Gurobi paths) and a
compiled `bavrp_profile_gen_bin` binary (`make -C experiments/ba_vrp_benchmark build`).

Evaluates whether replacing A2-Profile's 2^n Bitmask Join with Gurobi SP-MILP + Baldacci (2011)
Lagrangian Reduced-Cost variable elimination unlocks certified exact Pareto frontiers beyond n <= 16:
  - Block 0: Exactness sanity gate vs. standalone A2-Profile (run_fixed_join=1) on n=16 static & n=12 memory
  - Block 1: All 20/20 official thesis n=20 instances (ba_n20_xsh01..20, mode=0, previously 0/20 complete)
  - Block 2: Scaling ladder n in {20, 22, 24} (mode=0, 4 seeded uniform/clustered instances each)
  - Block 3: Dynamic continuous contamination-memory (mode=1, scenario='laya') at n=20 (4 instances)
"""
from __future__ import annotations

import os
import resource
import signal
import tempfile

for _var in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[_var] = "1"

if "SSL_CERT_FILE" in os.environ and "GRB_CAFILE" not in os.environ:
    os.environ["GRB_CAFILE"] = os.environ["SSL_CERT_FILE"]

import argparse
import csv
import json
import math
from pathlib import Path
import statistics
import subprocess
import sys
import time
from typing import Any
import warnings

try:
    import gurobipy as gp
    from gurobipy import GRB

    HAS_GUROBIPY = True
except ImportError:
    gp = None  # type: ignore[assignment]
    GRB = None  # type: ignore[assignment]
    HAS_GUROBIPY = False

import numpy as np
from scipy.sparse import coo_matrix

warnings.filterwarnings("ignore", category=RuntimeWarning)

HERE = Path(__file__).resolve().parent
SUITE_DIR = HERE / "data" / "scaling_suite"
BIN_MAIN = HERE / "bavrp_profile_gen_bin"

if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import generate_scaling_instances as gsi  # noqa: E402
from independent_validator import validate_general_bavrp_solution  # noqa: E402
from run_scaling_benchmark import nondominated_front, pareto_recall  # noqa: E402

GRB_ENV: gp.Env | None = None


def init_grb_env() -> gp.Env:
    env = gp.Env(empty=True)
    env.setParam("OutputFlag", 0)
    env.setParam("Threads", 1)
    env.setParam("WLSTokenDuration", 5)
    env.start()
    return env


def safe_stats(vals: list[float]) -> dict[str, float] | None:
    if not vals:
        return None
    return {
        "n": len(vals),
        "mean": round(statistics.mean(vals), 3),
        "median": round(statistics.median(vals), 3),
        "min": round(min(vals), 3),
        "max": round(max(vals), 3),
    }


def run_a2_full_reference(inst: dict, active_ws: list[int], mode: int, eps_max: float, max_labels: int = 10_000_000):
    nf = int(inst["n_farms"])
    ws_cap = int(inst["ws_cap"])
    nveh = int(inst["nveh"])
    lines = [
        f"{nf} {inst['n_ws']} {mode} {inst['hor']} {inst['cap']} {nveh} 2 {ws_cap} 0 1 {eps_max} {max_labels}",
        f"{len(active_ws)} " + " ".join(map(str, active_ws)),
        " ".join(map(str, inst["demands"])),
    ]
    for mat in (inst["CST"], inst["TT"]):
        for r in mat:
            lines.append(" ".join(map(str, r)))
    if mode == 0:
        for r in inst["static_R"]:
            lines.append(" ".join(map(str, r)))
    else:
        sc_d = inst["scenarios"]["laya"]
        for r in inst["DEC"]:
            lines.append(" ".join(f"{x:.10f}" for x in r))
        lines.append(" ".join(map(str, sc_d["S"])))
        lines.append(" ".join(map(str, sc_d["GS"])))
        lines.append(" ".join(map(str, sc_d["HIGH"])))
        lines.append(f"{sc_d['sc']} {sc_d['dH']}")

    proc = subprocess.run([str(BIN_MAIN)], input="\n".join(lines) + "\n", text=True, capture_output=True, check=True)
    front: list[tuple[int, float]] = []
    pricing_ms = join_ms = 0.0
    complete = False
    for ln in proc.stdout.splitlines():
        pts = ln.split()
        if not pts:
            continue
        if pts[0] == "STATS":
            pricing_ms = float(pts[4])
            join_ms = float(pts[5])
            complete = (int(pts[7]) == 1)
        elif pts[0] == "PARETO":
            om = float(int(round(float(pts[2])))) if mode == 0 else float(pts[2])
            front.append((int(pts[1]), om))
    tol = 1e-2 if mode == 0 else 1e-3
    return nondominated_front(front, om_tol=tol), complete, pricing_ms, join_ms


def run_hybrid_a2_gurobi(
    inst: dict,
    active_ws: list[int],
    mode: int = 0,
    eps_max: float = 100.0,
    max_labels: int = 50_000_000,
    mip_time_limit_s: float = 20.0,
) -> dict[str, Any]:
    """Run C++17 A2-Pricing (run_fixed_join=0) + Gurobi WLS Profile-Collapsed SP-MILP."""
    assert GRB_ENV is not None
    nf = int(inst["n_farms"])
    ws_cap = int(inst["ws_cap"])
    nveh = int(inst["nveh"])
    n_act = len(active_ws)
    base = ws_cap + 1
    ws_set = set(active_ws)
    scen_name = "laya" if mode == 1 else None
    val_mode = "static" if mode == 0 else "memory"

    lines = [
        f"{nf} {inst['n_ws']} {mode} {inst['hor']} {inst['cap']} {nveh} 2 {ws_cap} 0 0 {eps_max} {max_labels}",
        f"{n_act} " + " ".join(map(str, active_ws)),
        " ".join(map(str, inst["demands"])),
    ]
    for mat in (inst["CST"], inst["TT"]):
        for r in mat:
            lines.append(" ".join(map(str, r)))
    if mode == 0:
        for r in inst["static_R"]:
            lines.append(" ".join(map(str, r)))
    else:
        sc_d = inst["scenarios"]["laya"]
        for r in inst["DEC"]:
            lines.append(" ".join(f"{x:.10f}" for x in r))
        lines.append(" ".join(map(str, sc_d["S"])))
        lines.append(" ".join(map(str, sc_d["GS"])))
        lines.append(" ".join(map(str, sc_d["HIGH"])))
        lines.append(f"{sc_d['sc']} {sc_d['dH']}")

    t_price0 = time.perf_counter()
    t_parse0 = t_price0
    total_labels = raw_routes = 0
    pricing_cpp_ms = 0.0
    complete = False

    masks_l: list[int] = []
    wcodes_l: list[int] = []
    costs_l: list[int] = []
    omegas_l: list[float] = []
    raw_tails: list[str] = []

    if nf >= 24:
        with tempfile.NamedTemporaryFile(mode="w+", suffix=".txt", prefix="bavrp_routes_", encoding="utf-8", delete=True) as tmp_f:
            subprocess.run(
                [str(BIN_MAIN)],
                input="\n".join(lines) + "\n",
                text=True,
                stdout=tmp_f,
                check=True,
            )
            pricing_wall_ms = (time.perf_counter() - t_price0) * 1000.0
            t_parse0 = time.perf_counter()
            tmp_f.seek(0)
            for ln in tmp_f:
                if ln.startswith("ROUTE "):
                    pts = ln.split(None, 6)
                    masks_l.append(int(pts[2]))
                    wcodes_l.append(int(pts[3]))
                    costs_l.append(int(pts[4]))
                    om_val = float(int(round(float(pts[5])))) if mode == 0 else float(pts[5])
                    omegas_l.append(om_val)
                    raw_tails.append(pts[6].rstrip("\n"))
                elif ln.startswith("STATS "):
                    pts = ln.split()
                    total_labels = int(pts[1])
                    raw_routes = int(pts[2])
                    pricing_cpp_ms = float(pts[4])
                    complete = (int(pts[7]) == 1)
    else:
        proc = subprocess.run([str(BIN_MAIN)], input="\n".join(lines) + "\n", text=True, capture_output=True, check=True)
        pricing_wall_ms = (time.perf_counter() - t_price0) * 1000.0
        t_parse0 = time.perf_counter()
        for ln in proc.stdout.splitlines():
            if ln.startswith("ROUTE "):
                pts = ln.split(None, 6)
                masks_l.append(int(pts[2]))
                wcodes_l.append(int(pts[3]))
                costs_l.append(int(pts[4]))
                om_val = float(int(round(float(pts[5])))) if mode == 0 else float(pts[5])
                omegas_l.append(om_val)
                raw_tails.append(pts[6])
            elif ln.startswith("STATS "):
                pts = ln.split()
                total_labels = int(pts[1])
                raw_routes = int(pts[2])
                pricing_cpp_ms = float(pts[4])
                complete = (int(pts[7]) == 1)

    peak_child_rss_gib = resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss / (1024 ** 3)

    n_sky = len(masks_l)
    if n_sky == 0:
        return {
            "complete": complete,
            "total_labels": total_labels,
            "raw_routes": raw_routes,
            "sky_routes": 0,
            "unique_profiles": 0,
            "max_collapsed_cols": 0,
            "max_reduced_cols": 0,
            "rc_zero_gap_hits": 0,
            "sp_solves": 0,
            "grb_timeouts": 0,
            "pricing_cpp_ms": pricing_cpp_ms,
            "pricing_wall_ms": pricing_wall_ms,
            "peak_child_rss_gib": round(peak_child_rss_gib, 3),
            "parse_ms": (time.perf_counter() - t_parse0) * 1000.0,
            "grb_pure_ms": 0.0,
            "grb_sweep_total_ms": 0.0,
            "hybrid_total_ms": pricing_cpp_ms,
            "front": [],
        }

    masks = np.array(masks_l, dtype=np.uint32)
    wcodes = np.array(wcodes_l, dtype=np.int32)
    costs = np.array(costs_l, dtype=np.int32)
    omegas = np.array(omegas_l, dtype=np.float64)
    key64 = (masks.astype(np.uint64) << np.uint64(20)) | wcodes.astype(np.uint64)

    order = np.lexsort((omegas, costs, key64))
    masks_s = masks[order]
    wcodes_s = wcodes[order]
    costs_s = costs[order]
    omegas_s = omegas[order]
    key64_s = key64[order]
    n_unique_profiles = int(np.unique(key64_s).size)
    parse_ms = (time.perf_counter() - t_parse0) * 1000.0

    t_sweep0 = time.perf_counter()
    grb_pure_ms = 0.0
    sp_solves = 0
    grb_timeouts = 0
    max_collapsed_cols = 0
    max_reduced_cols = 0
    rc_zero_gap_hits = 0

    def solve_sp_at_eps(eps_val: float):
        nonlocal grb_pure_ms, sp_solves, grb_timeouts, max_collapsed_cols, max_reduced_cols, rc_zero_gap_hits
        keep = np.flatnonzero(omegas_s <= eps_val + 1e-9)
        if keep.size == 0:
            return None

        if keep.size == 1:
            cols = keep
        else:
            first = np.empty(keep.size, dtype=bool)
            first[0] = True
            first[1:] = key64_s[keep[1:]] != key64_s[keep[:-1]]
            cols = keep[first]

        nC = int(cols.size)
        if nC > max_collapsed_cols:
            max_collapsed_cols = nC

        m_cols = masks_s[cols]
        assert np.all(m_cols > 0), "Every route must cover at least one farm for LP x<=1 bound"
        w_cols = wcodes_s[cols]
        c_cols = costs_s[cols].astype(np.float64)
        o_cols = omegas_s[cols]

        row_parts: list[np.ndarray] = []
        col_parts: list[np.ndarray] = []
        val_parts: list[np.ndarray] = []
        rhs_l: list[float] = []
        rid = 0

        for f in range(nf):
            c_idx = np.flatnonzero((m_cols >> np.uint32(f)) & np.uint32(1))
            if c_idx.size == 0:
                return None
            row_parts.append(np.full(c_idx.size, rid, dtype=np.int32))
            col_parts.append(c_idx.astype(np.int32))
            val_parts.append(np.ones(c_idx.size, dtype=np.float64))
            rhs_l.append(1.0)
            rid += 1

        div = 1
        for _ in range(n_act):
            w_visit = (w_cols // div) % base
            div *= base
            c_idx = np.flatnonzero(w_visit > 0)
            if c_idx.size > 0:
                row_parts.append(np.full(c_idx.size, rid, dtype=np.int32))
                col_parts.append(c_idx.astype(np.int32))
                val_parts.append(w_visit[c_idx].astype(np.float64))
                rhs_l.append(float(ws_cap))
                rid += 1

        row_parts.append(np.full(nC, rid, dtype=np.int32))
        col_parts.append(np.arange(nC, dtype=np.int32))
        val_parts.append(np.ones(nC, dtype=np.float64))
        rhs_l.append(float(nveh))
        rid += 1

        rows_a = np.concatenate(row_parts)
        cols_a = np.concatenate(col_parts)
        vals_a = np.concatenate(val_parts)
        mat = coo_matrix((vals_a, (rows_a, cols_a)), shape=(rid, nC)).tocsr()
        rhs_a = np.array(rhs_l, dtype=np.float64)

        sp_solves += 1
        chosen_local: np.ndarray | None = None

        if nC <= 6000:
            if nC > max_reduced_cols:
                max_reduced_cols = nC
            m = gp.Model(env=GRB_ENV)
            m.setParam("TimeLimit", mip_time_limit_s)
            m.setParam("MIPGap", 0.0)
            m.setParam("MIPGapAbs", 0.0)
            m.setParam("Threads", 1)

            x = m.addMVar(shape=nC, lb=0.0, ub=1.0, obj=c_cols, vtype=GRB.BINARY)
            m.addMConstr(mat[:nf], x, GRB.EQUAL, rhs_a[:nf])
            m.addMConstr(mat[nf:], x, GRB.LESS_EQUAL, rhs_a[nf:])

            t_opt0 = time.perf_counter()
            m.optimize()
            grb_pure_ms += (time.perf_counter() - t_opt0) * 1000.0

            status = int(m.Status)
            sol_cnt = int(m.SolCount)
            if sol_cnt == 0 or status in (GRB.INFEASIBLE, GRB.INF_OR_UNBD):
                m.dispose()
                return None
            if status != GRB.OPTIMAL:
                grb_timeouts += 1
            chosen_local = np.flatnonzero(x.X > 0.5)
            m.dispose()
        else:
            # Step 1: Exact LP relaxation
            m_lp = gp.Model(env=GRB_ENV)
            m_lp.setParam("Threads", 1)
            x_lp = m_lp.addMVar(shape=nC, lb=0.0, ub=GRB.INFINITY, obj=c_cols, vtype=GRB.CONTINUOUS)
            c_eq = m_lp.addMConstr(mat[:nf], x_lp, GRB.EQUAL, rhs_a[:nf])
            c_le = m_lp.addMConstr(mat[nf:], x_lp, GRB.LESS_EQUAL, rhs_a[nf:])

            t_lp0 = time.perf_counter()
            m_lp.optimize()
            grb_pure_ms += (time.perf_counter() - t_lp0) * 1000.0

            lp_st = int(m_lp.Status)
            if lp_st in (GRB.INFEASIBLE, GRB.INF_OR_UNBD):
                m_lp.dispose()
                return None
            assert lp_st == GRB.OPTIMAL, f"LP relaxation failed with status={lp_st}"

            xv = np.array(x_lp.X, dtype=np.float64)
            if np.all((xv < 1e-7) | (xv > 1.0 - 1e-7)):
                chosen_local = np.flatnonzero(xv > 0.5)
                rc_zero_gap_hits += 1
                m_lp.dispose()
            else:
                pi_eq = np.array(c_eq.Pi, dtype=np.float64)
                pi_le = np.minimum(0.0, np.array(c_le.Pi, dtype=np.float64))
                pi_all = np.concatenate([pi_eq, pi_le])
                m_lp.dispose()

                rc = c_cols - (mat.T @ pi_all)
                L_dual = float(np.dot(rhs_a, pi_all) + np.minimum(0.0, rc).sum())
                lb_lp_int = int(math.ceil(L_dual - 1e-7))

                # Step 2: Fast restricted Upper-Bound MIP on lowest-rc + per-farm coverage pool
                k_ub = min(nC, 5000)
                base_ub = np.argpartition(rc, k_ub - 1)[:k_ub] if k_ub < nC else np.arange(nC)
                ub_parts = [base_ub]
                for f in range(nf):
                    f_idx = np.flatnonzero((m_cols >> np.uint32(f)) & np.uint32(1))
                    if f_idx.size > 30:
                        ub_parts.append(f_idx[np.argpartition(rc[f_idx], 29)[:30]])
                    else:
                        ub_parts.append(f_idx)
                ub_cols = np.unique(np.concatenate(ub_parts))

                mat_ub = mat[:, ub_cols].tocsr()
                m_ub = gp.Model(env=GRB_ENV)
                m_ub.setParam("TimeLimit", 5.0)
                m_ub.setParam("MIPGap", 0.0)
                m_ub.setParam("MIPGapAbs", 0.0)
                m_ub.setParam("Threads", 1)
                x_ub = m_ub.addMVar(shape=ub_cols.size, lb=0.0, ub=1.0, obj=c_cols[ub_cols], vtype=GRB.BINARY)
                m_ub.addMConstr(mat_ub[:nf], x_ub, GRB.EQUAL, rhs_a[:nf])
                m_ub.addMConstr(mat_ub[nf:], x_ub, GRB.LESS_EQUAL, rhs_a[nf:])

                t_ub0 = time.perf_counter()
                m_ub.optimize()
                grb_pure_ms += (time.perf_counter() - t_ub0) * 1000.0

                ub_sol_cnt = int(m_ub.SolCount)
                ub_chosen_local: np.ndarray | None = None
                if ub_sol_cnt > 0:
                    ub_chosen_local = ub_cols[np.flatnonzero(x_ub.X > 0.5)]
                m_ub.dispose()

                if ub_chosen_local is not None:
                    z_ub = int(costs_s[cols[ub_chosen_local]].sum())
                    if lb_lp_int >= z_ub:
                        chosen_local = ub_chosen_local
                        rc_zero_gap_hits += 1
                    else:
                        # Baldacci (2011) Lagrangian Reduced-Cost Variable Elimination
                        surv = np.flatnonzero(L_dual + np.maximum(0.0, rc) <= (z_ub - 1.0 + 1e-6))
                        act_cols = np.union1d(surv, ub_chosen_local)
                        if act_cols.size > max_reduced_cols:
                            max_reduced_cols = int(act_cols.size)
                        if act_cols.size == ub_chosen_local.size:
                            chosen_local = ub_chosen_local
                            rc_zero_gap_hits += 1
                        else:
                            mat_act = mat[:, act_cols].tocsr()
                            m_act = gp.Model(env=GRB_ENV)
                            m_act.setParam("TimeLimit", mip_time_limit_s)
                            m_act.setParam("MIPGap", 0.0)
                            m_act.setParam("MIPGapAbs", 0.0)
                            m_act.setParam("Threads", 1)
                            x_act = m_act.addMVar(
                                shape=act_cols.size, lb=0.0, ub=1.0, obj=c_cols[act_cols], vtype=GRB.BINARY
                            )
                            x_act.Start = np.isin(act_cols, ub_chosen_local).astype(np.float64)
                            m_act.addMConstr(mat_act[:nf], x_act, GRB.EQUAL, rhs_a[:nf])
                            m_act.addMConstr(mat_act[nf:], x_act, GRB.LESS_EQUAL, rhs_a[nf:])

                            t_act0 = time.perf_counter()
                            m_act.optimize()
                            grb_pure_ms += (time.perf_counter() - t_act0) * 1000.0

                            act_st = int(m_act.Status)
                            act_cnt = int(m_act.SolCount)
                            if act_cnt > 0:
                                if act_st != GRB.OPTIMAL:
                                    grb_timeouts += 1
                                chosen_local = act_cols[np.flatnonzero(x_act.X > 0.5)]
                            else:
                                grb_timeouts += 1
                                chosen_local = ub_chosen_local
                            m_act.dispose()
                else:
                    if nC > max_reduced_cols:
                        max_reduced_cols = nC
                    m = gp.Model(env=GRB_ENV)
                    m.setParam("TimeLimit", mip_time_limit_s)
                    m.setParam("MIPGap", 0.0)
                    m.setParam("MIPGapAbs", 0.0)
                    m.setParam("Threads", 1)
                    x = m.addMVar(shape=nC, lb=0.0, ub=1.0, obj=c_cols, vtype=GRB.BINARY)
                    m.addMConstr(mat[:nf], x, GRB.EQUAL, rhs_a[:nf])
                    m.addMConstr(mat[nf:], x, GRB.LESS_EQUAL, rhs_a[nf:])

                    t_opt0 = time.perf_counter()
                    m.optimize()
                    grb_pure_ms += (time.perf_counter() - t_opt0) * 1000.0

                    status = int(m.Status)
                    sol_cnt = int(m.SolCount)
                    if sol_cnt == 0 or status in (GRB.INFEASIBLE, GRB.INF_OR_UNBD):
                        m.dispose()
                        return None
                    if status != GRB.OPTIMAL:
                        grb_timeouts += 1
                    chosen_local = np.flatnonzero(x.X > 0.5)
                    m.dispose()

        assert chosen_local is not None
        chosen_sorted_idx = cols[chosen_local]
        int_cost = int(costs_s[chosen_sorted_idx].sum())
        cpp_hat_om = float(o_cols[chosen_local].max())

        paths: list[list[int]] = []
        for s_i in chosen_sorted_idx:
            orig_i = int(order[s_i])
            paths.append([int(v) for v in raw_tails[orig_i].split()[1:]])

        val_eps = max(eps_val, cpp_hat_om) + 1e-3
        rep = validate_general_bavrp_solution(
            inst, paths, ws_set, val_eps, mode=val_mode, scenario=scen_name, max_washes_per_route=2
        )
        assert rep.feasible and rep.routing_cost == int_cost, (
            f"Validator failed on {inst.get('instance_id')}: {rep}"
        )
        return int_cost, cpp_hat_om, float(rep.omega), paths

    pts: list[tuple[int, float]] = []
    if mode == 0:
        eps_cur = float(eps_max)
        while eps_cur >= 0.0:
            res = solve_sp_at_eps(eps_cur)
            if res is None:
                break
            int_cost, cpp_om, rep_om, _ = res
            pts.append((int_cost, rep_om))
            eps_cur = float(math.floor(cpp_om + 1e-9) - 1)
        front = nondominated_front(pts, om_tol=1e-2)
    else:
        u_oms = np.unique(omegas_s)
        res = solve_sp_at_eps(float(eps_max))
        while res is not None:
            z_cur, cpp_om, rep_om, _ = res
            eps_probe = cpp_om - 1e-6
            if eps_probe < 0.0:
                pts.append((z_cur, rep_om))
                break
            nxt = solve_sp_at_eps(eps_probe)
            if nxt is None:
                pts.append((z_cur, rep_om))
                break
            if nxt[0] > z_cur:
                pts.append((z_cur, rep_om))
                res = nxt
            else:
                cands = u_oms[u_oms <= nxt[1] + 1e-9]
                if cands.size == 0:
                    pts.append((z_cur, nxt[2]))
                    break
                lo, hi = 0, int(cands.size) - 1
                best_res = nxt
                while lo <= hi:
                    mid = (lo + hi) // 2
                    probe_r = solve_sp_at_eps(float(cands[mid]))
                    if probe_r is not None and probe_r[0] == z_cur:
                        best_res = probe_r
                        hi = mid - 1
                    else:
                        lo = mid + 1
                pts.append((best_res[0], best_res[2]))
                next_eps = best_res[1] - 1e-6
                if next_eps < 0.0:
                    break
                res = solve_sp_at_eps(next_eps)
        front = nondominated_front(pts, om_tol=1e-3)

    grb_sweep_total_ms = (time.perf_counter() - t_sweep0) * 1000.0
    return {
        "complete": complete,
        "total_labels": total_labels,
        "raw_routes": raw_routes,
        "sky_routes": n_sky,
        "unique_profiles": n_unique_profiles,
        "max_collapsed_cols": max_collapsed_cols,
        "max_reduced_cols": max_reduced_cols,
        "rc_zero_gap_hits": rc_zero_gap_hits,
        "sp_solves": sp_solves,
        "grb_timeouts": grb_timeouts,
        "pricing_cpp_ms": pricing_cpp_ms,
        "pricing_wall_ms": pricing_wall_ms,
        "peak_child_rss_gib": round(peak_child_rss_gib, 3),
        "parse_ms": parse_ms,
        "grb_pure_ms": grb_pure_ms,
        "grb_sweep_total_ms": grb_sweep_total_ms,
        "hybrid_total_ms": pricing_cpp_ms + parse_ms + grb_sweep_total_ms,
        "front": front,
    }


def make_scaling_instance(n: int, kind: str, seed: int, nveh: int, n_high: int, n_med: int, idx: int) -> dict:
    depot, fcoords, fdems, cap = gsi.generate_synthetic_geometry(n, kind, seed)
    return gsi.build_instance_payload(
        instance_id=f"ba_n{n}_h{idx:02d}",
        cohort=f"n{n}",
        geometry_kind=kind,
        seed=seed,
        depot_coord=depot,
        farm_coords=fcoords,
        farm_demands=fdems,
        cap=cap,
        nveh=nveh,
        n_ws=6,
        n_high=n_high,
        n_med=n_med,
        source_meta={"type": "synthetic", "generator": "hybrid_scaling_probe"},
    )


def main(argv: list[str] | None = None) -> int:
    global GRB_ENV
    parser = argparse.ArgumentParser(description="Hybrid Exact A2-Pricing + Baldacci RC-Fixed Gurobi WLS scaling")
    parser.add_argument("--out-dir", type=Path, default=HERE / "results", help="Output directory for CSV/JSON")
    parser.add_argument("--include-n25-probe", action="store_true", help="Also run Block 4 n=25 physical-RAM limit probe (seeds 25101, 25102)")
    parser.add_argument("--dry-run-ci", action="store_true", help="Run dependency-free C++ pricing smoke check without Gurobi or overwriting results/")
    args = parser.parse_args(argv)
    out_dir = args.out_dir
    out_dir.mkdir(parents=True, exist_ok=True)

    if args.dry_run_ci or not HAS_GUROBIPY:
        if not args.dry_run_ci and not HAS_GUROBIPY:
            print("[SKIP] gurobipy not installed; executing C++17 A2-Profile n=16 pricing sanity check.", flush=True)
        inst = json.loads((SUITE_DIR / "ba_n16_s01.json").read_text(encoding="utf-8"))
        ref_f, ref_ok, ref_p, ref_j = run_a2_full_reference(inst, inst["fixed_active_ws"], mode=0, eps_max=100.0)
        assert ref_ok and len(ref_f) == 11, f"CI pricing smoke check failed: ok={ref_ok} pts={len(ref_f)}"
        print(f"[DRY-RUN-CI PASS] ba_n16_s01 A2-Profile 11/11 pts in {ref_p + ref_j:.1f} ms", flush=True)
        return 0

    signal.signal(signal.SIGTERM, lambda *_: (_ for _ in ()).throw(KeyboardInterrupt()))
    try:
        GRB_ENV = init_grb_env()
        grb_ver = ".".join(map(str, gp.gurobi.version()))
        print(f"Hybrid Exact Test: A2-Pricing + Gurobi {grb_ver} Academic WLS (Threads=1)", flush=True)

        print("\n=== BLOCK 0: Exactness Sanity Gate (n=16 static & n=12 laya memory) ===", flush=True)
        for iid in ("ba_n16_s01", "ba_n16_s02", "ba_n16_s03"):
            inst = json.loads((SUITE_DIR / f"{iid}.json").read_text(encoding="utf-8"))
            aws = inst["fixed_active_ws"]
            ref_f, ref_ok, ref_p, ref_j = run_a2_full_reference(inst, aws, mode=0, eps_max=100.0)
            hyb = run_hybrid_a2_gurobi(inst, aws, mode=0, eps_max=100.0, max_labels=10_000_000)
            assert ref_ok and hyb["complete"] and hyb["front"] == ref_f, (
                f"Sanity static mismatch {iid}: ref={ref_f} vs hyb={hyb['front']}"
            )
            print(
                f"  [PASS static] {iid}: pts={len(ref_f)} exact match | "
                f"A2-Full={ref_p + ref_j:.1f}ms vs Hybrid={hyb['hybrid_total_ms']:.1f}ms",
                flush=True,
            )

        for iid in ("ba_n12_s01", "ba_n12_s02"):
            inst = json.loads((SUITE_DIR / f"{iid}.json").read_text(encoding="utf-8"))
            aws = inst["fixed_active_ws"]
            ref_f, ref_ok, ref_p, ref_j = run_a2_full_reference(inst, aws, mode=1, eps_max=120.0)
            hyb = run_hybrid_a2_gurobi(inst, aws, mode=1, eps_max=120.0, max_labels=10_000_000)
            assert ref_ok and hyb["complete"] and len(hyb["front"]) == len(ref_f)
            max_om_diff = max(abs(a[1] - b[1]) for a, b in zip(ref_f, hyb["front"]))
            assert all(a[0] == b[0] for a, b in zip(ref_f, hyb["front"])) and max_om_diff <= 1e-3
            print(
                f"  [PASS memory] {iid}: pts={len(ref_f)} exact match (max|d_om|={max_om_diff:.2e}) | "
                f"A2-Full={ref_p + ref_j:.1f}ms vs Hybrid={hyb['hybrid_total_ms']:.1f}ms (MIPs={hyb['sp_solves']})",
                flush=True,
            )

        print("\n=== BLOCK 1: Official Thesis n=20 Cohort (20/20 ba_n20_xsh01..20, mode=0) ===", flush=True)
        existing_fronts = json.loads((HERE / "results" / "scaling_fixed_frontiers.json").read_text(encoding="utf-8"))
        b1_rows: list[dict[str, Any]] = []
        b1_frontiers: dict[str, Any] = {}
        b1_csv_path = out_dir / "hybrid_exact_block1_n20_xsh20.csv"
        b1_fields = [
            "instance_id", "complete_exact", "total_labels", "sky_routes", "unique_profiles",
            "max_collapsed_cols", "max_reduced_cols", "rc_zero_gap_hits", "pareto_pts_exact",
            "sp_solves", "grb_timeouts", "pricing_cpp_ms", "parse_ms", "grb_pure_ms",
            "grb_sweep_total_ms", "hybrid_total_ms", "old_a0_pts", "old_a1_pts", "old_a2_pts",
            "old_a0_recall_vs_exact", "old_a1_recall_vs_exact", "old_a2_recall_vs_exact",
        ]
        with b1_csv_path.open("w", newline="", encoding="utf-8") as b1_fh:
            b1_writer = csv.DictWriter(b1_fh, fieldnames=b1_fields)
            b1_writer.writeheader()
            b1_fh.flush()
            for idx in range(1, 21):
                iid = f"ba_n20_xsh{idx:02d}"
                inst = json.loads((SUITE_DIR / f"{iid}.json").read_text(encoding="utf-8"))
                aws = inst["fixed_active_ws"]
                hyb = run_hybrid_a2_gurobi(inst, aws, mode=0, eps_max=100.0, max_labels=50_000_000)

                old_a0 = [tuple(x) for x in existing_fronts[iid].get("A0", [])]
                old_a1 = [tuple(x) for x in existing_fronts[iid].get("A1", [])]
                old_a2 = [tuple(x) for x in existing_fronts[iid].get("A2-Profile", [])]
                b1_frontiers[iid] = hyb["front"]
                row = {
                    "instance_id": iid,
                    "complete_exact": hyb["complete"],
                    "total_labels": hyb["total_labels"],
                    "sky_routes": hyb["sky_routes"],
                    "unique_profiles": hyb["unique_profiles"],
                    "max_collapsed_cols": hyb["max_collapsed_cols"],
                    "max_reduced_cols": hyb["max_reduced_cols"],
                    "rc_zero_gap_hits": hyb["rc_zero_gap_hits"],
                    "pareto_pts_exact": len(hyb["front"]),
                    "sp_solves": hyb["sp_solves"],
                    "grb_timeouts": hyb["grb_timeouts"],
                    "pricing_cpp_ms": round(hyb["pricing_cpp_ms"], 2),
                    "parse_ms": round(hyb["parse_ms"], 2),
                    "grb_pure_ms": round(hyb["grb_pure_ms"], 2),
                    "grb_sweep_total_ms": round(hyb["grb_sweep_total_ms"], 2),
                    "hybrid_total_ms": round(hyb["hybrid_total_ms"], 2),
                    "old_a0_pts": len(old_a0),
                    "old_a1_pts": len(old_a1),
                    "old_a2_pts": len(old_a2),
                    "old_a0_recall_vs_exact": round(pareto_recall(old_a0, hyb["front"]), 4),
                    "old_a1_recall_vs_exact": round(pareto_recall(old_a1, hyb["front"]), 4),
                    "old_a2_recall_vs_exact": round(pareto_recall(old_a2, hyb["front"]), 4),
                }
                b1_rows.append(row)
                b1_writer.writerow(row)
                b1_fh.flush()

        (out_dir / "hybrid_exact_block1_n20_frontiers.json").write_text(
            json.dumps(b1_frontiers, indent=2) + "\n", encoding="utf-8"
        )

        print("\n=== BLOCK 2: Scaling Ladder n in {20, 22, 24} (mode=0, max_labels=50M) ===", flush=True)
        b2_specs = [(20, 7, 6, 5, 20100), (22, 8, 7, 6, 22100), (24, 9, 8, 6, 24100)]
        b2_rows: list[dict[str, Any]] = []
        block2_n20_insts: list[dict] = []
        b2_csv_path = out_dir / "hybrid_exact_block2_n20_n24.csv"
        b2_fields = [
            "instance_id", "n_farms", "geometry_kind", "nveh", "complete_exact", "total_labels",
            "sky_routes", "unique_profiles", "max_collapsed_cols", "max_reduced_cols", "rc_zero_gap_hits",
            "pareto_pts", "sp_solves", "grb_timeouts", "pricing_cpp_ms", "parse_ms",
            "grb_pure_ms", "grb_sweep_total_ms", "hybrid_total_ms",
        ]
        with b2_csv_path.open("w", newline="", encoding="utf-8") as b2_fh:
            b2_writer = csv.DictWriter(b2_fh, fieldnames=b2_fields)
            b2_writer.writeheader()
            b2_fh.flush()
            for n, nveh, n_high, n_med, seed_base in b2_specs:
                for k_idx in range(1, 5):
                    kind = "uniform" if k_idx <= 2 else "clustered"
                    seed = seed_base + k_idx
                    inst = make_scaling_instance(n, kind, seed, nveh, n_high, n_med, k_idx)
                    if n == 20 and k_idx <= 2:
                        block2_n20_insts.append(inst)
                    aws = inst["fixed_active_ws"]
                    hyb = run_hybrid_a2_gurobi(inst, aws, mode=0, eps_max=100.0, max_labels=50_000_000)
                    row = {
                        "instance_id": inst["instance_id"],
                        "n_farms": n,
                        "geometry_kind": kind,
                        "nveh": nveh,
                        "complete_exact": hyb["complete"],
                        "total_labels": hyb["total_labels"],
                        "sky_routes": hyb["sky_routes"],
                        "unique_profiles": hyb["unique_profiles"],
                        "max_collapsed_cols": hyb["max_collapsed_cols"],
                        "max_reduced_cols": hyb["max_reduced_cols"],
                        "rc_zero_gap_hits": hyb["rc_zero_gap_hits"],
                        "pareto_pts": len(hyb["front"]),
                        "sp_solves": hyb["sp_solves"],
                        "grb_timeouts": hyb["grb_timeouts"],
                        "pricing_cpp_ms": round(hyb["pricing_cpp_ms"], 2),
                        "parse_ms": round(hyb["parse_ms"], 2),
                        "grb_pure_ms": round(hyb["grb_pure_ms"], 2),
                        "grb_sweep_total_ms": round(hyb["grb_sweep_total_ms"], 2),
                        "hybrid_total_ms": round(hyb["hybrid_total_ms"], 2),
                    }
                    b2_rows.append(row)
                    b2_writer.writerow(row)
                    b2_fh.flush()

        print("\n=== BLOCK 3: Dynamic Contamination-Memory (mode=1, laya) at n=20 (4 instances) ===", flush=True)
        mem_insts = [
            block2_n20_insts[0],
            block2_n20_insts[1],
            json.loads((SUITE_DIR / "ba_n20_xsh01.json").read_text(encoding="utf-8")),
            json.loads((SUITE_DIR / "ba_n20_xsh05.json").read_text(encoding="utf-8")),
        ]
        b3_rows: list[dict[str, Any]] = []
        b3_csv_path = out_dir / "hybrid_exact_block3_memory_n20.csv"
        b3_fields = [
            "instance_id", "geometry_kind", "complete_exact", "total_labels", "sky_routes",
            "unique_profiles", "max_collapsed_cols", "max_reduced_cols", "rc_zero_gap_hits",
            "pareto_pts", "sp_solves", "grb_timeouts", "pricing_cpp_ms", "parse_ms",
            "grb_pure_ms", "grb_sweep_total_ms", "hybrid_total_ms",
        ]
        with b3_csv_path.open("w", newline="", encoding="utf-8") as b3_fh:
            b3_writer = csv.DictWriter(b3_fh, fieldnames=b3_fields)
            b3_writer.writeheader()
            b3_fh.flush()
            for inst in mem_insts:
                aws = inst["fixed_active_ws"]
                hyb = run_hybrid_a2_gurobi(inst, aws, mode=1, eps_max=120.0, max_labels=35_000_000)
                row = {
                    "instance_id": inst["instance_id"],
                    "geometry_kind": inst["geometry_kind"],
                    "complete_exact": hyb["complete"],
                    "total_labels": hyb["total_labels"],
                    "sky_routes": hyb["sky_routes"],
                    "unique_profiles": hyb["unique_profiles"],
                    "max_collapsed_cols": hyb["max_collapsed_cols"],
                    "max_reduced_cols": hyb["max_reduced_cols"],
                    "rc_zero_gap_hits": hyb["rc_zero_gap_hits"],
                    "pareto_pts": len(hyb["front"]),
                    "sp_solves": hyb["sp_solves"],
                    "grb_timeouts": hyb["grb_timeouts"],
                    "pricing_cpp_ms": round(hyb["pricing_cpp_ms"], 2),
                    "parse_ms": round(hyb["parse_ms"], 2),
                    "grb_pure_ms": round(hyb["grb_pure_ms"], 2),
                    "grb_sweep_total_ms": round(hyb["grb_sweep_total_ms"], 2),
                    "hybrid_total_ms": round(hyb["hybrid_total_ms"], 2),
                }
                b3_rows.append(row)
                b3_writer.writerow(row)
                b3_fh.flush()

        b2_by_n: dict[str, Any] = {}
        for n in (20, 22, 24):
            sub = [r for r in b2_rows if r["n_farms"] == n]
            b2_by_n[f"n{n}"] = {
                "instances": len(sub),
                "complete_exact_count": sum(1 for r in sub if r["complete_exact"]),
                "grb_timeouts_total": sum(r["grb_timeouts"] for r in sub),
                "total_labels": safe_stats([float(r["total_labels"]) for r in sub]),
                "sky_routes": safe_stats([float(r["sky_routes"]) for r in sub]),
                "unique_profiles": safe_stats([float(r["unique_profiles"]) for r in sub]),
                "pareto_pts": safe_stats([float(r["pareto_pts"]) for r in sub]),
                "pricing_cpp_ms": safe_stats([float(r["pricing_cpp_ms"]) for r in sub]),
                "grb_pure_ms": safe_stats([float(r["grb_pure_ms"]) for r in sub]),
                "hybrid_total_ms": safe_stats([float(r["hybrid_total_ms"]) for r in sub]),
            }

        b4_rows: list[dict[str, Any]] = []
        if args.include_n25_probe:
            print("\n=== BLOCK 4: Physical-Memory Limit Probe n=25 (mode=0, max_labels=85M, TL=30s) ===", flush=True)
            b4_csv_path = out_dir / "hybrid_exact_block4_n25_probe.csv"
            b4_fields = [
                "instance_id", "n_farms", "geometry_kind", "nveh", "complete_exact", "total_labels",
                "raw_routes", "sky_routes", "unique_profiles", "max_collapsed_cols", "max_reduced_cols",
                "rc_zero_gap_hits", "pareto_pts", "sp_solves", "grb_timeouts", "peak_child_rss_gib",
                "pricing_cpp_ms", "parse_ms", "grb_pure_ms", "grb_sweep_total_ms", "hybrid_total_ms",
            ]
            b4_summary_rows: list[dict[str, Any]] = []
            with b4_csv_path.open("w", newline="", encoding="utf-8") as b4_fh:
                b4_writer = csv.DictWriter(b4_fh, fieldnames=b4_fields)
                b4_writer.writeheader()
                b4_fh.flush()
                for k_idx, (kind, seed) in enumerate((("uniform", 25101), ("clustered", 25102)), 1):
                    inst25 = make_scaling_instance(25, kind, seed, 10, 8, 7, k_idx)
                    hyb25 = run_hybrid_a2_gurobi(
                        inst25, inst25["fixed_active_ws"], mode=0, eps_max=100.0, max_labels=85_000_000, mip_time_limit_s=30.0
                    )
                    row = {
                        "instance_id": inst25["instance_id"],
                        "n_farms": 25,
                        "geometry_kind": kind,
                        "nveh": 10,
                        "complete_exact": hyb25["complete"],
                        "total_labels": hyb25["total_labels"],
                        "raw_routes": hyb25["raw_routes"],
                        "sky_routes": hyb25["sky_routes"],
                        "unique_profiles": hyb25["unique_profiles"],
                        "max_collapsed_cols": hyb25["max_collapsed_cols"],
                        "max_reduced_cols": hyb25["max_reduced_cols"],
                        "rc_zero_gap_hits": hyb25["rc_zero_gap_hits"],
                        "pareto_pts": len(hyb25["front"]),
                        "sp_solves": hyb25["sp_solves"],
                        "grb_timeouts": hyb25["grb_timeouts"],
                        "peak_child_rss_gib": hyb25["peak_child_rss_gib"],
                        "pricing_cpp_ms": round(hyb25["pricing_cpp_ms"], 2),
                        "parse_ms": round(hyb25["parse_ms"], 2),
                        "grb_pure_ms": round(hyb25["grb_pure_ms"], 2),
                        "grb_sweep_total_ms": round(hyb25["grb_sweep_total_ms"], 2),
                        "hybrid_total_ms": round(hyb25["hybrid_total_ms"], 2),
                    }
                    b4_rows.append(row)
                    b4_summary_rows.append({**row, "front": hyb25["front"]})
                    b4_writer.writerow(row)
                    b4_fh.flush()

        summary = {
            "versions": {"gurobi": grb_ver, "threads": 1, "binary": BIN_MAIN.name},
            "block1_n20_xsh20": {
                "instances": len(b1_rows),
                "complete_exact_count": sum(1 for r in b1_rows if r["complete_exact"]),
                "grb_timeouts_total": sum(r["grb_timeouts"] for r in b1_rows),
                "pareto_pts_exact": safe_stats([float(r["pareto_pts_exact"]) for r in b1_rows]),
                "old_a0_pts": safe_stats([float(r["old_a0_pts"]) for r in b1_rows]),
                "old_a1_pts": safe_stats([float(r["old_a1_pts"]) for r in b1_rows]),
                "old_a2_pts": safe_stats([float(r["old_a2_pts"]) for r in b1_rows]),
                "mean_old_a0_recall": round(statistics.mean(r["old_a0_recall_vs_exact"] for r in b1_rows), 4),
                "mean_old_a1_recall": round(statistics.mean(r["old_a1_recall_vs_exact"] for r in b1_rows), 4),
                "mean_old_a2_recall": round(statistics.mean(r["old_a2_recall_vs_exact"] for r in b1_rows), 4),
                "sky_routes": safe_stats([float(r["sky_routes"]) for r in b1_rows]),
                "unique_profiles": safe_stats([float(r["unique_profiles"]) for r in b1_rows]),
                "pricing_cpp_ms": safe_stats([float(r["pricing_cpp_ms"]) for r in b1_rows]),
                "parse_ms": safe_stats([float(r["parse_ms"]) for r in b1_rows]),
                "grb_pure_ms": safe_stats([float(r["grb_pure_ms"]) for r in b1_rows]),
                "grb_sweep_total_ms": safe_stats([float(r["grb_sweep_total_ms"]) for r in b1_rows]),
                "hybrid_total_ms": safe_stats([float(r["hybrid_total_ms"]) for r in b1_rows]),
            },
            "block2_scaling_n20_n24": b2_by_n,
            "block3_memory_n20": {
                "instances": len(b3_rows),
                "complete_exact_count": sum(1 for r in b3_rows if r["complete_exact"]),
                "rows": b3_rows,
            },
        }
        if b4_rows:
            summary["block4_n25_limit_probe"] = {
                "instances": len(b4_rows),
                "complete_pricing_count": sum(1 for r in b4_rows if r["complete_exact"]),
                "zero_timeout_exact_count": sum(1 for r in b4_rows if r["complete_exact"] and r["grb_timeouts"] == 0),
                "max_labels_budget": 85000000,
                "mip_time_limit_s": 30.0,
                "peak_rss_gib_range": [
                    min(r["peak_child_rss_gib"] for r in b4_rows),
                    max(r["peak_child_rss_gib"] for r in b4_rows),
                ],
                "rows": b4_summary_rows,
            }
        (out_dir / "hybrid_exact_n20_n24_summary.json").write_text(
            json.dumps(summary, indent=2) + "\n", encoding="utf-8"
        )
        print(json.dumps(summary, indent=2), flush=True)
        return 0
    finally:
        if GRB_ENV is not None:
            try:
                GRB_ENV.dispose()
            except Exception:
                pass


if __name__ == "__main__":
    raise SystemExit(main())
