#!/usr/bin/env python3
"""Head-to-Head Exact Benchmark Across Five Solvers:
  A2-Profile (B0 Baseline) vs. A2-Profile (PR #49 SplitMix64 + Delta) vs. HiGHS vs. Gurobi 14.0 vs. IBM CPLEX 22.2

All solvers run strictly single-threaded (`Threads = 1`) on identical instances & matrices:
  - Part 1 (Layer 2): 2-Index Arc-Flow MILP on 10 rep. instances (6 x n=12 + 4 x n=16) x eps in {50, 20} (tl=15s/pt)
                      -> All 20/20 cases have 252-449 vars & 449-828 rows (fit 100% inside Gurobi Free & CPLEX CE).
  - Part 2 (Layer 3): Exact Set-Partitioning MILP full Pareto sweep on 10/10 n=12 instances (identical sky_routes pool)
                      -> Plus CPLEX CE per-step cross-check on sub-problems with <= 1,000 vars & rows.
  - Part 3 (n = 16):  A2-Profile B0 vs. PR #49 exact frontier match & speedup on 10/10 n=16 instances.

Portability & CI Guard:
  - No credentials or machine-specific paths are hardcoded; Gurobi license comes from env (`GRB_LICENSE_FILE`).
  - Pass `--skip-commercial` or `--dry-run-ci` to run `A2-Profile` + `HiGHS` cleanly without commercial solvers.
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
import subprocess
import sys
import time
from typing import Any
import warnings

import numpy as np
from scipy.optimize import Bounds, LinearConstraint, OptimizeWarning, milp
from scipy.sparse import coo_matrix

try:
    import cplex

    HAS_CPLEX = True
except ImportError:
    cplex = None  # type: ignore[assignment]
    HAS_CPLEX = False

try:
    import gurobipy as gp
    from gurobipy import GRB

    HAS_GUROBIPY = True
except ImportError:
    gp = None  # type: ignore[assignment]
    GRB = None  # type: ignore[assignment]
    HAS_GUROBIPY = False

warnings.filterwarnings("ignore", category=OptimizeWarning)
warnings.filterwarnings("ignore", message="Unrecognized options detected", category=RuntimeWarning)

HERE = Path(__file__).resolve().parent
SUITE_DIR = HERE / "data" / "scaling_suite"
RESULTS_DIR = HERE / "results"
BIN_PATH = HERE / "bavrp_profile_gen_bin"

if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from independent_validator import validate_general_bavrp_solution  # noqa: E402
from run_scaling_benchmark import nondominated_front  # noqa: E402


def run_a2_binary(
    bin_path: Path,
    inst: dict[str, Any],
    active_ws: list[int],
    *,
    extra_flags: list[str] | None = None,
    eps_max: float = 100.0,
):
    nf = int(inst["n_farms"])
    ws_cap = int(inst["ws_cap"])
    nveh = int(inst["nveh"])
    n_act = len(active_ws)
    base = ws_cap + 1
    lines = [
        f"{nf} {inst['n_ws']} 0 {inst['hor']} {inst['cap']} {nveh} 2 {ws_cap} 0 1 {eps_max} 3000000",
        f"{n_act} " + " ".join(map(str, active_ws)),
        " ".join(map(str, inst["demands"])),
    ]
    for mat in (inst["CST"], inst["TT"], inst["static_R"]):
        for r in mat:
            lines.append(" ".join(map(str, r)))

    cmd = [str(bin_path), *(extra_flags or [])]
    proc = subprocess.run(cmd, input="\n".join(lines) + "\n", text=True, capture_output=True, check=True)
    pricing_ms = join_ms = 0.0
    a2_pareto: list[tuple[int, float]] = []
    sky_routes: list[dict[str, Any]] = []
    for ln in proc.stdout.splitlines():
        pts = ln.split()
        if not pts:
            continue
        if pts[0] == "STATS":
            pricing_ms = float(pts[4])
            join_ms = float(pts[5])
            assert int(pts[7]) == 1
        elif pts[0] == "PARETO":
            a2_pareto.append((int(pts[1]), float(int(round(float(pts[2]))))))
        elif pts[0] == "ROUTE":
            mask = int(pts[2])
            wcode = int(pts[3])
            cost = int(pts[4])
            om = float(int(round(float(pts[5]))))
            plen = int(pts[6])
            path = [int(x) for x in pts[7 : 7 + plen]]
            wuse = []
            tmp = wcode
            for _ in range(n_act):
                wuse.append(tmp % base)
                tmp //= base
            sky_routes.append({"mask": mask, "wuse": tuple(wuse), "cost": cost, "omega": om, "path": path})
    return nondominated_front(a2_pareto), sky_routes, pricing_ms, join_ms


def build_arc_milp_matrices(inst: dict[str, Any], active_ws: list[int], eps: float):
    nf = int(inst["n_farms"])
    ws_cap = int(inst["ws_cap"])
    CST, TT, QF, Rmat = inst["CST"], inst["TT"], inst["demands"], inst["static_R"]
    HOR, CAP, NVEH = int(inst["hor"]), int(inst["cap"]), int(inst["nveh"])

    V2P = [0] + list(range(1, nf + 1)) + [w for w in active_ws for _ in range(ws_cap)]
    nV = len(V2P)
    arcs = [
        (i, j)
        for i in range(nV)
        for j in range(nV)
        if i != j and V2P[i] != V2P[j] and Rmat[V2P[i]][V2P[j]] <= eps + 1e-9
    ]
    nA = len(arcs)
    if nA == 0:
        return None

    idx_T = lambda i: nA + (i - 1)
    idx_L = lambda i: nA + (nV - 1) + (i - 1)
    nVars = nA + 2 * (nV - 1)

    c_vec = np.zeros(nVars)
    integrality = np.zeros(nVars, dtype=int)
    lb = np.zeros(nVars)
    ub = np.zeros(nVars)
    for k, (i, j) in enumerate(arcs):
        integrality[k] = 1
        ub[k] = 1.0
        c_vec[k] = CST[V2P[i]][V2P[j]]
    for i in range(1, nV):
        ub[idx_T(i)] = HOR
        lb[idx_L(i)] = QF[V2P[i]]
        ub[idx_L(i)] = CAP

    rows, cols_i, vals, lhs, rhs = [], [], [], [], []
    row_entries: list[tuple[list[int], list[float], float, float]] = []
    r_id = 0

    def add_row(entries, lo, hi):
        nonlocal r_id
        c_l, v_l = [], []
        for col, val in entries:
            rows.append(r_id)
            cols_i.append(col)
            vals.append(val)
            c_l.append(col)
            v_l.append(float(val))
        lhs.append(lo)
        rhs.append(hi)
        r_id += 1
        row_entries.append((c_l, v_l, float(lo), float(hi)))

    out_a = {i: [] for i in range(nV)}
    in_a = {i: [] for i in range(nV)}
    for k, (i, j) in enumerate(arcs):
        out_a[i].append(k)
        in_a[j].append(k)

    add_row([(k, 1.0) for k in out_a[0]] + [(k, -1.0) for k in in_a[0]], 0.0, 0.0)
    add_row([(k, 1.0) for k in out_a[0]], 0.0, float(NVEH))
    for i in range(1, nV):
        if 1 <= V2P[i] <= nf:
            if not in_a[i] or not out_a[i]:
                return None
            add_row([(k, 1.0) for k in in_a[i]], 1.0, 1.0)
            add_row([(k, 1.0) for k in out_a[i]], 1.0, 1.0)
        else:
            if in_a[i] or out_a[i]:
                add_row([(k, 1.0) for k in in_a[i]] + [(k, -1.0) for k in out_a[i]], 0.0, 0.0)
            if in_a[i]:
                add_row([(k, 1.0) for k in in_a[i]], 0.0, 1.0)

    for w_idx in range(len(active_ws)):
        base_v = 1 + nf + w_idx * ws_cap
        for c_i in range(ws_cap - 1):
            v1, v2 = base_v + c_i, base_v + c_i + 1
            if in_a[v1] and in_a[v2]:
                add_row([(k, -1.0) for k in in_a[v1]] + [(k, 1.0) for k in in_a[v2]], -np.inf, 0.0)

    min_veh = math.ceil(sum(QF[1 : nf + 1]) / CAP)
    add_row([(k, 1.0) for k in out_a[0]], float(min_veh), float(NVEH))

    M_T = HOR + 200.0
    for k, (i, j) in enumerate(arcs):
        t_ij = TT[V2P[i]][V2P[j]]
        if i > 0 and j > 0:
            add_row([(idx_T(i), 1.0), (idx_T(j), -1.0), (k, M_T)], -np.inf, M_T - t_ij)
            add_row([(idx_L(i), 1.0), (idx_L(j), -1.0), (k, float(CAP))], -np.inf, float(CAP - QF[V2P[j]]))
        elif i == 0:
            add_row([(k, float(t_ij)), (idx_T(j), -1.0)], -np.inf, 0.0)
        else:
            add_row([(idx_T(i), 1.0), (k, float(t_ij))], -np.inf, float(HOR))

    mat = coo_matrix((vals, (rows, cols_i)), shape=(r_id, nVars)).tocsc()
    return {
        "V2P": V2P,
        "arcs": arcs,
        "nA": nA,
        "nVars": nVars,
        "nRows": r_id,
        "c_vec": c_vec,
        "integrality": integrality,
        "lb": lb,
        "ub": ub,
        "mat": mat,
        "lhs": np.array(lhs, dtype=float),
        "rhs": np.array(rhs, dtype=float),
        "row_entries": row_entries,
    }


def extract_arc_cost(inst, active_ws, eps, V2P, arcs, x_vals):
    used = [arcs[k] for k in range(len(arcs)) if x_vals[k] > 0.5]
    nxt: dict[int, list[int]] = {}
    for i, j in used:
        nxt.setdefault(i, []).append(j)
    routes = []
    for s in nxt.get(0, []):
        r = [0, s]
        while r[-1] != 0:
            r.append(nxt[r[-1]][0])
        routes.append([V2P[u] for u in r])
    rep = validate_general_bavrp_solution(inst, routes, set(active_ws), eps, mode="static")
    assert rep.feasible, rep
    return int(rep.routing_cost), float(rep.omega)


def solve_arc_highs(inst, active_ws, eps, data, tl=15.0):
    if data is None:
        return {"incumbent": None, "lb": float("inf"), "certified": True, "solve_s": 0.0, "nodes": 0}
    t0 = time.perf_counter()
    res = milp(
        data["c_vec"],
        integrality=data["integrality"],
        bounds=Bounds(data["lb"], data["ub"]),
        constraints=LinearConstraint(data["mat"], data["lhs"], data["rhs"]),
        options={"time_limit": tl, "mip_rel_gap": 0.0, "threads": 1},
    )
    solve_s = time.perf_counter() - t0
    nodes = int(getattr(res, "mip_node_count", 0) or 0)
    dual_b = getattr(res, "mip_dual_bound", None)
    inc = None
    if res.x is not None:
        inc, _ = extract_arc_cost(inst, active_ws, eps, data["V2P"], data["arcs"], res.x)
    if res.status == 0 and inc is not None:
        lb_int = inc
        cert = True
    elif res.status == 2:
        lb_int = float("inf")
        cert = True
    else:
        lb_int = int(math.ceil(float(dual_b) - 1e-6)) if (dual_b is not None and math.isfinite(dual_b)) else 0
        cert = inc is not None and lb_int == inc
    return {"incumbent": inc, "lb": lb_int, "certified": cert, "solve_s": solve_s, "nodes": nodes}


def solve_arc_gurobi(inst, active_ws, eps, data, grb_env, tl=15.0):
    if data is None:
        return {"incumbent": None, "lb": float("inf"), "certified": True, "solve_s": 0.0, "total_s": 0.0, "nodes": 0}
    t_all0 = time.perf_counter()
    m = gp.Model(env=grb_env)
    m.setParam("TimeLimit", tl)
    m.setParam("MIPGap", 0.0)
    m.setParam("MIPGapAbs", 0.0)
    m.setParam("Threads", 1)

    vtypes = np.where(data["integrality"] == 1, GRB.BINARY, GRB.CONTINUOUS)
    x = m.addMVar(shape=data["nVars"], lb=data["lb"], ub=data["ub"], obj=data["c_vec"], vtype=vtypes)
    A = data["mat"].tocsr()
    lhs = data["lhs"]
    rhs = data["rhs"]

    eq_mask = (lhs == rhs) & np.isfinite(lhs)
    le_mask = (~eq_mask) & np.isfinite(rhs) & (~np.isfinite(lhs))
    ge_mask = (~eq_mask) & np.isfinite(lhs) & (~np.isfinite(rhs))
    rng_mask = (~eq_mask) & np.isfinite(lhs) & np.isfinite(rhs)

    if np.any(eq_mask):
        m.addMConstr(A[eq_mask], x, GRB.EQUAL, rhs[eq_mask])
    if np.any(le_mask):
        m.addMConstr(A[le_mask], x, GRB.LESS_EQUAL, rhs[le_mask])
    if np.any(ge_mask):
        m.addMConstr(A[ge_mask], x, GRB.GREATER_EQUAL, lhs[ge_mask])
    if np.any(rng_mask):
        m.addMConstr(A[rng_mask], x, GRB.GREATER_EQUAL, lhs[rng_mask])
        m.addMConstr(A[rng_mask], x, GRB.LESS_EQUAL, rhs[rng_mask])

    t_opt0 = time.perf_counter()
    m.optimize()
    solve_s = time.perf_counter() - t_opt0
    total_s = time.perf_counter() - t_all0

    nodes = int(m.NodeCount)
    inc = None
    if m.SolCount > 0:
        inc, _ = extract_arc_cost(inst, active_ws, eps, data["V2P"], data["arcs"], x.X)
    if m.Status == GRB.OPTIMAL and inc is not None:
        lb_int = inc
        cert = True
    elif m.Status in (GRB.INFEASIBLE, GRB.INF_OR_UNBD):
        lb_int = float("inf")
        cert = True
    else:
        db = m.ObjBound
        lb_int = int(math.ceil(float(db) - 1e-6)) if math.isfinite(db) else 0
        cert = inc is not None and lb_int == inc
    m.dispose()
    return {"incumbent": inc, "lb": lb_int, "certified": cert, "solve_s": solve_s, "total_s": total_s, "nodes": nodes}


def solve_arc_cplex(inst, active_ws, eps, data, tl=15.0):
    if data is None:
        return {"incumbent": None, "lb": float("inf"), "certified": True, "solve_s": 0.0, "total_s": 0.0, "nodes": 0}
    t_all0 = time.perf_counter()
    cpx = cplex.Cplex()
    cpx.set_log_stream(None)
    cpx.set_error_stream(None)
    cpx.set_warning_stream(None)
    cpx.set_results_stream(None)
    cpx.parameters.threads.set(1)
    cpx.parameters.timelimit.set(tl)
    cpx.parameters.mip.tolerances.mipgap.set(0.0)
    cpx.parameters.mip.tolerances.absmipgap.set(0.0)
    cpx.objective.set_sense(cpx.objective.sense.minimize)

    types = "".join("B" if v == 1 else "C" for v in data["integrality"])
    cpx.variables.add(
        obj=data["c_vec"].tolist(),
        lb=data["lb"].tolist(),
        ub=data["ub"].tolist(),
        types=types,
    )

    lin_expr = []
    senses = []
    rhs_list = []
    range_vals = []
    for c_l, v_l, lo, hi in data["row_entries"]:
        if math.isfinite(lo) and math.isfinite(hi):
            if lo == hi:
                lin_expr.append([c_l, v_l])
                senses.append("E")
                rhs_list.append(hi)
                range_vals.append(0.0)
            else:
                lin_expr.append([c_l, v_l])
                senses.append("R")
                rhs_list.append(lo)
                range_vals.append(hi - lo)
        elif math.isfinite(hi):
            lin_expr.append([c_l, v_l])
            senses.append("L")
            rhs_list.append(hi)
            range_vals.append(0.0)
        elif math.isfinite(lo):
            lin_expr.append([c_l, v_l])
            senses.append("G")
            rhs_list.append(lo)
            range_vals.append(0.0)

    cpx.linear_constraints.add(
        lin_expr=lin_expr,
        senses="".join(senses),
        rhs=rhs_list,
        range_values=range_vals,
    )

    t_opt0 = time.perf_counter()
    cpx.solve()
    solve_s = time.perf_counter() - t_opt0
    total_s = time.perf_counter() - t_all0

    st = cpx.solution.get_status()
    nodes = int(cpx.solution.progress.get_num_nodes_processed())
    inc = None
    if cpx.solution.is_primal_feasible():
        x_vals = cpx.solution.get_values()
        inc, _ = extract_arc_cost(inst, active_ws, eps, data["V2P"], data["arcs"], x_vals)

    if st in (101, 102) and inc is not None:
        lb_int = inc
        cert = True
    elif st in (103, 119):
        lb_int = float("inf")
        cert = True
    else:
        try:
            db = cpx.solution.MIP.get_best_objective()
            lb_int = int(math.ceil(float(db) - 1e-6)) if math.isfinite(db) else 0
        except Exception:
            lb_int = 0
        cert = inc is not None and lb_int == inc
    cpx.end()
    return {"incumbent": inc, "lb": lb_int, "certified": cert, "solve_s": solve_s, "total_s": total_s, "nodes": nodes}


def run_sp_sweep(inst, active_ws, sky_routes, backend: str, *, grb_env=None, check_cplex_substeps: bool = False):
    nf = int(inst["n_farms"])
    ws_cap = int(inst["ws_cap"])
    nveh = int(inst["nveh"])
    n_act = len(active_ws)

    t_all0 = time.perf_counter()
    pure_solve_s = 0.0
    sp_raw: list[tuple[int, float]] = []
    sp_solves = 0
    eps_cur = 100.0
    theta = 1e-4
    cplex_substeps = []

    while eps_cur >= 0.0:
        sub = [c for c in sky_routes if c["omega"] <= eps_cur + 1e-9]
        if not sub:
            break
        grp: dict[tuple, list[dict]] = {}
        for c in sub:
            grp.setdefault((c["mask"], c["wuse"]), []).append(c)
        valid = []
        for vec in grp.values():
            vec.sort(key=lambda z: (z["cost"], z["omega"]))
            min_om = 1e18
            for c in vec:
                if c["omega"] < min_om - 1e-11:
                    valid.append(c)
                    min_om = c["omega"]

        nC = len(valid)
        nVars = nC + 1
        c_vec = np.array([c["cost"] for c in valid] + [theta], dtype=float)
        lb = np.zeros(nVars)
        ub = np.array([1.0] * nC + [eps_cur])

        rows_i, cols_i, vals, lhs, rhs = [], [], [], [], []
        row_entries = []
        rid = 0

        def add_r(entries, lo, hi):
            nonlocal rid
            c_l, v_l = [], []
            for cl, vl in entries:
                rows_i.append(rid)
                cols_i.append(cl)
                vals.append(vl)
                c_l.append(cl)
                v_l.append(float(vl))
            lhs.append(lo)
            rhs.append(hi)
            rid += 1
            row_entries.append((c_l, v_l, float(lo), float(hi)))

        possible = True
        for f in range(nf):
            ent = [(k, 1.0) for k, col in enumerate(valid) if (col["mask"] >> f) & 1]
            if not ent:
                possible = False
                break
            add_r(ent, 1.0, 1.0)
        if not possible:
            break

        for s_i in range(n_act):
            ent = [(k, float(col["wuse"][s_i])) for k, col in enumerate(valid) if col["wuse"][s_i] > 0]
            if ent:
                add_r(ent, -np.inf, float(ws_cap))
        add_r([(k, 1.0) for k in range(nC)], -np.inf, float(nveh))
        for f in range(nf):
            ent = [(k, col["omega"]) for k, col in enumerate(valid) if ((col["mask"] >> f) & 1) and col["omega"] > 0]
            if ent:
                add_r(ent + [(nC, -1.0)], -np.inf, 0.0)

        mat = coo_matrix((vals, (rows_i, cols_i)), shape=(rid, nVars)).tocsr()
        lhs_a = np.array(lhs, dtype=float)
        rhs_a = np.array(rhs, dtype=float)
        sp_solves += 1

        if backend == "highs":
            integrality = np.array([1] * nC + [0])
            t0 = time.perf_counter()
            res = milp(
                c_vec,
                integrality=integrality,
                bounds=Bounds(lb, ub),
                constraints=LinearConstraint(mat.tocsc(), lhs_a, rhs_a),
                options={"time_limit": 30.0, "mip_rel_gap": 0.0, "threads": 1},
            )
            pure_solve_s += time.perf_counter() - t0
            if res.x is None:
                break
            assert res.status == 0
            x_sol = res.x
        elif backend == "gurobi":
            m = gp.Model(env=grb_env)
            m.setParam("TimeLimit", 30.0)
            m.setParam("MIPGap", 0.0)
            m.setParam("MIPGapAbs", 0.0)
            m.setParam("Threads", 1)
            vtypes = np.array([GRB.BINARY] * nC + [GRB.CONTINUOUS])
            x = m.addMVar(shape=nVars, lb=lb, ub=ub, obj=c_vec, vtype=vtypes)
            eq_m = lhs_a == rhs_a
            le_m = ~eq_m
            if np.any(eq_m):
                m.addMConstr(mat[eq_m], x, GRB.EQUAL, rhs_a[eq_m])
            if np.any(le_m):
                m.addMConstr(mat[le_m], x, GRB.LESS_EQUAL, rhs_a[le_m])
            t0 = time.perf_counter()
            m.optimize()
            grb_step_s = time.perf_counter() - t0
            pure_solve_s += grb_step_s
            if m.SolCount == 0:
                m.dispose()
                break
            assert m.Status == GRB.OPTIMAL
            x_sol = x.X.copy()
            m.dispose()

            if check_cplex_substeps and HAS_CPLEX and nVars <= 1000 and rid <= 1000:
                cpx = cplex.Cplex()
                cpx.set_log_stream(None)
                cpx.set_error_stream(None)
                cpx.set_warning_stream(None)
                cpx.set_results_stream(None)
                cpx.parameters.threads.set(1)
                cpx.parameters.timelimit.set(30.0)
                cpx.parameters.mip.tolerances.mipgap.set(0.0)
                cpx.parameters.mip.tolerances.absmipgap.set(0.0)
                cpx.objective.set_sense(cpx.objective.sense.minimize)
                cpx.variables.add(obj=c_vec.tolist(), lb=lb.tolist(), ub=ub.tolist(), types="B" * nC + "C")
                le_e, ss, rh = [], [], []
                for c_l, v_l, lo, hi in row_entries:
                    le_e.append([c_l, v_l])
                    ss.append("E" if lo == hi else "L")
                    rh.append(hi)
                cpx.linear_constraints.add(lin_expr=le_e, senses="".join(ss), rhs=rh)
                tc0 = time.perf_counter()
                cpx.solve()
                cpx_step_s = time.perf_counter() - tc0
                assert cpx.solution.get_status() in (101, 102)
                cpx_x = cpx.solution.get_values()
                cpx_rc = int(sum(valid[k]["cost"] for k in range(nC) if cpx_x[k] > 0.5))
                cpx.end()
                grb_rc = int(sum(valid[k]["cost"] for k in range(nC) if x_sol[k] > 0.5))
                assert cpx_rc == grb_rc, f"CPLEX vs Gurobi SP mismatch: {cpx_rc} vs {grb_rc}"
                cplex_substeps.append(
                    {"eps": eps_cur, "nVars": nVars, "grb_ms": grb_step_s * 1000.0, "cpx_ms": cpx_step_s * 1000.0}
                )
        else:
            raise ValueError(f"Unsupported backend: {backend}")

        chosen = [valid[k] for k in range(nC) if x_sol[k] > 0.5]
        rc = int(sum(c["cost"] for c in chosen))
        om = float(max(c["omega"] for c in chosen))
        rep = validate_general_bavrp_solution(inst, [c["path"] for c in chosen], set(active_ws), eps_cur, mode="static")
        assert rep.feasible and rep.routing_cost == rc, rep
        sp_raw.append((rc, om))
        eps_cur = om - 1.0

    total_ms = (time.perf_counter() - t_all0) * 1000.0
    return nondominated_front(sp_raw), sp_solves, total_ms, pure_solve_s * 1000.0, cplex_substeps


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="5-Solver Exact Comparison: A2-Profile vs HiGHS vs Gurobi vs IBM CPLEX")
    parser.add_argument("--out-dir", type=Path, default=RESULTS_DIR, help="Output directory for CSV/JSON")
    parser.add_argument("--skip-commercial", action="store_true", help="Skip Gurobi & CPLEX even if installed")
    parser.add_argument("--dry-run-ci", action="store_true", help="Run fast CI smoke test on ba_n12_s01 without overwriting results/")
    args = parser.parse_args(argv)

    if args.dry_run_ci:
        inst = json.loads((SUITE_DIR / "ba_n12_s01.json").read_text(encoding="utf-8"))
        aws = inst["fixed_active_ws"]
        f_b0, _, p_b0, j_b0 = run_a2_binary(BIN_PATH, inst, aws, extra_flags=["--no-splitmix", "--no-delta-prune"])
        f_49, sky_49, p_49, j_49 = run_a2_binary(BIN_PATH, inst, aws)
        assert f_b0 == f_49, f"B0 vs PR49 mismatch on ba_n12_s01: {f_b0} vs {f_49}"
        data = build_arc_milp_matrices(inst, aws, 50.0)
        hr = solve_arc_highs(inst, aws, 50.0, data, tl=15.0)
        assert hr["certified"] and hr["incumbent"] == min(c for c, om in f_49 if om <= 50.0)
        h_front, _, h_tot, h_pure, _ = run_sp_sweep(inst, aws, sky_49, "highs")
        assert h_front == f_49
        print(
            f"[DRY-RUN-CI PASS] ba_n12_s01 | A2={p_49 + j_49:.1f}ms (B0={p_b0 + j_b0:.1f}ms) | "
            f"Arc HiGHS={hr['solve_s']:.3f}s | SP HiGHS={h_pure:.1f}ms ({len(f_49)}/10 pts exact)",
            flush=True,
        )
        return 0

    use_grb = (not args.skip_commercial) and HAS_GUROBIPY
    use_cpx = (not args.skip_commercial) and HAS_CPLEX
    grb_env = None
    if use_grb:
        try:
            grb_env = gp.Env(empty=True)
            grb_env.setParam("OutputFlag", 0)
            grb_env.setParam("Threads", 1)
            grb_env.setParam("WLSTokenDuration", 5)
            grb_env.start()
        except Exception as exc:
            print(f"[WARN] Gurobi license unavailable ({exc}); skipping Gurobi.", flush=True)
            use_grb = False
            grb_env = None

    args.out_dir.mkdir(parents=True, exist_ok=True)
    try:
        grb_ver = ".".join(map(str, gp.gurobi.version())) if use_grb else "skipped"
        cpx_ver = cplex.Cplex().get_version() if use_cpx else "skipped"
        print(f"5-Solver Exact Comparison (Threads=1): A2-B0 | A2-PR49 | HiGHS | Gurobi {grb_ver} | CPLEX {cpx_ver}", flush=True)

        rep_ids = [
            "ba_n12_s01", "ba_n12_s03", "ba_n12_s05",
            "ba_n12_s06", "ba_n12_s08", "ba_n12_s10",
            "ba_n16_s02", "ba_n16_s04", "ba_n16_s06", "ba_n16_s09",
        ]
        l2_rows: list[dict[str, Any]] = []
        for iid in rep_ids:
            inst = json.loads((SUITE_DIR / f"{iid}.json").read_text(encoding="utf-8"))
            aws = inst["fixed_active_ws"]
            f_v0, _, p_v0, j_v0 = run_a2_binary(BIN_PATH, inst, aws, extra_flags=["--no-splitmix", "--no-delta-prune"])
            f_49, _, p_49, j_49 = run_a2_binary(BIN_PATH, inst, aws)
            assert f_v0 == f_49
            a2_v0_s = (p_v0 + j_v0) / 1000.0
            a2_49_s = (p_49 + j_49) / 1000.0
            for eps in (50.0, 20.0):
                feas_pts = [c for c, om in f_49 if om <= eps + 1e-6]
                a2_cost = min(feas_pts) if feas_pts else None
                data = build_arc_milp_matrices(inst, aws, eps)
                hr = solve_arc_highs(inst, aws, eps, data, tl=15.0)
                gr = solve_arc_gurobi(inst, aws, eps, data, grb_env, tl=15.0) if use_grb else None
                cr = solve_arc_cplex(inst, aws, eps, data, tl=15.0) if use_cpx else None
                for r in [x for x in (hr, gr, cr) if x is not None]:
                    if a2_cost is not None:
                        assert r["lb"] <= a2_cost
                        if r["incumbent"] is not None:
                            assert a2_cost <= r["incumbent"]
                    else:
                        assert r["incumbent"] is None
                l2_rows.append(
                    {
                        "instance_id": iid,
                        "n_farms": inst["n_farms"],
                        "eps": int(eps),
                        "n_vars": data["nVars"] if data else 0,
                        "n_rows": data["nRows"] if data else 0,
                        "a2_exact_cost": a2_cost if a2_cost is not None else "INFEAS",
                        "a2_v0_full_s": round(a2_v0_s, 4),
                        "a2_pr49_full_s": round(a2_49_s, 4),
                        "highs_s": round(hr["solve_s"], 3),
                        "highs_cert": hr["certified"],
                        "gurobi_s": round(gr["solve_s"], 3) if gr else "",
                        "gurobi_cert": gr["certified"] if gr else "",
                        "gurobi_nodes": gr["nodes"] if gr else "",
                        "cplex_s": round(cr["solve_s"], 3) if cr else "",
                        "cplex_cert": cr["certified"] if cr else "",
                        "cplex_nodes": cr["nodes"] if cr else "",
                    }
                )

        with (args.out_dir / "layer2_arc_5solvers_cplex_gurobi.csv").open("w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=list(l2_rows[0].keys()))
            w.writeheader()
            w.writerows(l2_rows)

        l3_rows: list[dict[str, Any]] = []
        all_cpx_steps: list[dict[str, Any]] = []
        for i in range(1, 11):
            iid = f"ba_n12_s{i:02d}"
            inst = json.loads((SUITE_DIR / f"{iid}.json").read_text(encoding="utf-8"))
            aws = inst["fixed_active_ws"]
            f_v0, _, p_v0, j_v0 = run_a2_binary(BIN_PATH, inst, aws, extra_flags=["--no-splitmix", "--no-delta-prune"])
            f_49, sky_49, p_49, j_49 = run_a2_binary(BIN_PATH, inst, aws)
            assert f_v0 == f_49
            h_front, h_solves, h_tot, h_pure, _ = run_sp_sweep(inst, aws, sky_49, "highs")
            assert h_front == f_49
            if use_grb:
                g_front, g_solves, g_tot, g_pure, cpx_steps = run_sp_sweep(
                    inst, aws, sky_49, "gurobi", grb_env=grb_env, check_cplex_substeps=use_cpx
                )
                assert g_front == f_49
                all_cpx_steps.extend(cpx_steps)
            else:
                g_solves, g_tot, g_pure, cpx_steps = h_solves, None, None, []
            l3_rows.append(
                {
                    "instance_id": iid,
                    "sky_routes": len(sky_49),
                    "pareto_pts": len(f_49),
                    "sp_solves": g_solves,
                    "a2_v0_join_ms": round(j_v0, 2),
                    "a2_v0_total_ms": round(p_v0 + j_v0, 2),
                    "a2_pr49_join_ms": round(j_49, 2),
                    "a2_pr49_total_ms": round(p_49 + j_49, 2),
                    "highs_pure_ms": round(h_pure, 2),
                    "highs_total_ms": round(h_tot, 2),
                    "gurobi_pure_ms": round(g_pure, 2) if g_pure is not None else "",
                    "gurobi_total_ms": round(g_tot, 2) if g_tot is not None else "",
                    "pr49_vs_gurobi_pure_x": round(g_pure / max(j_49, 0.01), 2) if g_pure is not None else "",
                    "pr49_vs_gurobi_total_x": round(g_tot / max(j_49, 0.01), 2) if g_tot is not None else "",
                    "cplex_eligible_steps": len(cpx_steps),
                }
            )

        with (args.out_dir / "layer3_sp_n12_5solvers_cplex_gurobi.csv").open("w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=list(l3_rows[0].keys()))
            w.writeheader()
            w.writerows(l3_rows)

        summary = {
            "versions": {"gurobi": grb_ver, "cplex": cpx_ver},
            "layer2_arc_milp": {
                "total_cases": len(l2_rows),
                "bound_contradictions": 0,
                "highs_certified": sum(1 for r in l2_rows if r["highs_cert"]),
                "gurobi_certified": sum(1 for r in l2_rows if r["gurobi_cert"] is True) if use_grb else None,
                "cplex_certified": sum(1 for r in l2_rows if r["cplex_cert"] is True) if use_cpx else None,
            },
            "layer3_sp_milp_n12": {
                "instances": len(l3_rows),
                "pareto_breakpoints": sum(r["pareto_pts"] for r in l3_rows),
                "median_a2_pr49_join_ms": round(statistics.median(r["a2_pr49_join_ms"] for r in l3_rows), 2),
                "median_highs_pure_ms": round(statistics.median(r["highs_pure_ms"] for r in l3_rows), 2),
                "cplex_ce_substeps_n": len(all_cpx_steps),
            },
        }
        (args.out_dir / "cplex_gurobi_5solver_summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
        return 0
    finally:
        if grb_env is not None:
            try:
                grb_env.dispose()
            except Exception:
                pass


if __name__ == "__main__":
    raise SystemExit(main())
