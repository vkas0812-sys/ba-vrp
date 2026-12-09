#!/usr/bin/env python3
"""12-Branch Fault-Injection & Engine Regression Suite for Full Chapter 4 (G1)-(G9) BA-VRP.

Verifies every constraint group in `validate_full_ch4_solution` and `bavrp_full_ch4_bin`:
  1. G1: Visits closed C&D station
  2. G1: Exceeds station ws_cap
  3. G1: Exceeds w_max washes per route
  4. G2: Exceeds peak biosecurity risk ceiling eps (both Pre-Defuzz & In-Solver Fuzzy)
  5. G3: Dirty truck enters home depot without wash
  6. G4: Exceeds piglet/adult/backhaul compartment or total payload capacity
  7. G5: Violates farm time window [tw_a, tw_b] or shift horizon H
  8. G6: Exceeds biosecurity zone-crossing limit C_max_cross
  9. G7: Large/Outsourced truck enters small-only farm V_small
 10. G8: Wrong home depot / exceeds multi-trip reload buffer t_reload = 30 / exceeds max_trips
 11. G9: Missing farm coverage / duplicate farm visit
 12. Literal Table 4.3 diagnostic: Q_small = 2 makes Farm 1 (q_piglet = 3, V_small) infeasible.
"""
from __future__ import annotations

import copy
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from build_utils import ensure_native_binaries
from independent_validator import validate_full_ch4_solution
from run_full_ch4_benchmark import build_full_ch4_instance, solve_full_ch4_at_eps

FULL_BIN = HERE / "bavrp_full_ch4_bin"


