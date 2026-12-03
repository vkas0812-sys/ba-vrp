#!/usr/bin/env python3
r"""Verify that references exist and match their metadata (Crossref, DataCite, OpenAlex, arXiv).

Patched & enhanced edition:
- Accurate LaTeX diacritics normalization (handles \'{\i}, {\'a}, {\~n}, {\"u}, \c{c}, etc.)
- Crossref subtitle + book edition handling (e.g., SIAM/Springer monographs with subtitles)
- Compound surname prefix awareness (e.g., Spanish/Portuguese dual surnames) with audit notes
- Full canonical metadata capture (all authors & order, print/online year, volume, issue, pages, article_number)
- Retraction Watch (Crossref `updated-by`) + OpenAlex `is_retracted` checks
- Zero external dependencies (Python 3.9+ standard library only)
"""

from __future__ import annotations

import argparse
import difflib
import json
import os
import re
import sys
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request

for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")

UA = "antigravity-citation-verification/1.1 (https://github.com/KalarisLabs/research-agent-skills)"
TITLE_OK, TITLE_WEAK = 0.90, 0.75


def http_json(url: str, retries: int = 3) -> dict | None:
    """Fetch JSON with polite User-Agent and exponential backoff."""
    mailto = os.environ.get("CROSSREF_MAILTO")
    headers = {"User-Agent": UA + (f" mailto:{mailto}" if mailto else ""), "Accept": "application/json"}
    for attempt in range(retries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=20) as r:
                return json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            if exc.code == 404:
                return None
            if exc.code in (429, 500, 502, 503, 504) and attempt < retries - 1:
                retry_after = exc.headers.get("Retry-After", "") if exc.headers else ""
                time.sleep(min(int(retry_after), 30) if retry_after.isdigit() else 2 ** attempt * 2)
                continue
            raise
        except urllib.error.URLError:
            if attempt < retries - 1:
                time.sleep(2 ** attempt)
                continue
            raise
    return None


def _value(text: str, i: int) -> tuple[str, int]:
    """Read a BibTeX field value starting at index i."""
    parts = []
    while True:
        while i < len(text) and text[i].isspace():
            i += 1
        if i >= len(text):
            return "".join(parts), i
        if text[i] == "{":
            depth, j = 0, i
            while j < len(text):
                if text[j] == "{":
                    depth += 1
                elif text[j] == "}":
                    depth -= 1
                    if depth == 0:
                        break
                j += 1
            parts.append(text[i + 1:j])
            i = j + 1
        elif text[i] == '"':
            j = text.index('"', i + 1)
            parts.append(text[i + 1:j])
            i = j + 1
        else:
            m = re.match(r"[^,}\s#]+", text[i:])
            parts.append(m.group(0) if m else "")
            i += m.end() if m else 1
        while i < len(text) and text[i].isspace():
            i += 1
        if i < len(text) and text[i] == "#":
            i += 1
            continue
        return "".join(parts), i


def parse_bib(text: str) -> list[dict]:
    """Parse a BibTeX string into a list of entry dicts."""
    out = []
    for m in re.finditer(r"@(\w+)\s*[{(]\s*([^,\s]+)\s*,", text):
        if m.group(1).lower() in ("comment", "preamble", "string"):
            continue
        entry, i = {"_type": m.group(1).lower(), "_key": m.group(2)}, m.end()
        while True:
            fm = re.match(r"\s*([A-Za-z][\w:-]*)\s*=\s*", text[i:])
            if not fm:
                break
            v, i = _value(text, i + fm.end())
            entry[fm.group(1).lower()] = re.sub(r"\s+", " ", v).strip()
            cm = re.match(r"\s*,", text[i:])
            if not cm:
                break
            i += cm.end()
        out.append(entry)
    return out


def clean_latex(s: str) -> str:
    """Convert LaTeX escapes and diacritic macros to plain characters without inserting spurious spaces."""
    s = s or ""
    specials = {
        r"\i": "i", r"\j": "j", r"\l": "l", r"\L": "L",
        r"\o": "o", r"\O": "O", r"\ss": "ss", r"\ae": "ae",
        r"\AE": "AE", r"\oe": "oe", r"\OE": "OE", r"\aa": "aa", r"\AA": "AA",
    }
    for k, v in specials.items():
        s = re.sub(re.escape(k) + r"(?![a-zA-Z])", v, s)
    # Strip accent commands (\'a, \'{\i}, {\'a}, \~{n}, \"u, \v{c}, \c{c}, etc.)
    s = re.sub(r"\\['`^\"~=.uvHcdbtrk]\s*\{?\s*([a-zA-Z])\s*\}?", r"\1", s)
    s = re.sub(r"\\[a-zA-Z]+\s*|[{}$\\]", "", s)
    return s


