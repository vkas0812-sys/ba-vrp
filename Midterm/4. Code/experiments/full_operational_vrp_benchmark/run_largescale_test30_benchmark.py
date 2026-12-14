#!/usr/bin/env python3
"""Independent Equal-Time 3-Seed Benchmark on Unseen TestLarge30 (n = 100, 200, 300, 400).

Compares 4 methods sequentially (1 process, zero CPU contention) across 30 unseen test
instances (`8 n100 + 8 n200 + 8 n300 + 6 n400`) x 3 seeds (`42, 142, 242`) = 360 runs:
  1. `ALNS-Base-9C` (0 MILP baseline)
  2. `A2-Beam-9C` (timeboxed global SP-MILP matheuristic)
  3. `Evo-HGS-LNS-9C` (frozen 0-MILP large-scale metaheuristic from Track 3A)
  4. `Corridor-A2-LNS-9C` (frozen subproblem matheuristic from Track 3B)

Verifies 100% of returned Pareto fronts via unmodified `validator.py`, computes Anytime HV
at 25/50/75/100% of T_max, Friedman + Wilcoxon-Holm tests on M=30 instance means,
and an Early-vs-Late Defuzzification audit across the 3 SVNS uncertainty regimes.
"""
from __future__ import annotations

import csv
import json
from pathlib import Path
import statistics
import sys
import time
from typing import Any

from scipy.stats import friedmanchisquare, wilcoxon

HERE = Path(__file__).resolve().parent
RESULTS_DIR = HERE / "results"
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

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
from validator import compare_early_vs_late_defuzz, extract_pareto_front  # noqa: E402

SEEDS = (42, 142, 242)
METHOD_ORDER = ("ALNS-Base-9C", "A2-Beam-9C", "Evo-HGS-LNS-9C", "Corridor-A2-LNS-9C")


def holm_bonferroni(pvals: list[float]) -> list[float]:
    m = len(pvals)
    order = sorted(range(m), key=lambda i: pvals[i])
    adj = [1.0] * m
    prev = 0.0
    for rank, idx in enumerate(order):
        val = min(1.0, (m - rank) * pvals[idx])
        val = max(val, prev)
        adj[idx] = val
        prev = val
    return adj


