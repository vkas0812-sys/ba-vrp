#!/usr/bin/env python3
"""Layer-3 Fault-Injection Test Suite for independent_validator.py (solution-validation-testing skill).
Verifies that every violation branch of validate_bavrp_solution fires on deliberately broken plans."""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import json
from independent_validator import validate_bavrp_solution

INST = json.loads((HERE / "data" / "ch4_cg_instance.json").read_text())
SC = INST["scenarios"]["laya"]


def test_fault_injection():
    # Base valid plan on laya at eps=50 (from s1_ch4_mip_mem_results.md: W4 = node 16 open)
    valid_routes = [
        [0, 1, 5, 0],
        [0, 11, 7, 0],
        [0, 10, 9, 3, 6, 12, 4, 8, 2, 16, 0],
    ]
    rep_ok = validate_bavrp_solution(
        valid_routes, {16}, 50.0, mode="memory", c_fac=500.0,
        S_vec=SC["S"], GS_vec=SC["GS"], sc=SC["sc"], dH=SC["dH"], max_washes_per_route=2
    )
    assert rep_ok.feasible, f"Valid plan failed: {rep_ok.violations}"

    # Fault 1: Drop farm 5 (missing coverage)
    r1 = validate_bavrp_solution([[0, 1, 0], valid_routes[1], valid_routes[2]], {16}, 50.0, mode="memory",
                                 S_vec=SC["S"], GS_vec=SC["GS"], sc=SC["sc"], dH=SC["dH"])
    assert not r1.feasible and any("Farm 5 visited 0 times" in v for v in r1.violations), r1

    # Fault 2: Overload piglet compartment (3 odd farms: 1, 5, 7 -> 45 > 40)
    r2 = validate_bavrp_solution([[0, 1, 5, 7, 0], [0, 11, 0], valid_routes[2]], {16}, 100.0, mode="memory",
                                 S_vec=SC["S"], GS_vec=SC["GS"], sc=SC["sc"], dH=SC["dH"])
    assert not r2.feasible and any("piglet load 45 > 40" in v for v in r2.violations), r2

    # Fault 3: Dirty truck enters depot without wash after high farm 3
    r3 = validate_bavrp_solution([[0, 1, 5, 0], [0, 11, 7, 0], [0, 10, 9, 3, 6, 12, 4, 8, 2, 0]], {16}, 100.0, mode="memory",
                                 S_vec=SC["S"], GS_vec=SC["GS"], sc=SC["sc"], dH=SC["dH"])
    assert not r3.feasible and any("enters depot dirty" in v for v in r3.violations), r3

    # Fault 4: Visit closed station W1 (13) when only W4 (16) is open
    r4 = validate_bavrp_solution([[0, 1, 5, 13, 0], [0, 11, 7, 0], valid_routes[2]], {16}, 50.0, mode="memory",
                                 S_vec=SC["S"], GS_vec=SC["GS"], sc=SC["sc"], dH=SC["dH"])
    assert not r4.feasible and any("closed station 13" in v for v in r4.violations), r4

    # Fault 5: Exceed 2 virtual copies of station W4 (16)
    r5 = validate_bavrp_solution([[0, 1, 5, 16, 0], [0, 11, 7, 16, 0], valid_routes[2]], {16}, 50.0, mode="memory",
                                 S_vec=SC["S"], GS_vec=SC["GS"], sc=SC["sc"], dH=SC["dH"])
    assert not r5.feasible and any("Station 16" in v or "station 16 visited 3 times" in v for v in r5.violations), r5

    # Fault 6: Violate eps=10 risk ceiling
    r6 = validate_bavrp_solution(valid_routes, {16}, 10.0, mode="memory",
                                 S_vec=SC["S"], GS_vec=SC["GS"], sc=SC["sc"], dH=SC["dH"])
    assert not r6.feasible and any("> eps 10.0" in v for v in r6.violations), r6

    print("ALL 6 FAULT-INJECTION BRANCHES PASSED (100% violation branch detection)!")