def norm(s: str) -> str:
    """Normalize text to ASCII lowercase alphanumeric tokens."""
    s = clean_latex(s)
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", " ", s).strip()


def strip_edition(title: str) -> str:
    """Remove trailing edition markers like '(2nd ed.)' from book titles."""
    return re.sub(r"\s*\(\d+(?:st|nd|rd|th)\s+ed(?:ition|\.)?\)\s*$", "", title or "", flags=re.I)


def similarity(a: str, b: str) -> float:
    """Compute normalized sequence similarity."""
    return difflib.SequenceMatcher(None, norm(a), norm(b)).ratio()


def title_similarity(bib_title: str, got: dict) -> float:
    """Compare BibTeX title against canonical title and title+subtitle (ignoring edition tags)."""
    t_raw = got.get("title") or ""
    t_full = got.get("full_title") or t_raw
    b_clean = strip_edition(bib_title)
    return max(
        similarity(bib_title, t_raw),
        similarity(b_clean, t_raw),
        similarity(bib_title, t_full),
        similarity(b_clean, t_full),
    )


def parse_bib_surnames(authors: str) -> list[str]:
    """Extract normalized surnames for all authors in a BibTeX author field."""
    if not authors:
        return []
    surnames = []
    for part in re.split(r"\s+and\s+", authors):
        part = part.strip()
        if not part or part.lower() == "others":
            continue
        if "," in part:
            sur = part.split(",")[0]
        else:
            toks = part.split()
            sur = toks[-1] if toks else ""
        surnames.append(norm(sur))
    return surnames


def first_surname(authors: str) -> str:
    """Return normalized surname of first author."""
    surnames = parse_bib_surnames(authors)
    return surnames[0] if surnames else ""


def authors_agree(bib_author: str, rec_author: str) -> tuple[bool, str | None]:
    """Check first-author surname agreement, handling compound Hispanic/hyphenated surnames and IEEE Given+Surname fields."""
    if not bib_author or not rec_author:
        return True, None
    if bib_author == rec_author:
        return True, None
    b_toks = bib_author.split()
    r_toks = rec_author.split()
    min_len = min(len(b_toks), len(r_toks))
    if min_len >= 1 and b_toks[:min_len] == r_toks[:min_len] and len(b_toks[0]) >= 4:
        return True, f"compound surname difference: bib '{bib_author}' vs record '{rec_author}'"
    if min_len >= 1 and b_toks[-min_len:] == r_toks[-min_len:] and len(b_toks[-1]) >= 3:
        return True, f"given+surname field difference: bib '{bib_author}' vs record '{rec_author}'"
    return False, None


def crossref_record(doi: str) -> dict | None:
    data = http_json(f"https://api.crossref.org/works/{urllib.parse.quote(doi, safe='/')}")
    return data.get("message") if data else None


def crossref_search(title: str, author: str) -> list[dict]:
    q = urllib.parse.urlencode({
        "query.bibliographic": f"{clean_latex(title)} {author}".strip(),
        "rows": 3,
        "select": "DOI,title,subtitle,author,issued,published-print,published-online,container-title,volume,issue,page,article-number,type",
    })
    data = http_json(f"https://api.crossref.org/works?{q}")
    return (data or {}).get("message", {}).get("items", [])


def openalex_search(title: str) -> list[dict]:
    select = "id,doi,title,publication_year,authorships,is_retracted"
    q = urllib.parse.urlencode({"search": clean_latex(title), "per-page": 3, "select": select})
    data = http_json(f"https://api.openalex.org/works?{q}")
    return (data or {}).get("results", [])


