CXX ?= g++
CXXFLAGS ?= -O3 -std=c++17 -Wall -Wextra -Werror
PYTHON ?= python3
WORKERS_FLAG := $(if $(WORKERS),--workers $(WORKERS),)

BINS := bavrp_profile_bin join_only_bin libch4srprice.so bavrp_profile_gen_bin join_only_gen_bin libbavrpsrprice_gen.so

.PHONY: all build test exp2 exp4 scaling-gen scaling exact-verify clean

all: build

build: $(BINS)

bavrp_profile_bin: bavrp_profile_engine.cpp
	$(CXX) $(CXXFLAGS) $< -o $@

join_only_bin: join_only.cpp
	$(CXX) $(CXXFLAGS) $< -o $@

libch4srprice.so: ch4_sr_price.cpp
	$(CXX) $(CXXFLAGS) -shared -fPIC $< -o $@

bavrp_profile_gen_bin: bavrp_profile_gen.cpp
	$(CXX) $(CXXFLAGS) $< -o $@

join_only_gen_bin: join_only_gen.cpp
	$(CXX) $(CXXFLAGS) $< -o $@

libbavrpsrprice_gen.so: bavrp_sr_price_gen.cpp
	$(CXX) $(CXXFLAGS) -shared -fPIC $< -o $@

test: build
	$(PYTHON) test_validator_fault_injection.py

exp2: build
	$(PYTHON) run_exp2_clean.py $(WORKERS_FLAG)

exp4: build
	$(PYTHON) exp4_asymmetric_fleet_demo.py $(WORKERS_FLAG)

scaling-gen:
	$(PYTHON) generate_scaling_instances.py

scaling: build scaling-gen
	$(PYTHON) run_scaling_benchmark.py --tracks static memory $(WORKERS_FLAG)
	$(PYTHON) summarize_scaling_stats.py

exact-verify: build scaling-gen
	$(PYTHON) run_exact_verification.py --layers oracle arc sp $(WORKERS_FLAG)

clean:
	rm -f $(BINS)
	rm -rf __pycache__
