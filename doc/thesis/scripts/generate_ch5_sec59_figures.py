#!/usr/bin/env python3
"""Generate publication-quality (300 DPI) Chapter 5 Section 5.9 figures directly
from frozen Fixed-Station BA-VRP benchmark CSV/JSON logs.

Outputs (saved under ``doc/thesis/chapters/05_results/``):
  - fig_5_5_fullspec_n100_n400_scaling.png
  - fig_5_6_montecarlo_exceedance_and_knee.png
  - fig_5_7_montecarlo_8regime_heatmap.png
"""
from __future__ import annotations

import csv
import json
from collections import defaultdict
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
from matplotlib.colors import LinearSegmentedColormap
import matplotlib.patches as patches
import matplotlib.pyplot as plt
import numpy as np

REPO_ROOT = Path(__file__).resolve().parents[3]
RES_CORE = REPO_ROOT / "experiments" / "ba_vrp_benchmark" / "results"
RES_FULL = REPO_ROOT / "experiments" / "full_operational_vrp_benchmark" / "results"
OUT_DIR = REPO_ROOT / "doc" / "thesis" / "chapters" / "05_results"

DPI = 300

# Colorblind-safe Okabe-Ito publication palette
C_BLUE = "#0072B2"
C_EMERALD = "#059669"
C_AMBER = "#E69F00"
C_RED = "#D55E00"
C_CRIMSON = "#B91C1C"
C_PURPLE = "#CC79A7"
C_SLATE = "#334155"
C_GRAY = "#94A3B8"
C_DARK = "#0F172A"


def setup_style() -> None:
    plt.rcParams.update(
        {
            "font.family": "DejaVu Sans",
            "font.size": 10,
            "axes.titlesize": 11.6,
            "axes.titleweight": "bold",
            "axes.labelsize": 10.2,
            "xtick.labelsize": 9.2,
            "ytick.labelsize": 9.2,
            "legend.fontsize": 8.4,
            "axes.spines.top": False,
            "axes.spines.right": False,
            "figure.facecolor": "white",
            "axes.facecolor": "white",
            "savefig.dpi": DPI,
        }
    )