def arxiv_search(title: str, author: str) -> list[dict]:
    import xml.etree.ElementTree as ET

    query = f'ti:"{" ".join(norm(title).split()[:15])}"' + (f" AND au:{author}" if author else "")
    url = "https://export.arxiv.org/api/query?" + urllib.parse.urlencode({"search_query": query, "max_results": 5})
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=20) as r:
        root = ET.fromstring(r.read())
    ns = {"a": "http://www.w3.org/2005/Atom"}
    out = []
    for entry in root.findall("a:entry", ns):
        arxiv_id = re.sub(r"v\d+$", "", (entry.findtext("a:id", "", ns) or "").rsplit("/abs/", 1)[-1])
        first = entry.find("a:author/a:name", ns)
        t = " ".join((entry.findtext("a:title", "", ns) or "").split())
        out.append({
            "doi": f"10.48550/arXiv.{arxiv_id}" if arxiv_id else "",
            "title": t,
            "full_title": t,
            "year": int((entry.findtext("a:published", "", ns) or "0")[:4] or 0) or None,
            "first_author": norm(first.text.split()[-1]) if first is not None and first.text else "",
        })
    return out


RETRACTION_TYPES = {"retraction", "withdrawal", "removal"}
CONCERN_TYPES = {"expression_of_concern", "expression-of-concern"}


def crossref_notices(rec: dict) -> list[dict]:
    out = []
    for n in rec.get("updated-by") or []:
        kind = str(n.get("type", "")).lower().replace(" ", "_")
        out.append({"type": kind, "doi": n.get("DOI", ""), "source": n.get("source", "")})
    return out


def datacite_record(doi: str) -> dict | None:
    data = http_json(f"https://api.datacite.org/dois/{urllib.parse.quote(doi, safe='/')}")
    attrs = ((data or {}).get("data") or {}).get("attributes")
    if not attrs:
        return None
    creators = attrs.get("creators") or [{}]
    first = creators[0].get("familyName") or (creators[0].get("name") or "").split(",")[0]
    t = (attrs.get("titles") or [{}])[0].get("title", "")
    return {
        "doi": doi, "title": t, "full_title": t,
        "year": attrs.get("publicationYear"), "first_author": norm(first),
        "venue": attrs.get("publisher") or "", "source": "datacite", "notices": [],
    }


def _extract_cr_year(rec: dict, key: str) -> int | None:
    parts = (rec.get(key) or {}).get("date-parts") or [[None]]
    return parts[0][0] if parts and parts[0] and parts[0][0] else None


def cr_fields(rec: dict) -> dict:
    authors = rec.get("author") or []
    year_print = _extract_cr_year(rec, "published-print")
    year_online = _extract_cr_year(rec, "published-online")
    year_issued = _extract_cr_year(rec, "issued")
    year_created = _extract_cr_year(rec, "created")
    year = year_print or year_online or year_issued or year_created
    title_main = (rec.get("title") or [""])[0]
    subtitle = (rec.get("subtitle") or [""])[0]
    full_title = f"{title_main}: {subtitle}" if subtitle and subtitle.lower() not in title_main.lower() else title_main
    all_surnames = [norm(a.get("family", "")) for a in authors if a.get("family")]
    return {
        "doi": rec.get("DOI", ""),
        "title": title_main,
        "subtitle": subtitle,
        "full_title": full_title,
        "year": year,
        "year_print": year_print,
        "year_online": year_online,
        "year_issued": year_issued,
        "first_author": all_surnames[0] if all_surnames else "",
        "all_surnames": all_surnames,
        "authors_raw": [{"given": a.get("given", ""), "family": a.get("family", "")} for a in authors],
        "venue": (rec.get("container-title") or [""])[0],
        "volume": rec.get("volume", ""),
        "issue": rec.get("issue", ""),
        "page": rec.get("page", ""),
        "article_number": rec.get("article-number", ""),
        "notices": crossref_notices(rec),
        "source": "crossref",
    }


def _oa_first_author(item: dict) -> str:
    first = ((item.get("authorships") or [{}])[0].get("author") or {}).get("display_name", "")
    return norm(first.split(" ")[-1]) if first else ""


def _oa_notice(is_retracted: object) -> list[dict]:
    return [{"type": "retraction", "doi": "", "source": "openalex"}] if is_retracted else []


_OA_DOWN = False


