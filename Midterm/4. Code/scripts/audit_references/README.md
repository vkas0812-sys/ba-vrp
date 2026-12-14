# Automated 3-Layer Reference & SSOT Audit (`scripts/audit_references/`)

Automated bibliographic build and verification tools backing `.github/workflows/audit-references.yml` for [`doc/references/`](../../doc/references/).

## Tools in This Directory

- **`build_ref_views.py`** — Deterministic view generator & drift checker. Compiles `doc/references/references.bib` + `doc/references/literature_matrix.csv` (SSOT) into APA 7th `doc/references/references.md` and `doc/references/literature_matrix.md`. Supports `--check` for CI enforcement.
- **`audit_local_pdfs_and_sync.py`** — Strict cross-file SSOT sync, `<citekey>.pdf` naming check, SHA-256 duplicate detector, PyMuPDF page 1–3 content verification, non-portable `file:///` link scanner, and `@online` URL reachability checker.
- **`verify_citations.py`** — Layer 1 authoritative metadata & retraction verification against **Crossref → DataCite → OpenAlex → Retraction Watch**.

## What Is Checked Automatically on Every PR Touching `doc/references/`

1. **Layer 0 — SSOT Generated Views (`build_ref_views.py --check`):**
   - Verifies that `references.md` and `literature_matrix.md` are byte-for-byte up to date with `references.bib` and `literature_matrix.csv`.
2. **Layer 2 — Strict Cross-File Sync, `<citekey>.pdf` Naming & SHA-256 Audit (`audit_local_pdfs_and_sync.py --strict`):**
   - Verifies exact 1-to-1 entry count, order, DOI, and publication year parity across `references.bib`, `references.md`, and `literature_matrix.csv`.
   - Verifies every `notes_file` reference exists and zero Markdown files under `doc/references/` contain non-portable `file:///` paths.
   - Enforces that all local PDFs reside exclusively in `doc/references/pdfs/<citekey>.pdf`, have unique SHA-256 hashes (0 duplicates), and pass PyMuPDF page 1–3 title (`>= 75%`) and first-author surname checks (33/33 unique PDFs).
   - Checks HTTP reachability of DOI-less `@online` / OA-PDF URLs (`404`/`410` dead links fail the build).
3. **Layer 1 — Authoritative DOI & Retraction Watch Audit (`verify_citations.py --doi-only`):**
   - Resolves every DOI in `references.bib` against **Crossref → DataCite → OpenAlex**.
   - Flags **Chimera DOIs** (real DOIs pointing to a different paper), title mismatches, first-author mismatches, and year discrepancies (`> 1` year).
   - Screens every work against **Crossref `updated-by` (Retraction Watch)** and **OpenAlex `is_retracted`**.

## Run Locally

```bash
pip install -r scripts/audit_references/requirements.txt

# 0. Rebuild Markdown views after editing references.bib or literature_matrix.csv
python3 scripts/audit_references/build_ref_views.py doc/references

# 1. Verify zero drift + cross-file sync + local PDF (<citekey>.pdf & SHA-256) + @online URLs
python3 scripts/audit_references/build_ref_views.py doc/references --check
python3 scripts/audit_references/audit_local_pdfs_and_sync.py doc/references --strict

# 2. Crossref / DataCite / OpenAlex / Retraction Watch check
CROSSREF_MAILTO=research@hcmiu.edu.vn \
  python3 scripts/audit_references/verify_citations.py doc/references/references.bib \
  --doi-only --workers 1 --delay 0.12
```
