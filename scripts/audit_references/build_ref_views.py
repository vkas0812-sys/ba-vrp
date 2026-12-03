#!/usr/bin/env python3
"""Deterministic bibliography view builder (Single Source of Truth -> Markdown views).

Reads:
  - doc/references/references.bib         (SSOT 1: verified BibTeX metadata)
  - doc/references/literature_matrix.csv  (SSOT 2: thesis role, stream, chapter & model mapping)
  - doc/references/pdfs/<citekey>.pdf     (Single deduplicated local PDF folder)

Generates:
  - doc/references/references.md          (APA 7th numbered bibliography [1]..[N])
  - doc/references/literature_matrix.md   (Master synthesis table + Core Key Papers + Math Mapping)

Usage:
  python3 scripts/audit_references/build_ref_views.py doc/references
  python3 scripts/audit_references/build_ref_views.py doc/references --check
"""

from __future__ import annotations

import argparse
import csv
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).parent))
from verify_citations import parse_bib  # noqa: E402

# LaTeX accent decoding table -> clean Unicode for APA 7th Markdown output
_LATEX_ACCENTS = [
    (r"\{\\'\{\\i\}\}", "í"), (r"\\'\{\\i\}", "í"),
    (r"\{\\'\\i\}", "í"), (r"\\'\\i", "í"),
    (r"\{\\'i\}", "í"), (r"\\'i", "í"),
    (r"\{\\'a\}", "á"), (r"\\'a", "á"), (r"\{\\'e\}", "é"), (r"\\'e", "é"),
    (r"\{\\'o\}", "ó"), (r"\\'o", "ó"), (r"\{\\'u\}", "ú"), (r"\\'u", "ú"),
    (r"\{\\'c\}", "ć"), (r"\\'c", "ć"),
    (r"\{\\`E\}", "È"), (r"\\`E", "È"), (r"\{\\`e\}", "è"), (r"\\`e", "è"),
    (r"\{\\~n\}", "ñ"), (r"\\~n", "ñ"),
    (r'\{\\"o\}', "ö"), (r'\\"o', "ö"), (r'\{\\"u\}', "ü"), (r'\\"u', "ü"), (r'\{\\"a\}', "ä"), (r'\\"a', "ä"),
    (r"\{\\v\{S\}\}", "Š"), (r"\\v\{S\}", "Š"), (r"\{\\v\{c\}\}", "č"), (r"\\v\{c\}", "č"),
    (r"\{\\o\}", "ø"), (r"\{\\O\}", "Ø"),
    (r"\\&", "&"),
]


def latex_to_unicode(s: str) -> str:
    s = s or ""
    for pat, repl in _LATEX_ACCENTS:
        s = re.sub(pat, repl, s)
    s = s.replace("--", "–")
    s = s.replace("{", "").replace("}", "")
    return re.sub(r"\s+", " ", s).strip()


def _format_one_author(raw: str, initials_first: bool = False) -> str:
    raw = raw.strip()
    if raw.startswith("{") and raw.endswith("}"):
        return latex_to_unicode(raw)
    clean = latex_to_unicode(raw)
    if "," not in clean:
        return clean
    family, given = [p.strip() for p in clean.split(",", 1)]
    if not given:
        return family
    initials = []
    for tok in given.split():
        if "-" in tok:
            sub = "-".join(f"{p[0]}." if not p.endswith(".") else p for p in tok.split("-") if p)
            initials.append(sub)
        elif tok.endswith("."):
            initials.append(tok)
        else:
            initials.append(f"{tok[0]}.")
    init_str = " ".join(initials)
    return f"{init_str} {family}" if initials_first else f"{family}, {init_str}"


def format_authors_apa(author_field: str, initials_first: bool = False) -> str:
    raw = (author_field or "").strip()
    if not raw:
        return ""
    if raw.startswith("{") and raw.endswith("}"):
        return latex_to_unicode(raw)
    parts = [p.strip() for p in re.split(r"\s+and\s+", raw) if p.strip()]
    formatted = [_format_one_author(p, initials_first=initials_first) for p in parts]
    n = len(formatted)
    if n == 1:
        return formatted[0]
    if n <= 20:
        return ", ".join(formatted[:-1]) + f", & {formatted[-1]}"
    return ", ".join(formatted[:19]) + f", … {formatted[-1]}"


def _end_sentence(text: str) -> str:
    return text if text.endswith(("?", "!", ".")) else f"{text}."


