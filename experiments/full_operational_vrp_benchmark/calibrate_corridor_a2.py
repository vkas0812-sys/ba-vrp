#!/usr/bin/env python3
"""Track 3B: Controlled Train/Val Calibration for Corridor-A2-LNS-9C (Subproblem Matheuristic).

Tests K_sub in {28, 38, 48} and corridor_mode in {'spatial_radial', 'hybrid_bottleneck_spatial'}
strictly on `10 train` / `10 val` (ZERO test leakage), verifying 100% of solutions with `validator.py`.
Saves `results/calibrated_corridor_a2_best.json` and appends summary to `results/RESEARCH_LOOP_LOG.md`.
"""
from __future__ import annotations

from dataclasses import replace
import json
from pathlib import Path
import statistics
import sys
import time
from typing import Any

HERE = Path(__file__).resolve().parent
RESULTS_DIR = HERE / "results"
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from corridor_a2_lns_9c import CorridorA2Config, solve_corridor_a2_lns_9c  # noqa: E402
from fast_core_bindings import FastVrp9cEngine  # noqa: E402
from largescale_common import (  # noqa: E402
    TIME_BUDGET_BY_COHORT,
    count_outsourced_trips,
    load_largescale_split,
    norm_hv,
    verify_front_with_validator,
)


def main() -> None:
    t0 = time.perf_counter()
    va_entries, va_preps, va_wits, va_refs = load_largescale_split("val")
    va_fast = {e["instance_id"]: FastVrp9cEngine(va_preps[e["instance_id"]], alpha=0.80) for e in va_entries}

    candidates = [
        CorridorA2Config(name="Corr-K28-Spatial", k_sub=28, corridor_mode="spatial_radial", beam_width=24, cg_rounds=2, sp_milp_cap_s=0.20),
        CorridorA2Config(name="Corr-K28-Hybrid", k_sub=28, corridor_mode="hybrid_bottleneck_spatial", beam_width=24, cg_rounds=2, sp_milp_cap_s=0.20),
        CorridorA2Config(name="Corr-K38-Hybrid", k_sub=38, corridor_mode="hybrid_bottleneck_spatial", beam_width=28, cg_rounds=2, sp_milp_cap_s=0.25),
        CorridorA2Config(name="Corr-K48-Hybrid", k_sub=48, corridor_mode="hybrid_bottleneck_spatial", beam_width=28, cg_rounds=2, sp_milp_cap_s=0.35),
    ]

    print("=== TRACK 3B: CORRIDOR-A2-LNS-9C CALIBRATION ON 10 VAL INSTANCES ===")
    results: list[tuple[dict[str, Any], CorridorA2Config]] = []
    for cfg in candidates:
        hvs, bcs, mos, pts_l, milps, outs, times = [], [], [], [], [], [], []
        for idx, e in enumerate(va_entries):
            iid = e["instance_id"]
            p = va_preps[iid]
            b = TIME_BUDGET_BY_COHORT[e["cohort"]]
            res = solve_corridor_a2_lns_9c(p, va_fast[iid], va_wits[iid], b, seed=100 + idx, cfg=cfg)
            front = res["front_records"]
            ok, errs, _, _ = verify_front_with_validator(p, front, alpha=0.80)
            if not ok:
                raise RuntimeError(f"Validator failure {cfg.name} on {iid}: {errs[:2]}")
            pts = [(r["cost"], r["omega_defuzz"]) for r in front]
            best_r = min(front, key=lambda r: (r["cost"], r["omega_defuzz"]))
            hvs.append(norm_hv(pts, va_refs[iid]))
            bcs.append(float(best_r["cost"]))
            mos.append(min(float(r["omega_defuzz"]) for r in front))
            pts_l.append(len(front))
            milps.append(res["milp_calls"])
            outs.append(count_outsourced_trips(p, best_r["solution"]))
            times.append(float(res["runtime_s"]))
        row = {
            "name": cfg.name,
            "hv": statistics.mean(hvs),
            "best_cost": statistics.mean(bcs),
            "min_om": statistics.mean(mos),
            "n_pts": statistics.mean(pts_l),
            "out_trips": statistics.mean(outs),
            "milps": statistics.mean(milps),
            "time_s": statistics.mean(times),
        }
        print(
            f"  [{cfg.name:16s}] ValHV={row['hv']:.5f} BestC={row['best_cost']:8.1f} "
            f"MinOm={row['min_om']:5.2f} Pts={row['n_pts']:.1f} MILP={row['milps']:.1f} t={row['time_s']:.2f}s"
        )
        results.append((row, cfg))

    results.sort(key=lambda x: (x[0]["hv"], -x[0]["best_cost"]), reverse=True)
    best_row, best_cfg = results[0]
    frozen_cfg = replace(best_cfg, name="Corridor-A2-LNS-9C")
    wall_s = time.perf_counter() - t0

    out_json = {
        "champion_name": "Corridor-A2-LNS-9C",
        "selected_from": best_cfg.name,
        "calibration_wall_time_s": wall_s,
        "config": frozen_cfg.to_dict(),
        "val_leaderboard": [r for r, _ in results],
    }
    (RESULTS_DIR / "calibrated_corridor_a2_best.json").write_text(
        json.dumps(out_json, indent=2) + "\n", encoding="utf-8"
    )

    log_path = RESULTS_DIR / "RESEARCH_LOOP_LOG.md"
    existing = log_path.read_text(encoding="utf-8") if log_path.exists() else ""
    md = [
        "",
        "## Track 3B — Corridor Matheuristic `Corridor-A2-LNS-9C` Calibration (`10 val`)",
        "",
        f"- **Selected Config:** `{best_cfg.name}` $\\to$ frozen as `Corridor-A2-LNS-9C` (`K_sub={frozen_cfg.k_sub}`, `mode={frozen_cfg.corridor_mode}`, `sp_milp_cap={frozen_cfg.sp_milp_cap_s}s`)",
        "",
        "| Config | Val Mean Norm HV | Best Cost | Min Omega_late | Pareto Pts | Outsourced Trips | MILP Calls | Time (s) |",
        "|:---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for r, _ in results:
        md.append(
            f"| `{r['name']}` | {r['hv']:.5f} | {r['best_cost']:.1f} | {r['min_om']:.2f} | "
            f"{r['n_pts']:.2f} | {r['out_trips']:.1f} | {r['milps']:.1f} | {r['time_s']:.3f} |"
        )
    md.append("")
    log_path.write_text(existing.rstrip() + "\n" + "\n".join(md) + "\n", encoding="utf-8")
    print(f"\nFrozen Corridor-A2-LNS-9C from {best_cfg.name} (Val HV={best_row['hv']:.5f}) in {wall_s:.1f}s")


if __name__ == "__main__":
    main()
