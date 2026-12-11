#!/usr/bin/env python3
"""Reproducible IBM/ZIB QOBLIB XSH-n20-k4 (55/55) Benchmark & SplitMix64Hash / Delta-Slack Ablation.

Audits every archived CC-BY-4.0 QOBLIB `XSH-n20-k4-01..55.vrp` instance inside
`experiments/ba_vrp_benchmark/data/xsh_n20_k4/` on single-core C++17 `bavrp_profile_gen_bin`:

  - Part A (4-way single-core ablation on XSH-01 & XSH-02, 20.0 s timeout):
      B0_Baseline   : `--no-splitmix --no-delta-prune`
      B1_SplitMix64 : `--no-delta-prune`
      B2_DeltaSlack : `--no-splitmix`
      B3_Both       : default production binary (SplitMix64Hash + exact fleet-slack Delta pruning)

  - Part B (Full 55/55 sequential single-core QOBLIB XSH-n20-k4 certification):
      Solves all 55 instances (`B3_Full55`) and verifies 100% of solutions with a
      standalone zero-solver-dependency TSPLIB EUC_2D CVRP verifier against the
      published Queiroga & Uchoa (2024) optimal costs (0.00% gap), while also
      recording subset statistics for `XSH-n20-k4-01..20`.

Outputs:
  - experiments/ba_vrp_benchmark/results/qoblib_xsh20_ablation_summary.json
  - experiments/ba_vrp_benchmark/results/qoblib_xsh20_runs.csv
  - experiments/ba_vrp_benchmark/results/QOBLIB_XSH20_ABLATION_REPORT.md
"""
from __future__ import annotations

import csv
import hashlib
import json
import math
import os
from pathlib import Path
import re
import statistics
import subprocess
import time
from typing import Any

HERE = Path(__file__).resolve().parent
DATA_DIR = HERE / "data" / "xsh_n20_k4"
RESULTS_DIR = HERE / "results"
BIN_PATH = HERE / "bavrp_profile_gen_bin"

ABLATION_TIMEOUT_S = 20.0
ABLATION_INSTANCES = ("XSH-n20-k4-01", "XSH-n20-k4-02")
ABLATION_MODES: list[tuple[str, list[str]]] = [
    ("B0_Baseline", ["--no-splitmix", "--no-delta-prune"]),
    ("B1_SplitMix64", ["--no-delta-prune"]),
    ("B2_DeltaSlack", ["--no-splitmix"]),
    ("B3_Both", []),
]


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def parse_xsh_vrp(vrp_path: Path) -> dict[str, Any]:
    text = vrp_path.read_text(encoding="utf-8")
    name = vrp_path.stem
    opt_cost: int | None = None
    cap = 0
    coords: dict[int, tuple[float, float]] = {}
    demands: dict[int, int] = {}
    sec = ""

    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        if line.startswith("NAME"):
            name = line.split(":", 1)[1].strip()
        elif line.startswith("COMMENT"):
            m = re.search(r"Optimal cost:\s*(\d+)", line)
            if m:
                opt_cost = int(m.group(1))
        elif line.startswith("CAPACITY"):
            cap = int(line.split(":", 1)[1].strip())
        elif "NODE_COORD_SECTION" in line:
            sec = "coords"
        elif "DEMAND_SECTION" in line:
            sec = "demands"
        elif "DEPOT_SECTION" in line:
            sec = "depot"
        elif line in ("EOF", "-1"):
            sec = ""
        elif sec == "coords":
            parts = line.split()
            coords[int(parts[0]) - 1] = (float(parts[1]), float(parts[2]))
        elif sec == "demands":
            parts = line.split()
            demands[int(parts[0]) - 1] = int(parts[1])

    nn = len(coords)
    nf = nn - 1
    if opt_cost is None or nf != 20 or cap <= 0:
        raise ValueError(f"Malformed XSH file {vrp_path}: nf={nf}, cap={cap}, opt={opt_cost}")

    demand_list = [demands[i] for i in range(nn)]
    dist = [[0] * nn for _ in range(nn)]
    for i in range(nn):
        xi, yi = coords[i]
        for j in range(nn):
            if i != j:
                xj, yj = coords[j]
                dist[i][j] = int(math.floor(math.hypot(xi - xj, yi - yj) + 0.5))

    return {
        "name": name,
        "file": vrp_path.name,
        "sha256": _sha256(vrp_path),
        "n_farms": nf,
        "n_vehicles": 4,
        "capacity": cap,
        "total_demand": sum(demand_list),
        "published_opt_cost": opt_cost,
        "demands": demand_list,
        "dist": dist,
    }


