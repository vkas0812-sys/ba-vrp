#!/usr/bin/env python3
"""Generate publication-grade monochrome serif algorithmic flowchart (Figure 3.2).

Modeled strictly on Wang et al. (2023, ESWA, Fig. 8) comparing all four algorithm families
in vkas0812-sys/ba-vrp:
  (a) Standard epsilon-constraint method (A0 — classical 2-stage baseline)
  (b) Weighted epsilon-constraint method (A1 — Wang et al., 2023 primary baseline)
  (c) Proposed Tier 1 Exact Engine: Zero-MILP A2-Profile & A2-Fuzzy-InSolver (n <= 20)
  (d) Proposed Tier 2-3 Scalable Engines: A2-Beam-VRP/FullSpec (n=35..100) & Evo-HGS-LNS-9C (n=100..400)

Zero baked-in 'Figure 3.2.' caption (IEM-IU compliant: caption placed below image in manuscript).
"""
from pathlib import Path
import subprocess

THESIS_DIR = Path(__file__).resolve().parents[1]
FIG_DIR = THESIS_DIR / "chapters" / "03_methodology" / "figures"
SVG_PATH = FIG_DIR / "fig_3_2_algorithm_flowcharts.svg"
PNG_PATH = FIG_DIR / "fig_3_2_algorithm_flowcharts.png"

W, H = 1520, 1755
FONT = "Times New Roman, Georgia, Times, serif"


