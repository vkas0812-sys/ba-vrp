#!/usr/bin/env python3
"""Build IU-format DOCX, Word-exported IU PDF, and canonical LaTeX/PDF from Markdown sources.

Usage:
    python3 scripts/build_thesis.py
    python3 scripts/build_thesis.py --check
    python3 scripts/build_thesis.py --title "Your thesis title" --student "Name"

The builder preserves the IEM template's OOXML styles and constructs an exact
three-section IEM-IU (03/2023) document structure:
  - Section 0 (Unnumbered): Front Cover (Appendix A), Inside Cover (Appendix B),
    and Approval Letter (Appendix C) — strictly 1 page each, unnumbered.
  - Section 1 (Lowercase Roman i, ii, iii...): Abstract + Keywords (1 page, i),
    Acknowledgements (ii), Table of Contents, List of Tables, List of Figures,
    List of Abbreviations (1 page), and List of Symbols (1 page).
  - Section 2 (Arabic 1, 2, 3...): Chapters 1–6 (printing 1 on Chapter 1's opening
    page), alphabetically sorted APA References, and Appendices.

Display math ($$...$$) and inline math ($...$) are converted to native Word
equations (OMML) via Pandoc. When Microsoft Word is available, all fields are
repaginated, updated twice, saved back into the DOCX, and exported directly to
the matching IU Word PDF from the same saved state.
"""

from __future__ import annotations

import argparse
import math
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import textwrap
import zipfile
from copy import deepcopy
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Iterator

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.style import WD_STYLE_TYPE
from docx.enum.table import WD_ALIGN_VERTICAL, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK, WD_TAB_ALIGNMENT, WD_TAB_LEADER
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Cm, Pt, RGBColor
from lxml import etree


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_TEMPLATE = ROOT / "templates" / "Thesis_format_template.docx"
DEFAULT_OUTPUT = ROOT / "output" / "BA_VRP_Master_Thesis.docx"
IU_CREST_PNG = ROOT / "figures" / "iu_crest_hires.png"
ABSTRACT = ROOT / "front_matter" / "abstract.md"
ACKNOWLEDGEMENTS = ROOT / "front_matter" / "acknowledgements.md"
ABBREVIATIONS = ROOT / "front_matter" / "abbreviations.md"
SYMBOLS = ROOT / "front_matter" / "symbols.md"
COVER_YAML = ROOT / "front_matter" / "cover.yaml"
CHAPTERS = (
    ROOT / "chapters" / "01_introduction" / "chapter_01_introduction.md",
    ROOT / "chapters" / "02_related_works" / "chapter_02_related_works.md",
    ROOT / "chapters" / "03_methodology" / "chapter_03_methodology.md",
    ROOT / "chapters" / "04_solution_development" / "chapter_04_solution_development.md",
    ROOT / "chapters" / "05_results" / "chapter_05_results.md",
    ROOT / "chapters" / "06_conclusions" / "chapter_06_conclusions.md",
)
REFERENCES = ROOT.parent / "references" / "references.md"
APPENDIX = ROOT / "appendices" / "appendix.md"
THESIS_SOURCES = (ABSTRACT,) + CHAPTERS + (REFERENCES, APPENDIX)
WORD_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
MATH_NS = "http://schemas.openxmlformats.org/officeDocument/2006/math"
MATH_NSMAP = {"w": WORD_NS, "m": MATH_NS}
INLINE_MATH_RE = re.compile(r"(?<!\$)\$(?!\$)([^$\n]+)\$(?!\$)")
TABLE_CAPTION_RE = re.compile(r"^\*{0,2}(Table\s+[A-Za-z0-9]+\.[0-9]+\.)\*{0,2}\s+(.+)$")
FIGURE_CAPTION_RE = re.compile(r"^\*{0,2}(Figure\s+[A-Za-z0-9]+\.[0-9]+\.)\*{0,2}\s+(.+)$")
IMAGE_MD_RE = re.compile(r"^!\[([^\]]*)\]\(([^)]+)\)$")
HTML_COMMENT_RE = re.compile(r"<!--[\s\S]*?-->")
TOC_TAB_CM = 16.0
PRINTABLE_WIDTH_CM = 16.0  # A4 21.0 cm - 3.0 cm left - 2.0 cm right


@dataclass(frozen=True)
class Metadata:
    title: str
    student: str
    student_id: str
    advisor: str
    dean: str
    degree: str
    place_and_date: str


@dataclass(frozen=True)
class TocEntry:
    level: int
    text: str
    bookmark: str
    key: str = ""


def load_cover_yaml() -> dict[str, str]:
    data: dict[str, str] = {}
    if not COVER_YAML.is_file():
        return data
    for raw in COVER_YAML.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or ":" not in line:
            continue
        key, value = line.split(":", 1)
        data[key.strip()] = value.strip().strip('"').replace("\\n", "\n")
    return data


def parse_args() -> argparse.Namespace:
    cover = load_cover_yaml()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--template", type=Path, default=DEFAULT_TEMPLATE)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--title", default=cover.get("title", "[THESIS TOPIC]"))
    parser.add_argument("--student", default=cover.get("student", "STUDENT FULLNAME"))
    parser.add_argument("--student-id", default=cover.get("student_id", ""))
    parser.add_argument("--advisor", default=cover.get("advisor", ""))
    parser.add_argument(
        "--dean",
        default=cover.get("dean", "Assoc. Prof. Dr. Nguyen Van Hop"),
    )
    parser.add_argument(
        "--degree",
        default=cover.get(
            "degree",
            "Master of Engineering in Logistics and Supply Chain Management",
        ),
    )
    parser.add_argument(
        "--place-and-date",
        default=cover.get("place_and_date", "Ho Chi Minh City, Vietnam\nDecember 2026"),
    )
    parser.add_argument("--check", action="store_true", help="Validate source files only.")
    parser.add_argument(
        "--no-pdf",
        action="store_true",
        help="Build only the IU DOCX; skip the canonical LaTeX/PDF branch.",
    )
    parser.add_argument(
        "--word-pdf-output",
        type=Path,
        default=None,
        help="Optional path for the PDF exported directly from Microsoft Word / LibreOffice (defaults to <output-stem>_IU_Word.pdf).",
    )
    parser.add_argument(
        "--no-word-pdf",
        action="store_true",
        help="Skip exporting the IU-formatted PDF directly from the generated DOCX.",
    )
    parser.add_argument(
        "--require-word-pdf",
        action="store_true",
        help="Force Word-based PDF export (even with --no-pdf) and fail if Word/LibreOffice export fails.",
    )
    return parser.parse_args()


def strip_html_comments(text: str) -> str:
    preserved = (
        text.replace("<!-- pagebreak -->", "@@BA_VRP_PAGEBREAK@@")
        .replace("<!-- compact-onepage-start -->", "@@BA_VRP_COMPACT_START@@")
        .replace("<!-- compact-onepage-end -->", "@@BA_VRP_COMPACT_END@@")
    )
    return HTML_COMMENT_RE.sub("", preserved)


def validate_inputs(template: Path, sources: Iterable[Path]) -> list[str]:
    issues: list[str] = []
    if not template.is_file():
        issues.append(f"Template not found: {template}")
    extra = tuple(p for p in (ACKNOWLEDGEMENTS, ABBREVIATIONS, SYMBOLS) if p.is_file())
    for source in tuple(sources) + extra:
        if not source.is_file():
            issues.append(f"Thesis source not found: {source}")
            continue
        content = strip_html_comments(source.read_text(encoding="utf-8")).strip()
        if not content.startswith("# "):
            issues.append(f"Thesis source must begin with one '# ' heading: {source}")
    return issues


def set_font(
    run,
    name: str = "Times New Roman",
    size: float | None = None,
    bold: bool | None = None,
    italic: bool | None = None,
) -> None:
    run.font.name = name
    rpr = run._element.get_or_add_rPr()
    rfonts = rpr.get_or_add_rFonts()
    rfonts.set(qn("w:ascii"), name)
    rfonts.set(qn("w:hAnsi"), name)
    rfonts.set(qn("w:cs"), name)
    if size is not None:
        run.font.size = Pt(size)
    if bold is not None:
        run.bold = bold
    if italic is not None:
        run.italic = italic
    run.font.color.rgb = RGBColor(0, 0, 0)


def configure_template_styles(document: Document) -> None:
    styles = document.styles
    for name, size in (
        ("Normal", 13),
        ("thesis-body text", 13),
        ("List Bullet", 13),
        ("List Number", 13),
        ("Heading 1", 14),
        ("Heading 2", 14),
        ("Heading 3", 14),
        ("Heading 4", 14),
    ):
        if name not in styles:
            continue
        style = styles[name]
        if style.type != WD_STYLE_TYPE.PARAGRAPH:
            continue
        style.font.name = "Times New Roman"
        rpr = style._element.get_or_add_rPr()
        rfonts = rpr.get_or_add_rFonts()
        rfonts.set(qn("w:ascii"), "Times New Roman")
        rfonts.set(qn("w:hAnsi"), "Times New Roman")
        rfonts.set(qn("w:cs"), "Times New Roman")
        style.font.size = Pt(size)
        style.font.color.rgb = RGBColor(0, 0, 0)
        if name in ("Normal", "thesis-body text"):
            style.paragraph_format.line_spacing = 1.5
            style.paragraph_format.space_before = Pt(0)
            style.paragraph_format.space_after = Pt(6)
    strip_heading_list_numbering(document)


def strip_heading_list_numbering(document: Document) -> None:
    """Drop IU template list labels from Heading 1–9; keep the built-in styles."""
    for style in document.styles.element.findall(qn("w:style")):
        style_id = style.get(qn("w:styleId")) or ""
        if not style_id.startswith("Heading"):
            continue
        paragraph_properties = style.find(qn("w:pPr"))
        if paragraph_properties is None:
            continue
        for numbering in paragraph_properties.findall(qn("w:numPr")):
            paragraph_properties.remove(numbering)


def heading_style_name(document: Document, level: int) -> str:
    name = f"Heading {min(max(level, 1), 9)}"
    if name in document.styles:
        return name
    return body_style_name(document)


def clear_paragraph_numbering(paragraph) -> None:
    properties = paragraph._p.get_or_add_pPr()
    for numbering in properties.findall(qn("w:numPr")):
        properties.remove(numbering)


def clear_document_body(document: Document) -> None:
    body = document._element.body
    section_properties = body.sectPr
    for child in list(body):
        if child is not section_properties:
            body.remove(child)


class BookmarkRegistry:
    """Assign unique Word bookmarks so the TOC, LoT, and LoF can PAGEREF them."""

    def __init__(self, document: Document) -> None:
        self._next_id = 1

    def place(self, paragraph, name: str) -> None:
        start = OxmlElement("w:bookmarkStart")
        start.set(qn("w:id"), str(self._next_id))
        start.set(qn("w:name"), name)
        end = OxmlElement("w:bookmarkEnd")
        end.set(qn("w:id"), str(self._next_id))
        self._next_id += 1
        paragraph._p.insert(0, start)
        paragraph._p.append(end)


_SUPERSCRIPT_MAP = str.maketrans("0123456789+-=()", "⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻⁼⁽⁾")
_SUBSCRIPT_MAP = str.maketrans("0123456789+-=()", "₀₁₂₃₄₅₆₇₈₉₊₋₌₍₎")