def build_solver_input(inst: dict[str, Any]) -> str:
    nf = inst["n_farms"]
    nn = nf + 1
    cap = inst["capacity"]
    k = inst["n_vehicles"]
    lines = [
        f"{nf} 0 0 100000 {cap} {k} 0 1 0 1 100.0 0",
        "0",
        " ".join(map(str, inst["demands"])),
    ]
    for row in inst["dist"]:
        lines.append(" ".join(map(str, row)))
    for row in inst["dist"]:
        lines.append(" ".join(map(str, row)))
    zero_row = " ".join(["0"] * nn)
    lines.extend([zero_row] * nn)
    return "\n".join(lines) + "\n"


def verify_cvrp_solution(
    inst: dict[str, Any], routes: list[list[int]], reported_cost: int
) -> tuple[bool, int, str]:
    """Independent pure-Python TSPLIB EUC_2D CVRP solution check."""
    nf = inst["n_farms"]
    cap = inst["capacity"]
    dist = inst["dist"]
    dems = inst["demands"]

    if len(routes) > inst["n_vehicles"]:
        return False, -1, f"route_count {len(routes)} > {inst['n_vehicles']}"

    visited: list[int] = []
    recomputed_cost = 0
    for r_idx, path in enumerate(routes):
        if len(path) < 3 or path[0] != 0 or path[-1] != 0:
            return False, -1, f"route {r_idx} invalid depot endpoints: {path}"
        r_load = 0
        for u in path[1:-1]:
            if u < 1 or u > nf:
                return False, -1, f"route {r_idx} invalid node {u}"
            visited.append(u)
            r_load += dems[u]
        if r_load > cap:
            return False, -1, f"route {r_idx} overload {r_load} > {cap}"
        for a, b in zip(path[:-1], path[1:]):
            recomputed_cost += dist[a][b]

    if len(visited) != nf or set(visited) != set(range(1, nf + 1)):
        return False, recomputed_cost, f"coverage mismatch: {sorted(visited)}"
    if recomputed_cost != reported_cost:
        return False, recomputed_cost, f"cost drift: recomputed={recomputed_cost} != solver={reported_cost}"
    if recomputed_cost != inst["published_opt_cost"]:
        return (
            False,
            recomputed_cost,
            f"suboptimal vs published Queiroga & Uchoa opt: {recomputed_cost} != {inst['published_opt_cost']}",
        )
    return True, recomputed_cost, "OK"


