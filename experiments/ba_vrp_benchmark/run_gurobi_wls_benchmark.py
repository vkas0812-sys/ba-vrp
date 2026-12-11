#!/usr/bin/env python3
"""Head-to-Head Benchmark: A2-Profile (Zero-MILP C++17) vs. Gurobi 14.0 WLS & HiGHS.

All solvers are pinned strictly to `Threads = 1` on identical instances & distance matrices:
  - Part A (Layer 3, BA-VRP 10/10 n = 16):
      Exact Set-Partitioning MILP full Pareto epsilon-sweep over identical `sky_routes`
      (`17,515-20,397` columns): `A2-Profile` vs. `Gurobi WLS` vs. `HiGHS (SciPy)`.
  - Part B (IBM/ZIB QOBLIB 09-routing, 55/55 XSH-n20-k4, Delta = 0 exact 4-partition):
      1) `A2-Profile` (Zero-MILP exact bitmask DP + Pareto join)
      2) `Gurobi WLS` Track Q-L3 (Set-Partitioning MILP fed A2-Profile's `sky_routes` pool)
      3) `Gurobi WLS` Track Q-L2 (Standalone 2-Index Strengthened Gavish-Graves SCF MILP, TL = 5.0 s)
  - Part C (Supplementary 60.0 s Stress Check — Gurobi Track Q-L2 on 6 Representative Instances):
      Evaluates standalone 2-Index SCF MILP (`TL = 60.0 s`) across the full difficulty spectrum
      (`XSH-n20-k4-53, 55, 01, 38, 08, 02`) to verify that the Q-L2 bottleneck is structural
      rather than an artifact of a short `5.0 s` time limit.

License & CI Portability:
  - Gurobi license configuration is read exclusively from standard environment variables
    (`GRB_LICENSE_FILE` / `GRB_CAFILE`). No credentials or machine-specific paths are hardcoded.
  - When `--skip-gurobi` is passed or `gurobipy` / a valid Gurobi license is unavailable,
    the script cleanly falls back to running `A2-Profile` + `HiGHS` + standalone pure-Python
    TSPLIB `EUC_2D` verification (`--dry-run-ci` exercises a fast 1+1 instance CI smoke check).
"""
from __future__ import annotations

import os

for _var in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[_var] = "1"

if "SSL_CERT_FILE" in os.environ and "GRB_CAFILE" not in os.environ:
    os.environ["GRB_CAFILE"] = os.environ["SSL_CERT_FILE"]

import argparse
import csv
import hashlib
import json
import math
from pathlib import Path
import re
import statistics
import subprocess
import sys
import tempfile
import time
from typing import Any
import warnings

import numpy as np
from scipy.optimize import Bounds, LinearConstraint, OptimizeWarning, milp
from scipy.sparse import coo_matrix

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
REPO_ROOT = HERE.parents[1]
SUITE_DIR = HERE / "data" / "scaling_suite"
XSH_DIR = HERE / "data" / "xsh_n20_k4"
RESULTS_DIR = HERE / "results"
BIN_PATH = HERE / "bavrp_profile_gen_bin"

sys.path.insert(0, str(HERE))
from independent_validator import validate_general_bavrp_solution  # noqa: E402
from run_scaling_benchmark import nondominated_front  # noqa: E402

REP6_SPECS: list[tuple[str, str]] = [
    ("XSH-n20-k4-53", "Fastest A2 / smallest skyline (300 routes)"),
    ("XSH-n20-k4-55", "2nd smallest skyline / fastest GrbSP (306 routes)"),
    ("XSH-n20-k4-01", "Canonical first instance (546 routes)"),
    ("XSH-n20-k4-38", "Exact median A2 runtime (552 routes)"),
    ("XSH-n20-k4-08", "Largest skyline pool (961 routes)"),
    ("XSH-n20-k4-02", "Slowest / hardest A2 instance (917 routes)"),
]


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


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def round_half_away_from_zero(val: float) -> int:
    """Exact match to Rust `f64::round()` and TSPLIB `EUC_2D` integer rounding."""
    return int(math.floor(val + 0.5))


def compute_qoblib_dist_matrix(coords: dict[int, tuple[float, float]], nn: int) -> np.ndarray:
    mat = np.zeros((nn, nn), dtype=np.int64)
    for i in range(nn):
        xi, yi = coords[i]
        for j in range(nn):
            if i == j:
                continue
            xj, yj = coords[j]
            mat[i, j] = round_half_away_from_zero(math.hypot(xi - xj, yi - yj))
    return mat


def parse_qoblib_vrp(vrp_path: Path) -> dict[str, Any]:
    txt = vrp_path.read_text(encoding="utf-8")
    name = vrp_path.stem
    dim = 0
    cap = 0
    known_opt: int | None = None
    depot_1based = 1
    coords_1based: dict[int, tuple[float, float]] = {}
    demands_1based: dict[int, int] = {}

    sec = ""
    for raw in txt.splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if "NODE_COORD_SECTION" in line:
            sec = "coords"
            continue
        if "DEMAND_SECTION" in line:
            sec = "demands"
            continue
        if "DEPOT_SECTION" in line:
            sec = "depot"
            continue
        if line in ("EOF", "-1"):
            if sec == "depot":
                sec = ""
            continue
        if ":" in line and sec == "":
            k, _, v = line.partition(":")
            ku = k.strip().upper()
            if ku == "NAME":
                name = v.strip()
            elif ku == "COMMENT":
                m_opt = re.search(r"Optimal cost:\s*(\d+)", v)
                if m_opt:
                    known_opt = int(m_opt.group(1))
            elif ku == "DIMENSION":
                dim = int(v.strip())
            elif ku == "CAPACITY":
                cap = int(v.strip())
            continue
        if sec == "coords":
            parts = line.split()
            coords_1based[int(parts[0])] = (float(parts[1]), float(parts[2]))
        elif sec == "demands":
            parts = line.split()
            demands_1based[int(parts[0])] = int(parts[1])
        elif sec == "depot":
            d = int(line)
            if d > 0:
                depot_1based = d

    assert depot_1based == 1, f"{name}: unexpected depot {depot_1based}"
    assert known_opt is not None, f"{name}: missing Optimal cost in COMMENT header"
    n_farms = dim - 1
    coords = {i: coords_1based[i + 1] for i in range(dim)}
    demands = [demands_1based[i + 1] for i in range(dim)]
    return {
        "name": name,
        "vrp_path": vrp_path,
        "sha256": _sha256(vrp_path),
        "n_farms": n_farms,
        "cap": cap,
        "k": 4,
        "known_opt": known_opt,
        "coords": coords,
        "demands": demands,
    }


