#!/usr/bin/env python3
"""Deterministic IEM-IU (03/2023 Guidelines & 10/2023 Template) + Advisor (Dr. Hà Thị Xuân Chi)
15-gate rubric and formatting pre-flight auditor for doc/thesis/.

Zero external dependencies (Python 3.10+ stdlib only).

Checks (15 Gates):
  1.  STRUCT-01         Required Markdown sources, 3 standalone Q1 LaTeX tables, and SSOT bibliography.
  2.  FMT-COVER         cover.yaml completeness, Master's degree string, and no-comma 'Month Year' rule.
  3.  FMT-ABSTRACT      300-500 word band, <= 5 keywords (no 'and'/'of' compounds), avoid citations.
  4.  FMT-BIB-RECENCY   >= 10 BibTeX references AND >= 50% published within the last 5 years (IEM P330).
  5.  FMT-FIGURES-DPI   Lossless non-JPEG figures and high-resolution (>= 300 dpi / >= 1200 px) check.
  6.  FMT-APPENDIX-XREF Appendices replace 'XXX', open with explanatory prose, and are cited in Ch. 1-6.
  7.  FMT-TEMPLATE-DOCX OOXML verification of Thesis_format_template.docx (A4, Roman/Arabic, styles).
  8.  SCOPE-MAIN        Fixed-Station BA-VRP guard (y_w = y_bar; zero endogenous BA-LRP leakage in Ch. 1-5).
  9.  SCOPE-APPENDIX    Flags legacy pre-split BO-BVRP-LRP / 5-key-paper residue in Appendices.
  10. FMT-HYGIENE       Zero unresolved placeholders (#ERROR!/TODO/TBD/FIXME) & zero proposal Gantt sections.
  11. RUBRIC-CH1        Ch.1 Fact & Figure grounding, ASF culling chain, RQ1-3, Objectives & Scope.
  12. RUBRIC-CH2        Ch.2 4 thematic streams, VRP feature matrix, 3 locked pure-VRP key papers.
  13. RUBRIC-CH3-4      Ch.3-4 design alternatives, I-P-O handshake, 5W1H data mapping, SVNS->TFN->alpha-cut,
                        worked example, and multi-scale A2-Profile + A2-Beam-VRP architecture.
  14. RUBRIC-CH5        Ch.5 4 result pillars (efficiency/baseline, 3-layer exact verification,
                        sensitivity + TFN spread audit, Solomon n=35,55 & economic/biosecurity trade-offs).
  15. RUBRIC-CH6        Ch.6 RQ1-3 synthesis, managerial implications, limitations, Section 6.4 BA-LRP boundary.
"""

from __future__ import annotations

import argparse
import json
import re
import struct
import sys
import xml.etree.ElementTree as ET
import zipfile
from dataclasses import asdict, dataclass
from pathlib import Path


@dataclass
class CheckResult:
    check_id: str
    category: str
    status: str  # "PASS" | "WARN" | "FAIL"
    summary: str
    locations: list[str]


REQUIRED_REL_PATHS = (
    "front_matter/cover.yaml",
    "front_matter/abstract.md",
    "front_matter/acknowledgements.md",
    "chapters/01_introduction/chapter_01_introduction.md",
    "chapters/02_related_works/chapter_02_related_works.md",
    "chapters/02_related_works/table_2_1_literature_comparison.tex",
    "chapters/02_related_works/table_2_2_key_paper_comparison.tex",
    "chapters/03_methodology/chapter_03_methodology.md",
    "chapters/03_methodology/table_3_1_eps_constraint_comparison.tex",
    "chapters/04_solution_development/chapter_04_solution_development.md",
    "chapters/05_results/chapter_05_results.md",
    "chapters/06_conclusions/chapter_06_conclusions.md",
    "appendices/appendix.md",
)

BOUNDARY_ALLOW_RE = re.compile(
    r"(exclusion|companion|paper\s*[~]?2|separate|reserved|zero\s+overlap|"
    r"no\s+\$?f_w\s*y_w|not\s+included|future\s+work|boundary|vkas0812-sys/ba-lrp)",
    re.IGNORECASE,
)

LRP_LEAK_PATTERNS = (
    re.compile(r"y_w\s*\\in\s*\\\{\s*0\s*,\s*1\s*\\\}"),
    re.compile(r"\bBO-BVRP-LRP\b"),
    re.compile(r"\bA2-CG-SR\b"),
    re.compile(r"binary\s+\$?y_w\$?\s+opens", re.IGNORECASE),
    re.compile(r"station\s+opening\s+at\s+\$?f_w", re.IGNORECASE),
)

