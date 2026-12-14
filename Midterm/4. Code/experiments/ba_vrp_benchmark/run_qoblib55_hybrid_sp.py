#!/usr/bin/env python3
"""Auxiliary Ablation (Part D): Hybrid A2-Pricing (C++17 DP, NO Bitmask Join, NO Delta-Slack)
  + Gurobi 14.0.0 WLS SP-MILP across all 55/55 IBM/ZIB QOBLIB 09-routing (`XSH-n20-k4-01..55`).

Compares on Threads=1 & identical distance/demand matrices:
  - Track 1 (from PR #52 verified CSV): `A2-Profile` default (Delta=0 pruning) & `Gurobi Track Q-L3`
  - Track 2 (LIVE): Hybrid `A2-Pricing (run_fixed_join=0, min_route_load=0)` + `Gurobi WLS Pure-Binary SP-MILP`
  - Track 3 (3-rep control): `A2-Profile --no-delta-prune (run_fixed_join=1)` on XSH-01, XSH-02, XSH-38
    contrasting Bitmask Join vs. Gurobi SP-MILP directly on the identical unpruned 25k-47k route pool.

Supports `--dry-run-ci` without `gurobipy` to verify 55/55 archive parsing, committed CSV/JSON
integrity, and live C++17 `bavrp_profile_gen_bin` unpruned `--no-delta-prune` parity on XSH-01.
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
import re
import statistics
import subprocess
import tempfile
import time
from typing import Any

import numpy as np
from scipy.sparse import coo_matrix

HERE = Path(__file__).resolve().parent
XSH_DIR = HERE / "data" / "xsh_n20_k4"
BIN_PATH = HERE / "bavrp_profile_gen_bin"
PR52_Q55_CSV = HERE / "results" / "qoblib_55_gurobi_wls_vs_a2.csv"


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


def round_half_away(val: float) -> int:
    return int(math.floor(val + 0.5))


def parse_qoblib_vrp(vrp_path: Path) -> dict[str, Any]:
    txt = vrp_path.read_text(encoding="utf-8")
    name = vrp_path.stem
    dim = cap = 0
    opt_cost = None
    coords_1b: dict[int, tuple[float, float]] = {}
    dems_1b: dict[int, int] = {}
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
            sec = ""
            continue
        if ":" in line and sec == "":
            k, _, v = line.partition(":")
            ku = k.strip().upper()
            if ku == "NAME":
                name = v.strip()
            elif ku == "COMMENT":
                m = re.search(r"Optimal cost:\s*(\d+)", v)
                if m:
                    opt_cost = int(m.group(1))
            elif ku == "DIMENSION":
                dim = int(v.strip())
            elif ku == "CAPACITY":
                cap = int(v.strip())
            continue
        if sec == "coords":
            ps = line.split()
            coords_1b[int(ps[0])] = (float(ps[1]), float(ps[2]))
        elif sec == "demands":
            ps = line.split()
            dems_1b[int(ps[0])] = int(ps[1])
    assert opt_cost is not None and dim == 21
    nn = dim
    coords = {i: coords_1b[i + 1] for i in range(nn)}
    demands = [dems_1b[i + 1] for i in range(nn)]
    dist = np.zeros((nn, nn), dtype=np.int64)
    for i in range(nn):
        xi, yi = coords[i]
        for j in range(nn):
            if i != j:
                xj, yj = coords[j]
                dist[i, j] = round_half_away(math.hypot(xi - xj, yi - yj))
    return {
        "name": name,
        "vrp_path": vrp_path,
        "n_farms": nn - 1,
        "cap": cap,
        "k": 4,
        "known_opt": opt_cost,
        "demands": demands,
        "dist": dist,
    }


def verify_cvrp(
    info: dict[str, Any],
    routes: list[list[int]],
    claimed_cost: int,
    check_cvrp_bin: Path | None = None,
) -> None:
    nf = info["n_farms"]
    cap = info["cap"]
    dist = info["dist"]
    dems = info["demands"]
    clean: list[list[int]] = []
    vis: list[int] = []
    tot = 0
    for rt in routes:
        custs = [int(x) for x in rt if 1 <= int(x) <= nf]
        if not custs:
            continue
        clean.append(custs)
        assert sum(dems[c] for c in custs) <= cap
        vis.extend(custs)
        prev = 0
        for c in custs:
            tot += int(dist[prev, c])
            prev = c
        tot += int(dist[prev, 0])
    assert len(clean) <= info["k"]
    assert len(vis) == nf and set(vis) == set(range(1, nf + 1))
    assert tot == claimed_cost == info["known_opt"]

    if check_cvrp_bin is not None and check_cvrp_bin.exists():
        lines = [f"Route #{idx}: " + " ".join(str(c) for c in cs) for idx, cs in enumerate(clean, 1)]
        lines.append(f"Cost {tot}")
        with tempfile.TemporaryDirectory() as td:
            sp = Path(td) / f"{info['name']}.sol"
            sp.write_text("\n".join(lines) + "\n", encoding="utf-8")
            proc = subprocess.run(
                [str(check_cvrp_bin), str(info["vrp_path"]), str(sp)],
                capture_output=True,
                text=True,
                check=False,
            )
            assert proc.returncode == 0 and "VALID: Solution successfully verified" in proc.stdout, proc.stdout
            assert "WARNING: Claimed cost" not in proc.stdout, proc.stdout


def build_input(info: dict[str, Any], run_fixed_join: int) -> str:
    nf = info["n_farms"]
    nn = nf + 1
    cap = info["cap"]
    k = info["k"]
    dist = info["dist"]
    lines = [
        f"{nf} 0 0 100000 {cap} {k} 0 1 0 {run_fixed_join} 100.0 10000000",
        "0",
        " ".join(str(x) for x in info["demands"]),
    ]
    for i in range(nn):
        lines.append(" ".join(str(int(dist[i, j])) for j in range(nn)))
    z = " ".join("0" for _ in range(nn))
    lines.extend([z] * (2 * nn))
    return "\n".join(lines) + "\n"


def run_a2_pricing_nodelta(info: dict[str, Any]) -> dict[str, Any]:
    payload = build_input(info, run_fixed_join=0)
    t0 = time.perf_counter()
    proc = subprocess.run([str(BIN_PATH)], input=payload, capture_output=True, text=True, check=True)
    wall_ms = (time.perf_counter() - t0) * 1000.0

    routes: list[dict[str, Any]] = []
    pricing_ms = 0.0
    total_labels = raw_routes = sky_count = complete = 0
    for ln in proc.stdout.splitlines():
        pts = ln.split()
        if not pts:
            continue
        if pts[0] == "STATS":
            total_labels = int(pts[1])
            raw_routes = int(pts[2])
            sky_count = int(pts[3])
            pricing_ms = float(pts[4])
            complete = int(pts[7])
        elif pts[0] == "ROUTE":
            routes.append(
                {
                    "mask": int(pts[2]),
                    "cost": int(pts[4]),
                    "path": [int(x) for x in pts[7 : 7 + int(pts[6])]],
                }
            )
    assert complete == 1, f"{info['name']}: incomplete pricing"
    return {
        "total_labels": total_labels,
        "raw_routes": raw_routes,
        "sky_routes_n": sky_count,
        "pricing_ms": pricing_ms,
        "pricing_wall_ms": wall_ms,
        "routes": routes,
    }


def solve_gurobi_sp(
    info: dict[str, Any],
    sky_routes: list[dict[str, Any]],
    grb_env: Any,
    gp: Any,
    GRB: Any,
    check_cvrp_bin: Path | None = None,
) -> dict[str, Any]:
    nf = info["n_farms"]
    k_max = info["k"]
    nC = len(sky_routes)

    t_build0 = time.perf_counter()
    c_vec = np.array([r["cost"] for r in sky_routes], dtype=float)
    rows_i, cols_i, vals = [], [], []
    for k_idx, r in enumerate(sky_routes):
        m = r["mask"]
        while m:
            lsb = m & -m
            fi = lsb.bit_length() - 1
            rows_i.append(fi)
            cols_i.append(k_idx)
            vals.append(1.0)
            m ^= lsb
    for k_idx in range(nC):
        rows_i.append(nf)
        cols_i.append(k_idx)
        vals.append(1.0)

    mat = coo_matrix((vals, (rows_i, cols_i)), shape=(nf + 1, nC)).tocsr()
    rhs_eq = np.ones(nf, dtype=float)
    rhs_le = np.array([float(k_max)], dtype=float)

    m = gp.Model(env=grb_env)
    m.setParam("TimeLimit", 60.0)
    m.setParam("MIPGap", 0.0)
    m.setParam("MIPGapAbs", 0.0)
    m.setParam("Threads", 1)

    x = m.addMVar(shape=nC, lb=0.0, ub=1.0, obj=c_vec, vtype=GRB.BINARY)
    m.addMConstr(mat[:nf], x, GRB.EQUAL, rhs_eq)
    m.addMConstr(mat[nf:], x, GRB.LESS_EQUAL, rhs_le)

    t_opt0 = time.perf_counter()
    m.optimize()
    grb_pure_ms = (time.perf_counter() - t_opt0) * 1000.0
    grb_total_ms = (time.perf_counter() - t_build0) * 1000.0

    assert m.Status == GRB.OPTIMAL, f"{info['name']}: status={m.Status}"
    x_sol = x.X.copy()
    nodes = int(m.NodeCount)
    m.dispose()

    chosen = [sky_routes[k] for k in range(nC) if x_sol[k] > 0.5]
    cost = int(sum(r["cost"] for r in chosen))
    verify_cvrp(info, [r["path"] for r in chosen], cost, check_cvrp_bin=check_cvrp_bin)
    return {
        "cost": cost,
        "grb_pure_ms": grb_pure_ms,
        "grb_total_ms": grb_total_ms,
        "nodes": nodes,
    }


def run_a2_join_nodelta(info: dict[str, Any]) -> dict[str, Any]:
    payload = build_input(info, run_fixed_join=1)
    proc = subprocess.run([str(BIN_PATH), "--no-delta-prune"], input=payload, capture_output=True, text=True, check=True)
    pricing_ms = join_ms = 0.0
    sky = 0
    best_cost = None
    for ln in proc.stdout.splitlines():
        pts = ln.split()
        if not pts:
            continue
        if pts[0] == "STATS":
            sky = int(pts[3])
            pricing_ms = float(pts[4])
            join_ms = float(pts[5])
        elif pts[0] == "PARETO":
            best_cost = int(pts[1])
    return {"sky": sky, "best_cost": best_cost, "pricing_ms": pricing_ms, "join_ms": join_ms, "total_ms": pricing_ms + join_ms}


def run_dry_run_ci(out_dir: Path) -> int:
    vrp_paths = sorted(XSH_DIR.glob("XSH-n20-k4-*.vrp"))
    assert len(vrp_paths) == 55, f"Expected 55 QOBLIB files, got {len(vrp_paths)}"
    infos = {parse_qoblib_vrp(vp)["name"]: parse_qoblib_vrp(vp) for vp in vrp_paths}

    csv_path = out_dir / "qoblib55_hybrid_nodelta_results.csv"
    sum_path = out_dir / "qoblib55_hybrid_summary.json"
    with csv_path.open("r", encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    assert len(rows) == 55, f"Expected 55 CSV rows, got {len(rows)}"
    assert all(r["verified_opt"] == "True" for r in rows), "Unverified row found in CSV"

    summary = json.loads(sum_path.read_text(encoding="utf-8"))
    assert summary["instances"] == 55 and summary["verified_opt_count"] == 55
    assert summary["root_node_closed_count"] == 55

    # Live binary parity check on XSH-n20-k4-01 (run_fixed_join=0 vs --no-delta-prune run_fixed_join=1)
    info01 = infos["XSH-n20-k4-01"]
    pr01 = run_a2_pricing_nodelta(info01)
    j01 = run_a2_join_nodelta(info01)
    assert pr01["sky_routes_n"] == j01["sky"] == 25120, f"Unexpected skyline count: {pr01['sky_routes_n']} vs {j01['sky']}"
    assert j01["best_cost"] == info01["known_opt"] == 646
    print(
        f"DRY-RUN-CI PASS: 55/55 QOBLIB CSV/JSON verified; live XSH-01 no-Delta parity = {pr01['sky_routes_n']} cols, OPT={j01['best_cost']}"
    )
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="55/55 QOBLIB XSH-n20-k4 No-Delta Hybrid A2-Pricing + Gurobi SP")
    parser.add_argument("--out-dir", type=Path, default=HERE / "results", help="Output directory for CSV/JSON")
    parser.add_argument("--check-cvrp-bin", type=Path, default=None, help="Optional Rust QOBLIB check_cvrp verifier")
    parser.add_argument("--dry-run-ci", action="store_true", help="Verify CSV/JSON + C++ parity without Gurobi")
    args = parser.parse_args(argv)
    out_dir = args.out_dir
    out_dir.mkdir(parents=True, exist_ok=True)

    if args.dry_run_ci:
        return run_dry_run_ci(out_dir)

    import gurobipy as gp
    from gurobipy import GRB

    pr52_map: dict[str, dict[str, str]] = {}
    with PR52_Q55_CSV.open("r", encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            pr52_map[r["instance"]] = r

    grb_env = gp.Env(empty=True)
    grb_env.setParam("OutputFlag", 0)
    grb_env.setParam("Threads", 1)
    grb_env.setParam("WLSTokenDuration", 5)
    grb_env.start()

    try:
        vrp_paths = sorted(XSH_DIR.glob("XSH-n20-k4-*.vrp"))
        assert len(vrp_paths) == 55
        rows: list[dict[str, Any]] = []
        print("=== Part D: Hybrid A2-Pricing (NO Delta-Slack) + Gurobi SP-MILP (55/55 QOBLIB, Threads=1) ===", flush=True)
        for vp in vrp_paths:
            info = parse_qoblib_vrp(vp)
            pr_res = run_a2_pricing_nodelta(info)
            sp_res = solve_gurobi_sp(
                info, pr_res["routes"], grb_env, gp, GRB, check_cvrp_bin=args.check_cvrp_bin
            )
            base = pr52_map[info["name"]]

            hyb_cpp_plus_grb_tot = pr_res["pricing_ms"] + sp_res["grb_total_ms"]
            hyb_wall_plus_grb_tot = pr_res["pricing_wall_ms"] + sp_res["grb_total_ms"]
            rows.append(
                {
                    "instance": info["name"],
                    "known_opt": info["known_opt"],
                    "delta_a2_sky": int(base["a2_sky_routes"]),
                    "delta_a2_cpp_ms": float(base["a2_cpp_total_ms"]),
                    "delta_grb_sp_total_ms": float(base["grb_sp_total_ms"]),
                    "nodelta_sky_routes": pr_res["sky_routes_n"],
                    "sky_expansion_x": round(pr_res["sky_routes_n"] / max(1, int(base["a2_sky_routes"])), 2),
                    "nodelta_total_labels": pr_res["total_labels"],
                    "nodelta_pricing_ms": round(pr_res["pricing_ms"], 2),
                    "nodelta_pricing_wall_ms": round(pr_res["pricing_wall_ms"], 2),
                    "nodelta_grb_pure_ms": round(sp_res["grb_pure_ms"], 2),
                    "nodelta_grb_total_ms": round(sp_res["grb_total_ms"], 2),
                    "nodelta_grb_nodes": sp_res["nodes"],
                    "hybrid_nodelta_ms": round(hyb_cpp_plus_grb_tot, 2),
                    "hybrid_nodelta_wall_ms": round(hyb_wall_plus_grb_tot, 2),
                    "verified_opt": sp_res["cost"] == info["known_opt"],
                }
            )

        rep_ctrl = []
        for name in ("XSH-n20-k4-01", "XSH-n20-k4-02", "XSH-n20-k4-38"):
            info = parse_qoblib_vrp(XSH_DIR / f"{name}.vrp")
            r_join = run_a2_join_nodelta(info)
            r_hyb = next(r for r in rows if r["instance"] == name)
            rep_ctrl.append(
                {
                    "instance": name,
                    "nodelta_sky_routes": r_join["sky"],
                    "a2_nodelta_join_ms": round(r_join["join_ms"], 2),
                    "a2_nodelta_total_ms": round(r_join["total_ms"], 2),
                    "grb_nodelta_pure_ms": r_hyb["nodelta_grb_pure_ms"],
                    "grb_nodelta_total_ms": r_hyb["nodelta_grb_total_ms"],
                    "grb_vs_join_speedup_x": round(r_join["join_ms"] / max(0.01, r_hyb["nodelta_grb_total_ms"]), 2),
                }
            )

        with (out_dir / "qoblib55_hybrid_nodelta_results.csv").open("w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
            w.writeheader()
            w.writerows(rows)

        summary = {
            "instances": len(rows),
            "verified_opt_count": sum(1 for r in rows if r["verified_opt"]),
            "delta_a2_sky": safe_stats([float(r["delta_a2_sky"]) for r in rows]),
            "delta_a2_cpp_ms": safe_stats([float(r["delta_a2_cpp_ms"]) for r in rows]),
            "delta_grb_sp_total_ms": safe_stats([float(r["delta_grb_sp_total_ms"]) for r in rows]),
            "nodelta_sky_routes": safe_stats([float(r["nodelta_sky_routes"]) for r in rows]),
            "sky_expansion_x": safe_stats([float(r["sky_expansion_x"]) for r in rows]),
            "nodelta_pricing_ms": safe_stats([float(r["nodelta_pricing_ms"]) for r in rows]),
            "nodelta_grb_pure_ms": safe_stats([float(r["nodelta_grb_pure_ms"]) for r in rows]),
            "nodelta_grb_total_ms": safe_stats([float(r["nodelta_grb_total_ms"]) for r in rows]),
            "hybrid_nodelta_ms": safe_stats([float(r["hybrid_nodelta_ms"]) for r in rows]),
            "root_node_closed_count": sum(1 for r in rows if r["nodelta_grb_nodes"] <= 1),
            "rep_nodelta_join_vs_gurobi": rep_ctrl,
        }
        (out_dir / "qoblib55_hybrid_summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
        print(json.dumps(summary, indent=2), flush=True)
        return 0
    finally:
        grb_env.dispose()


if __name__ == "__main__":
    raise SystemExit(main())