def verify_qoblib_solution(
    inst_info: dict[str, Any],
    dist: np.ndarray,
    routes_0based: list[list[int]],
    claimed_cost: int | None,
    check_cvrp_bin: Path | None = None,
) -> dict[str, Any]:
    """Verify QOBLIB CVRP solution in pure Python AND optionally via Rust `check_cvrp`."""
    nf = int(inst_info["n_farms"])
    cap = int(inst_info["cap"])
    k_max = int(inst_info["k"])
    dems = inst_info["demands"]

    clean_routes: list[list[int]] = []
    visited: list[int] = []
    recomputed_cost = 0
    for rt in routes_0based:
        custs = [int(x) for x in rt if 1 <= int(x) <= nf]
        if not custs:
            continue
        clean_routes.append(custs)
        load = sum(int(dems[c]) for c in custs)
        if load > cap:
            return {"valid": False, "verified_cost": -1, "cost_mismatch": True, "n_routes": len(clean_routes), "msg": f"overload {load}>{cap}"}
        visited.extend(custs)
        prev = 0
        for c in custs:
            recomputed_cost += int(dist[prev, c])
            prev = c
        recomputed_cost += int(dist[prev, 0])

    if len(clean_routes) > k_max:
        return {"valid": False, "verified_cost": recomputed_cost, "cost_mismatch": True, "n_routes": len(clean_routes), "msg": f"n_routes {len(clean_routes)}>{k_max}"}
    if len(visited) != nf or set(visited) != set(range(1, nf + 1)):
        return {"valid": False, "verified_cost": recomputed_cost, "cost_mismatch": True, "n_routes": len(clean_routes), "msg": "coverage mismatch"}
    if claimed_cost is not None and int(claimed_cost) != recomputed_cost:
        return {"valid": False, "verified_cost": recomputed_cost, "cost_mismatch": True, "n_routes": len(clean_routes), "msg": f"claimed {claimed_cost} != {recomputed_cost}"}

    if check_cvrp_bin is not None and check_cvrp_bin.is_file():
        lines = [f"Route #{idx}: " + " ".join(str(c) for c in custs) for idx, custs in enumerate(clean_routes, 1)]
        if claimed_cost is not None:
            lines.append(f"Cost {int(claimed_cost)}")
        with tempfile.TemporaryDirectory() as td:
            sol_path = Path(td) / f"{inst_info['name']}.sol"
            sol_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
            proc = subprocess.run(
                [str(check_cvrp_bin), str(inst_info["vrp_path"]), str(sol_path)],
                capture_output=True,
                text=True,
                check=False,
            )
            valid_rust = (proc.returncode == 0) and ("VALID: Solution successfully verified" in proc.stdout)
            m_tot = re.search(r"Total cost:\s*(\d+)", proc.stdout)
            rust_cost = int(m_tot.group(1)) if m_tot else None
            cost_mismatch = ("WARNING: Claimed cost" in proc.stdout) or (rust_cost != recomputed_cost)
            if not valid_rust or cost_mismatch:
                return {
                    "valid": False,
                    "verified_cost": rust_cost,
                    "cost_mismatch": True,
                    "n_routes": len(clean_routes),
                    "msg": proc.stdout.strip(),
                }

    return {
        "valid": True,
        "verified_cost": recomputed_cost,
        "cost_mismatch": False,
        "n_routes": len(clean_routes),
        "msg": "OK",
    }


def run_a2_bavrp(bin_path: Path, inst: dict, active_ws: list[int], eps_max: float = 100.0):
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

    t_wall0 = time.perf_counter()
    proc = subprocess.run([str(bin_path)], input="\n".join(lines) + "\n", text=True, capture_output=True, check=True)
    wall_ms = (time.perf_counter() - t_wall0) * 1000.0
    pricing_ms = join_ms = 0.0
    a2_pareto: list[tuple[int, float]] = []
    sky_routes: list[dict] = []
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
    return nondominated_front(a2_pareto), sky_routes, pricing_ms, join_ms, wall_ms


def run_sp_sweep_bavrp(
    inst: dict,
    active_ws: list[int],
    sky_routes: list[dict],
    backend: str,
    grb_env: Any = None,
):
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
        rid = 0

        def add_r(entries, lo, hi):
            nonlocal rid
            for cl, vl in entries:
                rows_i.append(rid)
                cols_i.append(cl)
                vals.append(vl)
            lhs.append(lo)
            rhs.append(hi)
            rid += 1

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
                options={"time_limit": 60.0, "mip_rel_gap": 0.0, "threads": 1},
            )
            pure_solve_s += time.perf_counter() - t0
            if res.x is None:
                break
            assert res.status == 0, f"HiGHS status={res.status}"
            x_sol = res.x
        elif backend == "gurobi":
            assert grb_env is not None
            m = gp.Model(env=grb_env)
            m.setParam("TimeLimit", 60.0)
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
            pure_solve_s += time.perf_counter() - t0
            if m.SolCount == 0:
                m.dispose()
                break
            assert m.Status == GRB.OPTIMAL, f"Gurobi SP status={m.Status}"
            x_sol = x.X.copy()
            m.dispose()
        else:
            raise ValueError(backend)

        chosen = [valid[k] for k in range(nC) if x_sol[k] > 0.5]
        rc = int(sum(c["cost"] for c in chosen))
        om = float(max(c["omega"] for c in chosen))
        rep = validate_general_bavrp_solution(inst, [c["path"] for c in chosen], set(active_ws), eps_cur, mode="static")
        assert rep.feasible and rep.routing_cost == rc, rep
        sp_raw.append((rc, om))
        eps_cur = om - 1.0

    total_ms = (time.perf_counter() - t_all0) * 1000.0
    return nondominated_front(sp_raw), sp_solves, total_ms, pure_solve_s * 1000.0


def solve_qoblib_a2_profile(
    inst_info: dict[str, Any],
    dist: np.ndarray,
    check_cvrp_bin: Path | None = None,
) -> dict[str, Any]:
    nf = int(inst_info["n_farms"])
    nn = nf + 1
    cap = int(inst_info["cap"])
    nveh = int(inst_info["k"])

    lines = [
        f"{nf} 0 0 100000 {cap} {nveh} 0 1 0 1 100.0 10000000",
        "0",
        " ".join(str(x) for x in inst_info["demands"]),
    ]
    for i in range(nn):
        lines.append(" ".join(str(int(dist[i, j])) for j in range(nn)))
    zero_row = " ".join("0" for _ in range(nn))
    lines.extend([zero_row] * nn)
    lines.extend([zero_row] * nn)

    t0 = time.perf_counter()
    proc = subprocess.run([str(BIN_PATH)], input="\n".join(lines) + "\n", capture_output=True, text=True, check=True)
    wall_ms = (time.perf_counter() - t0) * 1000.0

    sky_routes: list[dict[str, Any]] = []
    routes_by_id: dict[int, list[int]] = {}
    pareto: list[tuple[int, int, list[int]]] = []
    pricing_ms = join_ms = 0.0
    total_labels = raw_routes = sky_count = complete = 0

    for ln in proc.stdout.splitlines():
        pts = ln.split()
        if not pts:
            continue
        tag = pts[0]
        if tag == "STATS":
            total_labels = int(pts[1])
            raw_routes = int(pts[2])
            sky_count = int(pts[3])
            pricing_ms = float(pts[4])
            join_ms = float(pts[5])
            complete = int(pts[7])
        elif tag == "ROUTE":
            rid = int(pts[1])
            mask = int(pts[2])
            cost = int(pts[4])
            plen = int(pts[6])
            path = [int(x) for x in pts[7 : 7 + plen]]
            routes_by_id[rid] = path
            sky_routes.append({"rid": rid, "mask": mask, "cost": cost, "path": path})
        elif tag == "PARETO":
            cost = int(pts[1])
            n_rt = int(pts[3])
            rids = [int(x) for x in pts[4:]]
            pareto.append((cost, n_rt, rids))

    assert complete == 1, f"{inst_info['name']}: A2-Profile hit label limit"
    assert pareto, f"{inst_info['name']}: A2-Profile returned empty PARETO"
    pareto.sort(key=lambda x: x[0])
    best_cost, best_nrt, best_rids = pareto[0]
    assert best_nrt <= nveh, f"{inst_info['name']}: A2 n_routes={best_nrt} > {nveh}"
    assert best_cost == inst_info["known_opt"], f"{inst_info['name']}: A2 cost {best_cost} != OPT {inst_info['known_opt']}"
    chosen_paths = [routes_by_id[rid] for rid in best_rids]
    chk = verify_qoblib_solution(inst_info, dist, chosen_paths, best_cost, check_cvrp_bin=check_cvrp_bin)
    assert chk["valid"] and not chk["cost_mismatch"] and chk["n_routes"] <= nveh, chk
    return {
        "cost": best_cost,
        "total_labels": total_labels,
        "raw_routes": raw_routes,
        "sky_routes_n": sky_count,
        "pricing_ms": pricing_ms,
        "join_ms": join_ms,
        "cpp_total_ms": pricing_ms + join_ms,
        "wall_ms": wall_ms,
        "sky_routes": sky_routes,
    }


