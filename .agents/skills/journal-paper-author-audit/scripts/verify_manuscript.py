#!/usr/bin/env python3
"""Deterministic technical & format verifier for Q1/Q2 LaTeX journal manuscripts.

Validates a manuscript (.tex + optional refs.bib) against a Journal Standards Vault
profile (JSON) in either `submission` (double-blind check) or `camera_ready` mode.
"""

from __future__ import annotations

import argparse
import datetime
import json
import pathlib
import re
import sys
from typing import Any


VAULT_ALIASES = {
    "caie": "caie_elsevier.json",
    "eswa": "eswa_elsevier.json",
    "jipe": "jipe_taylor_francis.json",
}

STOPWORDS = {
    "a", "an", "and", "as", "at", "by", "for", "from", "in", "into", "of",
    "on", "or", "the", "to", "under", "using", "via", "with", "within",
}


def load_vault_profile(journal_arg: str) -> dict[str, Any]:
    """Load journal JSON profile by alias (`caie`, `eswa`, `jipe`) or file path."""
    p = pathlib.Path(journal_arg)
    if p.is_file():
        return json.loads(p.read_text(encoding="utf-8"))
    key = journal_arg.strip().lower()
    vault_dir = pathlib.Path(__file__).resolve().parent.parent / "vault"
    candidate = vault_dir / VAULT_ALIASES.get(key, f"{key}.json")
    if not candidate.is_file():
        raise FileNotFoundError(f"Journal vault profile not found: {journal_arg} ({candidate})")
    return json.loads(candidate.read_text(encoding="utf-8"))


def strip_comments(tex: str) -> str:
    return "\n".join(re.sub(r"(?<!\\)%.*", "", ln) for ln in tex.splitlines())


def tex_to_plain(s: str) -> str:
    """Convert inline LaTeX markup to approximate rendered characters for word/char counting."""
    s = s.replace("\\&", "&").replace("\\%", "%").replace("\\#", "#").replace("\\_", "_")
    s = s.replace("~", " ").replace("\\,", " ").replace("\\;", " ").replace("\\:", " ")
    s = s.replace("--", "-")
    s = s.replace("\\times", "×").replace("\\Delta", "Δ").replace("\\Omega", "Ω")
    s = s.replace("\\alpha", "α").replace("\\varepsilon", "ε").replace("\\le", "≤").replace("\\ge", "≥")
    for _ in range(3):
        s = re.sub(r"\\(?:texttt|textbf|textit|emph|text|mathrm|mathbf)\{([^{}]*)\}", r"\1", s)
    s = re.sub(r"\\[a-zA-Z]+\*?(?:\[[^\]]*\])?", " ", s)
    s = s.replace("$", "").replace("{", "").replace("}", "")
    return re.sub(r"\s+", " ", s).strip()


def extract_title(clean_tex: str) -> str:
    m = re.search(r"\\title(?:\[[^\]]*\])?\{(.*?)\}\s*(?:\n|\\author|\\affiliation|\\begin)", clean_tex, re.S)
    if not m:
        # JIPE manual title block
        m = re.search(r"ARTICLE\}\s*.*?\{\\sffamily\\bfseries\\Large[^\n]*\n(.*?)\\par\}", clean_tex, re.S)
    return tex_to_plain(m.group(1)) if m else ""


def extract_abstract(clean_tex: str) -> str:
    m = re.search(r"\\begin\{abstract\}(.*?)\\end\{abstract\}", clean_tex, re.S)
    if m:
        return m.group(1).strip()
    m = re.search(r"ABSTRACT\}\s*\\\\\[[^\]]+\]\s*\{\\footnotesize(.*?)\}\s*\\end\{tcolorbox\}", clean_tex, re.S)
    return m.group(1).strip() if m else ""


def extract_highlights(clean_tex: str) -> list[str]:
    m = re.search(r"\\begin\{highlights\}(.*?)\\end\{highlights\}", clean_tex, re.S)
    if not m:
        return []
    return [tex_to_plain(item) for item in re.findall(r"\\item\s+([^\n]+)", m.group(1))]


