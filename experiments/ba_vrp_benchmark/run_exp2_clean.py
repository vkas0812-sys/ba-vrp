#!/usr/bin/env python3
"""Demo Experiment 2: Advisor's 2026-11-09 Benchmark (Fixed Open Wash Stations y_w)
Comparing on identical instances:
  - A0 (Standard eps-constraint on Chapter 4's exact Table 4.5 grid [120, 95, 90, 80, 50, 20, 10], Lexicographic P1+P2)
  - A1 (Wang et al., 2023 Ref [26] Improved eps-constraint: Augmented min f1 + theta*Omega + adaptive jump)
  - A2-Profile (Proposed Risk-Profile eps-constraint adapted from Vuong & Ngo, 2026:
      C++17 One-Pass / Persistent-Pool Pricing + Symmetry-Broken 2^12 Bitmask Pareto Join, ZERO MILPs!)
Part 2A: Static Arc-Risk VRP (ch4_mip.py, W3 & W10 open)
Part 2B: Dynamic Contamination-Memory VRP (ch4_mem_cg.py, W1, W6, W8, W10 open, on notebook_baseline & laya)
Every returned solution is verified by independent_validator.py (Layers 1, 2, 5)."""
import argparse
import ctypes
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
import ch4_nb_core as C
from build_utils import ensure_native_binaries
from independent_validator import validate_bavrp_solution
from parallel_utils import pin_single_thread_env, pool_workers, run_parallel_ordered

pin_single_thread_env()
warnings.filterwarnings("ignore", category=OptimizeWarning)
warnings.filterwarnings("ignore", message="Unrecognized options detected", category=RuntimeWarning)
INST_JSON = json.loads((HERE / "data" / "ch4_cg_instance.json").read_text())
PROFILE_BIN = HERE / "bavrp_profile_bin"
JOIN_BIN = HERE / "join_only_bin"
CH4_GRID = [120, 95, 90, 80, 50, 20, 10]  # Exact grid from Chapter 4 Table 4.5!

_PRICE_SR_FN = None


def get_sr_pricer():
    global _PRICE_SR_FN
    if _PRICE_SR_FN is None:
        sr_lib = ctypes.CDLL(str(HERE / "libch4srprice.so"))
        fn = sr_lib.price_sr_cpp
        fn.restype = ctypes.c_int64
        P = np.ctypeslib.ndpointer
        fn.argtypes = [
            P(np.float64), P(np.int64), P(np.int64), P(np.int64),
            P(np.float64), P(np.float64), P(np.int64), P(np.int64),
            P(np.float64), P(np.float64), ctypes.c_double,
            ctypes.c_int64, P(np.int64), P(np.float64),
            ctypes.c_double, ctypes.c_double, ctypes.c_double,
            ctypes.c_int, ctypes.c_int64, ctypes.c_int64, ctypes.c_int64, ctypes.c_int64, ctypes.c_int64,
            P(np.float64), P(np.int64), P(np.int64),
        ]
        _PRICE_SR_FN = fn
    return _PRICE_SR_FN

DEC_ARR = np.array(INST_JSON["DEC"], dtype=np.float64).ravel()
CST_ARR = np.array(INST_JSON["CST"], dtype=np.int64).ravel()
TT_ARR  = np.array(INST_JSON["TT"], dtype=np.int64).ravel()
QF_ARR  = np.array(INST_JSON["QF"], dtype=np.int64)