_LATEX_MACRO_MAP: tuple[tuple[str, str], ...] = (
    (r"\varepsilon", "ε"),
    (r"\epsilon", "ϵ"),
    (r"\alpha", "α"),
    (r"\beta", "β"),
    (r"\gamma", "γ"),
    (r"\Gamma", "Γ"),
    (r"\delta", "δ"),
    (r"\Delta", "Δ"),
    (r"\theta", "θ"),
    (r"\Theta", "Θ"),
    (r"\kappa", "κ"),
    (r"\lambda", "λ"),
    (r"\Lambda", "Λ"),
    (r"\mu", "μ"),
    (r"\nu", "ν"),
    (r"\pi", "π"),
    (r"\Pi", "Π"),
    (r"\rho", "ρ"),
    (r"\sigma", "σ"),
    (r"\Sigma", "Σ"),
    (r"\tau", "τ"),
    (r"\phi", "φ"),
    (r"\Phi", "Φ"),
    (r"\chi", "χ"),
    (r"\psi", "ψ"),
    (r"\Psi", "Ψ"),
    (r"\omega", "ω"),
    (r"\Omega", "Ω"),
    (r"\leftrightarrow", "↔"),
    (r"\Leftrightarrow", "⇔"),
    (r"\rightarrow", "→"),
    (r"\Rightarrow", "⇒"),
    (r"\leftarrow", "←"),
    (r"\mapsto", "↦"),
    (r"\to", "→"),
    (r"\times", "×"),
    (r"\cdot", "·"),
    (r"\oplus", "⊕"),
    (r"\otimes", "⊗"),
    (r"\leq", "≤"),
    (r"\geq", "≥"),
    (r"\neq", "≠"),
    (r"\le", "≤"),
    (r"\ge", "≥"),
    (r"\ne", "≠"),
    (r"\approx", "≈"),
    (r"\equiv", "≡"),
    (r"\sim", "∼"),
    (r"\pm", "±"),
    (r"\subseteq", "⊆"),
    (r"\supseteq", "⊇"),
    (r"\subset", "⊂"),
    (r"\supset", "⊃"),
    (r"\notin", "∉"),
    (r"\in", "∈"),
    (r"\cup", "∪"),
    (r"\cap", "∩"),
    (r"\setminus", "∖"),
    (r"\forall", "∀"),
    (r"\exists", "∃"),
    (r"\infty", "∞"),
    (r"\sum", "∑"),
    (r"\prod", "∏"),
    (r"\min", "min"),
    (r"\max", "max"),
    (r"\exp", "exp"),
    (r"\ln", "ln"),
    (r"\log", "log"),
    (r"\checkmark", "✓"),
    (r"\{", "{"),
    (r"\}", "}"),
    (r"\%", "%"),
    (r"\&", "&"),
    (r"\_", "_"),
    (r"\,", " "),
    (r"\;", " "),
    (r"\:", " "),
    (r"\!", ""),
    (r"\quad", " "),
    (r"\qquad", " "),
)


def latex_math_to_unicode(tex: str) -> str:
    """Convert inline TeX math to clean Unicode text with zero raw backslashes for ToC/LoT/LoF."""
    s = tex.strip()
    # Unwrap \text{...}, \mathrm{...}, \mathbf{...}, \mathit{...}, \mathsf{...}
    for _ in range(3):
        s = re.sub(r"\\(?:text|mathrm|mathbf|mathit|mathsf|mathcal|mathbb)\{([^{}]*)\}", r"\1", s)
    s = re.sub(r"\\bar\{([A-Za-z])\}", lambda m: m.group(1) + "\u0304", s)
    s = re.sub(r"\\hat\{([A-Za-z])\}", lambda m: m.group(1) + "\u0302", s)
    s = re.sub(r"\\tilde\{([A-Za-z\\]+)\}", lambda m: m.group(1) + "\u0303", s)
    s = re.sub(r"\\widetilde\{([A-Za-z\\]+)\}", lambda m: m.group(1) + "\u0303", s)
    for macro, uni in _LATEX_MACRO_MAP:
        s = re.sub(re.escape(macro) + r"(?![A-Za-z])", lambda _, u=uni: u, s)
    # Numeric/sign superscripts & subscripts -> Unicode superscripts/subscripts
    s = re.sub(
        r"\^\{([0-9+\-=()]+)\}",
        lambda m: m.group(1).translate(_SUPERSCRIPT_MAP),
        s,
    )
    s = re.sub(
        r"\^([0-9+\-*])",
        lambda m: "*" if m.group(1) == "*" else m.group(1).translate(_SUPERSCRIPT_MAP),
        s,
    )
    s = re.sub(
        r"_\{([0-9+\-=()]+)\}",
        lambda m: m.group(1).translate(_SUBSCRIPT_MAP),
        s,
    )
    s = re.sub(
        r"_([0-9])",
        lambda m: m.group(1).translate(_SUBSCRIPT_MAP),
        s,
    )
    # Textual subscripts/superscripts like \Omega_{\text{late}} -> Ω_late or Z^{\text{cost}} -> Z_cost
    s = re.sub(r"_\{([^{}]+)\}", r"_\1", s)
    s = re.sub(r"\^\{([^{}]+)\}", r"^\1", s)
    # Strip remaining formatting macros and stray backslashes/braces matching TeX grouping
    s = re.sub(r"\\(?:big|Big|bigl|bigr|Bigl|Bigr|left|right)\b", "", s)
    s = re.sub(r"\\([A-Za-z]+)", r"\1", s)
    s = s.replace("\\", "")
    return s


def toc_label(text: str) -> str:
    label = INLINE_MATH_RE.sub(lambda match: latex_math_to_unicode(match.group(1)), text)
    # Also clean any stray LaTeX macro written outside $...$
    if "\\" in label:
        label = latex_math_to_unicode(label)
    label = label.replace("**", "").replace("`", "").replace("*", "")
    return re.sub(r"\s+", " ", label).strip()


def concise_caption_label(prefix: str, body: str) -> str:
    """Build a concise 1-line List of Tables / List of Figures label without internal filenames."""
    clean_body = toc_label(body)
    # Remove trailing 'Source: ...' sentence
    clean_body = re.sub(r"\s*Source:\s+.*$", "", clean_body, flags=re.IGNORECASE)
    # Remove parenthetical or trailing clauses citing internal .csv/.json/.md/.py files
    clean_body = re.sub(
        r"\s*,?\s*(?:results/)?[A-Za-z0-9_./-]+\.(?:csv|json|md|py|tex)\b",
        "",
        clean_body,
    )
    clean_body = re.sub(r"\(\s*[,;]\s*", "(", clean_body)
    clean_body = re.sub(r"\s*[,;]\s*\)", ")", clean_body)
    clean_body = re.sub(r"\(\s*\)", "", clean_body)
    # Truncate multi-panel colon detail (e.g., ': (a) ...') only when outside parentheses
    if ": " in clean_body:
        for m_col in re.finditer(r":\s+", clean_body):
            head = clean_body[: m_col.start()].strip()
            if len(head) >= 24 and head.count("(") == head.count(")"):
                clean_body = head
                break
    # Also trim second sentence if the first sentence is already a complete descriptive title
    sent_match = re.match(
        r"^(.{28,}?(?<!\bet al)(?<!\bvs)(?<!\bCh)(?<!\bFig)(?<!\bEq)(?<!\bSec)(?<!\bDr)\.)\s+[A-Z]",
        clean_body,
    )
    if sent_match:
        clean_body = sent_match.group(1).strip()
    clean_body = re.sub(r"\s+", " ", clean_body).strip().rstrip(":;,")
    if clean_body and not clean_body.endswith("."):
        clean_body += "."
    return f"{prefix.strip()} {clean_body}".strip()


def collect_source_headings(sources: Iterable[Path]) -> list[TocEntry]:
    entries: list[TocEntry] = []
    for source in sources:
        for line in iter_markdown_lines_outside_display(source):
            heading = re.fullmatch(r"(#{1,3})\s+(.+)", line.strip())
            if heading is None:
                continue
            label = toc_label(heading.group(2))
            entries.append(
                TocEntry(
                    level=len(heading.group(1)),
                    text=label,
                    bookmark=f"TocH{len(entries) + 1:03d}",
                    key=label,
                )
            )
    return entries


def collect_table_captions(sources: Iterable[Path]) -> list[TocEntry]:
    entries: list[TocEntry] = []
    for source in sources:
        for line in iter_markdown_lines_outside_display(source):
            stripped = line.strip()
            match = TABLE_CAPTION_RE.match(stripped)
            if match is None:
                continue
            prefix = match.group(1).strip()
            label = concise_caption_label(prefix, match.group(2))
            entries.append(
                TocEntry(
                    level=1,
                    text=label,
                    bookmark=f"Tab{len(entries) + 1:03d}",
                    key=prefix,
                )
            )
    return entries


def collect_figure_captions(sources: Iterable[Path]) -> list[TocEntry]:
    entries: list[TocEntry] = []
    for source in sources:
        for line in iter_markdown_lines_outside_display(source):
            stripped = line.strip()
            match = FIGURE_CAPTION_RE.match(stripped)
            if match is None:
                continue
            prefix = match.group(1).strip()
            label = concise_caption_label(prefix, match.group(2))
            entries.append(
                TocEntry(
                    level=1,
                    text=label,
                    bookmark=f"Fig{len(entries) + 1:03d}",
                    key=prefix,
                )
            )
    return entries


def compute_docx_picture_width_cm(
    path: Path, max_w_cm: float = 15.2, max_h_cm: float = 15.4
) -> float:
    """Cap both width and height on A4 portrait pages so figure + caption stay on 1 page."""
    try:
        raw = path.read_bytes()
        if len(raw) >= 24 and raw[:8] == b"\x89PNG\r\n\x1a\n" and raw[12:16] == b"IHDR":
            w, h = struct.unpack(">II", raw[16:24])
            if w > 0 and h > 0:
                return min(max_w_cm, max_h_cm * (w / h))
    except OSError:
        pass
    return max_w_cm


def resolve_figure_path(source: Path, image_ref: str) -> Path | None:
    ref = image_ref.strip()
    for candidate in (
        source.parent / ref,
        ROOT / ref,
        ROOT / "figures" / ref,
        ROOT / "chapters" / "01_introduction" / ref,
        ROOT / "chapters" / "01_introduction" / "figures" / ref,
        ROOT / "chapters" / "02_related_works" / ref,
        ROOT / "chapters" / "02_related_works" / "figures" / ref,
        ROOT / "chapters" / "03_methodology" / ref,
        ROOT / "chapters" / "03_methodology" / "figures" / ref,
        ROOT / "chapters" / "04_solution_development" / ref,
        ROOT / "chapters" / "05_results" / ref,
    ):
        if candidate.is_file():
            return candidate
    return None


def add_front_heading(
    document: Document,
    text: str,
    bookmarks: BookmarkRegistry | None = None,
    bookmark: str | None = None,
    *,
    heading_level: int | None = None,
    space_after_pt: float = 10.0,
) -> None:
    style_name = f"Heading {heading_level}" if heading_level else "Normal"
    try:
        paragraph = document.add_paragraph(style=style_name)
    except KeyError:
        paragraph = document.add_paragraph(style="Normal")
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    paragraph.paragraph_format.space_before = Pt(0)
    paragraph.paragraph_format.space_after = Pt(space_after_pt)
    paragraph.paragraph_format.line_spacing = 1.2
    paragraph.paragraph_format.keep_with_next = True
    set_font(paragraph.add_run(text), size=14, bold=True)
    if heading_level is not None:
        clear_paragraph_numbering(paragraph)
    if bookmarks is not None and bookmark:
        bookmarks.place(paragraph, bookmark)


def add_front_list(
    document: Document,
    source: Path,
    omml: OmmlLibrary,
) -> None:
    """Render a front-matter Markdown table (Abbreviations / Symbols) compacted to 1 A4 page."""
    rows: list[list[str]] = []
    for raw in strip_html_comments(source.read_text(encoding="utf-8")).splitlines():
        stripped = raw.strip()
        if not stripped or stripped.startswith("#"):
            continue
        if is_table_row(stripped) and not is_table_separator(stripped):
            rows.append(parse_table_row(stripped))
    if not rows:
        return
    start_idx = (
        1
        if len(rows) > 1 and rows[0][0].lower() in ("abbreviation", "symbol", "notation")
        else 0
    )
    data_rows = rows[start_idx:]
    # Compact single-page formatting for both Abbreviations (38 rows) and Symbols (23 OMML rows)
    font_pt = 10.5
    line_sp = 1.00
    after_pt = 0.3
    tab_cm = 3.8
    for row in data_rows:
        key = row[0]
        desc = row[1] if len(row) > 1 else ""
        paragraph = document.add_paragraph(style=body_style_name(document))
        paragraph.paragraph_format.space_before = Pt(0)
        paragraph.paragraph_format.space_after = Pt(after_pt)
        paragraph.paragraph_format.line_spacing = line_sp
        paragraph.paragraph_format.left_indent = Cm(tab_cm)
        paragraph.paragraph_format.first_line_indent = Cm(-tab_cm)
        paragraph.paragraph_format.tab_stops.add_tab_stop(Cm(tab_cm), WD_TAB_ALIGNMENT.LEFT)
        add_inline_markdown(paragraph, key, omml, size=font_pt, bold=True)
        set_font(paragraph.add_run("\t"), size=font_pt)
        add_inline_markdown(paragraph, desc, omml, size=font_pt)


