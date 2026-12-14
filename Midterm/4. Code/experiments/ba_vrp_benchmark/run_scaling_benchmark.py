#!/usr/bin/env python3
"""Multicore Multi-Size BA-VRP Benchmark Suite (n = 12, 16, 20).

Modeled on the parallel ProcessPoolExecutor architecture of vkas0812-sys/vrp-capacity-allocation-profiles PR #3:
  - Supports --workers N / BAVRP_WORKERS (default: auto CPU cores; set 1 for strict single-core timing).
  - Pins BLAS/OpenMP/HiGHS to 1 thread per worker to eliminate thread oversubscription.
  - Preserves 100% deterministic row ordering regardless of worker completion order.
  - Validates EVERY returned Pareto solution with independent_validator.validate_general_bavrp_solution.

Tracks:
  1. fixed_static : Fixed Active Wash Stations, Static Arc-Risk (n=12, 16, 20; 30 instances)
                    (A0 7-Grid vs A1 Wang 2023 vs Exact One-Pass A2-Profile)
  2. fixed_memory : Fixed Active Wash Stations, Continuous Contamination-Memory 'laya' (n=12, 16; 20 instances)
                    (A0 7-Grid CG+MILP vs A1 Wang 2023 Adaptive CG+MILP vs Exact One-Pass A2-Profile)
"""
from __future__ import annotations

import argparse
import csv
import ctypes
import json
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
# TRACK 1B: FIXED-STATION CONTAMINATION-MEMORY (A0 vs A1 [Wang 2023] vs Exact A2-Profile)
# ======================================================================================

def eval_mem_route_gen(path: tuple[int, ...], inst: dict, sc_dict: dict, ws_idx: dict[int, int]) -> dict | None:
    nf = int(inst["n_farms"])
    n_act = len(ws_idx)
    ws_cap = int(inst["ws_cap"])
    CST, TT, DEC, QF = inst["CST"], inst["TT"], inst["DEC"], inst["demands"]
    S, GS, HIGH = sc_dict["S"], sc_dict["GS"], sc_dict["HIGH"]
    hor, cap = int(inst["hor"]), int(inst["cap"])
    rho, tm, load, dirty, om, cost, mask, nw = float(sc_dict["sc"]), 0, 0, 0, 0.0, 0, 0, 0
    wuse = [0] * n_act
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
            if b not in ws_idx:
                return None
            r = 0.0
            rho *= float(sc_dict["dH"])
            dirty = 0
            nw += 1
            wuse[ws_idx[b]] += 1
            if wuse[ws_idx[b]] > ws_cap:
                return None
        else:
            if dirty:
                return None
            r = 100.0 * rho
        if tm > hor or load > cap or nw > 2:
            return None
        om = max(om, r)
    return {"path": path, "mask": mask, "wuse": wuse, "cost": cost, "omega": om}


def call_pricer_gen(
    inst: dict, sc_dict: dict, arrays: dict,
    pi_vec: np.ndarray, mu_vec: np.ndarray, sig: float, eps: float,
    ws_closed: np.ndarray, exact: bool = True, maxcols: int = 800, max_labels: int = 800_000,
) -> tuple[list[tuple[float, tuple[int, ...]]], bool]:
    fn = get_pricer_fn()
    nf, nw = int(inst["n_farms"]), int(inst["n_ws"])
    srm = np.zeros(1, dtype=np.uint64)
    srd = np.zeros(1, dtype=np.float64)

    out_rc = np.zeros(maxcols, dtype=np.float64)
    out_paths = np.zeros(maxcols * 32, dtype=np.int64)
    n_out = np.zeros(1, dtype=np.int64)
    out_complete = np.zeros(1, dtype=np.int64)

    fn(
        nf, nw,
        arrays["DEC"], arrays["CST"], arrays["TT"], arrays["QF"],
        arrays["S"], arrays["GS"], arrays["HIGH"], ws_closed,
        pi_vec, mu_vec, float(sig),
        0, srm, srd,
        float(eps), float(sc_dict["sc"]), float(sc_dict["dH"]),
        1 if exact else 0, int(inst["hor"]), int(inst["cap"]), 400, 2, maxcols,
        max_labels if exact else 0,
        out_rc, out_paths, n_out, out_complete,
    )
    m = int(n_out[0])
    paths_2d = out_paths.reshape(maxcols, 32)
    cols_out = [(float(out_rc[k]), tuple(int(v) for v in paths_2d[k] if v >= 0)) for k in range(m)]
    return cols_out, bool(out_complete[0] == 1)


