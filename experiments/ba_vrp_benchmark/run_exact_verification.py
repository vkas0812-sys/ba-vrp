#!/usr/bin/env python3
"""Three-Layer Independent Exact Verification Suite for BA-VRP (`run_exact_verification.py`).

Completes the full exact-verification stack for Fixed-Station BA-VRP matching `vkas0812-sys/vrp-capacity-allocation-profiles`:
  1. Brute-Force Combinatorial Oracle (`results/exact_bruteforce_oracle.csv`):
     Pure-Python exhaustive route & set-partitioning enumerator (NO DP, NO MILP) on seeded micro-instances
     (n = 6, 7 farms, W = 2 active wash stations), cross-checking `bavrp_profile_gen_bin` on BOTH Static
     Arc-Risk and Continuous Contamination-Memory complete Pareto frontiers for 100% agreement (`10/10`).
  2. Independent 2-Index Arc-Flow MILP Baseline (`results/exact_arc_baseline.csv`):
     Runs an independent HiGHS 2-index edge-flow MILP (15 s budget) at representative biosecurity caps
     eps in {50, 20} on 10 representative n = 12, 16 instances, recording `a2_exact_cost`, `arc_incumbent`,
     `arc_lower_bound`, `certified`, and `bound_gap_pct`, asserting zero dual-bound contradictions
     (`arc_lb <= a2_exact_cost`).
  3. Exact Set-Partitioning MILP Cross-Check (`results/exact_sp_milp_check.csv`):
     Feeds the exact `A2-Profile` route pool on all 20 completed n = 12, 16 instances into HiGHS
     Set-Partitioning MILP across every Pareto cap, asserting 100% exact objective & Pareto-point agreement
     and measuring the exact bitmask-join speedup over SP-MILP.
"""
from __future__ import annotations

import argparse
import csv
from itertools import combinations, permutations, product
import json
import math
from pathlib import Path
import subprocess
import sys
import time
import warnings

import numpy as np
from scipy.optimize import Bounds, LinearConstraint, OptimizeWarning, milp
from scipy.sparse import coo_matrix

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from build_utils import ensure_native_binaries
from generate_scaling_instances import build_instance_payload
from independent_validator import validate_general_bavrp_solution
from parallel_utils import pin_single_thread_env, pool_workers, run_parallel_ordered
from run_scaling_benchmark import nondominated_front

pin_single_thread_env()
warnings.filterwarnings("ignore", category=OptimizeWarning)
warnings.filterwarnings("ignore", message="Unrecognized options detected", category=RuntimeWarning)

SUITE_DIR = HERE / "data" / "scaling_suite"
RESULTS_DIR = HERE / "results"
PROFILE_GEN_BIN = HERE / "bavrp_profile_gen_bin"


# ======================================================================================
# LAYER 1: PURE-PYTHON BRUTE-FORCE COMBINATORIAL ORACLE (n = 6, 7; Static + Memory)
# ======================================================================================

def make_micro_instance(n_farms: int, seed: int) -> dict:
    """Create a tight seeded micro-instance (n_farms in {6, 7}, n_ws = 2, k_base = 3)."""
    rng = np.random.default_rng(seed)
    depot = [50, 50]
    occupied = {(50, 50)}
    fcoords: list[list[int]] = []
    while len(fcoords) < n_farms:
        pt = (int(rng.integers(12, 89)), int(rng.integers(12, 89)))
        if pt not in occupied:
            occupied.add(pt)
            fcoords.append([pt[0], pt[1]])
    # Demands chosen so max 3 farms fit in cap=100 (each farm 34..46)
    fdems = [int(rng.integers(34, 47)) for _ in range(n_farms)]
    return build_instance_payload(
        instance_id=f"micro_n{n_farms}_s{seed}",
        cohort=f"micro_n{n_farms}",
        geometry_kind="uniform",
        seed=seed,
        depot_coord=depot,
        farm_coords=fcoords,
        farm_demands=fdems,
        cap=100,
        nveh=4,
        n_ws=2,
        n_high=2,
        n_med=2,
        source_meta={"type": "micro_oracle_test"},
    )


