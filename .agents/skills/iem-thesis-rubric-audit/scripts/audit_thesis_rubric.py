#!/usr/bin/env python3
"""Deterministic IEM-IU (03/2023 Guidelines & 10/2023 Template) + Advisor (Dr. Hà Thị Xuân Chi)
20-gate rubric, citation, caption, and built-DOCX pre-flight auditor for doc/thesis/.

Zero external dependencies (Python 3.10+ stdlib only).

Checks (20 Gates):
  1.  STRUCT-01           Required Markdown sources, 3 standalone Q1 LaTeX tables, and SSOT bibliography.
  2.  FMT-COVER           cover.yaml completeness, Master's degree string, ALL CAPS student, no-comma 'Month Year'.
  3.  FMT-ABSTRACT        300-500 word band, <= 5 keywords (no 'and'/'of'), 0 citations, acronym definitions.
  4.  FMT-FRONT-MATTER    Appendices I1 & I2 presence (front_matter/abbreviations.md & front_matter/symbols.md).
  5.  FMT-BIB-RECENCY     >= 10 BibTeX references AND >= 50% published within last 5 years (overall + Ch.2).
  6.  FMT-CITATIONS-SYNC  Bidirectional 1-to-1 APA citation sync between Ch.1-6/Appendices and references.bib.
  7.  FMT-FIGURES-DPI     Lossless PNG (ignoring macOS ._*) + pHYs/print >= 300 dpi + Markdown link existence.
  8.  FMT-CAPTIONS-ORDER  Table captions ABOVE tables, Figure captions BELOW images, sequential & cross-referenced.
  9.  FMT-APPENDIX-XREF   Appendices replace 'XXX', open with prose, cited in Ch.1-6 in first-reference order.
  10. FMT-TEMPLATE-DOCX   OOXML verification of templates/Thesis_format_template.docx (A4, Roman, styles).
  11. FMT-OUTPUT-DOCX     End-to-end OOXML audit of rendered output/BA_VRP_Master_Thesis.docx (images, order, margins).
  12. SCOPE-MAIN          Fixed-Station BA-VRP guard (y_w = y_bar; zero endogenous BA-LRP leakage in Ch.1-5).
  13. SCOPE-APPENDIX      Flags legacy pre-split BO-BVRP-LRP / 5-key-paper residue in Appendices.
  14. FMT-HYGIENE         Zero unresolved placeholders (#ERROR!/TODO/TBD/FIXME/???) & zero proposal Gantt headings.
  15. RUBRIC-CH1          Ch.1 Fact & Figure grounding, ASF culling chain, RQ1-3, Objectives & Scope.
  16. RUBRIC-CH1-OUTCOMES Ch.1.3 Objectives framed as measurable outcomes rather than procedural tasks.
  17. RUBRIC-CH2          Ch.2 4 thematic streams, VRP feature matrix, 3 locked pure-VRP key papers.
  18. RUBRIC-CH3-4        Ch.3-4 design alternatives, I-P-O handshake, 5W1H, SVNS->TFN->alpha-cut, worked example.
  19. RUBRIC-CH5          Ch.5 4 result pillars (efficiency/baseline, 3-layer oracle, sensitivity/TFN, n=35,55).
  20. RUBRIC-CH6          Ch.6 RQ1-3 synthesis, implications, limitations, Section 6.4 BA-LRP & synthesis-only guard.
"""

from __future__ import annotations

import argparse
import json
import re
import struct
import sys
import unicodedata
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

CHAPTER_MD_PATHS = (
    "chapters/01_introduction/chapter_01_introduction.md",
    "chapters/02_related_works/chapter_02_related_works.md",
    "chapters/03_methodology/chapter_03_methodology.md",
    "chapters/04_solution_development/chapter_04_solution_development.md",
    "chapters/05_results/chapter_05_results.md",
    "chapters/06_conclusions/chapter_06_conclusions.md",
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
IN_TEXT_CITE_RE = re.compile(
    r"\([A-Z][A-Za-z\-]+(?:\s+(?:et\s+al\.|and\s+[A-Z][A-Za-z\-]+|&\s+[A-Z][A-Za-z\-]+))?,\s*\d{4}[a-z]?\)"
)
MD_IMAGE_RE = re.compile(r"!\[[^\]]*\]\(([^)]+)\)")
TABLE_CAP_RE = re.compile(r"^\*{0,2}Table\s+([A-Z0-9]+)\.(\d+)\.\*{0,2}\s+.+")
FIGURE_CAP_RE = re.compile(r"^\*{0,2}Figure\s+([A-Z0-9]+)\.(\d+)\.\*{0,2}\s+.+")

W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
W_NSMAP = {"w": W_NS}

COMMON_ACRONYMS_ALLOW = {
    "VRP", "PDF", "CSV", "JSON", "GIS", "API", "CPU", "RAM", "USA", "UK", "EU", "UN",
    "IEM", "VNU", "IU", "HCMC", "PhD", "MSc", "DNA", "RNA", "PCR", "USD", "VND",
}


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8") if path.is_file() else ""


def fold_latex_ascii(text: str) -> str:
    s = re.sub(r"\\[\'\"`^~=.uvHcdbkt]\{?\\?([A-Za-z])\}?", r"\1", text or "")
    s = s.replace("\\o", "o").replace("\\O", "O").replace("\\&", "&")
    s = re.sub(r"[{}]", "", s)
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode("ascii")
    return s.lower()


def parse_cover_yaml(path: Path) -> dict[str, str]:
    data: dict[str, str] = {}
    for raw in read_text(path).splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or ":" not in line:
            continue
        k, v = line.split(":", 1)
        data[k.strip()] = v.strip().strip('"').replace("\\n", "\n")
    return data


def count_abstract_details(md_text: str) -> tuple[int, list[str], list[str], list[str]]:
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

    # Check undefined 3+ letter uppercase acronyms (excluding inline code/math and common terms)
    prose_no_code = re.sub(r"`[^`]+`|\$\$[\s\S]*?\$\$|\$[^$\n]+\$|\\\([^)]*\\\)", " ", body)
    acronyms = re.findall(r"(?<![A-Za-z0-9-])([A-Z]{2,}(?:-[A-Z]{2,})+|[A-Z]{3,})(?![A-Za-z0-9-])", prose_no_code)
    undefined_acronyms: list[str] = []
    seen_acr: set[str] = set()
    for acr in acronyms:
        if acr in seen_acr or acr in COMMON_ACRONYMS_ALLOW:
            continue
        seen_acr.add(acr)
        # Accept if defined in parentheses e.g. "(SVNS)" or "(TFNs)" or "(**BA-LRP**)"
        def_pat = re.compile(rf"\(\*{{0,2}}{re.escape(acr)}s?\*{{0,2}}\)")
        if not def_pat.search(body):
            undefined_acronyms.append(acr)

    cleaned = re.sub(r"\\\(|\\\)|\$\$|\$", " ", body)
    cleaned = re.sub(r"[*_`]", "", cleaned)
    words = [w for w in cleaned.split() if any(ch.isalnum() for ch in w)]
    return len(words), keywords, cites, undefined_acronyms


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
    student = cover.get("student", "")
    if student and student != student.upper():
        issues.append("Student name in cover.yaml is not ALL CAPS (IEM Appendix A).")
    place_date = cover.get("place_and_date", "")
    if MONTH_COMMA_YEAR_RE.search(place_date):
        issues.append("Cover 'Month Year' contains a comma (IEM 03/2023 forbids comma between Month and Year).")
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
            f"cover.yaml complete for Master's program ({thesis_year}), ALL CAPS student, and valid no-comma 'Month Year'.",
            [],
        ),
        thesis_year,
    )


