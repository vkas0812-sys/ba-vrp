# References Directory — BA-VRP Thesis (SSOT Architecture)

This directory follows an academic **Single Source of Truth (SSOT)** architecture inspired by Zotero/Better BibTeX, `kks32/phd-thesis-template`, and *The Turing Way*. All human-readable Markdown views are deterministically generated from two canonical source files and verified automatically in GitHub Actions (`.github/workflows/audit-references.yml`).

---

## Directory Layout

| File / Folder | Role | Editing Policy |
|---|---|---|
| [`references.bib`](references.bib) | **SSOT #1 — Master BibTeX Database** (40 verified citations for LaTeX / Zotero / Pandoc) | **Edit directly** |
| [`literature_matrix.csv`](literature_matrix.csv) | **SSOT #2 — Structured Literature Metadata** (tier, stream, thesis chapters, model component, role, access status, linked reading notes) | **Edit directly** |
| [`references.md`](references.md) | **Auto-Generated APA 7th Bibliography** (`[1]`–`[40]`, zero manual drift) | Auto-generated (`build_ref_views.py`) |
| [`literature_matrix.md`](literature_matrix.md) | **Auto-Generated Master Literature Matrix** (Key Papers table, Model Component mapping, complete 40-paper index with PDF/Note/DOI links) | Auto-generated (`build_ref_views.py`) |
| [`pdfs/`](pdfs/README.md) | **Local Personal PDF Store (Gitignored)** — copyrighted publisher PDFs are kept locally only (`<citekey>.pdf`, verified by SHA-256 when present) and excluded from Git for copyright compliance | Keep locally only (gitignored) |
| [`notes/`](notes/) | **Reading Notes & Audit Logs** — [`wang2023routing_vi.md`](notes/wang2023routing_vi.md), [`(LRP notes moved to ba-lrp)`](notes/(LRP notes moved to ba-lrp)), [`citation_audit_report.md`](notes/citation_audit_report.md) | Edit / add `<citekey>.md` |
| [`archive/`](archive/) | **Frozen Legacy Office Drafts** — [`BiosecurityVRP_key_literature_review_VKAS.xlsx`](archive/BiosecurityVRP_key_literature_review_VKAS.xlsx), [`Tong_quan_Fuzzy_Neutrosophic_VRP_LRP_2022_2026.docx`](archive/Tong_quan_Fuzzy_Neutrosophic_VRP_LRP_2022_2026.docx) | Frozen historical snapshots |

---

## How to Add a New Paper (2-Step Workflow)

1. **Edit the two SSOT files:**
   - Append the new BibTeX entry to [`references.bib`](references.bib) with citekey `<author><year><word>`.
   - Append the matching row (same citekey and order) to [`literature_matrix.csv`](literature_matrix.csv).
   - *(Optional)* Drop the paper PDF into `pdfs/<citekey>.pdf` and/or a reading note into `notes/<citekey>.md`.
2. **Regenerate the Markdown views and run local checks:**
   ```bash
   python3 scripts/audit_references/build_ref_views.py doc/references
   python3 scripts/audit_references/audit_local_pdfs_and_sync.py doc/references --strict
   ```

When you open a Pull Request, **GitHub Actions (`Audit References`)** automatically checks:
- **Layer 0:** `references.md` and `literature_matrix.md` match `build_ref_views.py --check` with zero drift.
- **Layer 1:** Every DOI resolves cleanly on **Crossref → DataCite → OpenAlex** with zero Chimera DOIs and zero Retraction Watch hits.
- **Layer 2:** `literature_matrix.csv` matches `references.bib` 1-to-1, every local PDF lives in `pdfs/<citekey>.pdf` with unique SHA-256 and verified title/author on pages 1–3, and all `@online` URLs return live HTTP responses.