def _lookup_doi(doi: str) -> dict | None:
    global _OA_DOWN
    quoted = urllib.parse.quote(doi, safe="/")
    rec = crossref_record(doi)
    if rec is not None:
        got = cr_fields(rec)
        if not got["notices"] and not _OA_DOWN:
            try:
                with urllib.request.urlopen(
                    urllib.request.Request(f"https://api.openalex.org/works/doi:{quoted}?select=is_retracted",
                                           headers={"User-Agent": UA, "Accept": "application/json"}),
                    timeout=4,
                ) as r:
                    oa = json.loads(r.read().decode("utf-8"))
                    got["notices"] = _oa_notice(oa and oa.get("is_retracted"))
            except Exception:
                _OA_DOWN = True
        return got
    dc = datacite_record(doi)
    if dc is not None:
        return dc
    oa = http_json(f"https://api.openalex.org/works/doi:{quoted}")
    if oa is None:
        return None
    t = oa.get("title") or ""
    return {
        "doi": doi, "title": t, "full_title": t, "year": oa.get("publication_year"),
        "first_author": _oa_first_author(oa), "source": "openalex",
        "notices": _oa_notice(oa.get("is_retracted")),
    }


def _notice_problems(got: dict) -> tuple[list[str], bool]:
    problems, retracted = [], False
    for n in got.get("notices") or []:
        where = f" (notice DOI {n['doi']}, source {n['source']})" if n.get("doi") else f" (source {n['source']})"
        if n["type"] in RETRACTION_TYPES:
            retracted = True
            problems.append(f"RETRACTED: record carries a {n['type']} notice{where}; do not cite as support")
        elif n["type"] in CONCERN_TYPES:
            problems.append(f"expression of concern on this work{where}; review before citing")
    return problems, retracted


def _doi_problems(entry: dict, title: str, year: str, author: str, got: dict) -> tuple[list[str], list[str]]:
    problems, notes = [], []
    if title:
        sim = title_similarity(title, got)
        shown = got.get("full_title") or got.get("title") or ""
        if sim < TITLE_WEAK:
            problems.append(f"DOI points to a different work: '{shown}' (similarity {sim:.2f})")
        elif sim < TITLE_OK:
            problems.append(f"title differs from record: '{shown}' (similarity {sim:.2f})")
    if year and got.get("year"):
        valid_years = [y for y in (got.get("year"), got.get("year_print"), got.get("year_online"), got.get("year_issued")) if y]
        if valid_years and min(abs(int(year) - int(y)) for y in valid_years) > 1:
            problems.append(f"year {year} but record says {got['year']}")
        elif valid_years and int(year) not in [int(y) for y in valid_years]:
            notes.append(f"online/issue year difference: bib={year}, record={valid_years}")
    if author and got.get("first_author"):
        ok, note = authors_agree(author, got["first_author"])
        if not ok:
            problems.append(f"first author '{author}' but record says '{got['first_author']}'")
        elif note:
            notes.append(note)
    # Check full co-author count & order if Crossref returned all_surnames
    bib_surnames = parse_bib_surnames(entry.get("author", ""))
    cr_surnames = got.get("all_surnames") or []
    if bib_surnames and cr_surnames and "others" not in (entry.get("author", "").lower()):
        if len(bib_surnames) != len(cr_surnames):
            notes.append(f"co-author count differs: bib has {len(bib_surnames)} ({bib_surnames}), Crossref has {len(cr_surnames)} ({cr_surnames})")
        else:
            for idx, (bs, cs) in enumerate(zip(bib_surnames, cr_surnames)):
                ok_i, _ = authors_agree(bs, cs)
                if not ok_i:
                    notes.append(f"co-author #{idx+1} order/name differs: bib '{bs}' vs Crossref '{cs}' (full: {cr_surnames})")
                    break
    return problems, notes


def _check_by_doi(res: dict, entry: dict, title: str, doi: str, year: str, author: str) -> dict:
    got = _lookup_doi(doi)
    if got is None:
        res["status"] = "doi-not-found"
        res["problems"].append(f"DOI {doi} does not resolve in Crossref, DataCite or OpenAlex")
        return res
    res["record"] = got
    probs, notes = _doi_problems(entry, title, year, author, got)
    res["problems"].extend(probs)
    res["notes"].extend(notes)
    notice_problems, retracted = _notice_problems(got)
    res["problems"].extend(notice_problems)
    if retracted:
        res["status"] = "retracted"
    elif notice_problems:
        res["status"] = "uncertain"
    else:
        res["status"] = "verified" if not res["problems"] else "mismatch"
    return res


SOURCE_ERRORS = (urllib.error.URLError, TimeoutError, json.JSONDecodeError, ValueError)