def run_single(inst: dict[str, Any], mode_name: str, flags: list[str], timeout_s: float) -> dict[str, Any]:
    payload = build_solver_input(inst)
    env = dict(os.environ)
    env["OMP_NUM_THREADS"] = "1"
    env["OPENBLAS_NUM_THREADS"] = "1"
    env["MKL_NUM_THREADS"] = "1"

    t0 = time.perf_counter()
    try:
        proc = subprocess.run(
            [str(BIN_PATH), *flags],
            input=payload,
            text=True,
            capture_output=True,
            timeout=timeout_s,
            env=env,
            check=True,
        )
    except subprocess.TimeoutExpired:
        wall_ms = (time.perf_counter() - t0) * 1000.0
        return {
            "mode": mode_name,
            "flags": " ".join(flags) if flags else "(default)",
            "instance": inst["name"],
            "file": inst["file"],
            "sha256": inst["sha256"],
            "capacity": inst["capacity"],
            "total_demand": inst["total_demand"],
            "delta_slack": inst["n_vehicles"] * inst["capacity"] - inst["total_demand"],
            "published_opt": inst["published_opt_cost"],
            "status": "timeout",
            "wall_ms": round(wall_ms, 2),
            "total_ms": round(wall_ms, 2),
            "pricing_ms": None,
            "join_ms": None,
            "skyline_routes": None,
            "total_labels": None,
            "opt_cost": None,
            "n_routes_used": None,
            "verified": False,
        }

    wall_ms = (time.perf_counter() - t0) * 1000.0
    stats: list[str] = []
    pareto_rows: list[tuple[int, int, list[int]]] = []
    routes_by_id: dict[int, list[int]] = {}
    for line in proc.stdout.splitlines():
        if line.startswith("STATS "):
            stats = line.split()
        elif line.startswith("PARETO "):
            parts = line.split()
            cost_val = int(parts[1])
            n_r = int(parts[3])
            rids = [int(x) for x in parts[4 : 4 + n_r]]
            pareto_rows.append((cost_val, n_r, rids))
        elif line.startswith("ROUTE "):
            parts = line.split()
            rid = int(parts[1])
            plen = int(parts[6])
            path = [int(x) for x in parts[7 : 7 + plen]]
            routes_by_id[rid] = path

    if not stats or not pareto_rows:
        raise RuntimeError(f"Unexpected solver output for {inst['name']} ({mode_name}): {proc.stdout[:300]}")

    total_labels = int(stats[1])
    skyline_routes = int(stats[3])
    pricing_ms = float(stats[4])
    join_ms = float(stats[5])
    complete_flag = int(stats[7])

    best_cost, best_nr, best_rids = min(pareto_rows, key=lambda x: x[0])
    sel_routes = [routes_by_id[rid] for rid in best_rids]
    ok, _recomp, msg = verify_cvrp_solution(inst, sel_routes, best_cost)
    if complete_flag != 1 or not ok:
        raise AssertionError(f"Verification failed on {inst['name']} ({mode_name}): complete={complete_flag}, msg={msg}")

    return {
        "mode": mode_name,
        "flags": " ".join(flags) if flags else "(default)",
        "instance": inst["name"],
        "file": inst["file"],
        "sha256": inst["sha256"],
        "capacity": inst["capacity"],
        "total_demand": inst["total_demand"],
        "delta_slack": inst["n_vehicles"] * inst["capacity"] - inst["total_demand"],
        "published_opt": inst["published_opt_cost"],
        "status": "completed",
        "wall_ms": round(wall_ms, 2),
        "total_ms": round(pricing_ms + join_ms, 2),
        "pricing_ms": round(pricing_ms, 2),
        "join_ms": round(join_ms, 2),
        "skyline_routes": skyline_routes,
        "total_labels": total_labels,
        "opt_cost": best_cost,
        "n_routes_used": best_nr,
        "verified": ok,
    }


