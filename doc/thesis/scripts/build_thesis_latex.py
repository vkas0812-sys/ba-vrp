#!/usr/bin/env python3
"""Build the thesis through a reviewable LaTeX intermediate (Markdown -> TeX -> XeLaTeX PDF / DOCX).

Pipeline:
    Markdown sources (doc/thesis/ + SSOT doc/references/references.md)
      -> output/latex/BA_VRP_IEM_Proposal.tex -> XeLaTeX -> output/BA_VRP_IEM_Proposal.pdf
      -> output/BA_VRP_IEM_Proposal.docx (optional Pandoc DOCX with OMML equations)

Markdown files remain the single editable thesis source. Generated TeX, PDF, and DOCX
in `doc/thesis/output/` must not be edited by hand.
"""

from __future__ import annotations

import argparse
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET


ROOT = Path(__file__).resolve().parents[1]
TEMPLATE = ROOT / "templates" / "Thesis_format_template.docx"
OUTPUT = ROOT / "output"
LATEX_OUTPUT = OUTPUT / "latex"
STEM = "BA_VRP_IEM_Proposal"
COVER_YAML = ROOT / "front_matter" / "cover.yaml"
ABSTRACT = ROOT / "front_matter" / "abstract.md"
ABBREVIATIONS = ROOT / "front_matter" / "abbreviations.md"
SYMBOLS = ROOT / "front_matter" / "symbols.md"
CHAPTERS = (
    ROOT / "chapters" / "01_introduction" / "chapter_01_introduction.md",
    ROOT / "chapters" / "02_related_works" / "chapter_02_related_works.md",
    ROOT / "chapters" / "03_methodology" / "chapter_03_methodology.md",
    ROOT / "chapters" / "04_solution_development" / "chapter_04_solution_development.md",
    ROOT / "chapters" / "05_results" / "chapter_05_results.md",
    ROOT / "chapters" / "06_conclusions" / "chapter_06_conclusions.md",
)
# SSOT references.md generated from doc/references/references.bib via build_ref_views.py
REFERENCES = ROOT.parent / "references" / "references.md"
APPENDIX = ROOT / "appendices" / "appendix.md"
FRONT_EXTRA = tuple(p for p in (ABBREVIATIONS, SYMBOLS) if p.is_file())
SOURCES = (ABSTRACT,) + FRONT_EXTRA + CHAPTERS + (REFERENCES, APPENDIX)

WORD_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
ET.register_namespace("w", WORD_NS)

LATEX_HEADER = r"""
\usepackage{booktabs}
\usepackage{longtable}
\usepackage{array}
\usepackage{multirow}
\usepackage{threeparttable}
\usepackage{amsmath,amssymb}
\usepackage{graphicx}
\usepackage{float}
\usepackage{xcolor}
\usepackage{microtype}
\usepackage{etoolbox}
\IfFileExists{fontsize.sty}{\usepackage[fontsize=13pt]{fontsize}}{}
\AtBeginEnvironment{longtable}{\scriptsize\setlength{\tabcolsep}{2.5pt}}
\AtBeginEnvironment{tabular}{\scriptsize\setlength{\tabcolsep}{2.5pt}}
\graphicspath{{./}{figures/}{chapters/03_methodology/}{chapters/03_methodology/figures/}{chapters/04_solution_development/}{chapters/05_results/}}
\setkeys{Gin}{width=\linewidth,keepaspectratio}
""".strip()


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--check",
        action="store_true",
        help="Validate prerequisites and Markdown sources without generating files.",
    )
    parser.add_argument(
        "--keep-tex-work",
        action="store_true",
        help="Keep XeLaTeX auxiliary files inside output/latex/.",
    )
    parser.add_argument(
        "--pdf-only",
        action="store_true",
        help="Build canonical TeX and PDF only; leave the IU DOCX untouched.",
    )
    return parser.parse_args()


def require(command: str) -> str:
    executable = shutil.which(command)
    if not executable:
        raise RuntimeError(f"Required executable not found on PATH: {command}")
    return executable


def load_cover_yaml() -> dict[str, str]:
    data: dict[str, str] = {}
    if not COVER_YAML.is_file():
        return data
    for raw in COVER_YAML.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or ":" not in line:
            continue
        k, v = line.split(":", 1)
        data[k.strip()] = v.strip().strip('"').strip("'").replace(r"\n", " — ")
    return data