def add_bookmark_hyperlink(
    paragraph, text: str, bookmark: str, *, bold: bool = False, size_pt: float = 12.0
) -> None:
    hyperlink = OxmlElement("w:hyperlink")
    hyperlink.set(qn("w:anchor"), bookmark)
    run = OxmlElement("w:r")
    properties = OxmlElement("w:rPr")
    fonts = OxmlElement("w:rFonts")
    fonts.set(qn("w:ascii"), "Times New Roman")
    fonts.set(qn("w:hAnsi"), "Times New Roman")
    fonts.set(qn("w:cs"), "Times New Roman")
    properties.append(fonts)
    half_pts = str(int(round(size_pt * 2)))
    size = OxmlElement("w:sz")
    size.set(qn("w:val"), half_pts)
    properties.append(size)
    size_cs = OxmlElement("w:szCs")
    size_cs.set(qn("w:val"), half_pts)
    properties.append(size_cs)
    color = OxmlElement("w:color")
    color.set(qn("w:val"), "000000")
    properties.append(color)
    if bold:
        properties.append(OxmlElement("w:b"))
    run.append(properties)
    text_element = OxmlElement("w:t")
    text_element.set(qn("xml:space"), "preserve")
    text_element.text = text
    run.append(text_element)
    hyperlink.append(run)
    paragraph._p.append(hyperlink)


def add_pageref_field(paragraph, bookmark: str, *, size_pt: float = 12.0) -> None:
    run = paragraph.add_run()
    begin = OxmlElement("w:fldChar")
    begin.set(qn("w:fldCharType"), "begin")
    instruction = OxmlElement("w:instrText")
    instruction.set(qn("xml:space"), "preserve")
    instruction.text = f" PAGEREF {bookmark} \\h "
    separate = OxmlElement("w:fldChar")
    separate.set(qn("w:fldCharType"), "separate")
    placeholder = OxmlElement("w:t")
    placeholder.text = "1"
    end = OxmlElement("w:fldChar")
    end.set(qn("w:fldCharType"), "end")
    run._r.extend((begin, instruction, separate, placeholder, end))
    set_font(run, size=size_pt)


def add_leader_entry(paragraph, entry: TocEntry, *, size_pt: float = 12.0) -> None:
    paragraph.paragraph_format.space_before = Pt(0)
    paragraph.paragraph_format.space_after = Pt(2)
    paragraph.paragraph_format.line_spacing = 1.15
    paragraph.paragraph_format.right_indent = Cm(0.0)
    if entry.level == 2:
        paragraph.paragraph_format.left_indent = Cm(0.75)
    elif entry.level >= 3:
        paragraph.paragraph_format.left_indent = Cm(1.5)
    paragraph.paragraph_format.tab_stops.add_tab_stop(
        Cm(TOC_TAB_CM), WD_TAB_ALIGNMENT.RIGHT, WD_TAB_LEADER.DOTS
    )
    add_bookmark_hyperlink(
        paragraph, entry.text, entry.bookmark, bold=entry.level == 1, size_pt=size_pt
    )
    set_font(paragraph.add_run("\t"), size=size_pt)
    add_pageref_field(paragraph, entry.bookmark, size_pt=size_pt)


def parse_abstract(source: Path) -> tuple[list[str], str | None]:
    """Return abstract prose paragraphs and the optional keywords line."""
    paragraphs: list[str] = []
    keywords: str | None = None
    for raw in strip_html_comments(source.read_text(encoding="utf-8")).splitlines():
        stripped = raw.strip()
        if not stripped or stripped.startswith("#"):
            continue
        if stripped.startswith("**Keywords:**"):
            keywords = stripped[len("**Keywords:**") :].strip()
            continue
        if stripped.startswith("Keywords:"):
            keywords = stripped[len("Keywords:") :].strip()
            continue
        paragraphs.append(stripped)
    return paragraphs, keywords


def acknowledgement_body(source: Path) -> list[str]:
    """Return prose paragraphs after the Markdown Acknowledgements heading."""
    return [
        line.strip()
        for line in strip_html_comments(source.read_text(encoding="utf-8")).splitlines()
        if line.strip() and not line.startswith("#")
    ]


def add_page_break_paragraph(document: Document) -> None:
    p = document.add_paragraph(style="Normal")
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(0)
    p.paragraph_format.line_spacing = 1.0
    p.add_run().add_break(WD_BREAK.PAGE)


def _add_cover_para(
    document: Document,
    text: str,
    *,
    size: float = 13.0,
    bold: bool = False,
    align=WD_ALIGN_PARAGRAPH.CENTER,
    space_before: float = 0.0,
    space_after: float = 0.0,
    line_spacing: float = 1.25,
    left_indent_cm: float = 0.0,
):
    p = document.add_paragraph(style="Normal")
    p.alignment = align
    p.paragraph_format.space_before = Pt(space_before)
    p.paragraph_format.space_after = Pt(space_after)
    p.paragraph_format.line_spacing = line_spacing
    if left_indent_cm:
        p.paragraph_format.left_indent = Cm(left_indent_cm)
    if text:
        set_font(p.add_run(text), size=size, bold=bold)
    return p


def add_iu_cover_block(document: Document, meta: Metadata) -> None:
    """Render one official IEM-IU Cover Page (used for Appendix A Front Cover & Appendix B Inside Cover)."""
    _add_cover_para(
        document,
        "VIETNAM NATIONAL UNIVERSITY – HO CHI MINH CITY\nINTERNATIONAL UNIVERSITY",
        size=13,
        bold=True,
        space_before=0,
        space_after=4,
        line_spacing=1.25,
    )
    _add_cover_para(
        document,
        "SCHOOL OF INDUSTRIAL ENGINEERING AND MANAGEMENT",
        size=13,
        bold=True,
        space_before=0,
        space_after=18,
        line_spacing=1.25,
    )
    if IU_CREST_PNG.is_file():
        logo_p = _add_cover_para(document, "", space_before=6, space_after=18, line_spacing=1.0)
        logo_p.add_run().add_picture(str(IU_CREST_PNG), width=Cm(3.1))
    else:
        _add_cover_para(document, "", space_before=24, space_after=24)

    _add_cover_para(
        document,
        meta.title.upper(),
        size=15,
        bold=True,
        space_before=6,
        space_after=24,
        line_spacing=1.35,
    )
    _add_cover_para(
        document,
        f"Submitted in partial fulfillment of the requirements for the Degree of\n{meta.degree}",
        size=13,
        bold=False,
        space_before=0,
        space_after=34,
        line_spacing=1.35,
    )

    for label, val in (
        ("Student:", meta.student.upper()),
        ("ID:", meta.student_id.upper()),
        ("Thesis Advisor:", meta.advisor.upper()),
    ):
        if not val.strip():
            continue
        p = _add_cover_para(
            document,
            "",
            align=WD_ALIGN_PARAGRAPH.LEFT,
            space_before=0,
            space_after=6,
            line_spacing=1.25,
            left_indent_cm=2.8,
        )
        p.paragraph_format.tab_stops.add_tab_stop(Cm(6.8), WD_TAB_ALIGNMENT.LEFT)
        set_font(p.add_run(label + "\t"), size=13, bold=False)
        set_font(p.add_run(val), size=13, bold=True)

    place_lines = [ln.strip() for ln in meta.place_and_date.splitlines() if ln.strip()]
    city_line = place_lines[0] if len(place_lines) >= 2 else "Ho Chi Minh City, Vietnam"
    date_line = place_lines[-1] if place_lines else "December 2026"
    _add_cover_para(
        document,
        f"{city_line}\n{date_line}",
        size=13,
        bold=False,
        space_before=48,
        space_after=0,
        line_spacing=1.3,
    )


def add_iu_approval_block(document: Document, meta: Metadata) -> None:
    """Render official IEM-IU Approval Letter (Appendix C) strictly on 1 unnumbered page."""
    place_lines = [ln.strip() for ln in meta.place_and_date.splitlines() if ln.strip()]
    date_line = (place_lines[-1] if place_lines else "December 2026").upper()

    _add_cover_para(
        document,
        meta.title.upper(),
        size=14,
        bold=True,
        space_before=0,
        space_after=14,
        line_spacing=1.3,
    )
    _add_cover_para(document, "By", size=13, bold=False, space_after=6, line_spacing=1.15)
    _add_cover_para(
        document,
        meta.student.upper(),
        size=13,
        bold=True,
        space_after=18,
        line_spacing=1.2,
    )
    _add_cover_para(
        document,
        "Submitted in partial fulfillment of the requirements for the Degree of\n"
        f"{meta.degree}\n"
        "International University, Ho Chi Minh City\n"
        f"{date_line}",
        size=13,
        bold=False,
        space_after=34,
        line_spacing=1.35,
    )

    # Three clean signature blocks (Student, Thesis Advisor, Dean of IEM School)
    sig_blocks = (
        ("Signature of Student:", meta.student.upper(), ""),
        ("Certified by:", meta.advisor.upper(), "Thesis Advisor"),
        ("Approved by:", meta.dean.upper(), "Dean of IEM School"),
    )
    for idx, (label, person, role) in enumerate(sig_blocks):
        lbl_p = _add_cover_para(
            document,
            "",
            align=WD_ALIGN_PARAGRAPH.LEFT,
            space_before=6 if idx == 0 else 18,
            space_after=24,
            line_spacing=1.15,
            left_indent_cm=0.5,
        )
        lbl_p.paragraph_format.tab_stops.add_tab_stop(Cm(5.2), WD_TAB_ALIGNMENT.LEFT)
        lbl_p.paragraph_format.tab_stops.add_tab_stop(Cm(15.5), WD_TAB_ALIGNMENT.RIGHT)
        set_font(lbl_p.add_run(f"{label}\t"), size=13, bold=False)
        line_run = lbl_p.add_run("_" * 36)
        set_font(line_run, size=12, bold=False)

        name_p = _add_cover_para(
            document,
            person,
            size=13,
            bold=True,
            align=WD_ALIGN_PARAGRAPH.RIGHT,
            space_before=0,
            space_after=2 if role else 6,
            line_spacing=1.15,
        )
        name_p.paragraph_format.right_indent = Cm(0.5)
        if role:
            role_p = _add_cover_para(
                document,
                role,
                size=13,
                bold=False,
                align=WD_ALIGN_PARAGRAPH.RIGHT,
                space_before=0,
                space_after=6,
                line_spacing=1.15,
            )
            role_p.paragraph_format.right_indent = Cm(0.5)


def prepare_iu_template(
    document: Document,
    meta: Metadata,
    omml: OmmlLibrary,
    bookmarks: BookmarkRegistry,
    toc_entries: list[TocEntry],
    table_entries: list[TocEntry],
    figure_entries: list[TocEntry],
) -> None:
    """Construct the exact 3-section IEM-IU front matter + main-text transition."""
    clear_document_body(document)

    # SECTION 0 (Unnumbered): Page 1 Front Cover, Page 2 Inside Cover, Page 3 Approval Letter
    add_iu_cover_block(document, meta)
    add_page_break_paragraph(document)
    add_iu_cover_block(document, meta)
    add_page_break_paragraph(document)
    add_iu_approval_block(document, meta)

    # SECTION 1 (Lowercase Roman starting at i): Abstract -> Acknowledgements -> ToC -> LoT -> LoF -> LoA -> LoS
    document.add_section(WD_SECTION.NEW_PAGE)

    add_front_heading(
        document, "ABSTRACT", bookmarks, "TocAbs", heading_level=1, space_after_pt=8
    )
    abstract_paragraphs, keywords = parse_abstract(ABSTRACT)
    for idx, text in enumerate(abstract_paragraphs):
        paragraph = document.add_paragraph(style=body_style_name(document))
        paragraph.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        paragraph.paragraph_format.line_spacing = 1.22
        paragraph.paragraph_format.space_before = Pt(0)
        paragraph.paragraph_format.space_after = Pt(3)
        if idx == len(abstract_paragraphs) - 1 and keywords:
            paragraph.paragraph_format.keep_with_next = True
        add_inline_markdown(paragraph, text, omml, size=12.5)
    if keywords:
        keyword_paragraph = document.add_paragraph(style=body_style_name(document))
        keyword_paragraph.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        keyword_paragraph.paragraph_format.line_spacing = 1.22
        keyword_paragraph.paragraph_format.space_before = Pt(4)
        keyword_paragraph.paragraph_format.space_after = Pt(0)
        set_font(keyword_paragraph.add_run("Keywords: "), size=12.5, bold=True)
        add_inline_markdown(keyword_paragraph, keywords, omml, size=12.5)

    if ACKNOWLEDGEMENTS.is_file():
        add_page_break_paragraph(document)
        add_front_heading(
            document,
            "ACKNOWLEDGEMENTS",
            bookmarks,
            "TocAck",
            heading_level=1,
            space_after_pt=12,
        )
        for text in acknowledgement_body(ACKNOWLEDGEMENTS):
            paragraph = document.add_paragraph(style=body_style_name(document))
            paragraph.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
            paragraph.paragraph_format.line_spacing = 1.5
            paragraph.paragraph_format.space_before = Pt(0)
            paragraph.paragraph_format.space_after = Pt(8)
            add_inline_markdown(paragraph, text, omml, size=13)

    add_page_break_paragraph(document)
    add_front_heading(document, "TABLE OF CONTENTS", space_after_pt=10)
    for entry in toc_entries:
        toc_paragraph = document.add_paragraph(style="Normal")
        add_leader_entry(toc_paragraph, entry, size_pt=12.5)

    # IEM 03/2023 Appendices G -> H -> I1 -> I2: List of Tables BEFORE List of Figures, then Abbreviations & Symbols
    add_page_break_paragraph(document)
    add_front_heading(
        document, "LIST OF TABLES", bookmarks, "TocLoT", heading_level=1, space_after_pt=10
    )
    if table_entries:
        for entry in table_entries:
            table_paragraph = document.add_paragraph(style="Normal")
            add_leader_entry(table_paragraph, entry, size_pt=12.0)
    else:
        tables = document.add_paragraph(style=body_style_name(document))
        set_font(tables.add_run("No numbered tables are included in this manuscript."))

    add_page_break_paragraph(document)
    add_front_heading(
        document, "LIST OF FIGURES", bookmarks, "TocLoF", heading_level=1, space_after_pt=10
    )
    if figure_entries:
        for entry in figure_entries:
            fig_paragraph = document.add_paragraph(style="Normal")
            add_leader_entry(fig_paragraph, entry, size_pt=12.0)
    else:
        figures = document.add_paragraph(style=body_style_name(document))
        set_font(figures.add_run("No numbered figures are included in this manuscript."))

    if ABBREVIATIONS.is_file():
        add_page_break_paragraph(document)
        add_front_heading(
            document,
            "LIST OF ABBREVIATIONS",
            bookmarks,
            "TocLoA",
            heading_level=1,
            space_after_pt=6,
        )
        add_front_list(document, ABBREVIATIONS, omml)

    if SYMBOLS.is_file():
        add_page_break_paragraph(document)
        add_front_heading(
            document,
            "LIST OF SYMBOLS",
            bookmarks,
            "TocLoS",
            heading_level=1,
            space_after_pt=8,
        )
        add_front_list(document, SYMBOLS, omml)

    # SECTION 2 (Arabic starting at 1 on Chapter 1)
    document.add_section(WD_SECTION.NEW_PAGE)


