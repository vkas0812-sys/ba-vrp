#!/usr/bin/env python3
"""Generate the 8 finalized 300-DPI PNG figures for BA-VRP Thesis Chapters 1 & 2.

Reads exclusively from the self-contained snapshot under:
  doc/thesis/data/ch1_ch2_scoping_snapshot/

Outputs deterministically to:
  doc/thesis/chapters/01_introduction/figures/fig_1_{1..3}_*.png
  doc/thesis/chapters/02_related_works/figures/fig_2_{1..5}_*.png
"""

from __future__ import annotations

import argparse
import csv
import json
import math
from collections import Counter, defaultdict
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.patches as patches
from matplotlib.colors import LinearSegmentedColormap
import matplotlib.pyplot as plt
import numpy as np

THESIS_DIR = Path(__file__).resolve().parents[1]
SNAP_DIR = THESIS_DIR / "data" / "ch1_ch2_scoping_snapshot"
CH1_FIG_DIR = THESIS_DIR / "chapters" / "01_introduction" / "figures"
CH2_FIG_DIR = THESIS_DIR / "chapters" / "02_related_works" / "figures"

# Colorblind-safe Okabe-Ito + slate palette
C_BLUE = "#0072B2"
C_SKY = "#56B4E9"
C_GREEN = "#009E73"
C_AMBER = "#E69F00"
C_RED = "#D55E00"
C_PURPLE = "#CC79A7"
C_SLATE = "#334155"
C_GRAY = "#94A3B8"
C_DARK = "#0F172A"

ROLE_ORDER = [
    "Core_Feed_VRP",
    "Livestock_Collection_VRP",
    "Vet_Epi_CD_Calib",
    "CrossDomain_Risk_Benchmark",
    "Prior_Review",
]
ROLE_LABELS = {
    "Core_Feed_VRP": "Stream 1: Animal/Fish Feed VRP-IRP (n=13)",
    "Livestock_Collection_VRP": "Stream 2: Livestock, Poultry & Dairy VRP (n=25)",
    "Vet_Epi_CD_Calib": "Stream 3: Veterinary Transport & C&D (n=18)",
    "CrossDomain_Risk_Benchmark": "Stream 4: Infectious/Hazmat Risk Routing (n=27)",
    "Prior_Review": "Prior Surrounding Reviews (n=4)",
}
ROLE_COLORS = {
    "Core_Feed_VRP": C_BLUE,
    "Livestock_Collection_VRP": C_SKY,
    "Vet_Epi_CD_Calib": C_GREEN,
    "CrossDomain_Risk_Benchmark": C_AMBER,
    "Prior_Review": "#9CA3AF",
}

U2_SUBTYPE_BY_CITEKEY = {
    "sun2020fuzzy": "U2a",
    "gholamian2021hybridization": "U2a",
    "szmelterjarosz2021neutrosophic": "U2a",
    "ghosh2023closed": "U2a",
    "feyzli2025sustainable": "U2a",
    "bahri2018generic": "U2c",
    "zandieh2023comprehensive": "U2c",
    "jiang2026multimodal": "U2c",
}


def set_pub_style() -> None:
    plt.rcParams.update(
        {
            "font.family": "DejaVu Sans",
            "font.size": 10,
            "axes.titlesize": 12,
            "axes.titleweight": "bold",
            "axes.labelsize": 10.5,
            "xtick.labelsize": 9.5,
            "ytick.labelsize": 9.5,
            "legend.fontsize": 9,
            "axes.spines.top": False,
            "axes.spines.right": False,
            "figure.facecolor": "white",
            "axes.facecolor": "white",
            "savefig.dpi": 300,
        }
    )


def save_fig(fig: plt.Figure, out: Path) -> Path:
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, dpi=300, bbox_inches="tight", pad_inches=0.2, facecolor="white")
    plt.close(fig)
    return out


