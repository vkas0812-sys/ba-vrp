#!/usr/bin/env python3
"""Generate publication-quality (600 dpi) Chapter 5 figures directly from frozen
Fixed-Station BA-VRP benchmark results (`experiments/ba_vrp_benchmark/results/`).

Outputs (saved under `doc/thesis/chapters/05_results/`):
  - fig_5_1_pareto_frontiers.png
  - fig_5_2_scaling_and_verification.png
  - fig_5_3_solomon_n55_benchmark.png
  - fig_5_4_sensitivity_policy_alpha.png
"""

from __future__ import annotations

import csv
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


REPO_ROOT = Path(__file__).resolve().parents[3]
RESULTS_DIR = REPO_ROOT / "experiments" / "ba_vrp_benchmark" / "results"
OUT_DIR = REPO_ROOT / "doc" / "thesis" / "chapters" / "05_results"

DPI = 600

# Publication palette (colorblind-safe Okabe-Ito inspired)
C_A2 = "#005A9C"       # Deep academic blue (Proposed A2-Profile / A2-Beam-VRP)
C_A1 = "#D55E00"       # Vermilion orange (Wang2023-A1 / A3)
C_A0 = "#7A7A7A"       # Neutral slate gray (A0 / Wang2023-A4)
C_NSGA = "#009E73"     # Bluish green (NSGA2-VRP)
C_PURPLE = "#7E4A9E"   # Accent purple
C_GOLD = "#CC8A00"     # Amber gold
C_RED = "#B22222"      # Risk threshold red


def setup_style() -> None:
    plt.rcParams.update(
        {
            "font.family": "serif",
            "font.serif": ["Times New Roman", "DejaVu Serif", "Liberation Serif"],
            "mathtext.fontset": "stix",
            "font.size": 9.5,
            "axes.titlesize": 10.5,
            "axes.titleweight": "bold",
            "axes.labelsize": 9.5,
            "axes.edgecolor": "#333333",
            "axes.linewidth": 0.8,
            "xtick.labelsize": 8.5,
            "ytick.labelsize": 8.5,
            "legend.fontsize": 8.2,
            "legend.frameon": True,
            "legend.framealpha": 0.92,
            "legend.edgecolor": "#CCCCCC",
            "grid.color": "#D9D9D9",
            "grid.linestyle": "--",
            "grid.linewidth": 0.55,
            "figure.facecolor": "white",
            "axes.facecolor": "white",
            "savefig.bbox": "tight",
            "savefig.pad_inches": 0.12,
        }
    )


def sort_frontier(pts: list[list[float]]) -> tuple[np.ndarray, np.ndarray]:
    arr = sorted(pts, key=lambda p: (p[0], -p[1]))
    xs = np.array([p[0] for p in arr], dtype=float)
    ys = np.array([p[1] for p in arr], dtype=float)
    return xs, ys


