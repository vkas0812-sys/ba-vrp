#!/usr/bin/env python3
"""Generate publication-grade 500-DPI Pure Monochrome ISO 5807 System Design Flowchart (Figure 3.1).

100% synchronized with vkas0812-sys/ba-vrp:
  - Pure black-and-white monochrome (#000000 / #FFFFFF) ISO 5807 vertical portrait spine (V11-P1)
  - Fixed Active C&D Wash Stations (y_w = y_bar_w, c_fac = 0)
  - Stage 1 SVNS -> TFN -> U_0.80 / Cr >= 0.90 + Stage 2 Biosecure ESPPRC Pricer & Column Pool
  - Cascading 3-diamond regime ladder routing Tier 1A (A2-Profile 0-MILP, 55/55 QOBLIB 30.2 ms),
    Tier 1B (Baldacci Hybrid Exact n<=25, 942x RC cut), Tier 2 (128-bit A2-Beam-FullSpec n<=100),
    and Tier 3 (Zero-MILP Evo-HGS-LNS-9C + StrictDom n<=600, -6.11% cost)
  - Parallel dashed R4.3 Ex-Post TFN Bypass (Zero Interval Loss) & dotted (eps, alpha) re-price loop
  - Zero baked-in 'Figure 3.1.' caption (IEM-IU compliant: caption placed below image in Markdown/LaTeX).
"""
from pathlib import Path
import shutil
import subprocess
import tempfile

THESIS_DIR = Path(__file__).resolve().parents[1]
FIG_DIR = THESIS_DIR / "chapters" / "03_methodology" / "figures"
TEX_PATH = FIG_DIR / "fig_3_1_research_framework.tex"
PDF_PATH = FIG_DIR / "fig_3_1_research_framework.pdf"
PNG_PATH = FIG_DIR / "fig_3_1_research_framework.png"