def load_csv(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def get_u2_sub(row: dict[str, str]) -> str:
    u = row["axis4_uncertainty"]
    if u == "U2":
        return U2_SUBTYPE_BY_CITEKEY.get(row["citekey"], "U2a")
    return u


def draw_box(
    ax: plt.Axes,
    x: float,
    y: float,
    w: float,
    h: float,
    text: str,
    fc: str = "#F8FAFC",
    ec: str = C_SLATE,
    lw: float = 1.4,
    ls: str = "-",
    tc: str = C_DARK,
    fs: float = 9.2,
    fw: str = "normal",
    pad: float = 0.012,
    ha: str = "center",
    va: str = "center",
    zorder: int = 3,
) -> patches.FancyBboxPatch:
    box = patches.FancyBboxPatch(
        (x, y),
        w,
        h,
        boxstyle=f"round,pad={pad},rounding_size=0.015",
        facecolor=fc,
        edgecolor=ec,
        linewidth=lw,
        linestyle=ls,
        zorder=zorder,
    )
    ax.add_patch(box)
    if text:
        tx = x + w / 2 if ha == "center" else x + 0.015
        ty = y + h / 2 if va == "center" else y + h - 0.015
        ax.text(tx, ty, text, ha=ha, va=va, fontsize=fs, fontweight=fw, color=tc, zorder=zorder + 1, linespacing=1.28)
    return box


def draw_arrow(
    ax: plt.Axes,
    p1: tuple[float, float],
    p2: tuple[float, float],
    color: str = C_SLATE,
    lw: float = 1.8,
    ls: str = "-",
    rad: float = 0.0,
    zorder: int = 2,
) -> None:
    ax.annotate(
        "",
        xy=p2,
        xytext=p1,
        arrowprops=dict(
            arrowstyle="-|>,head_length=0.55,head_width=0.32",
            color=color,
            lw=lw,
            linestyle=ls,
            connectionstyle=f"arc3,rad={rad}",
        ),
        zorder=zorder,
    )


def plot_fig_1_1() -> Path:
    """Figure 1.1 (F01): Temporal publication surge after 2018 ASF emergence (n=87)."""
    rows = load_csv(SNAP_DIR / "table_temporal_trends.csv")
    years = [int(r["year"]) for r in rows]
    x = np.arange(len(years))
    cum = [int(r["cumulative_total"]) for r in rows]

    fig, ax1 = plt.subplots(figsize=(12.2, 5.2))
    bottom = np.zeros(len(years))
    for role in ROLE_ORDER:
        vals = np.array([int(r[role]) for r in rows], dtype=float)
        ax1.bar(
            x,
            vals,
            bottom=bottom,
            width=0.72,
            color=ROLE_COLORS[role],
            edgecolor="white",
            linewidth=0.6,
            label=ROLE_LABELS[role],
            zorder=3,
        )
        bottom += vals

    idx_2018 = years.index(2018)
    ax1.axvspan(idx_2018 - 0.5, len(years) - 0.4, color="#FEF2F2", alpha=0.65, zorder=1)
    ax1.axvline(idx_2018 - 0.5, color="#B91C1C", linestyle="--", linewidth=1.8, zorder=4)

    ax1.set_xticks(x)
    ax1.set_xticklabels([str(y) for y in years], rotation=45, ha="right")
    ax1.set_ylabel("Annual Publications (Articles / Reviews)", fontweight="bold", color=C_DARK)
    ax1.set_ylim(0, 17.5)
    ax1.grid(axis="y", linestyle=":", alpha=0.5, zorder=0)

    ax2 = ax1.twinx()
    ax2.spines["top"].set_visible(False)
    ax2.plot(x, cum, color=C_DARK, marker="o", markersize=4.5, linewidth=2.0, label="Cumulative Corpus (n = 87)", zorder=5)
    ax2.set_ylabel("Cumulative Included Studies", fontweight="bold", color=C_DARK)
    ax2.set_ylim(0, 105)

    ax1.text(
        7.5,
        8.6,
        "Pre-ASF Era (2005–2017)\n15 studies | 1.15 / yr (17.2%)",
        ha="center",
        va="center",
        fontsize=9.2,
        fontweight="bold",
        color=C_SLATE,
        bbox=dict(boxstyle="round,pad=0.45", facecolor="white", edgecolor=C_GRAY, lw=1.1),
        zorder=6,
    )
    ax1.text(
        16.2,
        15.6,
        "Post-2018 Global ASF Panzootic Acceleration\n72 / 87 studies (82.8%) | 8.00 / yr (6.93× velocity jump)\n57 studies (65.5%) in 2021–2026; peak = 13 in 2025",
        ha="center",
        va="center",
        fontsize=9.2,
        fontweight="bold",
        color="#991B1B",
        bbox=dict(boxstyle="round,pad=0.45", facecolor="white", edgecolor="#B91C1C", lw=1.3),
        zorder=6,
    )

    h1, l1 = ax1.get_legend_handles_labels()
    h2, l2 = ax2.get_legend_handles_labels()
    ax1.legend(h1 + h2, l1 + l2, loc="upper left", frameon=True, facecolor="white", framealpha=0.95, edgecolor="#CBD5E1", fontsize=8.4)
    ax1.set_title("Post-2018 African Swine Fever Inflection Across Routing & Biosecurity Literature (n = 87)", pad=14)
    fig.text(
        0.5,
        -0.02,
        "Source: Author's PRISMA 2020 scoping corpus (2005–2026, n = 87); Stream 4 restricted to fixed-facility & risk-routing context.",
        ha="center",
        fontsize=8.3,
        color="#475569",
    )
    return save_fig(fig, CH1_FIG_DIR / "fig_1_1_asf_publication_surge.png")


def plot_fig_1_2() -> Path:
    """Figure 1.2 (F02): ASF indirect-contact catastrophe chain vs fixed-station C&D detour + cost-risk conflict."""
    fig = plt.figure(figsize=(13.8, 7.6))
    gs = fig.add_gridspec(2, 2, height_ratios=[1.15, 1.0], width_ratios=[1.18, 1.0], hspace=0.30, wspace=0.26)

    ax_top = fig.add_subplot(gs[0, :])
    ax_top.set_xlim(0, 1)
    ax_top.set_ylim(0, 1)
    ax_top.axis("off")
    ax_top.set_title(r"Operational Conflict: Unwashed Minimum-Cost Dispatch vs. Fixed-Station C&D Detour ($y_w = \bar{y}$)", pad=10)

    ax_top.text(0.01, 0.77, "A. Conventional\nMin-Cost Route\n(Unacceptable)", fontsize=9.2, fontweight="bold", color="#991B1B", va="center")
    draw_box(ax_top, 0.14, 0.64, 0.12, 0.25, "Feed Mill\n(Clean Start\n" + r"$\rho_0 = 0.15$)", fc="#EFF6FF", ec=C_BLUE, fw="bold", fs=8.8)
    draw_box(ax_top, 0.31, 0.64, 0.15, 0.25, "High-Risk ('Red')\nFarm " + r"$j$" + "\n" + r"$\rho_{\mathrm{out}} = \rho \oplus s_j \gg 0$", fc="#FEF2F2", ec=C_RED, fw="bold", fs=8.8)
    draw_box(ax_top, 0.52, 0.64, 0.16, 0.25, "Clean Breeding\nFarm " + r"$k$" + " (PS/GP)\nPeak Risk " + r"$\Omega$" + " Spikes!", fc="#FFF7ED", ec="#C2410C", fw="bold", fs=8.8)
    draw_box(ax_top, 0.74, 0.64, 0.24, 0.25, "100% Herd Culling &\nCatastrophic Economic Loss\n(+ Illegal Dirty Return " + r"$z = 1$)", fc="#FEE2E2", ec="#991B1B", lw=2.0, fw="bold", fs=8.8, tc="#7F1D1D")
    draw_arrow(ax_top, (0.265, 0.765), (0.305, 0.765), C_SLATE)
    draw_arrow(ax_top, (0.465, 0.765), (0.515, 0.765), "#B91C1C", lw=2.2)
    draw_arrow(ax_top, (0.685, 0.765), (0.735, 0.765), "#991B1B", lw=2.2)
    ax_top.text(0.49, 0.935, "No C&D", fontsize=8.1, fontweight="bold", color="#B91C1C", ha="center", va="center")

    ax_top.text(0.01, 0.27, "B. Proposed\nFixed-Station\nBA-VRP Route", fontsize=9.2, fontweight="bold", color="#065F46", va="center")
    draw_box(ax_top, 0.14, 0.14, 0.12, 0.25, "Feed Mill\n(" + r"$\rho_0 = 0.15$," + "\nDirty Flag " + r"$z=0$)", fc="#EFF6FF", ec=C_BLUE, fw="bold", fs=8.8)
    draw_box(ax_top, 0.31, 0.14, 0.14, 0.25, "High-Risk ('Red')\nFarm " + r"$j$" + "\n(" + r"$z \leftarrow 1$" + " Set)", fc="#FEF2F2", ec=C_RED, fw="bold", fs=8.8)
    draw_box(ax_top, 0.50, 0.14, 0.17, 0.25, "Active Fixed C&D\nStation " + r"$w\ (\bar{y}_w=1)$" + "\n" + r"$\rho \leftarrow \delta_h \rho,\ z \leftarrow 0$", fc="#ECFDF5", ec=C_GREEN, lw=2.0, fw="bold", fs=8.8, tc="#065F46")
    draw_box(ax_top, 0.72, 0.14, 0.13, 0.25, "Clean Breeding\nFarm " + r"$k$" + "\n" + r"$R_{ik} \leq \varepsilon$" + " (Safe)", fc="#F0FDF4", ec=C_GREEN, fw="bold", fs=8.8)
    draw_box(ax_top, 0.89, 0.14, 0.09, 0.25, "Safe\nDepot\nReturn", fc="#EFF6FF", ec=C_BLUE, fw="bold", fs=8.8)
    draw_arrow(ax_top, (0.265, 0.265), (0.305, 0.265), C_SLATE)
    draw_arrow(ax_top, (0.455, 0.265), (0.495, 0.265), C_GREEN, lw=2.0)
    draw_arrow(ax_top, (0.675, 0.265), (0.715, 0.265), C_GREEN, lw=2.0)
    draw_arrow(ax_top, (0.855, 0.265), (0.885, 0.265), C_BLUE, lw=1.8)
    ax_top.text(0.585, 0.04, r"+ Detour km, + $c_{\mathrm{wash}} = 30$, + $t_{\mathrm{wash}} = 20$ min (Price of Biosecurity)", fontsize=8.6, fontweight="bold", color=C_BLUE, ha="center")

    ax_bl = fig.add_subplot(gs[1, 0])
    ax_bl.set_xlim(0, 1)
    ax_bl.set_ylim(0, 1)
    ax_bl.axis("off")
    ax_bl.set_title("Empirical Fact & Figure Grounding (Viet Nam 2025–2026)", pad=8, fontsize=11)
    cards = [
        (0.02, 0.67, 0.96, 0.26, "83% Recombinant Genotype I/II (FAO, 2026b)", "2025 gene sequencing found 83% of representative Vietnamese ASF\nsamples are recombinant genotype I/II, heightening field spread risk.", "#FEF2F2", "#DC2626"),
        (0.02, 0.35, 0.96, 0.26, "225 Outbreaks / 23 Provinces / ~12,900 Pigs Culled (VOV, 2026a)", "Recorded by late Feb. 2026; veterinary directives ordered checkpoint\nsanitation, quarantine, and truck disinfection (VOV, 2026b).", "#FFFBEB", "#D97706"),
        (0.02, 0.03, 0.96, 0.26, "Feed & Truck Vectors (Dee et al., 2020; Galvis et al., 2025)", "Feed ingredients support viral survival; unwashed multi-stop trucks act\nas mechanical bridges unless intermediate C&D resets contamination.", "#EFF6FF", C_BLUE),
    ]
    for x, y, w, h, hdr, body, fc, ec in cards:
        draw_box(ax_bl, x, y, w, h, "", fc=fc, ec=ec, lw=1.3)
        ax_bl.text(x + 0.025, y + h - 0.052, hdr, fontsize=8.6, fontweight="bold", color=C_DARK, va="top")
        ax_bl.text(x + 0.025, y + h - 0.115, body, fontsize=8.1, color=C_SLATE, va="top", linespacing=1.25)

    ax_br = fig.add_subplot(gs[1, 1])
    risk_pts = np.array([12, 18, 28, 42, 62, 85])
    cost_pts = np.array([138, 126, 114, 104, 96, 91])
    ax_br.plot(cost_pts, risk_pts, "-o", color=C_BLUE, lw=2.2, markersize=6, label="Exact Pareto Frontier (BA-VRP)")
    ax_br.fill_between(cost_pts, risk_pts, 98, color=C_SKY, alpha=0.14)
    ax_br.scatter([91], [85], color=C_RED, s=95, zorder=5, label="Min-Cost / Unwashed (M0)")
    ax_br.scatter([114], [28], color=C_GREEN, s=110, marker="*", zorder=6, label="Balanced Biosecure Knee (M2)")
    ax_br.annotate("Catastrophic\nExposure (M0)", xy=(91, 85), xytext=(101, 80), arrowprops=dict(arrowstyle="->", color=C_RED, lw=1.3), fontsize=8.5, fontweight="bold", color="#991B1B")
    ax_br.annotate(r"C&D Detour Knee" + "\n" + r"(Peak Risk $\leq \varepsilon$)", xy=(114, 28), xytext=(120, 44), arrowprops=dict(arrowstyle="->", color=C_GREEN, lw=1.3), fontsize=8.5, fontweight="bold", color="#065F46")
    ax_br.axhline(35, color=C_GREEN, ls="--", lw=1.2, alpha=0.8)
    ax_br.text(139, 37, r"Risk Cap $\varepsilon$", fontsize=8.3, color="#065F46", ha="right")
    ax_br.set_xlabel(r"Total Daily Logistics Cost $Z_{\mathrm{cost}}$ (Travel + C&D + Dispatch)", fontweight="bold")
    ax_br.set_ylabel(r"Peak Arc Biosecurity Risk $\Omega = \max_r \omega_r$", fontweight="bold")
    ax_br.set_title("Bi-Objective Trade-off Structure (Illustrative)", pad=8, fontsize=11)
    ax_br.set_xlim(86, 143)
    ax_br.set_ylim(5, 96)
    ax_br.grid(True, ls=":", alpha=0.5)
    ax_br.legend(loc="upper right", fontsize=8.2, frameon=True, facecolor="white")

    return save_fig(fig, CH1_FIG_DIR / "fig_1_2_asf_catastrophe_chain_and_conflict.png")


def plot_fig_1_3() -> Path:
    """Figure 1.3 (F03): Structural mismatch between Western silo VRPs and Viet Nam/SEA 3F-smallholder chains."""
    geo_rows = load_csv(SNAP_DIR / "table_geography_commodity.csv")
    regions = ["Asia-Pacific", "Multi-Region", "Europe", "North America", "Latin America & MENA"]
    mat = defaultdict(lambda: defaultdict(int))
    for r in geo_rows:
        mat[r["geographic_region"]][r["study_role"]] += int(r["n_studies"])

    fig = plt.figure(figsize=(15.0, 6.8))
    gs = fig.add_gridspec(1, 2, width_ratios=[1.58, 1.0], wspace=0.40)

    ax_l = fig.add_subplot(gs[0, 0])
    ax_l.set_xlim(0, 1)
    ax_l.set_ylim(0, 1)
    ax_l.axis("off")
    ax_l.set_title("(a) Western Silo Benchmarks vs. Viet Nam / SEA Hybrid 3F–Smallholder Reality", pad=10, fontsize=11.0)

    headers = [
        (0.005, 0.175, "Operational\nAxis"),
        (0.19, 0.265, "Western Silo Model\n(ES / NO / US)"),
        (0.465, 0.285, "Viet Nam / SEA Reality\n(3F + Smallholders)"),
        (0.76, 0.235, "BA-VRP Feature"),
    ]
    for x, w, txt in headers:
        draw_box(ax_l, x, 0.87, w, 0.10, txt, fc=C_DARK, ec=C_DARK, tc="white", fw="bold", fs=8.2, pad=0.004)

    rows_data = [
        ("Packaging &\nCompartments", "100% bulk pneumatic\nhoppers (>18–26 t)", "Bulk tankers (3F) + 25–50 kg\nbagged feed (smallholders)", "Multi-compartment\n(G4) + hetero fleet", "#F8FAFC"),
        ("Road Access &\nFleet Tiers", "Paved farm lanes;\nminor axle rules", "Narrow village alleys & weak\nbridges ban heavy trucks", r"$V_{\mathrm{small}}$ access (G7)" + "\n+ 3t/4t/6t classes", "#EFF6FF"),
        ("Breeding Pyramid\n& Ownership", "Integrated co-ops;\nuniform D1 tiers", "3F GGP/GP nuclei near\nunmonitored smallholders", "Zone caps (G6) &\nMin-Max risk " + r"$(\Omega)$", "#F8FAFC"),
        ("C&D Wash\nInfrastructure", "Dedicated wash bays;\nhigh compliance", "Scarce fixed C&D sites;\nimperfect wash " + r"$(\delta_h)$", r"Fixed C&D $(\bar{y}_w=1)$," + "\nws_cap, dirty flag " + r"$z$", "#ECFDF5"),
        ("Outbreak Data\nObservability", "Dense GPS logs &\nPCR records", "Delayed reporting, informal\ntraders, scarce priors", r"SVNS $\rightarrow$ TFN $\rightarrow$ right" + "\n" + r"$\alpha$-cut $U_\alpha\ (\alpha=0.80)$", "#FFFBEB"),
    ]
    y_pos = 0.70
    row_h = 0.145
    for axis_lbl, west, sea, feat, bg in rows_data:
        draw_box(ax_l, 0.005, y_pos, 0.175, row_h, axis_lbl, fc="#E2E8F0", ec="#94A3B8", fw="bold", fs=8.0, pad=0.004)
        draw_box(ax_l, 0.19, y_pos, 0.265, row_h, west, fc=bg, ec="#CBD5E1", fs=7.8, pad=0.004)
        draw_box(ax_l, 0.465, y_pos, 0.285, row_h, sea, fc="#FFF7ED" if bg == "#F8FAFC" else bg, ec="#FDBA74", fs=7.7, pad=0.004)
        draw_box(ax_l, 0.76, y_pos, 0.235, row_h, feat, fc="#ECFDF5", ec=C_GREEN, fw="bold", fs=7.8, tc="#065F46", pad=0.004)
        y_pos -= 0.165

    ax_r = fig.add_subplot(gs[0, 1])
    y = np.arange(len(regions))[::-1]
    left = np.zeros(len(regions))
    for role in ROLE_ORDER:
        vals = np.array([mat[reg][role] for reg in regions], dtype=float)
        ax_r.barh(y, vals, left=left, height=0.58, color=ROLE_COLORS[role], edgecolor="white", linewidth=0.7, label=ROLE_LABELS[role])
        for i, v in enumerate(vals):
            if v >= 3:
                ax_r.text(left[i] + v / 2, y[i], f"{int(v)}", ha="center", va="center", color="white", fontweight="bold", fontsize=8.8)
        left += vals

    totals = [sum(mat[reg].values()) for reg in regions]
    for i, tot in enumerate(totals):
        ax_r.text(tot + 0.6, y[i], f"n={tot}", va="center", ha="left", fontsize=9.2, fontweight="bold", color=C_DARK)

    ax_r.set_yticks(y)
    ax_r.set_yticklabels(["Asia-Pacific", "Multi-Region", "Europe", "North America", "LatAm & MENA"], fontweight="bold")
    ax_r.set_xlabel("Number of Studies (n = 87)", fontweight="bold")
    ax_r.set_xlim(0, 42)
    ax_r.grid(axis="x", ls=":", alpha=0.5)
    ax_r.set_title("(b) Geographic Distribution & SEA Biosecurity Void", pad=10, fontsize=11.2)
    ax_r.legend(loc="lower right", bbox_to_anchor=(1.0, 0.0), fontsize=7.8, frameon=True, facecolor="white", edgecolor="#CBD5E1")

    ax_r.annotate(
        "Asia-Pacific = 29 (33.3%)\nOnly 3 Core Feed VRP (TH/ID),\nALL 3 are D0/O0 (0 biosecurity!)\nvs. 12/18 Vet C&D in N. America",
        xy=(14, y[0]),
        xytext=(24.5, y[2] - 0.72),
        arrowprops=dict(arrowstyle="->", color="#B91C1C", lw=1.4),
        fontsize=8.3,
        fontweight="bold",
        color="#991B1B",
        bbox=dict(boxstyle="round,pad=0.4", facecolor="#FEF2F2", edgecolor="#DC2626"),
    )
    return save_fig(fig, CH1_FIG_DIR / "fig_1_3_vietnam_3f_smallholder_vs_western.png")


def plot_fig_2_1() -> Path:
    """Figure 2.1 (F08): PRISMA 2020 screening funnel and scoping bridge to ba-vrp."""
    ps = json.loads((SNAP_DIR / "prisma_summary.json").read_text(encoding="utf-8"))
    ds = ps["db_streams_raw"]
    ec = ps["exclusion_codes"]
    rc = ps["role_counts"]

    fig, ax = plt.subplots(figsize=(12.2, 7.6))
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")
    ax.set_title("PRISMA 2020 Systematic Identification & Bridge to Fixed-Station BA-VRP Literature Base", pad=12, fontsize=12.5, fontweight="bold")

    draw_box(
        ax,
        0.04,
        0.84,
        0.40,
        0.11,
        f"Database Searches (OpenAlex, 2005–2026)\nn = {ps['db_raw']} raw records\n(S1 Feed={ds['S1_Feed_VRP']}, S2 Live={ds['S2_Livestock_Routing']}, S3 Vet={ds['S3_Vet_Epi_CD']}, S4 Risk={ds['S4_CrossDomain_Risk']})",
        fc="#EFF6FF",
        ec=C_BLUE,
        fs=8.5,
        fw="bold",
    )
    draw_box(
        ax,
        0.50,
        0.84,
        0.44,
        0.11,
        f"External Anchors & Citation Snowballing\nn = {ps['seed_snowball_raw']} records\n({ps['seed_raw']} Seed BibTeX + {ps['snowball_raw']} Bidirectional Snowball)",
        fc="#EFF6FF",
        ec=C_BLUE,
        fs=8.5,
        fw="bold",
    )

    draw_box(
        ax,
        0.16,
        0.685,
        0.44,
        0.09,
        f"Deduplicated Screening Pool\nn = {ps['total_unique']} unique records ({ps['total_raw']} − {ps['duplicates_removed']} duplicates)",
        fc="#F8FAFC",
        ec=C_SLATE,
        fs=9.0,
        fw="bold",
    )
    draw_box(ax, 0.68, 0.69, 0.26, 0.08, f"Exact DOI / Title\nDuplicates Removed\nn = {ps['duplicates_removed']}", fc="#F1F5F9", ec=C_GRAY, fs=8.4)
    draw_arrow(ax, (0.24, 0.835), (0.33, 0.78), C_BLUE)
    draw_arrow(ax, (0.72, 0.835), (0.43, 0.78), C_BLUE)
    draw_arrow(ax, (0.605, 0.73), (0.675, 0.73), C_GRAY)

    draw_box(
        ax,
        0.14,
        0.52,
        0.46,
        0.10,
        f"PRISMA Full Eligibility & Wave-2 Enrichment\nn = {ps['included_total']} Included Studies\n(67 Verbatim API Abstracts + 3 Full-Text PDFs + 17 Verified)",
        fc="#ECFDF5",
        ec=C_GREEN,
        lw=1.8,
        fs=8.5,
        fw="bold",
        tc="#065F46",
    )
    draw_box(
        ax,
        0.66,
        0.505,
        0.30,
        0.14,
        f"Excluded Records (n = {ps['excluded_total']})\n• EC1 (Non-transport/nutrition): {ec['EC1']}\n• EC2 (No routing/contact graph): {ec['EC2']}\n• EC3 (Off-domain urban VRP): {ec['EC3']}\n• EC4 (Unverified / errata): {ec['EC4']}",
        fc="#FEF2F2",
        ec=C_RED,
        fs=8.1,
        ha="left",
    )
    draw_arrow(ax, (0.37, 0.68), (0.37, 0.625), C_SLATE)
    draw_arrow(ax, (0.605, 0.57), (0.655, 0.57), C_RED)

    roles_boxes = [
        (0.03, f"Core Feed VRP\nn = {rc['Core_Feed_VRP']} (14.9%)", C_BLUE, "#EFF6FF"),
        (0.22, f"Livestock / Milk\nn = {rc['Livestock_Collection_VRP']} (28.7%)", C_SKY, "#F0F9FF"),
        (0.41, f"Vet-Epi & C&D\nn = {rc['Vet_Epi_CD_Calib']} (20.7%)", C_GREEN, "#ECFDF5"),
        (0.60, f"Cross-Domain Risk\nn = {rc['CrossDomain_Risk_Benchmark']} (31.0%)", C_AMBER, "#FFFBEB"),
        (0.79, f"Prior Reviews\nn = {rc['Prior_Review']} (4.6%)", C_GRAY, "#F1F5F9"),
    ]
    for rx, rtxt, rec, rfc in roles_boxes:
        draw_box(ax, rx, 0.34, 0.175, 0.09, rtxt, fc=rfc, ec=rec, fs=8.4, fw="bold")
        draw_arrow(ax, (0.37, 0.515), (rx + 0.087, 0.435), C_SLATE, lw=1.2)

    bridge = patches.FancyBboxPatch((0.03, 0.04), 0.94, 0.255, boxstyle="round,pad=0.01,rounding_size=0.02", facecolor="#F8FAFC", edgecolor=C_BLUE, lw=1.8, ls="--", zorder=1)
    ax.add_patch(bridge)
    ax.text(0.50, 0.27, f"Mapping from Macro Scoping Review (n = {ps['included_total']}) to Fixed-Station BA-VRP Thesis Core", ha="center", va="center", fontsize=9.8, fontweight="bold", color=C_BLUE)

    draw_box(ax, 0.06, 0.07, 0.26, 0.155, "Thesis SSOT Bibliography\n40 Q1/Q2 Audited References\n(references.bib + 40-row matrix;\n65% published in 2021–2026;\nincludes foundational OR/SVNS/FAO)", fc="white", ec=C_BLUE, fs=8.3, fw="bold")
    draw_box(ax, 0.37, 0.07, 0.26, 0.155, "Table 2.1 Comparative Matrix\n14 Representative Studies\n(4 Streams: Feed, Vet C&D,\nInfectious Risk, Fuzzy/Neutrosophic;\nexcludes endogenous LRP)", fc="white", ec=C_GREEN, fs=8.3, fw="bold")
    draw_box(ax, 0.68, 0.07, 0.26, 0.155, "Table 2.2 Locked Key Papers\n3 Pure-VRP Benchmarks\n1. Sessomboon (2025) — Feed VRP\n2. Wang et al. (2023) — Max-Risk\n3. Ghosh & Roy (2023) — Neutros. VRP", fc="#ECFDF5", ec=C_GREEN, lw=2.0, fs=8.1, fw="bold", tc="#065F46")
    draw_arrow(ax, (0.325, 0.145), (0.365, 0.145), C_BLUE, lw=1.8)
    draw_arrow(ax, (0.635, 0.145), (0.675, 0.145), C_GREEN, lw=1.8)

    return save_fig(fig, CH2_FIG_DIR / "fig_2_1_prisma_2020_funnel.png")


def plot_fig_2_2() -> Path:
    """Figure 2.2 (F19): Visual numerical counterexamples for three formal modeling pitfalls repaired in BA-VRP."""
    fig, (ax1, ax2, ax3) = plt.subplots(1, 3, figsize=(14.0, 4.7), gridspec_kw={"wspace": 0.28})

    # Panel a: Pitfall 1 Sum vs Max Masking
    legs = np.arange(1, 5)
    w = 0.35
    route_a = [90, 1, 1, 1]
    route_b = [25, 25, 25, 25]
    ax1.bar(legs - w / 2, route_a, width=w, color=C_RED, edgecolor="white", label="Route A: Sum=93 (Wins Min-Sum!), Max=90")
    ax1.bar(legs + w / 2, route_b, width=w, color=C_GREEN, edgecolor="white", label="Route B: Sum=100, Max=25 (Safe Min-Max!)")
    for l, a, b in zip(legs, route_a, route_b):
        ax1.text(l - w / 2, a + 2, str(a), ha="center", va="bottom", fontsize=8.5, fontweight="bold", color="#991B1B")
        ax1.text(l + w / 2, b + 2, str(b), ha="center", va="bottom", fontsize=8.5, fontweight="bold", color="#065F46")
    ax1.set_xticks(legs)
    ax1.set_xticklabels([f"Arc {i}" for i in legs], fontweight="bold")
    ax1.set_ylabel(r"Arc Biosecurity Exposure $R_{ij}$", fontweight="bold")
    ax1.set_ylim(0, 114)
    ax1.grid(axis="y", ls=":", alpha=0.5)
    ax1.set_title("Pitfall 1: Additive Risk Masking", pad=10, fontsize=10.6)
    ax1.legend(loc="upper right", fontsize=7.6, frameon=True, facecolor="white")

    # Panel b: Pitfall 2 Green-Farm Washing Bug
    rho_in = np.linspace(0, 1, 200)
    s_clean = 0.10
    rho_conv = 0.5 * rho_in + 0.5 * s_clean
    rho_alg = s_clean + (1.0 - s_clean) * rho_in
    ax2.plot(rho_in, rho_in, color=C_SLATE, ls=":", lw=1.4, label=r"Identity $\rho_{\mathrm{out}} = \rho_{\mathrm{in}}$")
    ax2.plot(rho_in, rho_conv, color=C_RED, lw=2.2, label=r"Naive Convex Avg ($0.5\rho_{\mathrm{in}} + 0.5s$)")
    ax2.plot(rho_in, rho_alg, color=C_GREEN, lw=2.4, label=r"BA-VRP Algebraic Sum ($\rho_{\mathrm{in}} \oplus s$)")
    ax2.fill_between(rho_in, rho_conv, rho_in, where=(rho_conv < rho_in), color=C_RED, alpha=0.16, label="Illegal 'Free Washing' Region")
    ax2.annotate(
        r"$\rho_{\mathrm{in}}=0.80 \rightarrow \rho_{\mathrm{out}}=0.45$" + "\n(Washed via clean farm!)",
        xy=(0.80, 0.45),
        xytext=(0.28, 0.14),
        arrowprops=dict(arrowstyle="->", color=C_RED, lw=1.3),
        fontsize=7.9,
        fontweight="bold",
        color="#991B1B",
    )
    ax2.set_xlabel(r"Incoming Contamination $\rho_{\mathrm{in}}$ (Clean Farm $s=0.10$)", fontweight="bold")
    ax2.set_ylabel(r"Departing Contamination $\rho_{\mathrm{out}}$", fontweight="bold")
    ax2.set_xlim(0, 1)
    ax2.set_ylim(0, 1.05)
    ax2.grid(True, ls=":", alpha=0.5)
    ax2.set_title("Pitfall 2: Green-Farm Washing Bug", pad=10, fontsize=10.6)
    ax2.legend(loc="upper left", fontsize=7.4, frameon=True, facecolor="white")

    # Panel c: Pitfall 3 Right alpha-Cut Sign-Reversal on C&D effectiveness e_h = (0.60, 0.75, 0.85)
    alphas = np.linspace(0, 1, 100)
    eL, eM, eR = 0.60, 0.75, 0.85
    naive_res = 1.0 - (eR - alphas * (eR - eM))
    repaired_res = (1.0 - eL) - alphas * ((1.0 - eL) - (1.0 - eM))
    ax3.plot(alphas, naive_res, color=C_RED, lw=2.2, ls="--", label=r"Naive Bug: $1 - U_\alpha(\tilde{e}_h)$ [Optimistic!]")
    ax3.plot(alphas, repaired_res, color=C_GREEN, lw=2.4, label=r"BA-VRP Repair: $U_\alpha(\tilde{\delta}_h) = 1 - L_\alpha(\tilde{e}_h)$")
    ax3.fill_between(alphas, naive_res, repaired_res, color=C_AMBER, alpha=0.18, label="Underestimated Residual Zone")
    ax3.scatter([0.80, 0.80], [1 - (eR - 0.8 * (eR - eM)), (1.0 - eL) - 0.8 * ((1.0 - eL) - (1.0 - eM))], color=[C_RED, C_GREEN], s=65, zorder=5)
    ax3.axvline(0.80, color=C_SLATE, ls=":", lw=1.2)
    ax3.text(0.815, 0.36, r"$\alpha=0.80$", fontsize=8.3, fontweight="bold", color=C_SLATE)
    ax3.set_xlabel(r"Confidence Level $\alpha \in [0, 1]$", fontweight="bold")
    ax3.set_ylabel(r"Effective Residual Fraction $\delta_h$", fontweight="bold")
    ax3.set_xlim(0, 1)
    ax3.set_ylim(0.12, 0.42)
    ax3.grid(True, ls=":", alpha=0.5)
    ax3.set_title(r"Pitfall 3: $\alpha$-Cut Sign-Reversal on C&D", pad=10, fontsize=10.6)
    ax3.legend(loc="lower left", fontsize=7.4, frameon=True, facecolor="white")

    fig.suptitle("Formal Structural Formulation Pitfalls & Algebraic Repairs Grounding BA-VRP", fontsize=12.4, fontweight="bold", y=1.03)
    return save_fig(fig, CH2_FIG_DIR / "fig_2_2_formal_pitfalls_counterexamples.png")


def plot_fig_2_3() -> Path:
    """Figure 2.3 (F10): Feature coverage matrix across 13 Core Feed VRP studies (2017-2026) vs BA-VRP."""
    rows = load_csv(SNAP_DIR / "core_feed_vrp_deep_matrix.csv")
    rows.sort(key=lambda r: (int(r["year"]), r["citekey"]), reverse=True)

    # Reconciled with Table 2.1: MC / MP covers multi-compartment hoppers OR multi-product segregation (Sessomboon 2025, Buttayothee 2026)
    cols = [
        ("MD", lambda r: 1 if r["multi_depot"] == "yes" else 0),
        ("HF", lambda r: 1 if r["hetero_fleet"] == "yes" else 0),
        ("MC / MP", lambda r: 1 if (r["multi_compartment"] == "yes" or "MP" in r["routing_variant"]) else 0),
        (r"$V_{\mathrm{small}}$" + "\nAccess", lambda r: 1 if r["road_access_vsmall"].startswith("yes") else 0),
        ("Silo / 3PL\nCoupling", lambda r: 1 if r["silo_inventory_coupling"].startswith("yes") or r["backhauling_or_3pl"].startswith("yes") else 0),
        ("Static D1\nOrder", lambda r: 1 if r["static_biosecurity_order"].startswith("yes") else 0),
        ("C&D Wash\nStation", lambda r: 1 if r["cd_wash"] == "yes" else 0),
        (r"Memory $\rho$" + "\n(D3)", lambda r: 1 if r["axis1_dynamics"] == "D3" else 0),
        ("Min-Max\nRisk (O2)", lambda r: 1 if r["axis3_risk_obj"] == "O2" else 0),
        ("Fuzzy / SVNS\n(U2)", lambda r: 1 if r["axis4_uncertainty"].startswith("U2") else 0),
    ]

    study_labels = []
    for r in rows:
        first_auth = r["authors"].split(",")[0].split(";")[0].split()[-1]
        if first_auth == "Frutos":
            first_auth = "Guitián"
        study_labels.append(f"{first_auth} ({r['year']}) [{r['country_case'].split('/')[0].strip()}]")
    study_labels.append("This Study: BA-VRP (VN)")

    mat = np.zeros((len(rows) + 1, len(cols)), dtype=int)
    for i, r in enumerate(rows):
        for j, (_, fn) in enumerate(cols):
            mat[i, j] = fn(r)
    # BA-VRP: MD=1, HF=1, MC/MP=1, V_small=1, Silo/3PL=0, Static D1=0 (superseded by dynamic D3 rho!), C&D=1, D3=1, O2=1, U2=1
    mat[-1, :] = [1, 1, 1, 1, 0, 0, 1, 1, 1, 1]

    fig = plt.figure(figsize=(13.2, 8.0))
    gs = fig.add_gridspec(2, 1, height_ratios=[0.28, 1.0], hspace=0.08)
    ax_top = fig.add_subplot(gs[0])
    ax_mat = fig.add_subplot(gs[1])

    prior_counts = mat[:-1, :].sum(axis=0)
    cx = np.arange(len(cols))
    bcols = [C_BLUE if c > 0 else C_RED for c in prior_counts]
    bars = ax_top.bar(cx, prior_counts, width=0.58, color=bcols, edgecolor="white")
    for b, v in zip(bars, prior_counts):
        ax_top.text(b.get_x() + b.get_width() / 2, v + 0.35, f"{v}/13", ha="center", va="bottom", fontsize=8.8, fontweight="bold", color=C_DARK if v > 0 else "#991B1B")
    ax_top.set_xlim(-0.5, len(cols) - 0.5)
    ax_top.set_ylim(0, 12.5)
    ax_top.set_xticks([])
    ax_top.set_ylabel("Prior\nStudies", fontsize=9, fontweight="bold")
    ax_top.spines["bottom"].set_visible(False)
    ax_top.set_title("Feature Matrix of All 13 Core Animal & Fish Feed VRP Studies (2017–2026) vs. This Thesis (BA-VRP)", pad=12, fontsize=12.2)

    nrows = len(study_labels)
    for i in range(nrows):
        is_target = i == nrows - 1
        for j in range(len(cols)):
            val = mat[i, j]
            if is_target:
                fc = "#059669" if val == 1 else "#E2E8F0"
                sym = "✓" if val == 1 else "–"
                tc = "white" if val == 1 else "#64748B"
            else:
                fc = "#0284C7" if val == 1 else "#F1F5F9"
                sym = "✓" if val == 1 else "·"
                tc = "white" if val == 1 else "#94A3B8"
            rect = patches.Rectangle((j - 0.46, i - 0.42), 0.92, 0.84, facecolor=fc, edgecolor="white", lw=1.2)
            ax_mat.add_patch(rect)
            ax_mat.text(j, i, sym, ha="center", va="center", fontsize=11.5 if val == 1 else 12, fontweight="bold", color=tc)

    ax_mat.axhline(nrows - 1.5, color="#059669", lw=2.2)
    ax_mat.axvline(5.5, color="#B91C1C", lw=1.8, ls="--")
    ax_mat.text(7.5, -0.78, "0 / 13 Prior Feed VRP Studies Cover C&D, D3, O2, or U2!", ha="center", va="center", fontsize=8.6, fontweight="bold", color="#991B1B")

    ax_mat.set_xlim(-0.5, len(cols) - 0.5)
    ax_mat.set_ylim(nrows - 0.45, -1.05)
    ax_mat.set_xticks(cx)
    ax_mat.set_xticklabels([c[0] for c in cols], fontsize=8.8, fontweight="bold")
    ax_mat.set_yticks(np.arange(nrows))
    ax_mat.set_yticklabels(study_labels, fontsize=8.8, fontweight="bold")
    ax_mat.get_yticklabels()[-1].set_color("#065F46")
    for sp in ("top", "right", "left", "bottom"):
        ax_mat.spines[sp].set_visible(False)

    fig.text(
        0.5,
        0.01,
        "Note: MC / MP marks multi-compartment hoppers (4/13) or multi-product segregation (Sessomboon 2025; Buttayothee 2026); BA-VRP supersedes static D1 visit tiers via dynamic D3 carryover ρ.",
        ha="center",
        fontsize=8.2,
        color=C_SLATE,
    )
    return save_fig(fig, CH2_FIG_DIR / "fig_2_3_core_feed_vrp_feature_matrix.png")


def plot_fig_2_4() -> Path:
    """Figure 2.4 (F09): 4-Axis research gap heatmap tailored to Fixed-Station BA-VRP (83/83 exact sums)."""
    primary = load_csv(SNAP_DIR / "wave2_primary_coded_83.csv")
    assert len(primary) == 83, f"Expected 83 primary studies, got {len(primary)}"

    d_order = ["D0", "D1", "D2", "D3", "D4"]
    n_order = ["N1", "N2", "N3", "N4", "N5"]
    # Map both 'N/A' and 'unspecified_in_abstract' into the 4th column so ALL 83 studies are accounted for!
    s_order = ["exact", "both", "approx", "empirical_unspec"]
    u_order = ["U0", "U1", "U2a", "U2b", "U2c"]
    o_order = ["O0", "O1", "O2", "O3", "O4"]

    def solver_bucket(r: dict[str, str]) -> str:
        val = r["exact_or_approx"]
        if val in ("exact", "both", "approx"):
            return val
        return "empirical_unspec"

    def build_grid(col_order: list[str], getter) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        tot = np.zeros((5, len(col_order)), dtype=int)
        orc = np.zeros((5, len(col_order)), dtype=int)
        vet = np.zeros((5, len(col_order)), dtype=int)
        for r in primary:
            di = d_order.index(r["axis1_dynamics"])
            cval = getter(r)
            assert cval in col_order, f"Unexpected category {cval!r} for {r['citekey']}"
            ci = col_order.index(cval)
            tot[di, ci] += 1
            if r["study_role"] == "Vet_Epi_CD_Calib":
                vet[di, ci] += 1
            else:
                orc[di, ci] += 1
        assert tot.sum() == 83, f"Panel total must equal 83, got {tot.sum()}"
        return tot, orc, vet

    g_n = build_grid(n_order, lambda r: r["axis2_architecture"])
    g_s = build_grid(s_order, solver_bucket)
    g_u = build_grid(u_order, get_u2_sub)
    g_o = build_grid(o_order, lambda r: r["axis3_risk_obj"])

    cmap = LinearSegmentedColormap.from_list("bavrp_blue", ["#F8FAFC", "#BAE6FD", "#38BDF8", "#0284C7", "#0C4A6E"])
    fig, axes = plt.subplots(2, 2, figsize=(13.6, 9.6), gridspec_kw={"hspace": 0.36, "wspace": 0.22})
    d_labels = ["D0: None\n(Cost/Green)", "D1: Static\nVisit-Order", "D2: Memoryless\nArc Risk", "D3: Carryover ρ\n+ Imperfect C&D", "D4: Multi-Farm\nABM / SIR"]

    panels = [
        (axes[0, 0], g_n, ["N1\n1-Depot", "N2\nMulti-Dep", "N3\nFixed C&D", "N4*\nEndog. LRP", "N5*\n2-Echelon"], "(a) Axis 1 × Axis 2: Network & Fixed-Station Scope", True),
        (axes[0, 1], g_s, ["Exact\n(MILP/B&P)", "Exact +\nApprox", "Approx /\nABM-Sim", "Empirical /\nUnspec."], "(b) Axis 1 × Algorithmic Paradigm", False),
        (axes[1, 0], g_u, ["U0\nDeterm.", "U1\nStoch.", "U2a\nAvg-Pre", "U2b\nα-Cut+Audit", "U2c\nIn-Solver"], "(c) Axis 1 × Axis 4: Uncertainty Sub-Regime", False),
        (axes[1, 1], g_o, ["O0\nCost Only", "O1\nAdditive", "O2\nMin-Max", "O3\nCVaR", "O4\nJoint Surv."], "(d) Axis 1 × Axis 3: Risk Functional", False),
    ]

    for ax, (tot, orc, vet), xlabels, title, show_lrp_mask in panels:
        ax.imshow(np.sqrt(tot), cmap=cmap, vmin=0, vmax=math.sqrt(41), aspect="auto")
        ncols = len(xlabels)
        for i in range(5):
            for j in range(ncols):
                v = tot[i, j]
                tc = "white" if v >= 15 else C_DARK
                if v == 0:
                    ax.text(j, i, "0", ha="center", va="center", color="#94A3B8", fontsize=9.5)
                else:
                    ax.text(j, i - 0.10, f"{v}", ha="center", va="center", color=tc, fontsize=10.5, fontweight="bold")
                    ax.text(j, i + 0.22, f"({orc[i, j]} OR / {vet[i, j]} Vet)", ha="center", va="center", color=tc, fontsize=7.5)
        ax.axhline(2.5, color=C_DARK, lw=2.0)
        ax.set_xticks(np.arange(ncols))
        ax.set_xticklabels(xlabels, fontsize=8.6, fontweight="bold")
        ax.set_yticks(np.arange(5))
        ax.set_yticklabels(d_labels if ax in (axes[0, 0], axes[1, 0]) else [""] * 5, fontsize=8.6, fontweight="bold")
        ax.set_title(title, pad=10, fontsize=10.8)

        if show_lrp_mask:
            rect_lrp = patches.Rectangle((2.5, -0.5), 2.0, 5.0, facecolor="#94A3B8", alpha=0.22, hatch="//", edgecolor="#64748B", lw=1.2, zorder=4)
            ax.add_patch(rect_lrp)
            ax.text(
                3.5,
                3.85,
                "Excluded Scope\n(Paper 2: BA-LRP)",
                ha="center",
                va="center",
                fontsize=8.0,
                fontweight="bold",
                color="#334155",
                bbox=dict(boxstyle="round,pad=0.25", facecolor="white", edgecolor="#64748B", alpha=0.92),
                zorder=6,
            )

    targets = [
        (axes[0, 0], 2, 3),
        (axes[0, 1], 0, 3),
        (axes[1, 0], 3, 3),
        (axes[1, 1], 2, 3),
    ]
    for ax, cj, ri in targets:
        box = patches.Rectangle((cj - 0.48, ri - 0.48), 0.96, 0.96, fill=False, edgecolor="#059669", lw=2.6, ls="-", zorder=7)
        ax.add_patch(box)
        ax.text(cj, ri - 0.36, "★", ha="center", va="center", fontsize=11, color="#059669", zorder=8)

    # Key paper badges placed cleanly at top of their own cells (never colliding with row D3 stars!)
    axes[0, 0].text(1, 0 - 0.37, "Sessomboon '25", ha="center", va="center", fontsize=6.1, fontweight="bold", color=C_PURPLE, bbox=dict(boxstyle="round,pad=0.11", fc="white", ec=C_PURPLE, lw=0.8), zorder=9)
    axes[0, 0].text(2, 2 - 0.37, "Wang '23", ha="center", va="center", fontsize=6.9, fontweight="bold", color="#B45309", bbox=dict(boxstyle="round,pad=0.12", fc="white", ec=C_AMBER, lw=0.8), zorder=9)
    axes[1, 0].text(2, 0 - 0.37, "Ghosh '23", ha="center", va="center", fontsize=6.9, fontweight="bold", color=C_BLUE, bbox=dict(boxstyle="round,pad=0.12", fc="white", ec=C_BLUE, lw=0.8), zorder=9)

    cbar = fig.colorbar(axes[0, 1].images[0], ax=axes.ravel().tolist(), shrink=0.58, pad=0.025)
    cbar_ticks = [0, 1, 4, 9, 16, 25, 36]
    cbar.set_ticks([math.sqrt(t) for t in cbar_ticks])
    cbar.set_ticklabels([str(t) for t in cbar_ticks])
    cbar.set_label("Number of Primary Studies (sqrt color scale)", fontweight="bold")
    fig.suptitle("Four-Axis Literature Gap Heatmap Positioned for Fixed-Station BA-VRP (n = 83 Primary Studies)", fontsize=13.2, fontweight="bold", y=0.98)
    fig.text(
        0.5,
        0.01,
        "★ Emerald frames mark exact BA-VRP target voids: (a) D3×N3 = 0 OR; (b) D3×Exact = 0; (c) D3×U2b = 0; (d) D3×O2 = 0. All four panels sum to n = 83; hatched N4–N5 lie outside thesis scope (Companion Paper 2).",
        ha="center",
        fontsize=8.3,
        color=C_SLATE,
    )
    return save_fig(fig, CH2_FIG_DIR / "fig_2_4_four_axis_gap_heatmap_bavrp.png")


def plot_fig_2_5() -> Path:
    """Figure 2.5 (Ch.2): Objective capability matrix comparing the 3 locked VRP key papers (Table 2.2) vs. BA-VRP."""
    rows = [
        ("Sessomboon et al. (2025)\n[JIPE — Feed VRP MILP]", "Pillar 1:\nFeed MILP", "#7C3AED"),
        ("Wang et al. (2023)\n[ESWA — Med. Waste VRP]", "Pillar 2:\nMin-Max", "#B45309"),
        ("Ghosh & Roy (2023)\n[Appl. Soft Comput. — Waste]", "Pillar 3:\nFuzzy U2", "#0369A1"),
        ("This Thesis: BA-VRP (VN)\n[Fixed-Station Biosecure VRP]", "Unified +\n5 New Cores", "#065F46"),
    ]

    cols = [
        "Feed Fleet\n(MD / HF / MP)",
        "Backhaul &\n3PL Outsource",
        "Shared Fixed\nService Sites",
        "Bi-Obj Min-Max\nRisk ($\\Omega$)",
        "Fuzzy / Neutr.\nInput (U2)",
        "Memory $\\rho$ &\nImperf. C&D",
        "Dirty Flag $z$\n& Multi-Trip",
        "Zero-MILP\n(A2-Profile)",
        "Right $\\alpha$-Cut /\nIn-Solver+MC",
        "Lean 4 (27)\n& 3-L Oracle",
    ]

    # Objective binary encoding directly from Table 2.2: 1 = Present (✓), 0 = Absent (·)
    mat = np.array(
        [
            [1, 1, 0, 0, 0, 0, 0, 0, 0, 0],  # Sessomboon et al. (2025)
            [0, 0, 1, 1, 0, 0, 0, 0, 0, 0],  # Wang et al. (2023)
            [0, 0, 1, 0, 1, 0, 0, 0, 0, 0],  # Ghosh & Roy (2023)
            [1, 1, 1, 1, 1, 1, 1, 1, 1, 1],  # This Thesis: Fixed-Station BA-VRP
        ],
        dtype=int,
    )

    prior_counts = (mat[:-1, :] == 1).sum(axis=0)
    assert list(prior_counts[:5]) == [1, 1, 2, 1, 1] and list(prior_counts[5:]) == [0, 0, 0, 0, 0]
    cx = np.arange(len(cols))
    nrows = len(rows)

    fig = plt.figure(figsize=(15.0, 6.4))
    gs = fig.add_gridspec(2, 1, height_ratios=[0.36, 1.0], hspace=0.10)
    ax_top = fig.add_subplot(gs[0])
    ax_mat = fig.add_subplot(gs[1])

    # Top bar chart matching Figure 2.3 style
    bcols = [C_BLUE if c > 0 else "#B91C1C" for c in prior_counts]
    bars = ax_top.bar(cx, prior_counts, width=0.50, color=bcols, edgecolor="white", zorder=3)
    for b, v in zip(bars, prior_counts):
        ax_top.text(
            b.get_x() + b.get_width() / 2,
            v + 0.14,
            f"{v}/3",
            ha="center",
            va="bottom",
            fontsize=9.3,
            fontweight="bold",
            color=C_DARK if v > 0 else "#B91C1C",
        )
    ax_top.set_xlim(-1.45, len(cols) - 0.45)
    ax_top.set_ylim(0, 3.65)
    ax_top.set_yticks([0, 1, 2, 3])
    ax_top.set_xticks([])
    ax_top.set_ylabel("Key Papers\n(out of 3)", fontsize=9.2, fontweight="bold", color=C_DARK)
    ax_top.spines["bottom"].set_visible(False)
    ax_top.grid(axis="y", ls=":", alpha=0.45, zorder=0)
    ax_top.axvline(4.5, color="#B91C1C", lw=1.8, ls="--", zorder=4)
    ax_top.text(
        1.90,
        3.18,
        "Structural Pillars (Each Paper Anchors One Primary Pillar)",
        ha="center",
        va="center",
        fontsize=8.3,
        fontweight="bold",
        color=C_BLUE,
        bbox=dict(boxstyle="round,pad=0.26", fc="#EFF6FF", ec="#BFDBFE", lw=0.9),
    )
    ax_top.text(
        7.05,
        3.18,
        "0 / 3 Selected Key Papers Cover the Combined BA-VRP Core",
        ha="center",
        va="center",
        fontsize=8.3,
        fontweight="bold",
        color="#B91C1C",
        bbox=dict(boxstyle="round,pad=0.26", fc="#FEF2F2", ec="#FECACA", lw=0.9),
    )
    ax_top.set_title(
        "Structural Capability Matrix: Three Selected VRP Key Papers (Table 2.2) vs. This Thesis (BA-VRP)",
        pad=14,
        fontsize=12.6,
        fontweight="bold",
        color=C_DARK,
    )

    # Bottom tile matrix
    for i, (label, pillar_tag, pcol) in enumerate(rows):
        is_target = i == nrows - 1
        pill = patches.FancyBboxPatch(
            (-1.38, i - 0.34),
            0.84,
            0.68,
            boxstyle="round,pad=0.02,rounding_size=0.06",
            facecolor="#ECFDF5" if is_target else "#F8FAFC",
            edgecolor="#059669" if is_target else "#CBD5E1",
            lw=1.1 if is_target else 0.9,
        )
        ax_mat.add_patch(pill)
        ax_mat.text(
            -0.96,
            i,
            pillar_tag,
            ha="center",
            va="center",
            fontsize=7.9,
            fontweight="bold",
            color=pcol,
            linespacing=1.15,
        )
        for j in range(len(cols)):
            val = mat[i, j]
            if is_target:
                fc, tc, sym = ("#059669", "white", "✓") if val == 1 else ("#E2E8F0", "#64748B", "–")
            else:
                fc, tc, sym = ("#0284C7", "white", "✓") if val == 1 else ("#F1F5F9", C_GRAY, "·")
            rect = patches.Rectangle((j - 0.45, i - 0.37), 0.90, 0.74, facecolor=fc, edgecolor="white", lw=1.3)
            ax_mat.add_patch(rect)
            ax_mat.text(j, i, sym, ha="center", va="center", fontsize=12.5 if val == 1 else 13.0, fontweight="bold", color=tc)

    ax_mat.axhline(nrows - 1.5, color="#059669", lw=2.3, zorder=5)
    ax_mat.axvline(4.5, color="#B91C1C", lw=1.8, ls="--", zorder=5)
    ax_mat.text(
        7.08,
        -0.66,
        "0 / 3 Selected Key Papers — Path-Dependent Memory, Zero-MILP & Lean 4 Core",
        ha="center",
        va="center",
        fontsize=8.0,
        fontweight="bold",
        color="#B91C1C",
    )
    ax_mat.set_xlim(-1.45, len(cols) - 0.45)
    ax_mat.set_ylim(nrows - 0.42, -0.92)
    ax_mat.set_xticks(cx)
    ax_mat.set_xticklabels(cols, fontsize=8.3, fontweight="bold", color=C_DARK)
    ax_mat.set_yticks(np.arange(nrows))
    ax_mat.set_yticklabels([r[0] for r in rows], fontsize=8.8, fontweight="bold", color=C_DARK)
    ax_mat.get_yticklabels()[-1].set_color("#065F46")
    ax_mat.tick_params(axis="y", length=0, pad=6)
    for sp in ("top", "right", "left", "bottom"):
        ax_mat.spines[sp].set_visible(False)

    fig.text(
        0.52,
        -0.015,
        "Note: Structural comparison restricted to the 3 selected key papers in Table 2.2 (empirical solver benchmarking on shared BA-VRP instances appears in Ch. 5).\n"
        "Sessomboon et al. (2025): single-objective feed MILP + EAGWO; Wang et al. (2023): exact A0/A1 MIPs + A3/A4/A5; Ghosh & Roy (2023): average-ranking TNHFN (U2a) without disease risk.",
        ha="center",
        va="top",
        fontsize=8.1,
        linespacing=1.3,
        color=C_SLATE,
    )
    return save_fig(fig, CH2_FIG_DIR / "fig_2_5_key_papers_feature_matrix.png")


PLOTTERS = {
    "1.1": plot_fig_1_1,
    "1.2": plot_fig_1_2,
    "1.3": plot_fig_1_3,
    "2.1": plot_fig_2_1,
    "2.2": plot_fig_2_2,
    "2.3": plot_fig_2_3,
    "2.4": plot_fig_2_4,
    "2.5": plot_fig_2_5,
}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--only", default="", help="Comma-separated figure numbers e.g. 1.2,2.3,2.4")
    args = parser.parse_args()
    set_pub_style()
    keys = [k.strip() for k in args.only.split(",") if k.strip()] if args.only else sorted(PLOTTERS.keys())
    for k in keys:
        if k not in PLOTTERS:
            raise ValueError(f"Unknown figure key: {k}. Expected one of {sorted(PLOTTERS.keys())}")
        out = PLOTTERS[k]()
        print(f"Generated Figure {k}: {out.relative_to(THESIS_DIR)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
