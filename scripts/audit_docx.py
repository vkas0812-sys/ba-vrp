#!/usr/bin/env python3
"""Independent rendered-DOCX editorial & provenance audit tool for the BA-VRP thesis.

Inspects ``word/document.xml`` directly inside built ``.docx`` artifacts (not Markdown source)
and audits:
  1. Body prose word counts, bold/italic density by chapter and section (2- & 3-level),
     plus 3-way bold decomposition (lead-in headers, entity/solver names, claim emphasis).
  2. Leaked raw Markdown/HTML/LaTeX delimiters separated cleanly from intentional
     technical syntax (file globs, CLI flags, benchmark IDs) and ASCII prose operators.
  3. Internal filenames mentioned in Chapters 1-6 (counts, multi-file parentheticals,
     lead-in placement before claims, Appendix C cross-coverage, and Git-tree resolution,
     excluding external https:// URLs).
  4. Domain & claim-strength vocabulary frequencies with heuristic/qualifier context audit.
"""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from dataclasses import dataclass
import fnmatch
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import zipfile
from typing import Any

from lxml import etree

WORD_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
MATH_NS = "http://schemas.openxmlformats.org/officeDocument/2006/math"
W = f"{{{WORD_NS}}}"
M = f"{{{MATH_NS}}}"

WORD_TOKEN_RE = re.compile(r"[A-Za-z0-9]+(?:[-'’][A-Za-z0-9]+)*")
CHAPTER_HEAD_RE = re.compile(r"^Chapter\s+([1-6])\b", re.IGNORECASE)
APPENDIX_SEC_RE = re.compile(r"^Appendix\s+([A-Z])\b")
SEC_NUM_RE = re.compile(r"^(\d+(?:\.\d+)+)\b")
CAPTION_RE = re.compile(r"^(Table|Figure)\s+[A-Za-z0-9]+\.\d+\.")

URL_RE = re.compile(r"https?://\S+")
FILE_MENTION_RE = re.compile(
    r"\b(?:[A-Za-z0-9_.*-]+/)*[A-Za-z0-9_.*-]+\."
    r"(?:py|cpp|hpp|h|c|so|bin|csv|json|md|tex|lean|vrp|sol|txt|yaml|yml|docx|pdf|png|sh)\b"
)
BIN_TARGET_RE = re.compile(r"\b[A-Za-z0-9_]+_bin\b")
PAREN_GROUP_RE = re.compile(r"\(([^()]{4,400})\)")
SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9(])")

TARGET_VOCAB = (
    "exact",
    "cost",
    "risk",
    "strictly",
    "eliminates",
    "certified",
    "optimal",
    "verified",
    "proven",
    "globally",
    "global",
    "heuristic",
    "matheuristic",
    "metaheuristic",
)

HEURISTIC_TERMS_RE = re.compile(
    r"\b(?:A2-Beam(?:-VRP|-FullSpec)?|Evo-HGS-LNS(?:-9C)?|NSGA2-VRP|ALNS|"
    r"Wang2023-A[34]|PostPolish(?:_StrictDom)?)\b"
)
QUALIFIER_TERMS_RE = re.compile(
    r"\b(?:calibrat\w*|target\w*|pool|harvested|not\s+global\w*|heuristic|matheuristic|"
    r"metaheuristic|vs\.|versus|against|non-exact|approximate|gap)\b",
    re.IGNORECASE,
)

KNOWN_ENTITY_RE = re.compile(
    r"^(?:A2-Profile|A2-Beam-VRP|A2-Beam-FullSpec|A2-Beam|Evo-HGS-LNS-9C|PostPolish_StrictDom|"
    r"Baldacci|Wang2023-A[134]|Wang2023|NSGA2-VRP|ALNS-Base-9C|Theorem|Theorems|Tier|Track|"
    r"Exp|H[1-4]|RQ[1-3]|R4\.\d+|G[1-9]|BA-VRP|BA-LRP|SVNS|TFN|MILP|ESPPRC|C&D|CVRP|QOBLIB|"
    r"Full|Static|Memory|SINTEF|Solomon|Table|Figure|Appendix|Section)$"
)

KNOWN_BUILD_TARGETS = {
    "bavrp_profile_bin",
    "bavrp_profile_gen_bin",
    "join_only_bin",
    "join_only_gen_bin",
    "libch4srprice.so",
    "libbavrpsrprice_gen.so",
    "libbavrpbeam.so",
    "libbavrpfullspec.so",
    "bavrp_fuzzy_engine_bin",
    "bavrp_full_ch4_bin",
    "libvrp9c_fast.so",
    "BA_VRP_Master_Thesis.docx",
    "BA_VRP_Master_Thesis_IU_Word.pdf",
    "BA_VRP_Master_Thesis.pdf",
    "BA_VRP_Master_Thesis.tex",
}

INTENTIONAL_GLOB_RE = re.compile(r"\b[A-Za-z0-9_/-]*\*[A-Za-z0-9_.-]*\.[A-Za-z0-9]+\b")
CLI_FLAG_RE = re.compile(r"(?:^|\s)--[a-z0-9][a-z0-9-]*\b")
HASH_ID_RE = re.compile(r"#\d+(?:[–-]#?\d+)?")

