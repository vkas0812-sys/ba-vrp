PYTHON ?= python3

.PHONY: check docx pdf all clean

check:
	$(PYTHON) scripts/build_thesis.py --check
	$(PYTHON) scripts/build_thesis_latex.py --check

docx:
	$(PYTHON) scripts/build_thesis.py --no-pdf

pdf:
	$(PYTHON) scripts/build_thesis_latex.py --pdf-only

all:
	$(PYTHON) scripts/build_thesis.py

clean:
	rm -rf output/latex output/*.docx output/*.pdf
