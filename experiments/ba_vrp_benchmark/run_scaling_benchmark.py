#!/usr/bin/env python3
"""Multicore Multi-Size BA-VRP Benchmark Suite (n = 12, 16, 20; 30 Instances).

Modeled on the parallel ProcessPoolExecutor architecture of vkas0812-sys/vrp-capacity-allocation-profiles PR #3:
  - Supports --workers N / BAVRP_WORKERS (default: auto CPU cores; set 1 for strict single-core timing).
  - Pins BLAS/OpenMP/HiGHS to 1 thread per worker to eliminate thread oversubscription.
  - Preserves 100% deterministic row ordering regardless of worker completion order.
  - Validates EVERY returned Pareto solution with independent_validator.validate_general_bavrp_solution.

Tracks:
  1. fixed_static : Fixed 2 Open Wash Stations, Static Arc-Risk (A0 7-Grid vs A1 Wang 2023 vs A2-Profile)
  2. lrp_memory   : Full 6-Station Joint LRP, Contamination-Memory 'laya', C_fac=500
                    (A0 5-Grid vs A1 Wang 2023 Adaptive CG+MILP vs A2-CG-SR Monotone Pool + 3-Farm SR + Disjunctive Cuts)
"""
from __future__ import annotations

import argparse
import csv
import ctypes
from itertools import combinations
import json
import math
import subprocess
import sys
import time
import warnings
from pathlib import Path
import numpy as np
from scipy.optimize import Bounds, LinearConstraint, OptimizeWarning, linprog, milp
from scipy.sparse import coo_matrix

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from build_utils import ensure_native_binaries
from independent_validator import validate_general_bavrp_solution
from parallel_utils import pin_single_thread_env, pool_workers, run_parallel_ordered

pin_single_thread_env()
warnings.filterwarnings("ignore", category=OptimizeWarning)
warnings.filterwarnings("ignore", message="Unrecognized options detected", category=RuntimeWarning)

SUITE_DIR = HERE / "data" / "scaling_suite"
RESULTS_DIR = HERE / "results"
PROFILE_GEN_BIN = HERE / "bavrp_profile_gen_bin"
SR_GEN_SO = HERE / "libbavrpsrprice_gen.so"

CH4_GRID = [120, 95, 90, 80, 50, 20, 10]
LRP_GRID = [120.0, 80.0, 50.0, 20.0, 10.0]

# Lazy per-process C++ pricer handle
_PRICER_FN = None


def get_pricer_fn():
    global _PRICER_FN
    if _PRICER_FN is None:
        lib = ctypes.CDLL(str(SR_GEN_SO))
        fn = lib.price_sr_gen_cpp
        fn.restype = ctypes.c_int64
        P = np.ctypeslib.ndpointer
        fn.argtypes = [
            ctypes.c_int64, ctypes.c_int64,
            P(np.float64), P(np.int64), P(np.int64), P(np.int64),
            P(np.float64), P(np.float64), P(np.int64), P(np.int64),
            P(np.float64), P(np.float64), ctypes.c_double,
            ctypes.c_int64, P(np.uint64), P(np.float64),
            ctypes.c_double, ctypes.c_double, ctypes.c_double,
            ctypes.c_int, ctypes.c_int64, ctypes.c_int64, ctypes.c_int64,
            ctypes.c_int64, ctypes.c_int64, ctypes.c_int64,
            P(np.float64), P(np.int64), P(np.int64), P(np.int64),
        ]
        _PRICER_FN = fn
    return _PRICER_FN


def nondominated_front(points: list[tuple[int, float]], om_tol: float = 1e-2) -> list[tuple[int, float]]:
    """Filter (cost, omega) pairs to strictly non-dominated Pareto front sorted by increasing cost."""
    out: list[tuple[int, float]] = []
    for c, om in sorted(points, key=lambda x: (x[0], x[1])):
        if not out:
            out.append((c, om))
        elif c == out[-1][0]:
            if om < out[-1][1] - om_tol:
                out[-1] = (c, om)
        elif om < out[-1][1] - om_tol:
            out.append((c, om))
    return out


def pareto_recall(front: list[tuple[int, float]], ref_front: list[tuple[int, float]], om_tol: float = 0.05) -> float:
    """Fraction of reference Pareto points matched (cost equal, omega within om_tol)."""
    if not ref_front:
        return 1.0
    matched = 0
    for rc, rom in ref_front:
        if any(c == rc and abs(om - rom) <= om_tol for c, om in front):
            matched += 1
    return matched / len(ref_front)


# ======================================================================================
# TRACK 1: FIXED-STATION STATIC ARC-RISK (A0 vs A1 [Wang 2023] vs A2-Profile)
# ======================================================================================