def main() -> None:
    t_start_all = time.perf_counter()
    evo_blob = json.loads((RESULTS_DIR / "evolved_largescale_hgs_best.json").read_text(encoding="utf-8"))
    corr_blob = json.loads((RESULTS_DIR / "calibrated_corridor_a2_best.json").read_text(encoding="utf-8"))
    evo_genome = HgsLnsGenome.from_dict(evo_blob["genome"])
    corr_cfg = CorridorA2Config.from_dict(corr_blob["config"])

    entries, preps, wits, _ = load_largescale_split("test")
    assert len(entries) == 30

    # Raw run records (before unified ref_pt HV computation)
    raw_runs: list[dict[str, Any]] = []
    # Store points per instance to define unified Pareto nadir reference point
    pts_by_iid: dict[str, list[tuple[float, float]]] = {e["instance_id"]: [] for e in entries}
    el_audit_rows: list[dict[str, Any]] = []

    for idx, e in enumerate(entries):
        iid = e["instance_id"]
        cohort = e["cohort"]
        p = preps[iid]
        w_entry = wits[iid]
        budget = TIME_BUDGET_BY_COHORT[cohort]
        fast = FastVrp9cEngine(p, alpha=0.80)

        w_cost = float(e["witness_validation"]["total_cost"])
        w_om = float(e["witness_validation"]["omega_defuzz_late"])
        pts_by_iid[iid].append((w_cost, w_om))

        print(f"\n=== [{idx+1}/30] {iid} ({cohort}, budget={budget:.1f}s, layout={e['layout']}, regime={e['fuzzy_regime']}) ===")

        for seed in SEEDS:
            seed_val = seed + idx
            solvers = [
                ("ALNS-Base-9C", lambda: solve_alns_base_timeboxed(p, w_entry, budget, seed=seed_val)),
                ("A2-Beam-9C", lambda: solve_a2_beam_timeboxed(p, fast, w_entry, budget, seed=seed_val)),
                ("Evo-HGS-LNS-9C", lambda: solve_hgs_lns_9c(p, fast, w_entry, budget, seed=seed_val, genome=evo_genome)),
                ("Corridor-A2-LNS-9C", lambda: solve_corridor_a2_lns_9c(p, fast, w_entry, budget, seed=seed_val, cfg=corr_cfg)),
            ]

            for mname, fn in solvers:
                res = fn()
                front = res["front_records"]
                ok, errs, c_drift, o_drift = verify_front_with_validator(p, front, alpha=0.80)
                if not ok:
                    raise RuntimeError(f"VALIDATOR FAILURE {mname} {iid} seed={seed}: {errs[:3]}")

                front_pts = [(float(r["cost"]), float(r["omega_defuzz"])) for r in front]
                pts_by_iid[iid].extend(front_pts)
                best_r = min(front, key=lambda r: (float(r["cost"]), float(r["omega_defuzz"])))
                min_om_r = min(front, key=lambda r: (float(r["omega_defuzz"]), float(r["cost"])))
                out_t_cost = count_outsourced_trips(p, best_r["solution"])
                out_t_risk = count_outsourced_trips(p, min_om_r["solution"])

                if seed == SEEDS[0] and mname in ("Evo-HGS-LNS-9C", "Corridor-A2-LNS-9C"):
                    for rec_sample in (best_r, min_om_r):
                        aud = compare_early_vs_late_defuzz(p.raw, rec_sample["solution"], alpha=0.80)
                        el_audit_rows.append(
                            {
                                "instance_id": iid,
                                "cohort": cohort,
                                "fuzzy_regime": e["fuzzy_regime"],
                                "method": mname,
                                "omega_late": aud["omega_late"],
                                "omega_early": aud["omega_early"],
                                "delta_late_minus_early": aud["delta_late_minus_early"],
                            }
                        )

                run_obj = {
                    "instance_id": iid,
                    "cohort": cohort,
                    "layout": e["layout"],
                    "fuzzy_regime": e["fuzzy_regime"],
                    "seed": seed,
                    "method": mname,
                    "budget_s": budget,
                    "runtime_s": round(float(res["runtime_s"]), 4),
                    "milp_calls": int(res.get("milp_calls", 0)),
                    "n_pareto_pts": len(front),
                    "weakly_dom_pts": int(res.get("weakly_dominated_count", 0)),
                    "archive_dom_pts": int(res.get("archive_dominated_count", 0)),
                    "dup_hits": int(res.get("duplicate_hits", 0)),
                    "best_cost": float(best_r["cost"]),
                    "min_omega_late": float(min_om_r["omega_defuzz"]),
                    "outsourced_trips_min_cost": out_t_cost,
                    "outsourced_trips_min_risk": out_t_risk,
                    "validator_ok": True,
                    "max_drift": round(max(c_drift, o_drift), 8),
                    "front_pts": front_pts,
                    "anytime_fronts": res.get("anytime_fronts", {}),
                }
                raw_runs.append(run_obj)
                print(
                    f"  seed={seed:3d} {mname:19s} | BestC={run_obj['best_cost']:8.1f} "
                    f"MinOm={run_obj['min_omega_late']:5.2f} Pts={run_obj['n_pareto_pts']:2d} "
                    f"OutT={out_t_cost:2d} MILP={run_obj['milp_calls']:2d} t={run_obj['runtime_s']:5.2f}s"
                )

    # Compute unified reference point per instance and evaluate exact Norm HV & Anytime HV
    ref_pts: dict[str, tuple[float, float]] = {}
    for iid, pts in pts_by_iid.items():
        max_c = max(pt[0] for pt in pts)
        max_o = max(pt[1] for pt in pts)
        ref_pts[iid] = (round(1.05 * max_c, 2), round(max(55.0, 1.05 * max_o), 2))

    csv_runs: list[dict[str, Any]] = []
    for r in raw_runs:
        rp = ref_pts[r["instance_id"]]
        r["norm_hv"] = norm_hv(r["front_pts"], rp)
        af = r["anytime_fronts"]
        r["hv_25pct"] = norm_hv(af.get("25pct", []), rp)
        r["hv_50pct"] = norm_hv(af.get("50pct", []), rp)
        r["hv_75pct"] = norm_hv(af.get("75pct", []), rp)
        r["hv_100pct"] = norm_hv(af.get("100pct", []), rp)
        csv_runs.append(
            {
                k: r[k]
                for k in (
                    "instance_id", "cohort", "layout", "fuzzy_regime", "seed", "method",
                    "budget_s", "runtime_s", "milp_calls", "n_pareto_pts", "weakly_dom_pts",
                    "archive_dom_pts", "dup_hits", "best_cost", "min_omega_late",
                    "outsourced_trips_min_cost", "outsourced_trips_min_risk", "norm_hv",
                    "hv_25pct", "hv_50pct", "hv_75pct", "hv_100pct", "validator_ok",
                )
            }
        )

    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    runs_csv_path = RESULTS_DIR / "largescale_test30_runs.csv"
    with runs_csv_path.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(csv_runs[0].keys()), lineterminator="\n")
        w.writeheader()
        w.writerows(csv_runs)

    # Aggregate 3-seed instance means (M = 30 per method)
    inst_means: list[dict[str, Any]] = []
    by_im: dict[tuple[str, str], list[dict[str, Any]]] = {}
    for r in csv_runs:
        by_im.setdefault((r["instance_id"], r["method"]), []).append(r)

    for e in entries:
        iid = e["instance_id"]
        for m in METHOD_ORDER:
            grp = by_im[(iid, m)]
            inst_means.append(
                {
                    "instance_id": iid,
                    "cohort": e["cohort"],
                    "method": m,
                    "mean_hv": statistics.mean(x["norm_hv"] for x in grp),
                    "std_hv": statistics.stdev(x["norm_hv"] for x in grp),
                    "mean_best_cost": statistics.mean(x["best_cost"] for x in grp),
                    "std_best_cost": statistics.stdev(x["best_cost"] for x in grp),
                    "mean_min_omega": statistics.mean(x["min_omega_late"] for x in grp),
                    "mean_n_pts": statistics.mean(x["n_pareto_pts"] for x in grp),
                    "mean_out_trips": statistics.mean(x["outsourced_trips_min_cost"] for x in grp),
                    "mean_milps": statistics.mean(x["milp_calls"] for x in grp),
                    "mean_time_s": statistics.mean(x["runtime_s"] for x in grp),
                    "mean_hv_25pct": statistics.mean(x["hv_25pct"] for x in grp),
                    "mean_hv_50pct": statistics.mean(x["hv_50pct"] for x in grp),
                    "mean_hv_75pct": statistics.mean(x["hv_75pct"] for x in grp),
                    "mean_hv_100pct": statistics.mean(x["hv_100pct"] for x in grp),
                }
            )

    imeans_csv_path = RESULTS_DIR / "largescale_test30_instance_means.csv"
    with imeans_csv_path.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(inst_means[0].keys()), lineterminator="\n")
        w.writeheader()
        w.writerows(inst_means)

    # Friedman & Wilcoxon-Holm tests on M = 30 instance means
    iids = [e["instance_id"] for e in entries]
    vec_hv = {m: [next(x["mean_hv"] for x in inst_means if x["instance_id"] == iid and x["method"] == m) for iid in iids] for m in METHOD_ORDER}
    vec_cost = {m: [next(x["mean_best_cost"] for x in inst_means if x["instance_id"] == iid and x["method"] == m) for iid in iids] for m in METHOD_ORDER}
    vec_om = {m: [next(x["mean_min_omega"] for x in inst_means if x["instance_id"] == iid and x["method"] == m) for iid in iids] for m in METHOD_ORDER}

    fr_hv = friedmanchisquare(*(vec_hv[m] for m in METHOD_ORDER))
    fr_cost = friedmanchisquare(*(vec_cost[m] for m in METHOD_ORDER))
    fr_om = friedmanchisquare(*(vec_om[m] for m in METHOD_ORDER))

    pairs = [
        ("Evo-HGS-LNS-9C", "ALNS-Base-9C"),
        ("Evo-HGS-LNS-9C", "A2-Beam-9C"),
        ("Corridor-A2-LNS-9C", "ALNS-Base-9C"),
        ("Corridor-A2-LNS-9C", "A2-Beam-9C"),
        ("Evo-HGS-LNS-9C", "Corridor-A2-LNS-9C"),
    ]
    p_hv_raw: list[float] = []
    p_cost_raw: list[float] = []
    pair_stats: list[dict[str, Any]] = []
    for a, b in pairs:
        va, vb = vec_hv[a], vec_hv[b]
        ca, cb = vec_cost[a], vec_cost[b]
        wins = sum(1 for x, y in zip(va, vb) if x > y + 1e-9)
        ties = sum(1 for x, y in zip(va, vb) if abs(x - y) <= 1e-9)
        losses = len(va) - wins - ties
        st_hv = wilcoxon(va, vb)
        st_c = wilcoxon(ca, cb)
        p_hv_raw.append(float(st_hv.pvalue))
        p_cost_raw.append(float(st_c.pvalue))
        pair_stats.append(
            {
                "pair": f"{a} vs {b}",
                "wtl_hv": f"{wins}W/{ties}T/{losses}L",
                "hv_p_raw": float(st_hv.pvalue),
                "cost_p_raw": float(st_c.pvalue),
            }
        )
    p_hv_holm = holm_bonferroni(p_hv_raw)
    p_cost_holm = holm_bonferroni(p_cost_raw)
    for row, ph, pc in zip(pair_stats, p_hv_holm, p_cost_holm):
        row["hv_p_holm"] = ph
        row["cost_p_holm"] = pc

    def _agg_table(filter_cohort: str | None = None) -> list[dict[str, Any]]:
        out = []
        sub_im = [x for x in inst_means if (filter_cohort is None or x["cohort"] == filter_cohort)]
        for m in METHOD_ORDER:
            rows_m = [x for x in sub_im if x["method"] == m]
            raw_m = [x for x in csv_runs if x["method"] == m and (filter_cohort is None or x["cohort"] == filter_cohort)]
            out.append(
                {
                    "method": m,
                    "hv_mean": statistics.mean(x["mean_hv"] for x in rows_m),
                    "hv_seed_std_mean": statistics.mean(x["std_hv"] for x in rows_m),
                    "cost_mean": statistics.mean(x["mean_best_cost"] for x in rows_m),
                    "cost_seed_std_mean": statistics.mean(x["std_best_cost"] for x in rows_m),
                    "om_mean": statistics.mean(x["mean_min_omega"] for x in rows_m),
                    "pts_mean": statistics.mean(x["mean_n_pts"] for x in rows_m),
                    "out_mean": statistics.mean(x["mean_out_trips"] for x in rows_m),
                    "milp_mean": statistics.mean(x["mean_milps"] for x in rows_m),
                    "time_mean": statistics.mean(x["mean_time_s"] for x in rows_m),
                    "wdom_total": sum(x["weakly_dom_pts"] for x in raw_m),
                    "arch_dom_mean": statistics.mean(x["archive_dom_pts"] for x in raw_m),
                    "hv_25": statistics.mean(x["mean_hv_25pct"] for x in rows_m),
                    "hv_50": statistics.mean(x["mean_hv_50pct"] for x in rows_m),
                    "hv_75": statistics.mean(x["mean_hv_75pct"] for x in rows_m),
                    "hv_100": statistics.mean(x["mean_hv_100pct"] for x in rows_m),
                }
            )
        return out

    overall_tbl = _agg_table(None)
    cohort_tbls = {c: _agg_table(c) for c in ("n100", "n200", "n300", "n400")}

    # Early-vs-Late audit summary by regime
    regime_summary: dict[str, dict[str, float]] = {}
    for reg in ("consensus_low_spread", "moderate_epistemic", "high_conflict_svns"):
        sub = [x for x in el_audit_rows if x["fuzzy_regime"] == reg]
        if sub:
            ds = [x["delta_late_minus_early"] for x in sub]
            regime_summary[reg] = {
                "count": len(sub),
                "mean_delta_el": statistics.mean(ds),
                "min_delta_el": min(ds),
                "max_delta_el": max(ds),
            }

    total_wall_s = time.perf_counter() - t_start_all
    summary_json = {
        "total_runs": len(csv_runs),
        "validator_pass_count": sum(1 for r in csv_runs if r["validator_ok"]),
        "total_benchmark_wall_s": total_wall_s,
        "friedman": {
            "hv_chi2": float(fr_hv.statistic), "hv_p": float(fr_hv.pvalue),
            "cost_chi2": float(fr_cost.statistic), "cost_p": float(fr_cost.pvalue),
            "omega_chi2": float(fr_om.statistic), "omega_p": float(fr_om.pvalue),
        },
        "wilcoxon_holm": pair_stats,
        "overall": overall_tbl,
        "cohorts": cohort_tbls,
        "early_vs_late_audit": regime_summary,
    }
    (RESULTS_DIR / "largescale_test30_summary.json").write_text(
        json.dumps(summary_json, indent=2) + "\n", encoding="utf-8"
    )

    md = [
        "# Large-Scale Multi-Depot Pure BA-VRP Benchmark Report (`n = 100, 200, 300, 400`, 9C + Late-Defuzz)",
        "",
        "- **Scope:** Strictly Pure Fixed-Station BA-VRP (`y_bar_w` exogenous, ZERO LRP `y_w` / `f_w`).",
        f"- **Independent Test Suite (`TestLarge30`):** `30` unseen instances (`8 n100 + 8 n200 + 8 n300 + 6 n400`) × `3` seeds (`42, 142, 242`) × `4` methods = **`{len(csv_runs)}` runs**.",
        f"- **Equal Wall-Clock Budgets:** `n100=4.0s, n200=6.0s, n300=8.0s, n400=10.0s` (single-process sequential execution).",
        f"- **Independent Validation:** **`{summary_json['validator_pass_count']}/{len(csv_runs)}` (`100%`)** of all returned Pareto solutions passed unmodified `validator.validate_pure_vrp_solution(..., defuzz_timing='late')`.",
        "",
        "## 1. Overall Results (`M = 30` Unseen Test Instances, 3-Seed Mean ± Within-Instance Seed Std)",
        "",
        f"- **Friedman Omnibus (`df = 3`):** Norm HV $\\chi^2 = {fr_hv.statistic:.2f}$ ($p = {fr_hv.pvalue:.3e}$), Best Cost $\\chi^2 = {fr_cost.statistic:.2f}$ ($p = {fr_cost.pvalue:.3e}$), Min $\\Omega_{{\\text{{late}}}}$ $\\chi^2 = {fr_om.statistic:.2f}$ ($p = {fr_om.pvalue:.3e}$).",
        "",
        "| Method | Mean Norm HV (± seed std) | Best Cost (± seed std) | Min Omega_late | Pareto Pts | Outsourced Trips | MILP Calls | WDom | Time (s) |",
        "|:---|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for r in overall_tbl:
        md.append(
            f"| `{r['method']}` | {r['hv_mean']:.4f} ± {r['hv_seed_std_mean']:.4f} | "
            f"{r['cost_mean']:.1f} ± {r['cost_seed_std_mean']:.1f} | {r['om_mean']:.2f} | "
            f"{r['pts_mean']:.2f} | {r['out_mean']:.2f} | {r['milp_mean']:.1f} | {r['wdom_total']} | {r['time_mean']:.3f} |"
        )

    md.extend(["", "## 2. Per-Cohort Breakdown (`n = 100, 200, 300, 400`)", ""])
    for c in ("n100", "n200", "n300", "n400"):
        md.extend(
            [
                f"### Cohort `{c}` (`T_max = {TIME_BUDGET_BY_COHORT[c]:.1f}s`)",
                "",
                "| Method | Mean Norm HV | Best Cost | Min Omega_late | Pareto Pts | Outsourced Trips | MILP Calls | Time (s) |",
                "|:---|---:|---:|---:|---:|---:|---:|---:|",
            ]
        )
        for r in cohort_tbls[c]:
            md.append(
                f"| `{r['method']}` | {r['hv_mean']:.4f} | {r['cost_mean']:.1f} | {r['om_mean']:.2f} | "
                f"{r['pts_mean']:.2f} | {r['out_mean']:.2f} | {r['milp_mean']:.1f} | {r['time_mean']:.3f} |"
            )
        md.append("")

    md.extend(
        [
            "## 3. Anytime Hypervolume Convergence (`25% -> 50% -> 75% -> 100%` of Equal Time Budget)",
            "",
            "| Method | HV @ 25% | HV @ 50% | HV @ 75% | HV @ 100% |",
            "|:---|---:|---:|---:|---:|",
        ]
    )
    for r in overall_tbl:
        md.append(f"| `{r['method']}` | {r['hv_25']:.4f} | {r['hv_50']:.4f} | {r['hv_75']:.4f} | {r['hv_100']:.4f} |")

    md.extend(
        [
            "",
            "## 4. Paired Wilcoxon Signed-Rank Tests with Holm-Bonferroni Correction (`M = 30`)",
            "",
            "| Comparison | W/T/L (HV) | HV p (raw) | HV p (Holm) | Cost p (raw) | Cost p (Holm) |",
            "|:---|:---:|---:|---:|---:|---:|",
        ]
    )
    for ps in pair_stats:
        md.append(
            f"| `{ps['pair']}` | {ps['wtl_hv']} | {ps['hv_p_raw']:.3e} | {ps['hv_p_holm']:.3e} | "
            f"{ps['cost_p_raw']:.3e} | {ps['cost_p_holm']:.3e} |"
        )

    md.extend(
        [
            "",
            "## 5. Large-Scale Early-vs-Late Defuzzification Epistemic Audit (`alpha = 0.80`)",
            "",
            "| Uncertainty Regime | Samples | Mean `Omega_late - Omega_early` | Min Gap | Max Gap |",
            "|:---|---:|---:|---:|---:|",
        ]
    )
    for reg, st in regime_summary.items():
        md.append(
            f"| `{reg}` | {st['count']} | {st['mean_delta_el']:+.4f} | {st['min_delta_el']:+.4f} | {st['max_delta_el']:+.4f} |"
        )

    (RESULTS_DIR / "LARGESCALE_N100_N400_BENCHMARK_REPORT.md").write_text(
        "\n".join(md) + "\n", encoding="utf-8"
    )
    print(f"\nCOMPLETED ALL {len(csv_runs)} TESTLARGE30 RUNS IN {total_wall_s:.1f}s!")


if __name__ == "__main__":
    main()
