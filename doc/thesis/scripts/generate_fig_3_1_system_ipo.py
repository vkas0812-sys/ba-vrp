#!/usr/bin/env python3
"""Generate publication-grade 600-DPI System Design I-P-O Architecture figure (Figure 3.1).

100% synchronized with vkas0812-sys/ba-vrp:
  - Fixed Active C&D Wash Stations (y_w = y_bar_w, c_fac = 0)
  - 3 Benchmark Tiers: Domain n=12 + IBM/ZIB QOBLIB (XSH n=20, M=55) + Solomon (n=35..100) + TestLarge30 (n=100..400)
  - Unified Three-Tier Spine (A2-Profile exact, A2-Beam/FullSpec SP, zero-MILP Evo-HGS-LNS-9C)
  - Parallel R4.3 Ex-Post TFN Spread Audit & In-Solver Fuzzy Propagation + 50k Monte Carlo Stress
  - Zero baked-in 'Figure 3.1.' caption (IEM-IU compliant: caption placed below image in Markdown/LaTeX).
"""
from pathlib import Path
import shutil
import subprocess
from xml.sax.saxutils import escape

THESIS_DIR = Path(__file__).resolve().parents[1]
FIG_DIR = THESIS_DIR / "chapters" / "03_methodology" / "figures"
SVG_PATH = FIG_DIR / "fig_3_1_research_framework.svg"
PNG_PATH = FIG_DIR / "fig_3_1_research_framework.png"

W, H = 1600, 1220


def esc(s: str) -> str:
    return escape(s)


def box(x, y, w, h, fill, stroke, rx=10, sw=2, dash=None):
    da = f' stroke-dasharray="{dash}"' if dash else ""
    return (
        f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" ry="{rx}" '
        f'fill="{fill}" stroke="{stroke}" stroke-width="{sw}"{da}/>'
    )


def header_band(x, y, w, h, fill, title, subtitle="", rx=10, text_color="#FFFFFF"):
    parts = [
        f'<path d="M {x+rx} {y} H {x+w-rx} Q {x+w} {y} {x+w} {y+rx} V {y+h} H {x} V {y+rx} Q {x} {y} {x+rx} {y} Z" fill="{fill}"/>',
        f'<text x="{x+16}" y="{y+22}" font-family="Helvetica Neue, Arial, sans-serif" font-size="13.8" font-weight="700" fill="{text_color}">{esc(title)}</text>',
    ]
    if subtitle:
        parts.append(
            f'<text x="{x+w-14}" y="{y+21}" text-anchor="end" font-family="Helvetica Neue, Arial, sans-serif" '
            f'font-size="11.2" font-weight="600" fill="#E2E8F0">{esc(subtitle)}</text>'
        )
    return "\n".join(parts)


def pill(x, y, w, h, fill, stroke, label, text_color="#FFFFFF", fs=10.2):
    return "\n".join([
        f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{h/2}" ry="{h/2}" fill="{fill}" stroke="{stroke}" stroke-width="1.2"/>',
        f'<text x="{x+w/2}" y="{y+h/2+3.6}" text-anchor="middle" font-family="Helvetica Neue, Arial, sans-serif" font-size="{fs}" font-weight="700" fill="{text_color}">{esc(label)}</text>',
    ])


def bullets(x, y, lines, fs=11.0, lh=17.5, color="#1E293B", bold_prefix=True):
    out = []
    cy = y
    for line in lines:
        if bold_prefix and ":" in line and not line.startswith("  "):
            pre, rest = line.split(":", 1)
            out.append(
                f'<text x="{x}" y="{cy}" font-family="Helvetica Neue, Arial, sans-serif" font-size="{fs}" fill="{color}">'
                f'<tspan font-weight="700" fill="#0F172A">{esc(pre)}:</tspan>{esc(rest)}</text>'
            )
        else:
            out.append(
                f'<text x="{x}" y="{cy}" font-family="Helvetica Neue, Arial, sans-serif" font-size="{fs}" fill="{color}">{esc(line)}</text>'
            )
        cy += lh
    return "\n".join(out)