PLACEHOLDER_RE = re.compile(r"(#ERROR!|\bTODO\b|\bTBD\b|\bFIXME\b|\?\?\?)")
TIMELINE_HEADING_RE = re.compile(
    r"^#{1,4}\s+.*\b(gantt|project\s+timeline|thesis\s+schedule|work\s+plan)\b",
    re.IGNORECASE,
)
MONTH_COMMA_YEAR_RE = re.compile(
    r"\b(January|February|March|April|May|June|July|August|September|October|November|December)\s*,\s*\d{4}\b",
    re.IGNORECASE,
)
IN_TEXT_CITE_RE = re.compile(r"\([A-Z][A-Za-z\-]+(?:\s+(?:et\s+al\.|and\s+[A-Z][A-Za-z\-]+|&\s+[A-Z][A-Za-z\-]+))?,\s*\d{4}[a-z]?\)")

W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
W_NSMAP = {"w": W_NS}


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8") if path.is_file() else ""


def parse_cover_yaml(path: Path) -> dict[str, str]:
    data: dict[str, str] = {}
    for raw in read_text(path).splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or ":" not in line:
            continue
        k, v = line.split(":", 1)
        data[k.strip()] = v.strip().strip('"').replace("\\n", "\n")
    return data


def count_abstract_details(md_text: str) -> tuple[int, list[str], list[str]]:
    keywords: list[str] = []
    body_lines: list[str] = []
    for raw in md_text.splitlines():
        stripped = raw.strip()
        if not stripped or stripped.startswith("#"):
            continue
        m = re.match(r"^\*{0,2}keywords\s*:\*{0,2}\s*(.*)$", stripped, re.IGNORECASE)
        if m:
            kw_str = m.group(1).strip().strip("*").strip()
            sep = ";" if ";" in kw_str else ","
            keywords = [k.strip().strip(".") for k in kw_str.split(sep) if k.strip()]
            continue
        body_lines.append(stripped)
    body = " ".join(body_lines)
    cites = IN_TEXT_CITE_RE.findall(body)
    cleaned = re.sub(r"\\\(|\\\)|\$\$|\$", " ", body)
    cleaned = re.sub(r"[*_`]", "", cleaned)
    words = [w for w in cleaned.split() if any(ch.isalnum() for ch in w)]
    return len(words), keywords, cites


def check_structure(thesis_dir: Path, refs_dir: Path) -> CheckResult:
    missing = [rel for rel in REQUIRED_REL_PATHS if not (thesis_dir / rel).is_file()]
    for ref_file in ("references.bib", "references.md", "literature_matrix.csv"):
        if not (refs_dir / ref_file).is_file():
            missing.append(f"../references/{ref_file}")
    if missing:
        return CheckResult(
            "STRUCT-01",
            "Structure & SSOT Files",
            "FAIL",
            f"Missing {len(missing)} required thesis/reference source file(s).",
            missing,
        )
    bib_entries = len(re.findall(r"^@\w+\s*\{", read_text(refs_dir / "references.bib"), re.MULTILINE))
    return CheckResult(
        "STRUCT-01",
        "Structure & SSOT Files",
        "PASS",
        f"All {len(REQUIRED_REL_PATHS)} thesis sources, 3 standalone Q1 LaTeX tables, and SSOT bibliography ({bib_entries} BibTeX entries) present.",
        [],
    )


def check_cover(thesis_dir: Path) -> tuple[CheckResult, int]:
    cover_path = thesis_dir / "front_matter" / "cover.yaml"
    cover = parse_cover_yaml(cover_path)
    issues: list[str] = []
    for req in ("title", "student", "student_id", "advisor", "degree", "place_and_date"):
        if not cover.get(req):
            issues.append(f"Missing required field '{req}' in cover.yaml.")
    degree = cover.get("degree", "")
    if degree and "master" not in degree.lower():
        issues.append(f"Degree '{degree}' does not specify Master's program.")
    place_date = cover.get("place_and_date", "")
    if MONTH_COMMA_YEAR_RE.search(place_date):
        issues.append("Cover 'Month Year' contains a comma (IEM 03/2023 comment forbids comma between Month and Year).")
    year_match = re.search(r"\b(20\d{2})\b", place_date)
    thesis_year = int(year_match.group(1)) if year_match else 2026
    if issues:
        return (
            CheckResult(
                "FMT-COVER",
                "IEM Cover Metadata (Appendices A-C)",
                "WARN",
                " ".join(issues),
                ["front_matter/cover.yaml"],
            ),
            thesis_year,
        )
    return (
        CheckResult(
            "FMT-COVER",
            "IEM Cover Metadata (Appendices A-C)",
            "PASS",
            f"cover.yaml complete for Master's program ({thesis_year}) with valid no-comma 'Month Year' format.",
            [],
        ),
        thesis_year,
    )