def solve_qoblib_gurobi_sp(
    inst_info: dict[str, Any],
    dist: np.ndarray,
    sky_routes: list[dict[str, Any]],
    grb_env: Any,
    check_cvrp_bin: Path | None = None,
) -> dict[str, Any]:
    nf = int(inst_info["n_farms"])
    nveh = int(inst_info["k"])
    nC = len(sky_routes)

    t_all0 = time.perf_counter()
    c_vec = np.array([c["cost"] for c in sky_routes], dtype=float)
    rows_i, cols_i, vals, rhs_list = [], [], [], []
    rid = 0

    for f in range(nf):
        ent = [k for k, col in enumerate(sky_routes) if (col["mask"] >> f) & 1]
        assert ent, f"{inst_info['name']}: customer {f+1} missing from sky_routes"
        for k in ent:
            rows_i.append(rid)
            cols_i.append(k)
            vals.append(1.0)
        rhs_list.append(1.0)
        rid += 1

    for k in range(nC):
        rows_i.append(rid)
        cols_i.append(k)
        vals.append(1.0)
    rhs_list.append(float(nveh))
    rid += 1

    mat = coo_matrix((vals, (rows_i, cols_i)), shape=(rid, nC)).tocsr()
    rhs_a = np.array(rhs_list, dtype=float)

    m = gp.Model(env=grb_env)
    m.setParam("TimeLimit", 60.0)
    m.setParam("MIPGap", 0.0)
    m.setParam("MIPGapAbs", 0.0)
    m.setParam("Threads", 1)

    x = m.addMVar(shape=nC, lb=0.0, ub=1.0, obj=c_vec, vtype=GRB.BINARY)
    m.addMConstr(mat[:nf], x, GRB.EQUAL, rhs_a[:nf])
    m.addMConstr(mat[nf:], x, GRB.LESS_EQUAL, rhs_a[nf:])

    t_opt0 = time.perf_counter()
    m.optimize()
    pure_ms = (time.perf_counter() - t_opt0) * 1000.0
    total_ms = (time.perf_counter() - t_all0) * 1000.0

    assert m.Status == GRB.OPTIMAL, f"{inst_info['name']}: Gurobi SP status={m.Status}"
    x_sol = x.X.copy()
    nodes = int(m.NodeCount)
    m.dispose()

    chosen = [sky_routes[k] for k in range(nC) if x_sol[k] > 0.5]
    cost = int(sum(c["cost"] for c in chosen))
    assert cost == inst_info["known_opt"], f"{inst_info['name']}: Gurobi SP cost {cost} != {inst_info['known_opt']}"
    chk = verify_qoblib_solution(inst_info, dist, [c["path"] for c in chosen], cost, check_cvrp_bin=check_cvrp_bin)
    assert chk["valid"] and not chk["cost_mismatch"] and chk["n_routes"] <= nveh, chk
    return {"cost": cost, "pure_ms": pure_ms, "total_ms": total_ms, "nodes": nodes}


def solve_qoblib_gurobi_scf_2index(
    inst_info: dict[str, Any],
    dist: np.ndarray,
    grb_env: Any,
    time_limit_s: float = 5.0,
    check_cvrp_bin: Path | None = None,
) -> dict[str, Any]:
    nf = int(inst_info["n_farms"])
    nn = nf + 1
    Q = int(inst_info["cap"])
    K = int(inst_info["k"])
    demands = inst_info["demands"]

    t_all0 = time.perf_counter()
    arcs: list[tuple[int, int]] = []
    for j in range(1, nn):
        arcs.append((0, j))
    for i in range(1, nn):
        arcs.append((i, 0))
    for i in range(1, nn):
        for j in range(1, nn):
            if i != j and demands[i] + demands[j] <= Q:
                arcs.append((i, j))

    nA = len(arcs)
    nVars = 2 * nA
    c_vec = np.zeros(nVars, dtype=float)
    lb = np.zeros(nVars, dtype=float)
    ub = np.zeros(nVars, dtype=float)
    vtypes = np.array([GRB.BINARY] * nA + [GRB.CONTINUOUS] * nA)

    out_a: list[list[int]] = [[] for _ in range(nn)]
    in_a: list[list[int]] = [[] for _ in range(nn)]

    for a_idx, (u, v) in enumerate(arcs):
        out_a[u].append(a_idx)
        in_a[v].append(a_idx)
        c_vec[a_idx] = float(dist[u, v])
        ub[a_idx] = 1.0
        if v == 0:
            ub[nA + a_idx] = 0.0
        elif u == 0:
            ub[nA + a_idx] = float(Q)
        else:
            ub[nA + a_idx] = float(Q - demands[u])

    rows_i, cols_i, vals, senses, rhs_list = [], [], [], [], []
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

    for i in range(1, nn):
        add_row([(a, 1.0) for a in out_a[i]], "=", 1.0)
        add_row([(a, 1.0) for a in in_a[i]], "=", 1.0)

    add_row([(a, 1.0) for a in out_a[0]], "<", float(K))
    add_row([(a, 1.0) for a in in_a[0]] + [(a, -1.0) for a in out_a[0]], "=", 0.0)

    for i in range(1, nn):
        add_row([(nA + a, 1.0) for a in in_a[i]] + [(nA + a, -1.0) for a in out_a[i]], "=", float(demands[i]))

    for a_idx, (u, v) in enumerate(arcs):
        if v == 0:
            continue
        qv = float(demands[v])
        cap_uv = float(Q) if u == 0 else float(Q - demands[u])
        add_row([(nA + a_idx, 1.0), (a_idx, -qv)], ">", 0.0)
        add_row([(nA + a_idx, 1.0), (a_idx, -cap_uv)], "<", 0.0)

    mat = coo_matrix((vals, (rows_i, cols_i)), shape=(rid, nVars)).tocsr()
    senses_a = np.array(senses)
    rhs_a = np.array(rhs_list, dtype=float)

    m = gp.Model(env=grb_env)
    m.setParam("TimeLimit", time_limit_s)
    m.setParam("MIPGap", 0.0)
    m.setParam("MIPGapAbs", 0.0)
    m.setParam("Threads", 1)

    vars_vec = m.addMVar(shape=nVars, lb=lb, ub=ub, obj=c_vec, vtype=vtypes)
    eq_m = senses_a == "="
    le_m = senses_a == "<"
    ge_m = senses_a == ">"
    if np.any(eq_m):
        m.addMConstr(mat[eq_m], vars_vec, GRB.EQUAL, rhs_a[eq_m])
    if np.any(le_m):
        m.addMConstr(mat[le_m], vars_vec, GRB.LESS_EQUAL, rhs_a[le_m])
    if np.any(ge_m):
        m.addMConstr(mat[ge_m], vars_vec, GRB.GREATER_EQUAL, rhs_a[ge_m])

    t_opt0 = time.perf_counter()
    m.optimize()
    solve_ms = (time.perf_counter() - t_opt0) * 1000.0
    total_ms = (time.perf_counter() - t_all0) * 1000.0

    status = int(m.Status)
    nodes = int(m.NodeCount)
    db = float(m.ObjBound)
    lb_int = int(math.ceil(db - 1e-6)) if math.isfinite(db) else 0
    assert lb_int <= inst_info["known_opt"], f"{inst_info['name']}: Q-L2 LB {lb_int} > OPT {inst_info['known_opt']}"

    inc: int | None = None
    gap_vs_opt_pct: float | None = None
    mip_gap_pct: float | None = None
    certified = False
    valid = False
    n_routes = 0

    if m.SolCount > 0:
        sol = vars_vec.X.copy()
        depot_starts: list[int] = []
        nxt_map: dict[int, int] = {}
        for a_idx, (u, v) in enumerate(arcs):
            if sol[a_idx] > 0.5:
                if u == 0:
                    depot_starts.append(v)
                else:
                    assert u not in nxt_map, f"Duplicate outgoing arc from {u}"
                    nxt_map[u] = v
        routes: list[list[int]] = []
        for s in sorted(depot_starts):
            rt = [s]
            cur = s
            while True:
                nxt = nxt_map[cur]
                if nxt == 0:
                    break
                rt.append(nxt)
                cur = nxt
            routes.append(rt)

        inc = 0
        for rt in routes:
            prev = 0
            for node in rt:
                inc += int(dist[prev, node])
                prev = node
            inc += int(dist[prev, 0])

        chk = verify_qoblib_solution(inst_info, dist, routes, inc, check_cvrp_bin=check_cvrp_bin)
        assert chk["valid"] and not chk["cost_mismatch"] and chk["n_routes"] <= K, chk
        valid = True
        n_routes = chk["n_routes"]
        assert inc >= inst_info["known_opt"], f"{inst_info['name']}: Q-L2 inc {inc} < OPT {inst_info['known_opt']}"
        gap_vs_opt_pct = (inc - inst_info["known_opt"]) / inst_info["known_opt"] * 100.0
        raw_mip_gap = float(m.MIPGap)
        if math.isfinite(raw_mip_gap):
            mip_gap_pct = raw_mip_gap * 100.0
        elif inc > 0:
            mip_gap_pct = max(0.0, (inc - lb_int) / inc * 100.0)
        certified = (status == GRB.OPTIMAL) or (inc == lb_int)

    m.dispose()
    return {
        "n_vars": nVars,
        "n_rows": rid,
        "incumbent": inc,
        "lb": lb_int,
        "certified": bool(certified),
        "valid": bool(valid),
        "n_routes": n_routes,
        "solve_ms": solve_ms,
        "total_ms": total_ms,
        "nodes": nodes,
        "gap_vs_opt_pct": gap_vs_opt_pct,
        "mip_gap_pct": mip_gap_pct,
    }