def main() -> None:
    if not BIN_PATH.exists():
        raise FileNotFoundError(f"Missing binary {BIN_PATH}; run `make build` first.")
    vrp_files = sorted(DATA_DIR.glob("XSH-n20-k4-*.vrp"))
    if len(vrp_files) != 55:
        raise RuntimeError(f"Expected 55 QOBLIB XSH-n20-k4 files in {DATA_DIR}, found {len(vrp_files)}")

    instances = [parse_xsh_vrp(p) for p in vrp_files]
    by_name = {inst["name"]: inst for inst in instances}

    ablation_rows: list[dict[str, Any]] = []
    print("=== Part A: 4-Way Single-Core Ablation (XSH-01, XSH-02; 20.0 s timeout) ===")
    for target_name in ABLATION_INSTANCES:
        inst = by_name[target_name]
        for mode_name, flags in ABLATION_MODES:
            row = run_single(inst, mode_name, flags, timeout_s=ABLATION_TIMEOUT_S)
            ablation_rows.append(row)
            if row["status"] == "completed":
                print(
                    f"  {target_name} | {mode_name:14s} | total={row['total_ms']:8.2f} ms "
                    f"(price={row['pricing_ms']:8.2f}, join={row['join_ms']:7.2f}) "
                    f"| sky={row['skyline_routes']:6d} | opt={row['opt_cost']} verified={row['verified']}"
                )
            else:
                print(f"  {target_name} | {mode_name:14s} | TIMEOUT (> {ABLATION_TIMEOUT_S:.0f} s)")

    full55_rows: list[dict[str, Any]] = []
    print("\n=== Part B: Full 55/55 Sequential Single-Core Certification (B3_Both) ===")
    t_suite_0 = time.perf_counter()
    for inst in instances:
        row = run_single(inst, "B3_Full55", [], timeout_s=ABLATION_TIMEOUT_S)
        full55_rows.append(row)
        print(
            f"  {row['instance']:14s} | cap={row['capacity']:3d} dem={row['total_demand']:3d} delta={row['delta_slack']:2d} "
            f"| opt={row['opt_cost']:4d} (pub={row['published_opt']:4d}) "
            f"| total={row['total_ms']:7.2f} ms (price={row['pricing_ms']:7.2f}, join={row['join_ms']:5.2f}) "
            f"| sky={row['skyline_routes']:5d} | verified={row['verified']}"
        )
    suite_wall_s = time.perf_counter() - t_suite_0

    full55_totals = [float(r["total_ms"]) for r in full55_rows]
    full55_pricings = [float(r["pricing_ms"]) for r in full55_rows]
    full55_joins = [float(r["join_ms"]) for r in full55_rows]
    full55_wall_ms = sum(float(r["wall_ms"]) for r in full55_rows)
    full55_internal_s = sum(full55_totals) / 1000.0
    slowest_55 = max(full55_rows, key=lambda r: float(r["total_ms"]))

    subset20_rows = [r for r in full55_rows if r["instance"] <= "XSH-n20-k4-20"]
    assert len(subset20_rows) == 20
    sub20_totals = [float(r["total_ms"]) for r in subset20_rows]
    sub20_pricings = [float(r["pricing_ms"]) for r in subset20_rows]
    sub20_joins = [float(r["join_ms"]) for r in subset20_rows]
    sub20_wall_ms = sum(float(r["wall_ms"]) for r in subset20_rows)
    slowest_20 = max(subset20_rows, key=lambda r: float(r["total_ms"]))

    summary = {
        "suite_name": "qoblib-xsh-n20-k4-v2-full55",
        "source_license": "CC-BY-4.0 (IBM/ZIB QOBLIB 09-routing)",
        "n_instances": len(full55_rows),
        "solved_optimal": sum(1 for r in full55_rows if r["verified"]),
        "ablation_timeout_s": ABLATION_TIMEOUT_S,
        "ablation_rows": ablation_rows,
        "full55_total_wall_s": round(suite_wall_s, 3),
        "full55_sum_subproc_s": round(full55_wall_ms / 1000.0, 3),
        "full55_sum_internal_s": round(full55_internal_s, 3),
        "full55_mean_total_ms": round(statistics.mean(full55_totals), 2),
        "full55_median_total_ms": round(statistics.median(full55_totals), 2),
        "full55_median_pricing_ms": round(statistics.median(full55_pricings), 2),
        "full55_median_join_ms": round(statistics.median(full55_joins), 2),
        "full55_max_total_ms": round(float(slowest_55["total_ms"]), 2),
        "full55_max_instance": slowest_55["instance"],
        "full55_rows": full55_rows,
        "subset20_n_instances": len(subset20_rows),
        "subset20_solved_optimal": sum(1 for r in subset20_rows if r["verified"]),
        "subset20_sum_subproc_s": round(sub20_wall_ms / 1000.0, 3),
        "subset20_sum_internal_s": round(sum(sub20_totals) / 1000.0, 3),
        "subset20_median_total_ms": round(statistics.median(sub20_totals), 2),
        "subset20_median_pricing_ms": round(statistics.median(sub20_pricings), 2),
        "subset20_median_join_ms": round(statistics.median(sub20_joins), 2),
        "subset20_max_total_ms": round(float(slowest_20["total_ms"]), 2),
        "subset20_max_instance": slowest_20["instance"],
    }

    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    summary_path = RESULTS_DIR / "qoblib_xsh20_ablation_summary.json"
    summary_path.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")

    csv_path = RESULTS_DIR / "qoblib_xsh20_runs.csv"
    all_rows = ablation_rows + full55_rows
    fieldnames = list(all_rows[0].keys())
    with csv_path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(all_rows)

    md_lines = [
        "# IBM/ZIB QOBLIB `XSH-n20-k4` (55/55) Certification & `SplitMix64Hash + Δ-Slack` Ablation Report",
        "",
        "Reproduced sequentially on **1 core** (`OMP_NUM_THREADS=1`) directly from all **55 archived CC-BY-4.0 files** in `experiments/ba_vrp_benchmark/data/xsh_n20_k4/` using C++17 `bavrp_profile_gen_bin` and verified from scratch against published Queiroga & Uchoa (2024) optima.",
        "",
        "**Reproduction Command:**",
        "```bash",
        "make -C experiments/ba_vrp_benchmark qoblib-xsh20",
        "```",
        "",
        "## 1. Controlled 4-Way Single-Core Ablation (`XSH-n20-k4-01`, `XSH-n20-k4-02`; `20.0 s` cap)",
        "",
        "| Instance | Config | Binary Flags | Status | Total Time (ms) | Pricing (ms) | Join (ms) | Skyline Routes | Opt Cost | Verified |",
        "| :--- | :--- | :--- | :---: | ---: | ---: | ---: | ---: | ---: | :---: |",
    ]
    for r in ablation_rows:
        tot_s = f"{r['total_ms']:.2f}" if r["status"] == "completed" else f"> {ABLATION_TIMEOUT_S * 1000:.0f} (TO)"
        pr_s = f"{r['pricing_ms']:.2f}" if r["pricing_ms"] is not None else "—"
        jn_s = f"{r['join_ms']:.2f}" if r["join_ms"] is not None else "—"
        sk_s = f"{r['skyline_routes']:,}" if r["skyline_routes"] is not None else "—"
        op_s = f"{r['opt_cost']}" if r["opt_cost"] is not None else "—"
        md_lines.append(
            f"| `{r['instance']}` | `{r['mode']}` | `{r['flags']}` | {r['status']} | {tot_s} | {pr_s} | {jn_s} | {sk_s} | {op_s} | `{r['verified']}` |"
        )

    md_lines.extend(
        [
            "",
            "## 2. Full `55/55` Sequential Single-Core QOBLIB `XSH-n20-k4` Summary (`B3_Full55`)",
            "",
            f"- **Solved to 0.00% Proven Optimality:** `{summary['solved_optimal']}/{summary['n_instances']}` (`100.0%` independent EUC_2D CVRP verifier match against Queiroga & Uchoa 2024 optima)",
            f"- **Sequential Suite Wall Time (incl. Python + subprocess overhead):** `{summary['full55_total_wall_s']:.3f} s` (`{summary['full55_sum_internal_s']:.3f} s` cumulative C++17 solver time)",
            f"- **Per-Instance Timing (`55/55`):** median **`{summary['full55_median_total_ms']:.2f} ms`** total (`{summary['full55_median_pricing_ms']:.2f} ms` pricing + `{summary['full55_median_join_ms']:.2f} ms` bitmask join), mean **`{summary['full55_mean_total_ms']:.2f} ms`** (slowest: `{summary['full55_max_instance']}` at `{summary['full55_max_total_ms']:.2f} ms`)",
            f"- **Archived `01..20` Track-1A Subset:** `{summary['subset20_solved_optimal']}/{summary['subset20_n_instances']}` solved in `{summary['subset20_sum_subproc_s']:.3f} s` subprocess wall / `{summary['subset20_sum_internal_s']:.3f} s` C++ (median `{summary['subset20_median_total_ms']:.2f} ms`)",
            "",
            "| Instance | `Q` | `sum(d)` | `Δ = KQ - D` | Solver Opt | Published Opt | Total (ms) | Pricing (ms) | Join (ms) | Skyline Routes | Verified | SHA-256 (prefix) |",
            "| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | :---: | :--- |",
        ]
    )
    for r in full55_rows:
        md_lines.append(
            f"| `{r['instance']}` | {r['capacity']} | {r['total_demand']} | {r['delta_slack']} | {r['opt_cost']} | {r['published_opt']} | {r['total_ms']:.2f} | {r['pricing_ms']:.2f} | {r['join_ms']:.2f} | {r['skyline_routes']:,} | `{r['verified']}` | `{r['sha256'][:12]}` |"
        )

    report_path = RESULTS_DIR / "QOBLIB_XSH20_ABLATION_REPORT.md"
    report_path.write_text("\n".join(md_lines) + "\n", encoding="utf-8")

    print(
        f"\nCERTIFIED {summary['solved_optimal']}/{summary['n_instances']} QOBLIB XSH-n20-k4 "
        f"in {summary['full55_total_wall_s']:.3f}s wall ({summary['full55_sum_internal_s']:.3f}s C++)."
    )


if __name__ == "__main__":
    main()