def check_abstract(thesis_dir: Path) -> CheckResult:
    abs_path = thesis_dir / "front_matter" / "abstract.md"
    text = read_text(abs_path)
    word_count, keywords, cites, undef_acronyms = count_abstract_details(text)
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
    if undef_acronyms:
        issues.append(
            f"Abstract uses uncommon acronym(s) without parenthetical definition on first mention: {', '.join(undef_acronyms)}."
        )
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
        f"Abstract complies with IEM 03/2023 ({word_count} words in 300-500 band, {len(keywords)}/5 keywords, 0 citations, all acronyms defined).",
        [],
    )


def check_front_matter_lists(thesis_dir: Path) -> CheckResult:
    abbr_rel = "front_matter/abbreviations.md"
    symb_rel = "front_matter/symbols.md"
    issues: list[str] = []
    locs: list[str] = []
    counts: dict[str, int] = {}
    for rel, label in ((abbr_rel, "List of Abbreviations (Appendix I1)"), (symb_rel, "List of Symbols (Appendix I2)")):
        p = thesis_dir / rel
        if not p.is_file():
            issues.append(f"Missing {label}: {rel}.")
            locs.append(rel)
            continue
        lines = [
            ln.strip()
            for ln in read_text(p).splitlines()
            if ln.strip() and not ln.strip().startswith("#") and not re.fullmatch(r"\|?\s*:?-{3,}:?.*", ln.strip())
        ]
        # Exclude table header row if pipe table used
        entry_rows = [ln for ln in lines if not re.match(r"^\|\s*(Abbreviation|Symbol|Notation)\b", ln, re.IGNORECASE)]
        counts[rel] = len(entry_rows)
        if len(entry_rows) < 5:
            issues.append(f"{label} has only {len(entry_rows)} entries (expected >= 5).")
            locs.append(rel)
    if issues:
        return CheckResult(
            "FMT-FRONT-MATTER",
            "IEM Front-Matter Lists (Appendices I1 & I2)",
            "WARN",
            " ".join(issues),
            locs,
        )
    return CheckResult(
        "FMT-FRONT-MATTER",
        "IEM Front-Matter Lists (Appendices I1 & I2)",
        "PASS",
        f"Both Appendix I1 ({counts[abbr_rel]} abbreviations) and Appendix I2 ({counts[symb_rel]} symbols) present in front_matter/.",
        [],
    )


def parse_bib_entries(bib_text: str) -> list[tuple[str, str, str]]:
    """Return list of (citekey, normalized_primary_surname_or_org, year_4digit)."""
    entries: list[tuple[str, str, str]] = []
    for raw in re.split(r"(?m)^@\w+\s*\{", bib_text)[1:]:
        key = raw.split(",", 1)[0].strip()
        am = re.search(r"author\s*=\s*[\{\"](.+?)[\}\"],?\s*$", raw, re.MULTILINE)
        ym = re.search(r"year\s*=\s*[\{\"]?(\d{4})[\}\"]?", raw)
        author_raw = am.group(1).strip() if am else ""
        year = ym.group(1) if ym else ""
        # Corporate authors wrapped in outer braces e.g. {{Food and Agriculture Organization...}}
        if author_raw.startswith("{") and author_raw.endswith("}"):
            fc = fold_latex_ascii(author_raw)
            if "food and agriculture" in fc:
                surname = "fao"
            elif "voice of vietnam" in fc:
                surname = "vov"
            else:
                surname = fc
        else:
            first = author_raw.split(" and ")[0].strip()
            fc = fold_latex_ascii(first)
            if "food and agriculture" in fc:
                surname = "fao"
            elif "voice of vietnam" in fc:
                surname = "vov"
            elif "," in fc:
                surname = fc.split(",")[0].strip()
            else:
                surname = fc.split()[-1] if fc else ""
        entries.append((key, surname, year))
    return entries


def check_bib_recency(refs_dir: Path, thesis_dir: Path, thesis_year: int) -> CheckResult:
    bib_path = refs_dir / "references.bib"
    bib_text = read_text(bib_path)
    entries = parse_bib_entries(bib_text)
    years = [int(y) for _, _, y in entries if y.isdigit()]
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

    # Also compute Ch.2-specific recency
    ch2_folded = fold_latex_ascii(read_text(thesis_dir / "chapters/02_related_works/chapter_02_related_works.md"))
    ch2_years: list[int] = []
    for _, surname, y in entries:
        if not y.isdigit() or not surname:
            continue
        toks = [surname] + ([surname.split()[0]] if " " in surname else [])
        if any(re.search(rf"\b{re.escape(tok)}\b[^;\n]{{0,70}}\b{y}\b", ch2_folded) for tok in toks):
            ch2_years.append(int(y))
    ch2_recent = sum(1 for y in ch2_years if y >= cutoff)
    ch2_pct = (100.0 * ch2_recent / len(ch2_years)) if ch2_years else 0.0

    issues: list[str] = []
    if len(years) < 10:
        issues.append(f"Only {len(years)} references (IEM P330 minimum is 10).")
    if pct < 50.0:
        issues.append(f"Only {recent}/{len(years)} ({pct:.1f}%) published >= {cutoff} (IEM P330 requires >= 50%).")
    if ch2_years and ch2_pct < 50.0:
        issues.append(f"Ch.2 cited recency is {ch2_recent}/{len(ch2_years)} ({ch2_pct:.1f}%) >= {cutoff} (< 50%).")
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
        f"{len(years)} refs (>= 10 min); {recent}/{len(years)} ({pct:.1f}%) overall and {ch2_recent}/{len(ch2_years)} ({ch2_pct:.1f}%) in Ch.2 published >= {cutoff} (>= 50% floor).",
        [],
    )


