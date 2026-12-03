.PHONY: check docx pdf all clean

check:
	python3 scripts/build_thesis.py --check
	python3 scripts/build_thesis_latex.py --check

docx:
	python3 scripts/build_thesis.py --no-pdf

pdf:
	python3 scripts/build_thesis_latex.py --pdf-only

all:
	python3 scripts/build_thesis.py

clean:
	rm -rf output/latex output/*.docx output/*.pdf
