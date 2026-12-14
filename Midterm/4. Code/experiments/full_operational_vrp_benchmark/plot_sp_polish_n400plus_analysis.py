#!/usr/bin/env python3
"""Generate publication-grade 300-DPI diagnostic figures for n = 400..600
Evo-HGS-LNS-9C + Gurobi SP-Polishing experiments directly from committed CSV/JSON artifacts.
"""
from __future__ import annotations

import csv
import json
from pathlib import Path
import statistics

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

HERE = Path(__file__).resolve().parent
RES_DIR = HERE / "results"


def _load_csv(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def plot_audit_3panel(
    part1: list[dict[str, str]],
    part2: list[dict[str, str]],
    audit_sum: dict,
    out_path: Path,
) -> None:
    plt.rcParams.update(
        {
            "font.family": "DejaVu Sans",
            "font.size": 9,
            "axes.titlesize": 10.5,
            "axes.titleweight": "bold",
            "axes.labelsize": 9.5,
            "xtick.labelsize": 8.5,
            "ytick.labelsize": 8.5,
            "legend.fontsize": 8,
            "axes.spines.top": False,
            "axes.spines.right": False,
        }
    )

    fig, axes = plt.subplots(1, 3, figsize=(16.2, 5.4), dpi=300)
    fig.subplots_adjust(wspace=0.28, top=0.84, bottom=0.19, left=0.055, right=0.985)

    # Panel (a): Cost reduction (%) vs HGS_1x across 8 instances
    ax = axes[0]
    inst_order = [
        "vrp9_n400_05",
        "vrp9_n400_06",
        "vrp9_n400_07",
        "vrp9_n400_08",
        "vrp9_n400_09",
        "vrp9_n400_10",
        "vrp9_n500_01",
        "vrp9_n600_01",
    ]
    short_lbl = ["n400_05", "n400_06", "n400_07", "n400_08", "n400_09", "n400_10", "n500_01", "n600_01"]
    variants = [
        ("HGS_SameTime", "HGS SameTime (-1.33%)", "#94a3b8"),
        ("HGS_2x", "HGS 2x Budget (-3.60%)", "#f59e0b"),
        ("PostPolish_Free", "SP-Polish Free (-6.12%)", "#60a5fa"),
        ("PostPolish_StrictDom", "SP-Polish StrictDom (-6.11%)", "#0f766e"),
    ]
    x = np.arange(len(inst_order))
    w = 0.20
    lookup1 = {(r["instance_id"], r["variant"]): float(r["delta_cost_vs_1x_pct"]) for r in part1}

    for i, (vkey, vlbl, col) in enumerate(variants):
        vals = [-lookup1[(iid, vkey)] for iid in inst_order]  # plot positive % saving upward
        ax.bar(x + (i - 1.5) * w, vals, width=w, color=col, edgecolor="#1e293b", linewidth=0.4, label=vlbl)

    ax.axhline(6.109, color="#0f766e", linestyle="--", linewidth=1.1, alpha=0.8)
    ax.axhline(3.596, color="#d97706", linestyle=":", linewidth=1.1, alpha=0.8)
    ax.set_xticks(x)
    ax.set_xticklabels(short_lbl, rotation=30, ha="right")
    ax.set_ylabel("Cost Reduction vs. HGS_1x (%)")
    ax.set_ylim(0, 10.8)
    ax.grid(axis="y", linestyle="--", alpha=0.35)
    ax.set_title("(a) Cost Savings vs. Time-Matched & 2x HGS (M=8)")
    ax.legend(loc="upper right", ncol=2, fontsize=7.3, frameon=True, framealpha=0.94)

    # Panel (b): Physical decomposition & Route recombination
    ax = axes[1]
    strict_rows = [r for r in part1 if r["variant"] == "PostPolish_StrictDom"]
    p1_1x = audit_sum["part1_by_variant"]["HGS_1x"]
    p1_st = audit_sum["part1_by_variant"]["PostPolish_StrictDom"]
    save_travel = float(p1_1x["mean_travel_cost"]) - float(p1_st["mean_travel_cost"])
    save_wash = float(p1_1x["mean_wash_cost"]) - float(p1_st["mean_wash_cost"])
    save_tot = save_travel + save_wash

    from_front_pct = []
    from_harv_pct = []
    recomb_tot_pct = []
    for r in strict_rows:
        nt = float(r["n_trips"])
        from_front_pct.append(100.0 * float(r["from_other_front_trips"]) / nt)
        from_harv_pct.append(100.0 * float(r["from_harvested_trips"]) / nt)
        recomb_tot_pct.append(float(r["recombined_pct"]))

    mean_front = statistics.mean(from_front_pct)
    mean_harv = statistics.mean(from_harv_pct)

    cats = ["Mean Saving\nShare (%)", "Recombined Trips\nvs. HGS_1x (%)"]
    b1_bot = [0.0, 0.0]
    b1_top = [100.0 * save_travel / save_tot, mean_harv]
    b2_top = [100.0 * save_wash / save_tot, mean_front]

    xpos = np.array([0.0, 1.0])
    bw = 0.48
    p_a = ax.bar(xpos, b1_top, width=bw, color=["#0284c7", "#0f766e"], edgecolor="#1e293b", linewidth=0.5)
    p_b = ax.bar(xpos, b2_top, bottom=b1_top, width=bw, color=["#14b8a6", "#99f6e4"], edgecolor="#1e293b", linewidth=0.5)

    # Labels inside bars
    ax.text(0.0, b1_top[0] * 0.5, f"Travel\n-{save_travel:.1f}\n({b1_top[0]:.1f}%)", ha="center", va="center", color="white", fontweight="bold", fontsize=8.5)
    ax.text(0.0, b1_top[0] + b2_top[0] * 0.5, f"Wash\n-{save_wash:.1f}\n({b2_top[0]:.1f}%)", ha="center", va="center", color="#0f172a", fontweight="bold", fontsize=8.2)
    ax.text(1.0, b1_top[1] * 0.5, f"Harvested\nLNS Pool\n({mean_harv:.1f}%)", ha="center", va="center", color="white", fontweight="bold", fontsize=8.0)
    ax.text(1.0, b1_top[1] + b2_top[1] * 0.5, f"Other Front\n({mean_front:.1f}%)", ha="center", va="center", color="#0f172a", fontweight="bold", fontsize=7.6)

    ax.text(0.0, 102.5, f"Total: -{save_tot:.1f}\n(Washes: 97.1 -> 89.1)", ha="center", va="bottom", fontsize=8.0, color="#0f172a")
    ax.text(1.0, mean_harv + mean_front + 2.5, f"Total Replaced:\n{mean_harv + mean_front:.1f}% of trips\n(MIPGap = 0.0%)", ha="center", va="bottom", fontsize=8.0, color="#0f766e", fontweight="bold")

    ax.set_xticks(xpos)
    ax.set_xticklabels(cats)
    ax.set_xlim(-0.55, 1.55)
    ax.set_ylim(0, 118)
    ax.set_ylabel("Percentage (%)")
    ax.grid(axis="y", linestyle="--", alpha=0.35)
    ax.set_title("(b) Cost Decomposition & Cross-Pool Recombination")
    _ = (p_a, p_b)

    # Panel (c): 3-seed stability (seeds 42, 142, 242) on n400_05, n500_01, n600_01
    ax = axes[2]
    reps = [("vrp9_n400_05", "n400_05"), ("vrp9_n500_01", "n500_01"), ("vrp9_n600_01", "n600_01")]
    seeds = ["42", "142", "242"]
    lookup2 = {(r["instance_id"], r["seed_base"], r["variant"]): float(r["delta_cost_vs_1x_pct"]) for r in part2}

    rx = np.arange(len(reps))
    bw2 = 0.34
    same_means = []
    strict_means = []
    same_pts = []
    strict_pts = []
    for iid, _ in reps:
        s_vals = [-lookup2[(iid, sd, "HGS_SameTime")] for sd in seeds]
        p_vals = [-lookup2[(iid, sd, "PostPolish_StrictDom")] for sd in seeds]
        same_pts.append(s_vals)
        strict_pts.append(p_vals)
        same_means.append(statistics.mean(s_vals))
        strict_means.append(statistics.mean(p_vals))

    ax.bar(rx - bw2 / 2, same_means, width=bw2, color="#cbd5e1", edgecolor="#334155", linewidth=0.5, label="HGS_SameTime (mean -1.37%)")
    ax.bar(rx + bw2 / 2, strict_means, width=bw2, color="#0f766e", edgecolor="#0f172a", linewidth=0.5, label="StrictDom (mean -5.99%, 9/9 wins)")

    for j in range(len(reps)):
        for k, sv in enumerate(same_pts[j]):
            ax.scatter(rx[j] - bw2 / 2 + (k - 1) * 0.04, sv, color="#475569", s=24, zorder=4)
        for k, pv in enumerate(strict_pts[j]):
            ax.scatter(rx[j] + bw2 / 2 + (k - 1) * 0.04, pv, color="#facc15", edgecolor="#0f172a", linewidth=0.6, s=30, zorder=4)
        ax.text(rx[j] + bw2 / 2, max(strict_pts[j]) + 0.25, f"{strict_means[j]:.2f}%", ha="center", va="bottom", fontsize=8.0, fontweight="bold", color="#0f766e")
        ax.text(rx[j] - bw2 / 2, max(same_pts[j]) + 0.25, f"{same_means[j]:.2f}%", ha="center", va="bottom", fontsize=8.0, color="#475569")

    ax.set_xticks(rx)
    ax.set_xticklabels([lbl for _, lbl in reps])
    ax.set_ylabel("Cost Reduction vs. HGS_1x (%)")
    ax.set_ylim(0, 9.4)
    ax.grid(axis="y", linestyle="--", alpha=0.35)
    ax.set_title("(c) 3-Seed Stability (Seeds 42, 142, 242; 9/9 Wins)")
    ax.legend(loc="upper right", frameon=True, framealpha=0.92)

    fig.suptitle(
        "Forensic Audit of Matheuristic Evo-HGS-LNS-9C + Gurobi SP-Polishing (n = 400, 500, 600; 5 Depots; 13–18 C&D Stations)",
        fontsize=11.5,
        fontweight="bold",
        y=0.96,
    )
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path, dpi=300)
    plt.close(fig)