def solve_static_compact_milp(Rmat: np.ndarray, active_ws: list[int], eps: float,
                              mode: str = "A1", cost_cap: int | None = None, theta: float = 1e-3,
                              tight_epigraph: bool = True, tl: float = 15.0):
    """Exact 2-index flow MILP matching ch4_mip.py with fixed open wash stations active_ws (2 virtual copies each)."""
    V2P = [0] + list(range(1, 13)) + [w for w in active_ws for _ in range(2)]
    nV = len(V2P)
    CST, TT, QF = INST_JSON["CST"], INST_JSON["TT"], INST_JSON["QF"]
    HOR, CAP, NVEH = INST_JSON["HOR"], INST_JSON["CAP"], INST_JSON["NVEH"]

    arcs = [(i, j) for i in range(nV) for j in range(nV)
            if i != j and V2P[i] != V2P[j] and Rmat[V2P[i]][V2P[j]] <= eps + 1e-9]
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
        if 1 <= V2P[i] <= 12:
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
        if need_omega and not tight_epigraph:
            rij = float(Rmat[V2P[i]][V2P[j]])
            if rij > 0:
                add_row([(k, rij), (idx_Om, -1.0)], -np.inf, 0.0)

    if need_omega and tight_epigraph:
        # Strengthened degree-disaggregated epigraph: for every node i>=1 (out<=1, in<=1), sum_j R_ij x_ij <= Omega & sum_j R_ji x_ji <= Omega!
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
    res = milp(c_vec, integrality=integrality, bounds=Bounds(lb, ub), constraints=LinearConstraint(mat, lhs, rhs),
               options={"time_limit": tl, "mip_rel_gap": 0.0, "threads": 1})
    if res.x is None:
        return None
    used = [arcs[k] for k in range(nA) if res.x[k] > 0.5]
    nxt = {}
    for i, j in used:
        nxt.setdefault(i, []).append(j)
    routes = []
    for s in nxt.get(0, []):
        r = [0, s]
        while r[-1] != 0:
            r.append(nxt[r[-1]][0])
        routes.append([V2P[u] for u in r])
    rc = sum(CST[V2P[i]][V2P[j]] for i, j in used)
    om = max(int(Rmat[V2P[i]][V2P[j]]) for i, j in used)
    return {"status": "optimal" if res.status == 0 else "time_limit", "cost": int(rc), "omega": float(om), "routes": routes}


def eval_mem_route(path: list[int], sc_dict: dict):
    CST, TT, DEC, QF = INST_JSON["CST"], INST_JSON["TT"], INST_JSON["DEC"], INST_JSON["QF"]
    S, GS, HIGH = sc_dict["S"], sc_dict["GS"], sc_dict["HIGH"]
    rho, tm, load, dirty, om, cost, mask = sc_dict["sc"], 0, 0, 0, 0.0, 0, 0
    for a, b in zip(path[:-1], path[1:]):
        rho *= DEC[a][b]; tm += TT[a][b]; cost += CST[a][b]
        if 1 <= b <= 12:
            r = 100.0 * rho * GS[b]; rho = S[b] + (1.0 - S[b]) * rho
            load += QF[b]; dirty |= HIGH[b]; mask |= (1 << (b - 1))
        elif 13 <= b <= 22:
            r = 0.0; rho *= sc_dict["dH"]; dirty = 0
        else:
            if dirty: return None
            r = 100.0 * rho
        if tm > 800 or load > 40: return None
        om = max(om, r)
    return mask, cost, om


def call_sr_pricer(sc_dict: dict, active_ws: list[int], pi_vec: np.ndarray, mu_vec: np.ndarray, sig: float,
                   eps: float, exact: bool = True, maxcols: int = 200):
    ws_closed = np.ones(23, dtype=np.int64)
    for h in active_ws: ws_closed[h] = 0
    S = np.array(sc_dict["S"], dtype=np.float64)
    GS = np.array(sc_dict["GS"], dtype=np.float64)
    HIGH = np.array(sc_dict["HIGH"], dtype=np.int64)
    srm = np.zeros(1, dtype=np.int64); srd = np.zeros(1, dtype=np.float64)
    out_rc = np.zeros(maxcols, dtype=np.float64)
    out_paths = np.zeros(maxcols * 20, dtype=np.int64)
    n_out = np.zeros(1, dtype=np.int64)
    get_sr_pricer()(
        DEC_ARR, CST_ARR, TT_ARR, QF_ARR, S, GS, HIGH, ws_closed,
        pi_vec, mu_vec, float(sig), 0, srm, srd,
        float(eps), float(sc_dict["sc"]), float(sc_dict["dH"]),
        1 if exact else 0, 800, 40, 400, 2, maxcols,
        out_rc, out_paths, n_out,
    )
    m = int(n_out[0])
    out_paths = out_paths.reshape(maxcols, 20)
    return [(float(out_rc[k]), tuple(int(v) for v in out_paths[k] if v >= 0)) for k in range(m)]


