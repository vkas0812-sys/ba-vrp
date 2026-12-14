PYTHON ?= python3

.PHONY: check docx word-pdf pdf all docx-audit midterm-package clean

check:
	$(PYTHON) scripts/build_thesis.py --check
	$(PYTHON) scripts/build_thesis_latex.py --check

docx:
	$(PYTHON) scripts/build_thesis.py --no-pdf

word-pdf:
	$(PYTHON) scripts/build_thesis.py --no-pdf --require-word-pdf

pdf:
	$(PYTHON) scripts/build_thesis_latex.py --pdf-only

all:
	$(PYTHON) scripts/build_thesis.py

docx-audit:
	$(PYTHON) ../../scripts/audit_docx.py --docx output/BA_VRP_Master_Thesis.docx --repo-root ../.. --fail-on-true-leaks

midterm-package:
	$(PYTHON) ../../scripts/package_midterm_zip.py --repo-root ../.. --out-dir ../..

clean:
	rm -rf output/latex output/*.docx output/*.pdf