def _title_candidates(title: str, author: str) -> tuple[list[dict], list[str]]:
    candidates: list[dict] = []
    failed: list[str] = []
    try:
        candidates += [cr_fields(item) for item in crossref_search(title, author)]
    except SOURCE_ERRORS:
        failed.append("Crossref")
    try:
        for item in openalex_search(title):
            doi = (item.get("doi") or "").replace("https://doi.org/", "")
            t = item.get("title") or ""
            candidates.append({
                "doi": doi, "title": t, "full_title": t,
                "year": item.get("publication_year"),
                "first_author": _oa_first_author(item),
                "notices": _oa_notice(item.get("is_retracted")),
            })
    except SOURCE_ERRORS:
        failed.append("OpenAlex")
    return candidates, failed


def _agrees(year: str, author: str, c: dict) -> tuple[bool, bool]:
    year_ok = not year or not c.get("year") or abs(int(year) - int(c["year"])) <= 1
    author_ok, _ = authors_agree(author, c.get("first_author", ""))
    return year_ok, author_ok


def _find_best(title: str, year: str, author: str) -> tuple[dict | None, list[str]]:
    candidates, failed = _title_candidates(title, author)

    def score(c: dict) -> float:
        year_ok, author_ok = _agrees(year, author, c)
        return title_similarity(title, c) + 0.2 * year_ok + 0.2 * author_ok

    best = max(candidates, key=score, default=None)
    if not best or title_similarity(title, best) < TITLE_OK or not all(_agrees(year, author, best)):
        try:
            candidates += arxiv_search(title, author)
        except SOURCE_ERRORS:
            failed.append("arXiv")
        best = max(candidates, key=score, default=None)
    if not candidates and len(failed) >= 3:
        raise urllib.error.URLError("all search sources failed: " + ", ".join(failed))
    return best, failed


def _classify_title_match(res: dict, best: dict, title: str, year: str, author: str) -> dict:
    year_ok, author_ok = _agrees(year, author, best)
    res["suggestion"] = best
    if year_ok and author_ok:
        notices = best.get("notices") or []
        if best.get("doi") and not notices and not best["doi"].startswith("10.48550/"):
            try:
                notices = (_lookup_doi(best["doi"]) or {}).get("notices") or []
            except (urllib.error.URLError, TimeoutError, json.JSONDecodeError):
                res["problems"].append("retraction check skipped (lookup failed); re-run to confirm")
        problems, retracted = _notice_problems({"notices": notices})
        res["problems"].extend(problems)
        res["status"] = "retracted" if retracted else "uncertain" if problems else (
            "found-add-doi" if best.get("doi") else "verified")
        return res
    res["status"] = "uncertain"
    if not year_ok:
        res["problems"].append(f"title matches but year {year} vs record {best['year']}")
    if not author_ok:
        res["problems"].append(f"title matches but first author '{author}' vs record '{best['first_author']}'")
    return res


def _classify_match(res: dict, best: dict | None, title: str, year: str, author: str,
                    failed: list[str] | None = None) -> dict:
    best_sim = title_similarity(title, best) if best else 0.0
    if best and best_sim >= TITLE_OK:
        return _classify_title_match(res, best, title, year, author)
    if best and best_sim >= TITLE_WEAK:
        res["status"] = "uncertain"
        res["suggestion"] = best
        res["problems"].append(f"closest match '{best.get('full_title') or best['title']}' (similarity {best_sim:.2f}); confirm manually")
        return res
    if failed:
        res["status"] = "uncertain"
        down = ", ".join(failed)
        res["problems"].append(f"no match found, but {down} could not be queried (rate limit or outage); re-run later")
        return res
    res["status"] = "not-found"
    res["problems"].append("no matching record in Crossref, OpenAlex or arXiv (check URL or local PDF if grey literature)")
    return res


def check_entry(e: dict) -> dict:
    title = e.get("title", "")
    doi = re.sub(r"^(https?://(dx\.)?doi\.org/|doi:)", "", e.get("doi", ""), flags=re.I).strip()
    year = re.sub(r"\D", "", e.get("year", ""))[:4]
    author = first_surname(e.get("author", "") or e.get("editor", ""))
    res = {
        "key": e.get("_key", doi),
        "type": e.get("_type", ""),
        "doi": doi,
        "url": e.get("url", ""),
        "title": title,
        "status": "",
        "problems": [],
        "notes": [],
        "suggestion": None,
        "record": None,
    }
    if doi:
        return _check_by_doi(res, e, title, doi, year, author)
    if not title:
        res["status"] = "unverifiable"
        res["problems"].append("no DOI and no title")
        return res
    best, failed = _find_best(title, year, author)
    return _classify_match(res, best, title, year, author, failed)


