PYTHON ?= python3

.PHONY: check docx word-pdf pdf all clean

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

clean:
	rm -rf output/latex output/*.docx output/*.pdf
