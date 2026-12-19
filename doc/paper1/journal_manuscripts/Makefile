SHELL := /bin/bash
export PATH := /Library/TeX/texbin:$(PATH)

TARGETS := 01_CAIE_Elsevier_Sample 02_ESWA_Elsevier_Sample 03_JIPE_TaylorFrancis_Sample
PDFS := $(addsuffix .pdf,$(TARGETS))
SUB_PDFS := $(addprefix submission/,$(addsuffix _BlindSubmission.pdf,$(TARGETS))) $(addprefix submission/,$(addsuffix _TitlePage.pdf,$(TARGETS)))
SKILL_SCRIPTS := ../../../.agents/skills/journal-paper-author-audit/scripts

.PHONY: all check submission verify-all clean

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
		if grep -E "(Citation .* undefined|Reference .* undefined|There were undefined|Fatal error|^! [A-Za-z])" $$t.log; then \
			echo "ERROR: LaTeX/BibTeX issues in $$t.log"; exit 1; \
		else \
			echo "ZERO_ERR"; \
		fi; \
		pdfinfo $$t.pdf | grep -E "Pages:|File size:"; \
	done

submission:
	python3 build_blind_submission.py
	@cd submission && for t in $(TARGETS); do \
		echo "=== Building Blind Submission: $${t}_BlindSubmission ==="; \
		BIBINPUTS=..: BSTINPUTS=..: pdflatex -interaction=nonstopmode $${t}_BlindSubmission.tex >/dev/null || exit 1; \
		BIBINPUTS=..: BSTINPUTS=..: bibtex $${t}_BlindSubmission >/dev/null || exit 1; \
		BIBINPUTS=..: BSTINPUTS=..: pdflatex -interaction=nonstopmode $${t}_BlindSubmission.tex >/dev/null || exit 1; \
		BIBINPUTS=..: BSTINPUTS=..: pdflatex -interaction=nonstopmode $${t}_BlindSubmission.tex >/dev/null || exit 1; \
		if grep -E "(Citation .* undefined|Reference .* undefined|There were undefined|Fatal error|^! [A-Za-z])" $${t}_BlindSubmission.log; then \
			echo "ERROR: LaTeX/BibTeX issues in $${t}_BlindSubmission.log"; exit 1; \
		else \
			echo "ZERO_ERR ($${t}_BlindSubmission)"; \
		fi; \
		pdfinfo $${t}_BlindSubmission.pdf | grep -E "Pages:|File size:"; \
		echo "=== Building Title Page: $${t}_TitlePage ==="; \
		pdflatex -interaction=nonstopmode $${t}_TitlePage.tex >/dev/null || exit 1; \
		pdflatex -interaction=nonstopmode $${t}_TitlePage.tex >/dev/null || exit 1; \
	done

verify-all:
	python3 $(SKILL_SCRIPTS)/verify_manuscript.py --tex 01_CAIE_Elsevier_Sample.tex --journal caie --mode camera_ready --strict
	python3 $(SKILL_SCRIPTS)/audit_manuscript.py --tex 01_CAIE_Elsevier_Sample.tex --journal caie --mode camera_ready
	python3 $(SKILL_SCRIPTS)/verify_manuscript.py --tex 02_ESWA_Elsevier_Sample.tex --journal eswa --mode camera_ready --strict
	python3 $(SKILL_SCRIPTS)/audit_manuscript.py --tex 02_ESWA_Elsevier_Sample.tex --journal eswa --mode camera_ready
	python3 $(SKILL_SCRIPTS)/verify_manuscript.py --tex 03_JIPE_TaylorFrancis_Sample.tex --journal jipe --mode camera_ready --strict
	python3 $(SKILL_SCRIPTS)/audit_manuscript.py --tex 03_JIPE_TaylorFrancis_Sample.tex --journal jipe --mode camera_ready
	python3 $(SKILL_SCRIPTS)/verify_manuscript.py --tex submission/01_CAIE_Elsevier_Sample_BlindSubmission.tex --journal caie --bib refs.bib --mode submission --strict
	python3 $(SKILL_SCRIPTS)/audit_manuscript.py --tex submission/01_CAIE_Elsevier_Sample_BlindSubmission.tex --journal caie --bib refs.bib --mode submission
	python3 $(SKILL_SCRIPTS)/verify_manuscript.py --tex submission/02_ESWA_Elsevier_Sample_BlindSubmission.tex --journal eswa --bib refs.bib --mode submission --strict
	python3 $(SKILL_SCRIPTS)/audit_manuscript.py --tex submission/02_ESWA_Elsevier_Sample_BlindSubmission.tex --journal eswa --bib refs.bib --mode submission
	python3 $(SKILL_SCRIPTS)/verify_manuscript.py --tex submission/03_JIPE_TaylorFrancis_Sample_BlindSubmission.tex --journal jipe --bib refs.bib --mode submission --strict
	python3 $(SKILL_SCRIPTS)/audit_manuscript.py --tex submission/03_JIPE_TaylorFrancis_Sample_BlindSubmission.tex --journal jipe --bib refs.bib --mode submission

clean:
	rm -f *.aux *.bbl *.blg *.log *.out *.abs *.spl *.toc *.lof *.lot
	rm -f submission/*.aux submission/*.bbl submission/*.blg submission/*.log submission/*.out submission/*.abs submission/*.spl submission/*.toc submission/*.lof submission/*.lot