def solve_static_compact_milp_gen(
    inst: dict,
    active_ws: list[int],
    eps: float,
    mode: str = "A1",
    cost_cap: int | None = None,
    theta: float = 1e-3,
    tl: float = 3.0,
) -> dict | None:
    """Generalized exact 2-index flow MILP with degree-disaggregated bottleneck epigraph (HiGHS, threads=1)."""
    n_farms = int(inst["n_farms"])
    ws_cap = int(inst["ws_cap"])
    CST = inst["CST"]
    TT = inst["TT"]
    QF = inst["demands"]
    Rmat = inst["static_R"]
    HOR = int(inst["hor"])
    CAP = int(inst["cap"])
    NVEH = int(inst["nveh"])

    V2P = [0] + list(range(1, n_farms + 1)) + [w for w in active_ws for _ in range(ws_cap)]
    nV = len(V2P)
    arcs = [
        (i, j) for i in range(nV) for j in range(nV)
        if i != j and V2P[i] != V2P[j] and Rmat[V2P[i]][V2P[j]] <= eps + 1e-9
    ]
    nA = len(arcs)
    if nA == 0:
        return None

    need_omega = mode in ("P2", "A1")
    idx_T = lambda i: nA + (i - 1)
    idx_L = lambda i: nA + (nV - 1) + (i - 1)
    idx_Om = nA + 2 * (nV - 1)
    nVars = idx_Om + (1 if need_omega else 0)

    c_vec = np.zeros(nVars)
    integrality = np.zeros(nVars)
    lb = np.zeros(nVars)
    ub = np.zeros(nVars)
    for k, (i, j) in enumerate(arcs):
        integrality[k] = 1
        ub[k] = 1.0
        if mode in ("P1", "A1"):
            c_vec[k] = CST[V2P[i]][V2P[j]]
    for i in range(1, nV):
        ub[idx_T(i)] = HOR
        lb[idx_L(i)] = QF[V2P[i]]
        ub[idx_L(i)] = CAP
    if need_omega:
        ub[idx_Om] = eps
        c_vec[idx_Om] = 1.0 if mode == "P2" else theta

    rows, cols_i, vals, lhs, rhs = [], [], [], [], []
    r_id = 0

    def add_row(entries, lo, hi):
        nonlocal r_id
        for col, val in entries:
            rows.append(r_id); cols_i.append(col); vals.append(val)
        lhs.append(lo); rhs.append(hi); r_id += 1

    out_a = {i: [] for i in range(nV)}
    in_a = {i: [] for i in range(nV)}
    for k, (i, j) in enumerate(arcs):
        out_a[i].append(k); in_a[j].append(k)

    add_row([(k, 1.0) for k in out_a[0]] + [(k, -1.0) for k in in_a[0]], 0.0, 0.0)
    add_row([(k, 1.0) for k in out_a[0]], 0.0, float(NVEH))
    for i in range(1, nV):
        if 1 <= V2P[i] <= n_farms:
            if not in_a[i] or not out_a[i]:
                return None
            add_row([(k, 1.0) for k in in_a[i]], 1.0, 1.0)
            add_row([(k, 1.0) for k in out_a[i]], 1.0, 1.0)
        else:
            if in_a[i] or out_a[i]:
                add_row([(k, 1.0) for k in in_a[i]] + [(k, -1.0) for k in out_a[i]], 0.0, 0.0)
            if in_a[i]:
                add_row([(k, 1.0) for k in in_a[i]], 0.0, 1.0)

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

    if need_omega:
        for i in range(1, nV):
            e_out = [(k, float(Rmat[V2P[i]][V2P[arcs[k][1]]])) for k in out_a[i] if Rmat[V2P[i]][V2P[arcs[k][1]]] > 0]
            if e_out:
                add_row(e_out + [(idx_Om, -1.0)], -np.inf, 0.0)
            e_in = [(k, float(Rmat[V2P[arcs[k][0]]][V2P[i]])) for k in in_a[i] if Rmat[V2P[arcs[k][0]]][V2P[i]] > 0]
            if e_in:
                add_row(e_in + [(idx_Om, -1.0)], -np.inf, 0.0)

    if mode == "P2" and cost_cap is not None:
        add_row([(k, float(CST[V2P[i]][V2P[j]])) for k, (i, j) in enumerate(arcs)], -np.inf, float(cost_cap) + 1e-6)

    mat = coo_matrix((vals, (rows, cols_i)), shape=(r_id, nVars)).tocsc()
    res = milp(
        c_vec, integrality=integrality, bounds=Bounds(lb, ub),
        constraints=LinearConstraint(mat, lhs, rhs),
        options={"time_limit": tl, "mip_rel_gap": 0.0, "threads": 1},
    )
    if res.x is None:
        return None
    used = [arcs[k] for k in range(nA) if res.x[k] > 0.5]
    nxt: dict[int, list[int]] = {}
    for i, j in used:
        nxt.setdefault(i, []).append(j)
    routes = []
    for s in nxt.get(0, []):
        r = [0, s]
        seen = {s}
        while r[-1] != 0:
            cands = nxt.get(r[-1], [])
            if not cands:
                return None
            nv = cands[0]
            if nv != 0 and nv in seen:
                return None
            seen.add(nv)
            r.append(nv)
        routes.append([V2P[u] for u in r])
    rc = sum(CST[V2P[i]][V2P[j]] for i, j in used)
    om = max(int(Rmat[V2P[i]][V2P[j]]) for i, j in used)
    return {"status": "optimal" if res.status == 0 else "time_limit", "cost": int(rc), "omega": float(om), "routes": routes}


def run_a2_profile_static(inst: dict, active_ws: list[int], wcap: int = 2, eps_max: float = 100.0,
                          max_labels: int = 3_000_000, timeout_s: float = 20.0) -> dict:
    """Run generalized C++17 A2-Profile one-pass pricing + sparse layered bitmask Pareto join."""
    lines = [
        f"{inst['n_farms']} {inst['n_ws']} 0 {inst['hor']} {inst['cap']} {inst['nveh']} "
        f"{wcap} {inst['ws_cap']} 0 1 {eps_max} {max_labels}",
        f"{len(active_ws)} " + " ".join(map(str, active_ws)),
        " ".join(map(str, inst["demands"])),
    ]
    for r in inst["CST"]:
        lines.append(" ".join(map(str, r)))
    for r in inst["TT"]:
        lines.append(" ".join(map(str, r)))
    for r in inst["static_R"]:
        lines.append(" ".join(map(str, r)))

    t0 = time.perf_counter()
    try:
        proc = subprocess.run(
            [str(PROFILE_GEN_BIN)], input="\n".join(lines) + "\n",
            text=True, capture_output=True, check=True, timeout=timeout_s,
        )
    except subprocess.TimeoutExpired:
        return {"wall_s": time.perf_counter() - t0, "complete": 0, "timeouts": 1, "front": [], "verified": True, "milps": 0}
    wall_s = time.perf_counter() - t0

    routes_dict: dict[int, list[int]] = {}
    pareto_raw = []
    complete = 1
    for ln in proc.stdout.splitlines():
        pts = ln.split()
        if pts[0] == "STATS":
            complete = int(pts[7])
        elif pts[0] == "PARETO":
            nr = int(pts[3])
            pareto_raw.append((int(pts[1]), float(pts[2]), [int(x) for x in pts[4:4 + nr]]))
        elif pts[0] == "ROUTE":
            plen = int(pts[6])
            routes_dict[int(pts[1])] = [int(x) for x in pts[7:7 + plen]]

    ws_set = set(active_ws)
    front = []
    for c, om, rids in pareto_raw:
        rpaths = [routes_dict[r] for r in rids]
        rep = validate_general_bavrp_solution(inst, rpaths, ws_set, om, mode="static")
        assert rep.feasible and rep.routing_cost == c and abs(rep.omega - om) < 1e-6, rep
        front.append((c, float(int(round(om)))))
    return {
        "wall_s": wall_s,
        "complete": complete,
        "timeouts": 0 if complete else 1,
        "front": nondominated_front(front),
        "verified": True,
        "milps": 0,
    }


def run_a0_static(inst: dict, active_ws: list[int], milp_tl: float = 1.5, total_budget: float = 16.0) -> dict:
    t0 = time.perf_counter()
    ws_set = set(active_ws)
    raw = []
    milps = 0
    timeouts = 0
    hit_budget = False
    for eps in CH4_GRID:
        if time.perf_counter() - t0 > total_budget:
            hit_budget = True
            timeouts += 1
            break
        milps += 1
        rem_tl = min(milp_tl, max(0.2, total_budget - (time.perf_counter() - t0)))
        s1 = solve_static_compact_milp_gen(inst, active_ws, eps, mode="P1", tl=rem_tl)
        if s1 is None:
            continue
        if s1["status"] != "optimal":
            timeouts += 1
        if time.perf_counter() - t0 <= total_budget:
            milps += 1
            rem_tl2 = min(milp_tl, max(0.2, total_budget - (time.perf_counter() - t0)))
            s2 = solve_static_compact_milp_gen(inst, active_ws, eps, mode="P2", cost_cap=s1["cost"], tl=rem_tl2)
            if s2 is not None and s2["status"] != "optimal":
                timeouts += 1
            sol = s2 if (s2 is not None and s2["cost"] <= s1["cost"]) else s1
        else:
            hit_budget = True
            sol = s1
        rep = validate_general_bavrp_solution(inst, sol["routes"], ws_set, eps, mode="static")
        assert rep.feasible and rep.routing_cost == sol["cost"], rep
        raw.append((sol["cost"], float(int(round(sol["omega"])))))
    wall_s = time.perf_counter() - t0
    return {
        "wall_s": wall_s,
        "complete": 1 if (timeouts == 0 and not hit_budget) else 0,
        "timeouts": timeouts,
        "front": nondominated_front(raw),
        "verified": True,
        "milps": milps,
    }


