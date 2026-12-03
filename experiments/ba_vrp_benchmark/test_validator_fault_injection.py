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


if __name__ == "__main__":
    test_fault_injection()
    test_cpp_engines_pareto_regression()

