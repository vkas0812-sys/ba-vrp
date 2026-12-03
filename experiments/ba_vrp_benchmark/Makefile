CXX ?= g++
CXXFLAGS ?= -O3 -std=c++17 -Wall -Wextra -Werror
PYTHON ?= python3

BINS := bavrp_profile_bin join_only_bin libch4srprice.so

.PHONY: all build test exp2 exp4 clean

all: build

build: $(BINS)

bavrp_profile_bin: bavrp_profile_engine.cpp
	$(CXX) $(CXXFLAGS) $< -o $@

join_only_bin: join_only.cpp
	$(CXX) $(CXXFLAGS) $< -o $@

libch4srprice.so: ch4_sr_price.cpp
	$(CXX) $(CXXFLAGS) -shared -fPIC $< -o $@

test: build
	$(PYTHON) test_validator_fault_injection.py

exp2: build
	$(PYTHON) run_exp2_clean.py

exp4: build
	$(PYTHON) exp4_asymmetric_fleet_demo.py

clean:
	rm -f $(BINS)
	rm -rf __pycache__