def extract_keywords(clean_tex: str) -> list[str]:
    m = re.search(r"\\begin\{keywords?\}(.*?)\\end\{keywords?\}", clean_tex, re.S)
    if m:
        raw = m.group(1)
        parts = re.split(r"\\sep|;", raw)
    else:
        m = re.search(r"KEYWORDS\}\s*\\\\\s*\{\\scriptsize(.*?)\}\s*\\end\{minipage\}", clean_tex, re.S)
        if not m:
            return []
        parts = re.split(r";|,", m.group(1))
    return [tex_to_plain(p) for p in parts if tex_to_plain(p)]


def count_body_words(clean_tex: str) -> int:
    body = clean_tex.split("\\begin{document}", 1)[-1]
    body = body.split("\\bibliographystyle", 1)[0]
    body = re.sub(r"\\begin\{abstract\}.*?\\end\{abstract\}", " ", body, flags=re.S)
    body = re.sub(r"\\begin\{highlights\}.*?\\end\{highlights\}", " ", body, flags=re.S)
    body = re.sub(r"\\begin\{table\*?\}.*?\\end\{table\*?\}", " ", body, flags=re.S)
    body = re.sub(r"\\begin\{figure\*?\}.*?\\end\{figure\*?\}", " ", body, flags=re.S)
    body = re.sub(r"\\begin\{(?:align|equation|gather|multline)\*?\}.*?\\end\{(?:align|equation|gather|multline)\*?\}", " ", body, flags=re.S)
    body = re.sub(r"\\begin\{tcolorbox\}.*?\\end\{tcolorbox\}", " ", body, flags=re.S)
    plain = tex_to_plain(body)
    return len(re.findall(r"\b[A-Za-z0-9][A-Za-z0-9\-]*\b", plain))


def parse_bib_years(bib_path: pathlib.Path) -> dict[str, int]:
    if not bib_path.is_file():
        return {}
    raw = bib_path.read_text(encoding="utf-8")
    out: dict[str, int] = {}
    for m in re.finditer(r"@\w+\{([^,\s]+),(.*?)\n\}", raw, re.S):
        key, block = m.group(1).strip(), m.group(2)
        ym = re.search(r"year\s*=\s*\{?(\d{4})\}?", block, re.I)
        if ym:
            out[key] = int(ym.group(1))
    return out


def add_gate(
    gates: list[dict[str, Any]],
    gate_id: str,
    status: str,
    observed: str,
    expected: str,
    detail: str,
) -> None:
    gates.append(
        {
            "id": gate_id,
            "status": status,
            "observed": observed,
            "expected": expected,
            "detail": detail,
        }
    )