def run_a1_static(inst: dict, active_ws: list[int], milp_tl: float = 1.5, total_budget: float = 16.0) -> dict:
    t0 = time.perf_counter()
    ws_set = set(active_ws)
    raw = []
    milps = 0
    timeouts = 0
    eps_cur = 100
    hit_budget = False
    while eps_cur >= 0 and milps < 25:
        if time.perf_counter() - t0 > total_budget:
            hit_budget = True
            timeouts += 1
            break
        milps += 1
        rem_tl = min(milp_tl, max(0.2, total_budget - (time.perf_counter() - t0)))
        sol = solve_static_compact_milp_gen(inst, active_ws, eps_cur, mode="A1", theta=1e-3, tl=rem_tl)
        if sol is None:
            break
        if sol["status"] != "optimal":
            timeouts += 1
        rep = validate_general_bavrp_solution(inst, sol["routes"], ws_set, eps_cur, mode="static")
        assert rep.feasible and rep.routing_cost == sol["cost"], rep
        om_int = int(round(sol["omega"]))
        raw.append((sol["cost"], float(om_int)))
        eps_cur = om_int - 1
    wall_s = time.perf_counter() - t0
    return {
        "wall_s": wall_s,
        "complete": 1 if (timeouts == 0 and not hit_budget) else 0,
        "timeouts": timeouts,
        "front": nondominated_front(raw),
        "verified": True,
        "milps": milps,
    }


def worker_fixed_static(task: tuple[str, int, float, float]) -> dict:
    pin_single_thread_env()
    inst_path, repeats, milp_tl, track1_budget = task
    inst = json.loads(Path(inst_path).read_text(encoding="utf-8"))
    active_ws = inst["fixed_active_ws"]

    algo_runs: dict[str, list[dict]] = {"A0": [], "A1": [], "A2-Profile": []}
    orders = [
        ["A0", "A1", "A2-Profile"],
        ["A2-Profile", "A1", "A0"],
        ["A1", "A2-Profile", "A0"],
    ]
    for r in range(repeats):
        for algo in orders[r % len(orders)]:
            if algo == "A0":
                algo_runs[algo].append(run_a0_static(inst, active_ws, milp_tl=milp_tl, total_budget=track1_budget))
            elif algo == "A1":
                algo_runs[algo].append(run_a1_static(inst, active_ws, milp_tl=milp_tl, total_budget=track1_budget))
            else:
                algo_runs[algo].append(run_a2_profile_static(inst, active_ws, timeout_s=track1_budget))

    # Reference Pareto front: exact A2-Profile if complete, else non-dominated union across all validated solutions
    a2_last = algo_runs["A2-Profile"][-1]
    if a2_last["complete"] == 1 and a2_last["front"]:
        ref_front = a2_last["front"]
        # Layer-5 differential sanity check: no A0/A1 point may strictly beat complete exact A2-Profile
        for bname in ("A0", "A1"):
            for bc, bom in algo_runs[bname][-1]["front"]:
                assert any(rc <= bc and rom <= bom + 1e-6 for rc, rom in ref_front), (
                    f"{inst['instance_id']} {bname} ({bc},{bom}) beat exact A2 {ref_front}"
                )
    else:
        union_pts = [pt for a in ("A0", "A1", "A2-Profile") for pt in algo_runs[a][-1]["front"]]
        ref_front = nondominated_front(union_pts)

    rows = []
    for algo in ("A0", "A1", "A2-Profile"):
        runs = algo_runs[algo]
        med_t = float(np.median([x["wall_s"] for x in runs]))
        last = runs[-1]
        rows.append({
            "instance_id": inst["instance_id"],
            "cohort": inst["cohort"],
            "n_farms": inst["n_farms"],
            "algorithm": algo,
            "repeats": repeats,
            "median_time_s": round(med_t, 5),
            "complete": last["complete"],
            "timeouts": last["timeouts"],
            "milp_solves": last["milps"],
            "pareto_count": len(last["front"]),
            "ref_pareto_count": len(ref_front),
            "pareto_recall": round(pareto_recall(last["front"], ref_front, om_tol=0.1), 4),
            "all_verified": 1 if all(x["verified"] for x in runs) else 0,
        })
    return {
        "instance_id": inst["instance_id"],
        "cohort": inst["cohort"],
        "rows": rows,
        "ref_front": ref_front,
        "fronts": {a: algo_runs[a][-1]["front"] for a in ("A0", "A1", "A2-Profile")},
    }


# ======================================================================================
# TRACK 2: FULL 6-STATION JOINT LRP (CONTAMINATION-MEMORY, A0 vs A1 vs A2-CG-SR)
# ======================================================================================

def eval_lrp_route_gen(path: tuple[int, ...], inst: dict, sc_dict: dict) -> dict | None:
    nf = int(inst["n_farms"])
    CST, TT, DEC, QF = inst["CST"], inst["TT"], inst["DEC"], inst["demands"]
    S, GS, HIGH = sc_dict["S"], sc_dict["GS"], sc_dict["HIGH"]
    hor, cap = int(inst["hor"]), int(inst["cap"])
    rho, tm, load, dirty, om, cost, mask, nw = float(sc_dict["sc"]), 0, 0, 0, 0.0, 0, 0, 0
    wcounts: dict[int, int] = {}
    for a, b in zip(path[:-1], path[1:]):
        rho *= DEC[a][b]
        tm += TT[a][b]
        cost += CST[a][b]
        if 1 <= b <= nf:
            r = 100.0 * rho * GS[b]
            rho = S[b] + (1.0 - S[b]) * rho
            load += QF[b]
            dirty |= HIGH[b]
            mask |= (1 << (b - 1))
        elif b > nf:
            r = 0.0
            rho *= float(sc_dict["dH"])
            dirty = 0
            nw += 1
            h_idx = b - nf - 1
            wcounts[h_idx] = wcounts.get(h_idx, 0) + 1
        else:
            if dirty:
                return None
            r = 100.0 * rho
        if tm > hor or load > cap or nw > 2:
            return None
        om = max(om, r)
    return {"path": path, "mask": mask, "wcounts": wcounts, "cost": cost, "omega": om}