def cg_fixed_memory_gen(
    inst: dict, sc_dict: dict, arrays: dict, active_ws: list[int], eps: float,
    seed_pool: dict | None = None, max_labels: int = 600_000, deadline: float | None = None,
) -> tuple[bool, float, dict]:
    nf, nw, nn = int(inst["n_farms"]), int(inst["n_ws"]), int(inst["nn"])
    nveh, ws_cap = int(inst["nveh"]), int(inst["ws_cap"])
    n_act = len(active_ws)
    ws_idx = {h: i for i, h in enumerate(active_ws)}
    wcl = np.ones(nn, dtype=np.int64)
    for h in active_ws:
        wcl[h] = 0

    cols: dict[tuple[int, ...], dict] = {}

    def add_p(p) -> bool:
        p = tuple(p)
        if p in cols:
            return False
        info = eval_mem_route_gen(p, inst, sc_dict, ws_idx)
        if info is not None and info["omega"] <= eps + 1e-9:
            cols[p] = info
            return True
        return False

    for f in range(1, nf + 1):
        add_p((0, f, 0))
        for h in active_ws:
            add_p((0, f, h, 0))
    if seed_pool:
        for p, info in seed_pool.items():
            if info["omega"] <= eps + 1e-9:
                cols[p] = info

    BIG = 1e5
    lp_fun = BIG * nf
    for _ in range(40):
        if deadline is not None and time.perf_counter() > deadline:
            break
        P = list(cols.values())
        nP = len(P)
        nv = nP + nf
        c = np.array([col["cost"] for col in P] + [BIG] * nf, dtype=np.float64)

        eq_r, eq_c, eq_v = [], [], []
        for k, col in enumerate(P):
            m = col["mask"]
            for f in range(nf):
                if (m >> f) & 1:
                    eq_r.append(f); eq_c.append(k); eq_v.append(1.0)
        for f in range(nf):
            eq_r.append(f); eq_c.append(nP + f); eq_v.append(1.0)
        A_eq = coo_matrix((eq_v, (eq_r, eq_c)), shape=(nf, nv)).tocsr()

        ub_r, ub_c, ub_v = [], [], []
        for s_i in range(n_act):
            for k, col in enumerate(P):
                if col["wuse"][s_i] > 0:
                    ub_r.append(s_i); ub_c.append(k); ub_v.append(float(col["wuse"][s_i]))
        ub_r.extend([n_act] * nP); ub_c.extend(range(nP)); ub_v.extend([1.0] * nP)
        A_ub = coo_matrix((ub_v, (ub_r, ub_c)), shape=(n_act + 1, nv)).tocsr()
        b_ub = np.array([float(ws_cap)] * n_act + [float(nveh)], dtype=np.float64)

        lp = linprog(c, A_ub=A_ub, b_ub=b_ub, A_eq=A_eq, b_eq=np.ones(nf),
                     bounds=(0, None), method="highs", options={"threads": 1})
        lp_fun = float(lp.fun)
        pi_vec = np.zeros(nn, dtype=np.float64)
        mu_vec = np.zeros(nn, dtype=np.float64)
        for f in range(1, nf + 1):
            pi_vec[f] = lp.eqlin.marginals[f - 1]
        for s_i, h in enumerate(active_ws):
            mu_vec[h] = lp.ineqlin.marginals[s_i]
        sig = float(lp.ineqlin.marginals[n_act])

        heur_c, _ = call_pricer_gen(inst, sc_dict, arrays, pi_vec, mu_vec, sig, eps,
                                    wcl, exact=False, maxcols=200)
        if sum(1 for _, p in heur_c if add_p(p)) == 0:
            ex_c, comp = call_pricer_gen(inst, sc_dict, arrays, pi_vec, mu_vec, sig, eps,
                                         wcl, exact=True, maxcols=800, max_labels=max_labels)
            if sum(1 for _, p in ex_c if add_p(p)) == 0 or not comp:
                break
    return lp_fun < BIG - 1.0, lp_fun, cols


