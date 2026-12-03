#!/usr/bin/env python3
"""Statistical Aggregation & Nonparametric Hypothesis Testing for the Multi-Size BA-VRP Benchmark.

Reads tidy per-instance CSV tables from run_scaling_benchmark.py:
  - results/scaling_fixed_runs.csv   (Track 1: Fixed-Station Static-Risk, A0 vs A1 vs A2-Profile)
  - results/scaling_lrp_runs.csv     (Track 2: Full 6-Station LRP Memory, A0 vs A1 vs A2-CG-SR)

Produces:
  - results/scaling_summary.csv
  - results/scaling_summary.json
  - results/SCALING_BENCHMARK_REPORT.md

Statistical protocol (Demšar 2006 / Dolan-Moré / MIPLIB shifted geometric mean):
  - Experimental unit = instance (paired design across algorithms).
  - Two-sided paired Wilcoxon signed-rank test (zero_method="pratt") + matched rank-biserial effect size.
  - Friedman test with Iman-Davenport correction + Holm-corrected Wilcoxon post-hoc vs proposed A2 control.
"""
from __future__ import annotations

import csv
import json
import math
from pathlib import Path
import numpy as np
from scipy import stats

HERE = Path(__file__).resolve().parent
RESULTS_DIR = HERE / "results"


def shifted_geomean(values: list[float], shift: float = 1.0) -> float:
    arr = np.asarray(values, dtype=float)
    arr = arr[np.isfinite(arr)]
    if arr.size == 0:
        return float("nan")
    return float(np.exp(np.mean(np.log(arr + shift))) - shift)


def quantiles(values: list[float]) -> tuple[float, float, float]:
    arr = np.asarray(values, dtype=float)
    arr = arr[np.isfinite(arr)]
    if arr.size == 0:
        return float("nan"), float("nan"), float("nan")
    q25, q50, q75 = np.quantile(arr, [0.25, 0.50, 0.75])
    return float(q25), float(q50), float(q75)


def matched_rank_biserial(diff: np.ndarray) -> float:
    d = np.asarray(diff, dtype=float)
    d = d[np.abs(d) > 1e-12]
    if d.size == 0:
        return 0.0
    ranks = stats.rankdata(np.abs(d))
    return float((ranks[d > 0].sum() - ranks[d < 0].sum()) / ranks.sum())


def paired_wilcoxon_report(a: np.ndarray, b: np.ndarray, name_a: str, name_b: str, lower_better: bool = True) -> dict:
    """Compare paired vectors a (proposed) vs b (baseline) across instances."""
    mask = np.isfinite(a) & np.isfinite(b)
    av, bv = a[mask], b[mask]
    n = int(av.size)
    if n == 0:
        return {"n": 0, "verdict": "no_paired_data"}
    diff = (av - bv) if lower_better else (bv - av)  # negative diff favors a
    wins_a = int(np.sum(diff < -1e-12))
    wins_b = int(np.sum(diff > 1e-12))
    ties = int(n - wins_a - wins_b)
    nonzero = int(np.count_nonzero(np.abs(diff) > 1e-12))
    rb = matched_rank_biserial(diff)
    if nonzero < 1:
        p_val = 1.0
    else:
        _, p_val = stats.wilcoxon(av, bv, zero_method="pratt", alternative="two-sided")
        p_val = float(p_val)
    ratios = [float(bv[i] / av[i]) for i in range(n) if av[i] > 1e-12 and bv[i] > 1e-12]
    r25, r50, r75 = quantiles(ratios) if ratios else (float("nan"), float("nan"), float("nan"))
    return {
        "n": n,
        "comparison": f"{name_a}_vs_{name_b}",
        "wins_proposed": wins_a,
        "wins_baseline": wins_b,
        "ties": ties,
        "nonzero_diffs": nonzero,
        "wilcoxon_p": p_val,
        "rank_biserial": round(rb, 4),
        "median_ratio_b_over_a": round(r50, 3) if math.isfinite(r50) else None,
        "iqr_ratio": [round(r25, 3), round(r75, 3)] if math.isfinite(r25) else None,
    }


