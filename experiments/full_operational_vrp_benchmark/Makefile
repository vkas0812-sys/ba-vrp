PYTHON ?= python3
CXX ?= g++
CXXFLAGS ?= -O3 -std=c++17 -Wall -Wextra -Werror -shared -fPIC

.PHONY: generate test audit build-fast generate-large test-large audit-large

generate:
	$(PYTHON) generate_benchmark.py

test:
	$(PYTHON) test_benchmark_suite.py

audit: generate test

build-fast: libvrp9c_fast.so

libvrp9c_fast.so: vrp9c_fast_core.cpp
	$(CXX) $(CXXFLAGS) $< -o $@

generate-large:
	$(PYTHON) generate_largescale_benchmark.py

test-large: build-fast
	$(PYTHON) test_largescale_suite.py

audit-large: generate-large test-large