TRUE_LEAK_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("backtick", re.compile(r"`")),
    ("double_star", re.compile(r"\*\*")),
    ("html_comment_or_url_bracket", re.compile(r"<!--|-->|\]\(|<https?://")),
    ("layout_sentinel", re.compile(r"@@BA_VRP_")),
    ("display_dollar", re.compile(r"\$\$")),
    ("tex_command", re.compile(r"\\[A-Za-z]+")),
    ("markdown_heading_hash", re.compile(r"(?:^|\s)#{2,4}\s")),
    ("inline_dollar_math", re.compile(r"\$(?:[A-Za-z\\\[\]{}()^_]|[-+]?\d)")),
)
ASCII_OP_RE = re.compile(r"<=|>=|!=|->")


@dataclass
class RunInfo:
    text: str
    is_bold: bool
    is_italic: bool
    font_name: str


def _parse_bool_flag(rpr: etree._Element | None, tag: str) -> bool:
    if rpr is None:
        return False
    el = rpr.find(f"{W}{tag}")
    if el is None:
        return False
    val = (el.get(f"{W}val") or "true").strip().lower()
    return val not in ("0", "false", "off")


def _extract_font_name(rpr: etree._Element | None) -> str:
    if rpr is None:
        return ""
    rf = rpr.find(f"{W}rFonts")
    if rf is None:
        return ""
    return rf.get(f"{W}ascii") or rf.get(f"{W}hAnsi") or ""


def _paragraph_runs(p: etree._Element) -> list[RunInfo]:
    """Return direct <w:r> and <w:hyperlink>/<w:r> runs, excluding <m:oMath> subtrees."""
    runs: list[RunInfo] = []
    for child in p:
        if child.tag == f"{W}r":
            r_elems = [child]
        elif child.tag == f"{W}hyperlink":
            r_elems = child.findall(f"{W}r")
        else:
            continue
        for r in r_elems:
            texts: list[str] = []
            for sub in r:
                if sub.tag == f"{W}t":
                    texts.append(sub.text or "")
                elif sub.tag == f"{W}tab":
                    texts.append("\t")
                elif sub.tag in (f"{W}br", f"{W}cr"):
                    texts.append(" ")
            txt = "".join(texts)
            if not txt:
                continue
            rpr = r.find(f"{W}rPr")
            runs.append(
                RunInfo(
                    text=txt,
                    is_bold=_parse_bool_flag(rpr, "b"),
                    is_italic=_parse_bool_flag(rpr, "i"),
                    font_name=_extract_font_name(rpr),
                )
            )
    return runs


def _classify_unmatched_stars(text: str) -> list[str]:
    """Find '*' characters in body prose that are NOT filename globs or simple multiplication."""
    cleaned = INTENTIONAL_GLOB_RE.sub(lambda m: " " * len(m.group(0)), text)
    hits: list[str] = []
    for m in re.finditer(r"\*+", cleaned):
        start, end = m.span()
        prev_ch = cleaned[start - 1] if start > 0 else " "
        next_ch = cleaned[end] if end < len(cleaned) else " "
        if prev_ch.isspace() and next_ch.isspace():
            continue
        if len(m.group(0)) >= 2:
            hits.append(cleaned[max(0, start - 10) : min(len(cleaned), end + 10)].strip())
        elif (
            (prev_ch.isspace() and not next_ch.isspace())
            or (not prev_ch.isspace() and next_ch.isspace())
            or prev_ch == "("
            or next_ch in "),.;:"
        ):
            hits.append(cleaned[max(0, start - 10) : min(len(cleaned), end + 10)].strip())
    return hits


def _detect_raw_flags(text: str) -> tuple[list[dict[str, str]], list[str], list[str]]:
    """Return (true_leaks, intentional_syntax, ascii_ops)."""
    true_leaks: list[dict[str, str]] = []
    intentional: list[str] = []
    ascii_ops: list[str] = []

    for pat_name, pat in TRUE_LEAK_PATTERNS:
        m = pat.search(text)
        if m:
            true_leaks.append({"kind": pat_name, "match": m.group(0)})
    star_hits = _classify_unmatched_stars(text)
    if star_hits:
        true_leaks.append({"kind": "dangling_star", "match": star_hits[0]})

    for m in INTENTIONAL_GLOB_RE.finditer(text):
        intentional.append(f"glob:{m.group(0)}")
    for m in CLI_FLAG_RE.finditer(text):
        intentional.append(f"cli:{m.group(0).strip()}")
    for m in HASH_ID_RE.finditer(text):
        intentional.append(f"id:{m.group(0)}")

    for m in ASCII_OP_RE.finditer(text):
        ascii_ops.append(m.group(0))

    return true_leaks, intentional, ascii_ops


def _classify_bold_run(
    runs: list[RunInfo], full_text: str, run_idx: int, char_offset: int
) -> str:
    """Classify a bold run into 'lead_in', 'entity', or 'claim_emphasis'."""
    lead_end = None
    m_lead = re.match(
        r"^(?:\d+[.)]\s+|\(\d+\)\s+|•\s*|-\s*)?[^:\n]{1,110}?(?::|\.(?:\s|$))",
        full_text.lstrip(),
    )
    if m_lead:
        lead_end = len(full_text) - len(full_text.lstrip()) + m_lead.end()

    if char_offset < 140 and (lead_end is not None and char_offset < lead_end):
        return "lead_in"
    if char_offset <= 3 and run_idx == 0:
        return "lead_in"

    toks = WORD_TOKEN_RE.findall(runs[run_idx].text)
    if toks and all(KNOWN_ENTITY_RE.match(tk) or tk.isdigit() for tk in toks):
        return "entity"
    return "claim_emphasis"