def detect_serif_font() -> str:
    """Pick Times New Roman if available, else Liberation Serif / DejaVu Serif."""
    fc_list = shutil.which("fc-list")
    if fc_list:
        out = subprocess.run([fc_list, ":", "family"], text=True, capture_output=True).stdout
        families = {line.strip() for line in out.splitlines()}
        for candidate in ("Times New Roman", "Liberation Serif", "TeX Gyre Termes", "DejaVu Serif"):
            if any(candidate.lower() in f.lower() for f in families):
                return candidate
    return "DejaVu Serif"


def validate_sources() -> list[str]:
    issues: list[str] = []
    if not TEMPLATE.is_file():
        issues.append(f"Word reference template not found: {TEMPLATE}")
    for source in SOURCES:
        if not source.is_file():
            issues.append(f"Thesis source not found: {source}")
        elif not source.read_text(encoding="utf-8").lstrip().startswith("# "):
            issues.append(f"Source must begin with one '# ' heading: {source}")
    return issues


def run(command: list[str], *, cwd: Path) -> None:
    completed = subprocess.run(command, cwd=cwd, text=True, capture_output=True)
    if completed.returncode:
        details = completed.stderr.strip() or completed.stdout.strip() or "No tool output."
        raise RuntimeError(f"Command failed:\n{' '.join(command)}\n\n{details}")


def remove_template_heading_numbering(docx_path: Path) -> None:
    styles_member = "word/styles.xml"
    temporary_path = docx_path.with_suffix(".numbering-fixed.docx")
    style_ids = {f"Heading{level}" for level in range(1, 10)}

    with zipfile.ZipFile(docx_path, "r") as source, zipfile.ZipFile(
        temporary_path, "w", compression=zipfile.ZIP_DEFLATED
    ) as destination:
        for member in source.infolist():
            payload = source.read(member.filename)
            if member.filename == styles_member:
                root = ET.fromstring(payload)
                for style in root.findall(f"{{{WORD_NS}}}style"):
                    if style.get(f"{{{WORD_NS}}}styleId") not in style_ids:
                        continue
                    paragraph_properties = style.find(f"{{{WORD_NS}}}pPr")
                    if paragraph_properties is None:
                        continue
                    for numbering in paragraph_properties.findall(f"{{{WORD_NS}}}numPr"):
                        paragraph_properties.remove(numbering)
                payload = ET.tostring(root, encoding="utf-8", xml_declaration=True)
            destination.writestr(member, payload)
    temporary_path.replace(docx_path)


def prepare_latex_sources(destination: Path) -> list[Path]:
    """Normalize Unicode symbols (e.g., ✓, ≥, ≤, ×, ±) so XeLaTeX compiles cleanly across all serif fonts."""
    destination.mkdir(parents=True, exist_ok=True)
    copied: list[Path] = []
    replacements = (
        ("✓", r"$\checkmark$"),
        ("✔", r"$\checkmark$"),
        ("≤", r"$\le$"),
        ("≥", r"$\ge$"),
        ("≠", r"$\ne$"),
        ("×", r"$\times$"),
        ("±", r"$\pm$"),
        ("→", r"$\rightarrow$"),
        ("↔", r"$\leftrightarrow$"),
        ("≈", r"$\approx$"),
        ("∈", r"$\in$"),
        ("∞", r"$\infty$"),
        ("α", r"$\alpha$"),
        ("ε", r"$\varepsilon$"),
        ("δ", r"$\delta$"),
        ("Ω", r"$\Omega$"),
        ("ρ", r"$\rho$"),
        ("≥", r"$\ge$"),
    )
    for index, source in enumerate(SOURCES, start=1):
        content = source.read_text(encoding="utf-8")
        # Only replace outside $...$ math spans? Simple safe replacement for checkmark/arrows/operators:
        # Preserve math blocks untouched to avoid double-$ nesting.
        parts = re.split(r"(\$\$[\s\S]*?\$\$|\$[^$\n]+\$)", content)
        for i in range(0, len(parts), 2):
            seg = parts[i]
            for old, new in replacements:
                seg = seg.replace(old, new)
            parts[i] = seg
        out_path = destination / f"{index:02d}_{source.name}"
        out_path.write_text("".join(parts), encoding="utf-8")
        copied.append(out_path)
    return copied


def write_docx_ready_sources(destination: Path) -> list[Path]:
    destination.mkdir(parents=True, exist_ok=True)
    copied_sources: list[Path] = []
    for index, source in enumerate(SOURCES, start=1):
        content = source.read_text(encoding="utf-8")
        content = re.sub(r"\\tag\{([^{}]+)\}", r"\\qquad (\1)", content)
        copied = destination / f"{index:02d}_{source.name}"
        copied.write_text(content, encoding="utf-8")
        copied_sources.append(copied)
    return copied_sources