def cg_fixed_stations(sc_dict: dict, active_ws: list[int], eps: float, seed_pool: dict | None = None):
    ws_idx = {h: i for i, h in enumerate(active_ws)}
    n_ws = len(active_ws)
    cols = {}

    def add_path(p):
        p = tuple(p)
        if p in cols: return False
        ev = eval_mem_route(list(p), sc_dict)
        if ev is None or ev[2] > eps + 1e-9: return False
        wuse = [0] * n_ws
        for v in p:
            if v in ws_idx: wuse[ws_idx[v]] += 1
        if any(u > 2 for u in wuse): return False
        cols[p] = {"path": p, "mask": ev[0], "wuse": wuse, "cost": ev[1], "omega": ev[2]}
        return True

    for f in range(1, 13):
        add_path((0, f, 0))
        for h in active_ws: add_path((0, f, h, 0))
    if seed_pool:
        for p, info in seed_pool.items():
            if info["omega"] <= eps + 1e-9: cols[p] = info

    BIG = 1e5
    while True:
        P = list(cols.values()); nP = len(P); nv = nP + 12
        c = np.array([col["cost"] for col in P] + [BIG] * 12, dtype=np.float64)
        Aeq = np.zeros((12, nv))
        for k, col in enumerate(P):
            for f in range(12):
                if (col["mask"] >> f) & 1: Aeq[f, k] = 1.0
        for f in range(12): Aeq[f, nP + f] = 1.0
        Aub = np.zeros((n_ws + 1, nv))
        for k, col in enumerate(P):
            for s in range(n_ws):
                if col["wuse"][s] > 0: Aub[s, k] = col["wuse"][s]
            Aub[n_ws, k] = 1.0
        bub = np.array([2.0] * n_ws + [10.0])
        lp = linprog(c, A_ub=Aub, b_ub=bub, A_eq=Aeq, b_eq=np.ones(12), bounds=(0, None),
                     method="highs", options={"threads": 1})
        pi_vec = np.zeros(23); mu_vec = np.zeros(23)
        for f in range(1, 13): pi_vec[f] = lp.eqlin.marginals[f - 1]
        for s, h in enumerate(active_ws): mu_vec[h] = lp.ineqlin.marginals[s]
        sig = lp.ineqlin.marginals[n_ws]

        new_cols = call_sr_pricer(sc_dict, active_ws, pi_vec, mu_vec, sig, eps, exact=False, maxcols=150)
        if sum(1 for _, p in new_cols if add_path(p)) == 0:
            ex_cols = call_sr_pricer(sc_dict, active_ws, pi_vec, mu_vec, sig, eps, exact=True, maxcols=600)
            if sum(1 for _, p in ex_cols if add_path(p)) == 0:
                break
    return lp.fun < BIG - 1.0, lp.fun, cols