def plot_hv_tradeoff_2panel(
    exp2_sum: dict,
    part1: list[dict[str, str]],
    out_path: Path,
) -> None:
    plt.rcParams.update(
        {
            "font.family": "DejaVu Sans",
            "font.size": 9,
            "axes.titlesize": 10.5,
            "axes.titleweight": "bold",
            "axes.labelsize": 9.5,
            "xtick.labelsize": 8.5,
            "ytick.labelsize": 8.5,
            "legend.fontsize": 8.2,
            "axes.spines.top": False,
            "axes.spines.right": False,
        }
    )

    fig, axes = plt.subplots(1, 2, figsize=(13.6, 5.1), dpi=300)
    fig.subplots_adjust(wspace=0.28, top=0.83, bottom=0.19, left=0.065, right=0.98)

    # Panel (a): Normalized HV comparison (Exp 2)
    ax = axes[0]
    cohorts = [("Overall (M=8)", exp2_sum["by_method"]), ("n400 (M=6)", exp2_sum["by_cohort"]["n400"]), ("n500 (M=1)", exp2_sum["by_cohort"]["n500"]), ("n600 (M=1)", exp2_sum["by_cohort"]["n600"])]
    methods = [
        ("Evo-HGS-LNS-9C", "Evo-HGS-LNS-9C (0-MILP)", "#94a3b8"),
        ("Evo-HGS+Gurobi-SP (EqBudget)", "HGS+Gurobi-SP (EqBudget 75/25)", "#3b82f6"),
        ("Evo-HGS+Gurobi-SP (PostPolish)", "HGS+Gurobi-SP (PostPolish)", "#0f766e"),
    ]
    cx = np.arange(len(cohorts))
    bw = 0.25
    for i, (mkey, mlbl, col) in enumerate(methods):
        vals = [cblob[mkey]["mean_hv"] for _, cblob in cohorts]
        bars = ax.bar(cx + (i - 1) * bw, vals, width=bw, color=col, edgecolor="#1e293b", linewidth=0.4, label=mlbl)
        for rect, val in zip(bars, vals):
            ax.text(rect.get_x() + rect.get_width() / 2, val + 0.004, f"{val:.3f}", ha="center", va="bottom", fontsize=7.5)

    ax.set_xticks(cx)
    ax.set_xticklabels([c[0] for c in cohorts])
    ax.set_ylabel("Normalized 2D Hypervolume (HV)")
    ax.set_ylim(0, 0.268)
    ax.grid(axis="y", linestyle="--", alpha=0.35)
    ax.set_title("(a) Bi-Objective Archive Hypervolume Gain Across Scales")
    ax.legend(loc="upper right", frameon=True, framealpha=0.94)

    # Panel (b): Biosecurity risk change vs HGS_1x (Free vs StrictDom)
    ax = axes[1]
    inst_order = [
        "vrp9_n400_05",
        "vrp9_n400_06",
        "vrp9_n400_07",
        "vrp9_n400_08",
        "vrp9_n400_09",
        "vrp9_n400_10",
        "vrp9_n500_01",
        "vrp9_n600_01",
    ]
    short_lbl = ["n400_05", "n400_06", "n400_07", "n400_08", "n400_09", "n400_10", "n500_01", "n600_01"]
    lookup1 = {(r["instance_id"], r["variant"]): float(r["delta_omega_vs_1x"]) for r in part1}

    free_d = [lookup1[(iid, "PostPolish_Free")] for iid in inst_order]
    strict_d = [lookup1[(iid, "PostPolish_StrictDom")] for iid in inst_order]
    h2x_d = [lookup1[(iid, "HGS_2x")] for iid in inst_order]

    x = np.arange(len(inst_order))
    bw2 = 0.25
    ax.bar(x - bw2, h2x_d, width=bw2, color="#f59e0b", edgecolor="#1e293b", linewidth=0.4, label="HGS_2x (max +6.73)")
    ax.bar(x, free_d, width=bw2, color="#ef4444", edgecolor="#1e293b", linewidth=0.4, label="PostPolish_Free (n500_01 +3.12)")
    ax.bar(x + bw2, strict_d, width=bw2, color="#0f766e", edgecolor="#1e293b", linewidth=0.4, label="PostPolish_StrictDom (max <= 0.00)")

    ax.axhline(0.0, color="#0f172a", linewidth=1.0)
    ax.annotate("+6.73\n(HGS_2x)", xy=(6 - bw2, 6.7323), xytext=(4.8, 5.8), arrowprops=dict(arrowstyle="->", color="#b45309", lw=1.0), fontsize=7.8, color="#b45309", fontweight="bold")
    ax.annotate("+3.12\n(Free creep)", xy=(6, 3.1232), xytext=(6.35, 3.85), arrowprops=dict(arrowstyle="->", color="#b91c1c", lw=1.0), fontsize=7.8, color="#b91c1c", fontweight="bold")
    ax.annotate("-2.21\n(StrictDom)", xy=(6 + bw2, -2.2078), xytext=(6.2, -3.55), arrowprops=dict(arrowstyle="->", color="#0f766e", lw=1.0), fontsize=7.8, color="#0f766e", fontweight="bold")

    ax.set_xticks(x)
    ax.set_xticklabels(short_lbl, rotation=30, ha="right")
    ax.set_ylabel("Peak Biosecurity Risk Delta vs. HGS_1x (ΔΩ_late)")
    ax.set_ylim(-4.6, 7.6)
    ax.grid(axis="y", linestyle="--", alpha=0.35)
    ax.set_title("(b) Risk-Ceiling Audit: StrictDom Eliminates Risk Creep")
    ax.legend(loc="upper left", frameon=True, framealpha=0.92)

    fig.suptitle(
        "Pareto Hypervolume & Risk-Ceiling Verification (67/67 Validator Passes, Zero G1–G9 Violations, Threads = 1)",
        fontsize=11.5,
        fontweight="bold",
        y=0.96,
    )
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path, dpi=300)
    plt.close(fig)


def main() -> int:
    part1 = _load_csv(RES_DIR / "audit_sp_polish_part1_8inst.csv")
    part2 = _load_csv(RES_DIR / "audit_sp_polish_part2_3seeds.csv")
    audit_sum = json.loads((RES_DIR / "audit_sp_polish_summary.json").read_text(encoding="utf-8"))
    exp2_sum = json.loads((RES_DIR / "hgs_gurobi_sp_polish_n400plus_summary.json").read_text(encoding="utf-8"))

    out1 = RES_DIR / "fig_sp_polish_n400_n600_audit.png"
    out2 = RES_DIR / "fig_sp_polish_hv_tradeoff_n400_n600.png"
    plot_audit_3panel(part1, part2, audit_sum, out1)
    plot_hv_tradeoff_2panel(exp2_sum, part1, out2)
    print(f"Generated:\n  {out1}\n  {out2}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