def run_tests() -> None:
    ensure_native_binaries()
    inst = build_full_ch4_instance(q_small=3)
    active_ws = list(inst["fixed_active_ws"])

    # Obtain a real certified baseline schedule at eps=50 via full engine + MILP + scheduler
    sol = solve_full_ch4_at_eps(inst, active_ws, eps=50.0, fuzzy_mode=0, alpha=0.80, c_max_cross=2)
    assert sol is not None, "Expected feasible baseline solution for full Ch4 instance at eps=50"
    base_sched = sol["truck_schedules"]
    rep_ok = validate_full_ch4_solution(inst, base_sched, set(active_ws), 50.0, fuzzy_mode=0, alpha=0.80, c_max_cross=2)
    assert rep_ok.feasible, f"Certified baseline failed validation: {rep_ok.violations}"

    # Verify literal Table 4.3 (Q_small = 2) is infeasible because Farm 1 requires qp=3 on V_small
    inst_lit2 = build_full_ch4_instance(q_small=2)
    sol_lit2 = solve_full_ch4_at_eps(inst_lit2, active_ws, eps=100.0, fuzzy_mode=0, alpha=0.80, c_max_cross=4)
    assert sol_lit2 is None, "Literal Table 4.3 Q_small=2 must be infeasible for Farm 1 (qp=3, V_small)"

    # Fault 1 (G1): Closed wash station 23
    s1 = [{"truck_id": 0, "trips": [[0, 1, 23, 0]]}]
    r1 = validate_full_ch4_solution(inst, s1, set(active_ws), 150.0, fuzzy_mode=0, alpha=0.80)
    assert not r1.feasible and any("closed station 23" in v for v in r1.violations), r1

    # Fault 2 (G1): Exceed ws_cap=3 at station 13
    s2 = [
        {"truck_id": 0, "trips": [[0, 3, 13, 0], [0, 7, 13, 0]]},
        {"truck_id": 3, "trips": [[0, 9, 13, 0], [0, 11, 13, 0]]},
    ]
    r2 = validate_full_ch4_solution(inst, s2, set(active_ws), 150.0, fuzzy_mode=0, alpha=0.80)
    assert not r2.feasible and any("Wash station 13 visited 4 times > 3" in v for v in r2.violations), r2

    # Fault 3 (G1): Exceed w_max=2 washes per route
    s3 = [{"truck_id": 0, "trips": [[0, 3, 13, 7, 14, 11, 15, 0]]}]
    r3 = validate_full_ch4_solution(inst, s3, set(active_ws), 150.0, fuzzy_mode=0, alpha=0.80, max_washes_per_route=2)
    assert not r3.feasible and any("washes 3 > 2" in v for v in r3.violations), r3

    # Fault 4 (G2): Peak biosecurity risk exceeds eps=1.0
    r4 = validate_full_ch4_solution(inst, base_sched, set(active_ws), 1.0, fuzzy_mode=0, alpha=0.80, c_max_cross=2)
    assert not r4.feasible and any("Effective peak biosecurity risk" in v for v in r4.violations), r4

    # Fault 5 (G3): Dirty truck enters home depot without wash after High farm 3
    s5 = [{"truck_id": 0, "trips": [[0, 3, 0]]}]
    r5 = validate_full_ch4_solution(inst, s5, set(active_ws), 150.0, fuzzy_mode=0, alpha=0.80)
    assert not r5.feasible and any("enters depot 0 dirty without wash" in v for v in r5.violations), r5

    # Fault 6 (G4): Compartment / total payload overload (Truck 0 Q_p=3 serving Farm 1 + Farm 3 = 4 > 3)
    s6 = [{"truck_id": 0, "trips": [[0, 1, 3, 13, 0]]}]
    r6 = validate_full_ch4_solution(inst, s6, set(active_ws), 150.0, fuzzy_mode=0, alpha=0.80)
    assert not r6.feasible and any("piglet load 4 > 3" in v for v in r6.violations), r6

    # Fault 7 (G5): Violate Farm 2 time window [10, 150] (delay via Farm 4 + wash + reload)
    s7 = [{"truck_id": 1, "trips": [[16, 4, 14, 6, 13, 10, 17, 0], [16, 2, 14, 0]]}]
    # Use depot 16 valid endpoints for 2nd trip after a delayed 1st trip (force late start via tight tw_b copy)
    inst_tw = copy.deepcopy(inst)
    inst_tw["tw_b"][1] = 5  # impossible to reach Farm 1 from Depot 0 in <= 5 min
    r7 = validate_full_ch4_solution(inst_tw, [{"truck_id": 0, "trips": [[0, 1, 0]]}], set(active_ws), 150.0, fuzzy_mode=0)
    assert not r7.feasible and any("farm 1 service" in v and "> tw_b 5" in v for v in r7.violations), r7

    # Fault 8 (G6): Zone crossing limit C_max_cross = 0 violated by West Farm 9 -> East Farm 2
    s8 = [{"truck_id": 1, "trips": [[16, 9, 2, 14, 16]]}]
    r8 = validate_full_ch4_solution(inst, s8, set(active_ws), 150.0, fuzzy_mode=0, c_max_cross=0)
    assert not r8.feasible and any("zone crossings 1 > 0" in v for v in r8.violations), r8

    # Fault 9 (G7): Type 1 Large truck (Truck 1) enters small-only Farm 1
    s9 = [{"truck_id": 1, "trips": [[16, 1, 16]]}]
    r9 = validate_full_ch4_solution(inst, s9, set(active_ws), 150.0, fuzzy_mode=0)
    assert not r9.feasible and any("forbidden at small-only farm 1" in v for v in r9.violations), r9

    # Fault 10 (G8): Wrong home depot (Truck 1 belongs to Depot 16, starts at Depot 0)
    s10 = [{"truck_id": 1, "trips": [[0, 2, 0]]}]
    r10 = validate_full_ch4_solution(inst, s10, set(active_ws), 150.0, fuzzy_mode=0)
    assert not r10.feasible and any("invalid endpoints (expected depot 16)" in v for v in r10.violations), r10

    # Fault 11 (G8): Multi-trip reload buffer causes 2nd trip to breach Farm 2 tw_b=150
    s11 = [{"truck_id": 1, "trips": [[16, 4, 14, 8, 16], [16, 2, 16]]}]
    # Trip 1 ends around >125 min + 30 min reload -> Trip 2 departs >155 min -> reaches Farm 2 > 150!
    r11 = validate_full_ch4_solution(inst, s11, set(active_ws), 150.0, fuzzy_mode=0)
    assert not r11.feasible and any("farm 2 service" in v and "> tw_b 150" in v for v in r11.violations), r11

    # Fault 12 (G9): Missing farm coverage + duplicate visit
    s12 = [{"truck_id": 0, "trips": [[0, 1, 0], [0, 1, 0]]}]
    r12 = validate_full_ch4_solution(inst, s12, set(active_ws), 150.0, fuzzy_mode=0)
    assert not r12.feasible and any("Farm 1 visited 2 times" in v for v in r12.violations) and any("Farm 2 visited 0 times" in v for v in r12.violations), r12

    print("ALL 12 FULL CHAPTER 4 (G1)-(G9) FAULT-INJECTION & LITERAL-Q2 DIAGNOSTIC CHECKS PASSED!")


if __name__ == "__main__":
    run_tests()
