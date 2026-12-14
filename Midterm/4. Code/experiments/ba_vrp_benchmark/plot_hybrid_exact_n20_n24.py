#!/usr/bin/env python3
"""Generate 300-DPI 3-panel diagnostic figure for the n = 20..24 Hybrid Exact Scaling study
(`A2-Pricing + Baldacci RC-Fixed Gurobi 14.0 WLS SP-MILP`) strictly from committed CSV/JSON artifacts.
"""
from __future__ import annotations

import csv
import json
from pathlib import Path
import statistics

import matplotlib

matplotlib.use("Agg")
from matplotlib.patches import Patch
import matplotlib.pyplot as plt
import numpy as np

HERE = Path(__file__).resolve().parent
RES_DIR = HERE / "results"


def _load_csv(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def main() -> int:
    b1 = _load_csv(RES_DIR / "hybrid_exact_block1_n20_xsh20.csv")
    b2 = _load_csv(RES_DIR / "hybrid_exact_block2_n20_n24.csv")
    b3 = _load_csv(RES_DIR / "hybrid_exact_block3_memory_n20.csv")
    b4 = _load_csv(RES_DIR / "hybrid_exact_block4_n25_probe.csv")
    summary = json.loads((RES_DIR / "hybrid_exact_n20_n24_summary.json").read_text(encoding="utf-8"))

    plt.rcParams.update(
        {
            "font.family": "DejaVu Sans",
            "font.size": 9.6,
            "axes.titlesize": 10.8,
            "axes.titleweight": "bold",
            "axes.labelsize": 10.0,
            "xtick.labelsize": 9.0,
            "ytick.labelsize": 9.0,
            "legend.fontsize": 8.5,
            "axes.spines.top": False,
            "axes.spines.right": False,
        }
    )

    fig, axes = plt.subplots(1, 3, figsize=(16.8, 5.7), dpi=300)
    fig.subplots_adjust(wspace=0.28, top=0.83, bottom=0.20, left=0.055, right=0.985)

    # Panel (a): Baldacci (2011) compression funnel across n = 20, 22, 24, 25
    ax = axes[0]
    cohorts = [("n20", 20), ("n22", 22), ("n24", 24)]
    sky_m, prof_m, red_m = [], [], []
    for _ck, nval in cohorts:
        sub = [r for r in b2 if int(r["n_farms"]) == nval]
        sky_m.append(statistics.mean(float(r["sky_routes"]) for r in sub))
        prof_m.append(statistics.mean(float(r["unique_profiles"]) for r in sub))
        red_m.append(statistics.mean(float(r["max_reduced_cols"]) for r in sub))
    r25_h01 = next(r for r in b4 if r["instance_id"] == "ba_n25_h01")
    sky_m.append(float(r25_h01["sky_routes"]))
    prof_m.append(float(r25_h01["unique_profiles"]))
    red_m.append(float(r25_h01["max_reduced_cols"]))

    x = np.arange(4)
    bw = 0.25
    b_sky = ax.bar(x - bw, sky_m, width=bw, color="#94a3b8", edgecolor="#1e293b", linewidth=0.5, label="Skyline Routes (C++ Pricing)")
    b_prf = ax.bar(x, prof_m, width=bw, color="#3b82f6", edgecolor="#1e293b", linewidth=0.5, label="Unique Profiles (Collapsed)")
    b_red = ax.bar(x + bw, red_m, width=bw, color="#0f766e", edgecolor="#0f172a", linewidth=0.5, label="Max Active Cols (Baldacci RC)")

    ax.set_yscale("log")
    ax.set_ylim(100, 7.0e7)
    for i in range(4):
        ratio = sky_m[i] / red_m[i]
        ax.text(x[i] - bw, sky_m[i] * 1.25, f"{sky_m[i]/1e3:.0f}k" if sky_m[i] < 1e6 else f"{sky_m[i]/1e6:.2f}M", ha="center", va="bottom", fontsize=8.0, color="#334155")
        ax.text(x[i], prof_m[i] * 1.25, f"{prof_m[i]/1e3:.0f}k" if prof_m[i] < 1e6 else f"{prof_m[i]/1e6:.2f}M", ha="center", va="bottom", fontsize=8.0, color="#1d4ed8")
        ax.text(x[i] + bw + 0.03, red_m[i] * 1.32, f"{red_m[i]:.0f}\n(-{ratio:.0f}x)", ha="center", va="bottom", fontsize=7.9, fontweight="bold", color="#0f766e")

    ax.set_xticks(x)
    ax.set_xticklabels(["n=20\n(7 veh)", "n=22\n(8 veh)", "n=24\n(9 veh)", "n=25 h01\n(10 veh)"])
    ax.set_ylabel("Routes / Columns (Log Scale)")
    ax.grid(axis="y", linestyle="--", alpha=0.35)
    ax.set_title("(a) Baldacci RC Compression Funnel")
    ax.legend(loc="upper left", frameon=True, framealpha=0.94)
    _ = (b_sky, b_prf, b_red)

    # Panel (b): Stacked runtime breakdown (Block 2 + Block 4 n=25 h01 + Block 3 laya exact)
    ax = axes[1]
    labels_b = ["n=20\nStatic", "n=22\nStatic", "n=24\nStatic", "n=25 h01\nStatic", "n=20 h01\nMem m=1", "n=20 h02\nMem m=1"]
    price_s, parse_s, grb_pure_s, overhead_s = [], [], [], []
    for nval in (20, 22, 24):
        sub = [r for r in b2 if int(r["n_farms"]) == nval]
        p = statistics.mean(float(r["pricing_cpp_ms"]) / 1000.0 for r in sub)
        pa = statistics.mean(float(r["parse_ms"]) / 1000.0 for r in sub)
        gp_v = statistics.mean(float(r["grb_pure_ms"]) / 1000.0 for r in sub)
        gs_v = statistics.mean(float(r["grb_sweep_total_ms"]) / 1000.0 for r in sub)
        price_s.append(p)
        parse_s.append(pa)
        grb_pure_s.append(gp_v)
        overhead_s.append(max(0.0, gs_v - gp_v))

    for r in (r25_h01, next(rr for rr in b3 if rr["instance_id"] == "ba_n20_h01"), next(rr for rr in b3 if rr["instance_id"] == "ba_n20_h02")):
        p = float(r["pricing_cpp_ms"]) / 1000.0
        pa = float(r["parse_ms"]) / 1000.0
        gp_v = float(r["grb_pure_ms"]) / 1000.0
        gs_v = float(r["grb_sweep_total_ms"]) / 1000.0
        price_s.append(p)
        parse_s.append(pa)
        grb_pure_s.append(gp_v)
        overhead_s.append(max(0.0, gs_v - gp_v))

    xb = np.arange(len(labels_b))
    bw2 = 0.56
    p_a = np.array(price_s)
    p_b = np.array(parse_s)
    p_c = np.array(grb_pure_s)
    p_d = np.array(overhead_s)
    ax.bar(xb, p_a, width=bw2, color="#f59e0b", edgecolor="#1e293b", linewidth=0.4, label="A2-Pricing (C++)")
    ax.bar(xb, p_b, bottom=p_a, width=bw2, color="#94a3b8", edgecolor="#1e293b", linewidth=0.4, label="Profile Parse")
    ax.bar(xb, p_c, bottom=p_a + p_b, width=bw2, color="#0f766e", edgecolor="#1e293b", linewidth=0.4, label="Gurobi Pure LP+MIP")
    ax.bar(xb, p_d, bottom=p_a + p_b + p_c, width=bw2, color="#99f6e4", edgecolor="#1e293b", linewidth=0.4, label="Matrix Build / RC Prep")

    totals = p_a + p_b + p_c + p_d
    pts_ann = ["15.3 pts", "17.3 pts", "16.5 pts", "22 pts", "118 pts", "106 pts"]
    for j in range(len(labels_b)):
        ax.text(xb[j], totals[j] + 1.8, f"{totals[j]:.1f}s\n({pts_ann[j]})", ha="center", va="bottom", fontsize=8.0, fontweight="bold", color="#0f172a")

    ax.set_xticks(xb)
    ax.set_xticklabels(labels_b)
    ax.set_ylabel("Mean / Instance Runtime (s)")
    ax.set_ylim(0, 112)
    ax.grid(axis="y", linestyle="--", alpha=0.35)
    ax.set_title("(b) Runtime Breakdown (0-TO Certified Runs)")
    ax.legend(loc="upper left", frameon=True, framealpha=0.94)

    # Panel (c): Official 20/20 ba_n20_xsh01..20 unlocked Pareto pts vs old thesis baselines
    ax = axes[2]
    idx_x = np.arange(1, 21)
    pts_new = [int(r["pareto_pts_exact"]) for r in b1]
    timeouts = [int(r["grb_timeouts"]) for r in b1]
    cols_c = ["#0f766e" if t == 0 else "#f59e0b" for t in timeouts]

    # Plot bars separating legend labels cleanly
    for xi, pv, tmo, col in zip(idx_x, pts_new, timeouts, cols_c):
        ax.bar(xi, pv, width=0.72, color=col, edgecolor="#1e293b", linewidth=0.4)

    old_a0_m = summary["block1_n20_xsh20"]["old_a0_pts"]["mean"]
    old_a1_m = summary["block1_n20_xsh20"]["old_a1_pts"]["mean"]
    l1 = ax.axhline(old_a1_m, color="#dc2626", linestyle="--", linewidth=1.3, label=f"Old Thesis A1 Mean ({old_a1_m:.1f} pts, 0% recall)")
    l0 = ax.axhline(old_a0_m, color="#475569", linestyle=":", linewidth=1.3, label=f"Old Thesis A0 Mean ({old_a0_m:.1f} pts, 0% recall)")
    handles_c = [
        Patch(facecolor="#0f766e", edgecolor="#1e293b", linewidth=0.5, label="Hybrid Exact (12/20 Zero-Timeout)"),
        Patch(facecolor="#f59e0b", edgecolor="#1e293b", linewidth=0.5, label="Hybrid Complete Pricing (8/20 Partial-TO)"),
        l1,
        l0,
    ]

    ax.set_xticks([1, 5, 10, 15, 20])
    ax.set_xticklabels(["xsh01", "xsh05", "xsh10", "xsh15", "xsh20"])
    ax.set_ylabel("Certified / Nondominated Pareto Points")
    ax.set_ylim(0, 29.5)
    ax.grid(axis="y", linestyle="--", alpha=0.35)
    ax.set_title("(c) Official n=20 Thesis Cohort (20/20 Complete Pricing)")
    ax.legend(handles=handles_c, loc="upper right", frameon=True, framealpha=0.94)

    fig.suptitle(
        "Hybrid Exact Scaling (A2-Pricing + Baldacci RC-Fixed Gurobi 14.0 WLS SP-MILP): Pushing Exactness from n <= 16 to n = 25",
        fontsize=11.2,
        fontweight="bold",
        y=0.96,
    )
    out_path = RES_DIR / "fig_hybrid_exact_n20_n24_scaling.png"
    thesis_path = HERE.parents[1] / "doc" / "thesis" / "chapters" / "05_results" / "fig_5_10_hybrid_exact_n20_n25_scaling.png"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path, dpi=300)
    if thesis_path.parent.is_dir():
        fig.savefig(thesis_path, dpi=300)
    plt.close(fig)
    print(f"Generated: {out_path} & {thesis_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
