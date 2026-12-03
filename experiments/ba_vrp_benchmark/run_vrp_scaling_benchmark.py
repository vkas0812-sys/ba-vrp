#!/usr/bin/env python3
"""Multicore Fixed-Station BA-VRP Scaling Benchmark Suite (n = 12, 16, 20; M = 55 Instances).

Paper 1 & Master's Thesis (`vkas0812-sys/ba-vrp`) Fixed-Station Biosecure Routing Benchmark:
  - Compares A0 (7-point Standard eps-Constraint) vs A1 (Wang et al., 2023 Adaptive Augmented MILP)
    vs Proposed A2-Profile (One-Pass Pricing + Symmetry-Broken Sparse Layered Bitmask Pareto Join, 0 MILPs).
  - Supports --workers N / BAVRP_WORKERS, --only-missing, --merge, --limit, and per-instance CSV checkpointing.
  - Independently validates 100% of returned Pareto solutions via validate_general_bavrp_solution.
"""
from __future__ import annotations

import argparse
import csv
import json
import subprocess
import sys
import time
import warnings
from pathlib import Path
import numpy as np
from scipy.optimize import Bounds, LinearConstraint, OptimizeWarning, milp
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
CH4_GRID = [120, 95, 90, 80, 50, 20, 10]


def nondominated_front(points: list[tuple[int, float]], om_tol: float = 1e-2) -> list[tuple[int, float]]:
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
    if not ref_front:
        return 1.0
    matched = sum(1 for rc, rom in ref_front if any(c == rc and abs(om - rom) <= om_tol for c, om in front))
    return matched / len(ref_front)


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
    CST, TT, QF, Rmat = inst["CST"], inst["TT"], inst["demands"], inst["static_R"]
    HOR, CAP, NVEH = int(inst["hor"]), int(inst["cap"]), int(inst["nveh"])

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
    lines = [
        f"{inst['n_farms']} {inst['n_ws']} 0 {inst['hor']} {inst['cap']} {inst['nveh']} "
        f"{wcap} {inst['ws_cap']} 0 1 {eps_max} {max_labels}",
        f"{len(active_ws)} " + " ".join(map(str, active_ws)),
        " ".join(map(str, inst["demands"])),
    ]
    for mat in (inst["CST"], inst["TT"], inst["static_R"]):
        for r in mat:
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
        "wall_s": wall_s, "complete": complete, "timeouts": 0 if complete else 1,
        "front": nondominated_front(front), "verified": True, "milps": 0,
    }


def run_a0_static(inst: dict, active_ws: list[int], milp_tl: float = 1.5, total_budget: float = 16.0) -> dict:
    t0 = time.perf_counter()
    ws_set = set(active_ws)
    raw, milps, timeouts, hit_budget = [], 0, 0, False
    for eps in CH4_GRID:
        if time.perf_counter() - t0 > total_budget:
            hit_budget = True; timeouts += 1; break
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
            hit_budget = True; sol = s1
        rep = validate_general_bavrp_solution(inst, sol["routes"], ws_set, eps, mode="static")
        assert rep.feasible and rep.routing_cost == sol["cost"], rep
        raw.append((sol["cost"], float(int(round(sol["omega"])))))
    return {
        "wall_s": time.perf_counter() - t0, "complete": 1 if (timeouts == 0 and not hit_budget) else 0,
        "timeouts": timeouts, "front": nondominated_front(raw), "verified": True, "milps": milps,
    }


def run_a1_static(inst: dict, active_ws: list[int], milp_tl: float = 1.5, total_budget: float = 16.0) -> dict:
    t0 = time.perf_counter()
    ws_set = set(active_ws)
    raw, milps, timeouts, eps_cur, hit_budget = [], 0, 0, 100, False
    while eps_cur >= 0 and milps < 25:
        if time.perf_counter() - t0 > total_budget:
            hit_budget = True; timeouts += 1; break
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
    return {
        "wall_s": time.perf_counter() - t0, "complete": 1 if (timeouts == 0 and not hit_budget) else 0,
        "timeouts": timeouts, "front": nondominated_front(raw), "verified": True, "milps": milps,
    }