def test_cpp_engines_pareto_regression():
    """End-to-end regression test exercising all 3 native C++17 engines + independent validator in < 2 seconds."""
    import subprocess
    import ch4_nb_core as C
    import run_exp2_clean as E2

    # 1. Test bavrp_profile_bin on Static Risk (W3=15, W10=22 open): must recover all 10 exact Pareto points
    _, R_nb = C.risk_matrices(C.NB_FARM_PARAMS, C.NB_S_CLEAN, C.NB_DELTA_H)
    active_static = [15, 22]
    lines = ["0 800 40 10 4 1 1 58.0", f"2 {active_static[0]} {active_static[1]}", " ".join(map(str, INST["QF"]))]
    for r in INST["CST"]:
        lines.append(" ".join(map(str, r)))
    for r in INST["TT"]:
        lines.append(" ".join(map(str, r)))
    for r in R_nb:
        lines.append(" ".join(map(str, r)))
    proc = subprocess.run([str(HERE / "bavrp_profile_bin")], input="\n".join(lines) + "\n", text=True, capture_output=True, check=True)
    routes_dict, pareto_raw = {}, []
    for ln in proc.stdout.splitlines():
        pts = ln.split()
        if pts[0] == "PARETO":
            nr = int(pts[3])
            pareto_raw.append((int(pts[1]), float(pts[2]), [int(x) for x in pts[4:4 + nr]]))
        elif pts[0] == "ROUTE":
            plen = int(pts[6])
            routes_dict[int(pts[1])] = [int(x) for x in pts[7:7 + plen]]
    assert len(pareto_raw) == 14, f"Expected 14 static Pareto points, got {len(pareto_raw)}"
    for c, om, rids in pareto_raw:
        rep = validate_bavrp_solution([routes_dict[r] for r in rids], set(active_static), om, mode="static", static_R=R_nb)
        assert rep.feasible and rep.routing_cost == c and abs(rep.omega - om) < 1e-6, rep

    # 2. Test libch4srprice.so + join_only_bin on laya Contamination-Memory at target eps = 50.0 (< 0.5 s)
    active_mem = [13, 18, 20, 22]
    ok_lp, _, cols_s = E2.cg_fixed_stations(SC, active_mem, 50.0, seed_pool=None)
    assert ok_lp and len(cols_s) > 0
    pareto_sub, _ = E2.run_cpp_join(list(cols_s.values()), len(active_mem), nveh=10, eps_cap=50.0)
    assert len(pareto_sub) > 0 and pareto_sub[0]["cost"] == 473
    rep_mem = validate_bavrp_solution(
        pareto_sub[0]["routes"], set(active_mem), 50.0, mode="memory",
        S_vec=SC["S"], GS_vec=SC["GS"], sc=SC["sc"], dH=SC["dH"], max_washes_per_route=2
    )
    assert rep_mem.feasible and rep_mem.routing_cost == 473, rep_mem
    print("ALL 3 C++17 ENGINES PASSED REGRESSION (14/14 static Pareto pts + laya eps=50 CG+Join=473 verified)!")


def test_general_validator_and_differential_engines():
    """Verify validate_general_bavrp_solution (including heterogeneous fleet capacities)
    and 100% differential Pareto match between original and generalized C++17 engines on Ch4 n=12."""
    import subprocess
    import ch4_nb_core as C
    from independent_validator import RAW_COORDS, validate_general_bavrp_solution

    _, R_nb = C.risk_matrices(C.NB_FARM_PARAMS, C.NB_S_CLEAN, C.NB_DELTA_H)
    active_static = [15, 22]

    # Build Ch4 n=12 dict matching general validator schema
    ch4_general = {
        "n_farms": 12,
        "n_ws": 10,
        "hor": 800,
        "cap": 40,
        "nveh": 10,
        "ws_cap": 2,
        "lambda_decay": 0.005,
        "wash_cost": 30,
        "wash_time": 20,
        "service_time": 10,
        "coords": {str(k): list(v) for k, v in RAW_COORDS.items()},
        "demands": INST["QF"],
        "high_farms": [3, 6, 9, 12],
        "static_R": R_nb.tolist(),
    }

    # 1. Differential test: bavrp_profile_bin (original) vs bavrp_profile_gen_bin (generalized) on Ch4 n=12
    lines_orig = ["0 800 40 10 4 1 1 58.0", f"2 {active_static[0]} {active_static[1]}", " ".join(map(str, INST["QF"]))]
    lines_gen = ["12 10 0 800 40 10 4 2 1 1 58.0 0", f"2 {active_static[0]} {active_static[1]}", " ".join(map(str, INST["QF"]))]
    for mat in (INST["CST"], INST["TT"], R_nb):
        for r in mat:
            row_s = " ".join(map(str, r))
            lines_orig.append(row_s)
            lines_gen.append(row_s)

    p_orig = subprocess.run([str(HERE / "bavrp_profile_bin")], input="\n".join(lines_orig) + "\n", text=True, capture_output=True, check=True)
    p_gen = subprocess.run([str(HERE / "bavrp_profile_gen_bin")], input="\n".join(lines_gen) + "\n", text=True, capture_output=True, check=True)

    def parse_front(stdout: str):
        pts_out, rdict = [], {}
        for ln in stdout.splitlines():
            p = ln.split()
            if p[0] == "PARETO":
                nr = int(p[3])
                pts_out.append((int(p[1]), round(float(p[2]), 4), [int(x) for x in p[4:4 + nr]]))
            elif p[0] == "ROUTE":
                plen = int(p[6])
                rdict[int(p[1])] = [int(x) for x in p[7:7 + plen]]
        return pts_out, rdict

    front_o, _ = parse_front(p_orig.stdout)
    front_g, routes_g = parse_front(p_gen.stdout)
    assert [(c, om) for c, om, _ in front_o] == [(c, om) for c, om, _ in front_g], (front_o, front_g)
    for c, om, rids in front_g:
        rep = validate_general_bavrp_solution(ch4_general, [routes_g[r] for r in rids], set(active_static), om, mode="static")
        assert rep.feasible and rep.routing_cost == c and abs(rep.omega - om) < 1e-6, rep

    # 2. Heterogeneous fleet capacity check (Exp 4 asymmetric upgrade: (30, 30, 45) accepts 45-load route, (35, 35, 35) rejects it)
    het_routes = [[0, 1, 5, 7, 0], [0, 11, 3, 15, 0], [0, 2, 4, 6, 8, 9, 10, 12, 22, 0]]
    rep_asym_ok = validate_general_bavrp_solution(
        ch4_general, het_routes, {15, 22}, 100.0, mode="static", vehicle_capacities=[30, 30, 45]
    )
    assert rep_asym_ok.feasible, rep_asym_ok.violations
    rep_eq_fail = validate_general_bavrp_solution(
        ch4_general, het_routes, {15, 22}, 100.0, mode="static", vehicle_capacities=[35, 35, 35]
    )
    assert not rep_eq_fail.feasible and any("Heterogeneous fleet load mismatch" in v for v in rep_eq_fail.violations), rep_eq_fail

    print("DIFFERENTIAL ENGINE CHECK (14/14 EXACT MATCH) & HETEROGENEOUS VALIDATOR PASSED!")