def rect_box(cx, y, w, h, lines, fs=16.0, lh=22, fill="#FFFFFF", sw=1.5, dash=None):
    x = cx - w / 2
    da = f' stroke-dasharray="{dash}"' if dash else ""
    parts = [f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{fill}" stroke="#000000" stroke-width="{sw}"{da}/>']
    total_h = (len(lines) - 1) * lh
    start_y = y + h / 2 - total_h / 2 + fs * 0.34
    for i, line in enumerate(lines):
        parts.append(
            f'<text x="{cx}" y="{start_y + i * lh}" text-anchor="middle" xml:space="preserve" '
            f'font-family="{FONT}" font-size="{fs}" fill="#000000">{line}</text>'
        )
    return "\n".join(parts)


def diamond_box(cx, cy, hw, hh, lines, fs=15.0, lh=19, fill="#FFFFFF", sw=1.5):
    pts = f"{cx},{cy-hh} {cx+hw},{cy} {cx},{cy+hh} {cx-hw},{cy}"
    parts = [f'<polygon points="{pts}" fill="{fill}" stroke="#000000" stroke-width="{sw}"/>']
    total_h = (len(lines) - 1) * lh
    start_y = cy - total_h / 2 + fs * 0.34
    for i, line in enumerate(lines):
        parts.append(
            f'<text x="{cx}" y="{start_y + i * lh}" text-anchor="middle" xml:space="preserve" '
            f'font-family="{FONT}" font-size="{fs}" fill="#000000">{line}</text>'
        )
    return "\n".join(parts)


def arrow(x1, y1, x2, y2, sw=1.5):
    return f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="#000000" stroke-width="{sw}" marker-end="url(#arr)"/>'


def path_arrow(d, sw=1.5, dash=None):
    da = f' stroke-dasharray="{dash}"' if dash else ""
    return f'<path d="{d}" fill="none" stroke="#000000" stroke-width="{sw}"{da} marker-end="url(#arr)"/>'


def txt(x, y, s, anchor="middle", fs=16, weight="400", style="normal"):
    return (
        f'<text x="{x}" y="{y}" text-anchor="{anchor}" xml:space="preserve" font-family="{FONT}" '
        f'font-size="{fs}" font-weight="{weight}" font-style="{style}" fill="#000000">{s}</text>'
    )


def sym(s):
    return f'<tspan font-style="italic">{s}</tspan>'


def main() -> None:
    el = [f'<rect x="0" y="0" width="{W}" height="{H}" fill="#FFFFFF"/>']

    # Row headers & divider
    el.append(f'<line x1="40" y1="905" x2="{W-40}" y2="905" stroke="#888888" stroke-width="1.2" stroke-dasharray="8,5"/>')
    el.append(txt(56, 36, "ROW 1 — BENCHMARK BASELINES (Wang et al., 2023, ESWA)", anchor="start", fs=14, weight="700"))
    el.append(txt(56, 938, "ROW 2 — PROPOSED FIXED-STATION BA-VRP MULTI-SCALE SOLVERS (vkas0812-sys/ba-vrp)", anchor="start", fs=14, weight="700"))

    # ==========================================================================
    # PANEL (a): Standard epsilon-constraint method (A0) — Top Left (cx = 395)
    # ==========================================================================
    cxA = 395
    bwA = 460
    el.append(rect_box(cxA, 58, bwA, 64, [
        f"Transform bi-objective {sym('P')}<tspan dy='4' font-size='75%'>0</tspan><tspan dy='-4'> into two-stage</tspan>",
        f"MILP subproblems {sym('P')}<tspan dy='4' font-size='75%'>1</tspan><tspan dy='-4'> (min cost) and </tspan>{sym('P')}<tspan dy='4' font-size='75%'>2</tspan><tspan dy='-4'> (min risk).</tspan>",
    ]))
    el.append(arrow(cxA, 122, cxA, 150))

    el.append(rect_box(cxA, 150, bwA, 64, [
        f"Solve anchor MILPs {sym('P')}<tspan dy='4' font-size='75%'>4</tspan><tspan dy='-4'>, </tspan>{sym('P')}<tspan dy='4' font-size='75%'>5</tspan><tspan dy='-4'> to obtain Ideal</tspan>",
        f"({sym('f')}<tspan dy='4' font-size='75%'>1</tspan><tspan dy='-9' font-size='75%'>I</tspan><tspan dy='5'>, </tspan>{sym('f')}<tspan dy='4' font-size='75%'>2</tspan><tspan dy='-9' font-size='75%'>I</tspan><tspan dy='5'>) and Nadir (</tspan>{sym('f')}<tspan dy='4' font-size='75%'>1</tspan><tspan dy='-9' font-size='75%'>N</tspan><tspan dy='5'>, </tspan>{sym('f')}<tspan dy='4' font-size='75%'>2</tspan><tspan dy='-9' font-size='75%'>N</tspan><tspan dy='5'>) points (or fixed grid).</tspan>",
    ]))
    el.append(arrow(cxA, 214, cxA, 242))

    el.append(rect_box(cxA, 242, bwA, 54, [
        f"Set {sym('Y')}<tspan dy='4' font-size='75%'>0</tspan><tspan dy='-4'> = {{(</tspan>{sym('f')}<tspan dy='4' font-size='75%'>1</tspan><tspan dy='-9' font-size='75%'>N</tspan><tspan dy='5'>, </tspan>{sym('f')}<tspan dy='4' font-size='75%'>2</tspan><tspan dy='-9' font-size='75%'>I</tspan><tspan dy='5'>)}} and </tspan>{sym('ε')} = {sym('f')}<tspan dy='4' font-size='75%'>1</tspan><tspan dy='-9' font-size='75%'>N</tspan><tspan dy='5'> − </tspan>{sym('δ')}.",
    ]))
    el.append(arrow(cxA, 296, cxA, 324))

    el.append(rect_box(cxA, 324, bwA, 56, [
        f"Solve MILP {sym('P')}<tspan dy='4' font-size='75%'>1</tspan><tspan dy='-4'> (min </tspan>{sym('Z')}<tspan dy='4' font-size='75%'>cost</tspan><tspan dy='-4'> s.t. Ω ≤ </tspan>{sym('ε')}) → {sym('x')}<tspan dy='4' font-size='75%'>1</tspan><tspan dy='-8' font-size='75%'>*</tspan><tspan dy='4'>.</tspan>",
    ]))
    el.append(arrow(cxA, 380, cxA, 408))

    el.append(rect_box(cxA, 408, bwA, 56, [
        f"Solve MILP {sym('P')}<tspan dy='4' font-size='75%'>2</tspan><tspan dy='-4'> (min Ω s.t. </tspan>{sym('Z')}<tspan dy='4' font-size='75%'>cost</tspan><tspan dy='-4'> = </tspan>{sym('Z')}({sym('x')}<tspan dy='4' font-size='75%'>1</tspan><tspan dy='-8' font-size='75%'>*</tspan><tspan dy='4'>)) → </tspan>{sym('x')}<tspan dy='4' font-size='75%'>2</tspan><tspan dy='-8' font-size='75%'>*</tspan><tspan dy='4'>.</tspan>",
    ]))
    el.append(arrow(cxA, 464, cxA, 492))

    el.append(rect_box(cxA, 492, bwA, 54, [
        f"Merge (Ω({sym('x')}<tspan dy='4' font-size='75%'>2</tspan><tspan dy='-8' font-size='75%'>*</tspan><tspan dy='4'>), </tspan>{sym('Z')}({sym('x')}<tspan dy='4' font-size='75%'>2</tspan><tspan dy='-8' font-size='75%'>*</tspan><tspan dy='4'>)) into </tspan>{sym('Y')}<tspan dy='4' font-size='75%'>0</tspan><tspan dy='-4'>; set </tspan>{sym('ε')} = Ω({sym('x')}<tspan dy='4' font-size='75%'>2</tspan><tspan dy='-8' font-size='75%'>*</tspan><tspan dy='4'>) − </tspan>{sym('δ')}.",
    ]))
    el.append(arrow(cxA, 546, cxA, 580))

    el.append(diamond_box(cxA, 626, 225, 46, [
        f"If {sym('ε')} ≥ {sym('f')}<tspan dy='4' font-size='75%'>1</tspan><tspan dy='-9' font-size='75%'>I</tspan><tspan dy='5'> (or grid remaining)?</tspan>",
    ]))
    el.append(path_arrow(f"M {cxA-225} 626 H {cxA-278} V 352 H {cxA-bwA/2-2}"))
    el.append(txt(cxA - 242, 616, "Yes.", anchor="end", fs=15.5))
    el.append(arrow(cxA, 672, cxA, 714))
    el.append(txt(cxA + 22, 698, "No.", anchor="start", fs=15.5))

    el.append(rect_box(cxA, 714, bwA, 66, [
        f"Delete weakly dominated solutions from {sym('Y')}<tspan dy='4' font-size='75%'>0</tspan><tspan dy='-4'> to</tspan>",
        f"obtain Pareto front {sym('Y')} (2 MILPs/pt; misses 78–94% on grid).",
    ]))
    el.append(txt(cxA, 818, "(a) Standard ε-constraint method (A0)", fs=17.5, weight="700"))
    el.append(txt(cxA, 844, "Classical 2-stage baseline (benchmarked in Wang et al., 2023)", fs=14.5, style="italic"))

    # ==========================================================================
    # PANEL (b): Weighted epsilon-constraint method (A1, Wang 2023) — Top Right (cx = 1125)
    # ==========================================================================
    cxB = 1125
    bwB = 460
    el.append(rect_box(cxB, 58, bwB, 64, [
        f"Transform {sym('P')}<tspan dy='4' font-size='75%'>0</tspan><tspan dy='-4'> into weighted single-stage MILP </tspan>{sym('P')}<tspan dy='4' font-size='75%'>3</tspan><tspan dy='-4'>:</tspan>",
        f"min {sym('Z')}<tspan dy='4' font-size='75%'>cost</tspan><tspan dy='-4'> + </tspan>{sym('θ')}·Ω   s.t. Ω ≤ {sym('ε')}.",
    ]))
    el.append(arrow(cxB, 122, cxB, 150))

    el.append(rect_box(cxB, 150, bwB, 56, [
        f"Calibrate perturbation weight {sym('θ')} ({sym('θ')}Ω ≪ {sym('Z')}<tspan dy='4' font-size='75%'>cost</tspan><tspan dy='-4'>) and step </tspan>{sym('δ')}.",
    ]))
    el.append(arrow(cxB, 206, cxB, 234))

    el.append(rect_box(cxB, 234, bwB, 54, [
        f"Set {sym('Y')}<tspan dy='4' font-size='75%'>0</tspan><tspan dy='-4'> = ∅ and </tspan>{sym('ε')} = {sym('M')} (no Ideal/Nadir anchor solves).",
    ]))
    el.append(arrow(cxB, 288, cxB, 316))

    el.append(rect_box(cxB, 316, bwB, 58, [
        f"Solve weighted MILP {sym('P')}<tspan dy='4' font-size='75%'>3</tspan><tspan dy='-4'> from scratch at current </tspan>{sym('ε')}",
        f"(cold-start B&amp;B / CG-MILP; sensitive to {sym('θ')} scaling, Thm 17).",
    ]))
    el.append(arrow(cxB, 374, cxB, 408))

    el.append(diamond_box(cxB, 456, 225, 48, [
        f"If Problem {sym('P')}<tspan dy='4' font-size='75%'>3</tspan><tspan dy='-4'> has no</tspan>",
        "feasible solution (or timeout)?",
    ]))
    el.append(path_arrow(f"M {cxB-225} 456 H {cxB-278} V 747 H {cxB-bwB/2-2}"))
    el.append(txt(cxB - 238, 446, "Yes.", anchor="end", fs=15.5))
    el.append(arrow(cxB, 504, cxB, 542))
    el.append(txt(cxB + 22, 528, "No.", anchor="start", fs=15.5))

    el.append(rect_box(cxB, 542, bwB, 58, [
        f"Obtain optimal {sym('x')}<tspan dy='4' font-size='75%'>3</tspan><tspan dy='-8' font-size='75%'>*</tspan><tspan dy='4'> and merge (Ω(</tspan>{sym('x')}<tspan dy='4' font-size='75%'>3</tspan><tspan dy='-8' font-size='75%'>*</tspan><tspan dy='4'>), </tspan>{sym('Z')}({sym('x')}<tspan dy='4' font-size='75%'>3</tspan><tspan dy='-8' font-size='75%'>*</tspan><tspan dy='4'>)) into </tspan>{sym('Y')}<tspan dy='4' font-size='75%'>0</tspan><tspan dy='-4'>.</tspan>",
    ]))
    el.append(arrow(cxB, 600, cxB, 628))

    el.append(rect_box(cxB, 628, bwB, 50, [
        f"Update adaptive ceiling {sym('ε')} = Ω({sym('x')}<tspan dy='4' font-size='75%'>3</tspan><tspan dy='-8' font-size='75%'>*</tspan><tspan dy='4'>) − </tspan>{sym('δ')}.",
    ]))
    el.append(path_arrow(f"M {cxB+bwB/2} 653 H {cxB+278} V 345 H {cxB+bwB/2+2}"))

    el.append(rect_box(cxB, 714, bwB, 66, [
        f"Delete dominated solutions from {sym('Y')}<tspan dy='4' font-size='75%'>0</tspan><tspan dy='-4'> to obtain Pareto</tspan>",
        f"front {sym('Y')} (1 MILP/pt; 116 MILPs / 182.2s on laya memory).",
    ]))
    el.append(txt(cxB, 818, "(b) Weighted ε-constraint method (A1 — PRIMARY BASELINE)", fs=17.5, weight="700"))
    el.append(txt(cxB, 844, "Wang et al. (2023, ESWA) anchor comparator (+ A3/A4 &amp; NSGA-II at n ≥ 35)", fs=14.5, style="italic"))

    # ==========================================================================
    # PANEL (c): Proposed Tier 1 Exact Engine — Bottom Left (cx = 395)
    # ==========================================================================
    cxC = 395
    bwC = 490
    el.append(rect_box(cxC, 962, bwC, 66, [
        f"Stage 1 Epistemic Risk: SVNS ({sym('T,I,F')}) → TFN ({sym('L,M,R')})",
        f"(Thm 12). Fixed active C&amp;D stations {sym('y')}<tspan dy='4' font-size='75%'>w</tspan><tspan dy='-4'> = </tspan>ȳ<tspan dy='4' font-size='75%'>w</tspan><tspan dy='-4'> (</tspan>{sym('c')}<tspan dy='4' font-size='75%'>fac</tspan><tspan dy='-4'> = 0).</tspan>",
    ]))
    el.append(arrow(cxC, 1028, cxC, 1058))

    el.append(diamond_box(cxC, 1106, 232, 48, [
        "Uncertainty mode: Crisp U_α (α=0.80)",
        "or In-Solver TFN (ρ_L, ρ_M, ρ_R)?",
    ]))
    el.append(arrow(cxC, 1154, cxC, 1188))
    el.append(txt(cxC - 135, 1176, "A2-Profile (Crisp U_α)", anchor="middle", fs=13.5, style="italic"))
    el.append(txt(cxC + 148, 1176, "A2-Fuzzy-InSolver (3-Cut/Cr)", anchor="middle", fs=13.5, style="italic"))

    el.append(rect_box(cxC, 1188, bwC, 78, [
        "One-Pass C++17 ESPPRC Contamination-Memory Pricing:",
        f"Propagate {sym('ρ')} ⊕ {sym('s')}, decay e<tspan dy='-5' font-size='75%'>−λd</tspan><tspan dy='5'>, wash </tspan>{sym('δ')}<tspan dy='4' font-size='75%'>h</tspan><tspan dy='-4'> {sym('ρ')}, dirty flag </tspan>{sym('z')},",
        "exact nadir cutoff &amp; completion-slack clamping (no θ, no ε-loop).",
    ], fill="#F8FAFC", sw=1.8))
    el.append(arrow(cxC, 1266, cxC, 1296))

    el.append(rect_box(cxC, 1296, bwC, 66, [
        "Apply Route Skyline Sufficiency Filter (Lean 4 Thm 18):",
        f"Prune ({sym('c')}<tspan dy='4' font-size='75%'>r</tspan><tspan dy='-4'>, </tspan>{sym('ω')}<tspan dy='4' font-size='75%'>r</tspan><tspan dy='-4'>)-dominated routes per (mask, </tspan>{sym('W')}<tspan dy='4' font-size='75%'>r</tspan><tspan dy='-4'>) once for ALL </tspan>{sym('ε')} ≥ 0.",
    ]))
    el.append(arrow(cxC, 1362, cxC, 1392))

    el.append(rect_box(cxC, 1392, bwC, 70, [
        f"Execute Symmetry-Broken 2<tspan dy='-5' font-size='75%'>n</tspan><tspan dy='5'> Bitmask Pareto-Profile Cover</tspan>",
        f"Join (0 MILPs): merge {sym('Z')} = Σ{sym('c')}<tspan dy='4' font-size='75%'>r</tspan><tspan dy='-4'> and Ω = max </tspan>{sym('ω')}<tspan dy='4' font-size='75%'>r</tspan><tspan dy='-4'> simultaneously.</tspan>",
    ], fill="#F8FAFC", sw=1.8))
    el.append(arrow(cxC, 1462, cxC, 1492))

    el.append(rect_box(cxC, 1492, bwC, 64, [
        "Independent Validator (6/6 fault tests) + R4.3 Ex-Post TFN",
        "Spread [Ω_L, Ω_M, Ω_R] + 3-Layer Exact Oracle (229/229 match).",
    ]))
    el.append(arrow(cxC, 1556, cxC, 1586))

    el.append(rect_box(cxC, 1586, bwC, 72, [
        f"Output 100% Exact Non-Dominated Pareto Front {sym('Y')} (0 MILPs;",
        "0.176s Static [223× vs A1]; 147/147 laya [2.30×]; 125× n=12).",
    ], sw=2.0))
    el.append(txt(cxC, 1694, "(c) Proposed Tier 1 Exact Engine: A2-Profile &amp; A2-Fuzzy-InSolver", fs=17.2, weight="700"))
    el.append(txt(cxC, 1718, "Zero-MILP exact Pareto enumeration for small-to-medium BA-VRP (n ≤ 20, incl. QOBLIB XSH)", fs=14.0, style="italic"))

    # ==========================================================================
    # PANEL (d): Proposed Tier 2-3 Large-Scale Engines — Bottom Right (cx = 1125)
    # ==========================================================================
    cxD = 1125
    bwD = 510
    el.append(rect_box(cxD, 962, bwD, 62, [
        "Input Large-Scale Instance (n ≥ 35) + Fixed Stations ȳ_w +",
        "All 9 Constraint Groups (G1–G9: TW, 2-comp, zones, V_small, MT).",
    ]))
    el.append(arrow(cxD, 1024, cxD, 1054))

    el.append(diamond_box(cxD, 1108, 155, 54, [
        "Scale Regime:",
        "Tier 2 (n ≤ 100) vs.",
        "Tier 3 (n = 100..400)?",
    ], fs=14.2, lh=18))

    xD1 = 945
    wD1 = 264
    el.append(path_arrow(f"M 970 1108 H {xD1} V 1192"))
    el.append(txt(928, 1098, "Tier 2 (n ≤ 100)", anchor="end", fs=14.0, weight="700"))

    el.append(rect_box(xD1, 1192, wD1, 74, [
        "Multi-Start Biosecure Split",
        "+ 64/128-bit C++17 Beam",
        "ESPPRC + 3-Farm SR Cuts.",
    ], fs=14.2, lh=19, fill="#F8FAFC"))
    el.append(arrow(xD1, 1266, xD1, 1296))

    el.append(rect_box(xD1, 1296, wD1, 74, [
        "Solve 0–1 Fixed-Station",
        "Set-Partitioning Cover IP",
        "over ε-grid + 30m MT Sched.",
    ], fs=14.2, lh=19))
    el.append(arrow(xD1, 1370, xD1, 1404))

    el.append(rect_box(xD1, 1404, wD1, 70, [
        "A2-Beam-VRP (n=35,55)",
        "&amp; A2-Beam-FullSpec (n=100):",
        "6/6 HV &amp; 0.00% cost wins.",
    ], fs=13.8, lh=18.5))

    xD2 = 1305
    wD2 = 264
    el.append(path_arrow(f"M 1280 1108 H {xD2} V 1192"))
    el.append(txt(1322, 1098, "Tier 3 (n = 100..400)", anchor="start", fs=14.0, weight="700"))

    el.append(rect_box(xD2, 1192, wD2, 74, [
        "Clarke-Wright V_small-First",
        "Init + C++17 9C+TFN Core",
        "(Late-Defuzz, 0 MILPs).",
    ], fs=14.2, lh=19, fill="#F8FAFC"))
    el.append(arrow(xD2, 1266, xD2, 1296))

    el.append(rect_box(xD2, 1296, wD2, 74, [
        "Delta-Cached Regret-2 LNS,",
        "Cross-Depot VND &amp; Pareto",
        "Set-Cover Crossover (t &lt; T).",
    ], fs=14.2, lh=19))
    el.append(arrow(xD2, 1370, xD2, 1404))

    el.append(rect_box(xD2, 1404, wD2, 70, [
        "Evo-HGS-LNS-9C (0 MILPs):",
        "TestLarge30 (360/360 PASS)",
        "Best Cost &amp; HV at n=300–400.",
    ], fs=13.8, lh=18.5))

    el.append(path_arrow(f"M {xD1} 1474 V 1496 H {cxD} V 1514"))
    el.append(path_arrow(f"M {xD2} 1474 V 1496 H {cxD} V 1514"))

    el.append(rect_box(cxD, 1514, bwD, 54, [
        "Zero-Solver-Dependency 9C Validator (10/10 faults) + R4.3 TFN Audit.",
    ]))
    el.append(arrow(cxD, 1568, cxD, 1592))

    el.append(rect_box(cxD, 1592, bwD, 66, [
        f"Extract Non-Dominated Bi-Objective Pareto Archive {sym('Y')} (Z_cost, Ω)",
        "vs. Wang2023-A3/A4, NSGA2-VRP, ALNS-Base-9C &amp; Corridor-A2-LNS-9C.",
    ], fs=14.6, sw=2.0))
    el.append(txt(cxD, 1694, "(d) Proposed Tier 2–3 Scalable Engines: A2-Beam &amp; Evo-HGS-LNS-9C", fs=17.2, weight="700"))
    el.append(txt(cxD, 1718, "Calibrated on n=12 exact optima (0.28% gap); scales to Full Solomon n=100 &amp; Multi-Depot n=400", fs=14.0, style="italic"))

    defs = """<defs>
<marker id="arr" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7.5" markerHeight="7.5" orient="auto-start-reverse">
  <path d="M 0 1.2 L 10 5 L 0 8.8 z" fill="#000000"/>
</marker>
</defs>"""

    svg = f'''<?xml version="1.0" encoding="UTF-8"?>
<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">
{defs}
{"".join(el)}
</svg>
'''
    FIG_DIR.mkdir(parents=True, exist_ok=True)
    SVG_PATH.write_text(svg, encoding="utf-8")
    subprocess.run(["rsvg-convert", "-w", "3040", "-f", "png", "-o", str(PNG_PATH), str(SVG_PATH)], check=True)
    SVG_PATH.unlink(missing_ok=True)
    print(f"Generated {PNG_PATH} ({PNG_PATH.stat().st_size / 1024:.1f} KB)")


if __name__ == "__main__":
    main()