def solve_fixed_sp_milp_gen(
    cols_list: list[dict], active_ws: list[int], inst: dict, eps: float,
    mode: str = "A1", cost_cap: int | None = None, theta: float = 1e-4, tl: float = 2.0,
) -> dict | None:
    nf = int(inst["n_farms"])
    nveh = int(inst["nveh"])
    ws_cap = int(inst["ws_cap"])
    n_act = len(active_ws)
    raw = [c for c in cols_list if c["omega"] <= eps + 1e-9]
    if not raw:
        return None
    grp: dict[tuple, list[dict]] = {}
    for c in raw:
        grp.setdefault((c["mask"], tuple(c["wuse"])), []).append(c)
    valid = []
    for vec in grp.values():
        vec.sort(key=lambda z: (z["cost"], z["omega"]))
        if mode == "P1":
            valid.append(vec[0])
        else:
            min_om = 1e18
            for c in vec:
                if c["omega"] < min_om - 1e-11:
                    valid.append(c)
                    min_om = c["omega"]

    nC = len(valid)
    need_om = mode in ("A1", "P2")
    nVars = nC + (1 if need_om else 0)
    c_vec = np.zeros(nVars)
    integrality = np.zeros(nVars)
    lb = np.zeros(nVars)
    ub = np.zeros(nVars)
    for k, col in enumerate(valid):
        integrality[k] = 1; ub[k] = 1.0
        if mode in ("P1", "A1"):
            c_vec[k] = col["cost"]
    if need_om:
        ub[nC] = eps
        c_vec[nC] = 1.0 if mode == "P2" else theta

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
    for s_i in range(n_act):
        entries = [(k, float(col["wuse"][s_i])) for k, col in enumerate(valid) if col["wuse"][s_i] > 0]
        if entries:
            add_row(entries, -np.inf, float(ws_cap))
    add_row([(k, 1.0) for k in range(nC)], -np.inf, float(nveh))
    if need_om:
        for f in range(nf):
            entries = [(k, col["omega"]) for k, col in enumerate(valid) if ((col["mask"] >> f) & 1) and col["omega"] > 0]
            if entries:
                add_row(entries + [(nC, -1.0)], -np.inf, 0.0)
    if mode == "P2" and cost_cap is not None:
        add_row([(k, float(col["cost"])) for k in range(nC)], -np.inf, float(cost_cap) + 1e-6)

    mat = coo_matrix((vals, (rows, cols_i)), shape=(r_id, nVars)).tocsc()
    res = milp(
        c_vec, integrality=integrality, bounds=Bounds(lb, ub),
        constraints=LinearConstraint(mat, lhs, rhs),
        options={"time_limit": tl, "mip_rel_gap": 0.0, "threads": 1},
    )
    if res.x is None:
        return None
    chosen = [valid[k] for k in range(nC) if res.x[k] > 0.5]
    return {
        "status": "optimal" if res.status == 0 else "time_limit",
        "cost": int(sum(c["cost"] for c in chosen)),
        "omega": float(max(c["omega"] for c in chosen)),
        "routes": [list(c["path"]) for c in chosen],
    }


def run_a2_profile_memory(
    inst: dict, active_ws: list[int], scen: str = "laya", wcap: int = 2,
    eps_max: float = 120.0, max_labels: int = 5_000_000, timeout_s: float = 16.0,
) -> dict:
    """Run generalized one-pass C++17 A2-Profile (mode=1: Contamination-Memory, 0 MILPs)."""
    sc = inst["scenarios"][scen]
    lines = [
        f"{inst['n_farms']} {inst['n_ws']} 1 {inst['hor']} {inst['cap']} {inst['nveh']} "
        f"{wcap} {inst['ws_cap']} 0 1 {eps_max} {max_labels}",
        f"{len(active_ws)} " + " ".join(map(str, active_ws)),
        " ".join(map(str, inst["demands"])),
    ]
    for r in inst["CST"]:
        lines.append(" ".join(map(str, r)))
    for r in inst["TT"]:
        lines.append(" ".join(map(str, r)))
    for r in inst["DEC"]:
        lines.append(" ".join(f"{x:.10f}" for x in r))
    lines.append(" ".join(map(str, sc["S"])))
    lines.append(" ".join(map(str, sc["GS"])))
    lines.append(" ".join(map(str, sc["HIGH"])))
    lines.append(f"{sc['sc']} {sc['dH']}")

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
        rep = validate_general_bavrp_solution(
            inst, rpaths, ws_set, om + 1e-6, mode="memory", scenario=scen, max_washes_per_route=wcap,
        )
        assert rep.feasible and rep.routing_cost == c and abs(rep.omega - om) < 1e-4, rep
        front.append((c, round(om, 4)))
    return {
        "wall_s": wall_s,
        "complete": complete,
        "timeouts": 0 if complete else 1,
        "front": nondominated_front(front, om_tol=1e-4),
        "verified": True,
        "milps": 0,
    }