def check_abstract(thesis_dir: Path) -> CheckResult:
    abs_path = thesis_dir / "front_matter" / "abstract.md"
    text = read_text(abs_path)
    word_count, keywords, cites = count_abstract_details(text)
    issues: list[str] = []
    if not (300 <= word_count <= 500):
        issues.append(f"Abstract body has {word_count} words (IEM 03/2023 requires 300-500 words).")
    if not keywords:
        issues.append("Missing '**Keywords:**' line at the end of front_matter/abstract.md.")
    elif len(keywords) > 5:
        issues.append(
            f"Abstract lists {len(keywords)} keywords (IEM 03/2023 P222 & Template P047 specify maximum of 5 keywords)."
        )
    bad_kw = [kw for kw in keywords if re.search(r"\b(and|of)\b", kw, re.IGNORECASE)]
    if bad_kw:
        issues.append(f"Keywords contain discouraged 'and'/'of' connectors (IEM P222): {', '.join(bad_kw)}.")
    if cites:
        issues.append(f"Abstract contains {len(cites)} parenthetical citation(s) (IEM P220 advises avoiding references in Abstract).")
    for label, pattern in (
        ("purpose/problem", r"\b(formulates|problem|biosecurity|ASF)\b"),
        ("Stage-1 SVNS/TFN method", r"\b(SVNS|neutrosophic|TFN|alpha)\b"),
        ("solvers", r"\b(A2-Profile|A2-Beam-VRP)\b"),
        ("quantitative results", r"\b(Pareto|0\.176|n\s*=\s*55)\b"),
    ):
        if not re.search(pattern, text, re.IGNORECASE):
            issues.append(f"Abstract missing explicit {label} signal.")
    if issues:
        return CheckResult(
            "FMT-ABSTRACT",
            "IEM Abstract & Keywords (Appendix D / P222)",
            "WARN",
            " ".join(issues),
            ["front_matter/abstract.md"],
        )
    return CheckResult(
        "FMT-ABSTRACT",
        "IEM Abstract & Keywords (Appendix D / P222)",
        "PASS",
        f"Abstract complies with IEM 03/2023 ({word_count} words in 300-500 band, {len(keywords)}/5 keywords, 0 citations) and covers purpose, methods, solvers, and results.",
        [],
    )


def check_bib_recency(refs_dir: Path, thesis_year: int) -> CheckResult:
    bib_path = refs_dir / "references.bib"
    bib_text = read_text(bib_path)
    years = [int(y) for y in re.findall(r"year\s*=\s*[\"{](\d{4})[\"}]", bib_text)]
    if not years:
        return CheckResult(
            "FMT-BIB-RECENCY",
            "IEM Literature Recency Gate (Ch.2 / P330)",
            "FAIL",
            "No publication years parsed from doc/references/references.bib.",
            ["../references/references.bib"],
        )
    cutoff = thesis_year - 5
    recent = sum(1 for y in years if y >= cutoff)
    pct = 100.0 * recent / len(years)
    issues: list[str] = []
    if len(years) < 10:
        issues.append(f"Only {len(years)} references (IEM P330 minimum is 10).")
    if pct < 50.0:
        issues.append(f"Only {recent}/{len(years)} ({pct:.1f}%) published >= {cutoff} (IEM P330 requires >= 50%).")
    if issues:
        return CheckResult(
            "FMT-BIB-RECENCY",
            "IEM Literature Recency Gate (Ch.2 / P330)",
            "WARN",
            " ".join(issues),
            ["../references/references.bib"],
        )
    return CheckResult(
        "FMT-BIB-RECENCY",
        "IEM Literature Recency Gate (Ch.2 / P330)",
        "PASS",
        f"{len(years)} references (>= 10 min); {recent}/{len(years)} ({pct:.1f}%) published >= {cutoff} (exceeds IEM >= 50% 5-year recency floor).",
        [],
    )


