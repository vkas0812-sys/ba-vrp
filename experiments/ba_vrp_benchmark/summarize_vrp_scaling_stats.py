#!/usr/bin/env python3
"""Statistical Aggregation & Nonparametric Hypothesis Testing for Fixed-Station BA-VRP (M = 55).

Reads `results/scaling_fixed_runs.csv` and produces:
  - `results/vrp_scaling_summary.csv`
  - `results/vrp_scaling_summary.json`
  - `results/VRP_SCALING_BENCHMARK_REPORT.md`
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
    return float(np.exp(np.mean(np.log(arr + shift))) - shift) if arr.size else float("nan")


def quantiles(values: list[float]) -> tuple[float, float, float]:
    arr = np.asarray(values, dtype=float)
    arr = arr[np.isfinite(arr)]
    if not arr.size:
        return float("nan"), float("nan"), float("nan")
    q25, q50, q75 = np.quantile(arr, [0.25, 0.50, 0.75])
    return float(q25), float(q50), float(q75)


def matched_rank_biserial(diff: np.ndarray) -> float:
    d = np.asarray(diff, dtype=float)
    d = d[np.abs(d) > 1e-12]
    if not d.size:
        return 0.0
    ranks = stats.rankdata(np.abs(d))
    return float((ranks[d > 0].sum() - ranks[d < 0].sum()) / ranks.sum())


def paired_wilcoxon_report(a: np.ndarray, b: np.ndarray, name_a: str, name_b: str, lower_better: bool = True) -> dict:
    mask = np.isfinite(a) & np.isfinite(b)
    av, bv = a[mask], b[mask]
    n = int(av.size)
    if n == 0:
        return {"n": 0, "verdict": "no_paired_data"}
    diff = (av - bv) if lower_better else (bv - av)
    wins_a = int(np.sum(diff < -1e-12))
    wins_b = int(np.sum(diff > 1e-12))
    ties = int(n - wins_a - wins_b)
    nonzero = int(np.count_nonzero(np.abs(diff) > 1e-12))
    rb = matched_rank_biserial(diff)
    p_val = 1.0 if nonzero < 1 else float(stats.wilcoxon(av, bv, zero_method="pratt", alternative="two-sided")[1])
    ratios = [float(bv[i] / av[i]) for i in range(n) if av[i] > 1e-12 and bv[i] > 1e-12]
    r25, r50, r75 = quantiles(ratios) if ratios else (float("nan"), float("nan"), float("nan"))
    return {
        "n": n, "comparison": f"{name_a}_vs_{name_b}",
        "wins_proposed": wins_a, "wins_baseline": wins_b, "ties": ties, "nonzero_diffs": nonzero,
        "wilcoxon_p": p_val, "rank_biserial": round(rb, 4),
        "median_ratio_b_over_a": round(r50, 3) if math.isfinite(r50) else None,
        "iqr_ratio": [round(r25, 3), round(r75, 3)] if math.isfinite(r25) else None,
    }


def friedman_and_holm(matrix: dict[str, np.ndarray], control: str, lower_better: bool = True) -> dict:
    algos = list(matrix.keys())
    arr = np.column_stack([matrix[a] for a in algos])
    arr = arr[np.all(np.isfinite(arr), axis=1)]
    n, k = arr.shape
    if n < 3 or k < 3:
        return {"n": int(n), "k": int(k), "status": "insufficient_samples"}
    ranked = np.column_stack([stats.rankdata(arr[i] if lower_better else -arr[i], method="average") for i in range(n)]).T
    avg_ranks = {algos[j]: round(float(ranked[:, j].mean()), 3) for j in range(k)}
    chi2, p_chi2 = stats.friedmanchisquare(*(arr[:, j] for j in range(k)))
    denom = n * (k - 1) - chi2
    ff = float((n - 1) * chi2 / denom) if denom > 1e-12 else float("inf")
    p_id = float(stats.f.sf(ff, k - 1, (k - 1) * (n - 1))) if denom > 1e-12 else 0.0
    ctrl_idx = algos.index(control)
    raw_tests = []
    for j, name in enumerate(algos):
        if name == control:
            continue
        diff = arr[:, ctrl_idx] - arr[:, j]
        p = 1.0 if np.count_nonzero(np.abs(diff) > 1e-12) == 0 else float(stats.wilcoxon(arr[:, ctrl_idx], arr[:, j], zero_method="pratt")[1])
        raw_tests.append((name, p))
    raw_tests.sort(key=lambda x: x[1])
    holm, alive = [], True
    for i, (name, p) in enumerate(raw_tests):
        thr = 0.05 / (len(raw_tests) - i)
        alive = alive and (p <= thr)
        holm.append({"vs_control": name, "p_raw": p, "holm_alpha": round(thr, 4), "significant": alive})
    return {
        "n": int(n), "k": int(k), "avg_ranks": avg_ranks,
        "friedman_chi2": round(float(chi2), 4), "friedman_p": float(p_chi2),
        "iman_davenport_F": round(ff, 4) if math.isfinite(ff) else None, "iman_davenport_p": p_id,
        "holm_vs_control": holm,
    }


def format_p(p: float | None) -> str:
    if p is None or not math.isfinite(p):
        return "—"
    return f"{p:.2e}" if p < 1e-4 else f"{p:.4f}"


def main() -> None:
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    with (RESULTS_DIR / "scaling_fixed_runs.csv").open("r", encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))

    algos = ["A0", "A1", "A2-Profile"]
    control = "A2-Profile"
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
            times = [float(r["median_time_s"]) for r in a_rows]
            q25, q50, q75 = quantiles(times)
            recalls = [float(r["pareto_recall"]) for r in a_rows]
            summary_rows.append({
                "cohort": grp_name,
                "algorithm": algo,
                "n_instances": len(a_rows),
                "complete_instances": sum(1 for r in a_rows if str(r["complete"]) == "1"),
                "verified_instances": sum(1 for r in a_rows if str(r["all_verified"]) == "1"),
                "median_time_s": round(q50, 4),
                "iqr_low_s": round(q25, 4),
                "iqr_high_s": round(q75, 4),
                "sgm_time_s": round(shifted_geomean(times), 4),
                "mean_pareto_pts": round(float(np.mean([int(r["pareto_count"]) for r in a_rows])), 2),
                "mean_recall": round(float(np.mean(recalls)), 4),
                "total_timeouts": sum(int(r["timeouts"]) for r in a_rows),
            })

        t_mat = {a: np.array([float(by_inst[i][a]["median_time_s"]) for i in inst_ids]) for a in algos}
        r_mat = {a: np.array([float(by_inst[i][a]["pareto_recall"]) for i in inst_ids]) for a in algos}
        stats_out[grp_name] = {
            "time_all_pairwise": {f"{control}_vs_{b}": paired_wilcoxon_report(t_mat[control], t_mat[b], control, b, True) for b in ("A0", "A1")},
            "recall_pairwise": {f"{control}_vs_{b}": paired_wilcoxon_report(r_mat[control], r_mat[b], control, b, False) for b in ("A0", "A1")},
            "time_friedman": friedman_and_holm(t_mat, control, True),
            "recall_friedman": friedman_and_holm(r_mat, control, False),
        }

    csv_out = RESULTS_DIR / "vrp_scaling_summary.csv"
    with csv_out.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(summary_rows[0].keys()))
        w.writeheader()
        w.writerows(summary_rows)

    json_out = RESULTS_DIR / "vrp_scaling_summary.json"
    json_out.write_text(json.dumps({"summary": summary_rows, "statistics": stats_out}, indent=2), encoding="utf-8")

    md = [
        "# Multi-Size Fixed-Station BA-VRP Scaling Benchmark Report (`n = 12, 16, 20`; `M = 55` Instances)",
        "",
        "Paper 1 & Master's Thesis (`vkas0812-sys/ba-vrp`). Every Pareto solution is independently validated by `validate_general_bavrp_solution`.",
        "",
        "| Cohort | Algorithm | Complete | Verified | Median Time (s) | IQR (s) | SGM Time (s) | Mean Pareto Pts | Mean Recall | Timeouts |",
        "| :---: | :--- | :---: | :---: | ---: | :---: | ---: | ---: | ---: | ---: |",
    ]
    for r in summary_rows:
        md.append(
            f"| `{r['cohort']}` | `{r['algorithm']}` | {r['complete_instances']}/{r['n_instances']} | "
            f"{r['verified_instances']}/{r['n_instances']} | {r['median_time_s']:.3f} | "
            f"[{r['iqr_low_s']:.3f}, {r['iqr_high_s']:.3f}] | {r['sgm_time_s']:.3f} | "
            f"{r['mean_pareto_pts']:.2f} | {100*r['mean_recall']:.1f}% | {r['total_timeouts']} |"
        )
    md.extend([
        "",
        "## Paired Nonparametric Statistical Tests (Wilcoxon Signed-Rank + Friedman/Holm)",
        "",
        "| Cohort | Metric | Pairwise Comparison | Paired N | W / T / L (`A2-Profile`) | Median Ratio | Wilcoxon $p$ | Rank-Biserial $r$ |",
        "| :---: | :--- | :--- | :---: | :---: | ---: | ---: | ---: |",
    ])
    for cname, cobj in stats_out.items():
        for lbl, key in [("Runtime (Capped)", "time_all_pairwise"), ("Pareto Recall", "recall_pairwise")]:
            for comp, res in cobj[key].items():
                wtl = f"{res['wins_proposed']}/{res['ties']}/{res['wins_baseline']}"
                rat = f"{res['median_ratio_b_over_a']:.2f}x" if res.get("median_ratio_b_over_a") is not None else "—"
                md.append(f"| `{cname}` | {lbl} | `{comp}` | {res['n']} | {wtl} | {rat} | {format_p(res.get('wilcoxon_p'))} | {res.get('rank_biserial', 0.0):+.3f} |")

    md_out = RESULTS_DIR / "VRP_SCALING_BENCHMARK_REPORT.md"
    md_out.write_text("\n".join(md) + "\n", encoding="utf-8")
    print(f"Wrote {csv_out}, {json_out}, and {md_out}")


if __name__ == "__main__":
    main()
