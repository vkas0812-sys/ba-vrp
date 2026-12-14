#!/usr/bin/env python3
"""Generate publication-grade high-legibility monochrome serif algorithmic flowchart (Figure 3.2).

Modeled on Wang et al. (2023, ESWA, Fig. 8) comparing all four algorithm families in vkas0812-sys/ba-vrp:
  (a) Standard epsilon-constraint method (A0 — classical 2-stage baseline)
  (b) Weighted epsilon-constraint method (A1 — Wang et al., 2023 primary baseline)
  (c) Proposed Tier 1 Exact Engine: A2-Profile (n <= 20) & Baldacci Hybrid Exact (n <= 25)
  (d) Proposed Tier 2-3 Scalable Engines: A2-Beam-VRP/FullSpec (n = 35..100) & Evo-HGS-LNS-9C (n = 100..600)

Upgraded with larger 17.5-19.5 px print typography and compact aspect ratio (0.94) so Figure 3.2 + caption
stay together on 1 A4 page with zero eye strain.
"""
from pathlib import Path
import subprocess

THESIS_DIR = Path(__file__).resolve().parents[1]
FIG_DIR = THESIS_DIR / "chapters" / "03_methodology" / "figures"
SVG_PATH = FIG_DIR / "fig_3_2_algorithm_flowcharts.svg"
PNG_PATH = FIG_DIR / "fig_3_2_algorithm_flowcharts.png"

W, H = 1580, 1660
FONT = "Times New Roman, Georgia, Times, serif"


def rect_box(cx, y, w, h, lines, fs=18.0, lh=23.5, fill="#FFFFFF", sw=1.7, dash=None):
    x = cx - w / 2
    da = f' stroke-dasharray="{dash}"' if dash else ""
    parts = [
        f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{fill}" stroke="#000000" stroke-width="{sw}"{da}/>'
    ]
    total_h = (len(lines) - 1) * lh
    start_y = y + h / 2 - total_h / 2 + fs * 0.34
    for i, line in enumerate(lines):
        parts.append(
            f'<text x="{cx}" y="{start_y + i * lh}" text-anchor="middle" xml:space="preserve" '
            f'font-family="{FONT}" font-size="{fs}" fill="#000000">{line}</text>'
        )
    return "\n".join(parts)


def diamond_box(cx, cy, hw, hh, lines, fs=17.0, lh=20.5, fill="#FFFFFF", sw=1.7):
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


def arrow(x1, y1, x2, y2, sw=1.7):
    return f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="#000000" stroke-width="{sw}" marker-end="url(#arr)"/>'


def path_arrow(d, sw=1.7, dash=None):
    da = f' stroke-dasharray="{dash}"' if dash else ""
    return f'<path d="{d}" fill="none" stroke="#000000" stroke-width="{sw}"{da} marker-end="url(#arr)"/>'


def txt(x, y, s, anchor="middle", fs=17.5, weight="400", style="normal"):
    return (
        f'<text x="{x}" y="{y}" text-anchor="{anchor}" xml:space="preserve" font-family="{FONT}" '
        f'font-size="{fs}" font-weight="{weight}" font-style="{style}" fill="#000000">{s}</text>'
    )


def sym(s):
    return f'<tspan font-style="italic">{s}</tspan>'