def load_csv(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def save_figure(fig: plt.Figure, filename: str) -> Path:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    out = OUT_DIR / filename
    fig.savefig(out, dpi=DPI, bbox_inches="tight", pad_inches=0.20, facecolor="white")
    plt.close(fig)
    return out


def build_fig_5_5() -> Path:
    """Figure 5.5: Full-Specification Scaling Across Tier 2 (n = 100) and Tier 3 (n = 100-400)."""
    s_rows = load_csv(RES_CORE / "solomon_n100_fullspec_runs.csv")
    l_rows = load_csv(RES_FULL / "largescale_test30_instance_means.csv")

    fams = ["C101", "C201", "R101", "R201", "RC101", "RC201"]
    fam_keys = [
        "sol_c1_n100_fullspec",
        "sol_c2_n100_fullspec",
        "sol_r1_n100_fullspec",
        "sol_r2_n100_fullspec",
        "sol_rc1_n100_fullspec",
        "sol_rc2_n100_fullspec",
    ]
    by_s = {(r["instance_id"], r["algorithm"]): float(r["hv"]) for r in s_rows}

    mean_hv_s = {
        ak: float(np.mean([by_s[(fk, ak)] for fk in fam_keys]))
        for ak in ("Wang2023-A4-FullSpec", "Wang2023-A3-FullSpec", "A2-Beam-FullSpec")
    }

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14.4, 5.3), gridspec_kw={"wspace": 0.25})
    x = np.arange(len(fams) + 1)
    w = 0.25

    for idx, (ak, lbl, col) in enumerate(
        [
            ("Wang2023-A4-FullSpec", f"Wang2023-A4 ({mean_hv_s['Wang2023-A4-FullSpec']:.3f})", C_GRAY),
            ("Wang2023-A3-FullSpec", f"Wang2023-A3 ({mean_hv_s['Wang2023-A3-FullSpec']:.3f})", C_AMBER),
            ("A2-Beam-FullSpec", f"A2-Beam-FullSpec ({mean_hv_s['A2-Beam-FullSpec']:.3f}, 6/6)", C_EMERALD),
        ]
    ):
        vals = [by_s[(fk, ak)] for fk in fam_keys]
        vals.append(float(np.mean(vals)))
        bars = ax1.bar(x + (idx - 1) * w, vals, width=w, color=col, edgecolor="white", label=lbl, zorder=3)
        if ak == "A2-Beam-FullSpec":
            for b, v in zip(bars, vals):
                ax1.text(
                    b.get_x() + b.get_width() / 2,
                    v + 0.018,
                    f"{v:.2f}",
                    ha="center",
                    va="bottom",
                    fontsize=7.8,
                    fontweight="bold",
                    color="#065F46",
                )

    ax1.axvline(5.5, color=C_SLATE, ls="--", lw=1.1, alpha=0.6)
    ax1.set_xticks(x)
    ax1.set_xticklabels(fams + ["Mean"], fontweight="bold")
    ax1.set_ylim(0, 1.18)
    ax1.set_ylabel("Normalized Hypervolume", fontweight="bold")
    ax1.set_title("(a) Tier 2: Full Solomon n = 100 (G1–G9, Table 5.11)", pad=10)
    ax1.grid(axis="y", ls=":", alpha=0.5, zorder=0)
    ax1.legend(loc="upper center", ncol=2, frameon=True, facecolor="white", fontsize=7.8)

    # Panel (b): Multi-Depot TestLarge30 Cohort HV (n = 100-400)
    cohorts = ["n100", "n200", "n300", "n400"]
    hv_by: dict[tuple[str, str], list[float]] = defaultdict(list)
    cost_by_m: dict[str, list[float]] = defaultdict(list)
    for r in l_rows:
        hv_by[(r["cohort"], r["method"])].append(float(r["mean_hv"]))
        cost_by_m[r["method"]].append(float(r["mean_best_cost"]))

    mean_cost = {m: float(np.mean(vs)) for m, vs in cost_by_m.items()}
    xc = np.arange(len(cohorts))

    for mk, lbl, col, mkr, ls in [
        ("ALNS-Base-9C", f"ALNS-Base-9C (Cost {mean_cost['ALNS-Base-9C']:.0f})", C_GRAY, "o", "--"),
        ("Corridor-A2-LNS-9C", f"Corridor-A2-LNS (Cost {mean_cost['Corridor-A2-LNS-9C']:.0f})", C_PURPLE, "s", "-."),
        ("A2-Beam-9C", f"A2-Beam-9C (Cost {mean_cost['A2-Beam-9C']:.0f})", C_BLUE, "^", ":"),
        ("Evo-HGS-LNS-9C", f"Evo-HGS-LNS-9C (0 MILP, Cost {mean_cost['Evo-HGS-LNS-9C']:.0f})", C_EMERALD, "D", "-"),
    ]:
        ys = [float(np.mean(hv_by[(c, mk)])) for c in cohorts]
        ax2.plot(
            xc,
            ys,
            marker=mkr,
            ls=ls,
            lw=2.8 if mk == "Evo-HGS-LNS-9C" else 1.8,
            ms=7.8 if mk == "Evo-HGS-LNS-9C" else 6.0,
            color=col,
            label=lbl,
            zorder=5 if mk == "Evo-HGS-LNS-9C" else 3,
        )
        if mk == "Evo-HGS-LNS-9C":
            ax2.annotate(
                f"#1 at n=400: HV = {ys[-1]:.4f}\n#1 Best Cost = {mean_cost[mk]:.1f}\n(30W/0T/0L vs ALNS)",
                xy=(3, ys[-1]),
                xytext=(1.55, 0.56),
                arrowprops=dict(arrowstyle="->", color=C_EMERALD, lw=1.5),
                fontsize=8.2,
                fontweight="bold",
                color="#065F46",
                bbox=dict(boxstyle="round,pad=0.32", fc="#ECFDF5", ec=C_EMERALD),
            )

    ax2.set_xticks(xc)
    ax2.set_xticklabels(["n = 100", "n = 200", "n = 300", "n = 400"], fontweight="bold")
    ax2.set_ylim(0.18, 0.64)
    ax2.set_ylabel("Mean Normalized Hypervolume", fontweight="bold")
    ax2.set_title("(b) Tier 3: Multi-Depot TestLarge30 (n = 100–400, Table 5.12)", pad=10)
    ax2.grid(True, ls=":", alpha=0.5)
    ax2.legend(loc="center right", bbox_to_anchor=(0.99, 0.43), frameon=True, facecolor="white", fontsize=7.9)

    fig.suptitle(
        "Full-Specification Nine-Constraint Scaling Across Tier 2 (n = 100) and Tier 3 (n = 100–400)",
        fontsize=12.4,
        fontweight="bold",
        y=1.02,
    )
    return save_figure(fig, "fig_5_5_fullspec_n100_n400_scaling.png")