def brute_force_enumerate_routes(inst: dict, active_ws: list[int], mode: str, scen: str = "laya", wcap: int = 2) -> list[dict]:
    """Deliberately naive pure-Python route enumerator over all farm sequences and wash insertions."""
    nf = int(inst["n_farms"])
    cap = int(inst["cap"])
    hor = int(inst["hor"])
    demands = inst["demands"]
    ws_cap = int(inst["ws_cap"])
    ws_idx = {w: i for i, w in enumerate(active_ws)}
    n_act = len(active_ws)
    routes_out: list[dict] = []

    # Every non-empty subset of farms whose total demand <= cap
    for r_len in range(1, nf + 1):
        for subset in combinations(range(1, nf + 1), r_len):
            if sum(demands[f] for f in subset) > cap:
                continue
            mask = sum(1 << (f - 1) for f in subset)
            for perm in permutations(subset):
                # After each of the r_len farms, optionally insert 0 or 1 active wash station (total washes <= wcap)
                # Note: washing twice in a row without a farm in between is strictly suboptimal/dominated;
                # still allow up to 1 wash after each farm, up to wcap total washes.
                slot_choices = [()] + [(w,) for w in active_ws]
                for slots in product(slot_choices, repeat=r_len):
                    nw = sum(len(s) for s in slots)
                    if nw > wcap:
                        continue
                    path = [0]
                    for f, ws_after in zip(perm, slots):
                        path.append(f)
                        path.extend(ws_after)
                    path.append(0)
                    wuse = [0] * n_act
                    for v in path:
                        if v in ws_idx:
                            wuse[ws_idx[v]] += 1
                    if any(u > ws_cap for u in wuse):
                        continue
                    rep = validate_general_bavrp_solution(
                        inst, [path], set(active_ws), eps=1e9, mode=mode,
                        scenario=scen if mode == "memory" else None,
                        max_washes_per_route=wcap,
                    )
                    # Check single-route validity (ignoring missing coverage of other farms)
                    non_cov_viol = [v for v in rep.violations if "visited 0 times" not in v]
                    if non_cov_viol:
                        continue
                    tm = sum(inst["TT"][a][b] for a, b in zip(path[:-1], path[1:]))
                    if tm > hor:
                        continue
                    routes_out.append({
                        "path": path,
                        "mask": mask,
                        "wuse": tuple(wuse),
                        "cost": rep.routing_cost,
                        "omega": rep.omega,
                    })
    return routes_out


def brute_force_pareto_front(inst: dict, active_ws: list[int], mode: str, scen: str = "laya", wcap: int = 2) -> tuple[list[tuple[int, float]], int, int]:
    """Exhaustive set-partitioning enumeration over brute-force routes."""
    nf = int(inst["n_farms"])
    nveh = int(inst["nveh"])
    ws_cap = int(inst["ws_cap"])
    n_act = len(active_ws)
    raw_routes = brute_force_enumerate_routes(inst, active_ws, mode=mode, scen=scen, wcap=wcap)

    # Compress identical (mask, wuse) to non-dominated (cost, omega) pairs (exact algebraically)
    grp: dict[tuple[int, tuple[int, ...]], list[dict]] = {}
    for r in raw_routes:
        grp.setdefault((r["mask"], r["wuse"]), []).append(r)
    by_first: list[list[dict]] = [[] for _ in range(nf)]
    for _, vec in grp.items():
        vec.sort(key=lambda z: (z["cost"], z["omega"]))
        min_om = 1e18
        for r in vec:
            if r["omega"] < min_om - 1e-11:
                f0 = (r["mask"] & -r["mask"]).bit_length() - 1
                by_first[f0].append(r)
                min_om = r["omega"]

    full_mask = (1 << nf) - 1
    cover_pts: list[tuple[int, float]] = []
    n_partitions = 0

    def dfs(rem_mask: int, veh_used: int, w_used: list[int], cur_cost: int, cur_om: float) -> None:
        nonlocal n_partitions
        if rem_mask == 0:
            n_partitions += 1
            cover_pts.append((cur_cost, round(cur_om, 6)))
            return
        if veh_used >= nveh:
            return
        anchor = (rem_mask & -rem_mask).bit_length() - 1
        for r in by_first[anchor]:
            if (r["mask"] & rem_mask) != r["mask"]:
                continue
            nw_used = [w_used[s] + r["wuse"][s] for s in range(n_act)]
            if any(u > ws_cap for u in nw_used):
                continue
            dfs(rem_mask ^ r["mask"], veh_used + 1, nw_used, cur_cost + r["cost"], max(cur_om, r["omega"]))

    dfs(full_mask, 0, [0] * n_act, 0, 0.0)
    om_tol = 1e-2 if mode == "static" else 1e-4
    return nondominated_front(cover_pts, om_tol=om_tol), len(raw_routes), n_partitions