def configure_sections_and_pagination(document: Document) -> None:
    """Configure A4 geometry, 03/2023 margins, and exact unnumbered / Roman / Arabic footers."""
    # Ensure evenAndOddHeaders is disabled so default footer applies to every page uniformly
    settings = document.settings.element
    for eo in list(settings.findall(qn("w:evenAndOddHeaders"))):
        settings.remove(eo)

    for section_index, section in enumerate(document.sections):
        section.page_width = Cm(21.0)
        section.page_height = Cm(29.7)
        section.top_margin = Cm(2.5)
        section.bottom_margin = Cm(2.5)
        section.left_margin = Cm(3.0)
        section.right_margin = Cm(2.0)
        section.header_distance = Cm(1.25)
        section.footer_distance = Cm(1.25)

        # Explicitly disable titlePg so page i (Abstract) and page 1 (Chapter 1) print their numbers
        section.different_first_page_header_footer = False
        for title_pg in list(section._sectPr.findall(qn("w:titlePg"))):
            section._sectPr.remove(title_pg)

        section_type = section._sectPr.find(qn("w:type"))
        if section_type is None:
            section_type = OxmlElement("w:type")
            section._sectPr.insert(0, section_type)
        section_type.set(qn("w:val"), "nextPage")

        section.header.is_linked_to_previous = False
        for hp in section.header.paragraphs:
            hp.clear()

        section.footer.is_linked_to_previous = False
        for fp in list(section.footer.paragraphs)[1:]:
            fp._element.getparent().remove(fp._element)
        footer_p = section.footer.paragraphs[0]
        footer_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        footer_p.paragraph_format.space_before = Pt(0)
        footer_p.paragraph_format.space_after = Pt(0)
        footer_p.clear()

        page_number_format = section._sectPr.find(qn("w:pgNumType"))
        if page_number_format is None:
            page_number_format = OxmlElement("w:pgNumType")
            section._sectPr.append(page_number_format)

        if section_index == 0:
            # Unnumbered Covers + Approval Page
            page_number_format.set(qn("w:fmt"), "decimal")
        elif section_index == 1:
            # Roman Front Matter starting at i on Abstract
            add_page_field(footer_p)
            page_number_format.set(qn("w:fmt"), "lowerRoman")
            page_number_format.set(qn("w:start"), "1")
        else:
            # Arabic Main Text starting at 1 on Chapter 1
            add_page_field(footer_p)
            page_number_format.set(qn("w:fmt"), "decimal")
            page_number_format.set(qn("w:start"), "1")


def require_pandoc() -> str:
    explicit = os.environ.get("BA_VRP_PANDOC")
    if explicit:
        candidate = Path(explicit)
        if candidate.is_file():
            return str(candidate)
        found_explicit = shutil.which(explicit)
        if found_explicit:
            return found_explicit
    found = shutil.which("pandoc")
    if not found:
        raise RuntimeError(
            "Pandoc is required to insert native Word equations (OMML). "
            "Install pandoc or set BA_VRP_PANDOC to its executable."
        )
    return found


def _split_text_math_tokens(body: str) -> str:
    """Move escaped & or % out of \\text{...} so older Pandoc texmath releases emit OMML cleanly."""
    if r"\&" not in body and r"\%" not in body:
        return rf"\text{{{body}}}"
    parts: list[str] = []
    for token in re.split(r"(\\&|\\%)", body):
        if token == r"\&":
            parts.append(r"\,\&\,")
        elif token == r"\%":
            parts.append(r"\%")
        elif token:
            parts.append(rf"\text{{{token}}}")
    return "".join(parts)


def word_math_tex(tex: str) -> str:
    """Normalize display/inline TeX for universal Pandoc -> Word OMML compatibility."""
    cleaned = textwrap.dedent(tex).strip()
    cleaned = re.sub(r"\\tag\{([^{}]+)\}", r"\\qquad (\1)", cleaned)
    cleaned = cleaned.replace(r"\Bigl(", r"\big(").replace(r"\Bigr)", r"\big)")
    cleaned = cleaned.replace(r"\bigl(", r"\big(").replace(r"\bigr)", r"\big)")
    cleaned = cleaned.replace(r"\bigl[", r"\big[").replace(r"\bigr]", r"\big]")
    cleaned = cleaned.replace(r"\tfrac", r"\frac")
    cleaned = re.sub(r"\\text\{([^{}]*)\}", lambda m: _split_text_math_tokens(m.group(1)), cleaned)
    return cleaned


def unique_tex(items: Iterable[str]) -> list[str]:
    ordered: list[str] = []
    seen: set[str] = set()
    for item in items:
        key = word_math_tex(item)
        if not key or key in seen:
            continue
        seen.add(key)
        ordered.append(key)
    return ordered


def iter_markdown_lines_outside_display(source: Path) -> Iterable[str]:
    lines = strip_html_comments(source.read_text(encoding="utf-8")).splitlines()
    index = 0
    in_fence = False
    while index < len(lines):
        stripped = lines[index].strip()
        if stripped.startswith("```"):
            in_fence = not in_fence
            index += 1
            continue
        if in_fence or stripped in (
            "@@BA_VRP_PAGEBREAK@@",
            "@@BA_VRP_COMPACT_START@@",
            "@@BA_VRP_COMPACT_END@@",
        ):
            index += 1
            continue
        if stripped == "$$":
            index += 1
            while index < len(lines) and lines[index].strip() != "$$":
                index += 1
            index += 1
            continue
        if stripped.startswith("$$") and stripped.endswith("$$") and len(stripped) > 4:
            index += 1
            continue
        yield lines[index]
        index += 1


def display_equations(sources: Iterable[Path]) -> list[str]:
    equations: list[str] = []
    for source in sources:
        lines = strip_html_comments(source.read_text(encoding="utf-8")).splitlines()
        index = 0
        in_fence = False
        while index < len(lines):
            stripped = lines[index].strip()
            if stripped.startswith("```"):
                in_fence = not in_fence
                index += 1
                continue
            if in_fence:
                index += 1
                continue
            if stripped == "$$":
                index += 1
                block: list[str] = []
                while index < len(lines) and lines[index].strip() != "$$":
                    block.append(lines[index])
                    index += 1
                equations.append("\n".join(block))
            elif stripped.startswith("$$") and stripped.endswith("$$") and len(stripped) > 4:
                equations.append(stripped[2:-2])
            index += 1
    return equations


def collect_inline_math(sources: Iterable[Path]) -> list[str]:
    fragments: list[str] = []
    for source in sources:
        for line in iter_markdown_lines_outside_display(source):
            # Ignore $ inside inline backtick code spans
            line_no_code = re.sub(r"`[^`\n]+`", " ", line)
            fragments.extend(match.group(1) for match in INLINE_MATH_RE.finditer(line_no_code))
    return fragments


class OmmlLibrary:
    """Convert thesis TeX fragments to native Word OMML via one Pandoc pass."""

    def __init__(self, displays: list[str], inlines: list[str]) -> None:
        self._tree: etree._Element | None = None
        self._display: dict[str, etree._Element] = {}
        self._inline: dict[str, etree._Element] = {}
        unique_displays = unique_tex(displays)
        unique_inlines = unique_tex(inlines)
        if not unique_displays and not unique_inlines:
            return
        self._compile(unique_displays, unique_inlines)

    def display(self, tex: str) -> etree._Element:
        key = word_math_tex(tex)
        if key not in self._display:
            raise RuntimeError(f"Missing display OMML for equation:\n{tex}")
        return deepcopy(self._display[key])

    def inline(self, tex: str) -> etree._Element:
        key = word_math_tex(tex)
        if key not in self._inline:
            fb = self._compile_single_fallback(key, is_display=False)
            if fb is None:
                raise RuntimeError(f"Missing inline OMML for fragment: ${tex}$")
            self._inline[key] = fb
        return deepcopy(self._inline[key])

    def _pandoc_version(self) -> str:
        proc = subprocess.run(
            [require_pandoc(), "--version"],
            text=True,
            capture_output=True,
        )
        return (proc.stdout or proc.stderr or "unknown").splitlines()[0]

    def _compile_single_fallback(self, tex: str, *, is_display: bool) -> etree._Element | None:
        """Retry one failed TeX fragment with conservative Pandoc-compatible macro fallbacks."""
        variants = [
            tex,
            tex.replace(r"\mathbb{I}", r"\mathbf{1}").replace(r"\!", ""),
            (
                tex.replace(r"\mathbb{I}", r"\mathbf{1}")
                .replace(r"\!", "")
                .replace(r"\big(", "(")
                .replace(r"\big)", ")")
                .replace(r"\big[", "[")
                .replace(r"\big]", "]")
            ),
        ]
        pandoc_exe = require_pandoc()
        for idx_v, cand in enumerate(variants):
            if idx_v > 0 and cand == tex:
                continue
            snippet = f"$$\n{cand}\n$$" if is_display else f"${cand}$"
            with tempfile.TemporaryDirectory(prefix="ba_vrp_omml_fb_") as td:
                workdir = Path(td)
                mp = workdir / "eq.md"
                dp = workdir / "eq.docx"
                mp.write_text(snippet + "\n", encoding="utf-8")
                comp = subprocess.run(
                    [
                        pandoc_exe,
                        str(mp),
                        "--from",
                        "markdown+tex_math_dollars",
                        "--to",
                        "docx",
                        "--output",
                        str(dp),
                    ],
                    text=True,
                    capture_output=True,
                )
                if comp.returncode or not dp.exists():
                    continue
                with zipfile.ZipFile(dp) as archive:
                    xml = archive.read("word/document.xml")
                tree = etree.fromstring(xml)
                body = tree.find("w:body", MATH_NSMAP)
                if body is None:
                    continue
                for child in body:
                    if child.tag != f"{{{WORD_NS}}}p":
                        continue
                    if is_display:
                        para = child.find("m:oMathPara", MATH_NSMAP)
                        if para is not None:
                            return para
                        math_node = child.find("m:oMath", MATH_NSMAP)
                        if math_node is not None:
                            return _wrap_display_omml(math_node)
                    else:
                        math_node = child.find("m:oMath", MATH_NSMAP)
                        if math_node is not None:
                            return math_node
        return None

    def _compile(self, displays: list[str], inlines: list[str]) -> None:
        markdown_parts: list[str] = []
        for idx, tex in enumerate(displays):
            markdown_parts.append(f"# BA_VRP_D_{idx}")
            markdown_parts.append(f"$$\n{tex}\n$$")
        for idx, tex in enumerate(inlines):
            markdown_parts.append(f"# BA_VRP_I_{idx}")
            markdown_parts.append(f"${tex}$")
        pandoc_stderr = ""
        with tempfile.TemporaryDirectory(prefix="ba_vrp_omml_") as temporary_directory:
            workdir = Path(temporary_directory)
            markdown_path = workdir / "equations.md"
            docx_path = workdir / "equations.docx"
            markdown_path.write_text("\n\n".join(markdown_parts), encoding="utf-8")
            completed = subprocess.run(
                [
                    require_pandoc(),
                    str(markdown_path),
                    "--from",
                    "markdown+tex_math_dollars",
                    "--to",
                    "docx",
                    "--output",
                    str(docx_path),
                ],
                text=True,
                capture_output=True,
            )
            pandoc_stderr = completed.stderr or ""
            if completed.returncode:
                raise RuntimeError(
                    "Pandoc failed to convert thesis mathematics to Word OMML "
                    f"({self._pandoc_version()}):\n"
                    + (completed.stderr or completed.stdout or "No Pandoc output.")
                )
            with zipfile.ZipFile(docx_path) as archive:
                xml = archive.read("word/document.xml")
        self._tree = etree.fromstring(xml)
        body = self._tree.find("w:body", MATH_NSMAP)
        if body is None:
            raise RuntimeError("Pandoc DOCX has no document body.")

        sentinel_re = re.compile(r"^BA_VRP_([DI])_(\d+)$")
        current: tuple[str, int] | None = None
        for child in body:
            if child.tag != f"{{{WORD_NS}}}p":
                continue
            heading = "".join(child.itertext()).strip()
            m_sent = sentinel_re.match(heading)
            if m_sent:
                current = (m_sent.group(1), int(m_sent.group(2)))
                continue
            if current is None:
                continue
            kind, idx = current
            if kind == "D":
                node = child.find("m:oMathPara", MATH_NSMAP)
                if node is None:
                    math_node = child.find("m:oMath", MATH_NSMAP)
                    if math_node is not None:
                        node = _wrap_display_omml(math_node)
                if node is not None:
                    self._display[displays[idx]] = node
                    current = None
            elif kind == "I":
                node = child.find("m:oMath", MATH_NSMAP)
                if node is not None:
                    self._inline[inlines[idx]] = node
                    current = None

        for idx, tex in enumerate(displays):
            if tex in self._display:
                continue
            fb = self._compile_single_fallback(tex, is_display=True)
            if fb is None:
                raise RuntimeError(
                    f"Pandoc ({self._pandoc_version()}) could not emit display OMML for D_{idx}:\n"
                    f"{tex}\nstderr: {pandoc_stderr}"
                )
            self._display[tex] = fb

        for idx, tex in enumerate(inlines):
            if tex in self._inline:
                continue
            fb = self._compile_single_fallback(tex, is_display=False)
            if fb is None:
                raise RuntimeError(
                    f"Pandoc ({self._pandoc_version()}) could not emit inline OMML for I_{idx}: ${tex}$\n"
                    f"stderr: {pandoc_stderr}"
                )
            self._inline[tex] = fb

        if len(self._display) != len(displays) or len(self._inline) != len(inlines):
            raise RuntimeError(
                f"OMML equation count mismatch ({len(self._display)}/{len(displays)} display, "
                f"{len(self._inline)}/{len(inlines)} inline)."
            )