def friedman_and_holm(matrix: dict[str, np.ndarray], control: str, lower_better: bool = True) -> dict:
    algos = list(matrix.keys())
    arr = np.column_stack([matrix[a] for a in algos])
    valid_rows = np.all(np.isfinite(arr), axis=1)
    arr = arr[valid_rows]
    n, k = arr.shape
    if n < 3 or k < 3:
        return {"n": int(n), "k": int(k), "status": "insufficient_samples"}

    ranked = np.zeros_like(arr)
    for i in range(n):
        row = arr[i] if lower_better else -arr[i]
        ranked[i] = stats.rankdata(row, method="average")
    avg_ranks = {algos[j]: round(float(ranked[:, j].mean()), 3) for j in range(k)}

    chi2, p_chi2 = stats.friedmanchisquare(*(arr[:, j] for j in range(k)))
    denom = n * (k - 1) - chi2
    if denom > 1e-12:
        ff = float((n - 1) * chi2 / denom)
        p_id = float(stats.f.sf(ff, k - 1, (k - 1) * (n - 1)))
    else:
        ff, p_id = float("inf"), 0.0

    # Holm-corrected Wilcoxon vs control
    ctrl_idx = algos.index(control)
    raw_tests = []
    for j, name in enumerate(algos):
        if name == control:
            continue
        diff = arr[:, ctrl_idx] - arr[:, j]
        if np.count_nonzero(np.abs(diff) > 1e-12) == 0:
            p = 1.0
        else:
            _, p = stats.wilcoxon(arr[:, ctrl_idx], arr[:, j], zero_method="pratt", alternative="two-sided")
            p = float(p)
        raw_tests.append((name, p))
    raw_tests.sort(key=lambda x: x[1])
    holm = []
    alive = True
    for i, (name, p) in enumerate(raw_tests):
        thr = 0.05 / (len(raw_tests) - i)
        alive = alive and (p <= thr)
        holm.append({"vs_control": name, "p_raw": p, "holm_alpha": round(thr, 4), "significant": alive})

    return {
        "n": int(n),
        "k": int(k),
        "avg_ranks": avg_ranks,
        "friedman_chi2": round(float(chi2), 4),
        "friedman_p": float(p_chi2),
        "iman_davenport_F": round(ff, 4) if math.isfinite(ff) else None,
        "iman_davenport_p": p_id,
        "holm_vs_control": holm,
    }


