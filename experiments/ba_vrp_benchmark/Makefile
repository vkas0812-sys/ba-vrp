CXX ?= g++
CXXFLAGS ?= -O3 -std=c++17 -Wall -Wextra -Werror
PYTHON ?= python3
WORKERS_FLAG := $(if $(WORKERS),--workers $(WORKERS),)

BINS := bavrp_profile_bin join_only_bin libch4srprice.so bavrp_profile_gen_bin join_only_gen_bin libbavrpsrprice_gen.so libbavrpbeam.so bavrp_fuzzy_engine_bin bavrp_full_ch4_bin bavrp_alns_bin bavrp_ng_beam_bin

.PHONY: all build test exp2 exp4 scaling-gen scaling exact-verify large-n55 sensitivity fuzzy-bench full-ch4 test-full-ch4 stateful-sa-mc mc-deep large-research clean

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

libbavrpbeam.so: bavrp_vrp_beam_price.cpp
	$(CXX) $(CXXFLAGS) -shared -fPIC $< -o $@

bavrp_fuzzy_engine_bin: bavrp_fuzzy_engine.cpp
	$(CXX) $(CXXFLAGS) $< -o $@

bavrp_full_ch4_bin: bavrp_full_ch4_engine.cpp
	$(CXX) $(CXXFLAGS) $< -o $@

bavrp_alns_bin: bavrp_alns_engine.cpp
	$(CXX) $(CXXFLAGS) $< -o $@

bavrp_ng_beam_bin: bavrp_ng_beam_engine.cpp
	$(CXX) $(CXXFLAGS) $< -o $@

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

large-n55: build scaling-gen
	$(PYTHON) generate_vrp_large_n55_instances.py
	$(PYTHON) run_vrp_large_n55_benchmark.py $(WORKERS_FLAG)

sensitivity: build scaling-gen
	$(PYTHON) run_vrp_sensitivity_suite.py $(WORKERS_FLAG)

test-full-ch4: build
	$(PYTHON) test_full_ch4_g1_g9.py

fuzzy-bench: build scaling-gen
	$(PYTHON) run_fuzzy_pre_vs_post_benchmark.py $(WORKERS_FLAG)

full-ch4: build
	$(PYTHON) run_full_ch4_benchmark.py $(WORKERS_FLAG)

stateful-sa-mc: build scaling-gen
	$(PYTHON) run_stateful_sensitivity_montecarlo.py $(WORKERS_FLAG)

mc-deep: build scaling-gen
	$(PYTHON) run_montecarlo_deep_stress.py $(WORKERS_FLAG)

large-research: build
	$(PYTHON) generate_large_full_ch4_instances.py
	$(PYTHON) run_large_scale_research_suite.py $(WORKERS_FLAG)

clean:
	rm -f $(BINS)
	rm -rf __pycache__
