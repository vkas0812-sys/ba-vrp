#!/usr/bin/env python3
"""Generate publication-grade 400-DPI Figure 4.3 (Stage-1 TFN Right alpha-Cut Geometry).

100% synchronized with Table 4.4 in chapter_04_solution_development.md and TFN_TABLE_4_4
in experiments/ba_vrp_benchmark/run_vrp_sensitivity_suite.py:
  - Exact right alpha-cut values U_0.80 = z^R - 0.80*(z^R - z^M):
      s_high = 0.740, s_med = 0.330, s_low = 0.280
      g_high = 0.870, g_med = 0.504, g_low = 0.304
      Sus_high = 0.916, Sus_med = 0.646, Sus_low = 0.446
      delta_h = 0.270
  - High-legibility 5x2 layout (aspect ~0.88) so Figure + caption stay on 1 A4 page.
  - Zero baked-in 'Figure.' caption and zero discrepancy warning notes.
"""

from __future__ import annotations

from pathlib import Path
import matplotlib

matplotlib.use("Agg")
from matplotlib.lines import Line2D
from matplotlib.patches import Patch
import matplotlib.pyplot as plt

THESIS_DIR = Path(__file__).resolve().parents[1]
OUT_PATH = THESIS_DIR / "chapters" / "04_solution_development" / "fig_4_3_tfn_alpha_cut.png"

ALPHA = 0.80

# 10 TFN parameters paired cleanly into 5 rows x 2 columns matching Table 4.4
PARAMS = [
    ("High-Risk Viral Load ($s_{\\mathrm{high}}$, F3)", 0.60, 0.70, 0.90),
    ("High-Risk Shedding ($g_{\\mathrm{high}}$, F3)", 0.70, 0.85, 0.95),
    ("Medium-Risk Viral Load ($s_{\\mathrm{med}}$, F2)", 0.20, 0.30, 0.45),
    ("Medium-Risk Shedding ($g_{\\mathrm{med}}$, F2)", 0.35, 0.48, 0.60),
    ("Low-Risk Viral Load ($s_{\\mathrm{low}}$, F1)", 0.15, 0.25, 0.40),
    ("Low-Risk Shedding ($g_{\\mathrm{low}}$, F1)", 0.18, 0.28, 0.40),
    ("High-Risk Susceptibility ($\\mathrm{Sus}_{\\mathrm{high}}$, F3)", 0.80, 0.90, 0.98),
    ("Medium-Risk Susceptibility ($\\mathrm{Sus}_{\\mathrm{med}}$, F2)", 0.50, 0.62, 0.75),
    ("Low-Risk Susceptibility ($\\mathrm{Sus}_{\\mathrm{low}}$, F1)", 0.30, 0.42, 0.55),
    ("C&D Wash Residual Fraction ($\\delta_h$)", 0.15, 0.25, 0.35),
]