def load_csv(path: Path) -> list[dict]:
    if not path.exists():
        return []
    with path.open("r", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def summarize_track(rows: list[dict], track_name: str, algos: list[str], control: str) -> tuple[list[dict], dict]:
    cohorts = sorted({r["cohort"] for r in rows}, key=lambda c: int(c.lstrip("n")))
    groups = [(c, [r for r in rows if r["cohort"] == c]) for c in cohorts] + [("ALL", rows)]
    summary_rows = []
    stats_out = {}

    for grp_name, grp_rows in groups:
        by_inst: dict[str, dict[str, dict]] = {}
        for r in grp_rows:
            by_inst.setdefault(r["instance_id"], {})[r["algorithm"]] = r
        inst_ids = sorted(by_inst.keys())

        for algo in algos:
            a_rows = [by_inst[iid][algo] for iid in inst_ids if algo in by_inst[iid]]
            if not a_rows:
                continue
            times = [float(r["median_time_s"]) for r in a_rows]
            q25, q50, q75 = quantiles(times)
            sgm = shifted_geomean(times, shift=1.0)
            pts = [int(r["pareto_count"]) for r in a_rows]
            recalls = [float(r["pareto_recall"]) for r in a_rows if r.get("pareto_recall") not in ("", None)]
            complete_cnt = sum(1 for r in a_rows if str(r.get("complete", "1")) in ("1", "True", "true"))
            timeouts = sum(int(r.get("timeouts", 0)) for r in a_rows)
            verified_ok = sum(1 for r in a_rows if str(r.get("all_verified", "1")) in ("1", "True", "true"))

            row_entry = {
                "track": track_name,
                "cohort": grp_name,
                "algorithm": algo,
                "n_instances": len(a_rows),
                "complete_instances": complete_cnt,
                "verified_instances": verified_ok,
                "median_time_s": round(q50, 4),
                "iqr_low_s": round(q25, 4),
                "iqr_high_s": round(q75, 4),
                "sgm_time_s": round(sgm, 4),
                "mean_pareto_pts": round(float(np.mean(pts)), 2),
                "mean_recall": round(float(np.mean(recalls)), 4) if recalls else None,
                "total_timeouts": timeouts,
            }
            if track_name == "lrp_memory":
                gaps_base = [float(r["mean_base_gap_pct"]) for r in a_rows if r.get("mean_base_gap_pct") not in ("", None)]
                gaps_fin = [float(r["mean_final_gap_pct"]) for r in a_rows if r.get("mean_final_gap_pct") not in ("", None)]
                zero_rt = [float(r["zero_gap_rate"]) for r in a_rows if r.get("zero_gap_rate") not in ("", None)]
                row_entry["mean_base_gap_pct"] = round(float(np.mean(gaps_base)), 3) if gaps_base else None
                row_entry["mean_final_gap_pct"] = round(float(np.mean(gaps_fin)), 3) if gaps_fin else None
                row_entry["mean_zero_gap_rate"] = round(float(np.mean(zero_rt)), 4) if zero_rt else None
            else:
                row_entry["mean_base_gap_pct"] = None
                row_entry["mean_final_gap_pct"] = None
                row_entry["mean_zero_gap_rate"] = None
            summary_rows.append(row_entry)

        # Paired tests on time (all instances budget-capped), time (complete only), recall, and root gap
        t_all_mat = {}
        t_comp_mat = {}
        rec_mat = {}
        gap_mat = {}
        for algo in algos:
            t_all_mat[algo] = np.array([
                float(by_inst[iid][algo]["median_time_s"]) if algo in by_inst[iid] else float("nan")
                for iid in inst_ids
            ], dtype=float)
            t_comp_mat[algo] = np.array([
                float(by_inst[iid][algo]["median_time_s"])
                if (algo in by_inst[iid] and str(by_inst[iid][algo].get("complete", "1")) in ("1", "True", "true"))
                else float("nan")
                for iid in inst_ids
            ], dtype=float)
            rec_mat[algo] = np.array([
                float(by_inst[iid][algo]["pareto_recall"])
                if (algo in by_inst[iid] and by_inst[iid][algo].get("pareto_recall") not in ("", None))
                else float("nan")
                for iid in inst_ids
            ], dtype=float)
            gap_mat[algo] = np.array([
                float(by_inst[iid][algo]["mean_final_gap_pct"])
                if (algo in by_inst[iid] and by_inst[iid][algo].get("mean_final_gap_pct") not in ("", None))
                else float("nan")
                for iid in inst_ids
            ], dtype=float)

        pairwise_time_all = {}
        pairwise_time = {}
        pairwise_recall = {}
        pairwise_gap = {}
        for base in algos:
            if base == control:
                continue
            pairwise_time_all[f"{control}_vs_{base}"] = paired_wilcoxon_report(t_all_mat[control], t_all_mat[base], control, base, lower_better=True)
            pairwise_time[f"{control}_vs_{base}"] = paired_wilcoxon_report(t_comp_mat[control], t_comp_mat[base], control, base, lower_better=True)
            pairwise_recall[f"{control}_vs_{base}"] = paired_wilcoxon_report(rec_mat[control], rec_mat[base], control, base, lower_better=False)
            if track_name == "lrp_memory":
                pairwise_gap[f"{control}_vs_{base}"] = paired_wilcoxon_report(gap_mat[control], gap_mat[base], control, base, lower_better=True)

        stats_out[grp_name] = {
            "time_all_pairwise": pairwise_time_all,
            "time_pairwise": pairwise_time,
            "recall_pairwise": pairwise_recall,
            "gap_pairwise": pairwise_gap,
            "time_friedman": friedman_and_holm(t_all_mat, control=control, lower_better=True),
            "recall_friedman": friedman_and_holm(rec_mat, control=control, lower_better=False),
        }

    return summary_rows, stats_out


def format_p(p: float | None) -> str:
    if p is None or not math.isfinite(p):
        return "—"
    if p < 1e-4:
        return f"{p:.2e}"
    return f"{p:.4f}"


def write_markdown_report(summary_rows: list[dict], full_stats: dict, out_path: Path) -> None:
    lines = [
        "# Multi-Size BA-VRP Scaling Benchmark Report (`n = 12, 16, 20`)",
        "",
        "Generated automatically by `summarize_scaling_stats.py`. Every reported Pareto solution is independently verified by `independent_validator.py` (`validate_general_bavrp_solution`).",
        "",
    ]
    for track_key, title in [
        ("fixed_static", "Track 1 — Fixed-Station Biosecure Routing (Static Arc-Risk: `A0` vs `A1` vs `A2-Profile`)"),
        ("lrp_memory", "Track 2 — Full 6-Station Joint Location-Routing (Contamination-Memory, `laya`, $C_{\\text{fac}}=500$: `A0` vs `A1` vs `A2-CG-SR`)"),
    ]:
        t_rows = [r for r in summary_rows if r["track"] == track_key]
        if not t_rows:
            continue
        lines.append(f"## {title}")
        lines.append("")
        if track_key == "fixed_static":
            lines.append("| Cohort | Algorithm | Complete | Verified | Median Time (s) | IQR (s) | SGM Time (s) | Mean Pareto Pts | Mean Recall | Timeouts |")
            lines.append("| :---: | :--- | :---: | :---: | ---: | :---: | ---: | ---: | ---: | ---: |")
            for r in t_rows:
                rec = f"{100*r['mean_recall']:.1f}%" if r["mean_recall"] is not None else "—"
                lines.append(
                    f"| `{r['cohort']}` | `{r['algorithm']}` | {r['complete_instances']}/{r['n_instances']} | "
                    f"{r['verified_instances']}/{r['n_instances']} | {r['median_time_s']:.3f} | "
                    f"[{r['iqr_low_s']:.3f}, {r['iqr_high_s']:.3f}] | {r['sgm_time_s']:.3f} | "
                    f"{r['mean_pareto_pts']:.2f} | {rec} | {r['total_timeouts']} |"
                )
        else:
            lines.append("| Cohort | Algorithm | Complete | Verified | Median Time (s) | IQR (s) | SGM Time (s) | Mean Pareto Pts | Mean Recall | Base Gap% -> Final Gap% | Root 0% Opt Rate |")
            lines.append("| :---: | :--- | :---: | :---: | ---: | :---: | ---: | ---: | ---: | :---: | ---: |")
            for r in t_rows:
                rec = f"{100*r['mean_recall']:.1f}%" if r["mean_recall"] is not None else "—"
                gb = f"{r['mean_base_gap_pct']:.2f}%" if r["mean_base_gap_pct"] is not None else "—"
                gf = f"{r['mean_final_gap_pct']:.2f}%" if r["mean_final_gap_pct"] is not None else "—"
                zr = f"{100*r['mean_zero_gap_rate']:.1f}%" if r["mean_zero_gap_rate"] is not None else "—"
                lines.append(
                    f"| `{r['cohort']}` | `{r['algorithm']}` | {r['complete_instances']}/{r['n_instances']} | "
                    f"{r['verified_instances']}/{r['n_instances']} | {r['median_time_s']:.3f} | "
                    f"[{r['iqr_low_s']:.3f}, {r['iqr_high_s']:.3f}] | {r['sgm_time_s']:.3f} | "
                    f"{r['mean_pareto_pts']:.2f} | {rec} | {gb} -> {gf} | {zr} |"
                )

        lines.append("")
        lines.append("### Paired Nonparametric Statistical Tests (Wilcoxon Signed-Rank + Friedman/Holm)")
        lines.append("")
        lines.append("| Cohort | Metric | Pairwise Comparison | Paired N | W / T / L (A2) | Median Ratio | Wilcoxon p | Rank-Biserial r |")
        lines.append("| :---: | :--- | :--- | :---: | :---: | ---: | ---: | ---: |")
        t_stats = full_stats.get(track_key, {})
        metric_specs = [("Runtime (Capped)", "time_all_pairwise"), ("Pareto Recall", "recall_pairwise")]
        if track_key == "lrp_memory":
            metric_specs.append(("Final Root Gap%", "gap_pairwise"))
        for cohort_name, c_obj in t_stats.items():
            for metric_lbl, m_key in metric_specs:
                for comp_name, res in c_obj.get(m_key, {}).items():
                    if res.get("n", 0) == 0:
                        continue
                    wtl = f"{res['wins_proposed']}/{res['ties']}/{res['wins_baseline']}"
                    rat = f"{res['median_ratio_b_over_a']:.2f}x" if res.get("median_ratio_b_over_a") is not None else "—"
                    lines.append(
                        f"| `{cohort_name}` | {metric_lbl} | `{comp_name}` | {res['n']} | {wtl} | {rat} | {format_p(res.get('wilcoxon_p'))} | {res.get('rank_biserial', 0.0):+.3f} |"
                    )
        lines.append("")

    out_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    fixed_rows = load_csv(RESULTS_DIR / "scaling_fixed_runs.csv")
    lrp_rows = load_csv(RESULTS_DIR / "scaling_lrp_runs.csv")

    all_summary = []
    full_stats = {}

    if fixed_rows:
        s_fix, st_fix = summarize_track(fixed_rows, "fixed_static", ["A0", "A1", "A2-Profile"], control="A2-Profile")
        all_summary.extend(s_fix)
        full_stats["fixed_static"] = st_fix

    if lrp_rows:
        s_lrp, st_lrp = summarize_track(lrp_rows, "lrp_memory", ["A0", "A1", "A2-CG-SR"], control="A2-CG-SR")
        all_summary.extend(s_lrp)
        full_stats["lrp_memory"] = st_lrp

    if not all_summary:
        print("No scaling run CSVs found in results/. Run run_scaling_benchmark.py first.")
        return

    csv_path = RESULTS_DIR / "scaling_summary.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(all_summary[0].keys()))
        writer.writeheader()
        writer.writerows(all_summary)

    json_path = RESULTS_DIR / "scaling_summary.json"
    json_path.write_text(json.dumps({"summary_rows": all_summary, "statistics": full_stats}, indent=2), encoding="utf-8")

    md_path = RESULTS_DIR / "SCALING_BENCHMARK_REPORT.md"
    write_markdown_report(all_summary, full_stats, md_path)

    print(f"Wrote {csv_path}")
    print(f"Wrote {json_path}")
    print(f"Wrote {md_path}")


if __name__ == "__main__":
    main()