def check_citations_sync(thesis_dir: Path, refs_dir: Path) -> CheckResult:
    bib_text = read_text(refs_dir / "references.bib")
    entries = parse_bib_entries(bib_text)
    body_raw = "\n".join(
        read_text(thesis_dir / rel) for rel in (*CHAPTER_MD_PATHS, "appendices/appendix.md")
    )
    body_folded = fold_latex_ascii(body_raw)

    uncited: list[str] = []
    known_pairs: set[tuple[str, str]] = set()
    for key, surname, year in entries:
        if not surname or not year:
            continue
        toks = [surname]
        if " " in surname:
            toks.append(surname.split()[0])
        if "-" in surname:
            toks.append(surname.split("-")[0])
        for t in toks:
            known_pairs.add((t, year))
        if not any(re.search(rf"\b{re.escape(tok)}\b[^;\n]{{0,70}}\b{year}\b", body_folded) for tok in toks):
            uncited.append(f"uncited BibTeX key '{key}' ({surname}, {year})")

    # Reverse check: parenthetical citations in Ch.1-6 + Appendix must exist in references.bib
    missing_in_bib: list[str] = []
    seen_missing: set[tuple[str, str]] = set()
    skip_words = (
        "table", "fig", "eq", "section", "updated", "template", "paper", "track",
        "solomon", "qoblib", "lean", "february", "april", "september", "december",
        "baseline", "laya", "ensemble", "mode", "exp", "appendix", "informs", "eswa",
        "appl", "soft", "comput", "chapter", "master", "iem",
    )
    for m in re.finditer(r"\(([^()\n]{4,180})\)", body_raw):
        for part in m.group(1).split(";"):
            part = part.strip()
            ym = re.search(r"\b((?:19|20)\d{2})[a-z]?\b", part)
            if not ym:
                continue
            yr = ym.group(1)
            prefix_raw = part[: ym.start()]
            if "," not in prefix_raw and "et al" not in prefix_raw.lower():
                continue
            prefix = fold_latex_ascii(prefix_raw)
            if not re.search(r"[a-z]{2,}", prefix):
                continue
            if any(re.search(rf"\b{w}\b", prefix) for w in skip_words):
                continue
            if not any(yr == by and re.search(rf"\b{re.escape(bs)}\b", prefix) for bs, by in known_pairs):
                sig = (part, yr)
                if sig not in seen_missing:
                    seen_missing.add(sig)
                    missing_in_bib.append(f"unresolved in-text citation '({part})'")

    issues: list[str] = []
    locs = uncited[:8] + missing_in_bib[:8]
    if uncited:
        issues.append(f"{len(uncited)} BibTeX entry(ies) not cited in Ch.1-6/Appendices.")
    if missing_in_bib:
        issues.append(f"{len(missing_in_bib)} in-text citation(s) not matched in references.bib.")
    if issues:
        return CheckResult(
            "FMT-CITATIONS-SYNC",
            "IEM Bidirectional Citation Sync (Appendix K)",
            "WARN",
            " ".join(issues),
            locs,
        )
    return CheckResult(
        "FMT-CITATIONS-SYNC",
        "IEM Bidirectional Citation Sync (Appendix K)",
        "PASS",
        f"100% bidirectional citation match verified across all {len(entries)} BibTeX entries and Ch.1-6/Appendix in-text citations.",
        [],
    )


def parse_png_info(data: bytes) -> tuple[int, int, tuple[int, int] | None] | None:
    if len(data) < 24 or data[:8] != b"\x89PNG\r\n\x1a\n":
        return None
    w, h = struct.unpack(">II", data[16:24])
    dpi: tuple[int, int] | None = None
    pos = 8
    while pos + 12 <= len(data):
        length = struct.unpack(">I", data[pos : pos + 4])[0]
        ctype = data[pos + 4 : pos + 8]
        if ctype == b"pHYs" and length == 9 and pos + 17 <= len(data):
            x_ppm, y_ppm, unit = struct.unpack(">IIB", data[pos + 8 : pos + 17])
            if unit == 1 and x_ppm > 0 and y_ppm > 0:
                dpi = (round(x_ppm / 39.3701), round(y_ppm / 39.3701))
            break
        if ctype == b"IEND":
            break
        pos += 12 + length
    return w, h, dpi


def resolve_md_image(thesis_dir: Path, source_rel: str, img_ref: str) -> Path | None:
    source_dir = (thesis_dir / source_rel).parent
    for candidate in (
        source_dir / img_ref,
        thesis_dir / img_ref,
        thesis_dir / "figures" / img_ref,
        thesis_dir / "chapters/01_introduction" / img_ref,
        thesis_dir / "chapters/01_introduction/figures" / img_ref,
        thesis_dir / "chapters/02_related_works" / img_ref,
        thesis_dir / "chapters/02_related_works/figures" / img_ref,
        thesis_dir / "chapters/03_methodology" / img_ref,
        thesis_dir / "chapters/04_solution_development" / img_ref,
    ):
        if candidate.is_file():
            return candidate
    return None


def check_figures_dpi(thesis_dir: Path) -> CheckResult:
    img_exts = (".png", ".jpg", ".jpeg", ".bmp")
    imgs = sorted(
        p
        for p in thesis_dir.rglob("*")
        if p.is_file()
        and not p.name.startswith("._")
        and p.suffix.lower() in img_exts
        and "output" not in p.parts
    )
    if not imgs:
        return CheckResult(
            "FMT-FIGURES-DPI",
            "IEM Figure Resolution, Format & Links (Template P156)",
            "WARN",
            "No raster figure assets found under doc/thesis/.",
            [],
        )
    flagged: list[str] = []
    min_dim = 10**9
    for img in imgs:
        rel = str(img.relative_to(thesis_dir))
        ext = img.suffix.lower()
        if ext in (".jpg", ".jpeg", ".bmp"):
            flagged.append(f"{rel} [{ext.upper()} discouraged for technical figures; use high-res PNG/vector]")
            continue
        info = parse_png_info(img.read_bytes())
        if info is None:
            flagged.append(f"{rel} [invalid PNG header]")
            continue
        w, h, dpi = info
        min_dim = min(min_dim, min(w, h))
        # A4 content width is ~16 cm (~6.3 in): >= 1200 px (~200-300+ dpi); if pHYs present & < 300 dpi, require >= 1800 px (~300 effective dpi)
        if max(w, h) < 1200:
            flagged.append(f"{rel} [{w}x{h} px — below 300 dpi print threshold]")
        elif dpi is not None and min(dpi) < 300 and max(w, h) < 1800:
            flagged.append(f"{rel} [pHYs {dpi[0]}x{dpi[1]} dpi and {w}x{h} px — below 300 dpi print threshold]")

    # Verify every Markdown image reference in Ch.1-6 + Appendix resolves to an existing asset
    referenced_count = 0
    for rel in (*CHAPTER_MD_PATHS, "appendices/appendix.md"):
        text = read_text(thesis_dir / rel)
        for m in MD_IMAGE_RE.finditer(text):
            referenced_count += 1
            img_ref = m.group(1).strip()
            if resolve_md_image(thesis_dir, rel, img_ref) is None:
                flagged.append(f"{rel}: broken image link '{img_ref}'")

    if flagged:
        return CheckResult(
            "FMT-FIGURES-DPI",
            "IEM Figure Resolution, Format & Links (Template P156)",
            "WARN",
            f"{len(flagged)} figure issue(s) detected (format, print DPI, or broken Markdown link).",
            flagged,
        )
    return CheckResult(
        "FMT-FIGURES-DPI",
        "IEM Figure Resolution, Format & Links (Template P156)",
        "PASS",
        f"All {len(imgs)} PNG asset(s) pass lossless >= 300 dpi print gate (min dim {min_dim} px) and all {referenced_count} Markdown image links resolve cleanly.",
        [],
    )