def format_apa_entry(idx: int, e: dict) -> str:
    etype = e.get("_type", "article")
    authors = format_authors_apa(e.get("author", ""))
    year = latex_to_unicode(e.get("year", ""))
    title = latex_to_unicode(e.get("title", ""))
    journal = latex_to_unicode(e.get("journal", ""))
    vol = latex_to_unicode(e.get("volume", ""))
    num = latex_to_unicode(e.get("number", ""))
    pages = latex_to_unicode(e.get("pages", ""))
    doi = (e.get("doi") or "").strip()
    url = (e.get("url") or "").strip()
    link = f"https://doi.org/{doi}" if doi else url

    if etype == "book":
        pub = latex_to_unicode(e.get("publisher", ""))
        title_clean = title
        ed_suffix = ""
        m_ed = re.search(r"\s*\(([^)]*ed\.)\)\s*$", title_clean, re.I)
        if m_ed:
            title_clean = title_clean[:m_ed.start()].strip()
            ed_suffix = f" ({m_ed.group(1)})"
        return f"[{idx}] {authors} ({year}). *{title_clean}*{ed_suffix}. {pub}. {link}".strip()

    if etype == "incollection":
        ed = format_authors_apa(e.get("editor", ""), initials_first=True)
        bt = latex_to_unicode(e.get("booktitle", ""))
        pub = latex_to_unicode(e.get("publisher", ""))
        vp = f" (Vol. {vol}, pp. {pages})" if vol and pages else (f" (pp. {pages})" if pages else "")
        return f"[{idx}] {authors} ({year}). {_end_sentence(title)} In {ed} (Ed.), *{bt}*{vp}. {pub}. {link}".strip()

    if etype == "online":
        if journal in ("VOV",):
            return f"[{idx}] {authors} ({year}). {_end_sentence(title)} *{journal}*. {link}".strip()
        return f"[{idx}] {authors} ({year}). *{title}*. {link}".strip()

    # Default: @article
    venue = f"*{journal}, {vol}*" if vol else f"*{journal}*"
    if num:
        venue += f"({num})"
    if pages:
        if "–" in pages or "-" in pages or pages.startswith("e"):
            venue += f", {pages}"
        else:
            venue += f", Article {pages}"
    return f"[{idx}] {authors} ({year}). {_end_sentence(title)} {venue}. {link}".strip()


def build_references_md(entries: list[dict]) -> str:
    lines = [
        "# References",
        "",
        "<!-- AUTO-GENERATED from doc/references/references.bib via scripts/audit_references/build_ref_views.py. Do not edit manually. -->",
        "",
    ]
    for idx, e in enumerate(entries, 1):
        lines.append(format_apa_entry(idx, e))
        lines.append("")
    return "\n".join(lines)


def short_citation(e: dict) -> str:
    raw_auth = e.get("author", "").strip()
    yr = latex_to_unicode(e.get("year", ""))

    def sur(p: str) -> str:
        if p.startswith("{") and p.endswith("}"):
            t = latex_to_unicode(p)
            if "Food and Agriculture Organization" in t:
                return "FAO"
            if "Voice of Vietnam" in t:
                return "VOV"
            return t
        c = latex_to_unicode(p)
        return c.split(",", 1)[0].strip()

    if raw_auth.startswith("{") and raw_auth.endswith("}"):
        parts = [raw_auth]
    else:
        parts = [p.strip() for p in re.split(r"\s+and\s+", raw_auth) if p.strip()]

    if not parts:
        return f"({yr})"
    if len(parts) == 1:
        return f"{sur(parts[0])} ({yr})"
    if len(parts) == 2:
        return f"{sur(parts[0])} & {sur(parts[1])} ({yr})"
    return f"{sur(parts[0])} et al. ({yr})"


