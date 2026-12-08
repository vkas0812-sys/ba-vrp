#!/usr/bin/env python3
"""Deterministic IEM-IU & Advisor (Dr. Hà Thị Xuân Chi) rubric pre-flight auditor for doc/thesis/.

Checks:
  1. Source structure & standalone Q1 LaTeX tables completeness.
  2. IEM-IU formatting gates: Abstract 300-500 word band, Keywords presence, numbered headings,
     zero unresolved placeholders (TODO/TBD/FIXME/#ERROR!), and zero leftover proposal Gantt timelines.
  3. Fixed-Station BA-VRP scope guard (R4.6): detects unguarded endogenous BA-LRP / binary y_w
     leakage in Chapters 1-5 and flags legacy BO-BVRP-LRP / 5-key-paper residue in Appendices.
  4. Advisor rubric coverage markers across Midway (20-40-30-10) and Final (10-10-30-35-5-10):
     - Ch. 1: Fact & Figure quantitative grounding, ASF catastrophe chain, RQ1-RQ3, Scope.
     - Ch. 2: 4 thematic streams, Table 2.1 VRP taxonomy, Table 2.2 locked 3 pure-VRP key papers.
     - Ch. 3-4: Design alternatives (A0/A1/A2-Profile), 5W1H data mapping, I-P-O handshake,
       SVNS -> TFN -> right alpha-cut, separated transport vs. biosecurity constraints, multi-scale solvers.
     - Ch. 5: 4 result pillars (efficiency/head-to-head baseline, 3-layer exact verification,
       multi-parameter sensitivity + TFN spread audit, multi-scale Solomon & economic/biosecurity impact).
     - Ch. 6: RQ synthesis, managerial implications, limitations, Section 6.4 companion BA-LRP boundary.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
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


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8") if path.is_file() else ""


def count_abstract_words(md_text: str) -> tuple[int, bool]:
    has_keywords = False
    body_lines: list[str] = []
    for raw in md_text.splitlines():
        stripped = raw.strip()
        if not stripped or stripped.startswith("#"):
            continue
        if re.match(r"^\*{0,2}keywords\s*:\*{0,2}", stripped, re.IGNORECASE):
            has_keywords = True
            continue
        body_lines.append(stripped)
    cleaned = " ".join(body_lines)
    # Collapse inline LaTeX commands/delimiters to single tokens so equations don't inflate word count
    cleaned = re.sub(r"\\\(|\\\)|\$\$|\$", " ", cleaned)
    cleaned = re.sub(r"[*_`]", "", cleaned)
    words = [w for w in cleaned.split() if any(ch.isalnum() for ch in w)]
    return len(words), has_keywords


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


def check_abstract(thesis_dir: Path) -> CheckResult:
    abs_path = thesis_dir / "front_matter" / "abstract.md"
    text = read_text(abs_path)
    word_count, has_keywords = count_abstract_words(text)
    issues: list[str] = []
    if not (300 <= word_count <= 500):
        issues.append(f"Abstract body has {word_count} words (IEM-IU regulation requires 300-500 words).")
    if not has_keywords:
        issues.append("Missing '**Keywords:**' line at the end of front_matter/abstract.md.")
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
            "IEM Format (Criterion 4/6)",
            "WARN",
            " ".join(issues),
            ["front_matter/abstract.md"],
        )
    return CheckResult(
        "FMT-ABSTRACT",
        "IEM Format (Criterion 4/6)",
        "PASS",
        f"Abstract complies with IEM-IU 300-500 word rule ({word_count} words), includes Keywords, and covers purpose, methods, solvers, and results.",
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
            "Appendix Consistency (R3.1 / R4.6)",
            "WARN",
            f"Appendix contains {len(app_leaks)} legacy pre-split BO-BVRP-LRP / 5-key-paper reference line(s); review for historical labeling or Fixed-Station alignment.",
            app_leaks[:8],
        )
        if app_leaks
        else CheckResult(
            "SCOPE-APPENDIX",
            "Appendix Consistency (R3.1 / R4.6)",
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

    # Ch. 1: Fact & Figure + Causal Chain + RQ1-3 + Scope (Midway C1 / Final C1)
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

    # Ch. 2: Thematic Streams + VRP Feature Matrix + 3 Locked Key Papers (Midway C1 / Final C2)
    ch2_rel = "chapters/02_related_works/chapter_02_related_works.md"
    ch2 = read_text(thesis_dir / ch2_rel) + "\n" + read_text(
        thesis_dir / "chapters/02_related_works/table_2_1_literature_comparison.tex"
    ) + "\n" + read_text(
        thesis_dir / "chapters/02_related_works/table_2_2_key_paper_comparison.tex"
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

    # Ch. 3 & Ch. 4: Flowchart/Alternatives + 5W1H + IPO + Formulation (Midway 40pt / Final 30pt)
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
            ("multi-scale exact (A2-Profile) + matheuristic (A2-Beam-VRP)", r"\bA2-Profile\b[\s\S]*\bA2-Beam-VRP\b"),
        )
        if not re.search(pat, ch34, re.IGNORECASE)
    ]
    results.append(
        CheckResult(
            "RUBRIC-CH3-4",
            "Ch.3-4 Methodology, 5W1H & I-P-O Design (Midway 40pt / Final 30pt)",
            "WARN" if ch34_missing else "PASS",
            f"Missing Ch.3-4 advisor signals: {', '.join(ch34_missing)}"
            if ch34_missing
            else "Ch.3-4 verify competing design alternatives, sequential I-P-O handshake, 5W1H parameter mapping, SVNS->TFN->alpha-cut, and multi-scale A2-Profile + A2-Beam-VRP design.",
            [ch3_rel, ch4_rel] if ch34_missing else [],
        )
    )

    # Ch. 5: 4 Mandatory Result Pillars (Midway 30pt / Final 35pt)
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

    # Ch. 6: Conclusion, Managerial Implications, Companion Boundary (Final 5pt)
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
        "# IEM-IU & Advisor Rubric Pre-Flight Audit (`BA-VRP`)",
        "",
        f"- **Thesis Directory:** `{thesis_dir}`",
        f"- **Overall Status:** **{overall}** (`{counts['PASS']}` PASS, `{counts['WARN']}` WARN, `{counts['FAIL']}` FAIL)",
        "",
        "| Check ID | Rubric / Governance Category | Status | Summary |",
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

    results: list[CheckResult] = [
        check_structure(thesis_dir, refs_dir),
        check_abstract(thesis_dir),
    ]
    scope_main, scope_app = check_scope_guard(thesis_dir)
    results.extend([scope_main, scope_app, check_hygiene(thesis_dir)])
    results.extend(check_rubric_chapters(thesis_dir))

    if args.json:
        payload = {
            "thesis_dir": str(thesis_dir),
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