def main() -> None:
    el = [f'<rect x="0" y="0" width="{W}" height="{H}" fill="#FFFFFF"/>']

    # Row headers & divider
    el.append(f'<line x1="36" y1="825" x2="{W-36}" y2="825" stroke="#666666" stroke-width="1.4" stroke-dasharray="8,5"/>')
    el.append(txt(48, 34, "ROW 1 — BENCHMARK BASELINES (Wang et al., 2023, ESWA)", anchor="start", fs=16.5, weight="700"))
    el.append(txt(48, 860, "ROW 2 — PROPOSED FIXED-STATION BA-VRP MULTI-SCALE SOLVERS", anchor="start", fs=16.5, weight="700"))

    # ==========================================================================
    # PANEL (a): Standard epsilon-constraint method (A0) — Top Left (cx = 408)
    # ==========================================================================
    cxA = 408
    bwA = 500
    el.append(rect_box(cxA, 54, bwA, 64, [
        f"Transform bi-objective {sym('P')}₀ into two-stage MILPs",
        f"{sym('P')}₁ (min cost) and {sym('P')}₂ (min risk at fixed cost).",
    ]))
    el.append(arrow(cxA, 118, cxA, 144))

    el.append(rect_box(cxA, 144, bwA, 64, [
        f"Solve anchor MILPs {sym('P')}₄, {sym('P')}₅ for Ideal &amp; Nadir bounds",
        "(or evaluate on pre-discretised fixed ε-grid).",
    ]))
    el.append(arrow(cxA, 208, cxA, 234))

    el.append(rect_box(cxA, 234, bwA, 50, [
        f"Initialise archive {sym('Y')}₀ and risk cap {sym('ε')} = {sym('f')}₁ᴺ − {sym('δ')}.",
    ]))
    el.append(arrow(cxA, 284, cxA, 310))

    el.append(rect_box(cxA, 310, bwA, 54, [
        f"Stage 1: Solve MILP {sym('P')}₁ (min {sym('Z')}_cost  s.t.  Ω ≤ {sym('ε')}) → {sym('x')}₁*.",
    ]))
    el.append(arrow(cxA, 364, cxA, 390))

    el.append(rect_box(cxA, 390, bwA, 54, [
        f"Stage 2: Solve MILP {sym('P')}₂ (min Ω  s.t.  {sym('Z')}_cost = {sym('Z')}({sym('x')}₁*)) → {sym('x')}₂*.",
    ]))
    el.append(arrow(cxA, 444, cxA, 470))

    el.append(rect_box(cxA, 470, bwA, 50, [
        f"Record (Ω({sym('x')}₂*), {sym('Z')}({sym('x')}₂*)) in {sym('Y')}₀; update {sym('ε')} ← Ω({sym('x')}₂*) − {sym('δ')}.",
    ]))
    el.append(arrow(cxA, 520, cxA, 552))

    el.append(diamond_box(cxA, 596, 235, 44, [
        f"{sym('ε')} ≥ {sym('f')}₁ᴵ (or grid remaining)?",
    ]))
    el.append(path_arrow(f"M {cxA-235} 596 H {cxA-292} V 337 H {cxA-bwA/2-2}"))
    el.append(txt(cxA - 246, 586, "Yes", anchor="end", fs=17.0, weight="700"))
    el.append(arrow(cxA, 640, cxA, 674))
    el.append(txt(cxA + 20, 663, "No", anchor="start", fs=17.0, weight="700"))

    el.append(rect_box(cxA, 674, bwA, 64, [
        f"Filter dominated points from {sym('Y')}₀ → Pareto front {sym('Y')}",
        "(2 MILPs/pt; misses 78–94% of points on fixed grid).",
    ]))
    el.append(txt(cxA, 770, "(a) Standard ε-constraint method (A0)", fs=19.5, weight="700"))
    el.append(txt(cxA, 796, "Classical 2-stage MILP baseline (Wang et al., 2023)", fs=16.5, style="italic"))

    # ==========================================================================
    # PANEL (b): Weighted epsilon-constraint method (A1) — Top Right (cx = 1172)
    # ==========================================================================
    cxB = 1172
    bwB = 500
    el.append(rect_box(cxB, 54, bwB, 64, [
        f"Formulate weighted single-stage MILP {sym('P')}₃:",
        f"min  {sym('Z')}_cost + {sym('θ')}·Ω   s.t.  Ω ≤ {sym('ε')}.",
    ]))
    el.append(arrow(cxB, 118, cxB, 144))

    el.append(rect_box(cxB, 144, bwB, 54, [
        f"Tune perturbation weight {sym('θ')} ({sym('θ')}Ω ≪ {sym('Z')}_cost) and step {sym('δ')}.",
    ]))
    el.append(arrow(cxB, 198, cxB, 224))

    el.append(rect_box(cxB, 224, bwB, 50, [
        f"Set {sym('Y')}₀ = ∅ and {sym('ε')} = {sym('M')} (no Ideal/Nadir anchor solves).",
    ]))
    el.append(arrow(cxB, 274, cxB, 302))

    el.append(rect_box(cxB, 302, bwB, 64, [
        f"Cold-start weighted MILP {sym('P')}₃ at current {sym('ε')}",
        f"(repeated B&amp;B / CG-MILP; sensitive to {sym('θ')}, Thm. 17).",
    ]))
    el.append(arrow(cxB, 366, cxB, 400))

    el.append(diamond_box(cxB, 446, 235, 46, [
        f"Problem {sym('P')}₃ infeasible",
        "or time limit reached?",
    ]))
    el.append(path_arrow(f"M {cxB-235} 446 H {cxB-292} V 706 H {cxB-bwB/2-2}"))
    el.append(txt(cxB - 246, 436, "Yes", anchor="end", fs=17.0, weight="700"))
    el.append(arrow(cxB, 492, cxB, 526))
    el.append(txt(cxB + 20, 514, "No", anchor="start", fs=17.0, weight="700"))

    el.append(rect_box(cxB, 526, bwB, 52, [
        f"Obtain optimal {sym('x')}₃* and append (Ω({sym('x')}₃*), {sym('Z')}({sym('x')}₃*)) to {sym('Y')}₀.",
    ]))
    el.append(arrow(cxB, 578, cxB, 604))

    el.append(rect_box(cxB, 604, bwB, 48, [
        f"Tighten adaptive cap {sym('ε')} ← Ω({sym('x')}₃*) − {sym('δ')}.",
    ]))
    el.append(path_arrow(f"M {cxB+bwB/2} 628 H {cxB+290} V 334 H {cxB+bwB/2+2}"))

    el.append(rect_box(cxB, 674, bwB, 64, [
        f"Filter dominated solutions from {sym('Y')}₀ → Pareto front {sym('Y')}",
        "(1 MILP/pt; 116 MILPs on continuous contamination memory).",
    ]))
    el.append(txt(cxB, 770, "(b) Weighted ε-constraint (A1 — PRIMARY BASELINE)", fs=19.5, weight="700"))
    el.append(txt(cxB, 796, "Wang-inspired BA-VRP adaptation of A1 (+ Wang2023-A3/A4 &amp; NSGA2-VRP)", fs=16.5, style="italic"))

    # ==========================================================================
    # PANEL (c): Proposed Tier 1 Exact Engine — Bottom Left (cx = 408)
    # ==========================================================================
    cxC = 408
    bwC = 516
    el.append(rect_box(cxC, 886, bwC, 66, [
        f"Stage 1 Epistemic Fusion: SVNS ({sym('T,I,F')}) → TFN ({sym('L,M,R')})",
        f"(Thm. 12); fixed active C&amp;D stations {sym('y')}_w = ȳ_w ({sym('c')}_fac = 0).",
    ]))
    el.append(arrow(cxC, 952, cxC, 982))

    el.append(diamond_box(cxC, 1028, 245, 46, [
        "Crisp right cut U_0.80 or",
        "In-Solver TFN (Cr ≥ 0.90)?",
    ]))
    el.append(arrow(cxC, 1074, cxC, 1106))
    el.append(txt(cxC - 140, 1096, "A2-Profile (U_0.80)", anchor="middle", fs=15.5, style="italic"))
    el.append(txt(cxC + 150, 1096, "A2-Fuzzy (Cr ≥ 0.90)", anchor="middle", fs=15.5, style="italic"))

    el.append(rect_box(cxC, 1106, bwC, 76, [
        "One-Pass C++17 ESPPRC Contamination-Memory Pricing:",
        f"Propagate {sym('ρ')} ⊕ {sym('s')}, decay e^(−λd), wash {sym('δ')}_h·{sym('ρ')}, G3 dirty flag {sym('z')},",
        "SplitMix64 + global Δ-slack prune (no θ, no ε-loop).",
    ], fill="#F8FAFC", sw=1.9))
    el.append(arrow(cxC, 1182, cxC, 1210))

    el.append(rect_box(cxC, 1210, bwC, 64, [
        "Route Skyline Sufficiency Filter (Lean 4 Thm. 18):",
        f"Prune ({sym('c')}_r, {sym('ω')}_r)-dominated routes per (mask, {sym('W')}_r) once.",
    ]))
    el.append(arrow(cxC, 1274, cxC, 1302))

    el.append(rect_box(cxC, 1302, bwC, 72, [
        "Exact Cover Join: 2^n Bitmask DP (0 MILPs, n ≤ 20 QOBLIB)",
        "or Baldacci LP Reduced-Cost Fixed SP-MILP (n = 20..25).",
    ], fill="#F8FAFC", sw=1.9))
    el.append(arrow(cxC, 1374, cxC, 1402))

    el.append(rect_box(cxC, 1402, bwC, 64, [
        "Independent Validator + R4.3 Ex-Post TFN [Ω_L, Ω_M, Ω_R]",
        "+ 3-Layer Exact Oracle &amp; Gurobi/CPLEX Cross-Check.",
    ]))
    el.append(arrow(cxC, 1466, cxC, 1494))

    el.append(rect_box(cxC, 1494, bwC, 68, [
        f"Output Certified Exact Pareto Front {sym('Y')} (55/55 QOBLIB",
        "0.00% gap in 30.2 ms; n ≤ 16 0-MILP; Hybrid exact to n = 25).",
    ], sw=2.1))
    el.append(txt(cxC, 1598, "(c) Proposed Tier 1 Exact Engine: A2-Profile &amp; Baldacci Hybrid", fs=19.2, weight="700"))
    el.append(txt(cxC, 1624, "Exact Pareto enumeration across n ≤ 16, 55/55 QOBLIB n = 20, and Hybrid n ≤ 25", fs=16.0, style="italic"))

    # ==========================================================================
    # PANEL (d): Proposed Tier 2-3 Large-Scale Engines — Bottom Right (cx = 1172)
    # ==========================================================================
    cxD = 1172
    bwD = 532
    el.append(rect_box(cxD, 886, bwD, 66, [
        "Input Regional/Provincial Network (n ≥ 35) + Fixed Stations ȳ_w",
        "+ All 9 Operational &amp; Biosecurity Groups (G1–G9).",
    ]))
    el.append(arrow(cxD, 952, cxD, 984))

    el.append(diamond_box(cxD, 1034, 170, 50, [
        "Scale Regime:",
        "Tier 2 (n ≤ 100) vs.",
        "Tier 3 (n = 100..600)?",
    ], fs=16.0, lh=19.5))

    xD1 = 988
    wD1 = 278
    el.append(path_arrow(f"M 1002 1034 H {xD1} V 1114"))
    el.append(txt(970, 1022, "Tier 2 (n ≤ 100)", anchor="end", fs=16.0, weight="700"))

    el.append(rect_box(xD1, 1114, wD1, 76, [
        "Biosecure Split +",
        "64/128-bit C++17 Beam",
        "ESPPRC + 3-SR Cuts.",
    ], fs=16.2, lh=20.5, fill="#F8FAFC"))
    el.append(arrow(xD1, 1190, xD1, 1218))

    el.append(rect_box(xD1, 1218, wD1, 76, [
        "0–1 Fixed-Station",
        "Set-Partitioning Cover IP",
        "+ 30-min Multi-Trip Sched.",
    ], fs=16.2, lh=20.5))
    el.append(arrow(xD1, 1294, xD1, 1322))

    el.append(rect_box(xD1, 1322, wD1, 74, [
        "A2-Beam-VRP (n = 35, 55)",
        "&amp; FullSpec (n = 100):",
        "0.28% n = 12 cal. gap.",
    ], fs=16.0, lh=20.5))

    xD2 = 1356
    wD2 = 278
    el.append(path_arrow(f"M 1342 1034 H {xD2} V 1114"))
    el.append(txt(1374, 1022, "Tier 3 (n = 100..600)", anchor="start", fs=16.0, weight="700"))

    el.append(rect_box(xD2, 1114, wD2, 76, [
        "V_small-First Init +",
        "C++17 9C + Late-Defuzz",
        "TFN Core (0 MILPs).",
    ], fs=16.2, lh=20.5, fill="#F8FAFC"))
    el.append(arrow(xD2, 1190, xD2, 1218))

    el.append(rect_box(xD2, 1218, wD2, 76, [
        "Regret-2 LNS, Cross-Depot",
        "VND &amp; Optional Risk-Locked",
        "StrictDom SP-Polishing.",
    ], fs=16.0, lh=20.5))
    el.append(arrow(xD2, 1294, xD2, 1322))

    el.append(rect_box(xD2, 1322, wD2, 74, [
        "Evo-HGS-LNS-9C:",
        "TestLarge30 (n = 100..400)",
        "&amp; Polish (n = 400..600).",
    ], fs=16.0, lh=20.5))

    el.append(path_arrow(f"M {xD1} 1396 V 1418 H {cxD} V 1434"))
    el.append(path_arrow(f"M {xD2} 1396 V 1418 H {cxD} V 1434"))

    el.append(rect_box(cxD, 1434, bwD, 48, [
        "Independent 9C Validator (10/10 faults) + R4.3 TFN Audit.",
    ], fs=17.0))
    el.append(arrow(cxD, 1482, cxD, 1504))

    el.append(rect_box(cxD, 1504, bwD, 58, [
        f"Output Non-Dominated Bi-Objective Pareto Archive {sym('Y')} (Z_cost, Ω)",
        "under both single-pass and multi-seed equal-wall-clock controls.",
    ], fs=16.8, sw=2.1))
    el.append(txt(cxD, 1598, "(d) Proposed Tier 2–3 Scalable Engines: A2-Beam &amp; Evo-HGS-LNS-9C", fs=19.2, weight="700"))
    el.append(txt(cxD, 1624, "Solomon n = 35..100, Multi-Depot TestLarge30 (n = 100..400), and SP-Polish (n = 400..600)", fs=16.0, style="italic"))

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
    subprocess.run(["rsvg-convert", "-w", "3160", "-f", "png", "-o", str(PNG_PATH), str(SVG_PATH)], check=True)
    SVG_PATH.unlink(missing_ok=True)
    print(f"Generated {PNG_PATH} ({PNG_PATH.stat().st_size / 1024:.1f} KB)")


if __name__ == "__main__":
    main()