def worker_fixed_static(task: tuple[str, int, float, float]) -> dict:
    pin_single_thread_env()
    inst_path, repeats, milp_tl, budget = task
    inst = json.loads(Path(inst_path).read_text(encoding="utf-8"))
    active_ws = inst["fixed_active_ws"]

    algo_runs: dict[str, list[dict]] = {"A0": [], "A1": [], "A2-Profile": []}
    orders = [["A0", "A1", "A2-Profile"], ["A2-Profile", "A1", "A0"], ["A1", "A2-Profile", "A0"]]
    for r in range(repeats):
        for algo in orders[r % len(orders)]:
            if algo == "A0":
                algo_runs[algo].append(run_a0_static(inst, active_ws, milp_tl=milp_tl, total_budget=budget))
            elif algo == "A1":
                algo_runs[algo].append(run_a1_static(inst, active_ws, milp_tl=milp_tl, total_budget=budget))
            else:
                algo_runs[algo].append(run_a2_profile_static(inst, active_ws, timeout_s=budget))

    a2_last = algo_runs["A2-Profile"][-1]
    if a2_last["complete"] == 1 and a2_last["front"]:
        ref_front = a2_last["front"]
        for bname in ("A0", "A1"):
            for bc, bom in algo_runs[bname][-1]["front"]:
                assert any(rc <= bc and rom <= bom + 1e-6 for rc, rom in ref_front)
    else:
        ref_front = nondominated_front([pt for a in ("A0", "A1", "A2-Profile") for pt in algo_runs[a][-1]["front"]])

    rows = []
    for algo in ("A0", "A1", "A2-Profile"):
        runs = algo_runs[algo]
        last = runs[-1]
        rows.append({
            "instance_id": inst["instance_id"],
            "cohort": inst["cohort"],
            "n_farms": inst["n_farms"],
            "algorithm": algo,
            "repeats": repeats,
            "median_time_s": round(float(np.median([x["wall_s"] for x in runs])), 5),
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
        "fronts": {a: algo_runs[a][-1]["front"] for a in ("A0", "A1", "A2-Profile")},
    }


def merge_csv_rows(csv_path: Path, new_rows: list[dict], manifest_order: list[str], algo_order: list[str], merge: bool) -> list[dict]:
    by_key: dict[tuple[str, str], dict] = {}
    if merge and csv_path.exists():
        with csv_path.open("r", encoding="utf-8") as fh:
            for r in csv.DictReader(fh):
                by_key[(r["instance_id"], r["algorithm"])] = r
    for r in new_rows:
        by_key[(r["instance_id"], r["algorithm"])] = r
    inst_rank = {iid: idx for idx, iid in enumerate(manifest_order)}
    algo_rank = {a: idx for idx, a in enumerate(algo_order)}
    ordered = sorted(by_key.values(), key=lambda r: (inst_rank.get(r["instance_id"], 9999), algo_rank.get(r["algorithm"], 99)))
    with csv_path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(new_rows[0].keys()))
        w.writeheader()
        w.writerows(ordered)
    return ordered


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workers", type=int, default=None)
    parser.add_argument("--cohorts", nargs="+", default=["n12", "n16", "n20"], choices=["n12", "n16", "n20"])
    parser.add_argument("--repeats", type=int, default=1)
    parser.add_argument("--milp-tl", type=float, default=1.5)
    parser.add_argument("--profile-tl", type=float, default=16.0)
    parser.add_argument("--merge", action="store_true")
    parser.add_argument("--only-missing", action="store_true")
    parser.add_argument("--limit", type=int, default=0)
    args = parser.parse_args()

    ensure_native_binaries()
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    manifest = json.loads((SUITE_DIR / "manifest.json").read_text(encoding="utf-8"))
    manifest_order = [e["instance_id"] for e in manifest["instances"]]
    cohort_entries = [e for e in manifest["instances"] if e["cohort"] in args.cohorts]
    workers = pool_workers(args.workers)

    csv1 = RESULTS_DIR / "scaling_fixed_runs.csv"
    done1 = set()
    if args.only_missing and csv1.exists():
        with csv1.open("r", encoding="utf-8") as fh:
            done1 = {r["instance_id"] for r in csv.DictReader(fh)}
    paths1 = [str(SUITE_DIR / e["file"]) for e in cohort_entries if e["instance_id"] not in done1]
    if args.limit > 0:
        paths1 = paths1[:args.limit]

    front_path = RESULTS_DIR / "scaling_fixed_frontiers.json"
    frontiers: dict[str, dict] = json.loads(front_path.read_text(encoding="utf-8")) if (args.merge or args.only_missing) and front_path.exists() else {}

    print(f"=== Fixed-Station BA-VRP Scaling Benchmark (M=55) | ToRun={len(paths1)} | Cached={len(done1)} | Workers={workers} ===", flush=True)
    if paths1:
        tasks = [(p, args.repeats, args.milp_tl, args.profile_tl) for p in paths1]

        def prog(done, tot, _it, res):
            rm = {r["algorithm"]: r for r in res["rows"]}
            print(
                f"  [{done:2d}/{tot}] {res['instance_id']:<13} | A0: {rm['A0']['median_time_s']:5.2f}s | "
                f"A1: {rm['A1']['median_time_s']:5.2f}s | A2-Profile: {rm['A2-Profile']['median_time_s']:5.2f}s (ok={rm['A2-Profile']['complete']})",
                flush=True,
            )
            if args.merge or args.only_missing:
                merge_csv_rows(csv1, res["rows"], manifest_order, ["A0", "A1", "A2-Profile"], merge=True)

        out1 = run_parallel_ordered(worker_fixed_static, tasks, workers=workers, progress_cb=prog)
        flat1 = [r for item in out1 for r in item["rows"]]
        merge_csv_rows(csv1, flat1, manifest_order, ["A0", "A1", "A2-Profile"], merge=(args.merge or args.only_missing))
        for item in out1:
            frontiers[item["instance_id"]] = item["fronts"]
        front_path.write_text(json.dumps(frontiers, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