def _wrap_display_omml(math_node: etree._Element) -> etree._Element:
    paragraph = etree.Element(f"{{{MATH_NS}}}oMathPara")
    properties = etree.SubElement(paragraph, f"{{{MATH_NS}}}oMathParaPr")
    justification = etree.SubElement(properties, f"{{{MATH_NS}}}jc")
    justification.set(f"{{{MATH_NS}}}val", "center")
    paragraph.append(deepcopy(math_node))
    return paragraph


def ensure_math_properties(document: Document) -> None:
    """Ask Word to wrap display equations cleanly instead of clipping them."""
    settings = document.settings.element
    if settings.find(qn("m:mathPr")) is not None:
        return
    math_pr = OxmlElement("m:mathPr")
    settings.append(math_pr)
    math_font = OxmlElement("m:mathFont")
    math_font.set(qn("m:val"), "Cambria Math")
    math_pr.append(math_font)
    for tag, value in (
        ("brkBin", "before"),
        ("brkBinSub", "--"),
        ("smallFrac", "0"),
        ("lMargin", "0"),
        ("rMargin", "0"),
        ("defJc", "centerGroup"),
        ("wrapIndent", "1440"),
        ("intLim", "subSup"),
        ("naryLim", "undOvr"),
    ):
        child = OxmlElement(f"m:{tag}")
        child.set(qn("m:val"), value)
        math_pr.append(child)
    math_pr.append(OxmlElement("m:dispDef"))
    math_pr.append(OxmlElement("m:wrapRight"))


def _set_omml_font_size(
    omml_node: etree._Element, pt: float, *, compact_nary: bool = False
) -> None:
    """Force explicit Word font size on OMML runs/ctrlPr and optionally use compact subSup limits."""
    half_pts = str(int(round(pt * 2)))
    if compact_nary:
        for npr in omml_node.findall(f".//{{{MATH_NS}}}naryPr"):
            lim = npr.find(f"{{{MATH_NS}}}limLoc")
            if lim is None:
                lim = etree.Element(f"{{{MATH_NS}}}limLoc")
                chr_el = npr.find(f"{{{MATH_NS}}}chr")
                insert_idx = list(npr).index(chr_el) + 1 if chr_el is not None else 0
                npr.insert(insert_idx, lim)
            lim.set(f"{{{MATH_NS}}}val", "subSup")
            grow = npr.find(f"{{{MATH_NS}}}grow")
            if grow is None:
                grow = etree.Element(f"{{{MATH_NS}}}grow")
                insert_idx = list(npr).index(lim) + 1
                npr.insert(insert_idx, grow)
            grow.set(f"{{{MATH_NS}}}val", "0")
    for mr in omml_node.findall(f".//{{{MATH_NS}}}r"):
        wrpr = mr.find(f"{{{WORD_NS}}}rPr")
        if wrpr is None:
            wrpr = etree.Element(f"{{{WORD_NS}}}rPr")
            mrpr = mr.find(f"{{{MATH_NS}}}rPr")
            insert_idx = list(mr).index(mrpr) + 1 if mrpr is not None else 0
            mr.insert(insert_idx, wrpr)
    for cpr in omml_node.findall(f".//{{{MATH_NS}}}ctrlPr"):
        if cpr.find(f"{{{WORD_NS}}}rPr") is None:
            etree.SubElement(cpr, f"{{{WORD_NS}}}rPr")
    for wrpr in omml_node.findall(f".//{{{WORD_NS}}}rPr"):
        for sz_tag in ("sz", "szCs"):
            el = wrpr.find(f"{{{WORD_NS}}}{sz_tag}")
            if el is None:
                el = etree.SubElement(wrpr, f"{{{WORD_NS}}}{sz_tag}")
            el.set(f"{{{WORD_NS}}}val", half_pts)


def add_equation_paragraph(
    document: Document, tex: str, omml: OmmlLibrary, *, compact: bool = False
) -> None:
    paragraph = document.add_paragraph(style=body_style_name(document))
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    paragraph.paragraph_format.space_before = Pt(0.0 if compact else 6)
    paragraph.paragraph_format.space_after = Pt(0.0 if compact else 6)
    paragraph.paragraph_format.line_spacing = 0.96 if compact else 1.15
    paragraph.paragraph_format.keep_together = True
    node = omml.display(tex)
    if compact:
        _set_omml_font_size(node, 8.0, compact_nary=True)
        ppr = paragraph._p.get_or_add_pPr()
        prpr = ppr.find(qn("w:rPr"))
        if prpr is None:
            prpr = OxmlElement("w:rPr")
            ppr.append(prpr)
        for sz_tag in ("w:sz", "w:szCs"):
            el = prpr.find(qn(sz_tag))
            if el is None:
                el = OxmlElement(sz_tag)
                prpr.append(el)
            el.set(qn("w:val"), "16")
    paragraph._p.append(node)


def add_inline_markdown(
    paragraph,
    text: str,
    omml: OmmlLibrary,
    *,
    size: float | None = None,
    bold: bool | None = None,
    italic: bool | None = None,
) -> None:
    """State-tracking inline parser handling nested **bold**, *italic*, `code`, and $math$ with 0 leaked delimiters."""
    text = text.replace(r"\&", "&").replace(r"\%", "%")
    base_bold = bool(bold)
    base_italic = bool(italic)
    in_bold = False
    in_italic = False
    buf: list[str] = []
    n = len(text)
    i = 0

    def flush() -> None:
        if not buf:
            return
        chunk = "".join(buf)
        buf.clear()
        run = paragraph.add_run(chunk)
        set_font(
            run,
            size=size,
            bold=(base_bold or in_bold) if (bold is not None or in_bold) else None,
            italic=(base_italic or in_italic) if (italic is not None or in_italic) else None,
        )

    while i < n:
        # 1. Inline code `...`
        if text[i] == "`":
            end_code = text.find("`", i + 1)
            if end_code != -1:
                flush()
                code_str = text[i + 1 : end_code]
                code_pt = max(8.5, (size - 1.0) if size is not None else 11.5)
                run = paragraph.add_run(code_str)
                set_font(
                    run,
                    name="Times New Roman",
                    size=size if size is not None else 13.0,
                    bold=(base_bold or in_bold) if (bold is not None or in_bold) else None,
                    italic=(base_italic or in_italic) if (italic is not None or in_italic) else None,
                )
                i = end_code + 1
                continue
            # Skip stray single backtick
            i += 1
            continue

        # 2. Inline math $...$
        if text[i] == "$" and (i + 1 < n and text[i + 1] != "$"):
            m = INLINE_MATH_RE.match(text, i)
            if m:
                flush()
                inline_node = omml.inline(m.group(1))
                if size is not None and size <= 10.0:
                    _set_omml_font_size(inline_node, size)
                paragraph._p.append(inline_node)
                i = m.end()
                continue

        # 3. Markdown link [label](url) -> render label cleanly
        if text[i] == "[":
            lm = re.match(r"\[([^\[\]]+)\]\(([^()\s]+)\)", text[i:])
            if lm:
                buf.append(lm.group(1).replace("`", "").replace("**", ""))
                i += lm.end()
                continue

        # 4. Bold toggle **
        if text[i : i + 2] == "**":
            if in_bold or text.find("**", i + 2) != -1:
                flush()
                in_bold = not in_bold
            i += 2
            continue

        # 5. Italic toggle * (only when paired, avoiding multiplication like 3 * 4)
        if text[i] == "*":
            if in_italic:
                flush()
                in_italic = False
                i += 1
                continue
            next_star = text.find("*", i + 1)
            if (
                next_star != -1
                and i + 1 < n
                and not text[i + 1].isspace()
                and text[i : i + 2] != "**"
            ):
                # Make sure closing * is a single *, not **
                k = i + 1
                found_close = False
                while k < n:
                    if text[k : k + 2] == "**":
                        k += 2
                        continue
                    if text[k] == "*" and not text[k - 1].isspace():
                        found_close = True
                        break
                    k += 1
                if found_close:
                    flush()
                    in_italic = True
                    i += 1
                    continue

        buf.append(text[i])
        i += 1

    flush()


def add_page_field(paragraph) -> None:
    run = paragraph.add_run()
    begin = OxmlElement("w:fldChar")
    begin.set(qn("w:fldCharType"), "begin")
    instruction = OxmlElement("w:instrText")
    instruction.set(qn("xml:space"), "preserve")
    instruction.text = " PAGE "
    separate = OxmlElement("w:fldChar")
    separate.set(qn("w:fldCharType"), "separate")
    placeholder = OxmlElement("w:t")
    placeholder.text = "1"
    end = OxmlElement("w:fldChar")
    end.set(qn("w:fldCharType"), "end")
    run._r.extend((begin, instruction, separate, placeholder, end))
    set_font(run, size=13)


