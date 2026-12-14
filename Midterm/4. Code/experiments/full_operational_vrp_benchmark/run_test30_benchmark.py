#!/usr/bin/env python3
"""Full 30-Instance Independent Test Benchmark (`M = 30`: 10 n12 + 9 n25 + 11 n50)
on Pure Fixed-Station BA-VRP (9 Constraints + Bi-Objective + Late-Defuzzification).

Compares ALL 6 methods on unseen `split == 'test'` instances:
  1. A0-Std-Pool     : Standard fixed-grid 1-stage SP-MILP on initial pool
  2. A1-Wang-Pool    : Wang 2023 adaptive augmented SP-MILP on initial pool
  3. ALNS-Base-9C    : Standard un-tuned 9-constraint Bi-Objective ALNS (0 MILPs)
  4. ALNS-Evolved-9C : Frozen evolved ALNS genome from `results/evolved_alns_best.json` (0 MILPs)
  5. A2-Beam-9C      : LP-dual Beam ESPPRC + Hybrid Anchor/Bisection SP-IP
  6. A2-Beam+ALNS    : Hybrid synergy — ALNS-Evolved harvested routes warm-starting A2-Beam-9C

100% of returned solutions are independently verified via validator.py (`defuzz_timing='late'`).
Statistical suite: Friedman omnibus + paired Wilcoxon signed-rank with Holm-Bonferroni correction.
"""
from __future__ import annotations

import csv
import json
from pathlib import Path
import statistics
import sys
import time
from typing import Any
import warnings

from scipy.stats import friedmanchisquare, wilcoxon

HERE = Path(__file__).resolve().parent
DATA_DIR = HERE / "data"
RESULTS_DIR = HERE / "results"
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from alns_pure_vrp import (  # noqa: E402
    BASELINE_ALNS_CONFIG,
    AlnsConfig,
    solve_biobjective_alns,
)
from route_engine_9c import harvest_initial_pool_9c, prepare_instance  # noqa: E402
from solvers_eps_and_a2 import (  # noqa: E402
    STANDARD_EPS_GRID,
    solve_a0_standard,
    solve_a1_wang2023,
    solve_a2_beam_9c,
)
from validator import compute_hypervolume_2d, validate_pure_vrp_solution  # noqa: E402

warnings.filterwarnings("ignore")

METHODS = [
    "A0-Std-Pool",
    "A1-Wang-Pool",
    "ALNS-Base-9C",
    "ALNS-Evolved-9C",
    "A2-Beam-9C",
    "A2-Beam+ALNS",
]


def _verify_all_records(inst: dict[str, Any], records: list[dict[str, Any]], alpha: float = 0.80) -> None:
    for rec in records:
        rep = validate_pure_vrp_solution(
            inst,
            rec["solution"],
            eps=float("inf"),
            alpha=alpha,
            defuzz_method="right_alpha_cut",
            defuzz_timing="late",
        )
        if not rep.feasible:
            raise AssertionError(
                f"Validator failed on {inst['instance_id']}: {rep.violations}"
            )
        if abs(rep.total_cost - rec["cost"]) > 1e-4 or abs(rep.omega_defuzz - rec["omega_defuzz"]) > 1e-4:
            raise AssertionError(
                f"Metric mismatch on {inst['instance_id']}: "
                f"solver=({rec['cost']}, {rec['omega_defuzz']}) vs validator=({rep.total_cost}, {rep.omega_defuzz})"
            )


def _norm_hv(front: list[tuple[float, float]], ref_pt: tuple[float, float]) -> float:
    area = float(ref_pt[0]) * float(ref_pt[1])
    if area <= 0.0:
        return 0.0
    return compute_hypervolume_2d(front, ref_pt) / area


def _safe_wilcoxon(xs: list[float], ys: list[float]) -> tuple[float, float]:
    diffs = [x - y for x, y in zip(xs, ys)]
    nz = [d for d in diffs if abs(d) > 1e-9]
    if not nz:
        return 0.0, 1.0
    stat, pval = wilcoxon(xs, ys, zero_method="wilcox")
    return float(stat), float(pval)


def _holm_bonferroni(pvals: list[float]) -> list[float]:
    m = len(pvals)
    indexed = sorted(enumerate(pvals), key=lambda x: x[1])
    adjusted = [0.0] * m
    prev_max = 0.0
    for rank, (orig_idx, p) in enumerate(indexed):
        adj = min(1.0, (m - rank) * p)
        prev_max = max(prev_max, adj)
        adjusted[orig_idx] = prev_max
    return adjusted