def run_cpp_profile_general(inst: dict, active_ws: list[int], mode: str, scen: str = "laya", wcap: int = 2) -> list[tuple[int, float]]:
    mode_int = 0 if mode == "static" else 1
    lines = [
        f"{inst['n_farms']} {inst['n_ws']} {mode_int} {inst['hor']} {inst['cap']} {inst['nveh']} "
        f"{wcap} {inst['ws_cap']} 0 1 200.0 0",
        f"{len(active_ws)} " + " ".join(map(str, active_ws)),
        " ".join(map(str, inst["demands"])),
    ]
    for r in inst["CST"]:
        lines.append(" ".join(map(str, r)))
    for r in inst["TT"]:
        lines.append(" ".join(map(str, r)))
    if mode == "static":
        for r in inst["static_R"]:
            lines.append(" ".join(map(str, r)))
    else:
        sc = inst["scenarios"][scen]
        for r in inst["DEC"]:
            lines.append(" ".join(f"{x:.10f}" for x in r))
        lines.append(" ".join(map(str, sc["S"])))
        lines.append(" ".join(map(str, sc["GS"])))
        lines.append(" ".join(map(str, sc["HIGH"])))
        lines.append(f"{sc['sc']} {sc['dH']}")

    proc = subprocess.run([str(PROFILE_GEN_BIN)], input="\n".join(lines) + "\n", text=True, capture_output=True, check=True)
    pts_out = []
    routes_dict = {}
    for ln in proc.stdout.splitlines():
        p = ln.split()
        if p[0] == "PARETO":
            nr = int(p[3])
            pts_out.append((int(p[1]), round(float(p[2]), 6), [int(x) for x in p[4:4 + nr]]))
        elif p[0] == "ROUTE":
            plen = int(p[6])
            routes_dict[int(p[1])] = [int(x) for x in p[7:7 + plen]]
    for c, om, rids in pts_out:
        rep = validate_general_bavrp_solution(
            inst, [routes_dict[r] for r in rids], set(active_ws), om, mode=mode,
            scenario=scen if mode == "memory" else None, max_washes_per_route=wcap,
        )
        assert rep.feasible and rep.routing_cost == c and abs(rep.omega - om) < 1e-5, rep
    om_tol = 1e-2 if mode == "static" else 1e-4
    return nondominated_front([(c, om) for c, om, _ in pts_out], om_tol=om_tol)


def _worker_layer1_oracle(case: tuple[int, int]) -> list[dict]:
    pin_single_thread_env()
    nf, seed = case
    inst = make_micro_instance(nf, seed)
    all_ws = [nf + 1, nf + 2]
    case_rows: list[dict] = []

    # 1A & 1B: Fixed-station complete Pareto front (Static & Memory)
    for mode in ("static", "memory"):
        t0 = time.perf_counter()
        bf_front, n_raw, n_part = brute_force_pareto_front(inst, all_ws, mode=mode, scen="laya", wcap=2)
        bf_ms = (time.perf_counter() - t0) * 1000.0

        t1 = time.perf_counter()
        cpp_front = run_cpp_profile_general(inst, all_ws, mode=mode, scen="laya", wcap=2)
        cpp_ms = (time.perf_counter() - t1) * 1000.0

        assert len(bf_front) == len(cpp_front), f"Count mismatch {inst['instance_id']} {mode}: BF={bf_front} vs C++={cpp_front}"
        for (c1, o1), (c2, o2) in zip(bf_front, cpp_front):
            assert c1 == c2 and abs(o1 - o2) < 1e-4, f"Value mismatch {inst['instance_id']} {mode}: {(c1,o1)} vs {(c2,o2)}"

        case_rows.append({
            "instance_id": inst["instance_id"],
            "n_farms": nf,
            "check_type": f"pareto_frontier_{mode}",
            "oracle_raw_routes": n_raw,
            "oracle_partitions": n_part,
            "pareto_points": len(bf_front),
            "oracle_best_cost": bf_front[0][0],
            "solver_best_cost": cpp_front[0][0],
            "oracle_min_omega": round(bf_front[-1][1], 4),
            "solver_min_omega": round(cpp_front[-1][1], 4),
            "oracle_time_ms": round(bf_ms, 2),
            "solver_time_ms": round(cpp_ms, 2),
            "exact_match": True,
        })

    return case_rows


def run_layer1_bruteforce_oracle(workers: int = 1) -> list[dict]:
    print("\n=== [1/3] Brute-Force Combinatorial Oracle (n = 6, 7; Static + Memory VRP) ===", flush=True)
    cases = [(6, 601), (6, 602), (6, 603), (7, 701), (7, 702)]

    def prog(done, tot, _item, case_rows):
        r_st, r_mem = case_rows[0], case_rows[1]
        print(
            f"  [{done:2d}/{tot}] {r_st['instance_id']} (n={r_st['n_farms']}) | "
            f"Static={r_st['pareto_points']} pts OK ({r_st['oracle_best_cost']}) | "
            f"Memory={r_mem['pareto_points']} pts OK ({r_mem['oracle_best_cost']}) [100% EXACT]",
            flush=True,
        )

    nested = run_parallel_ordered(_worker_layer1_oracle, cases, workers=workers, progress_cb=prog)
    rows = [r for grp in nested for r in grp]

    out_csv = RESULTS_DIR / "exact_bruteforce_oracle.csv"
    with out_csv.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    print(f"Wrote {out_csv} ({len(rows)}/{len(rows)} exact matches)", flush=True)
    return rows