def _load_git_index(repo_root: Path | None) -> tuple[list[str], dict[str, list[str]]]:
    if repo_root is None or not repo_root.exists():
        return [], {}
    proc = subprocess.run(
        ["git", "-C", str(repo_root), "ls-files"],
        text=True,
        capture_output=True,
    )
    if proc.returncode != 0:
        return [], {}
    files = [
        line.strip()
        for line in proc.stdout.splitlines()
        if line.strip() and not line.strip().startswith("Midterm/")
    ]
    by_base: dict[str, list[str]] = defaultdict(list)
    for rel in files:
        by_base[Path(rel).name].append(rel)
    return files, by_base


def _resolve_repo_path(
    mention: str, git_files: list[str], by_base: dict[str, list[str]]
) -> tuple[str, list[str]]:
    if not git_files:
        return ("no_git_root", [])
    clean = mention.lstrip("./")
    if "*" in clean:
        matches = [
            f
            for f in git_files
            if fnmatch.fnmatch(f, clean) or fnmatch.fnmatch(Path(f).name, Path(clean).name)
        ]
        return ("glob_match_git" if matches else "not_found_in_git", matches[:5])
    if clean in git_files:
        return ("exact_git_path", [clean])
    if "/" in clean:
        suffix_matches = [f for f in git_files if f.endswith("/" + clean) or f == clean]
        if suffix_matches:
            return ("suffix_git_path", suffix_matches[:5])
    base = Path(clean).name
    if base in by_base:
        cands = by_base[base]
        return ("unique_git_basename" if len(cands) == 1 else "ambiguous_git_basename", cands[:5])
    if base in KNOWN_BUILD_TARGETS:
        return ("compiled_build_target", [])
    return ("not_found_in_git", [])


def _strip_urls(text: str) -> str:
    return URL_RE.sub(lambda m: " " * len(m.group(0)), text)


