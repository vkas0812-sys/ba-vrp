#!/usr/bin/env python3
"""Layer 2B & Layer 3 helper: Cross-file SSOT sync + local PDF (<citekey>.pdf & SHA-256) + URL verifier.

Checks:
1. Alignment between `references.bib`, `references.md` ([1]..[N]), and `literature_matrix.csv`
   (exact citekey parity/order, valid `notes_file` references, zero non-portable `file:///` paths).
2. Local PDF verification (via PyMuPDF `fitz` if installed):
   - Every PDF in `doc/references/` must live inside `doc/references/pdfs/` and be named `<citekey>.pdf`.
   - Zero duplicate PDFs by SHA-256 content hash.
   - Pages 1–3 of every PDF match the corresponding BibTeX entry's title (`>= 75%` word coverage)
     and first-author surname (rasterized PDFs without text stream are flagged `pdf-scan-no-ocr`).
3. HTTP/title reachability check for `@online` / DOI-less URL entries.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import pathlib
import re
import sys
import urllib.error
import urllib.request

sys.path.insert(0, str(pathlib.Path(__file__).parent))
from verify_citations import first_surname, norm, parse_bib  # noqa: E402


def parse_references_md(md_path: pathlib.Path) -> dict[int, dict]:
    out: dict[int, dict] = {}
    if not md_path.exists():
        return out
    for line in md_path.read_text(encoding="utf-8").splitlines():
        m = re.match(r"^\[(\d+)\]\s+(.+)$", line.strip())
        if not m:
            continue
        idx = int(m.group(1))
        body = m.group(2)
        doi_m = re.search(r"https?://(?:dx\.)?doi\.org/(\S+)", body, re.I)
        url_m = re.search(r"(https?://\S+)", body)
        yr_m = re.search(r"\((\d{4})[a-z]?(?:, [^)]+)?\)", body)
        raw_doi = doi_m.group(1).rstrip(".,;") if doi_m else ""
        while raw_doi.endswith(")") and raw_doi.count(")") > raw_doi.count("("):
            raw_doi = raw_doi[:-1]
        raw_url = url_m.group(1).rstrip(".,;") if url_m else ""
        while raw_url.endswith(")") and raw_url.count(")") > raw_url.count("("):
            raw_url = raw_url[:-1]
        out[idx] = {
            "index": idx,
            "raw": body,
            "doi": raw_doi,
            "url": raw_url,
            "year": yr_m.group(1) if yr_m else "",
        }
    return out


def check_literature_matrix_and_markdown(ref_dir: pathlib.Path, entries: list[dict]) -> list[str]:
    issues: list[str] = []
    csv_path = ref_dir / "literature_matrix.csv"
    bib_keys = [e["_key"] for e in entries]
    bib_key_set = set(bib_keys)

    if not csv_path.exists():
        issues.append("Missing SSOT metadata table: literature_matrix.csv")
    else:
        with csv_path.open("r", encoding="utf-8", newline="") as f:
            rows = list(csv.DictReader(f))
        csv_keys = [r.get("citekey", "").strip() for r in rows]
        if len(csv_keys) != len(set(csv_keys)):
            seen: set[str] = set()
            dups = [k for k in csv_keys if k in seen or seen.add(k)]  # type: ignore[func-returns-value]
            issues.append(f"Duplicate citekeys in literature_matrix.csv: {dups}")
        missing_in_csv = [k for k in bib_keys if k not in set(csv_keys)]
        extra_in_csv = [k for k in csv_keys if k not in bib_key_set]
        if missing_in_csv:
            issues.append(f"Citekeys in references.bib missing from literature_matrix.csv: {missing_in_csv}")
        if extra_in_csv:
            issues.append(f"Citekeys in literature_matrix.csv not found in references.bib: {extra_in_csv}")
        if not missing_in_csv and not extra_in_csv and csv_keys != bib_keys:
            issues.append("Row order in literature_matrix.csv does not match references.bib order")
        for r in rows:
            nf = r.get("notes_file", "").strip()
            if nf and not (ref_dir / nf).exists():
                issues.append(f"literature_matrix.csv notes_file '{nf}' for `{r.get('citekey')}` does not exist")

    for md in sorted(ref_dir.rglob("*.md")):
        text = re.sub(r"`[^`]*`", "", md.read_text(encoding="utf-8"))
        for m in re.finditer(r"file:///[^\s)]+", text):
            issues.append(f"{md.relative_to(ref_dir)} contains non-portable local path: {m.group(0)}")
    return issues


def check_local_pdfs(ref_dir: pathlib.Path, entries: list[dict]) -> list[dict]:
    results: list[dict] = []
    try:
        import pymupdf as fitz
    except ImportError:
        try:
            import fitz
        except ImportError:
            return [{"warning": "PyMuPDF not installed; skipping local PDF text inspection"}]

    bib_by_key = {e["_key"]: (idx, e) for idx, e in enumerate(entries, 1)}
    pdf_dir = ref_dir / "pdfs"

    # Flag any PDF placed outside doc/references/pdfs/
    for p in sorted(ref_dir.rglob("*.pdf")):
        if p.parent != pdf_dir:
            results.append({
                "pdf": str(p.relative_to(ref_dir)),
                "status": "misplaced-pdf",
                "detail": "All PDFs must live in doc/references/pdfs/<citekey>.pdf",
            })

    if not pdf_dir.exists():
        return results

    seen_hashes: dict[str, str] = {}
    for pdf_path in sorted(pdf_dir.glob("*.pdf")):
        rel = str(pdf_path.relative_to(ref_dir))
        sha256 = hashlib.sha256(pdf_path.read_bytes()).hexdigest()
        if sha256 in seen_hashes:
            results.append({
                "pdf": rel,
                "duplicate_of": seen_hashes[sha256],
                "sha256": sha256[:16],
                "status": "duplicate-sha256",
            })
            continue
        seen_hashes[sha256] = rel

        key = pdf_path.stem
        if key not in bib_by_key:
            results.append({
                "pdf": rel,
                "status": "orphan-or-misnamed-pdf",
                "detail": f"Filename stem '{key}' is not a citekey in references.bib",
            })
            continue

        idx, entry = bib_by_key[key]
        doc = fitz.open(pdf_path)
        pages_text = "\n".join(doc[i].get_text() for i in range(min(3, len(doc))))
        norm_pdf = norm(pages_text)
        title_words = [w for w in norm(entry.get("title", "")).split() if len(w) > 3]
        matched_words = sum(1 for w in title_words if w in norm_pdf)
        title_cov = matched_words / max(1, len(title_words))
        doi = entry.get("doi", "").lower().strip()
        doi_in_pdf = bool(doi and doi in pages_text.lower())
        sur = first_surname(entry.get("author", "") or entry.get("editor", ""))
        sur_tok = sur.split()[0] if sur else ""
        author_in_pdf = bool(sur_tok and sur_tok in norm_pdf)
        if len(norm_pdf.strip()) == 0 and len(doc) >= 1:
            status = "pdf-scan-no-ocr"
        else:
            status = "pdf-verified" if (title_cov >= 0.75 and author_in_pdf) else "pdf-check-needed"
        results.append({
            "index": idx,
            "key": key,
            "pdf": rel,
            "pages": len(doc),
            "sha256": sha256[:12],
            "title_word_coverage": round(title_cov, 2),
            "author_in_pdf": author_in_pdf,
            "doi_in_pdf": doi_in_pdf,
            "status": status,
        })
    return results


def check_online_urls(entries: list[dict]) -> list[dict]:
    out = []
    for idx, e in enumerate(entries, 1):
        if e.get("doi"):
            continue
        url = e.get("url", "")
        if not url:
            continue
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (compatible; CitationAudit/1.0)"})
        try:
            with urllib.request.urlopen(req, timeout=15) as r:
                html = r.read(32768).decode("utf-8", errors="ignore")
                tm = re.search(r"<title[^>]*>(.*?)</title>", html, re.I | re.S)
                page_title = re.sub(r"\s+", " ", tm.group(1)).strip() if tm else ""
                out.append({"index": idx, "key": e["_key"], "url": url, "http_status": r.status, "page_title": page_title})
        except urllib.error.HTTPError as exc:
            out.append({"index": idx, "key": e["_key"], "url": url, "http_status": exc.code, "error": str(exc)})
        except Exception as exc:
            out.append({"index": idx, "key": e["_key"], "url": url, "http_status": "error", "error": str(exc)})
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("ref_dir", help="Path to references directory containing references.bib / literature_matrix.csv")
    ap.add_argument("--json", metavar="PATH", help="Save JSON report")
    ap.add_argument("--strict", action="store_true", help="Exit with code 1 on any sync, matrix, PDF, duplicate, or 404 URL error")
    args = ap.parse_args()

    ref_dir = pathlib.Path(args.ref_dir)
    bib_path = ref_dir / "references.bib"
    md_path = ref_dir / "references.md"

    entries = parse_bib(bib_path.read_text(encoding="utf-8"))
    md_refs = parse_references_md(md_path)

    sync_issues: list[str] = []
    if md_refs and len(md_refs) != len(entries):
        sync_issues.append(f"Count mismatch: references.bib has {len(entries)} entries vs references.md has {len(md_refs)}")

    for idx, e in enumerate(entries, 1):
        m = md_refs.get(idx)
        if not m:
            if md_refs:
                sync_issues.append(f"[{idx}] ({e['_key']}) missing in references.md")
            continue
        b_doi = e.get("doi", "").lower().strip()
        m_doi = m.get("doi", "").lower().strip()
        if b_doi != m_doi:
            sync_issues.append(f"[{idx}] {e['_key']} DOI mismatch: bib='{b_doi}' vs md='{m_doi}'")
        b_yr = re.sub(r"\D", "", e.get("year", ""))[:4]
        if b_yr and m["year"] and b_yr != m["year"]:
            sync_issues.append(f"[{idx}] {e['_key']} Year mismatch: bib='{b_yr}' vs md='{m['year']}'")

    matrix_issues = check_literature_matrix_and_markdown(ref_dir, entries)
    pdf_results = check_local_pdfs(ref_dir, entries)
    url_results = check_online_urls(entries)

    bad_pdfs = [p for p in pdf_results if p.get("status") not in ("pdf-verified", "pdf-scan-no-ocr") and "warning" not in p]
    dead_urls = [u for u in url_results if u.get("http_status") in (404, 410)]

    report = {
        "bib_count": len(entries),
        "md_count": len(md_refs),
        "sync_issues": sync_issues,
        "matrix_and_md_issues": matrix_issues,
        "pdf_checks": pdf_results,
        "online_url_checks": url_results,
    }
    print(
        f"Bib entries: {len(entries)} | MD entries: {len(md_refs)} | "
        f"PDFs checked: {len(pdf_results)} | URLs checked: {len(url_results)}"
    )
    for s in sync_issues + matrix_issues:
        print("  ISSUE:", s)
    for p in pdf_results:
        if p.get("status") != "pdf-verified":
            print("  PDF NOTE:", p)
    for u in url_results:
        print(f"  URL [{u['index']}] {u['key']}: status={u['http_status']} title='{u.get('page_title', u.get('error', ''))[:80]}'")

    if args.json:
        pathlib.Path(args.json).write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")

    if args.strict and (sync_issues or matrix_issues or bad_pdfs or dead_urls):
        print("STRICT AUDIT FAILED!", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