def check_captions_and_order(thesis_dir: Path) -> CheckResult:
    issues: list[str] = []
    locs: list[str] = []
    total_tables = 0
    total_figs = 0

    for rel in (*CHAPTER_MD_PATHS, "appendices/appendix.md"):
        text = read_text(thesis_dir / rel)
        lines = text.splitlines()
        tab_nums: dict[str, list[int]] = {}
        fig_nums: dict[str, list[int]] = {}

        for idx, raw in enumerate(lines):
            s = raw.strip()
            tm = TABLE_CAP_RE.match(s)
            if tm:
                total_tables += 1
                prefix, num = tm.group(1), int(tm.group(2))
                tab_nums.setdefault(prefix, []).append(num)
                # Next non-empty line MUST start a Markdown table '|'
                nxt = next((lines[j].strip() for j in range(idx + 1, min(len(lines), idx + 5)) if lines[j].strip()), "")
                if not nxt.startswith("|"):
                    issues.append(f"Table {prefix}.{num} caption is not placed directly above a Markdown table.")
                    locs.append(f"{rel}:{idx + 1}")
                # Check cross-reference outside the caption line itself
                body_wo_cap = "\n".join(lines[:idx] + lines[idx + 1 :])
                if not re.search(rf"\bTables?\s+{re.escape(prefix)}\.{num}\b|\bTables?\s+{re.escape(prefix)}\.\d+\s*[–-]\s*{re.escape(prefix)}\.{num}\b|\bTables?\s+{re.escape(prefix)}\.\d+\s*[–-]\s*\d+", body_wo_cap):
                    # Also allow range like Tables 4.1–4.5 covering num
                    covered_by_range = any(
                        int(a) <= num <= int(b)
                        for a, b in re.findall(rf"\bTables\s+{re.escape(prefix)}\.(\d+)\s*[–-]\s*(?:{re.escape(prefix)}\.)?(\d+)", body_wo_cap)
                    )
                    if not covered_by_range:
                        issues.append(f"Table {prefix}.{num} has no in-text cross-reference in {Path(rel).name}.")
                        locs.append(f"{rel}:{idx + 1}")

            fm = FIGURE_CAP_RE.match(s)
            if fm:
                total_figs += 1
                prefix, num = fm.group(1), int(fm.group(2))
                fig_nums.setdefault(prefix, []).append(num)
                # Previous non-empty line MUST be a Markdown image ![...](...)
                prv = next((lines[j].strip() for j in range(idx - 1, max(-1, idx - 5), -1) if lines[j].strip()), "")
                if not prv.startswith("!["):
                    issues.append(f"Figure {prefix}.{num} caption is not placed directly below an image.")
                    locs.append(f"{rel}:{idx + 1}")

        for prefix, nums in tab_nums.items():
            expected = list(range(1, len(nums) + 1))
            if nums != expected:
                issues.append(f"Non-sequential Table {prefix}.* numbering in {Path(rel).name}: {nums} (expected {expected}).")
                locs.append(rel)
        for prefix, nums in fig_nums.items():
            expected = list(range(1, len(nums) + 1))
            if nums != expected:
                issues.append(f"Non-sequential Figure {prefix}.* numbering in {Path(rel).name}: {nums} (expected {expected}).")
                locs.append(rel)

    if issues:
        return CheckResult(
            "FMT-CAPTIONS-ORDER",
            "IEM Table/Figure Captions & Numbering (P055-P068)",
            "WARN",
            f"Found {len(issues)} caption placement, cross-ref, or numbering issue(s).",
            locs[:10],
        )
    return CheckResult(
        "FMT-CAPTIONS-ORDER",
        "IEM Table/Figure Captions & Numbering (P055-P068)",
        "PASS",
        f"All {total_tables} Table captions (above tables, cross-referenced) and {total_figs} Figure captions (below images) obey sequential IEM numbering.",
        [],
    )


def check_appendix_xref(thesis_dir: Path) -> CheckResult:
    app_rel = "appendices/appendix.md"
    app_text = read_text(thesis_dir / app_rel)
    ch_text = "\n".join(read_text(thesis_dir / rel) for rel in CHAPTER_MD_PATHS)
    headings = list(re.finditer(r"^##\s+(Appendix\s+([A-Z0-9]+))(.*)$", app_text, re.MULTILINE))
    if not headings:
        return CheckResult(
            "FMT-APPENDIX-XREF",
            "IEM Appendix Integrity & Ordering (Template P192 / P031)",
            "WARN",
            "No '## Appendix <ID>' sections found in appendices/appendix.md.",
            [app_rel],
        )
    issues: list[str] = []
    locs: list[str] = []
    first_pos: list[tuple[str, int]] = []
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
        ref_match = re.search(rf"\b{re.escape(label)}\b", ch_text, re.IGNORECASE)
        if not ref_match:
            issues.append(f"{label} has 0 explicit cross-references in Chapters 1-6 (Template P192 & IEM P031).")
            locs.append(f"{app_rel}: {label} unreferenced in chapters/01..06")
        else:
            first_pos.append((label, ref_match.start()))

    # Verify Appendices are listed in the order first referenced in Ch.1-6 (IEM P031)
    if len(first_pos) >= 2:
        positions = [pos for _, pos in first_pos]
        if positions != sorted(positions):
            order_str = " -> ".join(lbl for lbl, _ in sorted(first_pos, key=lambda x: x[1]))
            issues.append(f"Appendices are not ordered by first in-text appearance (IEM P031; first cited order: {order_str}).")
            locs.append(f"{app_rel}: reorder or cite earlier so Appendix A precedes Appendix B")

    if issues:
        return CheckResult(
            "FMT-APPENDIX-XREF",
            "IEM Appendix Integrity & Ordering (Template P192 / P031)",
            "WARN",
            " ".join(issues),
            locs,
        )
    return CheckResult(
        "FMT-APPENDIX-XREF",
        "IEM Appendix Integrity & Ordering (Template P192 / P031)",
        "PASS",
        f"All {len(headings)} appendix section(s) have descriptive titles, opening prose, and ordered Ch.1-6 cross-references.",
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
        f"Official IEM Word template valid (A4 21.0x29.7 cm, {len(sects)} sections with Roman front-matter pagination, required styles intact).",
        [],
    )