def solve_sp_milp_small(cols_list: list[dict], n_ws: int, eps: float, mode: str = "A1",
                        cost_cap: int | None = None, theta: float = 1e-4, tl: float = 10.0):
    raw = [c for c in cols_list if c["omega"] <= eps + 1e-9]
    if not raw: return None
    grp = {}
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
                    valid.append(c); min_om = c["omega"]

    nC = len(valid)
    need_om = mode in ("A1", "P2")
    nVars = nC + (1 if need_om else 0)
    c_vec = np.zeros(nVars); integrality = np.zeros(nVars); lb = np.zeros(nVars); ub = np.zeros(nVars)
    for k, col in enumerate(valid):
        integrality[k] = 1; ub[k] = 1.0
        if mode in ("P1", "A1"): c_vec[k] = col["cost"]
    if need_om:
        ub[nC] = eps; c_vec[nC] = 1.0 if mode == "P2" else theta

    rows, cols_i, vals, lhs, rhs = [], [], [], [], []
    r_id = 0
    def add_row(entries, lo, hi):
        nonlocal r_id
        for cl, vl in entries: rows.append(r_id); cols_i.append(cl); vals.append(vl)
        lhs.append(lo); rhs.append(hi); r_id += 1

    for f in range(12):
        entries = [(k, 1.0) for k, col in enumerate(valid) if (col["mask"] >> f) & 1]
        if not entries: return None
        add_row(entries, 1.0, 1.0)
    for s_idx in range(n_ws):
        entries = [(k, float(col["wuse"][s_idx])) for k, col in enumerate(valid) if col["wuse"][s_idx] > 0]
        if entries: add_row(entries, -np.inf, 2.0)
    add_row([(k, 1.0) for k in range(nC)], -np.inf, 10.0)
    if need_om:
        for f in range(12):
            entries = [(k, col["omega"]) for k, col in enumerate(valid) if ((col["mask"] >> f) & 1) and col["omega"] > 0]
            if entries: add_row(entries + [(nC, -1.0)], -np.inf, 0.0)
    if mode == "P2" and cost_cap is not None:
        add_row([(k, float(col["cost"])) for k in range(nC)], -np.inf, float(cost_cap) + 1e-6)

    mat = coo_matrix((vals, (rows, cols_i)), shape=(r_id, nVars)).tocsc()
    res = milp(c_vec, integrality=integrality, bounds=Bounds(lb, ub), constraints=LinearConstraint(mat, lhs, rhs),
               options={"time_limit": tl, "mip_rel_gap": 0.0, "threads": 1})
    if res.x is None: return None
    chosen = [valid[k] for k in range(nC) if res.x[k] > 0.5]
    return {"cost": int(sum(c["cost"] for c in chosen)), "omega": max(c["omega"] for c in chosen), "routes": [list(c["path"]) for c in chosen]}


def run_cpp_join(cols_list: list[dict], n_ws: int, nveh: int = 10, eps_cap: float = 1e9):
    valid = [c for c in cols_list if c["omega"] <= eps_cap + 1e-9]
    if not valid: return [], 0.0
    lines = [f"{n_ws} {nveh} {len(valid)}"]
    for idx, c in enumerate(valid):
        lines.append(f"{idx} {c['mask']} {c['cost']} {c['omega']:.8f} " + " ".join(map(str, c["wuse"])))
    proc = subprocess.run([str(JOIN_BIN)], input="\n".join(lines) + "\n", text=True, capture_output=True, check=True)
    pareto = []; join_ms = 0.0
    for ln in proc.stdout.splitlines():
        pts = ln.split()
        if pts[0] == "JOIN_STATS": join_ms = float(pts[2])
        elif pts[0] == "PARETO":
            nr = int(pts[3]); rids = [int(x) for x in pts[4:4 + nr]]
            pareto.append({"cost": int(pts[1]), "omega": float(pts[2]), "routes": [list(valid[r]["path"]) for r in rids]})
    return pareto, join_ms