def build_fig_5_6() -> Path:
    """Figure 5.6: 50,000-Draw Monte Carlo Risk-Ceiling Exceedance & Cost-Reliability Knee."""
    mc_rows = load_csv(RES_CORE / "montecarlo_deep_n12_50k.csv")
    summ = load_json(RES_CORE / "montecarlo_deep_summary.json")["efficiency_overall_n12"]

    pols = ["M0_CostOnly", "PreDefuzz_a080", "InSolver_a080", "InSolver_3cut", "InSolver_cr090", "InSolver_cr100"]
    plabels = [
        "M0\nCost-Only",
        "PreDefuzz\n(α=0.80)",
        "InSolver\n(α=0.80)",
        "InSolver\n3-Cut",
        "InSolver\nCr≥0.90",
        "InSolver\nCr=1.00",
    ]

    def reg_mean(pol: str, reg: str) -> float:
        vals = [float(r["prob_violate_eps_pct"]) for r in mc_rows if r["policy"] == pol and r["regime"] == reg]
        return float(np.mean(vals))

    ov = [float(summ[p]["mean_viol_pct"]) for p in pols]
    r1 = [reg_mean(p, "R1_Endemic_Triangular") for p in pols]
    r2 = [reg_mean(p, "R2_Epidemic_Wave_RightSkew") for p in pols]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14.4, 5.3), gridspec_kw={"wspace": 0.25})
    xp = np.arange(len(pols))
    w = 0.26

    ax1.bar(xp - w, ov, width=w, color=C_BLUE, edgecolor="white", label="Overall (8 Regimes)", zorder=3)
    ax1.bar(xp, r1, width=w, color=C_EMERALD, edgecolor="white", label="Endemic R1 (Triangular)", zorder=3)
    ax1.bar(xp + w, r2, width=w, color=C_RED, edgecolor="white", label="Epidemic R2 (Right-Skew)", zorder=3)

    for idx in [1, 3, 4, 5]:
        ax1.text(xp[idx] - w, ov[idx] + 1.5, f"{ov[idx]:.1f}%", ha="center", va="bottom", fontsize=7.0, fontweight="bold", color=C_BLUE)
        if idx in (1, 3):
            ax1.text(xp[idx] + 0.02, r1[idx] + 1.5, f"{r1[idx]:.1f}%", ha="center", va="bottom", fontsize=7.0, fontweight="bold", color="#065F46")
            ax1.text(xp[idx] + w, r2[idx] + 1.5, f"{r2[idx]:.1f}%", ha="center", va="bottom", fontsize=7.0, fontweight="bold", color=C_CRIMSON)
        elif idx == 4:
            ax1.text(xp[idx], r1[idx] + 1.4, f"{r1[idx]:.2f}%", ha="center", va="bottom", fontsize=6.8, fontweight="bold", color="#065F46")
            ax1.text(xp[idx] + w + 0.05, r2[idx] + 5.8, f"{r2[idx]:.2f}%", ha="center", va="bottom", fontsize=6.8, fontweight="bold", color=C_CRIMSON)
            ax1.plot([xp[idx] + w, xp[idx] + w + 0.04], [r2[idx] + 0.8, r2[idx] + 5.3], color=C_CRIMSON, lw=0.7)
        elif idx == 5:
            ax1.text(xp[idx] + w / 2, 1.8, f"{r1[idx]:.2f}% / {r2[idx]:.2f}%", ha="center", va="bottom", fontsize=6.7, fontweight="bold", color="#065F46")

    ax1.set_xticks(xp)
    ax1.set_xticklabels(plabels, fontsize=8.4, fontweight="bold")
    ax1.set_ylim(0, 114)
    ax1.set_ylabel("Risk-Ceiling Exceedance $P(\\Omega > \\varepsilon)$ (%)", fontweight="bold")
    ax1.set_title("(a) 50,000-Draw MC Exceedance Across Regimes (Table 5.13)", pad=10)
    ax1.grid(axis="y", ls=":", alpha=0.5, zorder=0)
    ax1.legend(loc="upper right", frameon=True, facecolor="white", fontsize=8.1)

    # Panel (b): Cost vs. Exceedance & CVaR95 Trade-off
    bio_pols = pols[1:]
    costs = [float(summ[p]["mean_cost"]) for p in bio_pols]
    cvars = [float(summ[p]["mean_mc_cvar95"]) for p in bio_pols]
    viols = [float(summ[p]["mean_viol_pct"]) for p in bio_pols]
    infeas_cr100 = 240 - int(summ["InSolver_cr100"]["n"])
    prem_cr090 = 100.0 * (costs[3] - costs[0]) / costs[0]
    pcols = [C_RED, C_AMBER, C_BLUE, C_EMERALD, "#065F46"]

    ax2.plot(costs, viols, color=C_SLATE, ls="--", lw=1.6, zorder=2)
    for c, v, col, p in zip(costs, viols, pcols, bio_pols):
        sz = 230 if p == "InSolver_cr090" else 130
        mkr = "*" if p == "InSolver_cr090" else "o"
        ax2.scatter([c], [v], s=sz, color=col, marker=mkr, edgecolors=C_DARK, linewidths=1.1, zorder=5)

    ann = [
        (
            f"PreDefuzz (α=0.80)\nCost {costs[0]:.1f} | Viol {viols[0]:.1f}%\nCVaR95 = {cvars[0]:.2f}",
            (costs[0], viols[0]),
            (636, 54.0),
            C_RED,
        ),
        (
            f"InSolver (α=0.80)\nCost {costs[1]:.1f} | Viol {viols[1]:.1f}%",
            (costs[1], viols[1]),
            (612, 39.5),
            C_AMBER,
        ),
        (
            f"InSolver 3-Cut\nCost {costs[2]:.1f} | Viol {viols[2]:.1f}%\nCVaR95 = {cvars[2]:.2f}",
            (costs[2], viols[2]),
            (676, 32.0),
            C_BLUE,
        ),
        (
            f"★ Recommended Knee:\nInSolver Cr ≥ 0.90 (+{prem_cr090:.1f}% cost)\nR1 = {r1[4]:.2f}%, R2 = {r2[4]:.2f}%\nCVaR95 = {cvars[3]:.2f}",
            (costs[3], viols[3]),
            (620, 7.5),
            C_EMERALD,
        ),
        (
            f"InSolver Cr = 1.00\nCost {costs[4]:.1f} | Viol {viols[4]:.1f}%\n({infeas_cr100}/240 infeasible)",
            (costs[4], viols[4]),
            (697, 22.5),
            "#065F46",
        ),
    ]
    for txt, xy, xytext, col in ann:
        ax2.annotate(
            txt,
            xy=xy,
            xytext=xytext,
            arrowprops=dict(arrowstyle="->", color=col, lw=1.3),
            fontsize=7.9,
            fontweight="bold" if "★" in txt else "normal",
            color="#065F46" if "★" in txt else C_DARK,
            bbox=dict(boxstyle="round,pad=0.28", fc="#ECFDF5" if "★" in txt else "white", ec=col, lw=1.0),
        )

    ax2.set_xlim(608, 750)
    ax2.set_ylim(2, 63)
    ax2.set_xlabel("Mean Daily Logistics Cost (Monetary Units)", fontweight="bold")
    ax2.set_ylabel("Overall MC Exceedance $P(\\Omega > \\varepsilon)$ (%)", fontweight="bold")
    ax2.set_title("(b) Cost–Reliability Trade-off & Recommended Cr ≥ 0.90 Knee", pad=10)
    ax2.grid(True, ls=":", alpha=0.5)

    fig.suptitle(
        "50,000-Draw × 8-Regime Monte Carlo Epistemic Audit: Pre-MIP Defuzzification vs. In-Solver TFN (76.8M Route Evaluations)",
        fontsize=11.7,
        fontweight="bold",
        y=1.02,
    )
    return save_figure(fig, "fig_5_6_montecarlo_exceedance_and_knee.png")


