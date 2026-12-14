#!/usr/bin/env python3
"""Build the thesis through a reviewable LaTeX intermediate (Markdown -> TeX -> XeLaTeX PDF / DOCX).

Pipeline:
    Markdown sources (doc/thesis/ + SSOT doc/references/references.md)
      -> output/latex/BA_VRP_Master_Thesis.tex -> XeLaTeX -> output/BA_VRP_Master_Thesis.pdf
      -> output/BA_VRP_Master_Thesis.docx (optional Pandoc DOCX with OMML equations)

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
STEM = "BA_VRP_Master_Thesis"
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
\IfFileExists{xurl.sty}{\usepackage{xurl}}{}
\IfFileExists{hyphenat.sty}{\usepackage[htt]{hyphenat}}{}
\sloppy
\emergencystretch=3em
\AtBeginEnvironment{longtable}{\scriptsize\setlength{\tabcolsep}{2.5pt}\renewcommand{\arraystretch}{0.86}}
\AtBeginEnvironment{tabular}{\scriptsize\setlength{\tabcolsep}{2.5pt}\renewcommand{\arraystretch}{0.88}}
\AtBeginEnvironment{Highlighting}{\footnotesize}
\AtBeginEnvironment{verbatim}{\footnotesize}
\pretocmd{\tableofcontents}{\pagenumbering{roman}}{}{}
\apptocmd{\tableofcontents}{\clearpage\listoftables\clearpage\listoffigures}{}{}
\graphicspath{{./}{figures/}{chapters/01_introduction/}{chapters/01_introduction/figures/}{chapters/02_related_works/}{chapters/02_related_works/figures/}{chapters/03_methodology/}{chapters/03_methodology/figures/}{chapters/04_solution_development/}{chapters/05_results/}}
\setkeys{Gin}{width=\linewidth,keepaspectratio}
""".strip()

TABLE_CAP_RE = re.compile(r"^\*{0,2}(Table\s+[A-Za-z0-9]+\.[0-9]+\.)\*{0,2}\s+(.+)$")
FIGURE_CAP_RE = re.compile(r"^\*{0,2}(Figure\s+[A-Za-z0-9]+\.[0-9]+\.)\*{0,2}\s+(.+)$")
MD_IMAGE_LINE_RE = re.compile(r"^!\[([^\]]*)\]\(([^)]+)\)$")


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


def _concise_lot_lof_body(body: str) -> str:
    cleaned = re.sub(r"\s*Source:\s+.*$", "", body.strip(), flags=re.IGNORECASE)
    cleaned = re.sub(
        r"\s*,?\s*(?:results/)?[A-Za-z0-9_./-]+\.(?:csv|json|md|py|tex)\b",
        "",
        cleaned,
    )
    cleaned = re.sub(r"\(\s*[,;]\s*", "(", cleaned)
    cleaned = re.sub(r"\s*[,;]\s*\)", ")", cleaned)
    cleaned = re.sub(r"\(\s*\)", "", cleaned)
    if ": " in cleaned:
        for m_col in re.finditer(r":\s+", cleaned):
            head = cleaned[: m_col.start()].strip()
            if len(head) >= 24 and head.count("(") == head.count(")"):
                cleaned = head
                break
    sent_match = re.match(
        r"^(.{28,}?(?<!\bet al)(?<!\bvs)(?<!\bCh)(?<!\bFig)(?<!\bEq)(?<!\bSec)(?<!\bDr)\.)\s+[A-Z]",
        cleaned,
    )
    if sent_match:
        cleaned = sent_match.group(1).strip()
    cleaned = re.sub(r"\s+", " ", cleaned).strip().rstrip(":;,")
    if cleaned and not cleaned.endswith("."):
        cleaned += "."
    return cleaned


def latex_toc_escape(text: str) -> str:
    """Produce a LaTeX-safe label for \\addcontentsline{lot/lof}."""
    cleaned = text.replace("**", "").replace("`", "")
    # Split out inline math spans so math syntax stays valid while prose specials escape.
    parts = re.split(r"(\$[^$\n]+\$)", cleaned)
    for i in range(0, len(parts), 2):
        seg = parts[i]
        seg = seg.replace("\\", r"\textbackslash{}")
        for ch, esc in (("&", r"\&"), ("%", r"\%"), ("_", r"\_"), ("#", r"\#"), ("~", r"\textasciitilde{}")):
            seg = seg.replace(ch, esc)
        parts[i] = seg
    return re.sub(r"\s+", " ", "".join(parts)).strip()


