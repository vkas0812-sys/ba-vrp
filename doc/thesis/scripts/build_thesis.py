#!/usr/bin/env python3
"""Build IU-format DOCX and canonical LaTeX/PDF from Markdown sources.

Usage:
    python3 scripts/build_thesis.py
    python3 scripts/build_thesis.py --check
    python3 scripts/build_thesis.py --title "Your thesis title" --student "Name"

The builder preserves the IEM template's front-matter shell, page setup, and
section breaks for the DOCX branch. Display math ($$...$$) and inline math
($...$) are converted to native Word equations (OMML) via Pandoc so they stay
editable in Word. It then invokes the LaTeX builder in PDF-only mode.
Generated files belong in output/ and must never be edited as the source of
truth.
"""

from __future__ import annotations

import argparse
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
from docx.enum.style import WD_STYLE_TYPE
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK, WD_TAB_ALIGNMENT, WD_TAB_LEADER
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor
from lxml import etree


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_TEMPLATE = ROOT / "templates" / "Thesis_format_template.docx"
DEFAULT_OUTPUT = ROOT / "output" / "BA_VRP_Master_Thesis.docx"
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
TOC_TAB_CM = 16.0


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
        default=cover.get("place_and_date", "Ho Chi Minh City, Vietnam\nSeptember 2026"),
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


def validate_inputs(template: Path, sources: Iterable[Path]) -> list[str]:
    issues: list[str] = []
    if not template.is_file():
        issues.append(f"Template not found: {template}")
    extra = tuple(p for p in (ACKNOWLEDGEMENTS, ABBREVIATIONS, SYMBOLS) if p.is_file())
    for source in tuple(sources) + extra:
        if not source.is_file():
            issues.append(f"Thesis source not found: {source}")
            continue
        content = source.read_text(encoding="utf-8").strip()
        if not content.startswith("# "):
            issues.append(f"Thesis source must begin with one '# ' heading: {source}")
        # LaTeX equation validation removed to allow $$ blocks in markdown
    return issues


def set_font(run, name: str = "Times New Roman", size: float | None = None, bold: bool | None = None) -> None:
    run.font.name = name
    run._element.rPr.rFonts.set(qn("w:ascii"), name)
    run._element.rPr.rFonts.set(qn("w:hAnsi"), name)
    if size is not None:
        run.font.size = Pt(size)
    if bold is not None:
        run.bold = bold
    run.font.color.rgb = RGBColor(0, 0, 0)