def run_a0_memory(
    inst: dict, sc_dict: dict, arrays: dict, active_ws: list[int], scen: str = "laya",
    milp_tl: float = 2.0, total_budget: float = 16.0,
) -> dict:
    t0 = time.perf_counter()
    deadline = t0 + total_budget
    ws_set = set(active_ws)
    nf = int(inst["n_farms"])
    max_labels = 600_000 if nf <= 12 else 400_000
    raw = []
    milps = 0
    timeouts = 0
    hit_budget = False
    for eps in CH4_GRID:
        if time.perf_counter() > deadline:
            hit_budget = True; timeouts += 1; break
        ok_lp, _, cols = cg_fixed_memory_gen(
            inst, sc_dict, arrays, active_ws, float(eps),
            seed_pool=None, max_labels=max_labels, deadline=deadline,
        )
        if time.perf_counter() > deadline:
            hit_budget = True; timeouts += 1; break
        if not ok_lp:
            continue
        c_list = list(cols.values())
        milps += 1
        rem_tl = min(milp_tl, max(0.2, deadline - time.perf_counter()))
        s1 = solve_fixed_sp_milp_gen(c_list, active_ws, inst, float(eps), mode="P1", tl=rem_tl)
        if s1 is None:
            continue
        if s1["status"] != "optimal":
            timeouts += 1
        if time.perf_counter() <= deadline:
            milps += 1
            rem_tl2 = min(milp_tl, max(0.2, deadline - time.perf_counter()))
            s2 = solve_fixed_sp_milp_gen(c_list, active_ws, inst, float(eps), mode="P2", cost_cap=s1["cost"], tl=rem_tl2)
            if s2 is not None and s2["status"] != "optimal":
                timeouts += 1
            sol = s2 if (s2 is not None and s2["cost"] <= s1["cost"]) else s1
        else:
            hit_budget = True
            sol = s1
        rep = validate_general_bavrp_solution(
            inst, sol["routes"], ws_set, float(eps), mode="memory", scenario=scen, max_washes_per_route=2,
        )
        assert rep.feasible and rep.routing_cost == sol["cost"], rep
        raw.append((sol["cost"], round(sol["omega"], 4)))
    wall_s = time.perf_counter() - t0
    return {
        "wall_s": wall_s,
        "complete": 1 if (timeouts == 0 and not hit_budget) else 0,
        "timeouts": timeouts,
        "front": nondominated_front(raw, om_tol=1e-4),
        "verified": True,
        "milps": milps,
    }


def run_a1_memory(
    inst: dict, sc_dict: dict, arrays: dict, active_ws: list[int], scen: str = "laya",
    milp_tl: float = 2.0, total_budget: float = 16.0,
) -> dict:
    t0 = time.perf_counter()
    deadline = t0 + total_budget
    ws_set = set(active_ws)
    nf = int(inst["n_farms"])
    max_labels = 600_000 if nf <= 12 else 400_000
    raw = []
    milps = 0
    timeouts = 0
    eps_cur = 120.0
    hit_budget = False
    while eps_cur >= 0.0 and milps < 40:
        if time.perf_counter() > deadline:
            hit_budget = True; timeouts += 1; break
        ok_lp, _, cols = cg_fixed_memory_gen(
            inst, sc_dict, arrays, active_ws, eps_cur,
            seed_pool=None, max_labels=max_labels, deadline=deadline,
        )
        if time.perf_counter() > deadline:
            hit_budget = True; timeouts += 1; break
        if not ok_lp:
            break
        milps += 1
        rem_tl = min(milp_tl, max(0.2, deadline - time.perf_counter()))
        sol = solve_fixed_sp_milp_gen(list(cols.values()), active_ws, inst, eps_cur, mode="A1", theta=1e-4, tl=rem_tl)
        if sol is None:
            break
        if sol["status"] != "optimal":
            timeouts += 1
        rep = validate_general_bavrp_solution(
            inst, sol["routes"], ws_set, eps_cur, mode="memory", scenario=scen, max_washes_per_route=2,
        )
        assert rep.feasible and rep.routing_cost == sol["cost"], rep
        raw.append((sol["cost"], round(sol["omega"], 4)))
        eps_cur = sol["omega"] - 1e-2
    else:
        if milps >= 40 and eps_cur >= 0.0:
            hit_budget = True
    wall_s = time.perf_counter() - t0
    return {
        "wall_s": wall_s,
        "complete": 1 if (timeouts == 0 and not hit_budget) else 0,
        "timeouts": timeouts,
        "front": nondominated_front(raw, om_tol=1e-4),
        "verified": True,
        "milps": milps,
    }


