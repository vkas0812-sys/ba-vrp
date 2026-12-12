SHELL := /bin/bash

TARGETS := 01_CAIE_Elsevier_Sample 02_ESWA_Elsevier_Sample 03_JIPE_TaylorFrancis_Sample
PDFS := $(addsuffix .pdf,$(TARGETS))

.PHONY: all clean check

all: $(PDFS) check

%.pdf: %.tex refs.bib
	pdflatex -interaction=nonstopmode $*.tex >/dev/null
	bibtex $* >/dev/null
	pdflatex -interaction=nonstopmode $*.tex >/dev/null
	pdflatex -interaction=nonstopmode $*.tex >/dev/null
	pdflatex -interaction=nonstopmode $*.tex >/dev/null

check:
	@for t in $(TARGETS); do \
		echo "=== Log Check: $$t ==="; \
		if grep -E "(Citation .* undefined|Reference .* undefined|There were undefined|Fatal error|^! )" $$t.log; then \
			echo "ERROR: LaTeX/BibTeX issues in $$t.log"; exit 1; \
		else \
			echo "ZERO_ERR"; \
		fi; \
		pdfinfo $$t.pdf | grep -E "Pages:|File size:"; \
	done

clean:
	rm -f *.aux *.bbl *.blg *.log *.out *.abs *.spl *.toc *.lof *.lot