def build_literature_matrix_md(entries: list[dict], rows: list[dict], pdf_dir: pathlib.Path) -> str:
    by_key = {e["_key"]: (idx, e) for idx, e in enumerate(entries, 1)}
    local_pdfs = {p.stem: p.name for p in sorted(pdf_dir.glob("*.pdf"))} if pdf_dir.exists() else {}

    key_papers = [r for r in rows if r["tier"] == "Key Paper"]
    foundations = [r for r in rows if r["tier"] == "Foundation"]
    n_pdf = sum(1 for r in rows if r["citekey"] in local_pdfs)

    out = [
        "# Master Literature Matrix — BA-VRP Thesis",
        "",
        "<!-- AUTO-GENERATED from doc/references/references.bib + doc/references/literature_matrix.csv via scripts/audit_references/build_ref_views.py. Do not edit manually. -->",
        "",
        f"**Snapshot:** **{len(entries)}** verified references (`[1]`–`[{len(entries)}]`) | "
        f"**{len(key_papers)}** Core Key Papers | **{len(foundations)}** Mathematical/Methodological Foundations | "
        f"**{n_pdf}/{len(entries)}** deduplicated local PDFs in [`pdfs/`](pdfs/).",
        "",
        "---",
        "",
        "## 1. Core Key Papers & Foundations (Chapters 1–5 Pillars)",
        "",
        "| Ref | Citation | Citekey | Tier | Stream | Chapters | Role in BA-VRP | Access |",
        "|---|---|---|---|---|---|---|---|",
    ]

    for r in rows:
        if r["tier"] not in ("Key Paper", "Foundation"):
            continue
        idx, e = by_key[r["citekey"]]
        doi = (e.get("doi") or "").strip()
        url = f"https://doi.org/{doi}" if doi else (e.get("url") or "").strip()
        access_parts = []
        if r["citekey"] in local_pdfs:
            access_parts.append(f"[PDF](pdfs/{local_pdfs[r['citekey']]})")
        if r["notes_file"]:
            access_parts.append(f"[Note]({r['notes_file']})")
        if url:
            access_parts.append(f"[Link]({url})")
        out.append(
            f"| [{idx}] | {short_citation(e)} | `{r['citekey']}` | **{r['tier']}** | {r['stream']} | {r['chapters']} | {r['role']} | {' · '.join(access_parts)} |"
        )

    out += [
        "",
        "---",
        "",
        "## 2. Mathematical Model Component Mapping",
        "",
        "| Model Component | Formal Representation | Primary Pillars | Supporting Literature |",
        "|---|---|---|---|",
        "| **Stage 1 — Fuzzy–Neutrosophic Risk** | SVNS $(T,I,F) \\to$ TFN $\\tilde{z} \\to U_\\alpha(\\tilde{z})$ | `wang2010single`, `jimenez2007linear`, `liu2002expected`, `pishvaee2012robust`, `inuiguchi2000possibilistic` | `ghosh2023closed`, `mohammadi2020robust`, `barma2021hybrid`, `zhao2026biobjective` |",
        "| **Objective 1 — Logistics Cost** | $\\min Z_{\\text{cost}}$ (activation, travel, wash, fleet) | `sessomboon2025multi`, `guitian2019routing` | `gamezalban2024optimizing`, `lin2024sustainable`, `govindan2024biobjective`, `rodriguezpereira2026comparison` |",
        "| **Objective 2 — Peak Biosecurity Risk** | $\\min \\Omega = \\max R_{ij} x_{ij}^m \\le \\varepsilon$ | `wang2023routing`, `zhao2025biobjective`, `galvis2025mitigating` | `zhang2025vehicle`, `wang2026dynamic`, `sadatikeneti2026risk`, `duan2025understanding` (excluded CVaR) |",
        "| **Group G1–G2 — Coverage & Compartments** | $\\sum_r a_{ir} X_r = 1$, $u_{i,c} \\le Q_c$ | `sessomboon2025multi`, `guitian2019routing`, `ostermeier2021multi` | `gu2024vehicle`, `baptista2024exact`, `diazmadronero2017mathematical` |",
        "| **Group G3 — Multi-Trip & Time Windows** | $t_j \\ge t_i + s_i + t_{ij}$, 30-min reload | `tirkolaee2021sustainable`, `guitian2019routing`, `zhang2024multi` | `sessomboon2025multi`, `diazmadronero2017mathematical` |",
        "| **Group G4 — C&D Station Location-Routing** | $x_{iw}^m \\le y_w$, joint location-routing | `zhao2025biobjective`, `tirkolaee2021sustainable`, `mohammadi2020robust`, `nagy2007location`, `prodhon2014survey` | `lin2024sustainable`, `govindan2024biobjective`, `tang2025improved`, `pourmohammadi2023solving` |",
        "| **Group G5 — Contamination Memory & C&D** | $\\rho \\oplus_u s$, $\\delta_h \\rho$, dirty-flag $z_{ikt}$ | `galvis2025mitigating`, `martinez2025truck`, `galvis2024role` | `dee2018survival`, `dee2020risk`, `galvis2022modelling`, `niederwerder2021mitigating` |",
        "| **Group G6 — Spatial GIS Buffer (Extension)** | Outbreak-zone corridor avoidance | `foroutan2025gis`, `wang2026dynamic` | `wang2023routing` |",
        "| **Exact Algorithms — `A2-Profile` & `A2-CG-SR`** | Bitmask Pareto-profile join + 3-farm SR cuts | `toth2014vehicle`, `wang2023routing`, `zhao2025biobjective` | `tadaros2025evaluating`, `baptista2024exact` |",
        "",
        "---",
        "",
        f"## 3. Complete Reference Matrix (`[1]`–`[{len(entries)}]`, Single Source of Truth)",
        "",
        "| # | Citation | Citekey | Tier | Stream | Chapters | Model Component | Role | PDF / Links |",
        "|---|---|---|---|---|---|---|---|---|",
    ]

    for r in rows:
        idx, e = by_key[r["citekey"]]
        doi = (e.get("doi") or "").strip()
        url = f"https://doi.org/{doi}" if doi else (e.get("url") or "").strip()
        links = []
        if r["citekey"] in local_pdfs:
            links.append(f"[PDF](pdfs/{local_pdfs[r['citekey']]})")
        else:
            links.append(r["pdf_source"])
        if r["notes_file"]:
            links.append(f"[Note]({r['notes_file']})")
        if url:
            links.append(f"[DOI/URL]({url})")
        out.append(
            f"| {idx} | {short_citation(e)} | `{r['citekey']}` | {r['tier']} | {r['stream']} | {r['chapters']} | {r['model_component']} | {r['role']} | {' · '.join(links)} |"
        )

    out.append("")
    return "\n".join(out)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("ref_dir", help="Path to doc/references directory")
    ap.add_argument("--check", action="store_true", help="Fail with exit code 1 if generated views are out of sync")
    args = ap.parse_args()

    ref_dir = pathlib.Path(args.ref_dir)
    bib_path = ref_dir / "references.bib"
    csv_path = ref_dir / "literature_matrix.csv"
    ref_md_path = ref_dir / "references.md"
    mat_md_path = ref_dir / "literature_matrix.md"
    pdf_dir = ref_dir / "pdfs"

    entries = parse_bib(bib_path.read_text(encoding="utf-8"))
    with csv_path.open("r", encoding="utf-8", newline="") as fh:
        rows = list(csv.DictReader(fh))

    bib_keys = [e["_key"] for e in entries]
    csv_keys = [r["citekey"] for r in rows]
    if bib_keys != csv_keys:
        missing_in_csv = [k for k in bib_keys if k not in set(csv_keys)]
        extra_in_csv = [k for k in csv_keys if k not in set(bib_keys)]
        print(f"ERROR: references.bib ({len(bib_keys)}) and literature_matrix.csv ({len(csv_keys)}) keys differ!", file=sys.stderr)
        if missing_in_csv:
            print("  Missing in CSV:", missing_in_csv, file=sys.stderr)
        if extra_in_csv:
            print("  Extra in CSV  :", extra_in_csv, file=sys.stderr)
        if not missing_in_csv and not extra_in_csv:
            print("  Order mismatch between references.bib and literature_matrix.csv!", file=sys.stderr)
        return 1

    expected_ref_md = build_references_md(entries)
    expected_mat_md = build_literature_matrix_md(entries, rows, pdf_dir)

    if args.check:
        ok = True
        for path, expected in ((ref_md_path, expected_ref_md), (mat_md_path, expected_mat_md)):
            cur = path.read_text(encoding="utf-8") if path.exists() else ""
            if cur != expected:
                print(f"DRIFT DETECTED: {path} is out of sync with SSOT (.bib / .csv). Run build_ref_views.py!", file=sys.stderr)
                ok = False
        if ok:
            print(f"VIEWS IN SYNC: {ref_md_path.name} & {mat_md_path.name} match SSOT ({len(entries)} entries).")
            return 0
        return 1

    ref_md_path.write_text(expected_ref_md, encoding="utf-8")
    mat_md_path.write_text(expected_mat_md, encoding="utf-8")
    print(f"Generated {ref_md_path} and {mat_md_path} for {len(entries)} entries.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