def build_fig_5_1() -> Path:
    """Figure 5.1: Exact Pareto frontier recovery (Static n=12 & Memory n=16)."""
    sf = json.loads((RESULTS_DIR / "scaling_frontiers.json").read_text(encoding="utf-8"))

    fig, axes = plt.subplots(1, 2, figsize=(10.4, 4.2))

    # Panel (a): Track 1A Static Arc-Risk (ba_n12_s01)
    ax = axes[0]
    d_stat = sf["fixed_static"]["ba_n12_s01"]
    x2, y2 = sort_frontier(d_stat["A2-Profile"])
    x1, y1 = sort_frontier(d_stat["A1"])
    x0, y0 = sort_frontier(d_stat["A0"])

    ax.step(x2, y2, where="post", color=C_A2, lw=1.8, alpha=0.85, zorder=3)
    ax.scatter(
        x2, y2, color=C_A2, s=46, marker="o", edgecolor="white", lw=0.6, zorder=4,
        label=f"A2-Profile (Exact, {len(x2)} pts)"
    )
    ax.scatter(
        x1, y1, color=C_A1, s=54, marker="s", facecolors="none", lw=1.4, zorder=5,
        label=f"A1 — Wang et al. (2023) ({len(x1)} pts)"
    )
    ax.scatter(
        x0, y0, color=C_A0, s=56, marker="^", zorder=5,
        label=f"A0 — Fixed-Grid ε-C ({len(x0)} pts)"
    )
    ax.annotate(
        "A2-Profile recovers\nexact low-cost knees",
        xy=(x2[1], y2[1]),
        xytext=(585, 58),
        fontsize=8.0,
        color=C_A2,
        arrowprops=dict(arrowstyle="->", color=C_A2, lw=0.9),
    )
    ax.set_title("(a) Track 1A Static Arc-Risk (ba_n12_s01, n = 12)")
    ax.set_xlabel(r"Total Daily Logistics Cost $Z_{\mathrm{cost}}$")
    ax.set_ylabel(r"Peak Arc Biosecurity Risk $\Omega$")
    ax.grid(True, alpha=0.7)
    ax.legend(loc="upper right")

    # Panel (b): Track 1B Contamination-Memory laya (ba_n16_s01)
    ax = axes[1]
    d_mem = sf["fixed_memory"]["ba_n16_s01"]
    x2, y2 = sort_frontier(d_mem["A2-Profile"])
    x1, y1 = sort_frontier(d_mem["A1"])
    x0, y0 = sort_frontier(d_mem["A0"])

    ax.plot(x2, y2, color=C_A2, lw=1.5, alpha=0.85, zorder=3)
    ax.scatter(
        x2, y2, color=C_A2, s=18, marker="o", alpha=0.9, zorder=4,
        label=f"A2-Profile (Exact mode=1, {len(x2)} pts)"
    )
    ax.scatter(
        x1, y1, color=C_A1, s=34, marker="s", facecolors="none", lw=1.1, zorder=5,
        label=f"A1 — CG+MILP ({len(x1)} pts, truncated)"
    )
    ax.scatter(
        x0, y0, color=C_A0, s=55, marker="^", zorder=6,
        label=f"A0 — Fixed-Grid ({len(x0)} pts)"
    )
    ax.annotate(
        "Deep low-risk memory\nknees missed by A1/A0",
        xy=(x2[-6], y2[-6]),
        xytext=(x2.min() + 0.34 * (x2.max() - x2.min()), y2.min() + 0.42 * (y2.max() - y2.min())),
        fontsize=8.0,
        color=C_A2,
        arrowprops=dict(arrowstyle="->", color=C_A2, lw=0.9),
    )
    ax.set_title("(b) Track 1B Contamination-Memory (ba_n16_s01, n = 16)")
    ax.set_xlabel(r"Total Daily Logistics Cost $Z_{\mathrm{cost}}$")
    ax.set_ylabel(r"Peak Arc Biosecurity Risk $\Omega$")
    ax.grid(True, alpha=0.7)
    ax.legend(loc="upper right")

    fig.tight_layout(w_pad=2.2)
    out = OUT_DIR / "fig_5_1_pareto_frontiers.png"
    fig.savefig(out, dpi=DPI)
    plt.close(fig)
    return out