def test_micro_bruteforce_oracle_and_bp():
    """Fast CI Layer-3 oracle regression (< 0.5 s): pure-Python brute-force enumeration
    vs C++17 profile engine (Static + Memory) on n=6."""
    from run_exact_verification import (
        brute_force_pareto_front,
        make_micro_instance,
        run_cpp_profile_general,
    )

    inst = make_micro_instance(6, 601)
    ws_all = [7, 8]
    for mode in ("static", "memory"):
        bf_f, _, _ = brute_force_pareto_front(inst, ws_all, mode=mode, scen="laya", wcap=2)
        cpp_f = run_cpp_profile_general(inst, ws_all, mode=mode, scen="laya", wcap=2)
        assert len(bf_f) == len(cpp_f), (mode, bf_f, cpp_f)
        for (c1, o1), (c2, o2) in zip(bf_f, cpp_f):
            assert c1 == c2 and abs(o1 - o2) < 1e-4, (mode, (c1, o1), (c2, o2))

    print("MICRO BRUTE-FORCE VRP ORACLE PASSED (n=6 Static & Memory Pareto Frontiers 100% Exact Match)!")


def test_delta_slack_and_splitmix_regression():
    """Verify SplitMix64Hash + exact fleet-slack (Delta = K*Q - sum d_i) pruning across
    Delta=0 (QOBLIB XSH-01), 0<Delta<Q, and Delta>=Q with zero-demand farms."""
    import math
    import subprocess

    bin_path = HERE / "bavrp_profile_gen_bin"

    # 1. Exact tight Delta=0 on repo-local QOBLIB XSH-n20-k4-01.vrp (opt=646, k=4)
    vrp_txt = (HERE / "data" / "xsh_n20_k4" / "XSH-n20-k4-01.vrp").read_text(encoding="utf-8")
    sec = ""
    coords, demands, cap = {}, [], 0
    for raw in vrp_txt.splitlines():
        line = raw.strip()
        if not line:
            continue
        if "NODE_COORD_SECTION" in line:
            sec = "c"; continue
        if "DEMAND_SECTION" in line:
            sec = "d"; continue
        if "DEPOT_SECTION" in line:
            sec = "dep"; continue
        if line in ("EOF", "-1"):
            sec = ""; continue
        if line.startswith("CAPACITY"):
            cap = int(line.split(":")[1].strip())
        elif sec == "c":
            p = line.split()
            coords[int(p[0]) - 1] = (float(p[1]), float(p[2]))
        elif sec == "d":
            p = line.split()
            demands.append(int(p[1]))

    nn = len(coords)
    nf = nn - 1
    qob_lines = [f"{nf} 0 0 100000 {cap} 4 0 1 0 1 100.0 10000000", "0", " ".join(map(str, demands))]
    for i in range(nn):
        row = []
        for j in range(nn):
            if i == j:
                row.append("0")
            else:
                d = math.hypot(coords[i][0] - coords[j][0], coords[i][1] - coords[j][1])
                row.append(str(int(math.floor(d + 0.5))))
        qob_lines.append(" ".join(row))
    qob_lines.extend([" ".join(["0"] * nn) for _ in range(2 * nn)])
    pq = subprocess.run([str(bin_path)], input="\n".join(qob_lines) + "\n", text=True, capture_output=True, check=True)
    stats_line = [ln for ln in pq.stdout.splitlines() if ln.startswith("STATS ")][0].split()
    pareto_q = [int(ln.split()[1]) for ln in pq.stdout.splitlines() if ln.startswith("PARETO ")]
    assert int(stats_line[7]) == 1 and min(pareto_q) == 646, (stats_line, pareto_q)

    # 2. Moderate 0<Delta<Q (n=6, K=3, Q=40, sum(d)=105 => Delta=15, L_min=25) & loose Delta>=Q w/ zero demands vs brute force
    from run_exact_verification import brute_force_pareto_front, make_micro_instance, run_cpp_profile_general

    inst_tight = make_micro_instance(6, 701)
    inst_tight["cap"] = 40
    inst_tight["nveh"] = 3
    inst_tight["demands"] = [0, 20, 15, 20, 15, 20, 15, 0, 0]  # sum=105 => Delta=15, L_min=25

    inst_zero = make_micro_instance(6, 702)
    inst_zero["cap"] = 40
    inst_zero["nveh"] = 4
    inst_zero["demands"] = [0, 0, 25, 0, 20, 15, 30, 0, 0]  # sum=90 => Delta=70 >= Q, 2 zero-demand farms

    for label, cand_inst in (("mod_delta15", inst_tight), ("zero_dem_loose", inst_zero)):
        for mode in ("static", "memory"):
            bf_f, _, _ = brute_force_pareto_front(cand_inst, [7, 8], mode=mode, scen="laya", wcap=2)
            cpp_f = run_cpp_profile_general(cand_inst, [7, 8], mode=mode, scen="laya", wcap=2)
            assert len(bf_f) == len(cpp_f), (label, mode, bf_f, cpp_f)
            for (c1, o1), (c2, o2) in zip(bf_f, cpp_f):
                assert c1 == c2 and abs(o1 - o2) < 1e-4, (label, mode, (c1, o1), (c2, o2))

    # 3a. Guard check: sparse-mode wcode 20-bit key-packing overflow (n_w_states = 4^11 = 4,194,304 > 2^20)
    nn_ov = 1 + 10 + 11
    ov_lines = [
        "10 11 0 500 40 4 2 3 0 1 100.0 100000",
        "11 " + " ".join(str(11 + i) for i in range(11)),
        " ".join(["0"] + ["10"] * 10 + ["0"] * 11),
    ]
    zero_row = " ".join(["0"] * nn_ov)
    ov_lines.extend([zero_row] * (3 * nn_ov))
    p_ov = subprocess.run([str(bin_path)], input="\n".join(ov_lines) + "\n", text=True, capture_output=True)
    assert p_ov.returncode == 2 and "exceeds 20-bit packed key limit" in p_ov.stderr, p_ov

    # 3b. Guard check: negative demand disables min_route_load safely without false pruning
    nn_neg = 5
    neg_dem = [0, -5, 20, 20, 20]  # sum=55, cap=40, K=2 -> unguarded min_route_load=15, negative QF disables it
    neg_cst = [[0 if i == j else 10 for j in range(nn_neg)] for i in range(nn_neg)]
    neg_lines = ["4 0 0 500 40 2 0 1 0 1 100.0 100000", "0", " ".join(map(str, neg_dem))]
    for r in neg_cst:
        neg_lines.append(" ".join(map(str, r)))
    for r in neg_cst:
        neg_lines.append(" ".join(map(str, r)))
    neg_lines.extend([" ".join(["0"] * nn_neg) for _ in range(nn_neg)])
    p_neg = subprocess.run([str(bin_path)], input="\n".join(neg_lines) + "\n", text=True, capture_output=True, check=True)
    neg_pareto = [int(ln.split()[1]) for ln in p_neg.stdout.splitlines() if ln.startswith("PARETO ")]
    assert neg_pareto and min(neg_pareto) == 60, neg_pareto

    print("DELTA SLACK + SPLITMIX64 HASH REGRESSION PASSED (QOBLIB-01=646, 0<Delta<Q, zero-demand & guard checks exact match)!")


if __name__ == "__main__":
    test_fault_injection()
    test_cpp_engines_pareto_regression()
    test_general_validator_and_differential_engines()
    test_micro_bruteforce_oracle_and_bp()
    test_delta_slack_and_splitmix_regression()



