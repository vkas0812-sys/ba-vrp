#!/usr/bin/env python3
"""Generate crisp 300-DPI CAIE Graphical Abstract PNG."""

from pathlib import Path
import matplotlib.pyplot as plt
import matplotlib.patches as patches


def main() -> None:
    fig, ax = plt.subplots(figsize=(12.2, 5.0), dpi=300)
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 48)
    ax.axis("off")

    header = patches.FancyBboxPatch(
        (1.2, 40.5), 97.6, 6.2,
        boxstyle="round,pad=0.3,rounding_size=0.9",
        facecolor="#1B365D", edgecolor="none",
    )
    ax.add_patch(header)
    ax.text(
        50, 44.3,
        "Fixed-Station Biosecurity-Aware Livestock Feed Routing (BA-VRP)",
        ha="center", va="center", color="white", fontsize=13.0, fontweight="bold",
    )
    ax.text(
        50, 41.8,
        "From Epistemic Neutrosophic Risk & Nine Industrial Constraints (G1-G9) to Lean-4 Verified Exact & Enterprise Solvers",
        ha="center", va="center", color="#DCE6F2", fontsize=8.8,
    )

    boxes = [
        (
            1.6, "#EDF2F7", "#2B6CB0",
            "1. Epistemic Risk & Network",
            [
                "• SVNS (T,I,F) -> TFN (L,M,R)",
                "• Right α-cut (α=0.80) / Cr≥0.90",
                "• Exogenous C&D bays (ȳ_w fixed)",
                "• Path memory ρ∈[0,1] + dirty flag z",
                "• 9 Constraints (G1-G9): multi-comp.,",
                "  V_small bans, GIS zones, 30m reload",
            ],
        ),
        (
            26.7, "#E6FFFA", "#2C7A7B",
            "2. Set-Partitioning Reform.",
            [
                "• Arc-flow Big-M: 173,912 rows (n=12)",
                "  with 52%-87% LP relaxation gaps",
                "• Collapse G2-G8 into exact ESPPRC",
                "  route pricing -> 17-24 master rows",
                "• Zero unwashed red->mill returns",
                "• Independently verified G1-G9",
            ],
        ),
        (
            51.8, "#FFFBEB", "#B7791F",
            "3. Lean-4 3-Tier Solver Spine",
            [
                "• Tier 1 (n≤16, QOBLIB): Zero-MILP",
                "  A2-Profile (SplitMix64 + Δ-Slack)",
                "• Tier 1+ (n=20..25): A2-Pricing +",
                "  Baldacci RC-Fixed Gurobi SP-MILP",
                "• Tier 2 (n=35..100): 64/128-bit Beam",
                "• Tier 3+ (n≤600): HGS + StrictDom",
            ],
        ),
        (
            76.9, "#F0FFF4", "#276749",
            "4. Verified Industrial Impact",
            [
                "• 27 Core Lean 4 Theorems (0 sorry)",
                "• 55/55 QOBLIB in 30.2 ms (60.3× join)",
                "• 12/12 Exact n=20..24 (0 TO, 942× RC)",
                "• n=400-600 StrictDom: -6.11% cost",
                "  with zero risk rise (max ΔΩ=0)",
                "• 50k MC: 52.6% -> 14.4% ceiling breach",
            ],
        ),
    ]

    for x, bg, border, title, bullets in boxes:
        card = patches.FancyBboxPatch(
            (x, 6.2), 21.5, 31.8,
            boxstyle="round,pad=0.3,rounding_size=1.0",
            facecolor=bg, edgecolor=border, linewidth=1.6,
        )
        ax.add_patch(card)
        tbar = patches.FancyBboxPatch(
            (x, 33.2), 21.5, 4.8,
            boxstyle="round,pad=0.22,rounding_size=0.8",
            facecolor=border, edgecolor="none",
        )
        ax.add_patch(tbar)
        ax.text(x + 10.75, 35.6, title, ha="center", va="center", color="white", fontsize=8.8, fontweight="bold")
        y_curr = 30.2
        for line in bullets:
            ax.text(x + 0.65, y_curr, line, ha="left", va="top", color="#1A202C", fontsize=7.0, linespacing=1.2)
            y_curr -= 4.15

    for ax_x in (23.7, 48.8, 73.9):
        ax.annotate(
            "", xy=(ax_x + 2.4, 22.0), xytext=(ax_x - 0.1, 22.0),
            arrowprops=dict(arrowstyle="-|>", color="#2D3748", lw=2.0, mutation_scale=14),
        )

    ax.text(
        50, 2.2,
        "Scope: Fixed-Station BA-VRP (daily dispatch)  |  Independent Zero-Solver Validators (100% PASS)  |  Price of Biosecurity: +23.7%..+39.3% vs. -50%..-87% Peak ASF Risk",
        ha="center", va="center", color="#2D3748", fontsize=8.0, fontweight="bold",
        bbox=dict(boxstyle="round,pad=0.35", facecolor="#E2E8F0", edgecolor="#A0AEC0", lw=0.8),
    )

    out = Path(__file__).resolve().parent / "graphical_abstract_caie.png"
    plt.tight_layout(pad=0.2)
    plt.savefig(out, dpi=300)
    print(f"Saved {out}")


if __name__ == "__main__":
    main()