def audit_docx(docx_path: Path, repo_root: Path | None = None, label: str = "") -> dict[str, Any]:
    if not docx_path.is_file():
        raise FileNotFoundError(f"DOCX file not found: {docx_path}")

    with zipfile.ZipFile(docx_path) as archive:
        doc_xml = archive.read("word/document.xml")
    tree = etree.fromstring(doc_xml)
    body = tree.find(f"{W}body")
    if body is None:
        raise RuntimeError(f"Missing w:body in {docx_path}")

    git_files, by_base = _load_git_index(repo_root)

    cur_ch: str | None = None
    cur_sec = "0.0"
    in_appendix_c = False
    appendix_c_text_chunks: list[str] = []

    excluded_counts = Counter()
    ch_stats: dict[str, dict[str, int]] = {
        str(k): {
            "paragraphs": 0,
            "all_body_words": 0,
            "non_code_prose_words": 0,
            "code_span_words": 0,
            "bold_words": 0,
            "bold_non_code_words": 0,
            "italic_words": 0,
            "bold_lead_in": 0,
            "bold_entity": 0,
            "bold_claim_emphasis": 0,
            "inline_math_nodes": 0,
            "file_mentions": 0,
        }
        for k in range(1, 7)
    }
    sec_stats: dict[str, dict[str, int]] = defaultdict(
        lambda: {
            "words": 0,
            "non_code_words": 0,
            "bold": 0,
            "bold_non_code": 0,
            "bold_claim": 0,
            "italic": 0,
            "paragraphs": 0,
        }
    )
    sec2_stats: dict[str, dict[str, int]] = defaultdict(
        lambda: {
            "words": 0,
            "non_code_words": 0,
            "bold": 0,
            "bold_non_code": 0,
            "bold_claim": 0,
            "italic": 0,
            "paragraphs": 0,
        }
    )

    true_leak_items: list[dict[str, Any]] = []
    intentional_syntax_items: list[dict[str, Any]] = []
    ascii_op_items: list[dict[str, Any]] = []

    file_mentions: list[dict[str, Any]] = []
    bin_mentions: list[dict[str, Any]] = []
    multi_file_parens: list[dict[str, Any]] = []

    vocab_counts: Counter[str] = Counter()
    vocab_contexts: dict[str, list[dict[str, str]]] = defaultdict(list)
    claim_boundary_reviews: list[dict[str, str]] = []

    for child in body:
        if child.tag == f"{W}tbl":
            if cur_ch is not None:
                excluded_counts["tables_in_ch1_6"] += 1
            elif in_appendix_c:
                appendix_c_text_chunks.append(" ".join(child.itertext()))
            continue
        if child.tag != f"{W}p":
            continue

        ppr = child.find(f"{W}pPr")
        pstyle_el = ppr.find(f"{W}pStyle") if ppr is not None else None
        pstyle = pstyle_el.get(f"{W}val") if pstyle_el is not None else ""
        full_all = "".join(child.itertext()).strip()
        if not full_all:
            continue

        m_ch = CHAPTER_HEAD_RE.match(full_all)
        is_heading = pstyle.lower().startswith("heading")
        if m_ch and (is_heading or len(full_all) < 120):
            cur_ch = m_ch.group(1)
            cur_sec = f"{cur_ch}.0"
            in_appendix_c = False
            excluded_counts["headings_in_ch1_6"] += 1
            continue

        if re.match(r"^(REFERENCES|APPENDICES)\b", full_all) and (is_heading or len(full_all) < 80):
            cur_ch = None
            in_appendix_c = False
            continue

        m_app = APPENDIX_SEC_RE.match(full_all)
        if m_app and (is_heading or len(full_all) < 120):
            cur_ch = None
            in_appendix_c = m_app.group(1) == "C"
            if in_appendix_c:
                appendix_c_text_chunks.append(full_all)
            continue

        if in_appendix_c:
            appendix_c_text_chunks.append(full_all)

        if cur_ch is None:
            continue

        if is_heading:
            excluded_counts["headings_in_ch1_6"] += 1
            msec = SEC_NUM_RE.match(full_all)
            if msec:
                cur_sec = msec.group(1)
            continue

        if CAPTION_RE.match(full_all):
            excluded_counts["captions_in_ch1_6"] += 1
            continue

        if ppr is not None and ppr.find(f"{W}pBdr") is not None:
            excluded_counts["code_or_boxed_blocks_in_ch1_6"] += 1
            continue

        runs = _paragraph_runs(child)
        p_text = "".join(r.text for r in runs)
        n_omath = len(child.findall(f".//{M}oMath"))
        n_omath_para = len(child.findall(f".//{M}oMathPara"))

        if n_omath_para > 0 and not p_text.strip():
            excluded_counts["display_equation_paragraphs"] += 1
            continue
        if not p_text.strip():
            excluded_counts["empty_or_image_paragraphs"] += 1
            continue

        ch_rec = ch_stats[cur_ch]
        ch_rec["paragraphs"] += 1
        ch_rec["inline_math_nodes"] += n_omath

        s2 = ".".join(cur_sec.split(".")[:2]) if "." in cur_sec else cur_sec
        sec_stats[cur_sec]["paragraphs"] += 1
        sec2_stats[s2]["paragraphs"] += 1

        char_cursor = 0
        for r_idx, r in enumerate(runs):
            toks = WORD_TOKEN_RE.findall(r.text)
            nw = len(toks)
            is_code_font = "courier" in r.font_name.lower()
            ch_rec["all_body_words"] += nw
            sec_stats[cur_sec]["words"] += nw
            sec2_stats[s2]["words"] += nw
            if is_code_font:
                ch_rec["code_span_words"] += nw
            else:
                ch_rec["non_code_prose_words"] += nw
                sec_stats[cur_sec]["non_code_words"] += nw
                sec2_stats[s2]["non_code_words"] += nw

            if r.is_bold:
                ch_rec["bold_words"] += nw
                sec_stats[cur_sec]["bold"] += nw
                sec2_stats[s2]["bold"] += nw
                if not is_code_font:
                    ch_rec["bold_non_code_words"] += nw
                    sec_stats[cur_sec]["bold_non_code"] += nw
                    sec2_stats[s2]["bold_non_code"] += nw
                bkind = _classify_bold_run(runs, p_text, r_idx, char_cursor)
                ch_rec[f"bold_{bkind}"] += nw
                if bkind == "claim_emphasis":
                    sec_stats[cur_sec]["bold_claim"] += nw
                    sec2_stats[s2]["bold_claim"] += nw
            if r.is_italic:
                ch_rec["italic_words"] += nw
                sec_stats[cur_sec]["italic"] += nw
                sec2_stats[s2]["italic"] += nw

            for tk in toks:
                low = tk.lower()
                if low in TARGET_VOCAB:
                    vocab_counts[low] += 1
            char_cursor += len(r.text)

        leaks, intentional, ascii_ops = _detect_raw_flags(p_text)
        if leaks:
            true_leak_items.append(
                {
                    "chapter": cur_ch,
                    "section": cur_sec,
                    "flags": leaks,
                    "snippet": p_text[:220],
                }
            )
        if intentional:
            intentional_syntax_items.append(
                {
                    "chapter": cur_ch,
                    "section": cur_sec,
                    "tokens": intentional,
                    "snippet": p_text[:180],
                }
            )
        if ascii_ops:
            ascii_op_items.append(
                {
                    "chapter": cur_ch,
                    "section": cur_sec,
                    "ops": sorted(set(ascii_ops)),
                    "snippet": p_text[:180],
                }
            )

        # Strip external URLs so https://.../paper.pdf is not counted as an internal repo filename
        p_text_no_urls = _strip_urls(p_text)
        colon_pos = p_text.find(":")
        for fm_match in FILE_MENTION_RE.finditer(p_text_no_urls):
            fname = fm_match.group(0)
            pos = fm_match.start()
            res_status, res_paths = _resolve_repo_path(fname, git_files, by_base)
            early_in_para = (colon_pos != -1 and pos < colon_pos and colon_pos < 120) or (
                len(p_text) > 80 and pos < 0.30 * len(p_text)
            )
            ch_rec["file_mentions"] += 1
            file_mentions.append(
                {
                    "chapter": cur_ch,
                    "section": cur_sec,
                    "mention": fname,
                    "basename": Path(fname.replace("*", "X")).name,
                    "repo_status": res_status,
                    "repo_matches": res_paths,
                    "early_or_lead_in": early_in_para,
                    "snippet": p_text[max(0, pos - 40) : min(len(p_text), pos + 80)],
                }
            )

        for bm in BIN_TARGET_RE.finditer(p_text_no_urls):
            bin_mentions.append({"chapter": cur_ch, "section": cur_sec, "target": bm.group(0)})

        for pm in PAREN_GROUP_RE.finditer(p_text_no_urls):
            inner = pm.group(1)
            f_in = FILE_MENTION_RE.findall(inner)
            if len(f_in) >= 2:
                multi_file_parens.append(
                    {
                        "chapter": cur_ch,
                        "section": cur_sec,
                        "count": len(f_in),
                        "files": f_in,
                        "text": pm.group(0),
                    }
                )

        for sent in SENTENCE_SPLIT_RE.split(p_text.strip()):
            low_s = sent.lower()
            for watch in ("strictly", "eliminates", "certified", "optimal"):
                if re.search(rf"\b{watch}\b", low_s) and len(vocab_contexts[watch]) < 30:
                    vocab_contexts[watch].append(
                        {"chapter": cur_ch, "section": cur_sec, "sentence": sent[:260]}
                    )
            if HEURISTIC_TERMS_RE.search(sent) and re.search(
                r"\b(?:globally\s+exact|certified\s+opt\w*|exact\s+opt\w*)\b", low_s
            ):
                if not QUALIFIER_TERMS_RE.search(sent):
                    claim_boundary_reviews.append(
                        {"chapter": cur_ch, "section": cur_sec, "sentence": sent[:260]}
                    )

    appendix_c_blob = "\n".join(appendix_c_text_chunks)
    for item in file_mentions:
        item["in_appendix_c"] = (
            item["mention"] in appendix_c_blob or item["basename"] in appendix_c_blob
        )

    tot_words = sum(v["all_body_words"] for v in ch_stats.values())
    tot_non_code = sum(v["non_code_prose_words"] for v in ch_stats.values())
    tot_bold = sum(v["bold_words"] for v in ch_stats.values())
    tot_bold_nc = sum(v["bold_non_code_words"] for v in ch_stats.values())
    tot_italic = sum(v["italic_words"] for v in ch_stats.values())
    tot_lead = sum(v["bold_lead_in"] for v in ch_stats.values())
    tot_ent = sum(v["bold_entity"] for v in ch_stats.values())
    tot_claim = sum(v["bold_claim_emphasis"] for v in ch_stats.values())

    ch_summary = {}
    for ch, rec in ch_stats.items():
        w = rec["all_body_words"] or 1
        nc = rec["non_code_prose_words"] or 1
        ch_summary[ch] = {
            **rec,
            "bold_pct_all": round(100.0 * rec["bold_words"] / w, 2),
            "bold_pct_non_code": round(100.0 * rec["bold_non_code_words"] / nc, 2),
            "bold_share_of_thesis_pct": round(100.0 * rec["bold_words"] / (tot_bold or 1), 2),
            "italic_pct_all": round(100.0 * rec["italic_words"] / w, 2),
            "claim_bold_pct_all": round(100.0 * rec["bold_claim_emphasis"] / w, 2),
        }

    def _top_secs(
        table: dict[str, dict[str, int]], min_words: int = 50, limit: int = 15
    ) -> list[dict[str, Any]]:
        rows = []
        for s, rec in table.items():
            if rec["words"] < min_words:
                continue
            rows.append(
                {
                    "section": s,
                    "words": rec["words"],
                    "non_code_words": rec["non_code_words"],
                    "bold": rec["bold"],
                    "bold_pct": round(100.0 * rec["bold"] / rec["words"], 2),
                    "bold_non_code_pct": round(
                        100.0 * rec["bold_non_code"] / (rec["non_code_words"] or 1), 2
                    ),
                    "claim_bold": rec["bold_claim"],
                    "claim_bold_pct": round(100.0 * rec["bold_claim"] / rec["words"], 2),
                    "italic": rec["italic"],
                }
            )
        rows.sort(key=lambda r: (-r["bold_pct"], -r["words"]))
        return rows[:limit]

    repo_status_counts = Counter(item["repo_status"] for item in file_mentions)
    unique_files = Counter(item["mention"] for item in file_mentions)

    return {
        "label": label or docx_path.name,
        "docx_path": str(docx_path),
        "repo_root": str(repo_root) if repo_root else None,
        "excluded_non_body": dict(excluded_counts),
        "totals": {
            "paragraphs": sum(v["paragraphs"] for v in ch_stats.values()),
            "all_body_words": tot_words,
            "non_code_prose_words": tot_non_code,
            "code_span_words": sum(v["code_span_words"] for v in ch_stats.values()),
            "bold_words": tot_bold,
            "bold_non_code_words": tot_bold_nc,
            "bold_pct_all": round(100.0 * tot_bold / (tot_words or 1), 2),
            "bold_pct_non_code": round(100.0 * tot_bold_nc / (tot_non_code or 1), 2),
            "italic_words": tot_italic,
            "italic_pct_all": round(100.0 * tot_italic / (tot_words or 1), 2),
            "bold_breakdown": {
                "lead_in_bold": tot_lead,
                "entity_bold": tot_ent,
                "claim_emphasis_bold": tot_claim,
            },
            "inline_math_nodes": sum(v["inline_math_nodes"] for v in ch_stats.values()),
        },
        "chapters": ch_summary,
        "top_sections_2level": _top_secs(sec2_stats),
        "top_sections_3level": _top_secs(sec_stats),
        "formatting_leaks": {
            "true_leak_paragraphs": len(true_leak_items),
            "true_leak_kinds": dict(
                Counter(f["kind"] for it in true_leak_items for f in it["flags"])
            ),
            "intentional_syntax_paragraphs": len(intentional_syntax_items),
            "ascii_operator_paragraphs": len(ascii_op_items),
            "sample_true_leaks": true_leak_items[:40],
            "sample_intentional_syntax": intentional_syntax_items[:20],
            "sample_ascii_ops": ascii_op_items[:25],
        },
        "internal_filenames": {
            "total_mentions_ch1_6": len(file_mentions),
            "unique_mentions": len(unique_files),
            "mentions_by_chapter": dict(Counter(item["chapter"] for item in file_mentions)),
            "early_or_lead_in_mentions": sum(
                1 for item in file_mentions if item["early_or_lead_in"]
            ),
            "catalogued_in_appendix_c": sum(
                1 for item in file_mentions if item["in_appendix_c"]
            ),
            "not_in_appendix_c_unique": sorted(
                {item["mention"] for item in file_mentions if not item["in_appendix_c"]}
            ),
            "multi_file_parentheticals": multi_file_parens,
            "repo_resolution": dict(repo_status_counts),
            "not_found_in_git": sorted(
                {
                    item["mention"]
                    for item in file_mentions
                    if item["repo_status"] == "not_found_in_git"
                }
            ),
            "top_repeated_files": unique_files.most_common(25),
            "extensionless_bin_mentions": len(bin_mentions),
            "all_mentions": file_mentions,
        },
        "vocabulary": {
            "counts": {w: vocab_counts[w] for w in TARGET_VOCAB},
            "contexts": dict(vocab_contexts),
            "unqualified_heuristic_exact_flags": claim_boundary_reviews,
        },
    }