def main() -> None:
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    manifest = json.loads((DATA_DIR / "manifest.json").read_text(encoding="utf-8"))
    witnesses = json.loads((DATA_DIR / "baseline_witnesses.json").read_text(encoding="utf-8"))

    evo_path = RESULTS_DIR / "evolved_alns_best.json"
    if not evo_path.is_file():
        raise FileNotFoundError(f"Missing {evo_path}. Run evolve_pure_vrp_alns.py first.")
    evo_payload = json.loads(evo_path.read_text(encoding="utf-8"))
    evolved_cfg = AlnsConfig.from_dict(evo_payload["frozen_config"])

    test_entries = [e for e in manifest["instances"] if e["split"] == "test"]
    assert len(test_entries) == 30
    alpha = 0.80

    print("=" * 98, flush=True)
    print(f"TEST30 BENCHMARK: Pure VRP + 9 Constraints + Late-Defuzz (M = {len(test_entries)} Unseen Test Instances)", flush=True)
    print("=" * 98, flush=True)

    rows: list[dict[str, Any]] = []

    for entry in test_entries:
        iid = entry["instance_id"]
        inst = json.loads((DATA_DIR / f"{iid}.json").read_text(encoding="utf-8"))
        p = prepare_instance(inst)
        w_ent = witnesses[iid]
        is_n50 = inst["cohort"] == "n50"

        t_h0 = time.perf_counter()
        init_pool = harvest_initial_pool_9c(
            p, alpha=alpha, seed=inst["seed"], witness_entry=w_ent, max_tour_len=5, n_starts=20
        )
        harv_s = time.perf_counter() - t_h0

        res_a0 = solve_a0_standard(
            p, init_pool, eps_grid=STANDARD_EPS_GRID, alpha=alpha, time_limit_per_call=5.0
        )
        res_a1 = solve_a1_wang2023(
            p, init_pool, alpha=alpha, eps_start=100.0, delta_jump=0.50, max_iters=25, time_limit_per_call=5.0
        )
        res_alns_base = solve_biobjective_alns(
            p,
            w_ent,
            config=BASELINE_ALNS_CONFIG,
            alpha=alpha,
            eps_schedule=(100.0, 50.0, 35.0, 25.0, 20.0, 16.0),
            iters_per_eps=32 if is_n50 else 40,
            seed=inst["seed"] + 11,
        )
        res_alns_evo = solve_biobjective_alns(
            p,
            w_ent,
            config=evolved_cfg,
            alpha=alpha,
            eps_schedule=(100.0, 50.0, 35.0, 25.0, 20.0, 16.0),
            iters_per_eps=32 if is_n50 else 40,
            seed=inst["seed"] + 17,
        )
        res_a2b = solve_a2_beam_9c(
            p,
            alpha=alpha,
            seed=inst["seed"],
            witness_entry=w_ent,
            eps_anchors=(60.0, 35.0, 22.0, 15.0),
            cg_rounds=2 if is_n50 else 3,
            beam_width=30 if is_n50 else 36,
            delta_jump=0.25,
            max_iters=25,
            time_limit_per_call=5.0,
            use_hybrid_sweep=True,
        )
        res_a2_hyb = solve_a2_beam_9c(
            p,
            alpha=alpha,
            seed=inst["seed"],
            witness_entry=w_ent,
            eps_anchors=(60.0, 35.0, 22.0, 15.0),
            cg_rounds=2 if is_n50 else 3,
            beam_width=30 if is_n50 else 36,
            delta_jump=0.25,
            max_iters=25,
            time_limit_per_call=5.0,
            use_hybrid_sweep=True,
            extra_init_cols=res_alns_evo["harvested_cols"],
        )

        # Verify 100% of Pareto solutions independently via validator.py
        method_res = {
            "A0-Std-Pool": {**res_a0, "runtime_s": harv_s + res_a0["runtime_s"]},
            "A1-Wang-Pool": {**res_a1, "runtime_s": harv_s + res_a1["runtime_s"]},
            "ALNS-Base-9C": res_alns_base,
            "ALNS-Evolved-9C": res_alns_evo,
            "A2-Beam-9C": res_a2b,
            "A2-Beam+ALNS": {
                **res_a2_hyb,
                "runtime_s": res_alns_evo["runtime_s"] + res_a2_hyb["runtime_s"],
            },
        }
        for r in method_res.values():
            _verify_all_records(inst, r["front_records"], alpha=alpha)

        all_costs = [
            rec["cost"]
            for r in method_res.values()
            for rec in r["front_records"]
        ]
        ref_pt = (max(all_costs) * 1.15 + 100.0, 100.0)

        print(f"\n[{iid}] ({inst['cohort']}, {inst['layout']}, {inst['fuzzy_regime']})", flush=True)
        for mname in METHODS:
            r = method_res[mname]
            front = [(rec["cost"], rec["omega_defuzz"]) for rec in r["front_records"]]
            nhv = _norm_hv(front, ref_pt)
            best_c = min(c for c, _ in front)
            min_o = min(o for _, o in front)
            row = {
                "instance_id": iid,
                "cohort": inst["cohort"],
                "layout": inst["layout"],
                "fuzzy_regime": inst["fuzzy_regime"],
                "method": mname,
                "norm_hv": nhv,
                "pareto_pts": len(front),
                "weakly_dom_pts": r["weakly_dominated_count"],
                "duplicate_hits": r.get("duplicate_hits", 0),
                "best_cost": best_c,
                "min_omega_late": min_o,
                "milp_calls": r["milp_calls"],
                "runtime_s": r["runtime_s"],
                "validator_pass": f"{len(front)}/{len(front)}",
            }
            rows.append(row)
            print(
                f"  {mname:16s} | HV={nhv:.4f} | pts={len(front):2d} | bestC={best_c:7.1f} "
                f"| minOm={min_o:5.2f} | MILPs={r['milp_calls']:2d} | {r['runtime_s']:5.2f}s",
                flush=True,
            )

    csv_path = RESULTS_DIR / "test30_benchmark_summary.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)

    def _agg(sub_rows: list[dict[str, Any]], mname: str) -> dict[str, Any]:
        sub = [r for r in sub_rows if r["method"] == mname]
        return {
            "n": len(sub),
            "mean_hv": statistics.mean(r["norm_hv"] for r in sub),
            "mean_pts": statistics.mean(r["pareto_pts"] for r in sub),
            "sum_wdom": sum(int(r["weakly_dom_pts"]) for r in sub),
            "sum_dups": sum(int(r["duplicate_hits"]) for r in sub),
            "mean_best_cost": statistics.mean(r["best_cost"] for r in sub),
            "mean_min_om": statistics.mean(r["min_omega_late"] for r in sub),
            "mean_milps": statistics.mean(r["milp_calls"] for r in sub),
            "mean_runtime_s": statistics.mean(r["runtime_s"] for r in sub),
        }

    overall = {m: _agg(rows, m) for m in METHODS}
    by_cohort = {
        coh: {m: _agg([r for r in rows if r["cohort"] == coh], m) for m in METHODS}
        for coh in ("n12", "n25", "n50")
    }

    # Friedman omnibus across 6 methods on M = 30
    hv_series = [[r["norm_hv"] for r in rows if r["method"] == m] for m in METHODS]
    bc_series = [[r["best_cost"] for r in rows if r["method"] == m] for m in METHODS]
    mo_series = [[r["min_omega_late"] for r in rows if r["method"] == m] for m in METHODS]
    fr_hv = friedmanchisquare(*hv_series)
    fr_bc = friedmanchisquare(*bc_series)
    fr_mo = friedmanchisquare(*mo_series)

    # Paired Wilcoxon comparisons + Holm-Bonferroni correction
    pairs = [
        ("A2-Beam+ALNS", "A0-Std-Pool"),
        ("A2-Beam+ALNS", "A1-Wang-Pool"),
        ("A2-Beam+ALNS", "ALNS-Base-9C"),
        ("A2-Beam+ALNS", "ALNS-Evolved-9C"),
        ("A2-Beam+ALNS", "A2-Beam-9C"),
        ("A2-Beam-9C", "A0-Std-Pool"),
        ("A2-Beam-9C", "ALNS-Evolved-9C"),
        ("ALNS-Evolved-9C", "ALNS-Base-9C"),
    ]
    hv_p_raw: list[float] = []
    hv_stats: list[float] = []
    bc_p_raw: list[float] = []
    bc_stats: list[float] = []
    wins_ties_losses: list[tuple[int, int, int]] = []

    for m1, m2 in pairs:
        x_hv = [r["norm_hv"] for r in rows if r["method"] == m1]
        y_hv = [r["norm_hv"] for r in rows if r["method"] == m2]
        x_bc = [r["best_cost"] for r in rows if r["method"] == m1]
        y_bc = [r["best_cost"] for r in rows if r["method"] == m2]
        s_h, p_h = _safe_wilcoxon(x_hv, y_hv)
        s_b, p_b = _safe_wilcoxon(x_bc, y_bc)
        hv_stats.append(s_h)
        hv_p_raw.append(p_h)
        bc_stats.append(s_b)
        bc_p_raw.append(p_b)
        w = sum(1 for a, b in zip(x_hv, y_hv) if a > b + 1e-6)
        t = sum(1 for a, b in zip(x_hv, y_hv) if abs(a - b) <= 1e-6)
        l = len(x_hv) - w - t
        wins_ties_losses.append((w, t, l))

    hv_p_holm = _holm_bonferroni(hv_p_raw)
    bc_p_holm = _holm_bonferroni(bc_p_raw)

    stat_rows = []
    for idx, (m1, m2) in enumerate(pairs):
        w, t, l = wins_ties_losses[idx]
        stat_rows.append(
            {
                "comparison": f"{m1} vs {m2}",
                "wtl_hv": f"{w}W/{t}T/{l}L",
                "hv_stat": hv_stats[idx],
                "hv_p_raw": hv_p_raw[idx],
                "hv_p_holm": hv_p_holm[idx],
                "cost_stat": bc_stats[idx],
                "cost_p_raw": bc_p_raw[idx],
                "cost_p_holm": bc_p_holm[idx],
            }
        )

    out_json = {
        "overall": overall,
        "by_cohort": by_cohort,
        "friedman": {
            "norm_hv": {"chi2": float(fr_hv.statistic), "p": float(fr_hv.pvalue)},
            "best_cost": {"chi2": float(fr_bc.statistic), "p": float(fr_bc.pvalue)},
            "min_omega_late": {"chi2": float(fr_mo.statistic), "p": float(fr_mo.pvalue)},
        },
        "pairwise_wilcoxon_holm": stat_rows,
        "rows": rows,
    }
    (RESULTS_DIR / "test30_benchmark_results.json").write_text(
        json.dumps(out_json, indent=2) + "\n", encoding="utf-8"
    )

    md_lines = [
        "# Independent 30-Instance Test Benchmark (`n12=10, n25=9, n50=11`): Pure VRP + 9 Constraints + Late-Defuzz",
        "",
        "- **Evaluated Methods (6):** Standard $\\varepsilon$-constraint (`A0-Std-Pool`, `A1-Wang-Pool`), Metaheuristics (`ALNS-Base-9C`, `ALNS-Evolved-9C` trained zero-leakage on `15 train / 10 val`), Matheuristic (`A2-Beam-9C`), and Hybrid Synergy (`A2-Beam+ALNS`).",
        "- **Independent Validation:** `100%` of returned Pareto solutions across all `30 × 6` solver runs passed `validator.validate_pure_vrp_solution(..., defuzz_timing='late')`.",
        "",
        "## Overall Test Results (`M = 30` Unseen Instances)",
        "",
        f"- **Friedman Omnibus (`df = 5`):** Norm HV $\\chi^2 = {fr_hv.statistic:.2f}$ ($p = {fr_hv.pvalue:.3e}$), Best Cost $\\chi^2 = {fr_bc.statistic:.2f}$ ($p = {fr_bc.pvalue:.3e}$), Min $\\Omega_{{\\text{{late}}}}$ $\\chi^2 = {fr_mo.statistic:.2f}$ ($p = {fr_mo.pvalue:.3e}$).",
        "",
        "| Method | Mean Norm HV | Mean Pareto Pts | Weakly Dom | Dup Hits | Mean Best Cost | Mean Min Omega_late | Mean MILPs | Mean Time (s) |",
        "|:---|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for m in METHODS:
        s = overall[m]
        md_lines.append(
            f"| `{m}` | {s['mean_hv']:.4f} | {s['mean_pts']:.2f} | {s['sum_wdom']} | {s['sum_dups']} | {s['mean_best_cost']:.1f} | {s['mean_min_om']:.2f} | {s['mean_milps']:.1f} | {s['mean_runtime_s']:.3f} |"
        )

    for coh in ("n12", "n25", "n50"):
        md_lines.extend(
            [
                "",
                f"## Cohort `{coh}` (`M = {by_cohort[coh][METHODS[0]]['n']}`)",
                "",
                "| Method | Mean Norm HV | Mean Pareto Pts | Mean Best Cost | Mean Min Omega_late | Mean Time (s) |",
                "|:---|---:|---:|---:|---:|---:|",
            ]
        )
        for m in METHODS:
            s = by_cohort[coh][m]
            md_lines.append(
                f"| `{m}` | {s['mean_hv']:.4f} | {s['mean_pts']:.2f} | {s['mean_best_cost']:.1f} | {s['mean_min_om']:.2f} | {s['mean_runtime_s']:.3f} |"
            )

    md_lines.extend(
        [
            "",
            "## Paired Wilcoxon Signed-Rank Tests with Holm-Bonferroni Correction (`M = 30`)",
            "",
            "| Comparison | W/T/L (HV) | HV p (raw) | HV p (Holm) | Cost p (raw) | Cost p (Holm) |",
            "|:---|:---:|---:|---:|---:|---:|",
        ]
    )
    for sr in stat_rows:
        md_lines.append(
            f"| `{sr['comparison']}` | {sr['wtl_hv']} | {sr['hv_p_raw']:.4g} | {sr['hv_p_holm']:.4g} | {sr['cost_p_raw']:.4g} | {sr['cost_p_holm']:.4g} |"
        )

    (RESULTS_DIR / "TEST30_FULL_BENCHMARK_REPORT.md").write_text(
        "\n".join(md_lines) + "\n", encoding="utf-8"
    )
    print("\n" + "\n".join(md_lines), flush=True)


if __name__ == "__main__":
    main()