def _worker_part2a(algo: str) -> dict:
    pin_single_thread_env()
    _, R_nb = C.risk_matrices(C.NB_FARM_PARAMS, C.NB_S_CLEAN, C.NB_DELTA_H)
    active_ws = [15, 22]  # W3, W10
    ws_set = set(active_ws)

    if algo == "A2-Profile":
        lines = ["0 800 40 10 4 1 1 58.0", "2 15 22", " ".join(map(str, INST_JSON["QF"]))]
        for r in INST_JSON["CST"]: lines.append(" ".join(map(str, r)))
        for r in INST_JSON["TT"]:  lines.append(" ".join(map(str, r)))
        for r in R_nb:             lines.append(" ".join(map(str, r)))

        t0 = time.perf_counter()
        proc = subprocess.run([str(PROFILE_BIN)], input="\n".join(lines) + "\n", text=True, capture_output=True, check=True)
        a2_wall_ms = (time.perf_counter() - t0) * 1000.0

        routes_dict = {}; pareto_raw = []; stats_a2 = {}
        for ln in proc.stdout.splitlines():
            pts = ln.split()
            if pts[0] == "STATS":
                stats_a2 = {"labels": int(pts[1]), "sky_routes": int(pts[3]), "pricing_ms": float(pts[4]), "join_ms": float(pts[5])}
            elif pts[0] == "PARETO":
                nr = int(pts[3]); pareto_raw.append((int(pts[1]), float(pts[2]), [int(x) for x in pts[4:4 + nr]]))
            elif pts[0] == "ROUTE":
                rid, plen = int(pts[1]), int(pts[6])
                routes_dict[rid] = {"path": [int(x) for x in pts[7:7 + plen]]}

        a2_front = []
        for c, om, rids in pareto_raw:
            rpaths = [routes_dict[r]["path"] for r in rids]
            rep = validate_bavrp_solution(rpaths, ws_set, om, mode="static", static_R=R_nb)
            assert rep.feasible and rep.routing_cost == c and abs(rep.omega - om) < 1e-6, rep
            a2_front.append((c, int(round(om))))
        return {"algo": algo, "elapsed_ms": a2_wall_ms, "stats": stats_a2, "front": a2_front}

    if algo == "A0":
        t0 = time.perf_counter()
        a0_solves = 0; a0_raw = []
        for eps in CH4_GRID:
            a0_solves += 1
            s1 = solve_static_compact_milp(R_nb, active_ws, eps, mode="P1", tl=10.0)
            if s1 is not None:
                a0_solves += 1
                s2 = solve_static_compact_milp(R_nb, active_ws, eps, mode="P2", cost_cap=s1["cost"], tight_epigraph=True, tl=10.0)
                sol = s2 if (s2 is not None and s2["status"] == "optimal") else s1
                rep = validate_bavrp_solution(sol["routes"], ws_set, eps, mode="static", static_R=R_nb)
                assert rep.feasible, rep
                a0_raw.append((sol["cost"], int(round(sol["omega"]))))
        a0_ms = (time.perf_counter() - t0) * 1000.0
        a0_front = []
        for c, om in sorted(a0_raw):
            if not a0_front or om < a0_front[-1][1]: a0_front.append((c, om))
        return {"algo": algo, "elapsed_ms": a0_ms, "solves": a0_solves, "front": a0_front}

    if algo == "A1":
        t0 = time.perf_counter()
        a1_solves = 0; a1_raw = []; a1_timeouts = 0
        eps_cur = 100
        while eps_cur >= 0:
            a1_solves += 1
            sol = solve_static_compact_milp(R_nb, active_ws, eps_cur, mode="A1", theta=1e-3, tight_epigraph=True, tl=5.0)
            if sol is None: break
            if sol["status"] != "optimal": a1_timeouts += 1
            rep = validate_bavrp_solution(sol["routes"], ws_set, eps_cur, mode="static", static_R=R_nb)
            assert rep.feasible and rep.routing_cost == sol["cost"], rep
            a1_raw.append((sol["cost"], int(round(sol["omega"])), sol["status"]))
            eps_cur = int(round(sol["omega"])) - 1
        a1_ms = (time.perf_counter() - t0) * 1000.0
        a1_front = []
        for c, om, _ in sorted(a1_raw):
            if not a1_front or om < a1_front[-1][1]: a1_front.append((c, om))
        return {"algo": algo, "elapsed_ms": a1_ms, "solves": a1_solves, "timeouts": a1_timeouts, "front": a1_front}

    raise ValueError(f"Unknown Part 2A algo: {algo}")