def prepare_latex_sources(destination: Path) -> list[Path]:
    """Normalize Unicode symbols, strip HTML comments, sort APA references, and switch front/main pagination."""
    destination.mkdir(parents=True, exist_ok=True)
    copied: list[Path] = []
    prose_replacements = (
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
    )
    code_replacements = (
        ("×", "x"),
        ("≤", "<="),
        ("≥", ">="),
        ("≠", "!="),
        ("→", "->"),
        ("↔", "<->"),
        ("≈", "~"),
        ("±", "+/-"),
        ("∈", "in"),
        ("∞", "inf"),
        ("α", "alpha"),
        ("ε", "eps"),
        ("δ", "delta"),
        ("Ω", "Omega"),
        ("ρ", "rho"),
        ("✓", "ok"),
        ("✔", "ok"),
    )
    token_re = re.compile(r"(\$\$[\s\S]*?\$\$|\$[^$\n]+\$|```[\s\S]*?```|`[^`\n]+`)")

    for index, source in enumerate(SOURCES, start=1):
        raw_content = (
            source.read_text(encoding="utf-8")
            .replace("<!-- pagebreak -->", "@@BA_VRP_PAGEBREAK@@")
            .replace("<!-- compact-onepage-start -->", "@@BA_VRP_COMPACT_START@@")
            .replace("<!-- compact-onepage-end -->", "@@BA_VRP_COMPACT_END@@")
        )
        content = re.sub(r"<!--[\s\S]*?-->", "", raw_content)
        if source == REFERENCES:
            ref_headings: list[str] = []
            ref_entries: list[str] = []
            for raw_ln in content.splitlines():
                s_ln = raw_ln.strip()
                if not s_ln:
                    continue
                if s_ln.startswith("#"):
                    ref_headings.append(s_ln)
                else:
                    ref_entries.append(re.sub(r"^\[\d+\]\s*", "", s_ln))
            ref_entries.sort(
                key=lambda e: e.replace("**", "").replace("*", "").replace("`", "").casefold()
            )
            content = (
                "\n\n".join(ref_headings)
                + "\n\n```{=latex}\n\\begingroup\\setlength{\\parindent}{-1.27cm}\\setlength{\\leftskip}{1.27cm}\\setlength{\\parskip}{4pt}\n```\n\n"
                + "\n\n".join(ref_entries)
                + "\n\n```{=latex}\n\\par\\endgroup\n```\n"
            )
        parts = token_re.split(content)
        for i, seg in enumerate(parts):
            if i % 2 == 0:
                for old, new in prose_replacements:
                    seg = seg.replace(old, new)
                parts[i] = seg
            elif seg.startswith("`"):
                for old, new in code_replacements:
                    seg = seg.replace(old, new)
                parts[i] = seg
        normalized = "".join(parts)

        # Inject concise LoT / LoF entries and keep images centered with their caption
        transformed_lines: list[str] = []
        for line in normalized.splitlines():
            stripped = line.strip()
            if stripped == "@@BA_VRP_PAGEBREAK@@":
                transformed_lines.append("```{=latex}\n\\clearpage\n```")
                continue
            if stripped == "@@BA_VRP_COMPACT_START@@":
                transformed_lines.append(
                    "```{=latex}\n\\begingroup\\setstretch{1.0}\\fontsize{8.5pt}{9.8pt}\\selectfont"
                    "\\setlength{\\parskip}{1.0pt}\\setlength{\\abovedisplayskip}{2.0pt}"
                    "\\setlength{\\belowdisplayskip}{2.0pt}\\setlength{\\jot}{1.0pt}\n```"
                )
                continue
            if stripped == "@@BA_VRP_COMPACT_END@@":
                transformed_lines.append("```{=latex}\n\\par\\endgroup\n```")
                continue
            img_match = MD_IMAGE_LINE_RE.match(stripped)
            if img_match:
                img_path = img_match.group(2).strip()
                transformed_lines.append(
                    f"\n```{{=latex}}\n\\begin{{center}}\n"
                    f"\\includegraphics[width=0.92\\linewidth,height=0.66\\textheight,keepaspectratio]{{{img_path}}}\n"
                    f"\\end{{center}}\\nopagebreak\n```\n"
                )
                continue
            tab_match = TABLE_CAP_RE.match(stripped)
            if tab_match:
                short_body = _concise_lot_lof_body(tab_match.group(2))
                label = latex_toc_escape(f"{tab_match.group(1)} {short_body}")
                transformed_lines.append(
                    f"```{{=latex}}\n\\addcontentsline{{lot}}{{table}}{{{label}}}\n```\n"
                    f"{line}"
                )
                continue
            fig_match = FIGURE_CAP_RE.match(stripped)
            if fig_match:
                short_body = _concise_lot_lof_body(fig_match.group(2))
                label = latex_toc_escape(f"{fig_match.group(1)} {short_body}")
                transformed_lines.append(
                    f"```{{=latex}}\n\\addcontentsline{{lof}}{{figure}}{{{label}}}\n```\n"
                    f"{line}"
                )
                continue
            transformed_lines.append(line)
        final_text = "\n".join(transformed_lines) + "\n"

        # Keep List of Abbreviations & List of Symbols compact (1-page Abbreviations target)
        if source in (ABBREVIATIONS, SYMBOLS):
            lines = final_text.splitlines()
            heading = lines[0] if lines else ""
            body = "\n".join(lines[1:])
            final_text = (
                f"{heading}\n\n"
                "```{=latex}\n\\begingroup\\setstretch{1.02}\\setlength{\\parskip}{2pt}\\vspace{-1.2em}\n```\n"
                f"{body}\n"
                "```{=latex}\n\\endgroup\n```\n"
            )

        # Switch from lowercase Roman front matter to Arabic page 1 at Chapter 1
        if source == CHAPTERS[0]:
            final_text = (
                "```{=latex}\n\\clearpage\\pagenumbering{arabic}\\setcounter{page}{1}\n```\n\n"
                + final_text
            )

        out_path = destination / f"{index:02d}_{source.name}"
        out_path.write_text(final_text, encoding="utf-8")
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
        ROOT / "chapters" / "01_introduction",
        ROOT / "chapters" / "01_introduction" / "figures",
        ROOT / "chapters" / "02_related_works",
        ROOT / "chapters" / "02_related_works" / "figures",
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
        "markdown+tex_math_dollars+tex_math_single_backslash+raw_tex+pipe_tables-implicit_figures",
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
        for suffix in (".aux", ".log", ".out", ".toc", ".lot", ".lof"):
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