def add_manual_heading(
    document: Document,
    text: str,
    level: int,
    omml: OmmlLibrary,
    bookmarks: BookmarkRegistry | None = None,
    bookmark: str | None = None,
    *,
    compact: bool = False,
) -> None:
    """Add a thesis heading as Word Heading 1–4 without list auto-numbering."""
    paragraph = document.add_paragraph(style=heading_style_name(document, level))
    clear_paragraph_numbering(paragraph)
    paragraph.paragraph_format.keep_with_next = True
    if level == 1:
        paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
        add_inline_markdown(paragraph, text, omml, size=14, bold=True)
        paragraph.paragraph_format.space_before = Pt(6)
        paragraph.paragraph_format.space_after = Pt(16)
    elif compact and level >= 3:
        paragraph.alignment = WD_ALIGN_PARAGRAPH.LEFT
        add_inline_markdown(paragraph, text, omml, size=10.5, bold=True, italic=True)
        paragraph.paragraph_format.space_before = Pt(0)
        paragraph.paragraph_format.space_after = Pt(1.0)
    else:
        paragraph.alignment = WD_ALIGN_PARAGRAPH.LEFT
        add_inline_markdown(
            paragraph, text, omml, size=14, bold=True, italic=(level >= 3)
        )
        paragraph.paragraph_format.space_before = Pt(10)
        paragraph.paragraph_format.space_after = Pt(5)
    if bookmarks is not None and bookmark:
        bookmarks.place(paragraph, bookmark)


def is_table_row(line: str) -> bool:
    return line.strip().startswith("|") and line.strip().endswith("|")


def parse_table_row(line: str) -> list[str]:
    inner = line.strip().strip("|")
    cells: list[str] = []
    buf: list[str] = []
    in_math = False
    i = 0
    while i < len(inner):
        ch = inner[i]
        if ch == "\\" and i + 1 < len(inner) and inner[i + 1] == "|":
            buf.append("|")
            i += 2
            continue
        if ch == "$":
            in_math = not in_math
            buf.append(ch)
        elif ch == "|" and not in_math:
            cells.append("".join(buf).strip())
            buf = []
        else:
            buf.append(ch)
        i += 1
    cells.append("".join(buf).strip())
    return cells


def is_table_separator(line: str) -> bool:
    return bool(re.fullmatch(r"\|?\s*:?-{3,}:?\s*(\|\s*:?-{3,}:?\s*)+\|?", line.strip()))


def _parse_table_alignments(sep_line: str | None, ncols: int) -> list[WD_ALIGN_PARAGRAPH]:
    if not sep_line:
        return [WD_ALIGN_PARAGRAPH.LEFT] * ncols
    raw_cols = [c.strip() for c in sep_line.strip().strip("|").split("|")]
    aligns: list[WD_ALIGN_PARAGRAPH] = []
    for idx in range(ncols):
        spec = raw_cols[idx] if idx < len(raw_cols) else ""
        if spec.startswith(":") and spec.endswith(":"):
            aligns.append(WD_ALIGN_PARAGRAPH.CENTER)
        elif spec.endswith(":"):
            aligns.append(WD_ALIGN_PARAGRAPH.RIGHT)
        else:
            aligns.append(WD_ALIGN_PARAGRAPH.LEFT)
    return aligns


def _protect_table_cell_text(text: str) -> str:
    """Keep short numeric ± expressions and short numeric ranges from breaking awkwardly across lines."""
    out = re.sub(r"(\d)\s*±\s*(\d)", "\\1\u00A0±\u00A0\\2", text)
    out = re.sub(r"(\d)\s+(ms|s|min|h|km|t|GB|GiB)\b", "\\1\u00A0\\2", out)
    out = re.sub(r"(\d)–(\d)", "\\1–\u2060\\2", out)
    return out


def _compute_column_widths_cm(
    rows: list[list[str]], ncols: int, font_pt: float, total_cm: float = PRINTABLE_WIDTH_CM
) -> list[float]:
    """Compute content-aware column widths across 16.0 cm so numbers and headers never break mid-token."""
    char_cm = font_pt * 0.0218  # average Times New Roman character width in cm
    pad_cm = 0.22  # left + right cell margins
    min_widths: list[float] = []
    weights: list[float] = []

    for col in range(ncols):
        col_texts = [
            toc_label(r[col]) if col < len(r) else ""
            for r in rows
        ]
        max_cell_chars = max((len(txt) for txt in col_texts), default=2)
        if max_cell_chars <= 3:
            # Ultra-compact checkmark/flag column (e.g. MD, HF, MT) — wide enough to keep 2-letter header on 1 line
            min_widths.append(0.80)
            weights.append(0.84)
            continue

        body_tokens = [
            tok
            for txt in col_texts[1:]
            for tok in re.split(r"[\s/]+", txt)
            if tok
        ]
        header_tokens = [
            tok for tok in re.split(r"[\s/]+", col_texts[0]) if tok
        ] if col_texts else []
        max_num_tok = max(
            (len(tok) for tok in body_tokens if any(ch.isdigit() for ch in tok) and len(tok) <= 15),
            default=0,
        )
        max_hdr_tok = min(12, max((len(tok) for tok in header_tokens), default=3))
        token_chars = max(3, max_num_tok, max_hdr_tok)
        min_w = max(0.90, token_chars * char_cm + pad_cm)

        lengths = sorted(len(txt) for txt in col_texts if txt)
        p75 = lengths[int(0.75 * (len(lengths) - 1))] if lengths else 4
        max_len = lengths[-1] if lengths else 4
        weight = max(min_w, (0.55 * math.sqrt(max(p75, 3)) + 0.20 * math.sqrt(max(max_len, 3))) * (font_pt / 10.0))
        min_widths.append(min_w)
        weights.append(weight)

    sum_min = sum(min_widths)
    if sum_min >= total_cm:
        scale = total_cm / sum_min
        return [w * scale for w in min_widths]

    extra_pool = total_cm - sum_min
    extra_weights = [max(0.05, w - mw) for w, mw in zip(weights, min_widths)]
    sum_ew = sum(extra_weights)
    return [mw + extra_pool * (ew / sum_ew) for mw, ew in zip(min_widths, extra_weights)]


def _style_word_table_ooxml(
    table, col_widths_cm: list[float], *, n_rows: int
) -> None:
    """Apply academic booktabs borders, compact cell margins, fixed widths, tblHeader, and cantSplit."""
    tbl = table._tbl
    tblPr = tbl.tblPr
    total_dxa = int(round(sum(col_widths_cm) * 566.929))

    for tag in ("w:tblW", "w:tblLayout", "w:tblCellMar", "w:tblBorders"):
        for old in list(tblPr.findall(qn(tag))):
            tblPr.remove(old)

    tblW = OxmlElement("w:tblW")
    tblW.set(qn("w:w"), str(total_dxa))
    tblW.set(qn("w:type"), "dxa")
    tblPr.append(tblW)

    tblLayout = OxmlElement("w:tblLayout")
    tblLayout.set(qn("w:type"), "fixed")
    tblPr.append(tblLayout)

    tblCellMar = parse_xml(
        f'<w:tblCellMar {nsdecls("w")}>'
        '<w:top w:w="36" w:type="dxa"/>'
        '<w:left w:w="58" w:type="dxa"/>'
        '<w:bottom w:w="36" w:type="dxa"/>'
        '<w:right w:w="58" w:type="dxa"/>'
        "</w:tblCellMar>"
    )
    tblPr.append(tblCellMar)

    # Academic booktabs-style horizontal borders (clean open vertical rules + subtle inner horizontal dividers)
    tblBorders = parse_xml(
        f'<w:tblBorders {nsdecls("w")}>'
        '<w:top w:val="single" w:sz="10" w:space="0" w:color="111111"/>'
        '<w:left w:val="none" w:sz="0" w:space="0" w:color="auto"/>'
        '<w:bottom w:val="single" w:sz="10" w:space="0" w:color="111111"/>'
        '<w:right w:val="none" w:sz="0" w:space="0" w:color="auto"/>'
        '<w:insideH w:val="single" w:sz="4" w:space="0" w:color="D0D5DD"/>'
        '<w:insideV w:val="none" w:sz="0" w:space="0" w:color="auto"/>'
        "</w:tblBorders>"
    )
    tblPr.append(tblBorders)

    # Set exact gridCol widths
    col_dxa = [max(360, int(round(w * 566.929))) for w in col_widths_cm]
    tblGrid = tbl.find(qn("w:tblGrid"))
    if tblGrid is not None:
        for old_gc in list(tblGrid.findall(qn("w:gridCol"))):
            tblGrid.remove(old_gc)
        for dxa in col_dxa:
            gc = OxmlElement("w:gridCol")
            gc.set(qn("w:w"), str(dxa))
            tblGrid.append(gc)

    for r_idx, row in enumerate(table.rows):
        trPr = row._tr.get_or_add_trPr()
        if r_idx == 0:
            if trPr.find(qn("w:tblHeader")) is None:
                trPr.append(OxmlElement("w:tblHeader"))
        if trPr.find(qn("w:cantSplit")) is None:
            trPr.append(OxmlElement("w:cantSplit"))

        for c_idx, cell in enumerate(row.cells):
            tcPr = cell._tc.get_or_add_tcPr()
            for old_w in list(tcPr.findall(qn("w:tcW"))):
                tcPr.remove(old_w)
            tcW = OxmlElement("w:tcW")
            tcW.set(qn("w:w"), str(col_dxa[min(c_idx, len(col_dxa) - 1)]))
            tcW.set(qn("w:type"), "dxa")
            tcPr.insert(0, tcW)
            cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER

            if r_idx == 0:
                shd = parse_xml(f'<w:shd {nsdecls("w")} w:fill="F2F4F7"/>')
                tcPr.append(shd)
                tcBorders = parse_xml(
                    f'<w:tcBorders {nsdecls("w")}>'
                    '<w:bottom w:val="single" w:sz="8" w:space="0" w:color="111111"/>'
                    "</w:tcBorders>"
                )
                tcPr.append(tcBorders)


def add_table(
    document: Document,
    rows: list[list[str]],
    omml: OmmlLibrary,
    *,
    sep_line: str | None = None,
) -> None:
    if not rows:
        return
    ncols = max(len(r) for r in rows)
    if ncols >= 10:
        header_pt, body_pt = 8.5, 8.5
    elif ncols >= 8:
        header_pt, body_pt = 9.0, 9.0
    elif ncols >= 6:
        header_pt, body_pt = 9.5, 9.5
    elif ncols >= 4:
        header_pt, body_pt = 10.0, 10.0
    else:
        header_pt, body_pt = 10.5, 10.5

    aligns = _parse_table_alignments(sep_line, ncols)
    col_widths_cm = _compute_column_widths_cm(rows, ncols, body_pt)

    table = document.add_table(rows=len(rows), cols=ncols)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False

    for r_idx, values in enumerate(rows):
        is_hdr = r_idx == 0
        f_pt = header_pt if is_hdr else body_pt
        row_cells = table.rows[r_idx].cells
        for col in range(ncols):
            raw_val = values[col] if col < len(values) else ""
            val = raw_val if is_hdr else _protect_table_cell_text(raw_val)
            cell = row_cells[col]
            p = cell.paragraphs[0]
            p.clear()
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER if (is_hdr and aligns[col] == WD_ALIGN_PARAGRAPH.CENTER) else aligns[col]
            p.paragraph_format.space_before = Pt(1.0)
            p.paragraph_format.space_after = Pt(1.0)
            p.paragraph_format.line_spacing = 1.06
            if is_hdr and len(rows) > 1:
                p.paragraph_format.keep_with_next = True
            add_inline_markdown(p, val, omml, size=f_pt, bold=True if is_hdr else None)

    _style_word_table_ooxml(table, col_widths_cm, n_rows=len(rows))

    # Small breathing space paragraph after table
    spacer = document.add_paragraph(style="Normal")
    spacer.paragraph_format.space_before = Pt(0)
    spacer.paragraph_format.space_after = Pt(4)
    spacer.paragraph_format.line_spacing = 1.0


def body_style_name(document: Document) -> str:
    if "thesis-body text" in document.styles:
        return "thesis-body text"
    return "Normal"