def configure_template_styles(document: Document) -> None:
    styles = document.styles
    for name, size in (
        ("Normal", 13),
        ("thesis-body text", 13),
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
        style._element.rPr.rFonts.set(qn("w:ascii"), "Times New Roman")
        style._element.rPr.rFonts.set(qn("w:hAnsi"), "Times New Roman")
        style.font.size = Pt(size)
        style.font.color.rgb = RGBColor(0, 0, 0)
        if name in ("Normal", "thesis-body text"):
            style.paragraph_format.line_spacing = 1.5
    strip_heading_list_numbering(document)


def strip_heading_list_numbering(document: Document) -> None:
    """Drop IU template list labels from Heading 1–9; keep the built-in styles.

    Google Docs (and Word TOC) read ``Heading 1`` / ``Heading 2`` / ``Heading 3``.
    Markdown already carries approved numbers such as ``4.2``, so Word must not
    prepend another 1, 1.1, 1.1.1 sequence.
    """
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


def remove_paragraph(paragraph) -> None:
    """Remove one template paragraph without disturbing the section XML."""
    element = paragraph._element
    element.getparent().remove(element)


def replace_template_text(
    document: Document,
    needle: str,
    replacement: str,
    *,
    exact: bool = False,
    bold: bool | None = None,
) -> None:
    """Replace all occurrences of a template placeholder while keeping surrounding text."""
    if not replacement:
        return
    is_bold = bold if bold is not None else ("[" in needle or needle == "TOPIC")
    for paragraph in document.paragraphs:
        text = paragraph.text
        if exact:
            if text.strip() != needle:
                continue
            new_text = replacement
        else:
            if needle not in text:
                continue
            new_text = text.replace(needle, replacement)
        paragraph.clear()
        run = paragraph.add_run(new_text)
        set_font(run, size=13, bold=is_bold)


def add_page_break_before(anchor) -> None:
    paragraph = anchor.insert_paragraph_before()
    paragraph.add_run().add_break(WD_BREAK.PAGE)


def add_front_heading_before(
    anchor,
    text: str,
    bookmarks: BookmarkRegistry | None = None,
    bookmark: str | None = None,
    *,
    heading_level: int | None = None,
) -> None:
    style_name = f"Heading {heading_level}" if heading_level else "Normal"
    try:
        paragraph = anchor.insert_paragraph_before(style=style_name)
    except KeyError:
        paragraph = anchor.insert_paragraph_before(style="Normal")
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    set_font(paragraph.add_run(text), size=14, bold=True)
    if heading_level is not None:
        clear_paragraph_numbering(paragraph)
    if bookmarks is not None and bookmark:
        bookmarks.place(paragraph, bookmark)


class BookmarkRegistry:
    """Assign unique Word bookmarks so the TOC and LoT can PAGEREF them."""

    def __init__(self, document: Document) -> None:
        ids: list[int] = []
        for element in document.element.iter(qn("w:bookmarkStart")):
            raw = element.get(qn("w:id"))
            if raw and str(raw).isdigit():
                ids.append(int(raw))
        self._next_id = (max(ids) if ids else 0) + 1

    def place(self, paragraph, name: str) -> None:
        start = OxmlElement("w:bookmarkStart")
        start.set(qn("w:id"), str(self._next_id))
        start.set(qn("w:name"), name)
        end = OxmlElement("w:bookmarkEnd")
        end.set(qn("w:id"), str(self._next_id))
        self._next_id += 1
        paragraph._p.insert(0, start)
        paragraph._p.append(end)


def toc_label(text: str) -> str:
    label = INLINE_MATH_RE.sub(lambda match: match.group(1), text)
    label = label.replace("**", "").replace("`", "")
    return re.sub(r"\s+", " ", label).strip()


def collect_source_headings(sources: Iterable[Path]) -> list[TocEntry]:
    entries: list[TocEntry] = []
    for source in sources:
        for line in iter_markdown_lines_outside_display(source):
            heading = re.fullmatch(r"(#{1,3})\s+(.+)", line.strip())
            if heading is None:
                continue
            entries.append(
                TocEntry(
                    level=len(heading.group(1)),
                    text=toc_label(heading.group(2)),
                    bookmark=f"TocH{len(entries) + 1:03d}",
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
            label = toc_label(f"{match.group(1)} {match.group(2)}")
            entries.append(
                TocEntry(level=1, text=label, bookmark=f"Tab{len(entries) + 1:03d}")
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
            label = toc_label(f"{match.group(1)} {match.group(2)}")
            entries.append(
                TocEntry(level=1, text=label, bookmark=f"Fig{len(entries) + 1:03d}")
            )
    return entries


def compute_docx_picture_width_cm(path: Path, max_w_cm: float = 14.5, max_h_cm: float = 16.0) -> float:
    """Cap both width and height on A4 portrait pages (keeps 14.5 cm for all landscape figures)."""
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
    ):
        if candidate.is_file():
            return candidate
    return None


def insert_front_list_before(
    anchor,
    source: Path,
    document: Document,
    omml: OmmlLibrary,
) -> None:
    """Render a front-matter Markdown table (Abbreviations / Symbols) before anchor."""
    rows: list[list[str]] = []
    for raw in source.read_text(encoding="utf-8").splitlines():
        stripped = raw.strip()
        if not stripped or stripped.startswith("#"):
            continue
        if is_table_row(stripped) and not is_table_separator(stripped):
            rows.append(parse_table_row(stripped))
    if not rows:
        return
    # Skip header row if it is Abbreviation/Symbol header, render clean tab-aligned entries
    start_idx = 1 if len(rows) > 1 and rows[0][0].lower() in ("abbreviation", "symbol", "notation") else 0
    for row in rows[start_idx:]:
        key = row[0]
        desc = row[1] if len(row) > 1 else ""
        paragraph = anchor.insert_paragraph_before(style=body_style_name(document))
        paragraph.paragraph_format.space_before = Pt(0)
        paragraph.paragraph_format.space_after = Pt(2)
        paragraph.paragraph_format.line_spacing = 1.15
        paragraph.paragraph_format.tab_stops.add_tab_stop(Cm(4.2), WD_TAB_ALIGNMENT.LEFT)
        add_inline_markdown(paragraph, key, omml, size=12, bold=True)
        set_font(paragraph.add_run("\t"), size=12)
        add_inline_markdown(paragraph, desc, omml, size=12)


def add_bookmark_hyperlink(paragraph, text: str, bookmark: str, *, bold: bool = False) -> None:
    hyperlink = OxmlElement("w:hyperlink")
    hyperlink.set(qn("w:anchor"), bookmark)
    run = OxmlElement("w:r")
    properties = OxmlElement("w:rPr")
    fonts = OxmlElement("w:rFonts")
    fonts.set(qn("w:ascii"), "Times New Roman")
    fonts.set(qn("w:hAnsi"), "Times New Roman")
    properties.append(fonts)
    size = OxmlElement("w:sz")
    size.set(qn("w:val"), "26")
    properties.append(size)
    size_cs = OxmlElement("w:szCs")
    size_cs.set(qn("w:val"), "26")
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


def add_pageref_field(paragraph, bookmark: str) -> None:
    run = paragraph.add_run()
    begin = OxmlElement("w:fldChar")
    begin.set(qn("w:fldCharType"), "begin")
    instruction = OxmlElement("w:instrText")
    instruction.set(qn("xml:space"), "preserve")
    instruction.text = f" PAGEREF {bookmark} \\h "
    separate = OxmlElement("w:fldChar")
    separate.set(qn("w:fldCharType"), "separate")
    placeholder = OxmlElement("w:t")
    placeholder.text = "—"
    end = OxmlElement("w:fldChar")
    end.set(qn("w:fldCharType"), "end")
    run._r.extend((begin, instruction, separate, placeholder, end))
    set_font(run, size=13)


def add_leader_entry(paragraph, entry: TocEntry) -> None:
    paragraph.paragraph_format.space_before = Pt(0)
    paragraph.paragraph_format.space_after = Pt(2)
    if entry.level == 2:
        paragraph.paragraph_format.left_indent = Cm(0.75)
    elif entry.level >= 3:
        paragraph.paragraph_format.left_indent = Cm(1.5)
    paragraph.paragraph_format.tab_stops.add_tab_stop(
        Cm(TOC_TAB_CM), WD_TAB_ALIGNMENT.RIGHT, WD_TAB_LEADER.DOTS
    )
    add_bookmark_hyperlink(paragraph, entry.text, entry.bookmark, bold=entry.level == 1)
    set_font(paragraph.add_run("\t"), size=13)
    add_pageref_field(paragraph, entry.bookmark)


def parse_abstract(source: Path) -> tuple[list[str], str | None]:
    """Return abstract prose paragraphs and the optional keywords line."""
    paragraphs: list[str] = []
    keywords: str | None = None
    for raw in source.read_text(encoding="utf-8").splitlines():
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
        for line in source.read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.startswith("#")
    ]


def prepare_iu_template(
    document: Document,
    meta: Metadata,
    omml: OmmlLibrary,
    bookmarks: BookmarkRegistry,
    toc_entries: list[TocEntry],
    table_entries: list[TocEntry],
    figure_entries: list[TocEntry],
) -> None:
    """Retain the IU shell and replace only its sample front/main matter."""
    paragraphs = list(document.paragraphs)
    abstract_heading = next(p for p in paragraphs if p.text.strip() == "ABSTRACT")
    chapter_anchor = next(p for p in paragraphs if p.text.strip() == "INTRODUCTION")
    main_section_anchor = paragraphs[100]

    # Appendix A requires ALL CAPS Title, Student Name, Advisor Name, and Dean Name on Covers/Approval
    date_line = meta.place_and_date.split("\n")[-1].strip()
    replace_template_text(document, "[THESIS TOPIC]", meta.title.upper(), bold=True)
    replace_template_text(document, "TOPIC", meta.title.upper(), exact=True, bold=True)
    replace_template_text(
        document,
        "Bachelor/Master of Engineering in Logistics and Supply Chain Management/Industrial System Engineering",
        meta.degree,
        bold=False,
    )
    replace_template_text(document, "STUDENT FULLNAME", meta.student.upper(), bold=False)
    replace_template_text(document, "Student full name", meta.student.upper(), bold=False)
    replace_template_text(document, "STUDENT ID", meta.student_id, bold=False)
    replace_template_text(document, "ADVISOR FULLNAME", meta.advisor.upper(), bold=False)
    replace_template_text(document, "Advisor full name", meta.advisor.upper(), bold=False)
    replace_template_text(
        document,
        "Dean of IEM School\u2019s Full name",
        meta.dean.upper(),
        bold=False,
    )
    replace_template_text(
        document,
        "Dean of IEM School's Full name",
        meta.dean.upper(),
        bold=False,
    )
    replace_template_text(document, "MONTH YEAR", date_line.upper(), bold=False)
    replace_template_text(document, "Month Year", date_line, bold=False)

    # Refresh paragraph wrappers after placeholder edits, then drop sample
    # Abstract onward while retaining the blank paragraph carrying the
    # template's front-matter-to-main-text section break (paragraph 100).
    current = list(document.paragraphs)
    abstract_heading = next(p for p in current if p.text.strip() == "ABSTRACT")
    chapter_anchor = next(p for p in current if p.text.strip() == "INTRODUCTION")
    main_section_anchor = next(
        p for p in current if p._p.pPr is not None and p._p.pPr.find(qn("w:sectPr")) is not None
    )
    section_properties = main_section_anchor._p.pPr.find(qn("w:sectPr"))
    section_type = section_properties.find(qn("w:type"))
    if section_type is None:
        section_type = OxmlElement("w:type")
        section_properties.insert(0, section_type)
    section_type.set(qn("w:val"), "nextPage")
    start = current.index(abstract_heading) + 1
    end = current.index(main_section_anchor)
    for paragraph in current[start:end]:
        remove_paragraph(paragraph)

    # Remove the template's sample chapters, references, appendices, tables,
    # and their later section break. New Markdown is added after the preserved
    # section-break paragraph.
    body = document._element.body
    deleting = False
    for child in list(body):
        if child is chapter_anchor._element:
            deleting = True
        if deleting and child is not body.sectPr:
            body.remove(child)

    bookmarks.place(abstract_heading, "TocAbs")
    try:
        abstract_heading.style = "Heading 1"
    except KeyError:
        pass
    clear_paragraph_numbering(abstract_heading)
    abstract_heading.alignment = WD_ALIGN_PARAGRAPH.CENTER
    abstract_paragraphs, keywords = parse_abstract(ABSTRACT)
    for text in abstract_paragraphs:
        paragraph = main_section_anchor.insert_paragraph_before(style=body_style_name(document))
        paragraph.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        add_inline_markdown(paragraph, text, omml)
    if keywords:
        keyword_paragraph = main_section_anchor.insert_paragraph_before(style=body_style_name(document))
        keyword_paragraph.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        keyword_paragraph.paragraph_format.space_before = Pt(12)
        set_font(keyword_paragraph.add_run("Keywords: "), bold=True)
        add_inline_markdown(keyword_paragraph, keywords, omml)
    if ACKNOWLEDGEMENTS.is_file():
        add_page_break_before(main_section_anchor)
        add_front_heading_before(
            main_section_anchor,
            "ACKNOWLEDGEMENTS",
            bookmarks,
            "TocAck",
            heading_level=1,
        )
        for text in acknowledgement_body(ACKNOWLEDGEMENTS):
            paragraph = main_section_anchor.insert_paragraph_before(style=body_style_name(document))
            paragraph.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
            add_inline_markdown(paragraph, text, omml)
    add_page_break_before(main_section_anchor)
    add_front_heading_before(main_section_anchor, "TABLE OF CONTENTS")
    for entry in toc_entries:
        toc_style = f"TOC {entry.level}"
        if toc_style not in document.styles:
            toc_style = "Normal"
        toc_paragraph = main_section_anchor.insert_paragraph_before(style=toc_style)
        add_leader_entry(toc_paragraph, entry)
    # IEM 03/2023 Appendices G -> H -> I1 -> I2: List of Tables BEFORE List of Figures, then Abbreviations & Symbols
    add_page_break_before(main_section_anchor)
    add_front_heading_before(
        main_section_anchor,
        "LIST OF TABLES",
        bookmarks,
        "TocLoT",
        heading_level=1,
    )
    if table_entries:
        for entry in table_entries:
            table_paragraph = main_section_anchor.insert_paragraph_before(style="Normal")
            add_leader_entry(table_paragraph, entry)
    else:
        tables = main_section_anchor.insert_paragraph_before(style=body_style_name(document))
        set_font(tables.add_run("No numbered tables are included in this manuscript."))

    add_page_break_before(main_section_anchor)
    add_front_heading_before(
        main_section_anchor,
        "LIST OF FIGURES",
        bookmarks,
        "TocLoF",
        heading_level=1,
    )
    if figure_entries:
        for entry in figure_entries:
            fig_paragraph = main_section_anchor.insert_paragraph_before(style="Normal")
            add_leader_entry(fig_paragraph, entry)
    else:
        figures = main_section_anchor.insert_paragraph_before(style=body_style_name(document))
        set_font(figures.add_run("No numbered figures are included in this manuscript."))

    if ABBREVIATIONS.is_file():
        add_page_break_before(main_section_anchor)
        add_front_heading_before(
            main_section_anchor,
            "LIST OF ABBREVIATIONS",
            bookmarks,
            "TocLoA",
            heading_level=1,
        )
        insert_front_list_before(main_section_anchor, ABBREVIATIONS, document, omml)

    if SYMBOLS.is_file():
        add_page_break_before(main_section_anchor)
        add_front_heading_before(
            main_section_anchor,
            "LIST OF SYMBOLS",
            bookmarks,
            "TocLoS",
            heading_level=1,
        )
        insert_front_list_before(main_section_anchor, SYMBOLS, document, omml)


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
    lines = source.read_text(encoding="utf-8").splitlines()
    index = 0
    while index < len(lines):
        stripped = lines[index].strip()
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
        lines = source.read_text(encoding="utf-8").splitlines()
        index = 0
        while index < len(lines):
            stripped = lines[index].strip()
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
            fragments.extend(match.group(1) for match in INLINE_MATH_RE.finditer(line))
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
            raise RuntimeError(f"Missing inline OMML for fragment: ${tex}$")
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
                    [pandoc_exe, str(mp), "--from", "markdown+tex_math_dollars", "--to", "docx", "--output", str(dp)],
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
                        math = child.find("m:oMath", MATH_NSMAP)
                        if math is not None:
                            return _wrap_display_omml(math)
                    else:
                        math = child.find("m:oMath", MATH_NSMAP)
                        if math is not None:
                            return math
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
                    math = child.find("m:oMath", MATH_NSMAP)
                    if math is not None:
                        node = _wrap_display_omml(math)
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


def _wrap_display_omml(math: etree._Element) -> etree._Element:
    paragraph = etree.Element(f"{{{MATH_NS}}}oMathPara")
    properties = etree.SubElement(paragraph, f"{{{MATH_NS}}}oMathParaPr")
    justification = etree.SubElement(properties, f"{{{MATH_NS}}}jc")
    justification.set(f"{{{MATH_NS}}}val", "center")
    paragraph.append(deepcopy(math))
    return paragraph


def ensure_math_properties(document: Document) -> None:
    """Ask Word to wrap display equations instead of clipping them."""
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
    wrap = OxmlElement("m:wrapRight")
    math_pr.append(wrap)


def add_equation_paragraph(document: Document, tex: str, omml: OmmlLibrary) -> None:
    paragraph = document.add_paragraph(style=body_style_name(document))
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    paragraph.paragraph_format.space_before = Pt(6)
    paragraph.paragraph_format.space_after = Pt(6)
    paragraph.paragraph_format.keep_together = True
    paragraph._p.append(omml.display(tex))


def add_markdown_runs(
    paragraph, text: str, *, size: float | None = None, bold: bool | None = None
) -> None:
    pattern = re.compile(r"(\*\*.+?\*\*|`.+?`|\*.+?\*)")
    position = 0
    for match in pattern.finditer(text):
        if match.start() > position:
            set_font(paragraph.add_run(text[position : match.start()]), size=size, bold=bold)
        token = match.group(0)
        if token.startswith("**"):
            set_font(paragraph.add_run(token[2:-2]), size=size, bold=True)
        elif token.startswith("`"):
            set_font(paragraph.add_run(token[1:-1]), name="Courier New", size=11)
        else:
            run = paragraph.add_run(token[1:-1])
            set_font(run, size=size, bold=bold)
            run.italic = True
        position = match.end()
    if position < len(text):
        set_font(paragraph.add_run(text[position:]), size=size, bold=bold)


def add_inline_markdown(
    paragraph,
    text: str,
    omml: OmmlLibrary,
    *,
    size: float | None = None,
    bold: bool | None = None,
) -> None:
    """Render Markdown text with native Word math for $...$ fragments."""
    position = 0
    for match in INLINE_MATH_RE.finditer(text):
        if match.start() > position:
            add_markdown_runs(paragraph, text[position : match.start()], size=size, bold=bold)
        paragraph._p.append(omml.inline(match.group(1)))
        position = match.end()
    if position < len(text):
        add_markdown_runs(paragraph, text[position:], size=size, bold=bold)


def add_page_field(paragraph) -> None:
    run = paragraph.add_run()
    begin = OxmlElement("w:fldChar")
    begin.set(qn("w:fldCharType"), "begin")
    instruction = OxmlElement("w:instrText")
    instruction.set(qn("xml:space"), "preserve")
    instruction.text = " PAGE "
    end = OxmlElement("w:fldChar")
    end.set(qn("w:fldCharType"), "end")
    run._r.append(begin)
    run._r.append(instruction)
    run._r.append(end)
    set_font(run)


def set_outline_level(paragraph, level: int) -> None:
    """Expose a manually formatted heading to Word's TOC without template numbering."""
    properties = paragraph._p.get_or_add_pPr()
    outline = properties.find(qn("w:outlineLvl"))
    if outline is None:
        outline = OxmlElement("w:outlineLvl")
        properties.append(outline)
    outline.set(qn("w:val"), str(level))


def add_manual_heading(
    document: Document,
    text: str,
    level: int,
    omml: OmmlLibrary,
    bookmarks: BookmarkRegistry | None = None,
    bookmark: str | None = None,
) -> None:
    """Add a thesis heading as Word Heading 1–4 so Google Docs can build a TOC."""
    paragraph = document.add_paragraph(style=heading_style_name(document, level))
    clear_paragraph_numbering(paragraph)
    if level == 1:
        paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
        add_inline_markdown(paragraph, text, omml, size=14, bold=True)
        paragraph.paragraph_format.space_before = Pt(12)
        paragraph.paragraph_format.space_after = Pt(18)
    else:
        add_inline_markdown(paragraph, text, omml, size=14, bold=True)
        if level >= 3:
            for run in paragraph.runs:
                run.italic = True
        paragraph.paragraph_format.space_before = Pt(10)
        paragraph.paragraph_format.space_after = Pt(6)
    if bookmarks is not None and bookmark:
        bookmarks.place(paragraph, bookmark)


def add_cover_page(document: Document, meta: Metadata) -> None:
    cover = (
        "VIETNAM NATIONAL UNIVERSITY HO CHI MINH CITY INTERNATIONAL UNIVERSITY\n"
        "SCHOOL OF INDUSTRIAL ENGINEERING AND MANAGEMENT"
    )
    paragraph = document.add_paragraph()
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    for line in cover.split("\n"):
        run = paragraph.add_run(line + "\n")
        set_font(run, size=13, bold=True)
    document.add_paragraph()
    title = document.add_paragraph()
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    set_font(title.add_run(meta.title), size=16, bold=True)
    document.add_paragraph()
    degree = document.add_paragraph()
    degree.alignment = WD_ALIGN_PARAGRAPH.CENTER
    set_font(degree.add_run("Submitted in partial fulfilment of the requirements for the Degree of\n" + meta.degree), size=13)
    document.add_paragraph()
    for label, value in (("Student", meta.student), ("ID", meta.student_id), ("Thesis Advisor", meta.advisor)):
        if not str(value).strip():
            continue
        paragraph = document.add_paragraph()
        paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
        set_font(paragraph.add_run(f"{label}: {value}"), size=13)
    document.add_paragraph()
    location = document.add_paragraph()
    location.alignment = WD_ALIGN_PARAGRAPH.CENTER
    set_font(location.add_run(meta.place_and_date), size=13)
    document.add_page_break()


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


def add_table(document: Document, rows: list[list[str]], omml: OmmlLibrary) -> None:
    if not rows:
        return
    ncols = max(len(r) for r in rows)
    table = document.add_table(rows=1, cols=ncols)
    table.style = "Table Grid"
    header = table.rows[0].cells
    for column, value in enumerate(rows[0][:ncols]):
        header[column].text = ""
        add_inline_markdown(header[column].paragraphs[0], value, omml, size=10 if ncols > 8 else 11, bold=True)
    for values in rows[1:]:
        cells = table.add_row().cells
        for column, value in enumerate(values[:ncols]):
            cells[column].text = ""
            add_inline_markdown(cells[column].paragraphs[0], value, omml, size=9 if ncols > 8 else 11)


def body_style_name(document: Document) -> str:
    if "thesis-body text" in document.styles:
        return "thesis-body text"
    return "Normal"


def add_list_paragraph(
    document: Document,
    text: str,
    omml: OmmlLibrary,
    *,
    numbered: bool,
    marker: str | None = None,
) -> None:
    preferred = "List Number" if numbered else "List Bullet"
    if preferred in document.styles:
        paragraph = document.add_paragraph(style=preferred)
        add_inline_markdown(paragraph, text, omml)
        return
    paragraph = document.add_paragraph(style=body_style_name(document))
    prefix = f"{marker} " if marker else ("1. " if numbered else "• ")
    add_inline_markdown(paragraph, prefix + text, omml)


def add_markdown_chapter(
    document: Document,
    source: Path,
    omml: OmmlLibrary,
    bookmarks: BookmarkRegistry,
    heading_entries: Iterator[TocEntry],
    table_bookmarks: dict[str, str],
    figure_bookmarks: dict[str, str],
) -> None:
    lines = source.read_text(encoding="utf-8").splitlines()
    index = 0
    while index < len(lines):
        line = lines[index]
        stripped = line.strip()
        if not stripped:
            index += 1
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
                add_equation_paragraph(document, "\n".join(block), omml)
                continue
            inner = stripped[2:]
            if inner.endswith("$$"):
                inner = inner[:-2]
                add_equation_paragraph(document, inner, omml)
                index += 1
                continue
        if is_table_row(stripped):
            table_lines: list[str] = []
            while index < len(lines) and is_table_row(lines[index]):
                table_lines.append(lines[index])
                index += 1
            rows = [parse_table_row(item) for item in table_lines if not is_table_separator(item)]
            add_table(document, rows, omml)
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
                document, heading.group(2), level, omml, bookmarks, bookmark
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
            fig_para.paragraph_format.space_after = Pt(4)
            fig_para.paragraph_format.keep_with_next = True
            fig_para.add_run().add_picture(
                str(resolved),
                width=Cm(compute_docx_picture_width_cm(resolved)),
            )
            index += 1
            continue
        tab_cap = TABLE_CAPTION_RE.match(stripped)
        if tab_cap:
            paragraph = document.add_paragraph(style=body_style_name(document))
            paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
            paragraph.paragraph_format.space_before = Pt(8)
            paragraph.paragraph_format.space_after = Pt(4)
            paragraph.paragraph_format.keep_with_next = True
            set_font(paragraph.add_run(tab_cap.group(1) + " "), size=13, bold=True)
            add_inline_markdown(paragraph, tab_cap.group(2), omml, size=13)
            label = toc_label(f"{tab_cap.group(1)} {tab_cap.group(2)}")
            if label in table_bookmarks:
                bookmarks.place(paragraph, table_bookmarks[label])
            index += 1
            continue
        fig_cap = FIGURE_CAPTION_RE.match(stripped)
        if fig_cap:
            paragraph = document.add_paragraph(style=body_style_name(document))
            paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
            paragraph.paragraph_format.space_before = Pt(4)
            paragraph.paragraph_format.space_after = Pt(10)
            set_font(paragraph.add_run(fig_cap.group(1) + " "), size=13, bold=True)
            add_inline_markdown(paragraph, fig_cap.group(2), omml, size=13)
            label = toc_label(f"{fig_cap.group(1)} {fig_cap.group(2)}")
            if label in figure_bookmarks:
                bookmarks.place(paragraph, figure_bookmarks[label])
            index += 1
            continue
        paragraph = document.add_paragraph(style=body_style_name(document))
        add_inline_markdown(paragraph, stripped, omml)
        index += 1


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


def _export_docx_via_macos_word(docx_path: Path, pdf_path: Path) -> None:
    word_app = Path("/Applications/Microsoft Word.app")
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
    set wasRunning to (application "/Applications/Microsoft Word.app" is running)
    tell application "/Applications/Microsoft Word.app"
        launch
        set initialCount to count of documents
        open inFile confirm conversions false read only false add to recent files false
        repeat 60 times
            if (count of documents) > initialCount then exit repeat
            if (count of documents) > 0 then exit repeat
            delay 0.25
        end repeat
        delay 0.5
        set docRef to document 1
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
        try
            repaginate docRef
        end try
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
            timeout=240,
        )
        if completed.returncode != 0:
            details = (completed.stderr or completed.stdout or "").strip()
            raise RuntimeError(f"macOS Word export failed (exit {completed.returncode}): {details}")
        if not staged_pdf.is_file() or staged_pdf.stat().st_size == 0:
            raise RuntimeError(f"macOS Word export did not create {staged_pdf}")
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
    $doc = $word.Documents.Open($InDocx, $false, $true)
    $doc.Fields.Update() | Out-Null
    $doc.Repaginate()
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
        timeout=240,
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
            print(f"Built Word IU PDF (Microsoft Word): {pdf_path}")
            return True
        except Exception as exc:
            errors.append(str(exc))
    elif sys.platform == "win32" and shutil.which("powershell"):
        try:
            _export_docx_via_windows_word(docx_path, pdf_path)
            print(f"Built Word IU PDF (Microsoft Word COM): {pdf_path}")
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
    front_extra = tuple(p for p in (ABBREVIATIONS, SYMBOLS) if p.is_file())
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
    for section_index, section in enumerate(document.sections):
        section.top_margin = Cm(2.5)
        section.bottom_margin = Cm(2.5)
        section.left_margin = Cm(3)
        section.right_margin = Cm(2)
        footer = section.footer.paragraphs[0]
        footer.alignment = WD_ALIGN_PARAGRAPH.CENTER
        footer.clear()
        add_page_field(footer)
        page_number_format = section._sectPr.find(qn("w:pgNumType"))
        if page_number_format is None:
            page_number_format = OxmlElement("w:pgNumType")
            section._sectPr.append(page_number_format)
        page_number_format.set(qn("w:fmt"), "lowerRoman" if section_index == 0 else "decimal")
        if section_index > 0:
            page_number_format.set(qn("w:start"), "1")
            section_type = section._sectPr.find(qn("w:type"))
            if section_type is None:
                section_type = OxmlElement("w:type")
                section._sectPr.insert(0, section_type)
            section_type.set(qn("w:val"), "nextPage")
    # Abstract is inserted into the retained IU front matter above.
    heading_entries = iter(chapter_headings)
    table_bookmarks = {entry.text: entry.bookmark for entry in table_captions}
    figure_bookmarks = {entry.text: entry.bookmark for entry in figure_captions}
    for source in THESIS_SOURCES[1:]:
        add_markdown_chapter(
            document, source, omml, bookmarks, heading_entries, table_bookmarks, figure_bookmarks
        )
        if source != THESIS_SOURCES[-1]:
            document.add_page_break()
    leftover = next(heading_entries, None)
    if leftover is not None:
        raise RuntimeError(f"Unconsumed TOC heading: {leftover.text}")

    set_update_fields_on_open(document)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    document.save(args.output)
    print(f"Built {args.output}")
    word_pdf_path = args.word_pdf_output or args.output.with_name(f"{args.output.stem}_IU_Word.pdf")
    if args.require_word_pdf or (not args.no_pdf and not args.no_word_pdf):
        export_docx_to_word_pdf(args.output, word_pdf_path, strict=args.require_word_pdf)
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
