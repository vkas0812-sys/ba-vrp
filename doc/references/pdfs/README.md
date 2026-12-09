# Local Reference PDF Store (Gitignored for Publisher Copyright Compliance)

Full-text publisher PDFs (`*.pdf`) are intentionally **excluded from Git tracking** (via `.gitignore`) so that copyrighted journal articles (Elsevier, INFORMS, Springer, Taylor & Francis, etc.) are not redistributed in public version control.

- Every one of the **40 Q1/Q2 references** is indexed with its verified canonical **DOI / URL** in [`../references.bib`](../references.bib), [`../literature_matrix.csv`](../literature_matrix.csv), and [`../references.md`](../references.md).
- For personal local verification, place `<citekey>.pdf` files inside this directory and run:
  ```bash
  python3 scripts/audit_references/audit_local_pdfs_and_sync.py doc/references --strict
  ```