def main() -> None:
    plt.rcParams.update(
        {
            "font.family": "serif",
            "font.serif": ["Times New Roman", "DejaVu Serif", "Liberation Serif"],
            "mathtext.fontset": "stix",
            "font.size": 10.5,
            "axes.titlesize": 11.2,
            "axes.titleweight": "bold",
            "axes.labelsize": 10.2,
            "xtick.labelsize": 9.6,
            "ytick.labelsize": 9.4,
            "axes.spines.top": False,
            "axes.spines.right": False,
            "figure.facecolor": "white",
            "axes.facecolor": "white",
        }
    )

    fig, axes = plt.subplots(5, 2, figsize=(11.2, 9.8), dpi=400, sharex=True, sharey=True)
    fig.subplots_adjust(left=0.065, right=0.985, top=0.905, bottom=0.065, wspace=0.14, hspace=0.46)

    c_navy = "#1E3A8A"
    c_fill = "#DBEAFE"
    c_cut_band = "#FDE68A"
    c_red = "#B91C1C"
    c_slate = "#475569"

    for idx, (ax, (title, zl, zm, zr)) in enumerate(zip(axes.flatten(), PARAMS)):
        l_cut = zl + ALPHA * (zm - zl)
        u_cut = zr - ALPHA * (zr - zm)

        # Full TFN membership triangle
        ax.fill([zl, zm, zr], [0.0, 1.0, 0.0], color=c_fill, alpha=0.65, zorder=2)
        ax.plot([zl, zm, zr], [0.0, 1.0, 0.0], color=c_navy, lw=2.0, zorder=4)

        # Shaded alpha-cut interval [L_0.80, U_0.80]
        ax.fill(
            [l_cut, l_cut, zm, u_cut, u_cut],
            [0.0, ALPHA, 1.0, ALPHA, 0.0],
            color=c_cut_band,
            alpha=0.55,
            zorder=3,
        )
        ax.axhline(ALPHA, color=c_slate, ls="--", lw=1.0, alpha=0.8, zorder=3)
        ax.plot([l_cut, u_cut], [ALPHA, ALPHA], color="#334155", lw=2.0, zorder=5)

        # Conservative right endpoint U_0.80
        ax.plot([u_cut, u_cut], [0.0, ALPHA], color=c_red, ls="-", lw=1.9, zorder=6)
        ax.scatter([u_cut], [ALPHA], color=c_red, s=38, zorder=7)

        # Smart label placement to avoid overlap with triangle peak
        on_left = u_cut > 0.68
        tx = u_cut - 0.035 if on_left else u_cut + 0.03
        ha = "right" if on_left else "left"
        ax.annotate(
            f"$U_{{0.80}} = {u_cut:.3f}$\n$({zl:.2f},\\,{zm:.2f},\\,{zr:.2f})$",
            xy=(u_cut, ALPHA),
            xytext=(tx, 0.54),
            ha=ha,
            va="center",
            fontsize=9.6,
            fontweight="bold",
            color="#7F1D1D",
            bbox=dict(boxstyle="round,pad=0.22", fc="#FFFBEB", ec=c_red, lw=0.9),
            arrowprops=dict(arrowstyle="->", color=c_red, lw=1.15),
            zorder=8,
        )

        ax.set_title(title, pad=4)
        ax.set_xlim(0.08, 1.04)
        ax.set_ylim(0.0, 1.12)
        ax.set_yticks([0.0, 0.5, 0.8, 1.0])
        ax.grid(True, ls=":", lw=0.6, color="#CBD5E1", zorder=1)
        if idx % 2 == 0:
            ax.set_ylabel("$\\mu_{\\tilde{z}}(x)$", fontweight="bold")
        if idx >= 8:
            ax.set_xlabel("Parameter Scale $x \\in [0, 1]$", fontweight="bold")

    legend_handles = [
        Line2D([0], [0], color=c_navy, lw=2.0, label="TFN Membership $\\tilde{z} = (z^L, z^M, z^R)$"),
        Patch(facecolor=c_cut_band, edgecolor="#475569", alpha=0.75, label="$\\alpha$-Cut Interval $[L_{0.80}, U_{0.80}]$ ($\\alpha = 0.80$)"),
        Line2D([0], [0], color=c_red, marker="o", lw=1.9, markersize=6, label="Selected Right Cut $U_{0.80} = z^R - 0.80(z^R - z^M)$ (Table 4.4)"),
    ]
    fig.legend(
        handles=legend_handles,
        loc="upper center",
        bbox_to_anchor=(0.52, 0.985),
        ncol=3,
        frameon=True,
        facecolor="#F8FAFC",
        edgecolor="#CBD5E1",
        fontsize=10.2,
    )

    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT_PATH, dpi=400)
    plt.close(fig)
    print(f"Generated {OUT_PATH} ({OUT_PATH.stat().st_size / 1024:.1f} KB)")


if __name__ == "__main__":
    main()