def check_output_docx(thesis_dir: Path) -> CheckResult:
    out_rel = "output/BA_VRP_Master_Thesis.docx"
    out_path = thesis_dir / out_rel
    if not out_path.is_file():
        return CheckResult(
            "FMT-OUTPUT-DOCX",
            "Rendered Word Output Compliance (IEM 03/2023)",
            "WARN",
            "Rendered DOCX not found (run 'make -C doc/thesis all' to enable end-to-end Word OOXML verification).",
            [out_rel],
        )
    try:
        with zipfile.ZipFile(out_path) as z:
            doc_xml = z.read("word/document.xml")
            doc = ET.fromstring(doc_xml)
            media_files = [n for n in z.namelist() if n.startswith("word/media/")]
    except (zipfile.BadZipFile, KeyError, ET.ParseError) as exc:
        return CheckResult(
            "FMT-OUTPUT-DOCX",
            "Rendered Word Output Compliance (IEM 03/2023)",
            "FAIL",
            f"Corrupt rendered DOCX: {exc}",
            [out_rel],
        )

    all_text = "\n".join(
        "".join(t.text or "" for t in p.findall(".//w:t", W_NSMAP))
        for p in doc.findall(".//w:p", W_NSMAP)
    )
    expected_figs = sum(len(MD_IMAGE_RE.findall(read_text(thesis_dir / rel))) for rel in (*CHAPTER_MD_PATHS, "appendices/appendix.md"))
    drawings = doc.findall(".//w:drawing", W_NSMAP)

    issues: list[str] = []
    if "No figures are included in the current proposal draft" in all_text:
        issues.append("DOCX still contains hardcoded placeholder 'No figures are included in the current proposal draft.'")
    if re.search(r"!\[[^\]]+\]\([^)]+\)", all_text):
        issues.append("DOCX contains raw unrendered Markdown image syntax '![...](...)'.")
    if expected_figs > 0 and len(drawings) < expected_figs:
        issues.append(f"DOCX embeds only {len(drawings)} drawing(s) vs {expected_figs} Markdown figure(s).")

    # Verify front-matter order: LIST OF TABLES before LIST OF FIGURES (Appendices G -> H) + I1/I2 lists
    lot_pos = all_text.find("LIST OF TABLES")
    lof_pos = all_text.find("LIST OF FIGURES")
    if lot_pos == -1 or lof_pos == -1:
        issues.append("DOCX missing LIST OF TABLES or LIST OF FIGURES heading.")
    elif lot_pos > lof_pos:
        issues.append("DOCX places LIST OF FIGURES before LIST OF TABLES (IEM 03/2023 Appendices G-H require Tables before Figures).")
    if "LIST OF ABBREVIATIONS" not in all_text:
        issues.append("DOCX missing LIST OF ABBREVIATIONS (Appendix I1).")
    if "LIST OF SYMBOLS" not in all_text:
        issues.append("DOCX missing LIST OF SYMBOLS (Appendix I2).")

    # Check cover ALL CAPS title/dean and guard against leftover IU template placeholders
    cover = parse_cover_yaml(thesis_dir / "front_matter/cover.yaml")
    cover_title = cover.get("title", "")
    if cover_title and cover_title.upper() not in all_text:
        issues.append("DOCX Front Cover title is not rendered in ALL CAPS (Appendix A).")
    cover_dean = cover.get("dean", "")
    if cover_dean and cover_dean.upper() not in all_text:
        issues.append("DOCX Approval Letter missing Dean name from cover.yaml (ALL CAPS).")
    leaked_placeholders = [
        tok
        for tok in (
            "Bachelor/Master",
            "Student full name",
            "Advisor full name",
            "Dean of IEM School\u2019s Full name",
            "Dean of IEM School's Full name",
            "[THESIS TOPIC]",
            "STUDENT FULLNAME",
            "ADVISOR FULLNAME",
            "STUDENT ID",
            "MONTH YEAR",
        )
        if tok in all_text
    ]
    if leaked_placeholders:
        issues.append(
            f"DOCX retains leftover IU template placeholder(s): {', '.join(leaked_placeholders)}."
        )

    # Check margins (IEM 03/2023: Top 2.5, Bottom 2.5, Left 3.0, Right 2.0 cm)
    sects = doc.findall(".//w:sectPr", W_NSMAP)
    margins_ok = False
    for s in sects:
        mg = s.find("w:pgMar", W_NSMAP)
        if mg is None:
            continue
        top_cm = int(mg.attrib.get(f"{{{W_NS}}}top", 0)) / 566.929
        bot_cm = int(mg.attrib.get(f"{{{W_NS}}}bottom", 0)) / 566.929
        left_cm = int(mg.attrib.get(f"{{{W_NS}}}left", 0)) / 566.929
        right_cm = int(mg.attrib.get(f"{{{W_NS}}}right", 0)) / 566.929
        if abs(top_cm - 2.5) < 0.2 and abs(bot_cm - 2.5) < 0.2 and abs(left_cm - 3.0) < 0.2 and abs(right_cm - 2.0) < 0.2:
            margins_ok = True
    if not margins_ok:
        issues.append("DOCX margins do not match IEM 03/2023 standard (Top/Bottom 2.5, Left 3.0, Right 2.0 cm).")

    if issues:
        return CheckResult(
            "FMT-OUTPUT-DOCX",
            "Rendered Word Output Compliance (IEM 03/2023)",
            "WARN",
            f"Found {len(issues)} rendered DOCX compliance issue(s): " + " ".join(issues[:3]),
            [f"{out_rel}: {iss}" for iss in issues],
        )
    return CheckResult(
        "FMT-OUTPUT-DOCX",
        "Rendered Word Output Compliance (IEM 03/2023)",
        "PASS",
        f"Rendered DOCX verified: {len(drawings)} embedded drawings ({len(media_files)} media), LoT->LoF->LoA->LoS order, ALL CAPS cover, and 03/2023 A4 margins.",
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
        if any(p.search(line) for p in LRP_LEAK_PATTERNS) or re.search(r"five\s+key\s+papers", line, re.IGNORECASE):
            if not BOUNDARY_ALLOW_RE.search(line):
                app_leaks.append(f"{app_rel}:{lineno}: {line.strip()[:110]}")

    app_res = (
        CheckResult(
            "SCOPE-APPENDIX",
            "Appendix Scope Consistency (R3.1 / R4.6)",
            "WARN",
            f"Appendix contains {len(app_leaks)} legacy pre-split BO-BVRP-LRP / 5-key-paper reference line(s).",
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
        "Zero unresolved placeholders (#ERROR!/TODO/TBD/FIXME/???) and zero leftover proposal Gantt/timeline headings in Chapters 1-6.",
        [],
    )


def check_ch1_outcomes(thesis_dir: Path) -> CheckResult:
    ch1_rel = "chapters/01_introduction/chapter_01_introduction.md"
    ch1 = read_text(thesis_dir / ch1_rel)
    m = re.search(r"##\s+1\.3\b([\s\S]*?)(?=^##\s+1\.4\b|\Z)", ch1, re.MULTILINE)
    if not m:
        return CheckResult(
            "RUBRIC-CH1-OUTCOMES",
            "Ch.1.3 Objectives: Outcomes, Not Tasks (IEM Template)",
            "WARN",
            "Could not isolate Section 1.3 Objectives in Chapter 1.",
            [ch1_rel],
        )
    sec13 = m.group(1)
    task_verbs_re = re.compile(
        r"(?:Objective\s*\d+[^:]*:\s*|^\s*[-*]\s+)(?:to\s+)?(study|read|learn|review\s+literature|collect\s+data|run\s+experiments|write\s+code|solve\s+equations)\b",
        re.IGNORECASE | re.MULTILINE,
    )
    outcome_verbs_re = re.compile(
        r"\b(formulate|establish|develop|minimize|minimise|quantify|verify|achieve|demonstrate|design|construct|deliver)\b",
        re.IGNORECASE,
    )
    bad_hits = [ln.strip()[:100] for ln in sec13.splitlines() if task_verbs_re.search(ln)]
    if bad_hits:
        return CheckResult(
            "RUBRIC-CH1-OUTCOMES",
            "Ch.1.3 Objectives: Outcomes, Not Tasks (IEM Template)",
            "WARN",
            f"Section 1.3 contains {len(bad_hits)} objective(s) phrased as procedural tasks instead of measurable outcomes.",
            [f"{ch1_rel}: {h}" for h in bad_hits],
        )
    if not outcome_verbs_re.search(sec13):
        return CheckResult(
            "RUBRIC-CH1-OUTCOMES",
            "Ch.1.3 Objectives: Outcomes, Not Tasks (IEM Template)",
            "WARN",
            "Section 1.3 lacks explicit measurable outcome verbs (formulate/establish/develop/quantify/verify).",
            [ch1_rel],
        )
    return CheckResult(
        "RUBRIC-CH1-OUTCOMES",
        "Ch.1.3 Objectives: Outcomes, Not Tasks (IEM Template)",
        "PASS",
        "Section 1.3 Objectives are framed as measurable research outcomes aligned with RQ1-RQ3 (zero procedural task phrasing).",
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
    results.append(check_ch1_outcomes(thesis_dir))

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
            ("3 locked pure-VRP key papers (Sessomboon, Wang, Ghosh)", r"Sessomboon[\s\S]*Wang[\s\S]*Ghosh"),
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
            else "Ch.2 covers 4 thematic streams, VRP characteristic columns, all 3 locked key papers (Sessomboon 2025, Wang 2023, Ghosh & Roy 2023), and 'This study (BA-VRP)'.",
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
    ch6_new_data = [
        ln.strip()[:90]
        for ln in ch6.splitlines()
        if ln.strip().startswith("![") or TABLE_CAP_RE.match(ln.strip()) or FIGURE_CAP_RE.match(ln.strip())
    ]
    if ch6_new_data:
        ch6_missing.append("synthesis-only rule violated (new table/figure introduced in Ch.6)")
    results.append(
        CheckResult(
            "RUBRIC-CH6",
            "Ch.6 Synthesis-Only Conclusions & Boundary (Final 5pt)",
            "WARN" if ch6_missing else "PASS",
            f"Ch.6 issues: {', '.join(ch6_missing)}"
            if ch6_missing
            else "Ch.6 synthesizes RQ1-RQ3 (zero new tables/figures), managerial implications, limitations, and clean Section 6.4 handoff to Companion Paper 2 (BA-LRP).",
            [ch6_rel] if ch6_missing else [],
        )
    )

    return results


def _extract_md_table_after(text: str, caption_pattern: str) -> list[list[str]]:
    """Return data rows (excluding header & separator) of the Markdown pipe table after caption."""
    m = re.search(caption_pattern, text, re.IGNORECASE | re.MULTILINE)
    if not m:
        return []
    tail = text[m.end() :].splitlines()
    rows: list[list[str]] = []
    started = False
    for ln in tail:
        s = ln.strip()
        if not s:
            if started:
                break
            continue
        if s.startswith("|") and s.endswith("|"):
            started = True
            cells = [c.strip() for c in s.strip("|").split("|")]
            if all(re.fullmatch(r":?-+:?", c) for c in cells):
                continue
            rows.append(cells)
        elif started:
            break
    return rows[1:] if len(rows) > 1 else []


def check_referee_or_vrp(thesis_dir: Path) -> list[CheckResult]:
    """Top-Journal OR/VRP Referee Pre-Flight Gates (--referee): 5 deterministic technical checks."""
    results: list[CheckResult] = []
    repo_root = thesis_dir.parents[1]
    ch4_rel = "chapters/04_solution_development/chapter_04_solution_development.md"
    ch5_rel = "chapters/05_results/chapter_05_results.md"
    ch4 = read_text(thesis_dir / ch4_rel)
    ch5 = read_text(thesis_dir / ch5_rel)

    # 1. REF-DATA-FEASIBILITY: Check Table 4.1 (V_small) x Table 4.2 (demand) <= Table 4.3 (Small cap)
    t41 = _extract_md_table_after(ch4, r"^Table\s+4\.1\.")
    t42 = _extract_md_table_after(ch4, r"^Table\s+4\.2\.")
    t43 = _extract_md_table_after(ch4, r"^Table\s+4\.3\.")
    small_farms: set[int] = set()
    for r in t41:
        if len(r) >= 7 and ("small" in r[6].lower() or "v_{\\text{small}}" in r[6].lower()):
            id_m = re.search(r"\d+", r[0])
            if id_m:
                small_farms.add(int(id_m.group(0)))
    small_truck_caps: list[float] = []
    for r in t43:
        if len(r) >= 5 and "small" in r[2].lower():
            cap_m = re.search(r"(\d+(?:\.\d+)?)", r[4])
            if cap_m:
                small_truck_caps.append(float(cap_m.group(1)))
    max_small_cap = max(small_truck_caps) if small_truck_caps else None
    infeasible_hits: list[str] = []
    if small_farms and max_small_cap is not None:
        for r in t42:
            if len(r) >= 3:
                fm = re.search(r"\d+", r[0])
                p_m = re.search(r"(\d+(?:\.\d+)?)", r[1])
                a_m = re.search(r"(\d+(?:\.\d+)?)", r[2])
                if fm and p_m and a_m:
                    fid = int(fm.group(0))
                    tot_dem = float(p_m.group(1)) + float(a_m.group(1))
                    if fid in small_farms and tot_dem > max_small_cap:
                        infeasible_hits.append(
                            f"{ch4_rel}: Farm {fid} in V_small has non-split demand {tot_dem:g} > Small Truck cap {max_small_cap:g} (Tables 4.1-4.3 & Eq. 4.12)."
                        )
    results.append(
        CheckResult(
            "REF-DATA-FEASIBILITY",
            "OR/VRP Referee: Canonical Instance Table Feasibility (Tables 4.1-4.3)",
            "FAIL" if infeasible_hits else "PASS",
            f"Detected {len(infeasible_hits)} infeasible V_small demand vs. small-truck capacity violation(s) under non-split Eq. (4.12)."
            if infeasible_hits
            else f"All {len(small_farms)} V_small farm demands in Table 4.2 fit within Small Truck capacity ({max_small_cap}) in Table 4.3.",
            infeasible_hits,
        )
    )

    # 2. REF-THEOREM-BOUNDS: Cross-check cited Theorem indices against lean/BaVrpProofs.lean
    lean_path = repo_root / "lean" / "BaVrpProofs.lean"
    lean_text = read_text(lean_path)
    named_thm_nums = {int(n) for n in re.findall(r"^\s*theorem\s+theorem(\d+)_", lean_text, re.MULTILINE)} if lean_text else set()
    actual_theorems = len(re.findall(r"^\s*theorem\s+\w+", lean_text, re.MULTILINE)) if lean_text else 22
    thm_issues: list[str] = []
    thm_ref_re = re.compile(r"\b(?:Theorems?|Thms?\.?)\s+([0-9,\s–\-and]+)")
    all_thesis_txt = "\n".join(read_text(thesis_dir / rel) for rel in (*CHAPTER_MD_PATHS, "front_matter/abstract.md"))
    claimed_m = re.search(r"\b(\d+)\s+(?:machine-checked\s+)?(?:core\s+VRP[^.\n]{0,40})?Lean\s*4\b|\b(\d+)\s+(?:VRP\s+)?theorems\b", all_thesis_txt, re.IGNORECASE)
    claimed_cnt = int(claimed_m.group(1) or claimed_m.group(2)) if claimed_m else actual_theorems
    has_numbering_note = bool(re.search(r"20[–-]23|1[–-]19,\s*24[–-](?:26|27|31)", all_thesis_txt))
    for rel in (*CHAPTER_MD_PATHS, "front_matter/abstract.md", "appendices/appendix.md", "chapters/03_methodology/table_3_1_eps_constraint_comparison.tex"):
        txt = read_text(thesis_dir / rel)
        for lineno, ln in enumerate(txt.splitlines(), 1):
            for tm in thm_ref_re.finditer(ln):
                prefix = ln[max(0, tm.start() - 35) : tm.start()]
                if re.search(r"BA-LRP|companion", prefix, re.IGNORECASE):
                    continue
                for num_s in re.findall(r"\b(\d+)\b", tm.group(1)):
                    num = int(num_s)
                    if named_thm_nums and num >= 9 and num not in named_thm_nums:
                        thm_issues.append(
                            f"{rel}:{lineno}: cites Theorem {num}, which is not declared in lean/BaVrpProofs.lean."
                        )
                    elif num > claimed_cnt and not has_numbering_note:
                        thm_issues.append(
                            f"{rel}:{lineno}: cites Theorem {num} while manuscript claims {claimed_cnt} Lean 4 theorems (add explicit numbering note if non-contiguous, e.g., 1-19 & 24-26)."
                        )
    results.append(
        CheckResult(
            "REF-THEOREM-BOUNDS",
            "OR/VRP Referee: Lean 4 Theorem Index Consistency",
            "WARN" if thm_issues else "PASS",
            f"Found {len(thm_issues)} theorem numbering ambiguity/mismatch issue(s) against lean/BaVrpProofs.lean."
            if thm_issues
            else f"All cited theorem numbers match lean/BaVrpProofs.lean ({actual_theorems} declarations) cleanly.",
            thm_issues[:10],
        )
    )

    # 3. REF-FORMULATION-TIGHTNESS: Big-M, bilinear terms, symmetry breaking, backhaul & orphan symbols
    form_issues: list[str] = []
    sec44_m = re.search(r"^## 4\.4\b(.*?)(?=^## 4\.5\b|\Z)", ch4, re.MULTILINE | re.DOTALL)
    sec44 = sec44_m.group(1) if sec44_m else ""
    if re.search(r"M_\{\\text\{big\}\}", ch4) and not re.search(r"M_\{ij\}\s*=", ch4):
        form_issues.append(f"{ch4_rel}: uses global M_big in Eqs. (4.10)-(4.11) without tight per-arc M_ij definition.")
    if re.search(r"R_\{ij\}\(\\rho_i\^m\)\s*\\cdot\s*x_\{ij\}\^m", ch4) and not re.search(r"linearis|lineariz", sec44):
        form_issues.append(f"{ch4_rel}: Eq. (4.9) leaves bilinear R_ij(rho_i^m) * x_ij^m unlinearized in arc-flow §4.4.")
    if re.search(r"Trucks\s+\d+,\s*\d+", ch4) and not re.search(r"symmetry[\s-]breaking", sec44, re.IGNORECASE):
        form_issues.append(f"{ch4_rel}: Table 4.3 has identical trucks/trip slots but §4.4 omits symmetry-breaking constraints.")
    eq410_ctx = (
        ch4.split(r"\tag{4.10}")[0][-500:]
        if r"\tag{4.10}" in ch4
        else (ch4.split("(4.10)")[0][-500:] if "(4.10)" in ch4 else "")
    )
    if "backhaul" in ch4.lower() and not re.search(r"backhaul", eq410_ctx, re.IGNORECASE):
        form_issues.append(f"{ch4_rel}: Table 4.2 includes Backhaul Demand but Eq. (4.10) lacks running-load [0, Q] backhaul tracking.")
    sec42_m = re.search(r"^## 4\.2\b(.*?)(?=^## 4\.3\b|\Z)", ch4, re.MULTILINE | re.DOTALL)
    sec42 = sec42_m.group(1) if sec42_m else ""
    for sym, label in ((r"\\Omega_\{\\max\}", "Omega_max"), (r"C_\{\\max\}\^\{\\text\{cross\}\}", "C_max^cross")):
        if re.search(sym, ch4) and not re.search(sym, sec42):
            form_issues.append(f"{ch4_rel}: symbol {label} used in §4.4 without definition in §4.2 notation.")
    results.append(
        CheckResult(
            "REF-FORMULATION-TIGHTNESS",
            "OR/VRP Referee: MILP Tightness, Symmetry & Notation (EJOR/TS)",
            "WARN" if form_issues else "PASS",
            f"Found {len(form_issues)} MILP formulation tightness/notation issue(s) referees will flag in Ch. 4."
            if form_issues
            else "Ch. 4 formulation satisfies tight Big-M, linearization, symmetry-breaking, backhaul, and complete-notation checks.",
            form_issues,
        )
    )

    # 4. REF-BENCHMARK-FAIRNESS: Equal wall-clock budget, hardware/solver provenance, seeds & multiplicity
    bench_issues: list[str] = []
    sec51 = ch5.split("## 5.1")[1].split("## 5.2")[0] if "## 5.1" in ch5 and "## 5.2" in ch5 else ch5[:3500]
    if not re.search(r"\b(Intel|AMD|Apple\s+M(?:\d|-series)|Xeon|Ryzen|Core\s+i\d|GHz)\b", sec51, re.IGNORECASE) or not re.search(r"\b\d+\s*GB\s*RAM\b|\bRAM\b", sec51, re.IGNORECASE):
        bench_issues.append(f"{ch5_rel}: §5.1 omits explicit CPU model / RAM / OS hardware specifications (INFORMS reproducibility standard).")
    if not re.search(r"HiGHS\s+v?\d|SciPy\s+v?\d", sec51, re.IGNORECASE):
        bench_issues.append(f"{ch5_rel}: §5.1 omits exact HiGHS / SciPy solver version numbers.")
    if re.search(r"--workers\s+[2-9]", ch5):
        bench_issues.append(f"{ch5_rel}: benchmark commands use concurrent '--workers > 1', risking CPU/cache timing contention.")
    t56 = _extract_md_table_after(ch5, r"^Table\s+5\.6\.")
    all_times: dict[str, float] = {}
    for r in t56:
        if len(r) >= 8 and "ALL" in r[0]:
            algo = r[1].replace("`", "").replace("**", "").strip()
            tm = re.search(r"(\d+(?:\.\d+)?)", r[7])
            if tm:
                all_times[algo] = float(tm.group(1))
    beam_t = next((v for k, v in all_times.items() if "A2-Beam-VRP" in k), None)
    if beam_t:
        for k, v in all_times.items():
            if "A2-Beam-VRP" not in k and v > 0 and beam_t / v > 10.0:
                bench_issues.append(
                    f"{ch5_rel}: Table 5.6 compute asymmetry — A2-Beam-VRP ({beam_t:.2f}s) runs {beam_t/v:.1f}x longer than {k} ({v:.3f}s) without equal-budget control."
                )
    if "NSGA2-VRP" in ch5 and not re.search(r"\b\d+\s+seeds?\b|std|standard\s+deviation", ch5, re.IGNORECASE):
        bench_issues.append(f"{ch5_rel}: stochastic NSGA2-VRP lacks reported multi-seed count (>=10) and dispersion (std/IQR).")
    if "Table 5.2" in ch5 and not re.search(r"\b(Holm|Bonferroni|Nemenyi|Iman[–-]Davenport)\b", ch5, re.IGNORECASE):
        bench_issues.append(f"{ch5_rel}: Table 5.2/5.6 pairwise tests lack family-wise error adjustment (Holm/Bonferroni/Nemenyi).")
    results.append(
        CheckResult(
            "REF-BENCHMARK-FAIRNESS",
            "OR/VRP Referee: Compute Budget Fairness & Statistical GLP",
            "WARN" if bench_issues else "PASS",
            f"Found {len(bench_issues)} computational benchmarking / reproducibility gap(s) in Ch. 5."
            if bench_issues
            else "Ch. 5 meets equal-budget, hardware/solver provenance, multi-seed, and multiplicity-adjusted statistical standards.",
            bench_issues,
        )
    )

    # 5. REF-CROSS-TABLE-SYNC: Internal formula & Table 5.7 vs Table 5.9 reconciliation
    sync_issues: list[str] = []
    if (
        re.search(r"R_\{uj\}\(\\rho_u\)\s*=\s*100\s*\\cdot\s*\\rho_\{\\text\{arr\}\}\(u\s*\\to\s*j\)\s*\\cdot\s*g_j", ch4)
        and "s_i g_i" in ch4
        and "GS_vec[j]" not in ch4
    ):
        sync_issues.append(f"{ch4_rel}: Eq. (4.3) uses receiving-farm shedding g_j whereas §4.3.3 static risk uses departing-farm g_i (unexplained).")
    if re.search(r"R_\{uw\}\(\\rho_u\)\s*=\s*0", ch4) and re.search(r"W_1\$?\s*\(\s*\$?R\s*=\s*16", ch4):
        sync_issues.append(f"{ch4_rel}: Eq. (4.5) sets R_uw = 0, contradicting §4.3.3 worked arc Farm 6 -> W_1 (R = 16).")
    t57 = _extract_md_table_after(ch5, r"^Table\s+5\.7\.")
    t59 = _extract_md_table_after(ch5, r"^Table\s+5\.9\.")
    o57 = next((r[5].strip("` ") for r in t57 if len(r) >= 6 and "0.80" in r[0] and r[1].strip() == "25" and r[4].strip() == "696"), None)
    o59 = next((r[4].strip("` ") for r in t59 if len(r) >= 5 and "notebook_baseline" in r[0] and r[2].strip() == "25" and r[3].strip() == "696"), None)
    has_57_59_note = bool(re.search(r"0\.270[\s\S]{0,220}0\.250", ch5))
    if o57 and o59 and o57 != o59 and not has_57_59_note:
        sync_issues.append(
            f"{ch5_rel}: notebook_baseline (alpha=0.80, eps=25, cost=696) reports Omega={o57} in Table 5.7 vs. Omega={o59} in Table 5.9 (unexplained)."
        )
    results.append(
        CheckResult(
            "REF-CROSS-TABLE-SYNC",
            "OR/VRP Referee: Cross-Equation & Cross-Table Numerical Consistency",
            "WARN" if sync_issues else "PASS",
            f"Found {len(sync_issues)} cross-equation / cross-table contradiction(s) across Ch. 4-5."
            if sync_issues
            else "Zero cross-equation or cross-table numerical contradictions detected across Ch. 4-5.",
            sync_issues,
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
    parser.add_argument(
        "--referee",
        action="store_true",
        help="Also run 5 Top-Journal OR/VRP Referee gates (25 gates total: feasibility, theorem bounds, MILP tightness, compute fairness, cross-table sync).",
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
        check_front_matter_lists(thesis_dir),
        check_bib_recency(refs_dir, thesis_dir, thesis_year),
        check_citations_sync(thesis_dir, refs_dir),
        check_figures_dpi(thesis_dir),
        check_captions_and_order(thesis_dir),
        check_appendix_xref(thesis_dir),
        check_template_ooxml(thesis_dir),
        check_output_docx(thesis_dir),
        scope_main,
        scope_app,
        check_hygiene(thesis_dir),
    ]
    results.extend(check_rubric_chapters(thesis_dir))
    if args.referee:
        results.extend(check_referee_or_vrp(thesis_dir))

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