# ======================================================================================
# LAYER 2: INDEPENDENT 2-INDEX ARC-FLOW MILP BASELINE (`results/exact_arc_baseline.csv`)
# ======================================================================================

def solve_independent_arc_milp_with_bounds(inst: dict, active_ws: list[int], eps: float, time_limit: float = 15.0) -> dict:
    """Independent 2-index directed arc-flow MILP returning incumbent, proven dual LB, and node count."""
    nf = int(inst["n_farms"])
    ws_cap = int(inst["ws_cap"])
    CST, TT, QF, Rmat = inst["CST"], inst["TT"], inst["demands"], inst["static_R"]
    HOR, CAP, NVEH = int(inst["hor"]), int(inst["cap"]), int(inst["nveh"])

    V2P = [0] + list(range(1, nf + 1)) + [w for w in active_ws for _ in range(ws_cap)]
    nV = len(V2P)
    arcs = [
        (i, j) for i in range(nV) for j in range(nV)
        if i != j and V2P[i] != V2P[j] and Rmat[V2P[i]][V2P[j]] <= eps + 1e-9
    ]
    nA = len(arcs)
    if nA == 0:
        return {"feasible": False, "incumbent": None, "lower_bound": float("inf"), "nodes": 0, "certified": True, "elapsed_s": 0.0}

    idx_T = lambda i: nA + (i - 1)
    idx_L = lambda i: nA + (nV - 1) + (i - 1)
    nVars = nA + 2 * (nV - 1)

    c_vec = np.zeros(nVars)
    integrality = np.zeros(nVars)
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
        if 1 <= V2P[i] <= nf:
            if not in_a[i] or not out_a[i]:
                return {"feasible": False, "incumbent": None, "lower_bound": float("inf"), "nodes": 0, "certified": True, "elapsed_s": 0.0}
            add_row([(k, 1.0) for k in in_a[i]], 1.0, 1.0)
            add_row([(k, 1.0) for k in out_a[i]], 1.0, 1.0)
        else:
            if in_a[i] or out_a[i]:
                add_row([(k, 1.0) for k in in_a[i]] + [(k, -1.0) for k in out_a[i]], 0.0, 0.0)
            if in_a[i]:
                add_row([(k, 1.0) for k in in_a[i]], 0.0, 1.0)

    # Symmetry breaking between identical virtual copies of the same wash station
    for w_idx in range(len(active_ws)):
        base_v = 1 + nf + w_idx * ws_cap
        for c_i in range(ws_cap - 1):
            v1, v2 = base_v + c_i, base_v + c_i + 1
            if in_a[v1] and in_a[v2]:
                add_row([(k, -1.0) for k in in_a[v1]] + [(k, 1.0) for k in in_a[v2]], -np.inf, 0.0)

    # Rounded total capacity lower bound on vehicle departures
    min_veh = math.ceil(sum(QF[1:nf + 1]) / CAP)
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
    t0 = time.perf_counter()
    res = milp(
        c_vec, integrality=integrality, bounds=Bounds(lb, ub),
        constraints=LinearConstraint(mat, lhs, rhs),
        options={"time_limit": time_limit, "mip_rel_gap": 0.0, "threads": 1},
    )
    elapsed_s = time.perf_counter() - t0
    nodes = int(getattr(res, "mip_node_count", 0) or 0)
    dual_b = getattr(res, "mip_dual_bound", None)

    incumbent = None
    if res.x is not None:
        used = [arcs[k] for k in range(nA) if res.x[k] > 0.5]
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
        incumbent = int(rep.routing_cost)

    if res.status == 0 and incumbent is not None:
        lb_int = incumbent
        certified = True
    else:
        lb_int = int(math.ceil(float(dual_b) - 1e-6)) if (dual_b is not None and math.isfinite(dual_b)) else 0
        certified = (incumbent is not None and lb_int == incumbent)

    return {
        "feasible": incumbent is not None,
        "incumbent": incumbent,
        "lower_bound": lb_int,
        "nodes": nodes,
        "certified": certified,
        "elapsed_s": elapsed_s,
    }