def call_pricer_gen(
    inst: dict, sc_dict: dict, arrays: dict,
    pi_vec: np.ndarray, mu_vec: np.ndarray, sig: float, eps: float,
    exact: bool = True, sr_masks: list[int] | None = None, sr_duals: np.ndarray | None = None,
    ws_closed: np.ndarray | None = None, maxcols: int = 800, max_labels: int = 800_000,
) -> tuple[list[tuple[float, tuple[int, ...]]], bool]:
    fn = get_pricer_fn()
    nf, nw, nn = int(inst["n_farms"]), int(inst["n_ws"]), int(inst["nn"])
    wcl = np.zeros(nn, dtype=np.int64) if ws_closed is None else ws_closed
    if not sr_masks:
        n_sr = 0
        srm = np.zeros(1, dtype=np.uint64)
        srd = np.zeros(1, dtype=np.float64)
    else:
        n_sr = len(sr_masks)
        srm = np.array(sr_masks, dtype=np.uint64)
        srd = np.array(sr_duals, dtype=np.float64)

    out_rc = np.zeros(maxcols, dtype=np.float64)
    out_paths = np.zeros(maxcols * 32, dtype=np.int64)
    n_out = np.zeros(1, dtype=np.int64)
    out_complete = np.zeros(1, dtype=np.int64)

    fn(
        nf, nw,
        arrays["DEC"], arrays["CST"], arrays["TT"], arrays["QF"],
        arrays["S"], arrays["GS"], arrays["HIGH"], wcl,
        pi_vec, mu_vec, float(sig),
        n_sr, srm, srd,
        float(eps), float(sc_dict["sc"]), float(sc_dict["dH"]),
        1 if exact else 0, int(inst["hor"]), int(inst["cap"]), 400, 2, maxcols,
        max_labels if exact else 0,
        out_rc, out_paths, n_out, out_complete,
    )
    m = int(n_out[0])
    paths_2d = out_paths.reshape(maxcols, 32)
    cols_out = [(float(out_rc[k]), tuple(int(v) for v in paths_2d[k] if v >= 0)) for k in range(m)]
    return cols_out, bool(out_complete[0] == 1)


def solve_master_lp_gen(
    P: list[dict], nf: int, nw: int, nveh: int, ws_cap: int, c_fac: float,
    sr_masks: list[int], min_stations: int = 1, y_bounds=None,
):
    nP = len(P)
    nv = nP + nw + nf
    BIG = 1e5
    c = np.array([col["cost"] for col in P] + [c_fac] * nw + [BIG] * nf, dtype=np.float64)

    eq_r, eq_c, eq_v = [], [], []
    for k, col in enumerate(P):
        m = col["mask"]
        for f in range(nf):
            if (m >> f) & 1:
                eq_r.append(f); eq_c.append(k); eq_v.append(1.0)
    for f in range(nf):
        eq_r.append(f); eq_c.append(nP + nw + f); eq_v.append(1.0)
    A_eq = coo_matrix((eq_v, (eq_r, eq_c)), shape=(nf, nv)).tocsr()

    ub_r, ub_c, ub_v, b_ub = [], [], [], []
    row_i = 0
    for h in range(nw):
        for k, col in enumerate(P):
            cnt = col["wcounts"].get(h, 0)
            if cnt > 0:
                ub_r.append(row_i); ub_c.append(k); ub_v.append(float(cnt))
        ub_r.append(row_i); ub_c.append(nP + h); ub_v.append(-float(ws_cap))
        b_ub.append(0.0); row_i += 1

    ub_r.extend([row_i] * nP); ub_c.extend(range(nP)); ub_v.extend([1.0] * nP)
    b_ub.append(float(nveh)); row_i += 1

    for k, col in enumerate(P):
        for h in col["wcounts"]:
            ub_r.extend([row_i, row_i]); ub_c.extend([k, nP + h]); ub_v.extend([1.0, -1.0])
            b_ub.append(0.0); row_i += 1

    ub_r.extend([row_i] * nw); ub_c.extend(range(nP, nP + nw)); ub_v.extend([-1.0] * nw)
    b_ub.append(-float(min_stations)); row_i += 1

    sr_row_start = row_i
    if sr_masks:
        masks_arr = np.array([col["mask"] for col in P], dtype=np.uint64)
        for tm_s in sr_masks:
            ov = masks_arr & np.uint64(tm_s)
            hits = np.flatnonzero((ov & (ov - np.uint64(1))) != 0)
            for k in hits:
                ub_r.append(row_i); ub_c.append(int(k)); ub_v.append(1.0)
            b_ub.append(1.0); row_i += 1

    A_ub = coo_matrix((ub_v, (ub_r, ub_c)), shape=(row_i, nv)).tocsr()
    yb = y_bounds if y_bounds is not None else [(0, 1)] * nw
    bounds = [(0, None)] * nP + yb + [(0, None)] * nf
    lp = linprog(c, A_ub=A_ub, b_ub=np.array(b_ub), A_eq=A_eq, b_eq=np.ones(nf),
                 bounds=bounds, method="highs", options={"threads": 1})
    return lp, sr_row_start


def solve_lrp_ip_gen(
    cols: dict, inst: dict, eps: float, c_fac: float = 500.0,
    theta: float = 1e-4, min_stations: int = 1, tl: float = 5.0,
) -> dict | None:
    """Augmented Set-Partitioning LRP IP (eliminates weakly-dominated stalling while keeping exact cost)."""
    nf, nw, nveh, ws_cap = int(inst["n_farms"]), int(inst["n_ws"]), int(inst["nveh"]), int(inst["ws_cap"])
    raw = [c for c in cols.values() if c["omega"] <= eps + 1e-9]
    if not raw:
        return None
    grp: dict[tuple, list[dict]] = {}
    for c in raw:
        grp.setdefault((c["mask"], tuple(sorted(c["wcounts"].items()))), []).append(c)
    valid = []
    for vec in grp.values():
        vec.sort(key=lambda z: (z["cost"], z["omega"]))
        min_om = 1e18
        for c in vec:
            if c["omega"] < min_om - 1e-11:
                valid.append(c)
                min_om = c["omega"]

    nC = len(valid)
    nVars = nC + nw + 1
    c_vec = np.zeros(nVars)
    integrality = np.zeros(nVars)
    lb = np.zeros(nVars)
    ub = np.zeros(nVars)

    for k, col in enumerate(valid):
        integrality[k] = 1; ub[k] = 1.0; c_vec[k] = col["cost"]
    for h in range(nw):
        integrality[nC + h] = 1; ub[nC + h] = 1.0; c_vec[nC + h] = c_fac
    ub[nC + nw] = eps
    c_vec[nC + nw] = theta

    rows, cols_i, vals, lhs, rhs = [], [], [], [], []
    r_id = 0

    def add_row(entries, lo, hi):
        nonlocal r_id
        for cl, vl in entries:
            rows.append(r_id); cols_i.append(cl); vals.append(vl)
        lhs.append(lo); rhs.append(hi); r_id += 1

    for f in range(nf):
        entries = [(k, 1.0) for k, col in enumerate(valid) if (col["mask"] >> f) & 1]
        if not entries:
            return None
        add_row(entries, 1.0, 1.0)
    for h in range(nw):
        entries = [(k, float(col["wcounts"][h])) for k, col in enumerate(valid) if h in col["wcounts"]]
        if entries:
            add_row(entries + [(nC + h, -float(ws_cap))], -np.inf, 0.0)
            for k, _ in entries:
                add_row([(k, 1.0), (nC + h, -1.0)], -np.inf, 0.0)
    add_row([(k, 1.0) for k in range(nC)], -np.inf, float(nveh))
    add_row([(nC + h, 1.0) for h in range(nw)], float(min_stations), float(nw))
    for f in range(nf):
        entries = [(k, col["omega"]) for k, col in enumerate(valid) if ((col["mask"] >> f) & 1) and col["omega"] > 0]
        if entries:
            add_row(entries + [(nC + nw, -1.0)], -np.inf, 0.0)

    mat = coo_matrix((vals, (rows, cols_i)), shape=(r_id, nVars)).tocsc()
    res = milp(
        c_vec, integrality=integrality, bounds=Bounds(lb, ub),
        constraints=LinearConstraint(mat, lhs, rhs),
        options={"time_limit": tl, "mip_rel_gap": 0.0, "threads": 1},
    )
    if res.x is None:
        return None
    chosen = [valid[k] for k in range(nC) if res.x[k] > 0.5]
    open_ws = {nf + 1 + h for h in range(nw) if res.x[nC + h] > 0.5}
    rc = sum(c["cost"] for c in chosen)
    tot = rc + c_fac * len(open_ws)
    om = max(c["omega"] for c in chosen)
    return {
        "status": "optimal" if res.status == 0 else "time_limit",
        "objective": round(tot, 1),
        "c_routing": int(rc),
        "open_ws": open_ws,
        "omega": float(om),
        "routes": [list(c["path"]) for c in chosen],
    }


