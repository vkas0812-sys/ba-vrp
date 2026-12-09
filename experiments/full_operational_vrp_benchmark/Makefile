PYTHON ?= python3

.PHONY: generate test audit

generate:
	$(PYTHON) generate_benchmark.py

test:
	$(PYTHON) test_benchmark_suite.py

audit: generate test