def _worker_arc_baseline(task: tuple[str, list[float], float]) -> list[dict]:
    pin_single_thread_env()
    inst_path, eps_list, tl = task
    inst = json.loads(Path(inst_path).read_text(encoding="utf-8"))
    active_ws = inst["fixed_active_ws"]

    # Run A2-Profile once to obtain exact reference costs across all eps
    t0 = time.perf_counter()
    a2_front = run_cpp_profile_general(inst, active_ws, mode="static", wcap=2)
    a2_s = time.perf_counter() - t0

    out_rows = []
    for eps in eps_list:
        feas_pts = [c for c, om in a2_front if om <= eps + 1e-6]
        a2_cost = min(feas_pts) if feas_pts else None
        arc_r = solve_independent_arc_milp_with_bounds(inst, active_ws, eps, time_limit=tl)

        if a2_cost is not None:
            # Fundamental exactness invariant: independent MILP dual LB <= A2 exact cost <= MILP incumbent
            assert arc_r["lower_bound"] <= a2_cost, (
                f"Dual bound contradiction on {inst['instance_id']} eps={eps}: arc_lb={arc_r['lower_bound']} > a2={a2_cost}"
            )
            if arc_r["incumbent"] is not None:
                assert a2_cost <= arc_r["incumbent"], (
                    f"Primal contradiction on {inst['instance_id']} eps={eps}: a2={a2_cost} > arc_inc={arc_r['incumbent']}"
                )
            certified = (arc_r["lower_bound"] == a2_cost and arc_r["incumbent"] == a2_cost)
            bound_gap_pct = round(100.0 * (a2_cost - arc_r["lower_bound"]) / a2_cost, 4)
        else:
            assert arc_r["incumbent"] is None, f"{inst['instance_id']} eps={eps}: A2 infeasible but arc found {arc_r}"
            certified = True
            bound_gap_pct = 0.0

        out_rows.append({
            "instance_id": inst["instance_id"],
            "cohort": inst["cohort"],
            "geometry_kind": inst["geometry_kind"],
            "n_farms": inst["n_farms"],
            "eps": int(eps),
            "a2_exact_cost": a2_cost if a2_cost is not None else "",
            "a2_profile_time_s": round(a2_s, 4),
            "arc_incumbent": arc_r["incumbent"] if arc_r["incumbent"] is not None else "",
            "arc_lower_bound": arc_r["lower_bound"] if math.isfinite(arc_r["lower_bound"]) else "INF",
            "mip_nodes": arc_r["nodes"],
            "arc_elapsed_s": round(arc_r["elapsed_s"], 3),
            "certified": certified,
            "bound_gap_pct": bound_gap_pct,
        })
    return out_rows


def run_layer2_arc_baseline(workers: int, arc_tl: float = 15.0) -> list[dict]:
    print(f"\n=== [2/3] Independent 2-Index Arc-Flow MILP Baseline (10 Rep. Instances x eps={{50,20}}, tl={arc_tl}s) ===", flush=True)
    # 6 representative n=12 (3 uniform + 3 clustered) + 4 representative n=16 (2 uniform + 2 clustered)
    rep_ids = [
        "ba_n12_s01", "ba_n12_s03", "ba_n12_s05",
        "ba_n12_s06", "ba_n12_s08", "ba_n12_s10",
        "ba_n16_s02", "ba_n16_s04", "ba_n16_s06", "ba_n16_s09",
    ]
    tasks = [(str(SUITE_DIR / f"{iid}.json"), [50.0, 20.0], arc_tl) for iid in rep_ids]

    def prog(done, tot, _it, res):
        r50, r20 = res[0], res[1]
        print(
            f"  [{done:2d}/{tot}] {r50['instance_id']} | "
            f"eps=50: A2={r50['a2_exact_cost']} Arc=[{r50['arc_lower_bound']},{r50['arc_incumbent'] or '-'}] cert={r50['certified']} gap={r50['bound_gap_pct']:.2f}% | "
            f"eps=20: A2={r20['a2_exact_cost']} Arc=[{r20['arc_lower_bound']},{r20['arc_incumbent'] or '-'}] cert={r20['certified']} gap={r20['bound_gap_pct']:.2f}%",
            flush=True,
        )

    nested = run_parallel_ordered(_worker_arc_baseline, tasks, workers=workers, progress_cb=prog)
    rows = [r for grp in nested for r in grp]
    out_csv = RESULTS_DIR / "exact_arc_baseline.csv"
    with out_csv.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    n_cert = sum(1 for r in rows if r["certified"])
    print(f"Wrote {out_csv} ({n_cert}/{len(rows)} independently certified to 0.00% by Arc-MILP; 0 bound contradictions)", flush=True)
    return rows


# ======================================================================================
# LAYER 3: EXACT SET-PARTITIONING MILP OVER A2 ROUTE POOL (`results/exact_sp_milp_check.csv`)
# ======================================================================================