def worker_fixed_memory(task: tuple[str, int, float, float]) -> dict:
    pin_single_thread_env()
    inst_path, repeats, milp_tl, budget = task
    inst = json.loads(Path(inst_path).read_text(encoding="utf-8"))
    active_ws = inst["fixed_active_ws"]
    sc_name = "laya"
    sc_dict = inst["scenarios"][sc_name]
    arrays = {
        "DEC": np.array(inst["DEC"], dtype=np.float64).ravel(),
        "CST": np.array(inst["CST"], dtype=np.int64).ravel(),
        "TT": np.array(inst["TT"], dtype=np.int64).ravel(),
        "QF": np.array(inst["demands"], dtype=np.int64),
        "S": np.array(sc_dict["S"], dtype=np.float64),
        "GS": np.array(sc_dict["GS"], dtype=np.float64),
        "HIGH": np.array(sc_dict["HIGH"], dtype=np.int64),
    }

    algo_runs: dict[str, list[dict]] = {"A0": [], "A1": [], "A2-Profile": []}
    orders = [
        ["A0", "A1", "A2-Profile"],
        ["A2-Profile", "A1", "A0"],
        ["A1", "A2-Profile", "A0"],
    ]
    for r in range(repeats):
        for algo in orders[r % len(orders)]:
            if algo == "A0":
                algo_runs[algo].append(run_a0_memory(inst, sc_dict, arrays, active_ws, scen=sc_name, milp_tl=milp_tl, total_budget=budget))
            elif algo == "A1":
                algo_runs[algo].append(run_a1_memory(inst, sc_dict, arrays, active_ws, scen=sc_name, milp_tl=milp_tl, total_budget=budget))
            else:
                algo_runs[algo].append(run_a2_profile_memory(inst, active_ws, scen=sc_name, timeout_s=budget))

    a2_last = algo_runs["A2-Profile"][-1]
    if a2_last["complete"] == 1 and a2_last["front"]:
        ref_front = a2_last["front"]
        for bname in ("A0", "A1"):
            for bc, bom in algo_runs[bname][-1]["front"]:
                assert any(rc <= bc and rom <= bom + 1e-4 for rc, rom in ref_front), (
                    f"{inst['instance_id']} memory {bname} ({bc},{bom}) beat exact A2 {ref_front}"
                )
    else:
        union_pts = [pt for a in ("A0", "A1", "A2-Profile") for pt in algo_runs[a][-1]["front"]]
        ref_front = nondominated_front(union_pts, om_tol=1e-4)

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
            "pareto_recall": round(pareto_recall(last["front"], ref_front, om_tol=0.05), 4),
            "all_verified": 1 if all(x["verified"] for x in runs) else 0,
        })
    return {
        "instance_id": inst["instance_id"],
        "cohort": inst["cohort"],
        "rows": rows,
        "ref_front": ref_front,
        "fronts": {a: algo_runs[a][-1]["front"] for a in ("A0", "A1", "A2-Profile")},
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
    parser.add_argument("--cohorts", nargs="+", default=["n12", "n16", "n20"], choices=["n12", "n16", "n20"],
                        help="Cohorts for Static Arc-Risk track")
    parser.add_argument("--memory-cohorts", nargs="+", default=["n12", "n16"], choices=["n12", "n16", "n20"],
                        help="Cohorts for Contamination-Memory track")
    parser.add_argument("--tracks", nargs="+", default=["static", "memory"], choices=["static", "memory", "fixed"])
    parser.add_argument("--repeats", type=int, default=1, help="Alternating-order repeats per instance")
    parser.add_argument("--milp-tl", type=float, default=1.5, help="Per-MILP time limit (s) for A0/A1")
    parser.add_argument("--profile-tl", type=float, default=16.0, help="Shared per-instance budget (s) for A0/A1/A2-Profile")
    parser.add_argument("--merge", action="store_true", help="Merge new cohort rows into existing CSV/JSON files")
    args = parser.parse_args()

    ensure_native_binaries()
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    manifest = json.loads((SUITE_DIR / "manifest.json").read_text(encoding="utf-8"))
    manifest_order = [e["instance_id"] for e in manifest["instances"]]
    workers = pool_workers(args.workers)
    tracks = ["static" if t == "fixed" else t for t in args.tracks]
    print(f"=== Multi-Size BA-VRP Scaling Benchmark | Workers={workers} | Repeats={args.repeats} | Tracks={','.join(tracks)} ===", flush=True)

    front_path = RESULTS_DIR / "scaling_frontiers.json"
    frontiers_archive: dict[str, dict] = json.loads(front_path.read_text(encoding="utf-8")) if front_path.exists() else {}
    frontiers_archive.pop("lrp_memory", None)

    if "static" in tracks:
        inst_paths = [str(SUITE_DIR / e["file"]) for e in manifest["instances"] if e["cohort"] in args.cohorts]
        print(f"\n--- TRACK 1A: Fixed-Station Static Arc-Risk ({len(inst_paths)} instances: {','.join(args.cohorts)} | A0 vs A1 vs A2-Profile) ---", flush=True)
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
        print(f"Track 1A (Static) completed in {time.perf_counter() - t0:.2f} s -> {csv1}", flush=True)

    if "memory" in tracks:
        inst_paths_m = [str(SUITE_DIR / e["file"]) for e in manifest["instances"] if e["cohort"] in args.memory_cohorts]
        print(f"\n--- TRACK 1B: Fixed-Station Contamination-Memory 'laya' ({len(inst_paths_m)} instances: {','.join(args.memory_cohorts)} | A0 vs A1 vs A2-Profile) ---", flush=True)
        t0 = time.perf_counter()
        tasks_m = [(p, args.repeats, max(args.milp_tl, 2.0), args.profile_tl) for p in inst_paths_m]

        def prog2(done, tot, _item, res):
            r_map = {r["algorithm"]: r for r in res["rows"]}
            print(
                f"  [{done:2d}/{tot}] {res['instance_id']:<13} | "
                f"A0: {r_map['A0']['median_time_s']:5.2f}s ({r_map['A0']['pareto_count']:2d}/{r_map['A0']['ref_pareto_count']:2d}) | "
                f"A1: {r_map['A1']['median_time_s']:5.2f}s ({r_map['A1']['pareto_count']:2d}/{r_map['A1']['ref_pareto_count']:2d}) | "
                f"A2: {r_map['A2-Profile']['median_time_s']:5.2f}s ({r_map['A2-Profile']['pareto_count']:2d}/{r_map['A2-Profile']['ref_pareto_count']:2d}, ok={r_map['A2-Profile']['complete']})",
                flush=True,
            )

        out2 = run_parallel_ordered(worker_fixed_memory, tasks_m, workers=workers, progress_cb=prog2)
        flat2 = [row for item in out2 for row in item["rows"]]
        csv2 = RESULTS_DIR / "scaling_memory_runs.csv"
        merge_csv_rows(csv2, flat2, manifest_order, ["A0", "A1", "A2-Profile"], merge=args.merge)
        f2 = frontiers_archive.get("fixed_memory", {}) if args.merge else {}
        for item in out2:
            f2[item["instance_id"]] = item["fronts"]
        frontiers_archive["fixed_memory"] = f2
        print(f"Track 1B (Memory) completed in {time.perf_counter() - t0:.2f} s -> {csv2}", flush=True)

    front_path.write_text(json.dumps(frontiers_archive, indent=2), encoding="utf-8")
    print(f"Saved validated Pareto frontiers archive -> {front_path}", flush=True)


if __name__ == "__main__":
    main()