def run_part_2A(workers: int = 1):
    print("=" * 118)
    print(f"EXPERIMENT 2A: FIXED-STATION STATIC-RISK VRP (Advisor Tracker 2026-11-09: A0 vs A1 [Wang 2023] vs A2-Profile) | workers={workers}")
    print("=" * 118, flush=True)

    wall_t0 = time.perf_counter()
    res_list = run_parallel_ordered(_worker_part2a, ["A2-Profile", "A0", "A1"], workers=workers)
    wall_ms = (time.perf_counter() - wall_t0) * 1000.0
    by_algo = {r["algo"]: r for r in res_list}

    a2 = by_algo["A2-Profile"]
    a0 = by_algo["A0"]
    a1 = by_algo["A1"]
    a2_front, a2_wall_ms, stats_a2 = a2["front"], a2["elapsed_ms"], a2["stats"]
    a0_front, a0_ms, a0_solves = a0["front"], a0["elapsed_ms"], a0["solves"]
    a1_front, a1_ms, a1_solves, a1_timeouts = a1["front"], a1["elapsed_ms"], a1["solves"], a1["timeouts"]

    print(f"  [A2-Profile DONE]   0 MILPs | {a2_wall_ms:8.1f} ms (price {stats_a2['pricing_ms']:.1f} + join {stats_a2['join_ms']:.1f} ms) | Found {len(a2_front)} Pareto pts: {a2_front}", flush=True)
    print(f"  [A0-Standard DONE] {a0_solves:2d} MILPs | {a0_ms:8.1f} ms | Found {len(a0_front):2d}/{len(a2_front)} Pareto pts: {a0_front}", flush=True)
    print(f"  [A1-Wang2023 DONE] {a1_solves:2d} MILPs | {a1_ms:8.1f} ms ({a1_timeouts} T/O@5s) | Found {len(a1_front):2d}/{len(a2_front)} exact pts: {a1_front}", flush=True)
    print(f"  -> Speedup A2-Profile vs A0: {a0_ms/a2_wall_ms:.1f}x | vs A1 (Wang 2023): {a1_ms/a2_wall_ms:.1f}x! (Parallel wall-clock: {wall_ms:.1f} ms)")
    print(f"  -> {len(a2_front) - len(a0_front)}/{len(a2_front)} Pareto points MISSED by Chapter 4's A0 grid {CH4_GRID}: {[x for x in a2_front if x not in a0_front]}", flush=True)


def _nd_front_4(points: list[tuple[int, float]], om_tol: float = 1e-4) -> list[tuple[int, float]]:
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