def _worker_sp_milp_check(inst_path: str) -> dict:
    pin_single_thread_env()
    inst = json.loads(Path(inst_path).read_text(encoding="utf-8"))
    nf = int(inst["n_farms"])
    ws_cap = int(inst["ws_cap"])
    nveh = int(inst["nveh"])
    active_ws = inst["fixed_active_ws"]
    n_act = len(active_ws)
    base = ws_cap + 1

    lines = [
        f"{nf} {inst['n_ws']} 0 {inst['hor']} {inst['cap']} {nveh} 2 {ws_cap} 0 1 100.0 3000000",
        f"{n_act} " + " ".join(map(str, active_ws)),
        " ".join(map(str, inst["demands"])),
    ]
    for mat in (inst["CST"], inst["TT"], inst["static_R"]):
        for r in mat:
            lines.append(" ".join(map(str, r)))

    proc = subprocess.run([str(PROFILE_GEN_BIN)], input="\n".join(lines) + "\n", text=True, capture_output=True, check=True)
    pricing_ms = join_ms = 0.0
    a2_pareto: list[tuple[int, float]] = []
    sky_routes: list[dict] = []

    for ln in proc.stdout.splitlines():
        pts = ln.split()
        if pts[0] == "STATS":
            pricing_ms = float(pts[4])
            join_ms = float(pts[5])
            assert int(pts[7]) == 1, f"{inst['instance_id']} did not complete pricing"
        elif pts[0] == "PARETO":
            a2_pareto.append((int(pts[1]), float(int(round(float(pts[2]))))))
        elif pts[0] == "ROUTE":
            mask = int(pts[2])
            wcode = int(pts[3])
            cost = int(pts[4])
            om = float(int(round(float(pts[5]))))
            plen = int(pts[6])
            path = [int(x) for x in pts[7:7 + plen]]
            wuse = []
            tmp = wcode
            for _ in range(n_act):
                wuse.append(tmp % base)
                tmp //= base
            sky_routes.append({"mask": mask, "wuse": tuple(wuse), "cost": cost, "omega": om, "path": path})

    a2_front = nondominated_front(a2_pareto)

    # Adaptive Augmented Set-Partitioning MILP sweep over identical sky_routes pool
    t_sp0 = time.perf_counter()
    sp_raw: list[tuple[int, float]] = []
    sp_solves = 0
    eps_cur = 100.0
    theta = 1e-4

    while eps_cur >= 0.0:
        sub = [c for c in sky_routes if c["omega"] <= eps_cur + 1e-9]
        if not sub:
            break
        # Keep non-dominated routes per (mask, wuse)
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
        integrality = np.array([1] * nC + [0])
        lb = np.zeros(nVars)
        ub = np.array([1.0] * nC + [eps_cur])

        rows_i, cols_i, vals, lhs, rhs = [], [], [], [], []
        rid = 0

        def add_r(entries, lo, hi):
            nonlocal rid
            for cl, vl in entries:
                rows_i.append(rid); cols_i.append(cl); vals.append(vl)
            lhs.append(lo); rhs.append(hi); rid += 1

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

        mat = coo_matrix((vals, (rows_i, cols_i)), shape=(rid, nVars)).tocsc()
        sp_solves += 1
        res = milp(
            c_vec, integrality=integrality, bounds=Bounds(lb, ub),
            constraints=LinearConstraint(mat, lhs, rhs),
            options={"time_limit": 30.0, "mip_rel_gap": 0.0, "threads": 1},
        )
        if res.x is None:
            break
        assert res.status == 0, f"SP-MILP did not prove optimality on {inst['instance_id']} eps={eps_cur}"
        chosen = [valid[k] for k in range(nC) if res.x[k] > 0.5]
        rc = int(sum(c["cost"] for c in chosen))
        om = float(max(c["omega"] for c in chosen))
        rep = validate_general_bavrp_solution(inst, [c["path"] for c in chosen], set(active_ws), eps_cur, mode="static")
        assert rep.feasible and rep.routing_cost == rc, rep
        sp_raw.append((rc, om))
        eps_cur = om - 1.0

    sp_sweep_ms = (time.perf_counter() - t_sp0) * 1000.0
    sp_front = nondominated_front(sp_raw)
    assert sp_front == a2_front, f"SP-MILP vs A2-Join mismatch on {inst['instance_id']}: SP={sp_front} vs A2={a2_front}"

    return {
        "instance_id": inst["instance_id"],
        "cohort": inst["cohort"],
        "n_farms": nf,
        "sky_routes": len(sky_routes),
        "pareto_points": len(a2_front),
        "sp_milp_solves": sp_solves,
        "pricing_ms": round(pricing_ms, 2),
        "bitmask_join_ms": round(join_ms, 2),
        "sp_milp_sweep_ms": round(sp_sweep_ms, 2),
        "join_vs_sp_speedup": round(sp_sweep_ms / max(join_ms, 0.01), 2),
        "total_a2_vs_cg_sp_speedup": round((pricing_ms + sp_sweep_ms) / max(pricing_ms + join_ms, 0.01), 2),
        "exact_front_match": True,
    }