def probe_single_stations_gen(
    inst: dict, sc_dict: dict, arrays: dict, cols: dict, eps: float, c_fac: float, max_labels: int
) -> tuple[float, bool]:
    nf, nw, nn, nveh, ws_cap = int(inst["n_farms"]), int(inst["n_ws"]), int(inst["nn"]), int(inst["nveh"]), int(inst["ws_cap"])
    best_1st_lb = float("inf")
    all_cert = True
    for h_open in range(nw):
        wcl = np.zeros(nn, dtype=np.int64)
        for h in range(nw):
            if h != h_open:
                wcl[nf + 1 + h] = 1
        yb = [(1, 1) if h == h_open else (0, 0) for h in range(nw)]
        for _ in range(30):
            P_sub = [c for c in cols.values() if all(hh == h_open for hh in c["wcounts"])]
            lp, _ = solve_master_lp_gen(P_sub, nf, nw, nveh, ws_cap, c_fac, [], min_stations=1, y_bounds=yb)
            pi_vec = np.zeros(nn); mu_vec = np.zeros(nn)
            for f in range(1, nf + 1):
                pi_vec[f] = lp.eqlin.marginals[f - 1]
            mu_vec[nf + 1 + h_open] = lp.ineqlin.marginals[h_open]
            sig = lp.ineqlin.marginals[nw]
            ex_c, comp = call_pricer_gen(inst, sc_dict, arrays, pi_vec, mu_vec, sig, eps,
                                         exact=True, ws_closed=wcl, maxcols=400, max_labels=max_labels)
            if not comp:
                all_cert = False
            added = 0
            for _, p in ex_c:
                if p not in cols:
                    info = eval_lrp_route_gen(p, inst, sc_dict)
                    if info is not None and info["omega"] <= eps + 1e-9:
                        cols[p] = info
                        added += 1
            if added == 0:
                if lp.fun < 1e5 - 1:
                    if comp:
                        mrc = min([rc for rc, p in ex_c if p not in cols] + [0.0]) if len(ex_c) < 400 else min([rc for rc, _ in ex_c] + [0.0])
                        best_1st_lb = min(best_1st_lb, math.ceil(lp.fun + nveh * mrc - 1e-5))
                    else:
                        best_1st_lb = min(best_1st_lb, lp.fun)
                break
    return best_1st_lb, all_cert