TIKZ_SOURCE = r"""\documentclass[tikz,border=12pt]{standalone}
\usepackage[T1]{fontenc}
\usepackage{amsmath,amssymb}
\usetikzlibrary{arrows.meta,positioning,shapes.geometric,shapes.misc,calc}

\begin{document}
\begin{tikzpicture}[
  font=\sffamily\footnotesize,
  startend/.style={rounded rectangle, draw=black, fill=black, text=white, font=\bfseries\footnotesize, minimum width=2.4cm, minimum height=0.72cm, align=center},
  io/.style={trapezium, trapezium left angle=74, trapezium right angle=106, draw=black, fill=white, line width=1.1pt, inner xsep=8pt, inner ysep=6pt, align=center, minimum height=0.9cm},
  proc/.style={rectangle, rounded corners=3.5pt, draw=black, fill=white, line width=1.1pt, inner sep=7pt},
  db/.style={cylinder, shape border rotate=90, aspect=0.20, draw=black, fill=white, line width=1.1pt, inner xsep=8pt, inner ysep=6pt, minimum height=1.15cm, text width=4.4cm},
  dec/.style={diamond, aspect=2.15, draw=black, fill=white, line width=1.1pt, inner sep=2.5pt, align=center, font=\bfseries\scriptsize},
  arr/.style={-{Stealth[length=6.5pt,width=4.5pt]}, line width=1.15pt, color=black},
  darr/.style={-{Stealth[length=6.5pt,width=4.5pt]}, line width=1.25pt, dashed, color=black},
  farr/.style={-{Stealth[length=6.5pt,width=4.5pt]}, line width=1.15pt, densely dotted, color=black}
]

% ================= TOP SPINE (x = 4.6) =================
\node[startend] (start) at (4.6, 17.0) {START};
\node[io] (inp) at (4.6, 15.5) {\textbf{Exogenous Inputs}\\Fixed $\bar{y}_w$, \texttt{G1}--\texttt{G9}, SVNS $(T,I,F)$};
\node[proc, text width=6.4cm, align=center] (s1) at (4.6, 13.45) {
  \textbf{Stage 1: Epistemic Risk Fusion (SVNS $\to$ TFN)}\\
  Right cut $U_{0.80}$ or $\text{Cr}\,{\ge}\,0.90$\\
  Retain raw $(L,M,R)$ for \texttt{R4.3}
};
\node[proc, text width=6.4cm, align=center] (s2) at (4.6, 11.25) {
  \textbf{Stage 2: Biosecure ESPPRC Column Pricer}\\
  $\rho_u e^{-\lambda d}$, wash $\delta_w$, \texttt{G3} ban\\
  Route Skyline prune (Theorem~18)
};
\node[db, align=center] (pool) at (4.6, 8.55) {\textbf{Column Pool}\\$\mathcal{R}_{\text{sky}}(M,W)$};

\draw[arr] (start) -- (inp);
\draw[arr] (inp) -- (s1);
\draw[arr] (s1) -- (s2);
\draw[arr] (s2) -- (pool);

% ================= DECISION LADDER (x = 1.6 -> Tier x = 7.1) =================
\node[dec] (d1) at (1.6, 6.4) {$\Delta = 0$ or\\$n \le 16$?};
\node[dec] (d2) at (1.6, 4.4) {$17 \le n \le 25$?};
\node[dec] (d3) at (1.6, 2.4) {$35 \le n \le 100$?};

\node[proc, text width=5.2cm, align=center] (t1a) at (7.1, 6.4) {
  \textbf{Tier 1A: \texttt{A2-Profile} Exact (0-MILP Join)}\\
  \texttt{SplitMix64} + $\Delta$-prune\\
  $55/55$ QOBLIB ($30.2$\,ms)
};
\node[proc, text width=5.2cm, align=center] (t1b) at (7.1, 4.4) {
  \textbf{Tier 1B: Baldacci Hybrid Exact ($n{\le}25$)}\\
  LP RC-cut ($942\times$) + Gurobi SP\\
  $12/12$ ($n{\le}24$), exact to $n{=}25$
};
\node[proc, text width=5.2cm, align=center] (t2) at (7.1, 2.4) {
  \textbf{Tier 2: \texttt{A2-Beam-FullSpec} ($n{\le}100$)}\\
  128-bit Column Gen. + 3-SR Cuts\\
  $6/6$ Solomon $n{=}100$ wins
};
\node[proc, text width=5.2cm, align=center] (t3) at (7.1, 0.4) {
  \textbf{Tier 3: \texttt{Evo-HGS-LNS-9C} ($n{\le}600$)}\\
  Zero-MILP Search + \texttt{StrictDom}\\
  $-6.11\%$ cost ($\Delta\Omega{=}0$)
};

% Pool -> Ladder
\draw[arr] (pool.south) -- ++(0,-0.45) -| (d1.north);

% Ladder branches
\draw[arr] (d1.east) -- node[above, font=\scriptsize\bfseries]{Yes} (t1a.west);
\draw[arr] (d1.south) -- node[right, font=\scriptsize\bfseries]{No} (d2.north);
\draw[arr] (d2.east) -- node[above, font=\scriptsize\bfseries]{Yes} (t1b.west);
\draw[arr] (d2.south) -- node[right, font=\scriptsize\bfseries]{No} (d3.north);
\draw[arr] (d3.east) -- node[above, font=\scriptsize\bfseries]{Yes} (t2.west);
\draw[arr] (d3.south) |- node[pos=0.25, right, font=\scriptsize\bfseries]{No ($n{>}100$)} (t3.west);

% ================= BOTTOM AUDIT GATE & DISPATCH (x = 4.6) =================
\node[dec] (d_qa) at (4.6, -1.9) {Lean 4 \& \texttt{R4.3}\\$\text{Cr} \ge 0.90$ OK?};
\node[io] (outp) at (4.6, -3.9) {\textbf{Verified Dispatch Outputs}\\Multi-Trip + C\&D Roster $\bullet$ Pareto + 3-Regime SOP};
\node[startend] (endn) at (4.6, -5.5) {END};

% Right Collector Bus at x = 10.6 merging all 4 Tiers cleanly into d_qa.north
\coordinate (bus_x) at (10.6, 0);
\draw[line width=1.15pt, color=black] (t1a.east) -- (t1a.east -| bus_x) -- (t3.east -| bus_x);
\draw[line width=1.15pt, color=black] (t1b.east) -- (t1b.east -| bus_x);
\draw[line width=1.15pt, color=black] (t2.east)  -- (t2.east -| bus_x);
\draw[line width=1.15pt, color=black] (t3.east)  -- (t3.east -| bus_x);
\draw[arr] (t3.east -| bus_x) -- (10.6, -0.72) -| (d_qa.north);

\draw[arr] (d_qa.south) -- node[right, font=\scriptsize\bfseries]{Yes} (outp.north);
\draw[arr] (outp.south) -- (endn.north);

% ================= LEFT GUTTER: R4.3 EX-POST BYPASS (Dashed Monochrome) =================
\draw[darr] (s1.west) -| (-1.45, 5.5) |- (d_qa.west);
\node[rotate=90, fill=white, draw=black, dashed, rounded corners=3pt, line width=1.0pt, inner sep=5pt, font=\scriptsize\bfseries, text=black] at (-1.45, 5.5) {\texttt{R4.3} Parallel Bypass: Retained Raw TFN $(L,M,R)$ [Zero Interval Loss]};

% ================= RIGHT OUTER GUTTER: AUDIT FAIL FEEDBACK (Dotted Monochrome) =================
\draw[farr] (d_qa.east) -| (11.9, 4.5) |- (s2.east);
\node[rotate=90, fill=white, draw=black, line width=0.75pt, rounded corners=2pt, inner sep=4pt, font=\scriptsize\bfseries, text=black] at (11.9, 4.5) {No: Tighten $(\varepsilon,\alpha)$ / Re-price};

\end{tikzpicture}
\end{document}
"""


def main() -> None:
    FIG_DIR.mkdir(parents=True, exist_ok=True)
    TEX_PATH.write_text(TIKZ_SOURCE, encoding="utf-8")

    pdflatex = shutil.which("pdflatex") or "/Library/TeX/texbin/pdflatex"
    pdftoppm = shutil.which("pdftoppm") or "/opt/homebrew/bin/pdftoppm"

    with tempfile.TemporaryDirectory() as tmpdir:
        tmp = Path(tmpdir)
        tmp_tex = tmp / "fig_3_1_research_framework.tex"
        tmp_tex.write_text(TIKZ_SOURCE, encoding="utf-8")
        subprocess.run(
            [pdflatex, "-interaction=nonstopmode", str(tmp_tex)],
            cwd=tmp,
            check=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
        )
        tmp_pdf = tmp / "fig_3_1_research_framework.pdf"
        shutil.copy2(tmp_pdf, PDF_PATH)
        out_prefix = tmp / "fig_3_1_research_framework"
        subprocess.run(
            [pdftoppm, "-png", "-gray", "-r", "500", "-singlefile", str(tmp_pdf), str(out_prefix)],
            cwd=tmp,
            check=True,
        )
        shutil.copy2(tmp / "fig_3_1_research_framework.png", PNG_PATH)

    print(f"Wrote {TEX_PATH}")
    print(f"Wrote {PDF_PATH}")
    print(f"Wrote {PNG_PATH}")


if __name__ == "__main__":
    main()