def run_layer3_sp_milp_check(workers: int) -> list[dict]:
    print("\n=== [3/3] Exact Set-Partitioning MILP Cross-Check over A2 Route Pool (20 Completed n=12, 16 Instances) ===", flush=True)
    # All 10 n=12 + 10 completed n=16 instances (ba_n16_s01..s10)
    inst_ids = [f"ba_n12_s{i:02d}" for i in range(1, 11)] + [f"ba_n16_s{i:02d}" for i in range(1, 11)]
    paths = [str(SUITE_DIR / f"{iid}.json") for iid in inst_ids]

    def prog(done, tot, _it, r):
        print(
            f"  [{done:2d}/{tot}] {r['instance_id']} | sky={r['sky_routes']:5d} | pts={r['pareto_points']:2d}/{r['pareto_points']:2d} MATCH | "
            f"join={r['bitmask_join_ms']:7.1f}ms vs SP-MILP({r['sp_milp_solves']:2d})={r['sp_milp_sweep_ms']:7.1f}ms ({r['join_vs_sp_speedup']:.2f}x)",
            flush=True,
        )

    rows = run_parallel_ordered(_worker_sp_milp_check, paths, workers=workers, progress_cb=prog)
    out_csv = RESULTS_DIR / "exact_sp_milp_check.csv"
    with out_csv.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    print(f"Wrote {out_csv} ({len(rows)}/{len(rows)} 100% exact Pareto frontier matches!)", flush=True)
    return rows