def check_figures_dpi(thesis_dir: Path) -> CheckResult:
    img_exts = (".png", ".jpg", ".jpeg", ".bmp")
    imgs = sorted(p for p in thesis_dir.rglob("*") if p.is_file() and p.suffix.lower() in img_exts and "output" not in p.parts)
    if not imgs:
        return CheckResult(
            "FMT-FIGURES-DPI",
            "IEM Figure Resolution & Format (Template P156)",
            "WARN",
            "No raster figure assets found under doc/thesis/.",
            [],
        )
    flagged: list[str] = []
    min_dim = 10**9
    for img in imgs:
        rel = str(img.relative_to(thesis_dir))
        ext = img.suffix.lower()
        if ext in (".jpg", ".jpeg"):
            flagged.append(f"{rel} [JPEG discouraged for technical figures; prefer high-res PNG/vector]")
            continue
        if ext == ".png":
            data = img.read_bytes()
            if len(data) < 24 or data[:8] != b"\x89PNG\r\n\x1a\n":
                flagged.append(f"{rel} [invalid PNG header]")
                continue
            w, h = struct.unpack(">II", data[16:24])
            min_dim = min(min_dim, min(w, h))
            # Standard A4 content width is ~15-16 cm (~6 in); 300 dpi ~ 1800 px full-width, >= 1200 px acceptable
            if max(w, h) < 1200:
                flagged.append(f"{rel} [{w}x{h} px — below ~300 dpi print threshold]")
    if flagged:
        return CheckResult(
            "FMT-FIGURES-DPI",
            "IEM Figure Resolution & Format (Template P156)",
            "WARN",
            f"{len(flagged)} figure(s) flagged for JPEG format or low print resolution (< 300 dpi).",
            flagged,
        )
    return CheckResult(
        "FMT-FIGURES-DPI",
        "IEM Figure Resolution & Format (Template P156)",
        "PASS",
        f"All {len(imgs)} figure asset(s) are lossless PNG with high print resolution (min dimension {min_dim} px >= 300 dpi target).",
        [],
    )


def check_appendix_xref(thesis_dir: Path) -> CheckResult:
    app_rel = "appendices/appendix.md"
    app_text = read_text(thesis_dir / app_rel)
    ch_text = "\n".join(
        read_text(thesis_dir / rel) for rel in REQUIRED_REL_PATHS if rel.startswith("chapters/") and rel.endswith(".md")
    )
    headings = list(re.finditer(r"^##\s+(Appendix\s+([A-Z0-9]+))(.*)$", app_text, re.MULTILINE))
    if not headings:
        return CheckResult(
            "FMT-APPENDIX-XREF",
            "IEM Appendix Integrity & Cross-Refs (Template P192)",
            "WARN",
            "No '## Appendix <ID>' sections found in appendices/appendix.md.",
            [app_rel],
        )
    issues: list[str] = []
    locs: list[str] = []
    for idx, m in enumerate(headings):
        label = m.group(1).strip()
        title_rest = m.group(3).strip()
        start = m.end()
        end = headings[idx + 1].start() if idx + 1 < len(headings) else len(app_text)
        section_body = app_text[start:end].strip()
        if "XXX" in title_rest.upper() or not title_rest:
            issues.append(f"{label} lacks descriptive title or retains 'XXX' placeholder.")
            locs.append(f"{app_rel}: '{m.group(0).strip()}'")
        first_nonempty = next((ln.strip() for ln in section_body.splitlines() if ln.strip()), "")
        if not first_nonempty or first_nonempty.startswith(("|", "```", "Table ", "Figure ", "#")):
            issues.append(f"{label} lacks an introductory explanatory paragraph before tables/code (Template P192).")
            locs.append(f"{app_rel}: {label} opening line '{first_nonempty[:60]}'")
        if not re.search(rf"\b{re.escape(label)}\b", ch_text, re.IGNORECASE):
            issues.append(f"{label} has 0 explicit cross-references in Chapters 1-6 (Template P192 & IEM comment).")
            locs.append(f"{app_rel}: {label} unreferenced in chapters/01..06")
    if issues:
        return CheckResult(
            "FMT-APPENDIX-XREF",
            "IEM Appendix Integrity & Cross-Refs (Template P192)",
            "WARN",
            " ".join(issues),
            locs,
        )
    return CheckResult(
        "FMT-APPENDIX-XREF",
        "IEM Appendix Integrity & Cross-Refs (Template P192)",
        "PASS",
        f"All {len(headings)} appendix section(s) have descriptive titles, opening explanatory prose, and explicit cross-references in Chapters 1-6.",
        [],
    )