def build_fig_5_7() -> Path:
    """Figure 5.7: Complete 8-Regime x 6-Policy Monte Carlo Exceedance Heatmap."""
    mc_rows = load_csv(RES_CORE / "montecarlo_deep_n12_50k.csv")
    regimes = [
        ("R1_Endemic_Triangular", "R1: Endemic Triangular"),
        ("R2_Epidemic_Wave_RightSkew", "R2: Epidemic Right-Skew"),
        ("R3_Spatial_Zone_Cluster_r075", "R3: Spatial Cluster (r=0.75)"),
        ("R4_Wet_Cold_Monsoon_Decay", "R4: Wet/Cold Monsoon Decay"),
        ("R5_CD_Wash_Failure_Mixture", "R5: C&D Wash Failure Shock"),
        ("R6_Silent_Subclinical_Misclass", "R6: Subclinical Misclass."),
        ("R7_Correlated_Systemic_r065", "R7: Correlated Systemic (r=0.65)"),
        ("R8_Compound_Crisis", "R8: Compound Out-of-TFN Crisis"),
    ]
    pols = ["M0_CostOnly", "PreDefuzz_a080", "InSolver_a080", "InSolver_3cut", "InSolver_cr090", "InSolver_cr100"]
    plabels = [
        "M0\nCost-Only",
        "PreDefuzz\n(α=0.80)",
        "InSolver\n(α=0.80)",
        "InSolver\n3-Cut",
        "InSolver\nCr ≥ 0.90",
        "InSolver\nCr = 1.00",
    ]

    mat = np.zeros((len(regimes), len(pols)))
    for i, (rk, _) in enumerate(regimes):
        for j, pk in enumerate(pols):
            vals = [float(r["prob_violate_eps_pct"]) for r in mc_rows if r["regime"] == rk and r["policy"] == pk]
            mat[i, j] = float(np.mean(vals))

    fig, ax = plt.subplots(figsize=(12.4, 6.2))
    cmap = LinearSegmentedColormap.from_list("risk_heat", ["#ECFDF5", "#FEF9C3", "#FDBA74", "#EF4444", "#7F1D1D"])
    im = ax.imshow(mat, cmap=cmap, vmin=0, vmax=100, aspect="auto")

    for i in range(len(regimes)):
        for j in range(len(pols)):
            v = mat[i, j]
            tc = "white" if v >= 62 else C_DARK
            ax.text(j, i, f"{v:.2f}%" if v < 1.0 else f"{v:.1f}%", ha="center", va="center", fontsize=9.0, fontweight="bold", color=tc)

    rect = patches.Rectangle((3.5, -0.5), 1.0, len(regimes), fill=False, edgecolor="#065F46", lw=2.6, zorder=5)
    ax.add_patch(rect)

    ax.set_xticks(np.arange(len(pols)))
    ax.set_xticklabels(plabels, fontsize=9.0, fontweight="bold")
    ax.set_yticks(np.arange(len(regimes)))
    ax.set_yticklabels([r[1] for r in regimes], fontsize=9.0, fontweight="bold")
    cbar = fig.colorbar(im, ax=ax, shrink=0.85, pad=0.02)
    cbar.set_label("Risk-Ceiling Exceedance $P(\\Omega > \\varepsilon)$ (%)", fontweight="bold")
    ax.set_title(
        "Complete 8-Regime × 6-Policy Monte Carlo Exceedance Heatmap (50,000 Draws/Config; 76.8M Route Evaluations)",
        pad=14,
        fontsize=11.5,
    )
    fig.text(
        0.5,
        0.01,
        "Emerald frame highlights recommended InSolver Cr ≥ 0.90 (224/240 feasible): keeps in-support R1–R3 & R7 at 0.06%–0.87%, with higher exceedance concentrated in out-of-support shocks (R4–R6, R8).",
        ha="center",
        fontsize=8.3,
        color=C_SLATE,
    )
    return save_figure(fig, "fig_5_7_montecarlo_8regime_heatmap.png")


def main() -> int:
    setup_style()
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    generated = [
        build_fig_5_5(),
        build_fig_5_6(),
        build_fig_5_7(),
    ]
    for path in generated:
        print(f"Generated: {path.relative_to(REPO_ROOT)} ({path.stat().st_size:,} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