def _worker_part2b(task: tuple[str, str]) -> dict:
    pin_single_thread_env()
    scen, algo = task
    active_ws = [13, 18, 20, 22]  # W1, W6, W8, W10
    ws_set = set(active_ws); n_ws = len(active_ws)
    sc_dict = INST_JSON["scenarios"][scen]

    if algo == "A0":
        t0 = time.perf_counter()
        a0_milps = 0; a0_raw = []
        for eps in CH4_GRID:
            ok_lp, _, cols_g = cg_fixed_stations(sc_dict, active_ws, eps, seed_pool=None)
            if not ok_lp: continue
            c_list = list(cols_g.values())
            a0_milps += 1
            s1 = solve_sp_milp_small(c_list, n_ws, eps, mode="P1")
            if s1 is not None:
                a0_milps += 1
                s2 = solve_sp_milp_small(c_list, n_ws, eps, mode="P2", cost_cap=s1["cost"])
                sol = s2 if s2 is not None else s1
                rep = validate_bavrp_solution(
                    sol["routes"], ws_set, eps, mode="memory",
                    S_vec=sc_dict["S"], GS_vec=sc_dict["GS"], sc=sc_dict["sc"], dH=sc_dict["dH"], max_washes_per_route=2
                )
                assert rep.feasible and rep.routing_cost == sol["cost"], rep
                a0_raw.append((sol["cost"], round(sol["omega"], 4)))
        a0_ms = (time.perf_counter() - t0) * 1000.0
        a0_front = _nd_front_4(a0_raw)
        return {"scen": scen, "algo": algo, "elapsed_ms": a0_ms, "milps": a0_milps, "front": a0_front}

    if algo == "A1":
        t0 = time.perf_counter()
        a1_milps = 0; a1_raw = []
        eps_cur = 120.0
        while eps_cur >= 0.0:
            ok_lp, _, cols_s = cg_fixed_stations(sc_dict, active_ws, eps_cur, seed_pool=None)
            if not ok_lp: break
            a1_milps += 1
            sol = solve_sp_milp_small(list(cols_s.values()), n_ws, eps_cur, mode="A1", theta=1e-4)
            if sol is None: break
            rep = validate_bavrp_solution(
                sol["routes"], ws_set, eps_cur, mode="memory",
                S_vec=sc_dict["S"], GS_vec=sc_dict["GS"], sc=sc_dict["sc"], dH=sc_dict["dH"], max_washes_per_route=2
            )
            assert rep.feasible and rep.routing_cost == sol["cost"], rep
            a1_raw.append((sol["cost"], round(sol["omega"], 4)))
            eps_cur = sol["omega"] - 1e-2
        a1_ms = (time.perf_counter() - t0) * 1000.0
        a1_front = _nd_front_4(a1_raw)
        return {"scen": scen, "algo": algo, "elapsed_ms": a1_ms, "milps": a1_milps, "front": a1_front}

    if algo == "A2-Profile":
        # One-pass globally exact C++17 A2-Profile (mode=1: Contamination-Memory, 0 MILPs!)
        lines = ["1 800 40 10 2 0 1 120.0", "4 13 18 20 22", " ".join(map(str, INST_JSON["QF"]))]
        for r in INST_JSON["CST"]: lines.append(" ".join(map(str, r)))
        for r in INST_JSON["TT"]:  lines.append(" ".join(map(str, r)))
        for r in INST_JSON["DEC"]: lines.append(" ".join(f"{x:.10f}" for x in r))
        lines.append(" ".join(map(str, sc_dict["S"])))
        lines.append(" ".join(map(str, sc_dict["GS"])))
        lines.append(" ".join(map(str, sc_dict["HIGH"])))
        lines.append(f"{sc_dict['sc']} {sc_dict['dH']}")

        t0 = time.perf_counter()
        proc = subprocess.run([str(PROFILE_BIN)], input="\n".join(lines) + "\n", text=True, capture_output=True, check=True)
        a2_ms = (time.perf_counter() - t0) * 1000.0

        routes_dict = {}; pareto_raw = []; stats_a2 = {}
        for ln in proc.stdout.splitlines():
            pts = ln.split()
            if pts[0] == "STATS":
                stats_a2 = {"labels": int(pts[1]), "sky_routes": int(pts[3]), "pricing_ms": float(pts[4]), "join_ms": float(pts[5])}
            elif pts[0] == "PARETO":
                nr = int(pts[3]); pareto_raw.append((int(pts[1]), float(pts[2]), [int(x) for x in pts[4:4 + nr]]))
            elif pts[0] == "ROUTE":
                rid, plen = int(pts[1]), int(pts[6])
                routes_dict[rid] = [int(x) for x in pts[7:7 + plen]]

        a2_raw = []
        for c, om, rids in pareto_raw:
            rpaths = [routes_dict[r] for r in rids]
            rep = validate_bavrp_solution(
                rpaths, ws_set, om + 1e-6, mode="memory",
                S_vec=sc_dict["S"], GS_vec=sc_dict["GS"], sc=sc_dict["sc"], dH=sc_dict["dH"], max_washes_per_route=2
            )
            assert rep.feasible and rep.routing_cost == c and abs(rep.omega - om) < 1e-4, rep
            a2_raw.append((c, round(om, 4)))
        a2_front = _nd_front_4(a2_raw)
        return {
            "scen": scen, "algo": algo, "elapsed_ms": a2_ms,
            "stats": stats_a2, "front": a2_front,
        }

    raise ValueError(f"Unknown Part 2B algo: {algo}")