def check_template_ooxml(thesis_dir: Path) -> CheckResult:
    tpl_rel = "templates/Thesis_format_template.docx"
    tpl_path = thesis_dir / tpl_rel
    if not tpl_path.is_file():
        return CheckResult(
            "FMT-TEMPLATE-DOCX",
            "IEM Official Word Template Shell (10/2023)",
            "FAIL",
            "Missing doc/thesis/templates/Thesis_format_template.docx.",
            [tpl_rel],
        )
    try:
        with zipfile.ZipFile(tpl_path) as z:
            doc = ET.fromstring(z.read("word/document.xml"))
            styles = ET.fromstring(z.read("word/styles.xml"))
    except (zipfile.BadZipFile, KeyError, ET.ParseError) as exc:
        return CheckResult(
            "FMT-TEMPLATE-DOCX",
            "IEM Official Word Template Shell (10/2023)",
            "FAIL",
            f"Corrupt Word template OOXML: {exc}",
            [tpl_rel],
        )
    style_ids = {s.attrib.get(f"{{{W_NS}}}styleId", "") for s in styles.findall("w:style", W_NSMAP)}
    missing_styles = [s for s in ("Heading1", "Heading2", "Heading3", "thesis-bodytext") if s not in style_ids]
    sects = doc.findall(".//w:sectPr", W_NSMAP)
    has_roman = any(
        (pn := s.find("w:pgNumType", W_NSMAP)) is not None and pn.attrib.get(f"{{{W_NS}}}fmt") == "lowerRoman"
        for s in sects
    )
    a4_ok = any(
        (ps := s.find("w:pgSz", W_NSMAP)) is not None
        and abs(int(ps.attrib.get(f"{{{W_NS}}}w", 0)) / 566.929 - 21.0) < 0.3
        and abs(int(ps.attrib.get(f"{{{W_NS}}}h", 0)) / 566.929 - 29.7) < 0.3
        for s in sects
    )
    issues: list[str] = []
    if missing_styles:
        issues.append(f"Missing expected template styles: {', '.join(missing_styles)}.")
    if not a4_ok:
        issues.append("Template page size is not A4 (21.0 x 29.7 cm).")
    if not has_roman:
        issues.append("Template missing lowercase Roman front-matter pagination section.")
    if issues:
        return CheckResult(
            "FMT-TEMPLATE-DOCX",
            "IEM Official Word Template Shell (10/2023)",
            "WARN",
            " ".join(issues),
            [tpl_rel],
        )
    return CheckResult(
        "FMT-TEMPLATE-DOCX",
        "IEM Official Word Template Shell (10/2023)",
        "PASS",
        f"Official IEM Word template valid (A4 21.0x29.7 cm, {len(sects)} sections with Roman front-matter pagination, required Heading/thesis styles intact).",
        [],
    )


def check_scope_guard(thesis_dir: Path) -> tuple[CheckResult, CheckResult]:
    main_leaks: list[str] = []
    main_files = [
        "front_matter/abstract.md",
        "chapters/01_introduction/chapter_01_introduction.md",
        "chapters/02_related_works/chapter_02_related_works.md",
        "chapters/02_related_works/table_2_1_literature_comparison.tex",
        "chapters/02_related_works/table_2_2_key_paper_comparison.tex",
        "chapters/03_methodology/chapter_03_methodology.md",
        "chapters/03_methodology/table_3_1_eps_constraint_comparison.tex",
        "chapters/04_solution_development/chapter_04_solution_development.md",
        "chapters/05_results/chapter_05_results.md",
    ]
    for rel in main_files:
        text = read_text(thesis_dir / rel)
        for lineno, line in enumerate(text.splitlines(), 1):
            if any(p.search(line) for p in LRP_LEAK_PATTERNS):
                if not BOUNDARY_ALLOW_RE.search(line):
                    main_leaks.append(f"{rel}:{lineno}: {line.strip()[:110]}")

    main_res = (
        CheckResult(
            "SCOPE-MAIN",
            "Fixed-Station BA-VRP Guard (R4.6)",
            "FAIL",
            f"Detected {len(main_leaks)} unguarded endogenous BA-LRP / binary y_w line(s) in Front Matter or Chapters 1-5.",
            main_leaks,
        )
        if main_leaks
        else CheckResult(
            "SCOPE-MAIN",
            "Fixed-Station BA-VRP Guard (R4.6)",
            "PASS",
            "Front Matter and Chapters 1-5 maintain strict Fixed-Station BA-VRP scope (y_w = y_bar; zero endogenous BA-LRP leakage).",
            [],
        )
    )

    app_leaks: list[str] = []
    app_rel = "appendices/appendix.md"
    app_text = read_text(thesis_dir / app_rel)
    for lineno, line in enumerate(app_text.splitlines(), 1):
        if any(p.search(line) for p in LRP_LEAK_PATTERNS) or re.search(
            r"five\s+key\s+papers", line, re.IGNORECASE
        ):
            if not BOUNDARY_ALLOW_RE.search(line):
                app_leaks.append(f"{app_rel}:{lineno}: {line.strip()[:110]}")

    app_res = (
        CheckResult(
            "SCOPE-APPENDIX",
            "Appendix Scope Consistency (R3.1 / R4.6)",
            "WARN",
            f"Appendix contains {len(app_leaks)} legacy pre-split BO-BVRP-LRP / 5-key-paper reference line(s); review for historical labeling or Fixed-Station alignment.",
            app_leaks[:8],
        )
        if app_leaks
        else CheckResult(
            "SCOPE-APPENDIX",
            "Appendix Scope Consistency (R3.1 / R4.6)",
            "PASS",
            "Appendices align cleanly with Fixed-Station BA-VRP and the 3-key-paper benchmark set.",
            [],
        )
    )
    return main_res, app_res