def resource_paths() -> str:
    dirs = [
        ROOT,
        ROOT / "figures",
        ROOT / "chapters" / "03_methodology",
        ROOT / "chapters" / "04_solution_development",
        ROOT / "chapters" / "05_results",
        ROOT.parent / "references",
    ]
    return ":".join(str(d) for d in dirs)


def pandoc_base(pandoc: str) -> list[str]:
    return [
        pandoc,
        "--from",
        "markdown+tex_math_dollars+tex_math_single_backslash+raw_tex+pipe_tables",
        "--standalone",
        "--top-level-division=chapter",
        "--toc",
        "--toc-depth=3",
        "--resource-path",
        resource_paths(),
    ]


def main() -> int:
    args = parse_args()
    issues = validate_sources()
    if issues:
        print("Source validation failed:", file=sys.stderr)
        for issue in issues:
            print(f"- {issue}", file=sys.stderr)
        return 2

    try:
        pandoc = require("pandoc")
        xelatex = require("xelatex")
    except RuntimeError as error:
        print(error, file=sys.stderr)
        return 2

    print(f"Validated {len(SOURCES)} Markdown sources and required build tools.")
    if args.check:
        return 0

    OUTPUT.mkdir(parents=True, exist_ok=True)
    LATEX_OUTPUT.mkdir(parents=True, exist_ok=True)
    tex_path = LATEX_OUTPUT / f"{STEM}.tex"
    pdf_path = OUTPUT / f"{STEM}.pdf"
    docx_path = OUTPUT / f"{STEM}.docx"
    cover = load_cover_yaml()
    serif_font = detect_serif_font()

    # Step 1: Markdown -> canonical, human-reviewable TeX.
    with tempfile.TemporaryDirectory(prefix="ba-vrp-tex-md-") as tmp_dir:
        tmp = Path(tmp_dir)
        header_file = tmp / "iem_header.tex"
        header_file.write_text(LATEX_HEADER + "\n", encoding="utf-8")
        tex_sources = prepare_latex_sources(tmp / "src")
        cmd = (
            pandoc_base(pandoc)
            + [str(source) for source in tex_sources]
            + [
                "--to",
                "latex",
                "--include-in-header",
                str(header_file),
                "-V",
                "documentclass=report",
                "-V",
                "papersize=a4",
                "-V",
                "fontsize=12pt",
                "-V",
                "geometry:top=2.5cm,left=3.0cm,right=2.0cm,bottom=2.5cm",
                "-V",
                f"mainfont={serif_font}",
                "-V",
                "linestretch=1.5",
                "-M",
                f"title={cover.get('title', 'BA-VRP Thesis')}",
                "-M",
                f"author={cover.get('student', '')} ({cover.get('student_id', '')}) — Advisor: {cover.get('advisor', '')}",
                "-M",
                f"date={cover.get('place_and_date', '')}",
                "--output",
                str(tex_path),
            ]
        )
        run(cmd, cwd=ROOT)

    # Step 2a: TeX -> PDF. Run twice so the TOC and cross-references settle.
    latex_command = [
        xelatex,
        "-interaction=nonstopmode",
        "-halt-on-error",
        "-output-directory",
        str(LATEX_OUTPUT),
        str(tex_path),
    ]
    run(latex_command, cwd=ROOT)
    run(latex_command, cwd=ROOT)
    compiled_pdf = LATEX_OUTPUT / f"{STEM}.pdf"
    if not compiled_pdf.is_file():
        raise RuntimeError(f"XeLaTeX finished without producing {compiled_pdf}")
    shutil.copy2(compiled_pdf, pdf_path)

    if args.pdf_only:
        print(f"Built TeX: {tex_path}")
        print(f"Built PDF: {pdf_path}")
        return 0

    # Step 2b: Markdown -> DOCX from the same source set.
    with tempfile.TemporaryDirectory(prefix="ba-vrp-docx-md-") as temporary_directory:
        docx_sources = write_docx_ready_sources(Path(temporary_directory))
        run(
            pandoc_base(pandoc)
            + [str(source) for source in docx_sources]
            + [
                "--to",
                "docx",
                "--reference-doc",
                str(TEMPLATE),
                "--output",
                str(docx_path),
            ],
            cwd=ROOT,
        )
    remove_template_heading_numbering(docx_path)

    if not args.keep_tex_work:
        for suffix in (".aux", ".log", ".out", ".toc"):
            (LATEX_OUTPUT / f"{STEM}{suffix}").unlink(missing_ok=True)

    print(f"Built TeX: {tex_path}")
    print(f"Built PDF: {pdf_path}")
    print(f"Built DOCX: {docx_path}")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except RuntimeError as error:
        print(error, file=sys.stderr)
        raise SystemExit(1)