def add_code_block(
    document: Document, code_lines: list[str], *, compact: bool = False
) -> None:
    """Render a fenced code or pseudocode block inside a clean 16.0 cm bordered monospace box."""
    clean_lines = list(code_lines) if code_lines else [""]
    table = document.add_table(rows=1, cols=1)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False

    tbl = table._tbl
    tblPr = tbl.tblPr
    total_dxa = int(round(PRINTABLE_WIDTH_CM * 566.929))
    for tag in ("w:tblW", "w:tblLayout", "w:tblCellMar", "w:tblBorders"):
        for old in list(tblPr.findall(qn(tag))):
            tblPr.remove(old)

    tblW = OxmlElement("w:tblW")
    tblW.set(qn("w:w"), str(total_dxa))
    tblW.set(qn("w:type"), "dxa")
    tblPr.append(tblW)

    tblLayout = OxmlElement("w:tblLayout")
    tblLayout.set(qn("w:type"), "fixed")
    tblPr.append(tblLayout)

    tblCellMar = parse_xml(
        f'<w:tblCellMar {nsdecls("w")}>'
        '<w:top w:w="55" w:type="dxa"/>'
        '<w:left w:w="95" w:type="dxa"/>'
        '<w:bottom w:w="55" w:type="dxa"/>'
        '<w:right w:w="95" w:type="dxa"/>'
        "</w:tblCellMar>"
    )
    tblPr.append(tblCellMar)

    tblBorders = parse_xml(
        f'<w:tblBorders {nsdecls("w")}>'
        '<w:top w:val="single" w:sz="4" w:space="0" w:color="CBD5E1"/>'
        '<w:left w:val="single" w:sz="4" w:space="0" w:color="CBD5E1"/>'
        '<w:bottom w:val="single" w:sz="4" w:space="0" w:color="CBD5E1"/>'
        '<w:right w:val="single" w:sz="4" w:space="0" w:color="CBD5E1"/>'
        "</w:tblBorders>"
    )
    tblPr.append(tblBorders)

    tblGrid = tbl.find(qn("w:tblGrid"))
    if tblGrid is not None:
        for old_gc in list(tblGrid.findall(qn("w:gridCol"))):
            tblGrid.remove(old_gc)
        gc = OxmlElement("w:gridCol")
        gc.set(qn("w:w"), str(total_dxa))
        tblGrid.append(gc)

    row = table.rows[0]
    if len(clean_lines) <= 34:
        trPr = row._tr.get_or_add_trPr()
        if trPr.find(qn("w:cantSplit")) is None:
            trPr.append(OxmlElement("w:cantSplit"))

    cell = row.cells[0]
    tcPr = cell._tc.get_or_add_tcPr()
    for old_w in list(tcPr.findall(qn("w:tcW"))):
        tcPr.remove(old_w)
    tcW = OxmlElement("w:tcW")
    tcW.set(qn("w:w"), str(total_dxa))
    tcW.set(qn("w:type"), "dxa")
    tcPr.insert(0, tcW)
    tcPr.append(parse_xml(f'<w:shd {nsdecls("w")} w:fill="F8FAFC"/>'))

    font_pt = 8.0 if compact else 8.5
    line_sp = 1.02 if compact else 1.06
    for idx_ln, raw_ln in enumerate(clean_lines):
        p = cell.paragraphs[0] if idx_ln == 0 else cell.add_paragraph(style="Normal")
        p.alignment = WD_ALIGN_PARAGRAPH.LEFT
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(0)
        p.paragraph_format.line_spacing = line_sp
        p.paragraph_format.left_indent = Cm(0)
        p.paragraph_format.first_line_indent = Cm(0)
        expanded = raw_ln.replace("\t", "    ")
        leading = len(expanded) - len(expanded.lstrip(" "))
        formatted = ("\u00A0" * leading) + expanded[leading:]
        run = p.add_run(formatted if formatted else "\u00A0")
        set_font(run, name="Courier New", size=font_pt, bold=False)

    spacer = document.add_paragraph(style="Normal")
    spacer.paragraph_format.space_before = Pt(0)
    spacer.paragraph_format.space_after = Pt(2 if compact else 4)
    spacer.paragraph_format.line_spacing = 1.0


def add_list_paragraph(
    document: Document,
    text: str,
    omml: OmmlLibrary,
    *,
    numbered: bool,
    marker: str | None = None,
    compact: bool = False,
) -> None:
    paragraph = document.add_paragraph(style=body_style_name(document))
    clear_paragraph_numbering(paragraph)
    paragraph.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    paragraph.paragraph_format.left_indent = Cm(0.55 if compact else 0.85)
    paragraph.paragraph_format.first_line_indent = Cm(-0.35 if compact else -0.55)
    paragraph.paragraph_format.space_before = Pt(0)
    paragraph.paragraph_format.space_after = Pt(1.0 if compact else 3)
    paragraph.paragraph_format.line_spacing = 1.02 if compact else 1.4
    font_pt = 9.0 if compact else 13
    prefix = f"{marker} " if marker else ("1. " if numbered else "• ")
    set_font(paragraph.add_run(prefix), size=font_pt)
    add_inline_markdown(paragraph, text, omml, size=font_pt)


def _reference_sort_key(entry: str) -> str:
    cleaned = re.sub(r"^\[\d+\]\s*", "", entry.strip())
    cleaned = cleaned.replace("**", "").replace("*", "").replace("`", "")
    return cleaned.casefold()


def _add_sorted_apa_references(
    document: Document,
    lines: list[str],
    omml: OmmlLibrary,
    bookmarks: BookmarkRegistry,
    heading_entries: Iterator[TocEntry],
) -> None:
    """Render REFERENCES sorted A–Z with APA 1.27 cm hanging indent and 0 HTML comments."""
    entries: list[str] = []
    for raw in lines:
        stripped = raw.strip()
        if not stripped:
            continue
        heading = re.fullmatch(r"(#{1,4})\s+(.+)", stripped)
        if heading:
            level = len(heading.group(1))
            bookmark = None
            if level <= 3:
                entry = next(heading_entries)
                label = toc_label(heading.group(2))
                if entry.text != label:
                    raise RuntimeError(
                        f"TOC heading mismatch in REFERENCES: expected {entry.text!r}, got {label!r}"
                    )
                bookmark = entry.bookmark
            add_manual_heading(document, heading.group(2), level, omml, bookmarks, bookmark)
            continue
        # Strip numeric [1]..[40] prefix for clean alphabetical APA presentation
        cleaned_ref = re.sub(r"^\[\d+\]\s*", "", stripped)
        entries.append(cleaned_ref)

    for ref_line in sorted(entries, key=_reference_sort_key):
        paragraph = document.add_paragraph(style=body_style_name(document))
        paragraph.alignment = WD_ALIGN_PARAGRAPH.LEFT
        paragraph.paragraph_format.left_indent = Cm(1.27)
        paragraph.paragraph_format.first_line_indent = Cm(-1.27)
        paragraph.paragraph_format.space_before = Pt(0)
        paragraph.paragraph_format.space_after = Pt(5)
        paragraph.paragraph_format.line_spacing = 1.25
        add_inline_markdown(paragraph, ref_line, omml, size=12.5)


def add_markdown_chapter(
    document: Document,
    source: Path,
    omml: OmmlLibrary,
    bookmarks: BookmarkRegistry,
    heading_entries: Iterator[TocEntry],
    table_bookmarks: dict[str, str],
    figure_bookmarks: dict[str, str],
) -> None:
    lines = strip_html_comments(source.read_text(encoding="utf-8")).splitlines()
    if source == REFERENCES:
        _add_sorted_apa_references(document, lines, omml, bookmarks, heading_entries)
        return

    index = 0
    compact_mode = False
    while index < len(lines):
        line = lines[index]
        stripped = line.strip()
        if not stripped or stripped == "---":
            index += 1
            continue
        if stripped == "@@BA_VRP_PAGEBREAK@@":
            add_page_break_paragraph(document)
            index += 1
            continue
        if stripped == "@@BA_VRP_COMPACT_START@@":
            compact_mode = True
            index += 1
            continue
        if stripped == "@@BA_VRP_COMPACT_END@@":
            compact_mode = False
            index += 1
            continue
        if stripped.startswith("```"):
            index += 1
            code_block: list[str] = []
            while index < len(lines) and not lines[index].strip().startswith("```"):
                code_block.append(lines[index].rstrip("\r\n"))
                index += 1
            if index < len(lines) and lines[index].strip().startswith("```"):
                index += 1
            add_code_block(document, code_block, compact=compact_mode)
            continue
        if stripped == "$$" or stripped.startswith("$$"):
            if stripped == "$$":
                index += 1
                block: list[str] = []
                while index < len(lines) and lines[index].strip() != "$$":
                    block.append(lines[index])
                    index += 1
                if index < len(lines) and lines[index].strip() == "$$":
                    index += 1
                add_equation_paragraph(document, "\n".join(block), omml, compact=compact_mode)
                continue
            inner = stripped[2:]
            if inner.endswith("$$"):
                inner = inner[:-2]
                add_equation_paragraph(document, inner, omml, compact=compact_mode)
                index += 1
                continue
        if is_table_row(stripped):
            table_lines: list[str] = []
            while index < len(lines) and is_table_row(lines[index]):
                table_lines.append(lines[index])
                index += 1
            sep_line = next((item for item in table_lines if is_table_separator(item)), None)
            rows = [parse_table_row(item) for item in table_lines if not is_table_separator(item)]
            add_table(document, rows, omml, sep_line=sep_line)
            continue
        heading = re.fullmatch(r"(#{1,4})\s+(.+)", stripped)
        if heading:
            level = len(heading.group(1))
            bookmark = None
            if level <= 3:
                entry = next(heading_entries)
                label = toc_label(heading.group(2))
                if entry.text != label:
                    raise RuntimeError(
                        f"TOC heading mismatch in {source.name}: expected {entry.text!r}, got {label!r}"
                    )
                bookmark = entry.bookmark
            add_manual_heading(
                document, heading.group(2), level, omml, bookmarks, bookmark, compact=compact_mode
            )
            index += 1
            continue
        bullet = re.fullmatch(r"[-*]\s+(.+)", stripped)
        numbered = re.fullmatch(r"(\d+[.)])\s+(.+)", stripped)
        if bullet or numbered:
            add_list_paragraph(
                document,
                bullet.group(1) if bullet else numbered.group(2),
                omml,
                numbered=bool(numbered),
                marker=None if bullet else numbered.group(1),
                compact=compact_mode,
            )
            index += 1
            continue
        img_match = IMAGE_MD_RE.fullmatch(stripped)
        if img_match:
            resolved = resolve_figure_path(source, img_match.group(2))
            if resolved is None:
                raise RuntimeError(f"Figure asset not found for '{img_match.group(2)}' in {source}")
            fig_para = document.add_paragraph(style="Normal")
            fig_para.alignment = WD_ALIGN_PARAGRAPH.CENTER
            fig_para.paragraph_format.space_before = Pt(8)
            fig_para.paragraph_format.space_after = Pt(3)
            fig_para.paragraph_format.line_spacing = 1.0
            fig_para.paragraph_format.keep_with_next = True
            fig_para.paragraph_format.keep_together = True
            fig_para.add_run().add_picture(
                str(resolved),
                width=Cm(compute_docx_picture_width_cm(resolved)),
            )
            index += 1
            continue
        tab_cap = TABLE_CAPTION_RE.match(stripped)
        if tab_cap:
            prefix = tab_cap.group(1).strip()
            paragraph = document.add_paragraph(style=body_style_name(document))
            paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
            paragraph.paragraph_format.space_before = Pt(8)
            paragraph.paragraph_format.space_after = Pt(3)
            paragraph.paragraph_format.line_spacing = 1.18
            paragraph.paragraph_format.keep_with_next = True
            paragraph.paragraph_format.keep_together = True
            set_font(paragraph.add_run(prefix + " "), size=12.5, bold=True)
            add_inline_markdown(paragraph, tab_cap.group(2), omml, size=12.5)
            if prefix in table_bookmarks:
                bookmarks.place(paragraph, table_bookmarks[prefix])
            index += 1
            continue
        fig_cap = FIGURE_CAPTION_RE.match(stripped)
        if fig_cap:
            prefix = fig_cap.group(1).strip()
            paragraph = document.add_paragraph(style=body_style_name(document))
            paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
            paragraph.paragraph_format.space_before = Pt(3)
            paragraph.paragraph_format.space_after = Pt(10)
            paragraph.paragraph_format.line_spacing = 1.18
            paragraph.paragraph_format.keep_together = True
            set_font(paragraph.add_run(prefix + " "), size=12.5, bold=True)
            add_inline_markdown(paragraph, fig_cap.group(2), omml, size=12.5)
            if prefix in figure_bookmarks:
                bookmarks.place(paragraph, figure_bookmarks[prefix])
            index += 1
            continue
        paragraph = document.add_paragraph(style=body_style_name(document))
        paragraph.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        if compact_mode:
            paragraph.paragraph_format.space_before = Pt(0)
            paragraph.paragraph_format.space_after = Pt(0.4)
            paragraph.paragraph_format.line_spacing = 0.96
            add_inline_markdown(paragraph, stripped, omml, size=8.0)
        else:
            add_inline_markdown(paragraph, stripped, omml, size=13)
        index += 1


def clear_update_fields_on_open(document: Document) -> None:
    settings = document.settings.element
    for update in list(settings.findall(qn("w:updateFields"))):
        settings.remove(update)


def set_update_fields_on_open(document: Document) -> None:
    settings = document.settings.element
    update = settings.find(qn("w:updateFields"))
    if update is None:
        update = OxmlElement("w:updateFields")
        settings.append(update)
    update.set(qn("w:val"), "true")