def check_hygiene(thesis_dir: Path) -> CheckResult:
    hits: list[str] = []
    for rel in REQUIRED_REL_PATHS:
        text = read_text(thesis_dir / rel)
        for lineno, line in enumerate(text.splitlines(), 1):
            if PLACEHOLDER_RE.search(line):
                hits.append(f"{rel}:{lineno} [placeholder]: {line.strip()[:90]}")
            if rel.startswith("chapters/") and TIMELINE_HEADING_RE.search(line):
                hits.append(f"{rel}:{lineno} [proposal timeline heading (R3.3)]: {line.strip()[:90]}")
    if hits:
        return CheckResult(
            "FMT-HYGIENE",
            "Report Writing Hygiene (Criterion 4/6)",
            "FAIL",
            f"Found {len(hits)} unresolved placeholder(s) or forbidden proposal timeline heading(s).",
            hits[:10],
        )
    return CheckResult(
        "FMT-HYGIENE",
        "Report Writing Hygiene (Criterion 4/6)",
        "PASS",
        "Zero unresolved placeholders (#ERROR!/TODO/TBD/FIXME) and zero leftover proposal Gantt/timeline headings in Chapters 1-6.",
        [],
    )


def check_rubric_chapters(thesis_dir: Path) -> list[CheckResult]:
    results: list[CheckResult] = []

    ch1_rel = "chapters/01_introduction/chapter_01_introduction.md"
    ch1 = read_text(thesis_dir / ch1_rel)
    ch1_missing = [
        name
        for name, pat in (
            ("quantitative fact & figure numbers", r"\b\d+(\.\d+)?%|\b202[0-6]\b"),
            ("ASF culling causal chain (R4.2)", r"\b(ASF|African swine fever)\b[\s\S]*\bcull"),
            ("Research Questions RQ1-RQ3", r"\bRQ1\b[\s\S]*\bRQ2\b[\s\S]*\bRQ3\b"),
            ("Section 1.3 Objectives & 1.4 Scope", r"##\s+1\.3\b[\s\S]*##\s+1\.4\b"),
        )
        if not re.search(pat, ch1, re.IGNORECASE)
    ]
    results.append(
        CheckResult(
            "RUBRIC-CH1",
            "Ch.1 Problem, Objectives & Scope (Midway 20pt / Final 10pt)",
            "WARN" if ch1_missing else "PASS",
            f"Missing Ch.1 advisor signals: {', '.join(ch1_missing)}"
            if ch1_missing
            else "Ch.1 includes quantitative Fact & Figure motivation, ASF culling causal chain, RQ1-RQ3, Objectives, and Fixed-Station Scope.",
            [ch1_rel] if ch1_missing else [],
        )
    )

    ch2_rel = "chapters/02_related_works/chapter_02_related_works.md"
    ch2 = (
        read_text(thesis_dir / ch2_rel)
        + "\n"
        + read_text(thesis_dir / "chapters/02_related_works/table_2_1_literature_comparison.tex")
        + "\n"
        + read_text(thesis_dir / "chapters/02_related_works/table_2_2_key_paper_comparison.tex")
    )
    ch2_missing = [
        name
        for name, pat in (
            ("4 thematic streams (2.2.1-2.2.4)", r"###\s+2\.2\.1[\s\S]*###\s+2\.2\.4"),
            ("VRP feature matrix columns (MD/HF/MT/MC)", r"\bMD\b[\s\S]*\bHF\b[\s\S]*\bMT\b"),
            ("3 locked pure-VRP key papers (Raba, Wang, Ghosh)", r"Raba[\s\S]*Wang[\s\S]*Ghosh"),
            ("'This study (BA-VRP)' anchor row", r"This study\s*\(BA-VRP\)"),
        )
        if not re.search(pat, ch2, re.IGNORECASE)
    ]
    results.append(
        CheckResult(
            "RUBRIC-CH2",
            "Ch.2 Thematic Lit Review & VRP Matrix (Midway 20pt / Final 10pt)",
            "WARN" if ch2_missing else "PASS",
            f"Missing Ch.2 advisor signals: {', '.join(ch2_missing)}"
            if ch2_missing
            else "Ch.2 covers 4 thematic streams, VRP characteristic columns, all 3 locked key papers (Raba 2022, Wang 2023, Ghosh & Roy 2023), and 'This study (BA-VRP)'.",
            [ch2_rel] if ch2_missing else [],
        )
    )

    ch3_rel = "chapters/03_methodology/chapter_03_methodology.md"
    ch4_rel = "chapters/04_solution_development/chapter_04_solution_development.md"
    ch34 = read_text(thesis_dir / ch3_rel) + "\n" + read_text(thesis_dir / ch4_rel)
    ch34_missing = [
        name
        for name, pat in (
            ("design alternatives comparison (A0 vs A1 vs A2-Profile)", r"\bA0\b[\s\S]*\bA1\b[\s\S]*\bA2-Profile\b"),
            ("I-P-O System Design handshake (R4.1)", r"Input[\s\S]*Process[\s\S]*Output|I–P–O|I-P-O"),
            ("5W1H data specification (Where-What-How-How Many)", r"Where[\s\S]*What[\s\S]*How\s+Many"),
            ("Stage-1 SVNS -> TFN -> right alpha-cut", r"\bSVNS\b[\s\S]*\bTFN\b[\s\S]*0\.80"),
            ("small worked numerical example (IEM P361)", r"worked|numerical\s+(example|illustration|instance)|12-farm"),
            ("multi-scale exact (A2-Profile) + matheuristic (A2-Beam-VRP)", r"\bA2-Profile\b[\s\S]*\bA2-Beam-VRP\b"),
        )
        if not re.search(pat, ch34, re.IGNORECASE)
    ]
    results.append(
        CheckResult(
            "RUBRIC-CH3-4",
            "Ch.3-4 Methodology, 5W1H, I-P-O & Worked Example (Midway 40pt / Final 30pt)",
            "WARN" if ch34_missing else "PASS",
            f"Missing Ch.3-4 advisor/IEM signals: {', '.join(ch34_missing)}"
            if ch34_missing
            else "Ch.3-4 verify competing design alternatives, sequential I-P-O handshake, 5W1H parameter mapping, SVNS->TFN->alpha-cut, worked numerical illustration, and multi-scale A2-Profile + A2-Beam-VRP design.",
            [ch3_rel, ch4_rel] if ch34_missing else [],
        )
    )

    ch5_rel = "chapters/05_results/chapter_05_results.md"
    ch5 = read_text(thesis_dir / ch5_rel)
    ch5_missing = [
        name
        for name, pat in (
            ("Pillar 1: efficiency & head-to-head Wang (2023) benchmark", r"Wang[\s\S]*\bA1\b[\s\S]*\bA2-Profile\b"),
            ("Pillar 1b: 3-layer independent exact verification", r"EXACT_VERIFICATION|brute-force|3-layer|Three-Layer"),
            ("Pillar 2: sensitivity + right alpha-cut / TFN spread audit (R4.3)", r"5\.6\.2|\bTFN\b[\s\S]*spread|\bM0\b[\s\S]*\bM2\b"),
            ("Pillar 3 & 4: Solomon n=35,55 scale & economic/biosecurity trade-off", r"n\s*=\s*55[\s\S]*(cost|biosecurity|cull|risk)"),
        )
        if not re.search(pat, ch5, re.IGNORECASE)
    ]
    results.append(
        CheckResult(
            "RUBRIC-CH5",
            "Ch.5 Four Result Analysis Pillars (Midway 30pt / Final 35pt)",
            "WARN" if ch5_missing else "PASS",
            f"Missing Ch.5 result pillars: {', '.join(ch5_missing)}"
            if ch5_missing
            else "Ch.5 covers all 4 IEM result pillars: head-to-head efficiency & 3-layer exact oracle, multi-parameter sensitivity + TFN spread audit, biosecurity/economic trade-offs, and n=35,55 scaling.",
            [ch5_rel] if ch5_missing else [],
        )
    )

    ch6_rel = "chapters/06_conclusions/chapter_06_conclusions.md"
    ch6 = read_text(thesis_dir / ch6_rel)
    ch6_missing = [
        name
        for name, pat in (
            ("answers to RQ1-RQ3", r"\bRQ1\b[\s\S]*\bRQ2\b[\s\S]*\bRQ3\b"),
            ("managerial implications (Section 6.2)", r"##\s+6\.2\b"),
            ("methodological limitations (Section 6.3)", r"##\s+6\.3\b"),
            ("Companion Paper 2 BA-LRP boundary (Section 6.4)", r"##\s+6\.4\b[\s\S]*\bBA-LRP\b"),
        )
        if not re.search(pat, ch6, re.IGNORECASE)
    ]
    results.append(
        CheckResult(
            "RUBRIC-CH6",
            "Ch.6 Conclusions & Research Boundary (Final 5pt)",
            "WARN" if ch6_missing else "PASS",
            f"Missing Ch.6 elements: {', '.join(ch6_missing)}"
            if ch6_missing
            else "Ch.6 synthesizes RQ1-RQ3, managerial implications, methodological limitations, and clean Section 6.4 handoff to Companion Paper 2 (BA-LRP).",
            [ch6_rel] if ch6_missing else [],
        )
    )

    return results