def build_fig_5_2() -> Path:
    """Figure 5.2: Scaling runtime profile (n=12,16,20) & Layer-3 SP-MILP speedup."""
    summary_json = json.loads((RESULTS_DIR / "scaling_summary.json").read_text(encoding="utf-8"))
    summary_rows = summary_json["summary_rows"]
    sp_rows = list(csv.DictReader((RESULTS_DIR / "exact_sp_milp_check.csv").open(encoding="utf-8")))

    fig, axes = plt.subplots(1, 2, figsize=(10.6, 4.3))

    # Panel (a): Median Runtime Comparison across Track 1A & Track 1B (log scale)
    ax = axes[0]
    labels = ["Track 1A\nn = 12", "Track 1A\nn = 16", "Track 1A\nn = 20*", "Track 1B\nn = 12", "Track 1B\nn = 16"]
    keys = [
        ("fixed_static", "n12"),
        ("fixed_static", "n16"),
        ("fixed_static", "n20"),
        ("fixed_memory", "n12"),
        ("fixed_memory", "n16"),
    ]
    lookup = {(r["track"], r["cohort"], r["algorithm"]): float(r["median_time_s"]) for r in summary_rows}
    x = np.arange(len(labels))
    w = 0.25

    t_a0 = [lookup[(tr, co, "A0")] for tr, co in keys]
    t_a1 = [lookup[(tr, co, "A1")] for tr, co in keys]
    t_a2 = [lookup[(tr, co, "A2-Profile")] for tr, co in keys]

    ax.bar(x - w, t_a0, width=w, color=C_A0, edgecolor="#333333", lw=0.6, label="A0 (Fixed-Grid)")
    ax.bar(x, t_a1, width=w, color=C_A1, edgecolor="#333333", lw=0.6, label="A1 (Wang et al., 2023)")
    bars2 = ax.bar(x + w, t_a2, width=w, color=C_A2, edgecolor="#333333", lw=0.6, label="A2-Profile (Zero-MILP)")

    ax.axhline(16.0, color=C_RED, ls=":", lw=1.1, label="16.0 s budget cap")
    ax.set_yscale("log")
    ax.set_ylim(0.03, 95.0)
    ax.set_xticks(x)
    ax.set_xticklabels(labels)
    ax.set_ylabel("Median Wall-Clock Runtime (s, log scale)")
    ax.set_title("(a) Multi-Size Runtime Scaling & Tractability Horizon")
    ax.grid(True, axis="y", alpha=0.7)

    # Annotate flagship speedups cleanly above the blue bars from scaling_summary.json
    r_1a = summary_json["statistics"]["fixed_static"]["n12"]["time_all_pairwise"]["A2-Profile_vs_A1"]["median_ratio_b_over_a"]
    r_1b = summary_json["statistics"]["fixed_memory"]["n12"]["time_all_pairwise"]["A2-Profile_vs_A1"]["median_ratio_b_over_a"]
    ax.text(x[0] + w + 0.04, t_a2[0] * 1.25, f"{r_1a:.1f}×\nfaster", ha="center", va="bottom", fontsize=7.5, fontweight="bold", color=C_A2)
    ax.text(x[3] + w + 0.04, t_a2[3] * 1.25, f"{r_1b:.1f}×\nfaster", ha="center", va="bottom", fontsize=7.5, fontweight="bold", color=C_A2)
    ax.text(x[2] + w, 17.5, r"$2^{20}$ cap", ha="center", va="bottom", fontsize=7.4, fontweight="bold", color=C_RED)
    ax.legend(loc="upper center", ncol=2, fontsize=7.4)

    # Panel (b): Layer-3 Bitmask Cover Join vs. HiGHS SP-MILP Speedup (exact_sp_milp_check.csv)
    ax = axes[1]
    insts = [r["instance_id"].replace("ba_", "") for r in sp_rows]
    speedups = [float(r["join_vs_sp_speedup"]) for r in sp_rows]
    cohorts = [r["cohort"] for r in sp_rows]
    total_pts = sum(int(r["pareto_points"]) for r in sp_rows)
    med_n12 = float(np.median([s for s, c in zip(speedups, cohorts) if c == "n12"]))
    med_n16 = float(np.median([s for s, c in zip(speedups, cohorts) if c == "n16"]))
    n12_count = sum(1 for c in cohorts if c == "n12")
    colors = [C_A2 if c == "n12" else C_NSGA for c in cohorts]

    idx = np.arange(len(insts))
    ax.bar(idx, speedups, color=colors, edgecolor="#333333", lw=0.5, width=0.72)
    split_frac = n12_count / len(insts)
    ax.axhline(med_n12, xmin=0.02, xmax=split_frac - 0.01, color=C_A2, ls="--", lw=1.25, label=f"n = 12 median: {med_n12:.2f}×")
    ax.axhline(med_n16, xmin=split_frac + 0.01, xmax=0.98, color=C_NSGA, ls="--", lw=1.25, label=f"n = 16 median: {med_n16:.2f}×")
    ax.axvline(n12_count - 0.5, color="#888888", ls="-", lw=0.8, alpha=0.7)
    ax.set_xticks(idx)
    ax.set_xticklabels(insts, rotation=52, ha="right", fontsize=7.4)
    ax.set_ylabel("Speedup Factor (HiGHS SP-MILP / Bitmask Join)")
    ax.set_title(f"(b) Layer-3 Exact Join Speedup ({total_pts}/{total_pts} Exact Match)")
    ax.set_ylim(0, max(speedups) * 1.22)
    ax.grid(True, axis="y", alpha=0.7)
    ax.legend(loc="upper right", fontsize=8.0)

    fig.tight_layout(w_pad=2.0)
    out = OUT_DIR / "fig_5_2_scaling_and_verification.png"
    fig.savefig(out, dpi=DPI)
    plt.close(fig)
    return out