def _find_libreoffice() -> str | None:
    for candidate in (
        "soffice",
        "libreoffice",
        "/Applications/LibreOffice.app/Contents/MacOS/soffice",
    ):
        found = shutil.which(candidate)
        if found:
            return found
        if Path(candidate).is_file():
            return candidate
    return None


def _ensure_explicit_iem_style_fonts(docx_path: Path) -> None:
    """Re-stamp explicit Times New Roman 13pt/14pt on Normal & Heading1 after Word canonicalizes styles to docDefaults."""
    styles_member = "word/styles.xml"
    tmp_path = docx_path.with_suffix(".styles_sync.docx")
    with zipfile.ZipFile(docx_path, "r") as src, zipfile.ZipFile(
        tmp_path, "w", compression=zipfile.ZIP_DEFLATED
    ) as dst:
        for info in src.infolist():
            payload = src.read(info.filename)
            if info.filename == styles_member:
                tree = etree.fromstring(payload)
                for st in tree.findall(f"{{{WORD_NS}}}style"):
                    sid = st.get(f"{{{WORD_NS}}}styleId") or ""
                    target_sz = "26" if sid in ("Normal", "thesis-bodytext") else ("28" if sid == "Heading1" else None)
                    if target_sz is None:
                        continue
                    rpr = st.find(f"{{{WORD_NS}}}rPr")
                    if rpr is None:
                        rpr = etree.SubElement(st, f"{{{WORD_NS}}}rPr")
                    rf = rpr.find(f"{{{WORD_NS}}}rFonts")
                    if rf is None:
                        rf = etree.Element(f"{{{WORD_NS}}}rFonts")
                        rpr.insert(0, rf)
                    for attr in ("ascii", "hAnsi", "cs"):
                        rf.set(f"{{{WORD_NS}}}{attr}", "Times New Roman")
                    for sz_tag in ("sz", "szCs"):
                        sz_el = rpr.find(f"{{{WORD_NS}}}{sz_tag}")
                        if sz_el is None:
                            sz_el = etree.SubElement(rpr, f"{{{WORD_NS}}}{sz_tag}")
                        sz_el.set(f"{{{WORD_NS}}}val", target_sz)
                payload = etree.tostring(tree, encoding="utf-8", xml_declaration=True)
            dst.writestr(info, payload)
    tmp_path.replace(docx_path)


def _export_docx_via_macos_word(docx_path: Path, pdf_path: Path) -> None:
    """Repaginate, update fields twice, save the updated DOCX back, and export matching IU PDF."""
    stage_dir = Path(tempfile.mkdtemp(prefix="ba_vrp_word_pdf_"))
    os.chmod(stage_dir, 0o755)
    token = f"ba_vrp_word_export_{os.getpid()}"
    staged_docx = stage_dir / f"{token}.docx"
    staged_pdf = stage_dir / f"{token}.pdf"

    applescript = """
on run argv
    set inPosix to item 1 of argv
    set outPosix to item 2 of argv
    set inFile to POSIX file inPosix
    set outHfs to (POSIX file outPosix) as text
    with timeout of 300 seconds
        set wasRunning to (application "/Applications/Microsoft Word.app" is running)
        tell application "/Applications/Microsoft Word.app"
            launch
            try
                set display alerts to none
            end try
            open inFile confirm conversions false read only false add to recent files false
            delay 0.8
            set docRef to active document
            repeat 2 times
                try
                    repaginate docRef
                end try
                try
                    update field (every field of docRef)
                on error
                    try
                        set nFields to count of fields of docRef
                        repeat with i from 1 to nFields
                            try
                                update field (field i of docRef)
                            end try
                        end repeat
                    end try
                end try
            end repeat
            try
                repaginate docRef
            end try
            save docRef
            try
                save as docRef file name outPosix file format format PDF
            on error
                save as docRef file name outHfs file format format PDF
            end try
            close docRef saving no
            if (not wasRunning) and ((count of documents) is 0) then
                quit saving no
            end if
        end tell
    end timeout
end run
""".strip()

    try:
        shutil.copy2(docx_path, staged_docx)
        if staged_pdf.exists():
            staged_pdf.unlink()
        completed = subprocess.run(
            ["osascript", "-", str(staged_docx), str(staged_pdf)],
            input=applescript,
            text=True,
            capture_output=True,
            timeout=300,
        )
        if completed.returncode != 0:
            details = (completed.stderr or completed.stdout or "").strip()
            raise RuntimeError(f"macOS Word export failed (exit {completed.returncode}): {details}")
        if not staged_pdf.is_file() or staged_pdf.stat().st_size == 0:
            raise RuntimeError(f"macOS Word export did not create {staged_pdf}")
        # Persist the field-updated DOCX back to output/ so DOCX and IU PDF are 100% identical state
        shutil.copy2(staged_docx, docx_path)
        _ensure_explicit_iem_style_fonts(docx_path)
        pdf_path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(staged_pdf, pdf_path)
    finally:
        for tmp_file in (staged_docx, staged_pdf):
            try:
                if tmp_file.exists():
                    tmp_file.unlink()
            except OSError:
                pass
        shutil.rmtree(stage_dir, ignore_errors=True)


def _export_docx_via_windows_word(docx_path: Path, pdf_path: Path) -> None:
    pdf_path.parent.mkdir(parents=True, exist_ok=True)
    ps_script = r"""
param([string]$InDocx, [string]$OutPdf)
$ErrorActionPreference = 'Stop'
$word = New-Object -ComObject Word.Application
$word.Visible = $false
$word.DisplayAlerts = 0
try {
    $doc = $word.Documents.Open($InDocx, $false, $false)
    $doc.Repaginate()
    $doc.Fields.Update() | Out-Null
    $doc.Repaginate()
    $doc.Fields.Update() | Out-Null
    $doc.Save()
    $doc.ExportAsFixedFormat($OutPdf, 17)
    $doc.Close([ref]$false)
} finally {
    $word.Quit()
}
""".strip()
    completed = subprocess.run(
        [
            "powershell",
            "-NoProfile",
            "-NonInteractive",
            "-Command",
            ps_script,
            "-InDocx",
            str(docx_path.resolve()),
            "-OutPdf",
            str(pdf_path.resolve()),
        ],
        text=True,
        capture_output=True,
        timeout=300,
    )
    if completed.returncode != 0 or not pdf_path.is_file():
        details = (completed.stderr or completed.stdout or "").strip()
        raise RuntimeError(f"Windows Word COM export failed: {details}")


def _export_docx_via_libreoffice(soffice_bin: str, docx_path: Path, pdf_path: Path) -> None:
    with tempfile.TemporaryDirectory(prefix="ba_vrp_lo_pdf_") as tmp_dir:
        completed = subprocess.run(
            [
                soffice_bin,
                "--headless",
                "--norestore",
                "--convert-to",
                "pdf",
                "--outdir",
                tmp_dir,
                str(docx_path),
            ],
            text=True,
            capture_output=True,
            timeout=240,
        )
        produced = Path(tmp_dir) / f"{docx_path.stem}.pdf"
        if completed.returncode != 0 or not produced.is_file():
            details = (completed.stderr or completed.stdout or "").strip()
            raise RuntimeError(f"LibreOffice PDF export failed: {details}")
        pdf_path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(produced, pdf_path)


def export_docx_to_word_pdf(docx_path: Path, pdf_path: Path, *, strict: bool = False) -> bool:
    """Export an IU-formatted PDF directly from the built DOCX using Word or LibreOffice."""
    errors: list[str] = []
    if sys.platform == "darwin" and Path("/Applications/Microsoft Word.app").exists():
        try:
            _export_docx_via_macos_word(docx_path, pdf_path)
            print(f"Updated DOCX fields & built Word IU PDF (Microsoft Word): {pdf_path}")
            return True
        except Exception as exc:
            errors.append(str(exc))
    elif sys.platform == "win32" and shutil.which("powershell"):
        try:
            _export_docx_via_windows_word(docx_path, pdf_path)
            print(f"Updated DOCX fields & built Word IU PDF (Microsoft Word COM): {pdf_path}")
            return True
        except Exception as exc:
            errors.append(str(exc))

    soffice_bin = _find_libreoffice()
    if soffice_bin:
        try:
            _export_docx_via_libreoffice(soffice_bin, docx_path, pdf_path)
            print(f"Built Word IU PDF (LibreOffice): {pdf_path}")
            return True
        except Exception as exc:
            errors.append(str(exc))

    if errors:
        msg = "Word-PDF export failed:\n- " + "\n- ".join(errors)
        if strict:
            raise RuntimeError(msg)
        print(f"[WARN] {msg}", file=sys.stderr)
        return False

    msg = "[SKIP] Word-PDF export skipped (Microsoft Word / LibreOffice not installed); canonical XeLaTeX PDF remains active."
    if strict:
        raise RuntimeError(msg)
    print(msg)
    return False


def main() -> int:
    args = parse_args()
    issues = validate_inputs(args.template, THESIS_SOURCES)
    if issues:
        print("Source validation failed:", file=sys.stderr)
        for issue in issues:
            print(f"- {issue}", file=sys.stderr)
        return 2
    print(f"Validated {len(THESIS_SOURCES)} thesis source files and template: {args.template}")
    if args.check:
        return 0

    meta = Metadata(
        title=args.title,
        student=args.student,
        student_id=args.student_id,
        advisor=args.advisor,
        dean=args.dean,
        degree=args.degree,
        place_and_date=args.place_and_date,
    )
    front_extra = tuple(p for p in (ACKNOWLEDGEMENTS, ABBREVIATIONS, SYMBOLS) if p.is_file())
    omml = OmmlLibrary(
        display_equations(THESIS_SOURCES),
        collect_inline_math(THESIS_SOURCES + front_extra),
    )
    chapter_headings = collect_source_headings(THESIS_SOURCES[1:])
    table_captions = collect_table_captions(THESIS_SOURCES[1:])
    figure_captions = collect_figure_captions(THESIS_SOURCES[1:])
    toc_entries = [TocEntry(1, "ABSTRACT", "TocAbs")]
    if ACKNOWLEDGEMENTS.is_file():
        toc_entries.append(TocEntry(1, "ACKNOWLEDGEMENTS", "TocAck"))
    toc_entries.extend(
        [
            TocEntry(1, "LIST OF TABLES", "TocLoT"),
            TocEntry(1, "LIST OF FIGURES", "TocLoF"),
        ]
    )
    if ABBREVIATIONS.is_file():
        toc_entries.append(TocEntry(1, "LIST OF ABBREVIATIONS", "TocLoA"))
    if SYMBOLS.is_file():
        toc_entries.append(TocEntry(1, "LIST OF SYMBOLS", "TocLoS"))
    toc_entries.extend(chapter_headings)

    document = Document(args.template)
    configure_template_styles(document)
    ensure_math_properties(document)
    bookmarks = BookmarkRegistry(document)
    prepare_iu_template(
        document, meta, omml, bookmarks, toc_entries, table_captions, figure_captions
    )
    configure_sections_and_pagination(document)

    heading_entries = iter(chapter_headings)
    table_bookmarks = {entry.key: entry.bookmark for entry in table_captions}
    figure_bookmarks = {entry.key: entry.bookmark for entry in figure_captions}
    for source in THESIS_SOURCES[1:]:
        add_markdown_chapter(
            document, source, omml, bookmarks, heading_entries, table_bookmarks, figure_bookmarks
        )
        if source != THESIS_SOURCES[-1]:
            add_page_break_paragraph(document)
    leftover = next(heading_entries, None)
    if leftover is not None:
        raise RuntimeError(f"Unconsumed TOC heading: {leftover.text}")

    # Keep w:updateFields off prior to headless Word open so Word never blocks on a modal prompt
    clear_update_fields_on_open(document)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    document.save(args.output)
    print(f"Built {args.output}")
    word_pdf_path = args.word_pdf_output or args.output.with_name(f"{args.output.stem}_IU_Word.pdf")
    word_exported = False
    if args.require_word_pdf or (not args.no_pdf and not args.no_word_pdf):
        word_exported = export_docx_to_word_pdf(
            args.output, word_pdf_path, strict=args.require_word_pdf
        )
    if not word_exported:
        set_update_fields_on_open(document)
        document.save(args.output)
    if not args.no_pdf:
        latex_builder = ROOT / "scripts" / "build_thesis_latex.py"
        completed = subprocess.run(
            [sys.executable, str(latex_builder), "--pdf-only"],
            cwd=ROOT,
            text=True,
            capture_output=True,
        )
        if completed.returncode:
            raise RuntimeError(
                "Canonical TeX/PDF build failed:\n"
                + (completed.stderr or completed.stdout or "No builder output.")
            )
        print(completed.stdout.strip())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