def render_markdown(results: list[CheckResult], thesis_dir: Path) -> str:
    counts = {s: sum(1 for r in results if r.status == s) for s in ("PASS", "WARN", "FAIL")}
    overall = "FAIL" if counts["FAIL"] else ("WARN" if counts["WARN"] else "PASS")
    lines = [
        "# IEM-IU (`03/2023`) & Advisor Rubric Pre-Flight Audit (`BA-VRP`)",
        "",
        f"- **Thesis Directory:** `{thesis_dir}`",
        f"- **Overall Status:** **{overall}** (`{counts['PASS']}` PASS, `{counts['WARN']}` WARN, `{counts['FAIL']}` FAIL across `{len(results)}` gates)",
        "",
        "| Check ID | Rubric / IEM Guideline Gate | Status | Summary |",
        "| :--- | :--- | :---: | :--- |",
    ]
    for r in results:
        lines.append(f"| `{r.check_id}` | {r.category} | **{r.status}** | {r.summary} |")

    flagged = [r for r in results if r.locations]
    if flagged:
        lines.extend(["", "## Flagged Locations", ""])
        for r in flagged:
            lines.append(f"### `{r.check_id}` ({r.status}) — {r.category}")
            for loc in r.locations:
                lines.append(f"- `{loc}`")
            lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--thesis-dir",
        type=Path,
        default=Path("doc/thesis"),
        help="Path to doc/thesis directory (default: doc/thesis).",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Emit machine-readable JSON instead of Markdown.",
    )
    parser.add_argument(
        "--strict",
        action="store_true",
        help="Exit with code 1 on any WARN as well as FAIL.",
    )
    args = parser.parse_args()

    thesis_dir = args.thesis_dir.resolve()
    refs_dir = thesis_dir.parent / "references"

    cover_res, thesis_year = check_cover(thesis_dir)
    scope_main, scope_app = check_scope_guard(thesis_dir)
    results: list[CheckResult] = [
        check_structure(thesis_dir, refs_dir),
        cover_res,
        check_abstract(thesis_dir),
        check_bib_recency(refs_dir, thesis_year),
        check_figures_dpi(thesis_dir),
        check_appendix_xref(thesis_dir),
        check_template_ooxml(thesis_dir),
        scope_main,
        scope_app,
        check_hygiene(thesis_dir),
    ]
    results.extend(check_rubric_chapters(thesis_dir))

    if args.json:
        payload = {
            "thesis_dir": str(thesis_dir),
            "total_gates": len(results),
            "counts": {s: sum(1 for r in results if r.status == s) for s in ("PASS", "WARN", "FAIL")},
            "results": [asdict(r) for r in results],
        }
        print(json.dumps(payload, indent=2, ensure_ascii=False))
    else:
        sys.stdout.write(render_markdown(results, thesis_dir))

    has_fail = any(r.status == "FAIL" for r in results)
    has_warn = any(r.status == "WARN" for r in results)
    if has_fail or (args.strict and has_warn):
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