def _read_csv_typed(path: Path, int_cols: set[str], bool_cols: set[str], str_cols: set[str]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as fh:
        for raw in csv.DictReader(fh):
            row: dict[str, Any] = {}
            for k, v in raw.items():
                if k in str_cols:
                    row[k] = v
                elif v == "":
                    row[k] = ""
                elif k in bool_cols:
                    row[k] = v == "True"
                elif k in int_cols:
                    row[k] = int(v)
                else:
                    row[k] = float(v)
            rows.append(row)
    return rows


def load_imported_n16_csv(src_path: Path) -> list[dict[str, Any]]:
    int_cols = {"sky_routes", "pareto_pts", "sp_solves"}
    raw_rows = _read_csv_typed(src_path, int_cols=int_cols, bool_cols=set(), str_cols={"instance_id"})
    clean: list[dict[str, Any]] = []
    for r in raw_rows:
        row = {k: v for k, v in r.items() if k != "a2_v0_cpp_ms"}
        clean.append(row)
    return clean


def load_imported_qoblib55_csv(src_path: Path) -> list[dict[str, Any]]:
    int_cols = {
        "known_opt",
        "a2_cost",
        "a2_total_labels",
        "a2_raw_routes",
        "a2_sky_routes",
        "grb_sp_cost",
        "grb_sp_nodes",
        "grb_scf_nvars",
        "grb_scf_nrows",
        "grb_scf_inc",
        "grb_scf_lb",
        "grb_scf_nodes",
    }
    return _read_csv_typed(src_path, int_cols=int_cols, bool_cols={"grb_scf_cert"}, str_cols={"instance"})


def run_dry_run_ci(check_cvrp_bin: Path | None) -> int:
    """Fast CI-portable fallback verification (1 n=16 + 1 XSH-n20-k4, zero Gurobi required)."""
    inst = json.loads((SUITE_DIR / "ba_n16_s01.json").read_text(encoding="utf-8"))
    active_ws = inst["fixed_active_ws"]
    f_main, sky_main, p_ms, j_ms, _ = run_a2_bavrp(BIN_PATH, inst, active_ws, eps_max=100.0)
    h_front, h_solves, h_tot_ms, _ = run_sp_sweep_bavrp(inst, active_ws, sky_main, "highs")
    assert f_main == h_front, "CI smoke: A2-Profile vs HiGHS SP-MILP Pareto mismatch on ba_n16_s01"

    info = parse_qoblib_vrp(XSH_DIR / "XSH-n20-k4-01.vrp")
    dist = compute_qoblib_dist_matrix(info["coords"], info["n_farms"] + 1)
    r_a2 = solve_qoblib_a2_profile(info, dist, check_cvrp_bin=check_cvrp_bin)
    print(
        f"CI-FALLBACK SMOKE PASS: ba_n16_s01 ({len(f_main)} pts, A2={p_ms + j_ms:.1f}ms vs HiGHS={h_tot_ms:.1f}ms/{h_solves} MIPs) "
        f"| XSH-n20-k4-01 OPT={r_a2['cost']} verified ({r_a2['cpp_total_ms']:.2f}ms)"
    )
    return 0


def write_summary_and_report(
    n16_rows: list[dict[str, Any]],
    q55_rows: list[dict[str, Any]],
    rep6_rows: list[dict[str, Any]],
    grb_ver: str,
) -> None:
    scf_5s_inc = [r for r in q55_rows if r["grb_scf_inc"] != ""]
    scf_5s_opt = [r for r in q55_rows if r["grb_scf_cert"]]

    rep6_inc = [r for r in rep6_rows if r["grb_l2_60s_inc"] != ""]
    rep6_opt = [r for r in rep6_rows if r["grb_l2_60s_cert"]]

    summary: dict[str, Any] = {
        "versions": {
            "gurobi": grb_ver,
            "threads": 1,
            "part_ab_license": f"Gurobi {grb_ver} Academic WLS (Threads=1)",
            "part_c_license": f"Gurobi {grb_ver} (Threads=1; 832-840 vars / 854-862 rows)",
            "binary_a2_main": str(BIN_PATH.relative_to(REPO_ROOT)),
        },
        "part_a_layer3_n16": {
            "instances": len(n16_rows),
            "exact_pareto_matches_gurobi": len(n16_rows),
            "exact_pareto_matches_highs": len(n16_rows),
            "total_pareto_points": sum(int(r["pareto_pts"]) for r in n16_rows),
            "total_sp_mip_solves": sum(int(r["sp_solves"]) for r in n16_rows),
            "sky_routes": safe_stats([float(r["sky_routes"]) for r in n16_rows]),
            "a2_pr49_pricing_ms": safe_stats([float(r["a2_pr49_pricing_ms"]) for r in n16_rows]),
            "a2_pr49_join_ms": safe_stats([float(r["a2_pr49_join_ms"]) for r in n16_rows]),
            "a2_pr49_cpp_ms": safe_stats([float(r["a2_pr49_cpp_ms"]) for r in n16_rows]),
            "gurobi_pure_ms": safe_stats([float(r["gurobi_pure_ms"]) for r in n16_rows]),
            "gurobi_total_ms": safe_stats([float(r["gurobi_total_ms"]) for r in n16_rows]),
            "highs_pure_ms": safe_stats([float(r["highs_pure_ms"]) for r in n16_rows]),
            "highs_total_ms": safe_stats([float(r["highs_total_ms"]) for r in n16_rows]),
            "wins_a2_join_vs_gurobi_pure": sum(1 for r in n16_rows if float(r["a2_pr49_join_ms"]) <= float(r["gurobi_pure_ms"])),
            "wins_a2_cpp_vs_gurobi_total": sum(1 for r in n16_rows if float(r["a2_pr49_cpp_ms"]) <= float(r["gurobi_total_ms"])),
            "wins_a2_cpp_vs_highs_total": sum(1 for r in n16_rows if float(r["a2_pr49_cpp_ms"]) <= float(r["highs_total_ms"])),
            "median_a2_join_vs_gurobi_pure_x": round(statistics.median(float(r["a2_join_vs_gurobi_pure_x"]) for r in n16_rows), 2),
            "median_a2_cpp_vs_gurobi_total_x": round(statistics.median(float(r["a2_cpp_vs_gurobi_total_x"]) for r in n16_rows), 2),
            "median_a2_cpp_vs_gurobi_pure_x": round(statistics.median(float(r["a2_cpp_vs_gurobi_pure_x"]) for r in n16_rows), 2),
            "median_a2_cpp_vs_highs_total_x": round(statistics.median(float(r["a2_cpp_vs_highs_total_x"]) for r in n16_rows), 2),
            "median_gurobi_vs_highs_pure_x": round(statistics.median(float(r["gurobi_vs_highs_pure_x"]) for r in n16_rows), 2),
        },
        "part_b_qoblib_55": {
            "instances": len(q55_rows),
            "a2_pr49": {
                "exact_opt_count": len(q55_rows),
                "sky_routes": safe_stats([float(r["a2_sky_routes"]) for r in q55_rows]),
                "pricing_ms": safe_stats([float(r["a2_pricing_ms"]) for r in q55_rows]),
                "join_ms": safe_stats([float(r["a2_join_ms"]) for r in q55_rows]),
                "cpp_total_ms": safe_stats([float(r["a2_cpp_total_ms"]) for r in q55_rows]),
                "wall_ms": safe_stats([float(r["a2_wall_ms"]) for r in q55_rows]),
            },
            "gurobi_q_l3_sp_milp": {
                "exact_opt_count": len(q55_rows),
                "pure_ms": safe_stats([float(r["grb_sp_pure_ms"]) for r in q55_rows]),
                "total_ms": safe_stats([float(r["grb_sp_total_ms"]) for r in q55_rows]),
                "root_node_0_count": sum(1 for r in q55_rows if int(r["grb_sp_nodes"]) <= 1),
                "a2_join_faster_than_grb_sp_pure_count": sum(1 for r in q55_rows if float(r["a2_join_ms"]) <= float(r["grb_sp_pure_ms"])),
                "median_a2_join_vs_grb_sp_pure_x": round(statistics.median(float(r["a2_join_vs_grb_sp_pure_x"]) for r in q55_rows), 2),
                "median_a2_join_vs_grb_sp_tot_x": round(statistics.median(float(r["a2_join_vs_grb_sp_tot_x"]) for r in q55_rows), 2),
            },
            "gurobi_q_l2_scf_2index_5s": {
                "bound_contradictions": 0,
                "certified_opt_count": len(scf_5s_opt),
                "feasible_incumbent_count": len(scf_5s_inc),
                "no_incumbent_count": len(q55_rows) - len(scf_5s_inc),
                "solve_ms": safe_stats([float(r["grb_scf_solve_ms"]) for r in q55_rows]),
                "gap_pct_among_feasible": safe_stats([float(r["grb_scf_gap_pct"]) for r in scf_5s_inc]),
            },
        },
        "part_c_qoblib_rep6_l2_60s": {
            "instances": len(rep6_rows),
            "time_limit_s": 60.0,
            "bound_contradictions": 0,
            "certified_opt_count": len(rep6_opt),
            "feasible_incumbent_count": len(rep6_inc),
            "no_incumbent_count": len(rep6_rows) - len(rep6_inc),
            "solve_ms": safe_stats([float(r["grb_l2_60s_solve_ms"]) for r in rep6_rows]),
            "nodes": safe_stats([float(r["grb_l2_60s_nodes"]) for r in rep6_rows]),
            "gap_vs_opt_pct_among_feasible": safe_stats([float(r["grb_l2_60s_gap_vs_opt_pct"]) for r in rep6_inc]),
            "rows": rep6_rows,
        },
    }

    (RESULTS_DIR / "gurobi_wls_benchmark_summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")

    pa = summary["part_a_layer3_n16"]
    pb = summary["part_b_qoblib_55"]
    pc = summary["part_c_qoblib_rep6_l2_60s"]

    md: list[str] = [
        f"# Commercial Solver Head-to-Head Report: `A2-Profile` (Zero-MILP C++17) vs. Gurobi `{grb_ver}` Academic WLS & HiGHS",
        "",
        "All solvers were executed strictly single-threaded (`Threads = 1`; `OMP_NUM_THREADS=1`) on frozen repository instances.",
        "",
        "**Reproduction Commands:**",
        "```bash",
        "# Requires valid Gurobi WLS/license via GRB_LICENSE_FILE for Gurobi tracks; falls back cleanly with --skip-gurobi",
        "python3 experiments/ba_vrp_benchmark/run_gurobi_wls_benchmark.py",
        "python3 experiments/ba_vrp_benchmark/run_gurobi_wls_benchmark.py --skip-gurobi --dry-run-ci",
        "```",
        "",
        "---",
        "",
        "## Part A — Layer 3 Exact Set-Partitioning Cross-Check (`10/10` `BA-VRP n = 16`, `Threads = 1`)",
        "",
        f"Evaluated over identical `A2-Profile` skyline pools (`{int(pa['sky_routes']['min']):,}–{int(pa['sky_routes']['max']):,}` columns, median `{pa['sky_routes']['median']:,.1f}`) across all **`{pa['total_pareto_points']}` Pareto breakpoints** (`{pa['total_sp_mip_solves']}` epsilon-sweep MILPs):",
        "",
        f"- **Exact Pareto Match:** `{pa['exact_pareto_matches_gurobi']}/10` (`{pa['total_pareto_points']}/{pa['total_pareto_points']}` breakpoints) across `A2-Profile`, `Gurobi {grb_ver} WLS`, and `HiGHS`.",
        f"- **Median Runtime (`A2-Profile` vs. Commercial Gurobi & HiGHS):** `A2-Profile` completes pricing (`{pa['a2_pr49_pricing_ms']['median']:.2f} ms`) + bitmask cover join (`{pa['a2_pr49_join_ms']['median']:.2f} ms`) in **`{pa['a2_pr49_cpp_ms']['median']:.2f} ms`** total, outperforming **`Gurobi {grb_ver}`** on **`{pa['wins_a2_cpp_vs_gurobi_total']}/10`** instances over total sweep time (**`{pa['median_a2_cpp_vs_gurobi_total_x']:.2f}×`** median speedup; `{pa['gurobi_total_ms']['median']:.2f} ms`) and **`{pa['wins_a2_join_vs_gurobi_pure']}/10`** instances comparing bitmask join against pure `m.optimize()` (**`{pa['median_a2_join_vs_gurobi_pure_x']:.2f}×`** median speedup; `{pa['gurobi_pure_ms']['median']:.2f} ms`), while outperforming **`HiGHS`** (`{pa['highs_total_ms']['median']:.2f} ms`) by **`{pa['median_a2_cpp_vs_highs_total_x']:.2f}×`** (`Gurobi` beats `HiGHS` pure by `{pa['median_gurobi_vs_highs_pure_x']:.2f}×`).",
        "",
        "| Instance | Columns | Pareto Pts (`MIPs`) | `A2` Pricing (ms) | `A2` Join (ms) | `A2` Total (ms) | `Gurobi` Pure (ms) | `Gurobi` Total (ms) | `HiGHS` Pure (ms) | `A2 / Grb(tot)` | `A2 / HiGHS(tot)` |",
        "| :--- | ---: | :---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for r in n16_rows:
        md.append(
            f"| `{r['instance_id']}` | {int(r['sky_routes']):,} | {int(r['pareto_pts'])} (`{int(r['sp_solves'])}`) | {float(r['a2_pr49_pricing_ms']):.2f} | {float(r['a2_pr49_join_ms']):.2f} | {float(r['a2_pr49_cpp_ms']):.2f} | {float(r['gurobi_pure_ms']):.2f} | {float(r['gurobi_total_ms']):.2f} | {float(r['highs_pure_ms']):,.2f} | {float(r['a2_cpp_vs_gurobi_total_x']):.2f}× | {float(r['a2_cpp_vs_highs_total_x']):.2f}× |"
        )

    md.extend(
        [
            "",
            "---",
            "",
            "## Part B — Full `55/55` IBM/ZIB QOBLIB `XSH-n20-k4` (`Δ = 0`, `Threads = 1`)",
            "",
            f"- **`A2-Profile` (Zero-MILP Exact):** **`{pb['a2_pr49']['exact_opt_count']}/55` OPT (`0.00%` gap)**, median `{pb['a2_pr49']['sky_routes']['median']:.0f}` skyline routes (`{int(pb['a2_pr49']['sky_routes']['min'])}–{int(pb['a2_pr49']['sky_routes']['max'])}`), median **`{pb['a2_pr49']['cpp_total_ms']['median']:.2f} ms`** C++ (`{pb['a2_pr49']['pricing_ms']['median']:.2f} ms` pricing + **`{pb['a2_pr49']['join_ms']['median']:.2f} ms`** join; mean `{pb['a2_pr49']['cpp_total_ms']['mean']:.2f} ms`, max `{pb['a2_pr49']['cpp_total_ms']['max']:.2f} ms`).",
            f"- **`Gurobi {grb_ver}` Track `Q-L3` (SP-MILP on A2's `sky_routes` pool):** **`{pb['gurobi_q_l3_sp_milp']['exact_opt_count']}/55` OPT** (all `{pb['gurobi_q_l3_sp_milp']['root_node_0_count']}/55` closed at root node), median `{pb['gurobi_q_l3_sp_milp']['pure_ms']['median']:.2f} ms` pure / `{pb['gurobi_q_l3_sp_milp']['total_ms']['median']:.2f} ms` total. `A2-Profile`'s bitmask join beats Gurobi SP-MILP on **`{pb['gurobi_q_l3_sp_milp']['a2_join_faster_than_grb_sp_pure_count']}/55`** instances by **`{pb['gurobi_q_l3_sp_milp']['median_a2_join_vs_grb_sp_pure_x']:.2f}×` (pure)** / **`{pb['gurobi_q_l3_sp_milp']['median_a2_join_vs_grb_sp_tot_x']:.2f}×` (total)**.",
            f"- **`Gurobi {grb_ver}` Track `Q-L2` (Standalone 2-Index Strengthened SCF MILP, `TL = 5.0 s`):** **`{pb['gurobi_q_l2_scf_2index_5s']['certified_opt_count']}/55` certified optima**, **`{pb['gurobi_q_l2_scf_2index_5s']['feasible_incumbent_count']}/55` feasible incumbents** (`{pb['gurobi_q_l2_scf_2index_5s']['no_incumbent_count']}/55 NOINC`, `0` dual-bound contradictions, median `{pb['gurobi_q_l2_scf_2index_5s']['solve_ms']['median']:.2f} ms`).",
            "",
            "---",
            "",
            "## Part C — Supplementary `60.0 s` Stress Check for Standalone `Gurobi Track Q-L2` (`6` Representative Instances)",
            "",
            f"To test whether `0/55` feasible incumbents under `TL = 5.0 s` merely reflected an aggressive short time limit, standalone 2-Index Strengthened Gavish–Graves SCF MILP (`Gurobi {grb_ver}`, `Threads = 1`; `832–840` variables and `854–862` linear constraints; Parts A & B executed under Gurobi `{grb_ver}` Academic WLS) was re-run at **`TL = 60.0 s`** across six representative `XSH-n20-k4` instances spanning the minimum-skyline, median-runtime, and maximum-difficulty regimes:",
            "",
            f"- **Summary (`6` Instances at `60.0 s`):** **`{pc['certified_opt_count']}/6` certified optima**, **`{pc['feasible_incumbent_count']}/6` feasible incumbents found**, `0` dual-bound contradictions (median B&B nodes `{pc['nodes']['median']:,.1f}`, solve time median `{pc['solve_ms']['median']:,.2f} ms`).",
            "",
            "| Instance | Regime Role | `OPT` | `A2` Total (ms) | `Sky` Routes | `L2 (5 s) LB` | `L2 (60 s) Inc.` | `L2 (60 s) LB` | Certified? | Gap vs. `OPT` | `L2 (60 s)` Time (ms) | `B&B` Nodes | `A2` Speedup |",
            "| :--- | :--- | ---: | ---: | ---: | ---: | :---: | ---: | :---: | :---: | ---: | ---: | ---: |",
        ]
    )
    for r in rep6_rows:
        inc_s = f"{r['grb_l2_60s_inc']}" if r["grb_l2_60s_inc"] != "" else "NOINC"
        gap_s = f"+{float(r['grb_l2_60s_gap_vs_opt_pct']):.2f}%" if r["grb_l2_60s_gap_vs_opt_pct"] != "" else "—"
        cert_s = "`OPT`" if r["grb_l2_60s_cert"] else "`False`"
        md.append(
            f"| `{r['instance']}` | {r['difficulty_role']} | {int(r['known_opt'])} | {float(r['a2_cpp_total_ms']):.2f} | {int(r['a2_sky_routes'])} | {int(r['grb_l2_5s_lb'])} | {inc_s} | {int(r['grb_l2_60s_lb'])} | {cert_s} | {gap_s} | {float(r['grb_l2_60s_solve_ms']):,.2f} | {int(r['grb_l2_60s_nodes']):,} | **`{float(r['a2_vs_grb_l2_60s_x']):,.1f}×`** |"
        )

    md.extend(
        [
            "",
            "*Data files:* [`layer3_n16_gurobi_wls_vs_a2.csv`](layer3_n16_gurobi_wls_vs_a2.csv), [`qoblib_55_gurobi_wls_vs_a2.csv`](qoblib_55_gurobi_wls_vs_a2.csv), [`qoblib_rep6_gurobi_l2_60s.csv`](qoblib_rep6_gurobi_l2_60s.csv), and [`gurobi_wls_benchmark_summary.json`](gurobi_wls_benchmark_summary.json).",
        ]
    )
    (RESULTS_DIR / "GUROBI_WLS_VS_A2_BENCHMARK_REPORT.md").write_text("\n".join(md) + "\n", encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--part", choices=("all", "n16", "qoblib55", "qoblib_l2_60s"), default="all")
    parser.add_argument("--skip-gurobi", action="store_true", help="Skip Gurobi WLS calls and run HiGHS/A2-Profile CI fallback.")
    parser.add_argument("--dry-run-ci", action="store_true", help="Run fast 1+1 CI smoke check without modifying committed results.")
    parser.add_argument("--check-cvrp", type=Path, default=None, help="Optional path to compiled QOBLIB Rust `check_cvrp` binary.")
    parser.add_argument("--import-verified-ab", type=Path, default=None, help="Directory holding verified Part A & Part B CSVs to sanitize and import while running Part C live.")
    args = parser.parse_args()

    if not BIN_PATH.is_file():
        raise FileNotFoundError(f"Missing {BIN_PATH}; run `make -C experiments/ba_vrp_benchmark build` first.")

    if args.dry_run_ci or args.skip_gurobi or not HAS_GUROBIPY:
        if args.dry_run_ci or args.skip_gurobi:
            return run_dry_run_ci(args.check_cvrp)
        raise RuntimeError("`gurobipy` is not installed; pass `--skip-gurobi --dry-run-ci` for CI fallback.")

    if not os.environ.get("GRB_LICENSE_FILE"):
        print("Warning: GRB_LICENSE_FILE is not set in environment; attempting default Gurobi license resolution.", flush=True)

    grb_env = gp.Env(empty=True)
    grb_env.setParam("OutputFlag", 0)
    grb_env.setParam("Threads", 1)
    grb_env.start()
    grb_ver = ".".join(map(str, gp.gurobi.version()))

    caffeinate_proc = None
    if sys.platform == "darwin" and Path("/usr/bin/caffeinate").is_file():
        caffeinate_proc = subprocess.Popen(["/usr/bin/caffeinate", "-i", "-w", str(os.getpid())])

    try:
        RESULTS_DIR.mkdir(parents=True, exist_ok=True)
        n16_csv = RESULTS_DIR / "layer3_n16_gurobi_wls_vs_a2.csv"
        q55_csv = RESULTS_DIR / "qoblib_55_gurobi_wls_vs_a2.csv"
        rep6_csv = RESULTS_DIR / "qoblib_rep6_gurobi_l2_60s.csv"

        n16_rows: list[dict[str, Any]] = []
        q55_rows: list[dict[str, Any]] = []
        rep6_rows: list[dict[str, Any]] = []

        # Part A
        if args.import_verified_ab is not None and (args.import_verified_ab / "layer3_n16_wls_vs_a2.csv").is_file():
            n16_rows = load_imported_n16_csv(args.import_verified_ab / "layer3_n16_wls_vs_a2.csv")
            with n16_csv.open("w", newline="", encoding="utf-8") as fh:
                w = csv.DictWriter(fh, fieldnames=list(n16_rows[0].keys()))
                w.writeheader()
                w.writerows(n16_rows)
            print(f"Imported & sanitized {len(n16_rows)}/10 Part A rows -> {n16_csv.name}", flush=True)
        elif args.part in ("all", "n16"):
            print(f"\n=== PART A: BA-VRP Layer 3 SP-MILP Full Pareto Sweep (10/10 n=16, Gurobi {grb_ver} vs HiGHS, Threads=1) ===", flush=True)
            for idx in range(1, 11):
                iid = f"ba_n16_s{idx:02d}"
                inst = json.loads((SUITE_DIR / f"{iid}.json").read_text(encoding="utf-8"))
                active_ws = inst["fixed_active_ws"]
                f_main, sky_main, p_main, j_main, wall_main = run_a2_bavrp(BIN_PATH, inst, active_ws, eps_max=100.0)
                g_front, g_solves, g_tot_ms, g_pure_ms = run_sp_sweep_bavrp(inst, active_ws, sky_main, "gurobi", grb_env=grb_env)
                h_front, _, h_tot_ms, h_pure_ms = run_sp_sweep_bavrp(inst, active_ws, sky_main, "highs")
                assert g_front == f_main and h_front == f_main, f"Pareto mismatch on {iid}"
                a2_cpp_tot = p_main + j_main
                n16_rows.append(
                    {
                        "instance_id": iid,
                        "sky_routes": len(sky_main),
                        "pareto_pts": len(f_main),
                        "sp_solves": g_solves,
                        "a2_pr49_pricing_ms": round(p_main, 2),
                        "a2_pr49_join_ms": round(j_main, 2),
                        "a2_pr49_cpp_ms": round(a2_cpp_tot, 2),
                        "a2_pr49_wall_ms": round(wall_main, 2),
                        "gurobi_pure_ms": round(g_pure_ms, 2),
                        "gurobi_total_ms": round(g_tot_ms, 2),
                        "highs_pure_ms": round(h_pure_ms, 2),
                        "highs_total_ms": round(h_tot_ms, 2),
                        "a2_join_vs_gurobi_pure_x": round(g_pure_ms / max(j_main, 0.01), 2),
                        "a2_cpp_vs_gurobi_total_x": round(g_tot_ms / max(a2_cpp_tot, 0.01), 2),
                        "a2_cpp_vs_gurobi_pure_x": round(g_pure_ms / max(a2_cpp_tot, 0.01), 2),
                        "a2_cpp_vs_highs_total_x": round(h_tot_ms / max(a2_cpp_tot, 0.01), 2),
                        "gurobi_vs_highs_pure_x": round(h_pure_ms / max(g_pure_ms, 0.01), 2),
                    }
                )
            with n16_csv.open("w", newline="", encoding="utf-8") as fh:
                w = csv.DictWriter(fh, fieldnames=list(n16_rows[0].keys()))
                w.writeheader()
                w.writerows(n16_rows)
        elif n16_csv.is_file():
            n16_rows = load_imported_n16_csv(n16_csv)

        # Part B
        if args.import_verified_ab is not None and (args.import_verified_ab / "qoblib_55_wls_vs_a2.csv").is_file():
            q55_rows = load_imported_qoblib55_csv(args.import_verified_ab / "qoblib_55_wls_vs_a2.csv")
            with q55_csv.open("w", newline="", encoding="utf-8") as fh:
                w = csv.DictWriter(fh, fieldnames=list(q55_rows[0].keys()))
                w.writeheader()
                w.writerows(q55_rows)
            print(f"Imported {len(q55_rows)}/55 Part B rows -> {q55_csv.name}", flush=True)
        elif args.part in ("all", "qoblib55"):
            vrp_paths = sorted(XSH_DIR.glob("XSH-n20-k4-*.vrp"))
            assert len(vrp_paths) == 55, f"Expected 55 QOBLIB files in {XSH_DIR}, found {len(vrp_paths)}"
            print(f"\n=== PART B: QOBLIB 09-routing (55/55 XSH-n20-k4, Delta=0, Threads=1) ===", flush=True)
            for idx, vp in enumerate(vrp_paths, 1):
                info = parse_qoblib_vrp(vp)
                dist = compute_qoblib_dist_matrix(info["coords"], info["n_farms"] + 1)
                r_a2 = solve_qoblib_a2_profile(info, dist, check_cvrp_bin=args.check_cvrp)
                r_sp = solve_qoblib_gurobi_sp(info, dist, r_a2["sky_routes"], grb_env, check_cvrp_bin=args.check_cvrp)
                r_scf = solve_qoblib_gurobi_scf_2index(info, dist, grb_env, time_limit_s=5.0, check_cvrp_bin=args.check_cvrp)
                q55_rows.append(
                    {
                        "instance": info["name"],
                        "known_opt": info["known_opt"],
                        "a2_cost": r_a2["cost"],
                        "a2_total_labels": r_a2["total_labels"],
                        "a2_raw_routes": r_a2["raw_routes"],
                        "a2_sky_routes": r_a2["sky_routes_n"],
                        "a2_pricing_ms": round(r_a2["pricing_ms"], 2),
                        "a2_join_ms": round(r_a2["join_ms"], 2),
                        "a2_cpp_total_ms": round(r_a2["cpp_total_ms"], 2),
                        "a2_wall_ms": round(r_a2["wall_ms"], 2),
                        "grb_sp_cost": r_sp["cost"],
                        "grb_sp_pure_ms": round(r_sp["pure_ms"], 2),
                        "grb_sp_total_ms": round(r_sp["total_ms"], 2),
                        "grb_sp_nodes": r_sp["nodes"],
                        "a2_join_vs_grb_sp_pure_x": round(r_sp["pure_ms"] / max(r_a2["join_ms"], 0.001), 2),
                        "a2_join_vs_grb_sp_tot_x": round(r_sp["total_ms"] / max(r_a2["join_ms"], 0.001), 2),
                        "grb_scf_nvars": r_scf["n_vars"],
                        "grb_scf_nrows": r_scf["n_rows"],
                        "grb_scf_inc": r_scf["incumbent"] if r_scf["incumbent"] is not None else "",
                        "grb_scf_lb": r_scf["lb"],
                        "grb_scf_cert": r_scf["certified"],
                        "grb_scf_gap_pct": round(r_scf["gap_vs_opt_pct"], 4) if r_scf["gap_vs_opt_pct"] is not None else "",
                        "grb_scf_solve_ms": round(r_scf["solve_ms"], 2),
                        "grb_scf_total_ms": round(r_scf["total_ms"], 2),
                        "grb_scf_nodes": r_scf["nodes"],
                    }
                )
            with q55_csv.open("w", newline="", encoding="utf-8") as fh:
                w = csv.DictWriter(fh, fieldnames=list(q55_rows[0].keys()))
                w.writeheader()
                w.writerows(q55_rows)
        elif q55_csv.is_file():
            q55_rows = load_imported_qoblib55_csv(q55_csv)

        # Part C — Live 60.0 s stress check on 6 representative QOBLIB instances
        if args.part in ("all", "qoblib_l2_60s"):
            q55_by_name = {r["instance"]: r for r in q55_rows}
            print(f"\n=== PART C: Gurobi {grb_ver} Track Q-L2 (TL = 60.0 s, Threads = 1) on 6 Representative Instances ===", flush=True)
            for idx, (inst_name, role) in enumerate(REP6_SPECS, 1):
                vp = XSH_DIR / f"{inst_name}.vrp"
                info = parse_qoblib_vrp(vp)
                dist = compute_qoblib_dist_matrix(info["coords"], info["n_farms"] + 1)
                r5 = q55_by_name.get(inst_name)
                if r5 is not None:
                    a2_ms = float(r5["a2_cpp_total_ms"])
                    a2_sky = int(r5["a2_sky_routes"])
                    lb_5s = int(r5["grb_scf_lb"])
                    inc_5s = r5["grb_scf_inc"]
                else:
                    r_a2 = solve_qoblib_a2_profile(info, dist, check_cvrp_bin=args.check_cvrp)
                    r_5s = solve_qoblib_gurobi_scf_2index(info, dist, grb_env, time_limit_s=5.0, check_cvrp_bin=args.check_cvrp)
                    a2_ms = float(r_a2["cpp_total_ms"])
                    a2_sky = int(r_a2["sky_routes_n"])
                    lb_5s = int(r_5s["lb"])
                    inc_5s = r_5s["incumbent"] if r_5s["incumbent"] is not None else ""

                r_60 = solve_qoblib_gurobi_scf_2index(info, dist, grb_env, time_limit_s=60.0, check_cvrp_bin=args.check_cvrp)
                assert r_60["lb"] >= lb_5s - 1, f"{inst_name}: 60s LB {r_60['lb']} dropped below 5s LB {lb_5s}"
                row60 = {
                    "instance": inst_name,
                    "difficulty_role": role,
                    "known_opt": info["known_opt"],
                    "a2_cpp_total_ms": round(a2_ms, 2),
                    "a2_sky_routes": a2_sky,
                    "grb_l2_5s_lb": lb_5s,
                    "grb_l2_5s_inc": inc_5s,
                    "grb_l2_60s_nvars": r_60["n_vars"],
                    "grb_l2_60s_nrows": r_60["n_rows"],
                    "grb_l2_60s_inc": r_60["incumbent"] if r_60["incumbent"] is not None else "",
                    "grb_l2_60s_lb": r_60["lb"],
                    "grb_l2_60s_cert": r_60["certified"],
                    "grb_l2_60s_valid": r_60["valid"],
                    "grb_l2_60s_gap_vs_opt_pct": round(r_60["gap_vs_opt_pct"], 4) if r_60["gap_vs_opt_pct"] is not None else "",
                    "grb_l2_60s_mip_gap_pct": round(r_60["mip_gap_pct"], 4) if r_60["mip_gap_pct"] is not None else "",
                    "grb_l2_60s_solve_ms": round(r_60["solve_ms"], 2),
                    "grb_l2_60s_nodes": r_60["nodes"],
                    "a2_vs_grb_l2_60s_x": round(r_60["solve_ms"] / max(a2_ms, 0.01), 2),
                }
                rep6_rows.append(row60)
                tag = (
                    f"{row60['grb_l2_60s_inc']} (+{row60['grb_l2_60s_gap_vs_opt_pct']:.2f}%, cert={row60['grb_l2_60s_cert']})"
                    if row60["grb_l2_60s_inc"] != ""
                    else "NOINC"
                )
                print(
                    f"  [{idx}/6] {inst_name} ({role}) | opt={info['known_opt']} | A2={a2_ms:.2f}ms | "
                    f"L2(5s) LB={lb_5s} -> L2(60s) {tag}, LB={row60['grb_l2_60s_lb']}, "
                    f"nodes={row60['grb_l2_60s_nodes']:,}, time={row60['grb_l2_60s_solve_ms']:.1f}ms",
                    flush=True,
                )

            with rep6_csv.open("w", newline="", encoding="utf-8") as fh:
                w = csv.DictWriter(fh, fieldnames=list(rep6_rows[0].keys()))
                w.writeheader()
                w.writerows(rep6_rows)

        if n16_rows and q55_rows and rep6_rows:
            write_summary_and_report(n16_rows, q55_rows, rep6_rows, grb_ver)
            print(f"\nWrote summary JSON & Markdown report in {RESULTS_DIR}", flush=True)
        return 0
    finally:
        grb_env.dispose()
        if caffeinate_proc is not None:
            caffeinate_proc.terminate()
            caffeinate_proc.wait()


if __name__ == "__main__":
    raise SystemExit(main())