def arrow(x1, y1, x2, y2, color="#334155", sw=2.2, dash=None, marker="arrow-slate"):
    da = f' stroke-dasharray="{dash}"' if dash else ""
    return f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{color}" stroke-width="{sw}"{da} marker-end="url(#{marker})"/>'


def path_arrow(d, color="#334155", sw=2.2, dash=None, marker="arrow-slate"):
    da = f' stroke-dasharray="{dash}"' if dash else ""
    return f'<path d="{d}" fill="none" stroke="{color}" stroke-width="{sw}"{da} marker-end="url(#{marker})"/>'


def label_tag(x, y, w, h, text, fill="#FFFFFF", stroke="#94A3B8", color="#334155", fs=10.6):
    return "\n".join([
        f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="5" fill="{fill}" stroke="{stroke}" stroke-width="1.2"/>',
        f'<text x="{x+w/2}" y="{y+h/2+3.8}" text-anchor="middle" font-family="Helvetica Neue, Arial, sans-serif" font-size="{fs}" font-weight="600" fill="{color}">{esc(text)}</text>',
    ])


def main() -> None:
    elements = [f'<rect x="0" y="0" width="{W}" height="{H}" fill="#FFFFFF"/>']

    # Top Banner (NO baked-in 'Figure 3.1.' caption)
    elements.append(box(24, 18, W - 48, 68, "#0F172A", "#0F172A", rx=10, sw=0))
    elements.append(
        f'<text x="{W/2}" y="47" text-anchor="middle" font-family="Helvetica Neue, Arial, sans-serif" '
        f'font-size="19.5" font-weight="700" fill="#FFFFFF">'
        f'Fixed-Station BA-VRP System Design — Sequential Input–Process–Output (I–P–O) Architecture</text>'
    )
    elements.append(
        f'<text x="{W/2}" y="70" text-anchor="middle" font-family="Helvetica Neue, Arial, sans-serif" '
        f'font-size="12.2" font-weight="500" fill="#CBD5E1">'
        f'Scope Locked: Fixed Active C&amp;D Wash Stations (y_w = ȳ_w, c_fac = 0)  |  '
        f'Domain n=12 + IBM/ZIB QOBLIB (XSH n=20) + Solomon (n=35..100) + TestLarge30 (n=100..400)</text>'
    )

    # Left Margin Vertical Role Rail
    rail_specs = [
        (104, 152, "#1E40AF", "#DBEAFE", "INPUT", "Exogenous Data", "(5W1H)"),
        (284, 158, "#0F766E", "#CCFBF1", "STAGE 1", "Epistemic Risk", "P1 → O1"),
        (476, 184, "#1D4ED8", "#DBEAFE", "STAGE 2", "ESPPRC Pricing", "P2 → O2"),
        (694, 218, "#4338CA", "#E0E7FF", "STAGE 3", "Multi-Scale", "P3 → O3"),
        (946, 212, "#065F46", "#D1FAE5", "STAGE 4", "Audit & Output", "QA → O4"),
    ]
    for ry, rh, dark, light, l1, l2, l3 in rail_specs:
        elements.append(box(24, ry, 108, rh, light, dark, rx=8, sw=1.8))
        cy = ry + rh / 2
        elements.append(f'<text x="78" y="{cy-14}" text-anchor="middle" font-family="Helvetica Neue, Arial, sans-serif" font-size="13" font-weight="800" fill="{dark}">{esc(l1)}</text>')
        elements.append(f'<text x="78" y="{cy+4}" text-anchor="middle" font-family="Helvetica Neue, Arial, sans-serif" font-size="11.5" font-weight="600" fill="#1E293B">{esc(l2)}</text>')
        elements.append(f'<text x="78" y="{cy+21}" text-anchor="middle" font-family="Helvetica Neue, Arial, sans-serif" font-size="11" font-weight="700" fill="{dark}">{esc(l3)}</text>')

    X0 = 148
    MAIN_W = 1172

    # ==========================================================================
    # ROW 1: INPUT LAYER
    # ==========================================================================
    elements.append(box(X0, 104, MAIN_W, 152, "#F8FAFC", "#1E40AF", rx=10, sw=2))
    elements.append(header_band(X0, 104, MAIN_W, 32, "#1E40AF", "INPUT LAYER — Exogenous Operational, Benchmark & Epistemic Data", "Table 3.2 (5W1H) → Ch. 4 Sets & Parameters"))

    c_w, c_y, c_h = 372, 146, 98
    elements.append(box(X0 + 14, c_y, c_w, c_h, "#FFFFFF", "#93C5FD", rx=8, sw=1.4))
    elements.append(f'<text x="{X0+25}" y="{c_y+20}" font-family="Helvetica Neue, Arial, sans-serif" font-size="12.1" font-weight="700" fill="#1E3A8A">1. 3-Tier Network &amp; Fixed C&amp;D Sites (y_w = ȳ_w)</text>')
    elements.append(bullets(X0 + 25, c_y + 39, [
        "• Benchmarks: n=12, QOBLIB XSH n=20, Solomon n=35..100, MD n=400",
        "• Active C&D W̄: Pre-activated sites (|W̄| ∈ {2..8}; ws_cap ∈ {2..8})",
        "• Wash & Decay: c_wash=30, t_wash=20, λ=0.005, 4 bio-zones",
    ], fs=10.6, lh=17.5))

    x1b = X0 + 14 + c_w + 14
    elements.append(box(x1b, c_y, c_w, c_h, "#FFFFFF", "#93C5FD", rx=8, sw=1.4))
    elements.append(f'<text x="{x1b+11}" y="{c_y+20}" font-family="Helvetica Neue, Arial, sans-serif" font-size="12.1" font-weight="700" fill="#1E3A8A">2. Heterogeneous Fleet, Compartments &amp; SINTEF TW</text>')
    elements.append(bullets(x1b + 11, c_y + 39, [
        "• Fleet Classes: 3t/4t/6t caps (piglet, adult, total) & V_small bans",
        "• Time Windows: Exact SINTEF [a_i, b_i], service_time & horizon H",
        "• Multi-Trip: Up to 5 trips/truck with t_reload = 30 min buffer",
    ], fs=10.6, lh=17.5))

    x1c = x1b + c_w + 14
    elements.append(box(x1c, c_y, c_w, c_h, "#FFFFFF", "#93C5FD", rx=8, sw=1.4))
    elements.append(f'<text x="{x1c+11}" y="{c_y+20}" font-family="Helvetica Neue, Arial, sans-serif" font-size="12.1" font-weight="700" fill="#1E3A8A">3. Epistemic ASF Risk &amp; Policy Parameters</text>')
    elements.append(bullets(x1c + 11, c_y + 39, [
        "• 5 SVNS Scenarios: baseline, deberta_ft, bart_mnli, laya, ens.",
        "• TFN Triples (Table 4.4): (L, M, R) for Low / Med / High tiers",
        "• Risk Controls: α=0.80 (swept [0,1]), peak cap ε, s_clean=0.15",
    ], fs=10.6, lh=17.5))

    # ==========================================================================
    # ROW 2: STAGE 1
    # ==========================================================================
    elements.append(box(X0, 284, MAIN_W, 158, "#F0FDFA", "#0F766E", rx=10, sw=2))
    elements.append(header_band(X0, 284, MAIN_W, 32, "#0F766E", "STAGE 1 (P1 → O1) — Fuzzy–Neutrosophic Risk Scoring & Right α-Cut Crispification", "ch4_nb_core.py  |  run_vrp_sensitivity_suite.py  |  Lean 4 Thms 9–12"))

    s1_y, s1_h = 327, 101
    elements.append(box(X0 + 16, s1_y, 340, s1_h, "#FFFFFF", "#5EEAD4", rx=8, sw=1.5))
    elements.append(f'<text x="{X0+28}" y="{s1_y+21}" font-family="Helvetica Neue, Arial, sans-serif" font-size="12.3" font-weight="700" fill="#115E59">1A. SVNS Aggregation (Lean 4 Thm 12)</text>')
    elements.append(bullets(X0 + 28, s1_y + 41, [
        "• Inputs: Multi-source (T, I, F) per farm/C&D tier",
        "• Operator: Disagreement-sensitive max-Indeterminacy",
        "• Preserves epistemic conflict prior to fuzzification",
    ], fs=11.0, lh=18))

    s1_x2 = X0 + 16 + 340 + 44
    elements.append(box(s1_x2, s1_y, 355, s1_h, "#FFFFFF", "#5EEAD4", rx=8, sw=1.5))
    elements.append(f'<text x="{s1_x2+12}" y="{s1_y+21}" font-family="Helvetica Neue, Arial, sans-serif" font-size="12.3" font-weight="700" fill="#115E59">1B. TFN Mapping &amp; Right α-Cut (Thms 9–11)</text>')
    elements.append(bullets(s1_x2 + 12, s1_y + 41, [
        "• TFN Mapping: SVNS → (z^L, z^M, z^R) (Table 4.4)",
        "• Upper α-Cut: U_α(z̃) = z^R − α(z^R − z^M) at α = 0.80",
        "• Conservative upper-tail protection against ASF",
    ], fs=11.0, lh=18))

    s1_x3 = s1_x2 + 355 + 44
    elements.append(box(s1_x3, s1_y, 357, s1_h, "#ECFEFF", "#0E7490", rx=8, sw=1.8))
    elements.append(f'<text x="{s1_x3+12}" y="{s1_y+21}" font-family="Helvetica Neue, Arial, sans-serif" font-size="12.3" font-weight="700" fill="#155E75">Output O1 — Crisp Stage-1 Parameters</text>')
    elements.append(bullets(s1_x3 + 12, s1_y + 41, [
        "• Memory Vectors: S[f], GS[f]=g·Sus, δ_h, s_clean=0.15",
        "• Static Matrix (mode=0): Pairwise arc risk R[i][j]",
        "• Dual Channel: Retains raw TFN (L, M, R) → R4.3 Audit",
    ], fs=11.0, lh=18))

    elements.append(arrow(X0 + 356, s1_y + 50, s1_x2 - 2, s1_y + 50, "#0F766E", 2.2, marker="arrow-teal"))
    elements.append(arrow(s1_x2 + 355, s1_y + 50, s1_x3 - 2, s1_y + 50, "#0F766E", 2.2, marker="arrow-teal"))
    elements.append(arrow(X0 + 195, 256, X0 + 195, 282, "#1E40AF", 2.2, marker="arrow-blue"))
    elements.append(arrow(X0 + 575, 256, X0 + 575, 282, "#1E40AF", 2.2, marker="arrow-blue"))
    elements.append(arrow(X0 + 955, 256, X0 + 955, 282, "#1E40AF", 2.2, marker="arrow-blue"))

    # ==========================================================================
    # ROW 3: STAGE 2 — ESPPRC ROUTE PRICING (G1-G9)
    # ==========================================================================
    elements.append(box(X0, 476, MAIN_W, 184, "#EFF6FF", "#1D4ED8", rx=10, sw=2))
    elements.append(header_band(X0, 476, MAIN_W, 32, "#1D4ED8", "STAGE 2 (P2 → O2) — Biosecure ESPPRC Route Pricing with All 9 Operational Constraint Groups (G1–G9)", "C++17: bavrp_profile_*.cpp | libbavrpbeam.so | libbavrpfullspec.so"))

    s2_y, s2_h = 520, 126
    elements.append(box(X0 + 16, s2_y, 360, s2_h, "#FFFFFF", "#93C5FD", rx=8, sw=1.5))
    elements.append(f'<text x="{X0+27}" y="{s2_y+21}" font-family="Helvetica Neue, Arial, sans-serif" font-size="12.2" font-weight="700" fill="#1E3A8A">2A. Transport Constraints (Groups G4, G5, G7–G9)</text>')
    elements.append(bullets(X0 + 27, s2_y + 40, [
        "• G4 Compartments: load_p ≤ Q_p, load_a ≤ Q_a, tot ≤ Q_tot",
        "• G5 SINTEF TW: a_i ≤ start_i ≤ b_i, t_serv, t_wash, ret ≤ H",
        "• G7 Road Access: V_small restricted to Class 0 (Small 3t)",
        "• G8–G9 Fleet/Cover: Single visit (=1), |K_t|, 30-min reload",
        "• Acceleration: Nadir cutoff & completion-slack eff_tm",
    ], fs=10.7, lh=16.8))

    s2_x2 = X0 + 16 + 360 + 22
    elements.append(box(s2_x2, s2_y, 404, s2_h, "#FFFFFF", "#60A5FA", rx=8, sw=1.5))
    elements.append(f'<text x="{s2_x2+11}" y="{s2_y+21}" font-family="Helvetica Neue, Arial, sans-serif" font-size="12.2" font-weight="700" fill="#1E3A8A">2B. Biosecurity &amp; Memory Constraints (Groups G1–G3, G6)</text>')
    elements.append(bullets(s2_x2 + 11, s2_y + 40, [
        "• G1 Fixed C&D: Visit only active w ∈ W̄ (ȳ_w=1); ≤ ws_cap",
        "• G2 Memory & Cap: ρ_in=ρ·e^(−0.005d), ω_r=max 100ρ·GS ≤ ε",
        "• G2/G3 Update: ρ_out=s+(1−s)ρ_in (Thm 13); wash δ_h·ρ (Thm 14)",
        "• G3 Dirty Depot: High-risk sets z=1 (blocks unwashed return 0)",
        "• G6 Bio-Zones: Geographic zone crossings ≤ C_max_cross (=2)",
    ], fs=10.7, lh=16.8))

    s2_x3 = s2_x2 + 404 + 22
    elements.append(box(s2_x3, s2_y, 332, s2_h, "#DBEAFE", "#1D4ED8", rx=8, sw=1.8))
    elements.append(f'<text x="{s2_x3+11}" y="{s2_y+21}" font-family="Helvetica Neue, Arial, sans-serif" font-size="12.2" font-weight="700" fill="#1E3A8A">Output O2 — Skyline / Column Pool (R)</text>')
    elements.append(bullets(s2_x3 + 11, s2_y + 40, [
        "• Bitmask State: 32-bit / 64-bit / 128-bit (n ≤ 126)",
        "• Route Cost: c_r = Σ d_ij + 30 · (# C&D washes)",
        "• Peak Risk: ω_r = max R_ij(ρ_in) ≤ ε (bottleneck)",
        "• Skyline Filter (Thm 18): Dominated (c_r, ω_r)",
        "  pruned once per (mask, wcode) for all ε ≥ 0",
    ], fs=10.7, lh=16.8))

    elements.append(arrow(X0 + 376, s2_y + 63, s2_x2 - 2, s2_y + 63, "#1D4ED8", 2.2, marker="arrow-blue"))
    elements.append(arrow(s2_x2 + 404, s2_y + 63, s2_x3 - 2, s2_y + 63, "#1D4ED8", 2.2, marker="arrow-blue"))

    elements.append(arrow(X0 + 586, 442, X0 + 586, 474, "#0F766E", 2.5, marker="arrow-teal"))
    elements.append(label_tag(X0 + 602, 445, 355, 24, "Handshake O1→P2: Crisp (S, GS, δ_h, s_clean, R_ij) + Fixed ȳ_w", "#FFFFFF", "#0F766E", "#0F766E", 10.6))

    # ==========================================================================
    # ROW 4: STAGE 3 — UNIFIED THREE-TIER MULTI-SCALE PARETO ENGINES
    # ==========================================================================
    elements.append(box(X0, 694, MAIN_W, 218, "#EEF2FF", "#4338CA", rx=10, sw=2))
    elements.append(header_band(X0, 694, MAIN_W, 32, "#4338CA", "STAGE 3 (P3 → O3) — Unified Three-Tier Bi-Objective Spine: min Z_cost vs. min Ω = max ω_r x_r", "Tier 1 Exact (n≤20)  |  Tier 2 Beam SP (n=35..100)  |  Tier 3 Zero-MILP HGS-LNS (n=100..400)"))

    s3_y, s3_h = 740, 158
    t_w = 372

    # Tier 1: Exact A2-Profile & Fuzzy
    elements.append(box(X0 + 14, s3_y, t_w, s3_h, "#FFFFFF", "#4F46E5", rx=8, sw=1.7))
    elements.append(pill(X0 + 24, s3_y + 9, 126, 21, "#4338CA", "#4338CA", "TIER 1: EXACT", "#FFFFFF", 9.8))
    elements.append(f'<text x="{X0+158}" y="{s3_y+24}" font-family="Helvetica Neue, Arial, sans-serif" font-size="12.0" font-weight="700" fill="#312E81">A2-Profile &amp; Fuzzy (n ∈ {{12..20}})</text>')
    elements.append(bullets(X0 + 24, s3_y + 47, [
        "• Engine: bavrp_profile_*.cpp & bavrp_fuzzy_engine.cpp",
        "• Method: 1-pass skyline + 2^n bitmask join (0 MILPs)",
        "• Zero θ-distortion (Lean 4 Thms 16–19, 26–27)",
        "• Exp2: 14/14 Static 0.176s [223×]; 147/147 laya; XSH n=20",
        "• In-Solver TFN: 3-Cut / Cr≥0.90 (0.06% R1 MC exceed.)",
    ], fs=10.3, lh=18.2))

    # Tier 2: Beam Set-Partitioning (n=35..100)
    tB_x = X0 + 14 + t_w + 14
    elements.append(box(tB_x, s3_y, t_w, s3_h, "#FFFFFF", "#7C3AED", rx=8, sw=1.7))
    elements.append(pill(tB_x + 10, s3_y + 9, 130, 21, "#6D28D9", "#6D28D9", "TIER 2: BEAM SP", "#FFFFFF", 9.8))
    elements.append(f'<text x="{tB_x+148}" y="{s3_y+24}" font-family="Helvetica Neue, Arial, sans-serif" font-size="11.9" font-weight="700" fill="#4C1D95">A2-Beam &amp; FullSpec (n=35..100)</text>')
    elements.append(bullets(tB_x + 10, s3_y + 47, [
        "• Engines: 64-bit libbavrpbeam & 128-bit libbavrpfullspec",
        "• Method: Beam CG + 3-farm SR cuts + Cover IP (0.28% gap)",
        "• Solomon n=35,55: HV=0.8320 (p=7.35e-7), 12/12 Cost wins",
        "• 10-Seed Eq.-Budget: Deepest risk reach (min Ω = 10.89)",
        "• Full Solomon n=100 (G1–G9): 6/6 HV (0.8150) & Cost wins",
    ], fs=10.3, lh=18.2))

    # Tier 3: Zero-MILP Evo-HGS-LNS-9C (n=100..400)
    tC_x = tB_x + t_w + 14
    elements.append(box(tC_x, s3_y, t_w, s3_h, "#F5F3FF", "#6D28D9", rx=8, sw=2.0))
    elements.append(pill(tC_x + 10, s3_y + 9, 136, 21, "#5B21B6", "#5B21B6", "TIER 3: ZERO-MILP", "#FFFFFF", 9.8))
    elements.append(f'<text x="{tC_x+154}" y="{s3_y+24}" font-family="Helvetica Neue, Arial, sans-serif" font-size="11.9" font-weight="700" fill="#3B0764">Evo-HGS-LNS-9C (n=100..400)</text>')
    elements.append(bullets(tC_x + 10, s3_y + 47, [
        "• Engine: hgs_lns_9c.py + C++17 libvrp9c_fast.so (0 MILPs)",
        "• Full G1–G9 + Multi-Depot + Late-Defuzzification TFN",
        "• Operators: V_small-first CW, Regret-2, Cross-Depot VND",
        "• TestLarge30 (360 eq.-budget runs, n=100–400): 100% valid",
        "• #1 Best Cost (6066.4), n=400 HV (0.5309), 30/0/0 vs ALNS",
    ], fs=10.3, lh=18.2))

    # Split arrows Stage 2 -> Stage 3 (3 tracks)
    elements.append(path_arrow(f"M {X0+586} 660 V 676 H {X0+200} V 692", "#4338CA", 2.3, marker="arrow-indigo"))
    elements.append(arrow(X0 + 586, 660, X0 + 586, 692, "#6D28D9", 2.3, marker="arrow-purple"))
    elements.append(path_arrow(f"M {X0+586} 660 V 676 H {tC_x+186} V 692", "#5B21B6", 2.3, marker="arrow-purple"))
    elements.append(label_tag(X0 + 230, 665, 315, 21, "Handshake O2→P3: Skyline & Priced Columns (c_r, ω_r)", "#FFFFFF", "#4338CA", "#312E81", 10.4))

    # ==========================================================================
    # ROW 5: STAGE 4 — VERIFICATION, R4.3 TFN AUDIT & DISPATCH OUTPUTS
    # ==========================================================================
    elements.append(box(X0, 946, MAIN_W, 212, "#ECFDF5", "#065F46", rx=10, sw=2))
    elements.append(header_band(X0, 946, MAIN_W, 32, "#065F46", "STAGE 4 (QA → O4) — Independent Verification, Ex-Post TFN & MC Stress Audit, Decision Outputs", "Zero-Solver Audit  |  23 Lean 4 Proofs (1–19, 24–27)  |  50k × 8-Regime MC"))

    s4_y, s4_h, c4_w = 990, 154, 368
    elements.append(box(X0 + 16, s4_y, c4_w, s4_h, "#FFFFFF", "#34D399", rx=8, sw=1.5))
    elements.append(f'<text x="{X0+28}" y="{s4_y+21}" font-family="Helvetica Neue, Arial, sans-serif" font-size="12.3" font-weight="700" fill="#065F46">4A. Independent Validators &amp; Formal Proofs</text>')
    elements.append(bullets(X0 + 28, s4_y + 41, [
        "• Validators: core (6/6), n100 (10/10), 9C MD (360/360)",
        "• Differential Parity: C++/Python 800+ routes (< 1e-9)",
        "• 3-Layer Exact Check: Oracle + Arc-MILP + SP (229/229)",
        "• Formal Math: 23 Lean 4 theorems (1–19, 24–27; 0 sorry)",
        "• Equal-Budget Control: 10-seed Solomon + TestLarge30",
    ], fs=10.7, lh=18))

    x4b = X0 + 16 + c4_w + 18
    elements.append(box(x4b, s4_y, c4_w, s4_h, "#FFFBEB", "#D97706", rx=8, sw=1.8))
    elements.append(f'<text x="{x4b+12}" y="{s4_y+21}" font-family="Helvetica Neue, Arial, sans-serif" font-size="12.3" font-weight="700" fill="#92400E">4B. Ex-Post TFN &amp; 50k MC Stress (Advisor R4.3)</text>')
    elements.append(bullets(x4b + 12, s4_y + 41, [
        "• Inputs: Verified routes x_r* + retained TFN (L, M, R)",
        "• Ex-Post Audit: 3-point risk interval [Ω_L, Ω_M, Ω_R]",
        "• In-Solver Fuzzy: 3-Cut / Cr≥0.90 cuts exceedance",
        "• 50k × 8-Regime MC: 52.56% → 14.38% (0.06% on R1)",
        "• Early vs Late Audit: +0.2625 max gap at high conflict",
    ], fs=10.7, lh=18))

    x4c = x4b + c4_w + 18
    elements.append(box(x4c, s4_y, c4_w, s4_h, "#D1FAE5", "#047857", rx=8, sw=1.8))
    elements.append(f'<text x="{x4c+12}" y="{s4_y+21}" font-family="Helvetica Neue, Arial, sans-serif" font-size="12.3" font-weight="700" fill="#064E3B">Output O4 — Verified Dispatch Decisions</text>')
    elements.append(bullets(x4c + 12, s4_y + 41, [
        "• Daily Route & Multi-Trip Roster: x_r* + truck schedules",
        "• C&D Wash Detour Plan: Active station assignments",
        "• Pareto Cost–Risk Frontier: {(Z_cost*, Ω*)} (n=12..400)",
        "• Price of Biosecurity: M0 (cost-only) vs M2 (+23.7–60.3%)",
        "• Dispatch Policy: 3-regime SOP + Rolling-Horizon rerun",
    ], fs=10.7, lh=18))

    # Merge arrows Stage 3 -> Stage 4
    elements.append(path_arrow(f"M {X0+200} 912 V 928 H {X0+586} V 944", "#4338CA", 2.3, marker="arrow-indigo"))
    elements.append(arrow(X0 + 586, 912, X0 + 586, 944, "#6D28D9", 2.3, marker="arrow-purple"))
    elements.append(path_arrow(f"M {tC_x+186} 912 V 928 H {X0+586} V 944", "#5B21B6", 2.3, marker="arrow-purple"))
    elements.append(label_tag(X0 + 602, 916, 336, 22, "Handshake O3→QA: Candidate Frontiers {(Z_cost*, Ω*, x_r*)}", "#FFFFFF", "#065F46", "#065F46", 10.5))

    elements.append(arrow(X0 + 16 + c4_w, s4_y + 77, x4b - 2, s4_y + 77, "#065F46", 1.8, marker="arrow-green"))
    elements.append(arrow(x4b + c4_w, s4_y + 77, x4c - 2, s4_y + 77, "#065F46", 1.8, marker="arrow-green"))

    # ==========================================================================
    # RIGHT SIDE LANE: PARALLEL R4.3 PRE-DEFUZZIFICATION AUDIT CHANNEL
    # ==========================================================================
    RX, RW = 1344, 232
    elements.append(box(RX, 284, RW, 874, "#FFFBEB", "#D97706", rx=10, sw=2, dash="7,4"))
    elements.append(header_band(RX, 284, RW, 36, "#D97706", "R4.3 AUDIT CHANNEL", "", rx=10))

    elements.append(box(RX + 14, 336, RW - 28, 128, "#FFFFFF", "#F59E0B", rx=8, sw=1.4))
    elements.append(f'<text x="{RX+RW/2}" y="357" text-anchor="middle" font-family="Helvetica Neue, Arial, sans-serif" font-size="12" font-weight="700" fill="#92400E">Retained Fuzzy Bounds</text>')
    elements.append(bullets(RX + 24, 377, [
        "• Raw TFN Triples (L, M, R)",
        "  from Table 4.4 (s, g, Sus, δ_h)",
        "• Bypasses crisp U_α Stage 2–3",
        "• Directly resolves Dr. Chi's",
        "  warning (04/11/2026, R4.3)",
    ], fs=10.7, lh=16.5, bold_prefix=False, color="#78350F"))

    elements.append(arrow(RX + RW/2, 464, RX + RW/2, 984, "#D97706", 2.6, dash="6,4", marker="arrow-amber"))
    elements.append(box(RX + 22, 614, RW - 44, 152, "#FEF3C7", "#D97706", rx=8, sw=1.4))
    elements.append(f'<text x="{RX+RW/2}" y="636" text-anchor="middle" font-family="Helvetica Neue, Arial, sans-serif" font-size="11.5" font-weight="700" fill="#92400E">No Interval Loss</text>')
    elements.append(bullets(RX + 30, 656, [
        "Stage 2–3 optimize on crisp",
        "right α-cut U_α (α = 0.80)",
        "for ESPPRC tractability;",
        "retained TFN bounds audit",
        "every optimal route ex-post",
        "across α ∈ {0.00 .. 1.00}.",
    ], fs=10.5, lh=16.5, bold_prefix=False, color="#78350F"))

    elements.append(box(RX + 14, 990, RW - 28, 154, "#FEF3C7", "#D97706", rx=8, sw=1.6))
    elements.append(f'<text x="{RX+RW/2}" y="1012" text-anchor="middle" font-family="Helvetica Neue, Arial, sans-serif" font-size="12" font-weight="700" fill="#92400E">Ex-Post Interval Check</text>')
    elements.append(bullets(RX + 24, 1032, [
        "• Computes [Ω_L, Ω_M, Ω_R]",
        "• Reports spread (Ω_R − Ω_M)",
        "• Tests worst-case Ω_R ≤ ε",
        "• n=12 (ε=25, α=0.80):",
        "  Ω=22.61 → [10.27,19.75,36.77]",
        "• Full n=100 audited on 6/6",
    ], fs=10.5, lh=17, bold_prefix=False, color="#78350F"))

    # Stage 1 -> Right Channel & Right Channel -> Stage 4 Card 4B (cleanly below Stage 4)
    elements.append(arrow(X0 + MAIN_W, 380, RX + 12, 380, "#D97706", 2.4, dash="5,3", marker="arrow-amber"))
    elements.append(path_arrow(f"M {RX+RW/2} 1144 V 1192 H {x4b+c4_w/2} V 1147", "#D97706", 2.4, dash="6,3", marker="arrow-amber"))
    elements.append(label_tag(x4b + c4_w + 46, 1180, 310, 22, "R4.3 Ex-Post TFN Bounds (L, M, R) → Card 4B", "#FFFBEB", "#D97706", "#92400E", 10.6))

    def marker_def(mid, color):
        return (
            f'<marker id="{mid}" viewBox="0 0 10 10" refX="8.5" refY="5" '
            f'markerWidth="7" markerHeight="7" orient="auto-start-reverse">'
            f'<path d="M 0 1 L 10 5 L 0 9 z" fill="{color}"/></marker>'
        )

    defs = "\n".join([
        "<defs>",
        marker_def("arrow-slate", "#334155"),
        marker_def("arrow-blue", "#1D4ED8"),
        marker_def("arrow-teal", "#0F766E"),
        marker_def("arrow-indigo", "#4338CA"),
        marker_def("arrow-purple", "#6D28D9"),
        marker_def("arrow-green", "#065F46"),
        marker_def("arrow-amber", "#D97706"),
        "</defs>",
    ])

    svg = f'''<?xml version="1.0" encoding="UTF-8"?>
<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">
{defs}
{"".join(elements)}
</svg>
'''
    FIG_DIR.mkdir(parents=True, exist_ok=True)
    if shutil.which("rsvg-convert"):
        SVG_PATH.write_text(svg, encoding="utf-8")
        subprocess.run(
            ["rsvg-convert", "-w", "3200", "-f", "png", "-o", str(PNG_PATH), str(SVG_PATH)],
            check=True,
        )
        SVG_PATH.unlink(missing_ok=True)
    else:
        import pymupdf

        doc = pymupdf.open(stream=svg.encode("utf-8"), filetype="svg")
        pix = doc[0].get_pixmap(matrix=pymupdf.Matrix(2.0, 2.0))
        pix.save(str(PNG_PATH))
        doc.close()
    print(f"Generated {PNG_PATH} ({PNG_PATH.stat().st_size / 1024:.1f} KB)")


if __name__ == "__main__":
    main()