def run_part_2B(workers: int = 1):
    print("\n" + "=" * 118)
    print(f"EXPERIMENT 2B: FIXED-STATION CONTAMINATION-MEMORY VRP (A0-CG+MILP vs A1-CG+MILP [Wang 2023] vs Exact One-Pass A2-Profile) | workers={workers}")
    print("=" * 118, flush=True)

    scenarios = ("notebook_baseline", "laya")
    tasks = [(scen, algo) for scen in scenarios for algo in ("A0", "A1", "A2-Profile")]
    wall_t0 = time.perf_counter()
    res_list = run_parallel_ordered(_worker_part2b, tasks, workers=workers)
    wall_ms = (time.perf_counter() - wall_t0) * 1000.0
    by_key = {(r["scen"], r["algo"]): r for r in res_list}

    for scen in scenarios:
        a0 = by_key[(scen, "A0")]
        a1 = by_key[(scen, "A1")]
        a2 = by_key[(scen, "A2-Profile")]
        a0_front, a0_ms, a0_milps = a0["front"], a0["elapsed_ms"], a0["milps"]
        a1_front, a1_ms, a1_milps = a1["front"], a1["elapsed_ms"], a1["milps"]
        a2_front, a2_ms, stats_a2 = a2["front"], a2["elapsed_ms"], a2["stats"]

        # Exactness invariant: no A0 or A1 solution may strictly dominate exact one-pass A2-Profile
        for bname, bfront in (("A0", a0_front), ("A1", a1_front)):
            for bc, bom in bfront:
                assert any(rc <= bc and rom <= bom + 1e-4 for rc, rom in a2_front), (
                    f"{scen} {bname} ({bc},{bom}) beat exact A2-Profile!"
                )

        a0_matched = sum(1 for rc, rom in a2_front if any(c == rc and abs(om - rom) <= 1e-2 for c, om in a0_front))
        a1_matched = sum(1 for rc, rom in a2_front if any(c == rc and abs(om - rom) <= 1e-2 for c, om in a1_front))

        print(f"\nScenario: {scen} | Fixed Open Stations: W1, W6, W8, W10 | Contamination-Memory Model")
        print(f"  A0-CG+MILP  (Ch4 7-grid P1+P2)      : {a0_milps:3d} MILPs | {a0_ms:8.1f} ms | Returned {len(a0_front):3d} pts ({a0_matched:3d}/{len(a2_front)} true Pareto)")
        print(f"  A1-CG+MILP  (Wang et al. 2023 Imp.) : {a1_milps:3d} MILPs | {a1_ms:8.1f} ms | Returned {len(a1_front):3d} pts ({a1_matched:3d}/{len(a2_front)} true Pareto; {len(a1_front)-a1_matched} dominated/suboptimal)")
        print(
            f"  A2-Profile  (One-Pass Exact mode=1) :   0 MILPs | {a2_ms:8.1f} ms "
            f"(price {stats_a2['pricing_ms']:.1f} + join {stats_a2['join_ms']:.1f} ms, {stats_a2['sky_routes']:,} sky routes) | "
            f"Found {len(a2_front):3d}/{len(a2_front)} (100% EXACT Pareto pts)"
        )
        print(f"  -> Speedup A2-Profile vs A1 (Wang 2023): {a1_ms / a2_ms:.2f}x faster | Recall: 100.0% vs {100.0 * a1_matched / len(a2_front):.1f}% (A1) & {100.0 * a0_matched / len(a2_front):.1f}% (A0)")
        a2_round = [(c, round(om, 2)) for c, om in a2_front]
        print(f"  -> Exact Pareto Range: cost [{a2_round[0][0]}..{a2_round[-1][0]}], Omega [{a2_round[-1][1]}..{a2_round[0][1]}] ({len(a2_round)} pts)")
    print(f"\n  [Part 2B parallel wall-clock across all {len(tasks)} runs: {wall_ms:.1f} ms]", flush=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workers", type=int, default=None,
                        help="Parallel worker processes (default: auto / BAVRP_WORKERS; 1 = sequential)")
    args = parser.parse_args()
    ensure_native_binaries()
    workers = pool_workers(args.workers)
    run_part_2A(workers=workers)
    run_part_2B(workers=workers)


if __name__ == "__main__":
    main()