def render_markdown_report(rep: dict[str, Any]) -> str:
    t = rep["totals"]
    bd = t["bold_breakdown"]
    fl = rep["formatting_leaks"]
    fn = rep["internal_filenames"]
    lines = [
        f"# Rendered DOCX Editorial Audit: {rep['label']}",
        "",
        f"- **DOCX:** `{rep['docx_path']}`",
        f"- **Totals (Ch. 1–6 Body Prose):** `{t['all_body_words']:,}` words (`{t['non_code_prose_words']:,}` excluding Courier code runs) | "
        f"Bold: `{t['bold_words']:,}` (`{t['bold_pct_all']:.2f}%`; non-code `{t['bold_non_code_words']:,}` / `{t['bold_pct_non_code']:.2f}%`) | "
        f"Italic: `{t['italic_words']:,}` (`{t['italic_pct_all']:.2f}%`)",
        f"- **Bold Breakdown:** Lead-in headers `{bd['lead_in_bold']}` | Named entities/solvers `{bd['entity_bold']}` | Mid-sentence claim/stat emphasis `{bd['claim_emphasis_bold']}`",
        f"- **Formatting Leaks:** True Markdown/TeX leaks `{fl['true_leak_paragraphs']}` paragraphs ({fl['true_leak_kinds']}) | "
        f"Intentional syntax `{fl['intentional_syntax_paragraphs']}` | ASCII operators (`<=`, `>=`, `->`) `{fl['ascii_operator_paragraphs']}`",
        f"- **Internal Filenames:** `{fn['total_mentions_ch1_6']}` mentions across `{fn['unique_mentions']}` unique files (`{fn['mentions_by_chapter']}`); "
        f"`{len(fn['multi_file_parentheticals'])}` multi-file parentheticals; `{fn['catalogued_in_appendix_c']}/{fn['total_mentions_ch1_6']}` catalogued in Appendix C; "
        f"Git resolution: `{fn['repo_resolution']}`",
        "",
        "## Per-Chapter Breakdown (Ch. 1–6 Body Prose)",
        "",
        "| Ch | Paragraphs | Words (All) | Bold (All / %) | Share of Bold | Lead-in Bold | Entity Bold | Claim Bold | Italic (%) | File Mentions |",
        "| :---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for ch, rec in sorted(rep["chapters"].items()):
        lines.append(
            f"| {ch} | {rec['paragraphs']} | {rec['all_body_words']:,} | "
            f"{rec['bold_words']:,} ({rec['bold_pct_all']:.1f}%) | {rec['bold_share_of_thesis_pct']:.1f}% | "
            f"{rec['bold_lead_in']} | {rec['bold_entity']} | {rec['bold_claim_emphasis']} | "
            f"{rec['italic_words']} ({rec['italic_pct_all']:.1f}%) | {rec['file_mentions']} |"
        )
    lines.extend(
        [
            "",
            "## Top Bold-Dense 2-Level Sections (`>= 50` words)",
            "",
            "| Section | Words | Bold | Bold % | Claim-Emphasis Bold (%) |",
            "| :---: | ---: | ---: | ---: | ---: |",
        ]
    )
    for r in rep["top_sections_2level"][:10]:
        lines.append(
            f"| §{r['section']} | {r['words']:,} | {r['bold']:,} | {r['bold_pct']:.1f}% | {r['claim_bold']} ({r['claim_bold_pct']:.1f}%) |"
        )
    lines.extend(
        [
            "",
            "## Vocabulary Frequencies (Ch. 1–6 Body)",
            "",
            "| Term | Count |",
            "| :--- | ---: |",
        ]
    )
    for k, v in rep["vocabulary"]["counts"].items():
        lines.append(f"| `{k}` | {v} |")
    if fl["sample_true_leaks"]:
        lines.extend(["", "## Sample True Markdown/TeX Leaks", ""])
        for it in fl["sample_true_leaks"][:15]:
            kinds = ",".join(f["kind"] for f in it["flags"])
            lines.append(f"- **§{it['section']}** (`{kinds}`): `{it['snippet'][:140]}`")
    if fn["multi_file_parentheticals"]:
        lines.extend(["", "## Multi-File Parenthetical Clusters (`>= 2` files)", ""])
        for mp in fn["multi_file_parentheticals"]:
            lines.append(f"- **§{mp['section']}** ({mp['count']} files): `{mp['text'][:160]}`")
    return "\n".join(lines) + "\n"


def render_comparison_markdown(base: dict[str, Any], curr: dict[str, Any]) -> str:
    bt, ct = base["totals"], curr["totals"]
    bfl, cfl = base["formatting_leaks"], curr["formatting_leaks"]
    bfn, cfn = base["internal_filenames"], curr["internal_filenames"]
    b_claim = bt["bold_breakdown"]["claim_emphasis_bold"]
    c_claim = ct["bold_breakdown"]["claim_emphasis_bold"]
    lines = [
        f"# DOCX Audit Comparison: `{base['label']}` -> `{curr['label']}`",
        "",
        "| Metric (Ch. 1–6 Body) | Baseline (`" + base["label"] + "`) | Current (`" + curr["label"] + "`) | Delta |",
        "| :--- | ---: | ---: | ---: |",
        f"| Total Words (All Body) | {bt['all_body_words']:,} | {ct['all_body_words']:,} | {ct['all_body_words'] - bt['all_body_words']:+,} |",
        f"| Bold Words / % | {bt['bold_words']:,} ({bt['bold_pct_all']:.2f}%) | {ct['bold_words']:,} ({ct['bold_pct_all']:.2f}%) | {ct['bold_words'] - bt['bold_words']:+,} ({ct['bold_pct_all'] - bt['bold_pct_all']:+.2f} pp) |",
        f"| Mid-Sentence Claim Bold | {b_claim:,} ({100.0*b_claim/(bt['all_body_words'] or 1):.2f}%) | {c_claim:,} ({100.0*c_claim/(ct['all_body_words'] or 1):.2f}%) | {c_claim - b_claim:+,} |",
        f"| Italic Words / % | {bt['italic_words']:,} ({bt['italic_pct_all']:.2f}%) | {ct['italic_words']:,} ({ct['italic_pct_all']:.2f}%) | {ct['italic_words'] - bt['italic_words']:+,} |",
        f"| True Markdown/TeX Leak Paragraphs | {bfl['true_leak_paragraphs']} | {cfl['true_leak_paragraphs']} | {cfl['true_leak_paragraphs'] - bfl['true_leak_paragraphs']:+} |",
        f"| ASCII Operator Paragraphs (`<=`, `>=`, `->`) | {bfl['ascii_operator_paragraphs']} | {cfl['ascii_operator_paragraphs']} | {cfl['ascii_operator_paragraphs'] - bfl['ascii_operator_paragraphs']:+} |",
        f"| Internal Filename Mentions | {bfn['total_mentions_ch1_6']} | {cfn['total_mentions_ch1_6']} | {cfn['total_mentions_ch1_6'] - bfn['total_mentions_ch1_6']:+} |",
        f"| Ch. 5 Filename Mentions | {bfn['mentions_by_chapter'].get('5', 0)} | {cfn['mentions_by_chapter'].get('5', 0)} | {cfn['mentions_by_chapter'].get('5', 0) - bfn['mentions_by_chapter'].get('5', 0):+} |",
        f"| Multi-File Parentheticals | {len(bfn['multi_file_parentheticals'])} | {len(cfn['multi_file_parentheticals'])} | {len(cfn['multi_file_parentheticals']) - len(bfn['multi_file_parentheticals']):+} |",
        f"| Catalogued in Appendix C | {bfn['catalogued_in_appendix_c']}/{bfn['total_mentions_ch1_6']} | {cfn['catalogued_in_appendix_c']}/{cfn['total_mentions_ch1_6']} | — |",
        f"| Word `exact` / `strictly` / `certified` | {base['vocabulary']['counts']['exact']} / {base['vocabulary']['counts']['strictly']} / {base['vocabulary']['counts']['certified']} | {curr['vocabulary']['counts']['exact']} / {curr['vocabulary']['counts']['strictly']} / {curr['vocabulary']['counts']['certified']} | {curr['vocabulary']['counts']['exact'] - base['vocabulary']['counts']['exact']:+} / {curr['vocabulary']['counts']['strictly'] - base['vocabulary']['counts']['strictly']:+} / {curr['vocabulary']['counts']['certified'] - base['vocabulary']['counts']['certified']:+} |",
        "",
    ]
    return "\n".join(lines)


def run_self_test() -> None:
    """Create a synthetic DOCX fixture in /tmp and assert every detector behaves accurately."""
    from docx import Document

    with tempfile.TemporaryDirectory(prefix="audit_docx_selftest_") as td:
        tmp = Path(td)
        fake_repo = tmp / "repo"
        (fake_repo / "experiments").mkdir(parents=True)
        (fake_repo / "experiments" / "good_runner.py").write_text("# ok\n", encoding="utf-8")
        (fake_repo / "experiments" / "bavrp_profile_engine.cpp").write_text(
            "// ok\n", encoding="utf-8"
        )
        subprocess.run(["git", "-C", str(fake_repo), "init", "-q"], check=True)
        subprocess.run(["git", "-C", str(fake_repo), "add", "."], check=True)

        docx_file = tmp / "sample.docx"
        doc = Document()
        doc.add_heading("Chapter 1 Introduction", level=1)
        doc.add_heading("1.1 Overview", level=2)

        p1 = doc.add_paragraph()
        r_lead = p1.add_run("Key Result: ")
        r_lead.bold = True
        p1.add_run("The exact solver verified optimal cost cleanly using ")
        r_fn = p1.add_run("good_runner.py")
        r_fn.bold = True
        p1.add_run(
            " and strictly reduced risk (reference URL https://fs.unm.edu/SingleValuedNeutrosophicSets.pdf)."
        )

        p2 = doc.add_paragraph()
        p2.add_run("Leaked syntax check: **`A2-Profile`** and missing ")
        p2.add_run("(good_runner.py, missing_artifact.csv) with `raw_code` and $x^2$.")

        p3 = doc.add_paragraph()
        p3.add_run("Intentional syntax: engine files bavrp_profile_*.cpp and flag --fast for item #1.")

        p_cap = doc.add_paragraph("Table 1.1. Excluded table caption with bold word.")
        p_cap.runs[0].bold = True

        doc.add_heading("REFERENCES", level=1)
        doc.add_paragraph("Outside chapter 1-6: exact cost risk missing_outside.py.")
        doc.save(docx_file)

        rep = audit_docx(docx_file, repo_root=fake_repo, label="self_test")
        assert rep["totals"]["paragraphs"] == 3, rep["totals"]
        assert rep["excluded_non_body"]["captions_in_ch1_6"] == 1, rep["excluded_non_body"]
        assert rep["totals"]["bold_words"] == 5, rep["totals"]
        assert rep["formatting_leaks"]["true_leak_paragraphs"] == 1, rep["formatting_leaks"]
        assert rep["formatting_leaks"]["intentional_syntax_paragraphs"] == 1, rep["formatting_leaks"]
        assert rep["internal_filenames"]["total_mentions_ch1_6"] == 4, rep["internal_filenames"]
        assert len(rep["internal_filenames"]["multi_file_parentheticals"]) == 1
        assert rep["internal_filenames"]["not_found_in_git"] == ["missing_artifact.csv"]
        assert "fs.unm.edu/SingleValuedNeutrosophicSets.pdf" not in str(rep["internal_filenames"])
        assert rep["vocabulary"]["counts"]["exact"] == 1
        assert rep["vocabulary"]["counts"]["strictly"] == 1
        print("SELF-TEST PASSED: 10/10 synthetic DOCX audit assertions succeeded.")


def main() -> int:
    default_repo = Path(__file__).resolve().parents[1]
    default_docx = default_repo / "doc" / "thesis" / "output" / "BA_VRP_Master_Thesis.docx"

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--docx",
        type=Path,
        default=default_docx,
        help=f"Path to rendered BA_VRP_Master_Thesis.docx (default: {default_docx})",
    )
    parser.add_argument(
        "--repo-root",
        type=Path,
        default=default_repo if (default_repo / ".git").exists() else None,
        help="Git repository root for filename verification",
    )
    parser.add_argument("--label", default="", help="Human-readable label for this snapshot")
    parser.add_argument("--json-out", type=Path, default=None, help="Write full structured JSON report")
    parser.add_argument("--md-out", type=Path, default=None, help="Write summary Markdown report")
    parser.add_argument(
        "--compare",
        nargs=2,
        type=Path,
        metavar=("BASE_JSON", "CURR_JSON"),
        help="Compare two JSON audit reports",
    )
    parser.add_argument(
        "--compare-out",
        type=Path,
        default=None,
        help="Optional Markdown file path for comparison output",
    )
    parser.add_argument(
        "--fail-on-true-leaks",
        action="store_true",
        help="Exit non-zero only if true Markdown/TeX leaks are found",
    )
    parser.add_argument("--self-test", action="store_true", help="Run synthetic DOCX unit self-test")
    args = parser.parse_args()

    if args.self_test:
        run_self_test()
        return 0

    if args.compare:
        base = json.loads(args.compare[0].read_text(encoding="utf-8"))
        curr = json.loads(args.compare[1].read_text(encoding="utf-8"))
        md = render_comparison_markdown(base, curr)
        if args.compare_out:
            args.compare_out.parent.mkdir(parents=True, exist_ok=True)
            args.compare_out.write_text(md, encoding="utf-8")
        print(md)
        return 0

    rep = audit_docx(args.docx, repo_root=args.repo_root, label=args.label)
    md = render_markdown_report(rep)
    if args.json_out:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(json.dumps(rep, indent=2, ensure_ascii=False), encoding="utf-8")
    if args.md_out:
        args.md_out.parent.mkdir(parents=True, exist_ok=True)
        args.md_out.write_text(md, encoding="utf-8")
    print(md)
    if args.fail_on_true_leaks and rep["formatting_leaks"]["true_leak_paragraphs"] > 0:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