GOOD = ("verified", "found-add-doi")


def annotate_bib(text: str, report: list[dict]) -> str:
    for r in report:
        key = r.get("key")
        if not key:
            continue
        pat = re.compile(r"(?:^% UNVERIFIED[^\n]*\n)?^(@\w+\s*[{(]\s*" + re.escape(str(key)) + r"\s*,)", re.M)
        m = pat.search(text)
        if not m:
            continue
        marker = ""
        if r.get("status") not in GOOD:
            why = (r.get("problems") or ["no reason recorded"])[0].replace("\n", " ")
            marker = f"% UNVERIFIED ({r.get('status')}): {why}\n"
        text = text[:m.start()] + marker + m.group(1) + text[m.end():]
    return text


def _safe_check(e: dict) -> dict:
    try:
        return check_entry(e)
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
        return {"key": e.get("_key"), "status": "error", "problems": [f"lookup failed: {exc}"], "notes": [], "suggestion": None}


def main() -> int:
    import concurrent.futures

    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("bib", nargs="?")
    ap.add_argument("--doi", nargs="+", default=[])
    ap.add_argument("--keys", help="comma-separated subset of citation keys")
    ap.add_argument("--json", metavar="PATH", help="write the full report as JSON")
    ap.add_argument("--annotate", action="store_true",
                    help="rewrite the .bib in place, adding '%% UNVERIFIED' comments above entries needing attention")
    ap.add_argument("--delay", type=float, default=0.05, help="seconds between sequential API calls (default 0.05)")
    ap.add_argument("--workers", type=int, default=6, help="concurrent lookup workers (default 6)")
    ap.add_argument("--doi-only", action="store_true", help="verify only entries that carry a DOI (pair with audit_local_pdfs_and_sync.py for @online URLs)")
    args = ap.parse_args()
    if not args.bib and not args.doi:
        ap.error("give a .bib file or --doi")
    entries: list[dict] = [{"_key": d, "doi": d} for d in args.doi]
    if args.bib:
        try:
            with open(args.bib, encoding="utf-8") as fh:
                entries += parse_bib(fh.read())
        except (OSError, ValueError, IndexError) as exc:
            print(f"error: cannot read {args.bib}: {exc}", file=sys.stderr)
            return 2
    if args.keys:
        wanted = set(args.keys.split(","))
        entries = [e for e in entries if e["_key"] in wanted]
    if args.doi_only:
        entries = [e for e in entries if e.get("doi", "").strip()]
    if args.workers > 1 and len(entries) > 1:
        with concurrent.futures.ThreadPoolExecutor(max_workers=args.workers) as pool:
            report = list(pool.map(_safe_check, entries))
    else:
        report = []
        for e in entries:
            report.append(_safe_check(e))
            time.sleep(args.delay)
    for r in report:
        mark = {
            "verified": "OK  ", "found-add-doi": "DOI+", "mismatch": "FAIL",
            "doi-not-found": "FAIL", "not-found": "FAIL", "retracted": "RETR",
            "uncertain": "??  ", "unverifiable": "??  ", "error": "ERR ",
        }[r["status"]]
        print(f"{mark} {r['key']}: {r['status']}")
        for p in r["problems"]:
            print(f"       - {p}")
        for n in r.get("notes") or []:
            print(f"       * note: {n}")
        if r.get("suggestion") and r["status"] == "found-add-doi":
            print(f"       + add doi = {{{r['suggestion']['doi']}}}")
    if args.annotate and args.bib:
        with open(args.bib, encoding="utf-8", newline="") as fh:
            original = fh.read()
        annotated = annotate_bib(original, [r for r in report if r.get("key")])
        if annotated != original:
            with open(args.bib, "w", encoding="utf-8", newline="") as fh:
                fh.write(annotated)
            print(f"annotated {args.bib}")
    if args.json:
        with open(args.json, "w", encoding="utf-8") as fh:
            json.dump(report, fh, indent=2, ensure_ascii=False)
    bad = [r for r in report if r["status"] not in ("verified", "found-add-doi")]
    print(f"\n{len(report)} checked: {len(report) - len(bad)} verified, {len(bad)} need attention")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