def build_fig_5_3() -> Path:
    """Figure 5.3: Large-scale Solomon (n=35, 55) HV across 12 instances & n=55 frontier."""
    runs = list(csv.DictReader((RESULTS_DIR / "vrp_large_scale_n55_runs.csv").open(encoding="utf-8")))
    frontiers = json.loads((RESULTS_DIR / "vrp_large_scale_n55_frontiers.json").read_text(encoding="utf-8"))

    fig, axes = plt.subplots(1, 2, figsize=(10.8, 4.35))

    # Panel (a): Normalized Hypervolume across all 12 Solomon instances
    ax = axes[0]
    order = [
        "sol_c1_n35", "sol_c2_n35", "sol_r1_n35", "sol_r2_n35", "sol_rc1_n35", "sol_rc2_n35",
        "sol_c1_n55", "sol_c2_n55", "sol_r1_n55", "sol_r2_n55", "sol_rc1_n55", "sol_rc2_n55",
    ]
    hv_map = {(r["instance_id"], r["algorithm"]): float(r["norm_hv"]) for r in runs}
    algs = [
        ("Wang2023-A4", C_A0, "^", "--"),
        ("Wang2023-A3", C_A1, "s", "-."),
        ("NSGA2-VRP", C_NSGA, "D", ":"),
        ("A2-Beam-VRP", C_A2, "o", "-"),
    ]
    x = np.arange(len(order))
    short_labels = [s.replace("sol_", "").upper().replace("_", "\n") for s in order]
    for alg, col, mk, ls in algs:
        vals = [hv_map[(inst, alg)] for inst in order]
        lw = 2.0 if alg == "A2-Beam-VRP" else 1.25
        ms = 5.5 if alg == "A2-Beam-VRP" else 4.2
        ax.plot(x, vals, color=col, marker=mk, linestyle=ls, lw=lw, markersize=ms, label=alg)

    ax.axvline(5.5, color="#888888", ls="-", lw=0.85, alpha=0.75)
    ax.text(2.5, 0.855, "n = 35 (4 Active C&D)", ha="center", fontsize=8.0, color="#444444", style="italic")
    ax.text(8.5, 0.855, "n = 55 (6 Active C&D)", ha="center", fontsize=8.0, color="#444444", style="italic")
    ax.set_xticks(x)
    ax.set_xticklabels(short_labels, fontsize=7.2)
    ax.set_ylim(0.695, 0.866)
    ax.set_ylabel("Normalized Hypervolume (HV)")
    ax.set_title(r"(a) Normalized HV Across 12 Solomon Instances (Friedman $p = 7.35 \times 10^{-7}$)")
    ax.grid(True, alpha=0.7)
    ax.legend(loc="lower right", ncol=2, fontsize=7.6)

    # Panel (b): Representative n=55 Pareto Frontier (sol_rc1_n55)
    ax = axes[1]
    inst = "sol_rc1_n55"
    d = frontiers[inst]
    styles = [
        ("Wang2023-A4", C_A0, "^", 44, "--", 1.1),
        ("Wang2023-A3", C_A1, "s", 44, "-.", 1.2),
        ("NSGA2-VRP", C_NSGA, "D", 28, ":", 1.1),
        ("A2-Beam-VRP", C_A2, "o", 56, "-", 1.9),
    ]
    for alg, col, mk, sz, ls, lw in styles:
        xs, ys = sort_frontier(d[alg])
        ax.plot(xs, ys, color=col, linestyle=ls, lw=lw, alpha=0.85)
        ax.scatter(
            xs, ys, color=col, marker=mk, s=sz,
            edgecolor="white" if alg == "A2-Beam-VRP" else col, lw=0.6,
            zorder=5 if alg == "A2-Beam-VRP" else 4,
            label=f"{alg} (min $\\Omega$={ys.min():.2f})"
        )

    xs_a2, ys_a2 = sort_frontier(d["A2-Beam-VRP"])
    ax.annotate(
        "Deep biosecurity tail:\nA2-Beam-VRP reaches\n" + rf"$\Omega = {ys_a2.min():.2f}$",
        xy=(xs_a2[-1], ys_a2[-1]),
        xytext=(1240, 32),
        fontsize=8.0,
        color=C_A2,
        arrowprops=dict(arrowstyle="->", color=C_A2, lw=0.95),
    )
    ax.set_title(r"(b) Large-Scale Frontier on sol_rc1_n55 ($n = 55$, 6 Active C&D)")
    ax.set_xlabel(r"Total Daily Logistics Cost $Z_{\mathrm{cost}}$")
    ax.set_ylabel(r"Peak Arc Biosecurity Risk $\Omega$")
    ax.grid(True, alpha=0.7)
    ax.legend(loc="upper right", fontsize=7.8)

    fig.tight_layout(w_pad=2.0)
    out = OUT_DIR / "fig_5_3_solomon_n55_benchmark.png"
    fig.savefig(out, dpi=DPI)
    plt.close(fig)
    return out