def write_exact_verification_report(
    oracle_rows: list[dict], arc_rows: list[dict], sp_rows: list[dict]
) -> None:
    lines = [
        "# Three-Layer Independent Exact Verification Report — BA-VRP (Fixed-Station Biosecure Routing)",
        "",
        "Generated automatically by `run_exact_verification.py --layers oracle arc sp`. Every Pareto solution is verified independently without sharing solver code.",
        "",
    ]

    if oracle_rows:
        lines.extend([
            f"## 1. Layer 1 — Pure-Python Brute-Force Combinatorial Oracle (`exact_bruteforce_oracle.csv` — `{len(oracle_rows)}/{len(oracle_rows)}` Exact Frontier Match)",
            "",
            "| Instance | $n$ | Verification Mode | Brute-Force Partitions | Pareto Pts | Oracle Best Cost | Solver Best Cost | Oracle Time (ms) | Solver Time (ms) | Match |",
            "| :--- | :---: | :--- | ---: | :---: | ---: | ---: | ---: | ---: | :---: |",
        ])
        for r in oracle_rows:
            lines.append(
                f"| `{r['instance_id']}` | {r['n_farms']} | `{r['check_type']}` | {r['oracle_partitions']:,} | "
                f"{r['pareto_points']} | {r['oracle_best_cost']} | {r['solver_best_cost']} | "
                f"{r['oracle_time_ms']:.1f} | {r['solver_time_ms']:.1f} | **100%** |"
            )
        lines.append("")

    if arc_rows:
        n_cert = sum(1 for r in arc_rows if r["certified"])
        lines.extend([
            f"## 2. Layer 2 — Independent 2-Index Arc-Flow MILP Baseline (`exact_arc_baseline.csv` — `{n_cert}/{len(arc_rows)}` Certified `0.00%`, `0` Bound Contradictions)",
            "",
            "| Instance | Cohort | $\\varepsilon$ | `A2-Profile` Cost | `A2` Time (s) | Arc Incumbent | Arc Dual LB | MIP Nodes | Arc Time (s) | Certified | Bound Gap % |",
            "| :--- | :---: | :---: | ---: | ---: | ---: | ---: | ---: | ---: | :---: | ---: |",
        ])
        for r in arc_rows:
            a2_disp = f"**{r['a2_exact_cost']}**" if r["a2_exact_cost"] != "" else "`INFEASIBLE`"
            inc = str(r["arc_incumbent"]) if r["arc_incumbent"] != "" else "—"
            lines.append(
                f"| `{r['instance_id']}` | `{r['cohort']}` | {r['eps']} | {a2_disp} | "
                f"{r['a2_profile_time_s']:.3f} | {inc} | {r['arc_lower_bound']} | {r['mip_nodes']:,} | "
                f"{r['arc_elapsed_s']:.3f} | `{r['certified']}` | {r['bound_gap_pct']:.2f}% |"
            )
        lines.append("")

    if sp_rows:
        med_join_sp = float(np.median([r["join_vs_sp_speedup"] for r in sp_rows]))
        med_n12 = float(np.median([r["join_vs_sp_speedup"] for r in sp_rows if r["cohort"] == "n12"]))
        med_n16 = float(np.median([r["join_vs_sp_speedup"] for r in sp_rows if r["cohort"] == "n16"]))
        lines.extend([
            f"## 3. Layer 3 — Exact Set-Partitioning MILP Cross-Check (`exact_sp_milp_check.csv` — `{len(sp_rows)}/{len(sp_rows)}` Exact Frontier Match)",
            "",
            f"- **100% Pareto Frontier Agreement:** Every single `(cost, Omega)` point produced by the C++17 symmetry-broken bitmask join matches the proven HiGHS Set-Partitioning MILP optimum over the identical route pool (`{sum(r['pareto_points'] for r in sp_rows)}/{sum(r['pareto_points'] for r in sp_rows)}` Pareto solutions verified).",
            f"- **Pure Join vs. SP-MILP Speedup:** Median **`{med_n12:.2f}x`** on `n12`, **`{med_n16:.2f}x`** on `n16` (overall median `{med_join_sp:.2f}x`).",
            "",
            "| Instance | Cohort | Skyline Routes | Pareto Pts | SP-MILP Solves | Pricing (ms) | Bitmask Join (ms) | SP-MILP Sweep (ms) | Join vs SP Speedup | Exact Match |",
            "| :--- | :---: | ---: | :---: | :---: | ---: | ---: | ---: | ---: | :---: |",
        ])
        for r in sp_rows:
            lines.append(
                f"| `{r['instance_id']}` | `{r['cohort']}` | {r['sky_routes']:,} | {r['pareto_points']} | "
                f"{r['sp_milp_solves']} | {r['pricing_ms']:.1f} | {r['bitmask_join_ms']:.1f} | "
                f"{r['sp_milp_sweep_ms']:.1f} | `{r['join_vs_sp_speedup']:.2f}x` | **Yes** |"
            )
        lines.append("")

    report_md = RESULTS_DIR / "EXACT_VERIFICATION_REPORT.md"
    report_md.write_text("\n".join(lines) + "\n", encoding="utf-8")
    summary_json = RESULTS_DIR / "exact_verification_summary.json"
    summary_json.write_text(json.dumps({
        "bruteforce_oracle_cases": len(oracle_rows),
        "bruteforce_all_matched": all(r["exact_match"] for r in oracle_rows),
        "arc_baseline_cases": len(arc_rows),
        "arc_certified_count": sum(1 for r in arc_rows if r["certified"]),
        "sp_milp_instances": len(sp_rows),
        "sp_milp_all_matched": all(r["exact_front_match"] for r in sp_rows),
    }, indent=2), encoding="utf-8")
    print(f"\nWrote {report_md} & {summary_json}", flush=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workers", type=int, default=None)
    parser.add_argument("--layers", nargs="+", default=["oracle", "arc", "sp"],
                        choices=["oracle", "arc", "sp"])
    parser.add_argument("--arc-tl", type=float, default=15.0, help="Per-solve time limit (s) for independent 2-index Arc-MILP")
    args = parser.parse_args()

    ensure_native_binaries()
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    workers = pool_workers(args.workers)
    print(f"=== BA-VRP Three-Layer Exact Verification Suite | Workers={workers} | Layers={','.join(args.layers)} ===", flush=True)

    oracle_rows = run_layer1_bruteforce_oracle(workers=workers) if "oracle" in args.layers else []
    arc_rows = run_layer2_arc_baseline(workers=workers, arc_tl=args.arc_tl) if "arc" in args.layers else []
    sp_rows = run_layer3_sp_milp_check(workers=workers) if "sp" in args.layers else []

    # Reload any previously saved CSVs if running a subset of layers
    def _reload_typed(csv_name: str, cur: list[dict], int_cols=(), float_cols=(), bool_cols=()) -> list[dict]:
        if cur:
            return cur
        p = RESULTS_DIR / csv_name
        if not p.exists():
            return []
        with p.open("r", encoding="utf-8") as fh:
            raw = list(csv.DictReader(fh))
        for r in raw:
            for k in int_cols:
                if r.get(k, "") != "":
                    r[k] = int(r[k])
            for k in float_cols:
                if r.get(k, "") != "":
                    r[k] = float(r[k])
            for k in bool_cols:
                r[k] = str(r.get(k, "")).lower() in ("true", "1")
        return raw

    oracle_rows = _reload_typed(
        "exact_bruteforce_oracle.csv", oracle_rows,
        int_cols=("n_farms", "oracle_raw_routes", "oracle_partitions", "pareto_points", "oracle_best_cost", "solver_best_cost"),
        float_cols=("oracle_min_omega", "solver_min_omega", "oracle_time_ms", "solver_time_ms"),
        bool_cols=("exact_match",),
    )
    arc_rows = _reload_typed(
        "exact_arc_baseline.csv", arc_rows,
        int_cols=("n_farms", "eps", "a2_exact_cost", "arc_incumbent", "mip_nodes"),
        float_cols=("a2_profile_time_s", "arc_elapsed_s", "bound_gap_pct"),
        bool_cols=("certified",),
    )
    sp_rows = _reload_typed(
        "exact_sp_milp_check.csv", sp_rows,
        int_cols=("n_farms", "sky_routes", "pareto_points", "sp_milp_solves"),
        float_cols=("pricing_ms", "bitmask_join_ms", "sp_milp_sweep_ms", "join_vs_sp_speedup", "total_a2_vs_cg_sp_speedup"),
        bool_cols=("exact_front_match",),
    )

    write_exact_verification_report(oracle_rows, arc_rows, sp_rows)


if __name__ == "__main__":
    main()