def solve_lrp_step_gen(
    inst: dict, sc_dict: dict, arrays: dict, all_triples: np.ndarray, eps: float, c_fac: float,
    seed_pool: dict | None, sr_masks_in: list[int], min_st_in: int,
    enable_cuts: bool, max_labels: int = 800_000, ip_tl: float = 5.0,
) -> dict:
    nf, nw, nn, nveh, ws_cap = int(inst["n_farms"]), int(inst["n_ws"]), int(inst["nn"]), int(inst["nveh"]), int(inst["ws_cap"])
    cols: dict[tuple[int, ...], dict] = {}

    def add_p(p):
        p = tuple(p)
        if p in cols:
            return False
        info = eval_lrp_route_gen(p, inst, sc_dict)
        if info is not None and info["omega"] <= eps + 1e-9:
            cols[p] = info
            return True
        return False

    for f in range(1, nf + 1):
        add_p((0, f, 0))
        for w in range(nf + 1, nn):
            add_p((0, f, w, 0))
    if seed_pool:
        for p, info in seed_pool.items():
            if info["omega"] <= eps + 1e-9:
                cols[p] = info

    sr_masks = list(sr_masks_in) if enable_cuts else []
    used_sr = set(sr_masks)

    def converge(min_st: int):
        exact_certified = True
        for _ in range(40):
            P = list(cols.values())
            lp, sr_start = solve_master_lp_gen(P, nf, nw, nveh, ws_cap, c_fac, sr_masks, min_stations=min_st)
            pi_vec = np.zeros(nn); mu_vec = np.zeros(nn)
            for f in range(1, nf + 1):
                pi_vec[f] = lp.eqlin.marginals[f - 1]
            du = lp.ineqlin.marginals
            for h in range(nw):
                mu_vec[nf + 1 + h] = du[h]
            sig = du[nw]
            sr_duals = du[sr_start:sr_start + len(sr_masks)] if sr_masks else None

            heur_c, _ = call_pricer_gen(inst, sc_dict, arrays, pi_vec, mu_vec, sig, eps,
                                        exact=False, sr_masks=sr_masks, sr_duals=sr_duals, maxcols=250)
            if sum(1 for _, p in heur_c if add_p(p)) == 0:
                ex_c, comp = call_pricer_gen(inst, sc_dict, arrays, pi_vec, mu_vec, sig, eps,
                                             exact=True, sr_masks=sr_masks, sr_duals=sr_duals,
                                             maxcols=1000, max_labels=max_labels)
                added_ex = sum(1 for _, p in ex_c if add_p(p))
                if not comp:
                    exact_certified = False
                if added_ex == 0 or not comp:
                    if comp and len(ex_c) < 1000:
                        return lp, P, float(lp.fun), True
                    mrc = min([rc for rc, _ in ex_c] + [0.0])
                    return lp, P, float(lp.fun + nveh * mrc), comp
        return lp, P, float(lp.fun), exact_certified

    lp0, P, base_lb, cert0 = converge(min_st=min_st_in)
    if lp0.fun >= 1e5 - 1:
        return {"feasible": False, "cols": cols, "sr_masks": sr_masks, "min_st": min_st_in}

    sol = solve_lrp_ip_gen(cols, inst, eps, c_fac=c_fac, theta=1e-4, min_stations=min_st_in, tl=ip_tl)
    if sol is None:
        return {"feasible": False, "cols": cols, "sr_masks": sr_masks, "min_st": min_st_in}

    if not enable_cuts or (cert0 and math.ceil(base_lb - 1e-5) >= int(sol["objective"])):
        return {
            "feasible": True, "sol": sol, "cols": cols,
            "base_lb": base_lb, "final_lb": base_lb, "certified": cert0,
            "sr_masks": sr_masks, "min_st": min_st_in, "disj_triggered": 0,
        }

    # On-demand 1-Station Disjunctive Cut + 3-Farm Subset-Row Cuts
    lp_cur, lb_cur, cert_cur = lp0, base_lb, cert0
    min_st_active = min_st_in
    min_st_valid = min_st_in
    lb_1st = None
    cert_1st = True
    disj_triggered = 0

    y_sum = float(np.sum(lp_cur.x[len(P):len(P) + nw]))
    if min_st_in == 1 and y_sum < 1.999 and y_sum > 1.001:
        disj_triggered = 1
        lb_1st, cert_1st = probe_single_stations_gen(inst, sc_dict, arrays, cols, eps, c_fac, max_labels=max_labels // 2)
        lp_ge2, P, lb_ge2, cert_ge2 = converge(min_st=2)
        if lb_1st == float("inf") and cert_1st:
            min_st_active = 2
            min_st_valid = 2
            lp_cur, lb_cur, cert_cur = lp_ge2, lb_ge2, cert_ge2
        elif lb_ge2 < float(lb_1st):
            min_st_active = 2
            lp_cur, lb_cur, cert_cur = lp_ge2, lb_ge2, (cert_ge2 and cert_1st)

    max_active_sr = 18
    if len(sr_masks) < max_active_sr:
        gap_now = 100.0 * (sol["objective"] - math.ceil(lb_cur - 1e-5)) / max(1.0, sol["objective"])
        if (not cert_cur) or gap_now > 0.25:
            nP = len(P)
            x_sol = lp_cur.x[:nP]
            pos = np.flatnonzero(x_sol > 1e-7)
            if len(pos) > 0:
                masks_pos = np.array([P[k]["mask"] for k in pos], dtype=np.uint64)
                ov = all_triples[:, None] & masks_pos
                mult = ((ov & (ov - np.uint64(1))) != 0).astype(np.float64)
                viol = mult @ x_sol[pos] - 1.0
                room = min(6, max_active_sr - len(sr_masks))
                cand_idx = [int(i) for i in np.argsort(-viol) if viol[i] > 1e-4 and int(all_triples[i]) not in used_sr][:room]
                if cand_idx:
                    for i in cand_idx:
                        tm_val = int(all_triples[i])
                        used_sr.add(tm_val)
                        sr_masks.append(tm_val)
                    lp_cur, P, lb_cur, cert_cur = converge(min_st=min_st_active)

    if lb_1st is not None and lb_1st != float("inf") and min_st_active == 2:
        final_lb = max(base_lb, min(float(lb_1st), lb_cur))
        cert_final = cert_cur and cert_1st
    else:
        final_lb = lb_cur
        cert_final = cert_cur

    sol2 = solve_lrp_ip_gen(cols, inst, eps, c_fac=c_fac, theta=1e-4, min_stations=min_st_valid, tl=ip_tl)
    if sol2 is None or sol2["objective"] > sol["objective"]:
        sol2 = sol

    return {
        "feasible": True, "sol": sol2, "cols": cols,
        "base_lb": base_lb, "final_lb": final_lb, "certified": cert_final,
        "sr_masks": sr_masks, "min_st": min_st_valid, "disj_triggered": disj_triggered,
    }


def worker_lrp_memory(task: tuple[str, int, float, float]) -> dict:
    pin_single_thread_env()
    inst_path, repeats, lrp_budget, c_fac = task
    inst = json.loads(Path(inst_path).read_text(encoding="utf-8"))
    sc_name = "laya"
    sc_dict = inst["scenarios"][sc_name]
    nf = int(inst["n_farms"])
    arrays = {
        "DEC": np.array(inst["DEC"], dtype=np.float64).ravel(),
        "CST": np.array(inst["CST"], dtype=np.int64).ravel(),
        "TT": np.array(inst["TT"], dtype=np.int64).ravel(),
        "QF": np.array(inst["demands"], dtype=np.int64),
        "S": np.array(sc_dict["S"], dtype=np.float64),
        "GS": np.array(sc_dict["GS"], dtype=np.float64),
        "HIGH": np.array(sc_dict["HIGH"], dtype=np.int64),
    }
    all_triples = np.array([(1 << a) | (1 << b) | (1 << c) for a, b, c in combinations(range(nf), 3)], dtype=np.uint64)
    max_labels = 600_000 if nf <= 12 else (400_000 if nf <= 16 else 150_000)

    def run_a0() -> dict:
        t0 = time.perf_counter()
        raw = []
        base_gaps, fin_gaps = [], []
        zero_ok, steps, timeouts = 0, 0, 0
        hit_budget = False
        for eps in LRP_GRID:
            if time.perf_counter() - t0 > lrp_budget:
                hit_budget = True; timeouts += 1; break
            steps += 1
            r = solve_lrp_step_gen(inst, sc_dict, arrays, all_triples, eps, c_fac,
                                   seed_pool=None, sr_masks_in=[], min_st_in=1, enable_cuts=False, max_labels=max_labels)
            if not r["feasible"]:
                continue
            s = r["sol"]
            if s["status"] != "optimal":
                timeouts += 1
            rep = validate_general_bavrp_solution(
                inst, s["routes"], s["open_ws"], eps, mode="memory", c_fac=c_fac,
                scenario=sc_name, max_washes_per_route=2,
            )
            assert rep.feasible and abs(rep.total_cost - s["objective"]) < 1e-5, rep
            raw.append((int(round(s["objective"])), round(s["omega"], 3)))
            if r["certified"]:
                lb_i = math.ceil(r["base_lb"] - 1e-5)
                gap = max(0.0, 100.0 * (s["objective"] - lb_i) / s["objective"])
                base_gaps.append(gap); fin_gaps.append(gap)
                if lb_i >= int(round(s["objective"])):
                    zero_ok += 1
        return {
            "wall_s": time.perf_counter() - t0, "front": nondominated_front(raw, om_tol=0.05),
            "steps": steps, "timeouts": timeouts, "complete": 1 if (timeouts == 0 and not hit_budget) else 0,
            "base_gaps": base_gaps, "fin_gaps": fin_gaps, "zero_ok": zero_ok, "cert_steps": len(base_gaps),
            "sr_total": 0, "disj_total": 0, "verified": True,
        }

    def run_a1() -> dict:
        t0 = time.perf_counter()
        raw = []
        base_gaps, fin_gaps = [], []
        zero_ok, steps, timeouts = 0, 0, 0
        eps_cur = 120.0
        hit_budget = False
        while eps_cur >= 10.0 and steps < 18:
            if time.perf_counter() - t0 > lrp_budget:
                hit_budget = True; timeouts += 1; break
            steps += 1
            r = solve_lrp_step_gen(inst, sc_dict, arrays, all_triples, eps_cur, c_fac,
                                   seed_pool=None, sr_masks_in=[], min_st_in=1, enable_cuts=False, max_labels=max_labels)
            if not r["feasible"]:
                break
            s = r["sol"]
            if s["status"] != "optimal":
                timeouts += 1
            rep = validate_general_bavrp_solution(
                inst, s["routes"], s["open_ws"], eps_cur, mode="memory", c_fac=c_fac,
                scenario=sc_name, max_washes_per_route=2,
            )
            assert rep.feasible and abs(rep.total_cost - s["objective"]) < 1e-5, rep
            raw.append((int(round(s["objective"])), round(s["omega"], 3)))
            if r["certified"]:
                lb_i = math.ceil(r["base_lb"] - 1e-5)
                gap = max(0.0, 100.0 * (s["objective"] - lb_i) / s["objective"])
                base_gaps.append(gap); fin_gaps.append(gap)
                if lb_i >= int(round(s["objective"])):
                    zero_ok += 1
            eps_cur = s["omega"] - 0.1
        return {
            "wall_s": time.perf_counter() - t0, "front": nondominated_front(raw, om_tol=0.05),
            "steps": steps, "timeouts": timeouts, "complete": 1 if (timeouts == 0 and not hit_budget) else 0,
            "base_gaps": base_gaps, "fin_gaps": fin_gaps, "zero_ok": zero_ok, "cert_steps": len(base_gaps),
            "sr_total": 0, "disj_total": 0, "verified": True,
        }

    def run_a2() -> dict:
        t0 = time.perf_counter()
        pool: dict[tuple[int, ...], dict] = {}
        sr_inherited: list[int] = []
        min_st_inherited = 1
        raw = []
        base_gaps, fin_gaps = [], []
        zero_ok, steps, timeouts, disj_total = 0, 0, 0, 0
        eps_cur = 120.0
        hit_budget = False
        while eps_cur >= 10.0 and steps < 18:
            if time.perf_counter() - t0 > lrp_budget:
                hit_budget = True; timeouts += 1; break
            steps += 1
            r = solve_lrp_step_gen(inst, sc_dict, arrays, all_triples, eps_cur, c_fac,
                                   seed_pool=pool, sr_masks_in=sr_inherited, min_st_in=min_st_inherited,
                                   enable_cuts=True, max_labels=max_labels)
            pool.update(r["cols"])
            if not r["feasible"]:
                break
            sr_inherited = r["sr_masks"]
            min_st_inherited = max(min_st_inherited, r["min_st"])
            disj_total += r["disj_triggered"]
            s = r["sol"]
            if s["status"] != "optimal":
                timeouts += 1
            rep = validate_general_bavrp_solution(
                inst, s["routes"], s["open_ws"], eps_cur, mode="memory", c_fac=c_fac,
                scenario=sc_name, max_washes_per_route=2,
            )
            assert rep.feasible and abs(rep.total_cost - s["objective"]) < 1e-5, rep
            raw.append((int(round(s["objective"])), round(s["omega"], 3)))
            if r["certified"]:
                lb_b = math.ceil(r["base_lb"] - 1e-5)
                lb_f = math.ceil(r["final_lb"] - 1e-5)
                base_gaps.append(max(0.0, 100.0 * (s["objective"] - lb_b) / s["objective"]))
                fin_gaps.append(max(0.0, 100.0 * (s["objective"] - lb_f) / s["objective"]))
                if lb_f >= int(round(s["objective"])):
                    zero_ok += 1
            eps_cur = s["omega"] - 0.1
        return {
            "wall_s": time.perf_counter() - t0, "front": nondominated_front(raw, om_tol=0.05),
            "steps": steps, "timeouts": timeouts, "complete": 1 if (timeouts == 0 and not hit_budget) else 0,
            "base_gaps": base_gaps, "fin_gaps": fin_gaps, "zero_ok": zero_ok, "cert_steps": len(fin_gaps),
            "sr_total": len(sr_inherited), "disj_total": disj_total, "verified": True,
        }

    algo_runs: dict[str, list[dict]] = {"A0": [], "A1": [], "A2-CG-SR": []}
    orders = [["A0", "A1", "A2-CG-SR"], ["A2-CG-SR", "A1", "A0"], ["A1", "A2-CG-SR", "A0"]]
    for rep_i in range(repeats):
        for algo in orders[rep_i % len(orders)]:
            if algo == "A0":
                algo_runs[algo].append(run_a0())
            elif algo == "A1":
                algo_runs[algo].append(run_a1())
            else:
                algo_runs[algo].append(run_a2())

    union_pts = [pt for a in ("A0", "A1", "A2-CG-SR") for pt in algo_runs[a][-1]["front"]]
    ref_front = nondominated_front(union_pts, om_tol=0.05)

    rows = []
    for algo in ("A0", "A1", "A2-CG-SR"):
        runs = algo_runs[algo]
        med_t = float(np.median([x["wall_s"] for x in runs]))
        last = runs[-1]
        b_gap = round(float(np.mean(last["base_gaps"])), 3) if last["base_gaps"] else ""
        f_gap = round(float(np.mean(last["fin_gaps"])), 3) if last["fin_gaps"] else ""
        z_rate = round(last["zero_ok"] / last["cert_steps"], 4) if last["cert_steps"] > 0 else ""
        rows.append({
            "instance_id": inst["instance_id"],
            "cohort": inst["cohort"],
            "n_farms": inst["n_farms"],
            "algorithm": algo,
            "repeats": repeats,
            "median_time_s": round(med_t, 5),
            "complete": last["complete"],
            "timeouts": last["timeouts"],
            "steps": last["steps"],
            "pareto_count": len(last["front"]),
            "ref_pareto_count": len(ref_front),
            "pareto_recall": round(pareto_recall(last["front"], ref_front, om_tol=0.15), 4),
            "mean_base_gap_pct": b_gap,
            "mean_final_gap_pct": f_gap,
            "zero_gap_rate": z_rate,
            "cert_steps": last["cert_steps"],
            "sr_cuts_used": last["sr_total"],
            "disj_triggered": last["disj_total"],
            "all_verified": 1 if all(x["verified"] for x in runs) else 0,
        })
    return {
        "instance_id": inst["instance_id"],
        "cohort": inst["cohort"],
        "rows": rows,
        "ref_front": ref_front,
        "fronts": {a: algo_runs[a][-1]["front"] for a in ("A0", "A1", "A2-CG-SR")},
    }


def merge_csv_rows(csv_path: Path, new_rows: list[dict], manifest_order: list[str], algo_order: list[str], merge: bool) -> list[dict]:
    """Upsert rows by (instance_id, algorithm) and sort in canonical manifest order."""
    by_key: dict[tuple[str, str], dict] = {}
    if merge and csv_path.exists():
        with csv_path.open("r", encoding="utf-8") as fh:
            for r in csv.DictReader(fh):
                by_key[(r["instance_id"], r["algorithm"])] = r
    for r in new_rows:
        by_key[(r["instance_id"], r["algorithm"])] = r
    inst_rank = {iid: idx for idx, iid in enumerate(manifest_order)}
    algo_rank = {a: idx for idx, a in enumerate(algo_order)}
    ordered = sorted(
        by_key.values(),
        key=lambda r: (inst_rank.get(r["instance_id"], 9999), algo_rank.get(r["algorithm"], 99)),
    )
    with csv_path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(new_rows[0].keys()))
        w.writeheader()
        w.writerows(ordered)
    return ordered


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workers", type=int, default=None,
                        help="Parallel worker processes (default: auto / BAVRP_WORKERS; 1 = strict single-core)")
    parser.add_argument("--cohorts", nargs="+", default=["n12", "n16", "n20"], choices=["n12", "n16", "n20"])
    parser.add_argument("--tracks", nargs="+", default=["fixed"], choices=["fixed", "lrp"])
    parser.add_argument("--repeats", type=int, default=1, help="Alternating-order repeats per instance")
    parser.add_argument("--milp-tl", type=float, default=1.5, help="Per-MILP time limit (s) for Track 1 A0/A1")
    parser.add_argument("--profile-tl", type=float, default=16.0, help="Shared per-instance budget (s) for Track 1 A0/A1/A2-Profile")
    parser.add_argument("--lrp-budget", type=float, default=20.0, help="Shared per-instance budget (s) for Track 2 adaptive sweep")
    parser.add_argument("--merge", action="store_true", help="Merge new cohort rows into existing CSV/JSON files")
    args = parser.parse_args()

    ensure_native_binaries()
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    manifest = json.loads((SUITE_DIR / "manifest.json").read_text(encoding="utf-8"))
    manifest_order = [e["instance_id"] for e in manifest["instances"]]
    inst_paths = [
        str(SUITE_DIR / e["file"]) for e in manifest["instances"] if e["cohort"] in args.cohorts
    ]
    workers = pool_workers(args.workers)
    print(f"=== Multi-Size BA-VRP Scaling Benchmark | Instances={len(inst_paths)} ({','.join(args.cohorts)}) | Workers={workers} | Repeats={args.repeats} ===", flush=True)

    front_path = RESULTS_DIR / "scaling_frontiers.json"
    frontiers_archive: dict[str, dict] = json.loads(front_path.read_text(encoding="utf-8")) if front_path.exists() else {}

    if "fixed" in args.tracks:
        print("\n--- TRACK 1: Fixed-Station Static Arc-Risk (A0 vs A1 [Wang 2023] vs A2-Profile) ---", flush=True)
        t0 = time.perf_counter()
        tasks = [(p, args.repeats, args.milp_tl, args.profile_tl) for p in inst_paths]

        def prog1(done, tot, _item, res):
            r_map = {r["algorithm"]: r for r in res["rows"]}
            print(
                f"  [{done:2d}/{tot}] {res['instance_id']:<13} | "
                f"A0: {r_map['A0']['median_time_s']:5.2f}s ({r_map['A0']['pareto_count']:2d}/{r_map['A0']['ref_pareto_count']:2d}) | "
                f"A1: {r_map['A1']['median_time_s']:5.2f}s ({r_map['A1']['pareto_count']:2d}/{r_map['A1']['ref_pareto_count']:2d}) | "
                f"A2: {r_map['A2-Profile']['median_time_s']:5.2f}s ({r_map['A2-Profile']['pareto_count']:2d}/{r_map['A2-Profile']['ref_pareto_count']:2d}, ok={r_map['A2-Profile']['complete']})",
                flush=True,
            )

        out1 = run_parallel_ordered(worker_fixed_static, tasks, workers=workers, progress_cb=prog1)
        flat1 = [row for item in out1 for row in item["rows"]]
        csv1 = RESULTS_DIR / "scaling_fixed_runs.csv"
        merge_csv_rows(csv1, flat1, manifest_order, ["A0", "A1", "A2-Profile"], merge=args.merge)
        f1 = frontiers_archive.get("fixed_static", {}) if args.merge else {}
        for item in out1:
            f1[item["instance_id"]] = item["fronts"]
        frontiers_archive["fixed_static"] = f1
        print(f"Track 1 completed in {time.perf_counter() - t0:.2f} s -> {csv1}", flush=True)

    if "lrp" in args.tracks:
        print("\n--- TRACK 2: Full 6-Station Joint LRP Contamination-Memory (A0 vs A1 vs A2-CG-SR) ---", flush=True)
        t0 = time.perf_counter()
        tasks = [(p, args.repeats, args.lrp_budget, 500.0) for p in inst_paths]

        def prog2(done, tot, _item, res):
            r_map = {r["algorithm"]: r for r in res["rows"]}
            a2 = r_map["A2-CG-SR"]
            print(
                f"  [{done:2d}/{tot}] {res['instance_id']:<13} | "
                f"A0: {r_map['A0']['median_time_s']:5.2f}s ({r_map['A0']['pareto_count']:2d}p) | "
                f"A1: {r_map['A1']['median_time_s']:5.2f}s ({r_map['A1']['pareto_count']:2d}p) | "
                f"A2-CG-SR: {a2['median_time_s']:5.2f}s ({a2['pareto_count']:2d}p, gap {a2['mean_base_gap_pct']}->{a2['mean_final_gap_pct']}%, SR={a2['sr_cuts_used']})",
                flush=True,
            )

        out2 = run_parallel_ordered(worker_lrp_memory, tasks, workers=workers, progress_cb=prog2)
        flat2 = [row for item in out2 for row in item["rows"]]
        csv2 = RESULTS_DIR / "scaling_lrp_runs.csv"
        merge_csv_rows(csv2, flat2, manifest_order, ["A0", "A1", "A2-CG-SR"], merge=args.merge)
        f2 = frontiers_archive.get("lrp_memory", {}) if args.merge else {}
        for item in out2:
            f2[item["instance_id"]] = item["fronts"]
        frontiers_archive["lrp_memory"] = f2
        print(f"Track 2 completed in {time.perf_counter() - t0:.2f} s -> {csv2}", flush=True)

    front_path.write_text(json.dumps(frontiers_archive, indent=2), encoding="utf-8")
    print(f"Saved validated Pareto frontiers archive -> {front_path}", flush=True)


if __name__ == "__main__":
    main()