def build_fig_5_4() -> Path:
    """Figure 5.4: M0 vs M2 Price of Biosecurity (5 SVNS scenarios) & Right alpha-cut TFN audit."""
    pol_rows = list(csv.DictReader((RESULTS_DIR / "sensitivity_policy_m0_m1_m2.csv").open(encoding="utf-8")))
    alpha_rows = list(csv.DictReader((RESULTS_DIR / "sensitivity_alpha_cut.csv").open(encoding="utf-8")))

    fig, axes = plt.subplots(1, 2, figsize=(10.8, 4.35))

    # Panel (a): M0 Cost-Only vs M2 BA-VRP Price of Biosecurity across 5 SVNS scenarios
    ax = axes[0]
    scenarios = ["notebook_baseline", "deberta_ft", "bart_mnli", "laya", "ensemble"]
    scen_labels = ["Baseline", "DeBERTa-FT", "BART-MNLI", "LAYA", "Ensemble"]
    eps_levels = ["50", "25", "20", "15"]
    eps_colors = [C_NSGA, C_A2, C_GOLD, C_A1]

    p_map = {(r["scenario"], r["eps_cap"]): float(r["price_of_biosecurity_pct"]) for r in pol_rows}
    x = np.arange(len(scenarios))
    w = 0.19
    for idx_e, (eps, col) in enumerate(zip(eps_levels, eps_colors)):
        vals = [p_map[(sc, eps)] for sc in scenarios]
        offset = (idx_e - 1.5) * w
        ax.bar(
            x + offset, vals, width=w, color=col, edgecolor="#333333", lw=0.5,
            label=rf"M2 ($\varepsilon = {eps}$)"
        )

    ax.set_xticks(x)
    ax.set_xticklabels(scen_labels, fontsize=8.2)
    ax.set_ylim(0, 82)
    ax.set_ylabel("Price of Biosecurity (% Cost Premium vs. M0)")
    ax.set_title(r"(a) M0 ($\Omega = 85.0$) vs. M2 Cost Premium Across 5 SVNS Scenarios")
    ax.grid(True, axis="y", alpha=0.7)
    ax.legend(loc="upper right", ncol=2, fontsize=7.6)
    ax.text(
        0.02, 0.89,
        "M0 cost-only baseline:\n" + r"Cost = 499, 0 washes, $\Omega = 85.00$",
        transform=ax.transAxes,
        fontsize=7.4,
        color=C_RED,
        va="top",
        bbox=dict(boxstyle="round,pad=0.28", facecolor="#FFF5F5", edgecolor=C_RED, lw=0.6),
    )

    # Panel (b): Right alpha-cut sweep (eps = 25) showing ex-post TFN [Omega_L, Omega_M, Omega_R] + Cost
    ax = axes[1]
    sub = [r for r in alpha_rows if r["eps_target"] == "25"]
    sub.sort(key=lambda r: float(r["alpha"]))
    alphas = np.array([float(r["alpha"]) for r in sub])
    wL = np.array([float(r["expost_tfn_omega_L"]) for r in sub])
    wM = np.array([float(r["expost_tfn_omega_M"]) for r in sub])
    wR = np.array([float(r["expost_tfn_omega_R"]) for r in sub])
    wNom = np.array([float(r["omega_at_alpha"]) for r in sub])
    costs = np.array([float(r["opt_cost"]) for r in sub])

    ax.fill_between(alphas, wL, wR, color=C_A2, alpha=0.18, label=r"Ex-post TFN interval $[\Omega_L, \Omega_R]$")
    ax.plot(alphas, wR, color=C_RED, marker="^", lw=1.6, ms=5.0, label=r"Worst-case upper bound $\Omega_R$")
    ax.plot(alphas, wNom, color=C_A2, marker="o", lw=1.6, ms=4.8, label=r"Nominal right $\alpha$-cut $\Omega(\alpha)$")
    ax.plot(alphas, wM, color=C_NSGA, marker="s", lw=1.3, ms=4.2, ls="--", label=r"Modal estimate $\Omega_M$")
    ax.axhline(25.0, color=C_RED, ls=":", lw=1.2, label=r"Biosecurity cap $\varepsilon = 25$")

    ax.set_xlabel(r"Right $\alpha$-Cut Credibility Level $\alpha$ (0 = Worst-Case, 1 = Modal)")
    ax.set_ylabel(r"Ex-Post Biosecurity Peak Risk $\Omega$")
    ax.set_xlim(-0.04, 1.04)
    ax.set_ylim(5, 52)
    ax.grid(True, alpha=0.7)

    ax2 = ax.twinx()
    ax2.step(alphas, costs, where="mid", color=C_PURPLE, lw=1.6, ls="-.", marker="d", ms=4.2, label="Optimal Cost $Z^*$")
    ax2.set_ylabel(r"Optimal Daily Logistics Cost $Z^*$", color=C_PURPLE)
    ax2.tick_params(axis="y", labelcolor=C_PURPLE)
    ax2.set_ylim(660, 885)

    # Combine legends cleanly in empty upper-left region
    h1, l1 = ax.get_legend_handles_labels()
    h2, l2 = ax2.get_legend_handles_labels()
    ax.legend(h1 + h2, l1 + l2, loc="upper left", fontsize=7.0, ncol=2)
    ax.set_title(r"(b) Right $\alpha$-Cut Sweep & TFN Spread Audit ($\varepsilon = 25$)")

    fig.tight_layout(w_pad=2.2)
    out = OUT_DIR / "fig_5_4_sensitivity_policy_alpha.png"
    fig.savefig(out, dpi=DPI)
    plt.close(fig)
    return out


def main() -> int:
    setup_style()
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    generated = [
        build_fig_5_1(),
        build_fig_5_2(),
        build_fig_5_3(),
        build_fig_5_4(),
    ]
    for path in generated:
        print(f"Generated: {path.relative_to(REPO_ROOT)} ({path.stat().st_size:,} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
