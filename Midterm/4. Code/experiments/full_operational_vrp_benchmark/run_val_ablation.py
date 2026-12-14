#!/usr/bin/env python3
"""Controlled Closed-Loop Research Evaluator strictly on `10 val` (and `10 train` in Phase 3).

Never touches `split == 'test'`. Verifies 100% of solutions via `validator.py`.
Usage:
  .venv/bin/python run_val_ablation.py --phase phase0
"""
from __future__ import annotations

import argparse
from pathlib import Path
import statistics
import sys
import time
from typing import Any

HERE = Path(__file__).resolve().parent
RESULTS_DIR = HERE / "results"
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from alns_pure_vrp import TripEvalCache, solution_from_witness  # noqa: E402
from corridor_a2_lns_9c import CorridorA2Config, solve_corridor_a2_lns_9c  # noqa: E402
from fast_core_bindings import FastVrp9cEngine  # noqa: E402
from hgs_lns_9c import HgsLnsGenome, solve_hgs_lns_9c  # noqa: E402
from largescale_common import (  # noqa: E402
    TIME_BUDGET_BY_COHORT,
    count_outsourced_trips,
    load_largescale_split,
    norm_hv,
    solve_a2_beam_timeboxed,
    solve_alns_base_timeboxed,
    verify_front_with_validator,
)


def summarize_val_runs(
    method_name: str,
    rows: list[dict[str, Any]],
) -> dict[str, Any]:
    return {
        "method": method_name,
        "hv": statistics.mean(r["norm_hv"] for r in rows),
        "best_cost": statistics.mean(r["best_cost"] for r in rows),
        "min_om": statistics.mean(r["min_omega"] for r in rows),
        "n_pts": statistics.mean(r["n_pts"] for r in rows),
        "out_trips": statistics.mean(r["out_trips_min_cost"] for r in rows),
        "milps": statistics.mean(r["milp_calls"] for r in rows),
        "time_s": statistics.mean(r["runtime_s"] for r in rows),
        "rows": rows,
    }


def eval_witness_baseline(entries, preps, wits, val_refs) -> dict[str, Any]:
    rows = []
    for e in entries:
        iid = e["instance_id"]
        p = preps[iid]
        cache = TripEvalCache(p, alpha=0.80)
        recs = []
        for k in ("cost_witness", "biosecure_witness"):
            if k in wits[iid] and wits[iid][k]:
                recs.append(solution_from_witness(p, cache, wits[iid][k]).to_record())
        pts = [(r["cost"], r["omega_defuzz"]) for r in recs]
        best_r = min(recs, key=lambda r: (r["cost"], r["omega_defuzz"]))
        rows.append(
            {
                "iid": iid,
                "cohort": e["cohort"],
                "norm_hv": norm_hv(pts, val_refs[iid]),
                "best_cost": best_r["cost"],
                "min_omega": min(r["omega_defuzz"] for r in recs),
                "n_pts": len(pts),
                "out_trips_min_cost": count_outsourced_trips(p, best_r["solution"]),
                "milp_calls": 0,
                "runtime_s": 0.0,
            }
        )
    return summarize_val_runs("Witness-Base", rows)


def run_solver_on_val(name: str, entries, preps, wits, val_refs, solver_fn, use_fast: bool = False) -> dict[str, Any]:
    rows = []
    for idx, e in enumerate(entries):
        iid = e["instance_id"]
        p = preps[iid]
        budget = TIME_BUDGET_BY_COHORT[e["cohort"]]
        fast = FastVrp9cEngine(p, alpha=0.80) if use_fast else None
        res = solver_fn(p, fast, wits[iid], budget, seed=100 + idx) if use_fast else solver_fn(p, wits[iid], budget, seed=100 + idx)
        front = res["front_records"]
        ok, errs, _, _ = verify_front_with_validator(p, front, alpha=0.80)
        if not ok:
            raise RuntimeError(f"Validator failure in {name} on {iid}: {errs[:3]}")
        pts = [(r["cost"], r["omega_defuzz"]) for r in front]
        best_r = min(front, key=lambda r: (r["cost"], r["omega_defuzz"]))
        hv_val = norm_hv(pts, val_refs[iid])
        rows.append(
            {
                "iid": iid,
                "cohort": e["cohort"],
                "norm_hv": hv_val,
                "best_cost": float(best_r["cost"]),
                "min_omega": min(float(r["omega_defuzz"]) for r in front),
                "n_pts": len(front),
                "out_trips_min_cost": count_outsourced_trips(p, best_r["solution"]),
                "milp_calls": res.get("milp_calls", 0),
                "runtime_s": float(res["runtime_s"]),
            }
        )
        print(
            f"  [{name:20s}] {iid:14s} ({budget:.0f}s) | HV={hv_val:.5f} "
            f"BestC={best_r['cost']:8.1f} MinOm={rows[-1]['min_omega']:5.2f} "
            f"Pts={len(front):2d} OutT={rows[-1]['out_trips_min_cost']:2d} "
            f"MILP={res.get('milp_calls', 0):2d} t={res['runtime_s']:5.2f}s"
        )
    return summarize_val_runs(name, rows)