def verify_manuscript(
    tex_path: pathlib.Path,
    profile: dict[str, Any],
    bib_path: pathlib.Path | None = None,
    mode: str = "submission",
) -> dict[str, Any]:
    raw_tex = tex_path.read_text(encoding="utf-8")
    clean_tex = strip_comments(raw_tex)
    rules = profile["format_rules"]
    pr_rules = profile["peer_review"]
    gates: list[dict[str, Any]] = []

    title = extract_title(clean_tex)
    abstract_raw = extract_abstract(clean_tex)
    abstract_plain = tex_to_plain(abstract_raw)
    abs_words = len(re.findall(r"\b[A-Za-z0-9][A-Za-z0-9\-]*\b", abstract_plain))
    amin, amax = rules["abstract_words"]
    add_gate(
        gates,
        "VER-ABS-WORDS",
        "PASS" if amin <= abs_words <= amax else "FAIL",
        f"{abs_words} words",
        f"[{amin}, {amax}] words",
        "Unstructured abstract word count.",
    )

    abs_no_math = re.sub(r"\$[^$]*\$", " ", abstract_raw)
    has_abs_cite = bool(re.search(r"\\cite|\[\d+(?:[-,]\s*\d+)*\]", abs_no_math))
    if rules.get("abstract_forbid_citations", True):
        add_gate(
            gates,
            "VER-ABS-NOCITE",
            "FAIL" if has_abs_cite else "PASS",
            "citations present" if has_abs_cite else "0 citations",
            "0 citations in Abstract",
            "Abstracts must be standalone without bibliographic citations.",
        )

    # Highlights
    hls = extract_highlights(clean_tex)
    if rules.get("highlights_required", False):
        hmin, hmax = rules["highlights_count"]
        max_chars = rules["highlights_max_chars"]
        over_len = [(i + 1, len(h), h) for i, h in enumerate(hls) if len(h) > max_chars]
        hl_ok = hmin <= len(hls) <= hmax and not over_len
        add_gate(
            gates,
            "VER-HL-RULES",
            "PASS" if hl_ok else "FAIL",
            f"{len(hls)} bullets, max={max((len(h) for h in hls), default=0)} chars",
            f"{hmin}-{hmax} bullets, <= {max_chars} chars each",
            f"Over-limit bullets: {over_len}" if over_len else "All highlight bullets within Elsevier 85-char rule.",
        )
    else:
        add_gate(
            gates,
            "VER-HL-RULES",
            "PASS",
            f"{len(hls)} bullets (optional)",
            "Not required",
            "Journal does not require Highlights.",
        )

    # Graphical Abstract
    if rules.get("graphical_abstract_required", False):
        has_ga_env = bool(re.search(r"\\begin\{graphicalabstract\}.*?\\includegraphics", clean_tex, re.S))
        has_ga_prose = "graphical abstract" in clean_tex.lower()
        add_gate(
            gates,
            "VER-GRAPH-ABS",
            "PASS" if has_ga_env else ("WARN" if has_ga_prose else "FAIL"),
            "image env present" if has_ga_env else ("prose placeholder only" if has_ga_prose else "missing"),
            "Dedicated visual Graphical Abstract figure/file",
            "CAIE requires a separate visual Graphical Abstract file on Editorial Manager.",
        )

    # Keywords & Title overlap
    kws = extract_keywords(clean_tex)
    kmin, kmax = rules["keywords_count"]
    add_gate(
        gates,
        "VER-KW-COUNT",
        "PASS" if kmin <= len(kws) <= kmax else "WARN",
        f"{len(kws)} keywords",
        f"[{kmin}, {kmax}] keywords",
        f"Keywords: {', '.join(kws)}",
    )
    if rules.get("keywords_forbid_title_overlap", False):
        t_tokens = {w.lower().rstrip("s") for w in re.findall(r"[A-Za-z]{3,}", title)} - STOPWORDS
        kw_tokens = {w.lower().rstrip("s") for kw in kws for w in re.findall(r"[A-Za-z]{3,}", kw)} - STOPWORDS
        overlap = sorted(t_tokens & kw_tokens)
        add_gate(
            gates,
            "VER-KW-OVERLAP",
            "WARN" if overlap else "PASS",
            f"{len(overlap)} overlapping stems: {overlap}" if overlap else "0 overlaps",
            "Avoid repeating title words in keywords",
            "JIPE Instructions for Authors advise against repeating title words in keywords.",
        )

    # Double-blind identity audit
    id_hits: list[str] = []
    for label, pat in [
        ("author/affiliation macro", r"\\(?:author|affiliation|ead|cortext)\b"),
        ("author name", r"Vuong\s+Kha\s+Anh\s+Son|V\.?\s*K\.?\s*A\.?\s*Son"),
        ("email", r"[A-Za-z0-9._%+-]+@hcmiu\.edu\.vn"),
        ("ORCID", r"orcid(?:badge|id)|0000-0000-0000-0000"),
        ("CRediT/Notes section", r"CRediT authorship|Notes on contributors"),
        ("identifiable GitHub repo", r"vkas0812-sys|github\.com/[A-Za-z0-9_-]+"),
    ]:
        if re.search(pat, clean_tex, re.I):
            id_hits.append(label)

    if mode == "submission" and pr_rules.get("submission_forbids_author_identity", True):
        add_gate(
            gates,
            "VER-DBL-BLIND",
            "FAIL" if id_hits else "PASS",
            f"Leaked: {', '.join(id_hits)}" if id_hits else "Cleanly anonymized",
            "Zero identifying metadata in main submission file",
            "Double-anonymized review requires moving author/ORCID/CRediT/GitHub IDs to a separate Title Page.",
        )
    else:
        add_gate(
            gates,
            "VER-DBL-BLIND",
            "PASS" if id_hits else "WARN",
            f"Present: {', '.join(id_hits)}",
            "Camera-ready author/affiliation & declarations included",
            "Checked in camera_ready mode.",
        )

    # Citation style & BibTeX check
    bst_match = re.search(r"\\bibliographystyle\{([^}]+)\}", clean_tex)
    bst_name = bst_match.group(1).strip() if bst_match else "NONE"
    expected_bsts = rules.get("expected_bst", [])
    used_citet_citep = bool(re.search(r"\\cite[tp]\b", clean_tex))
    style_ok = (not expected_bsts or bst_name in expected_bsts) and not (
        rules.get("forbid_authoryear_macros", False) and used_citet_citep
    )
    add_gate(
        gates,
        "VER-CITE-STYLE",
        "PASS" if style_ok else "FAIL",
        f"bst={bst_name}, citep/citet={used_citet_citep}",
        f"bst in {expected_bsts}, forbid_authoryear={rules.get('forbid_authoryear_macros', False)}",
        f"Target citation style: {rules['citation_style']}.",
    )

    cited_keys: list[str] = []
    for m in re.finditer(r"\\cite[a-z]*\*?(?:\[[^\]]*\])*\{([^}]+)\}", clean_tex):
        for k in m.group(1).split(","):
            ks = k.strip()
            if ks and ks not in cited_keys:
                cited_keys.append(ks)

    resolved_bib = bib_path if bib_path else tex_path.parent / "refs.bib"
    bib_years = parse_bib_years(resolved_bib)
    missing_keys = [k for k in cited_keys if k not in bib_years] if bib_years else cited_keys
    cur_year = datetime.date.today().year
    cutoff_year = cur_year - 4
    recent_cnt = sum(1 for k in cited_keys if bib_years.get(k, 0) >= cutoff_year)
    recent_ratio = recent_cnt / max(1, len(cited_keys))

    add_gate(
        gates,
        "VER-REFS-COUNT",
        "PASS" if (len(cited_keys) >= rules["min_refs"] and not missing_keys) else ("WARN" if not missing_keys else "FAIL"),
        f"{len(cited_keys)} unique cited, missing={len(missing_keys)}",
        f">= {rules['min_refs']} unique cited refs, 0 missing",
        f"Missing BibTeX keys: {missing_keys}" if missing_keys else f"All {len(cited_keys)} keys verified in {resolved_bib.name}.",
    )
    add_gate(
        gates,
        "VER-REFS-RECENCY",
        "PASS" if recent_ratio >= rules["min_recent_5yr_ratio"] else "FAIL",
        f"{recent_cnt}/{len(cited_keys)} ({100*recent_ratio:.1f}%) >= {cutoff_year}",
        f">= {100*rules['min_recent_5yr_ratio']:.0f}% within 5 years",
        "Checks contemporary Q1/Q2 literature currency.",
    )

    # Mandatory declarations (checked as present in camera_ready, or noted for Title Page in submission)
    decl_missing = [d for d in rules["mandatory_declarations"] if d.lower() not in clean_tex.lower()]
    if mode == "camera_ready":
        add_gate(
            gates,
            "VER-DECL",
            "FAIL" if decl_missing else "PASS",
            f"Missing: {decl_missing}" if decl_missing else f"All {len(rules['mandatory_declarations'])} present",
            f"Required: {rules['mandatory_declarations']}",
            "Camera-ready declarations check.",
        )
    else:
        add_gate(
            gates,
            "VER-DECL",
            "PASS",
            f"Deferred/present check ({len(decl_missing)} absent from blinded body)",
            "Place author-identifying declarations on separate Title Page",
            "In double-blind submission, Data Availability (anonymized) stays in body while CRediT/Funding/COI move to Title Page.",
        )

    # Body length & LaTeX hygiene
    body_words = count_body_words(clean_tex)
    bmin, bmax = rules["body_words_target"]
    if body_words >= bmin and body_words <= bmax:
        b_status = "PASS"
    elif body_words >= int(0.65 * bmin):
        b_status = "WARN"
    else:
        b_status = "FAIL"
    add_gate(
        gates,
        "VER-BODY-WORDS",
        b_status,
        f"~{body_words} prose words (excl. tables/figs/display math)",
        f"[{bmin}, {bmax}] words",
        "Target full-length research article prose depth.",
    )

    has_bad_md = ("`" in clean_tex) or ("**" in clean_tex)
    has_pdf = tex_path.with_suffix(".pdf").is_file()
    add_gate(
        gates,
        "VER-TEX-HYGIENE",
        "FAIL" if has_bad_md else ("PASS" if has_pdf else "WARN"),
        f"stray_markdown={has_bad_md}, pdf_exists={has_pdf}",
        "Zero stray markdown tokens, compiled PDF present",
        "Clean LaTeX syntax and PDF deliverable verification.",
    )

    counts = {
        "PASS": sum(1 for g in gates if g["status"] == "PASS"),
        "WARN": sum(1 for g in gates if g["status"] == "WARN"),
        "FAIL": sum(1 for g in gates if g["status"] == "FAIL"),
    }
    return {
        "tex_file": str(tex_path),
        "journal_id": profile["journal_id"],
        "journal_name": profile["journal_name"],
        "mode": mode,
        "metrics_snapshot": {
            "title": title,
            "abstract_words": abs_words,
            "highlights_count": len(hls),
            "keywords_count": len(kws),
            "body_words_approx": body_words,
            "unique_cited_refs": len(cited_keys),
            "recent_5yr_count": recent_cnt,
            "recent_5yr_ratio": round(recent_ratio, 4),
            "num_figures": len(re.findall(r"\\includegraphics", clean_tex)),
            "num_tables": len(re.findall(r"\\begin\{table\*?\}", clean_tex)),
            "num_eq_labels": len(re.findall(r"\\label\{eq:", clean_tex)),
            "author_identity_hits": id_hits,
        },
        "counts": counts,
        "gates": gates,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify a LaTeX manuscript against Journal Standards Vault.")
    parser.add_argument("--tex", required=True, help="Path to target .tex manuscript.")
    parser.add_argument("--journal", required=True, help="Journal alias (caie, eswa, jipe) or path to JSON profile.")
    parser.add_argument("--bib", default=None, help="Optional path to .bib file (defaults to sibling refs.bib).")
    parser.add_argument("--mode", choices=["submission", "camera_ready"], default="submission", help="Audit mode.")
    parser.add_argument("--json", default=None, help="Optional JSON output path.")
    parser.add_argument("--strict", action="store_true", help="Exit non-zero if any FAIL gate occurs.")
    args = parser.parse_args()

    tex_path = pathlib.Path(args.tex).resolve()
    bib_path = pathlib.Path(args.bib).resolve() if args.bib else None
    profile = load_vault_profile(args.journal)
    result = verify_manuscript(tex_path, profile, bib_path=bib_path, mode=args.mode)

    print(f"=== VERIFY [{result['journal_name']} | mode={args.mode}] : {tex_path.name} ===")
    print(
        f"Summary: {result['counts']['PASS']} PASS | {result['counts']['WARN']} WARN | {result['counts']['FAIL']} FAIL "
        f"(~{result['metrics_snapshot']['body_words_approx']} body words, {result['metrics_snapshot']['abstract_words']} abs words, "
        f"{result['metrics_snapshot']['unique_cited_refs']} refs)"
    )
    for g in result["gates"]:
        print(f"  [{g['status']:4s}] {g['id']:16s} | obs={g['observed']} | exp={g['expected']}")

    if args.json:
        pathlib.Path(args.json).write_text(json.dumps(result, indent=2), encoding="utf-8")
    if args.strict and result["counts"]["FAIL"] > 0:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