def format_md_table(summaries: list[dict[str, Any]]) -> str:
    lines = [
        "| Method | Val Mean Norm HV | Best Cost | Min Omega_late | Pareto Pts | Outsourced Trips | MILP Calls | Time (s) |",
        "|:---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for s in summaries:
        lines.append(
            f"| `{s['method']}` | {s['hv']:.5f} | {s['best_cost']:.1f} | {s['min_om']:.2f} | "
            f"{s['n_pts']:.2f} | {s['out_trips']:.1f} | {s['milps']:.1f} | {s['time_s']:.3f} |"
        )
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--phase", required=True, choices=["phase0", "loop1", "loop2", "phase3"])
    args = parser.parse_args()

    entries, preps, wits, val_refs = load_largescale_split("val")
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    log_path = RESULTS_DIR / "RESEARCH_LOOP_LOG.md"

    if args.phase == "phase0":
        print("=== PHASE 0 BASELINE ON 10 VAL INSTANCES ===")
        s_wit = eval_witness_baseline(entries, preps, wits, val_refs)
        s_alns = run_solver_on_val(
            "ALNS-Base-9C", entries, preps, wits, val_refs, solve_alns_base_timeboxed, use_fast=False
        )
        s_a2 = run_solver_on_val(
            "A2-Beam-9C", entries, preps, wits, val_refs, solve_a2_beam_timeboxed, use_fast=True
        )
        summaries = [s_wit, s_alns, s_a2]
        md = [
            "# Large-Scale Pure VRP (`n = 100..400`, 9C + Late-Defuzz) Research Loop Log",
            "",
            f"- **Validation Split (`M = 10`):** `3 n100 + 3 n200 + 2 n300 + 2 n400` (`ZERO test leakage`)",
            "- **Equal Time Budgets:** `n100=4.0s, n200=6.0s, n300=8.0s, n400=10.0s` | **Validator:** `100%` independent `validator.py` verification",
            "- **Fixed Val HV Reference Point:** `(1.15 * WitnessCost, 65.0)` per instance across all loops.",
            "",
            "## Phase 0 — Equal-Time Baseline on `10 val`",
            "",
            format_md_table(summaries),
            "",
        ]
        log_path.write_text("\n".join(md) + "\n", encoding="utf-8")
        print("\n" + format_md_table(summaries))

    elif args.phase == "loop1":
        print("=== LOOP 1 ABLATIONS ON 10 VAL INSTANCES ===")
        l1_configs = [
            HgsLnsGenome(
                name="L1-FastCache",
                use_delta_cache=True,
                use_fleet_compress=False,
                use_vnd=False,
                use_adaptive_hv_eps=False,
                use_bottleneck_ruin=False,
                use_crossover=False,
            ),
            HgsLnsGenome(
                name="L1-FleetCompress",
                use_delta_cache=True,
                use_fleet_compress=True,
                use_vnd=False,
                use_adaptive_hv_eps=False,
                use_bottleneck_ruin=False,
                use_crossover=False,
            ),
            HgsLnsGenome(
                name="L1-FullVND",
                use_delta_cache=True,
                use_fleet_compress=True,
                use_vnd=True,
                use_adaptive_hv_eps=False,
                use_bottleneck_ruin=False,
                use_crossover=False,
            ),
        ]
        summaries = []
        for g in l1_configs:
            s = run_solver_on_val(
                g.name,
                entries,
                preps,
                wits,
                val_refs,
                lambda p, f, w, b, seed, cfg=g: solve_hgs_lns_9c(p, f, w, b, seed=seed, genome=cfg),
                use_fast=True,
            )
            summaries.append(s)
        existing = log_path.read_text(encoding="utf-8") if log_path.exists() else ""
        if "## Loop 1 " in existing:
            existing = existing.split("## Loop 1 ")[0].rstrip()
        md = [
            "",
            "## Loop 1 — C++17 Delta Cache, Outsourced Fleet Compression & Biosecurity VND (`10 val`)",
            "",
            format_md_table(summaries),
            "",
        ]
        log_path.write_text(existing.rstrip() + "\n" + "\n".join(md) + "\n", encoding="utf-8")
        print("\n" + format_md_table(summaries))

    elif args.phase == "loop2":
        print("=== LOOP 2 ABLATIONS ON 10 VAL INSTANCES ===")
        l2_configs = [
            HgsLnsGenome(
                name="L2-AdaptiveHV",
                use_delta_cache=True,
                use_fleet_compress=True,
                use_vnd=True,
                use_adaptive_hv_eps=True,
                use_bottleneck_ruin=True,
                use_crossover=False,
            ),
            HgsLnsGenome(
                name="L2-HGS-LNS-9C",
                use_delta_cache=True,
                use_fleet_compress=True,
                use_vnd=True,
                use_adaptive_hv_eps=True,
                use_bottleneck_ruin=True,
                use_crossover=True,
            ),
        ]
        summaries = []
        for g in l2_configs:
            s = run_solver_on_val(
                g.name,
                entries,
                preps,
                wits,
                val_refs,
                lambda p, f, w, b, seed, cfg=g: solve_hgs_lns_9c(p, f, w, b, seed=seed, genome=cfg),
                use_fast=True,
            )
            summaries.append(s)
        existing = log_path.read_text(encoding="utf-8") if log_path.exists() else ""
        if "## Loop 2 " in existing:
            existing = existing.split("## Loop 2 ")[0].rstrip()
        md = [
            "",
            "## Loop 2 — Adaptive HV-Gap Targeting, Bottleneck Ruin & Set-Cover Crossover (`10 val`)",
            "",
            format_md_table(summaries),
            "",
        ]
        log_path.write_text(existing.rstrip() + "\n" + "\n".join(md) + "\n", encoding="utf-8")
        print("\n" + format_md_table(summaries))


if __name__ == "__main__":
    main()
