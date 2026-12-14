#!/usr/bin/env python3
"""Comprehensive Deterministic Test Suite for Pure Fixed-Station BA-VRP Benchmark (`M = 56`).

Tests:
  1. Fuzzy-In / Defuzzify-Last mathematical guarantees (Theorems 9, 10, 11, 12, 14, 19 + TFN closure).
  2. Corner identity (`alpha in {0.0, 1.0}`) and intermediate non-linear spread between Early and Late defuzz.
  3. Fault-injection unit tests for ALL 9 constraint groups (G1-G9) + Pure VRP LRP-exclusion guards.
  4. Bi-Objective Pareto extraction & exact 2D Hypervolume calculations.
  5. Full 56-instance integrity check (SHA-256 checksums, disjoint splits, zero LRP leakage, 56/56 witnesses).
"""
from __future__ import annotations

import copy
import hashlib
import json
from pathlib import Path
import sys
import unittest

HERE = Path(__file__).resolve().parent
DATA_DIR = HERE / "data"
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from fuzzy_late_engine import (  # noqa: E402
    SVNS,
    TFN,
    aggregate_svns,
    build_early_crisp_risk_profile,
    build_fuzzy_risk_profile,
    defuzzify_tfn,
    fuzzy_decay,
    fuzzy_farm_accumulate,
    fuzzy_farm_exposure,
    fuzzy_gis_uplift,
    fuzzy_wash_attenuate,
    lower_alpha_cut,
    make_svns_fuzzy_spec,
    svns_to_tfn,
    upper_alpha_cut,
)
from validator import (  # noqa: E402
    compare_early_vs_late_defuzz,
    compute_hypervolume_2d,
    evaluate_pareto_archive,
    extract_pareto_front,
    is_strictly_dominated,
    validate_pure_vrp_solution,
)


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _make_tiny_pure_vrp_instance() -> dict:
    """Minimal 2-depot, 2-farm, 2-station Pure VRP fixture for surgical fault injection."""
    return {
        "schema_version": "2.0.0-pure-vrp",
        "problem_type": "FIXED_STATION_PURE_BA_VRP",
        "instance_id": "tiny_fault_fixture",
        "cohort": "fixture",
        "split": "fixture",
        "depots": [0, 1],
        "farms": [2, 3],
        "wash_stations": [4, 5],
        "active_stations": [4],
        "y_bar": {"4": 1, "5": 0},
        "coords": {
            "0": [10, 10],
            "1": [90, 90],
            "2": [25, 10],  # zone 0 (high, small-only)
            "3": [40, 10],  # zone 0 (low, any truck)
            "4": [20, 20],  # zone 0 (active station)
            "5": [35, 35],  # zone 0 (INACTIVE station, y_bar=0)
        },
        "zones": {"0": 0, "1": 3, "2": 0, "3": 0, "4": 0, "5": 0},
        "high_density_zones": [1],
        "farm_risk_classes": {"2": "high", "3": "low"},
        "demands_piglet": {"2": 10, "3": 10},
        "demands_adult": {"2": 5, "3": 5},
        "demands_backhaul": {"2": 4, "3": 4},
        "allowed_vehicle_types": {"2": [0], "3": [0, 1, 2]},
        "time_windows": {
            "0": [0, 800],
            "1": [0, 800],
            "2": [0, 400],
            "3": [0, 400],
            "4": [0, 800],
            "5": [0, 800],
        },
        "vehicles": [
            {
                "id": 0,
                "type": 0,
                "label": "small_2t_owned",
                "home_depot": 0,
                "cap_piglet": 20,
                "cap_adult": 15,
                "cap_backhaul": 10,
                "cap_total": 30,
                "fixed_cost_per_trip": 0.0,
            },
            {
                "id": 1,
                "type": 1,
                "label": "medium_4t_owned",
                "home_depot": 0,
                "cap_piglet": 40,
                "cap_adult": 30,
                "cap_backhaul": 15,
                "cap_total": 60,
                "fixed_cost_per_trip": 0.0,
            },
            {
                "id": 2,
                "type": 2,
                "label": "heavy_6t_outsourced",
                "home_depot": 0,
                "cap_piglet": 60,
                "cap_adult": 45,
                "cap_backhaul": 20,
                "cap_total": 90,
                "fixed_cost_per_trip": 2000.0,
            },
        ],
        "horizon": 800,
        "reload_time": 30,
        "wash_fee": 30,
        "wash_time": 20,
        "service_time": 10,
        "lambda_decay": 0.005,
        "ws_cap": 2,
        "max_washes_per_trip": 2,
        "max_crossings": 2,
        "max_trips_per_vehicle": 2,
        "enable_gis_risk_uplift": True,
        "gis_uplift_coeff": 0.35,
        "block_dirty_to_clean_farm": False,
        "return_to_home_depot": True,
        "fuzzy_stage1": make_svns_fuzzy_spec("high_conflict_svns", alpha_default=0.80),
    }


class TestFuzzyLatePipeline(unittest.TestCase):
    def test_svns_max_indeterminacy_and_duality(self) -> None:
        e1 = SVNS(0.74, 0.20, 0.26)
        e2 = SVNS(0.60, 0.25, 0.40)
        agg = aggregate_svns([e1, e2])
        self.assertGreaterEqual(agg.I, max(e1.I, e2.I))
        self.assertLessEqual(agg.T + agg.I + agg.F, 3.0)
        self.assertEqual(aggregate_svns([e1, e1]), e1)

        eta = TFN(0.65, 0.75, 0.85)
        delta = eta.complement()
        for alpha in (0.0, 0.5, 0.8, 1.0):
            lhs = 1.0 - lower_alpha_cut(eta, alpha)
            rhs = upper_alpha_cut(delta, alpha)
            self.assertAlmostEqual(lhs, rhs, places=12)
            if alpha < 1.0:
                self.assertGreater(rhs, 1.0 - eta.M)

    def test_antitonicity_and_all_defuzzifiers(self) -> None:
        tfn = TFN(12.0, 20.0, 32.0, unit_bounded=False)
        self.assertGreaterEqual(
            defuzzify_tfn(tfn, "right_alpha_cut", alpha=0.50),
            defuzzify_tfn(tfn, "right_alpha_cut", alpha=0.80),
        )
        gmir = defuzzify_tfn(tfn, "gmir")
        cent = defuzzify_tfn(tfn, "centroid")
        rcut = defuzzify_tfn(tfn, "right_alpha_cut", alpha=0.80)
        tcut = defuzzify_tfn(tfn, "three_cut", d_left=5.0, d_right=4.0)
        self.assertTrue(tfn.L <= cent <= tfn.R)
        self.assertTrue(tfn.L <= gmir <= tfn.R)
        self.assertAlmostEqual(gmir, (12.0 + 80.0 + 32.0) / 6.0, places=9)
        self.assertAlmostEqual(rcut, 32.0 - 0.8 * 12.0, places=9)
        self.assertAlmostEqual(tcut, 28.0, places=9)

    def test_tfn_propagation_closure_and_wash_order(self) -> None:
        spec = make_svns_fuzzy_spec("high_conflict_svns")
        prof = build_fuzzy_risk_profile(spec, {2: "high", 3: "low"}, [4])
        rho = prof["sc_tfn"]
        rho = fuzzy_decay(rho, 15.0, 0.005)
        rho = fuzzy_gis_uplift(rho, prof["g_tfn"][2], coeff=0.35)
        exp_tfn = fuzzy_farm_exposure(rho, prof["g_tfn"][2], prof["Sus_tfn"][2])
        self.assertTrue(0.0 <= exp_tfn.L <= exp_tfn.M <= exp_tfn.R)

        # Theorem 14 across every TFN component: wash-after strictly beats wash-before
        rho0 = TFN(0.10, 0.15, 0.22)
        s = TFN(0.60, 0.70, 0.90)
        delta = TFN(0.15, 0.25, 0.35)
        wash_after = fuzzy_wash_attenuate(fuzzy_farm_accumulate(rho0, s), delta)
        wash_before = fuzzy_farm_accumulate(fuzzy_wash_attenuate(rho0, delta), s)
        self.assertLess(wash_after.L, wash_before.L)
        self.assertLess(wash_after.M, wash_before.M)
        self.assertLess(wash_after.R, wash_before.R)

    def test_early_vs_late_corners_and_theorem11_gap(self) -> None:
        inst = _make_tiny_pure_vrp_instance()
        sol = {"vehicle_trips": {"0": [{"route": [0, 2, 4, 3, 0], "departure_time": 0.0}]}}

        # Exact equivalence at alpha = 0.0 (worst-case R corner) and alpha = 1.0 (modal M corner)
        for alpha in (0.0, 1.0):
            comp = compare_early_vs_late_defuzz(inst, sol, alpha=alpha, defuzz_method="right_alpha_cut")
            self.assertAlmostEqual(comp["omega_late"], comp["omega_early"], places=9)

        # On direct depot -> farm 2 -> wash 4 -> depot (where product g * Sus dominates), Late > Early at alpha=0.80
        inst_direct = _make_tiny_pure_vrp_instance()
        inst_direct["farms"] = [2]
        inst_direct["farm_risk_classes"] = {"2": "high"}
        sol_direct = {"vehicle_trips": {"0": [{"route": [0, 2, 4, 0], "departure_time": 0.0}]}}
        comp_mid = compare_early_vs_late_defuzz(inst_direct, sol_direct, alpha=0.80, defuzz_method="right_alpha_cut")
        self.assertGreater(comp_mid["omega_late"], comp_mid["omega_early"])


class TestPureVrpNineConstraintFaultInjection(unittest.TestCase):
    def setUp(self) -> None:
        self.inst = _make_tiny_pure_vrp_instance()
        self.valid_sol = {
            "vehicle_trips": {
                "0": [
                    {"route": [0, 2, 4, 0], "departure_time": 0.0},
                    {"route": [0, 3, 0], "departure_time": 120.0},
                ]
            }
        }

    def test_valid_baseline_passes(self) -> None:
        rep = validate_pure_vrp_solution(self.inst, self.valid_sol, eps=50.0, alpha=0.80)
        self.assertTrue(rep.feasible, rep.violations)
        self.assertEqual(rep.wash_cost, 30.0)
        self.assertEqual(rep.fleet_fixed_cost, 0.0)

    def test_g1_lrp_scope_guards_and_inactive_station(self) -> None:
        # Solution illegally tries to specify open_stations
        bad_sol = copy.deepcopy(self.valid_sol)
        bad_sol["open_stations"] = [4]
        rep = validate_pure_vrp_solution(self.inst, bad_sol, eps=50.0)
        self.assertFalse(rep.feasible)
        self.assertGreater(rep.violation_counts_by_group["G1_fixed_station_access"], 0)

        # Instance illegally carries station_fixed_costs
        bad_inst = copy.deepcopy(self.inst)
        bad_inst["station_fixed_costs"] = {"4": 500.0, "5": 500.0}
        rep2 = validate_pure_vrp_solution(bad_inst, self.valid_sol, eps=50.0)
        self.assertFalse(rep2.feasible)
        self.assertGreater(rep2.violation_counts_by_group["G1_fixed_station_access"], 0)

        # Visiting inactive exogenous station 5 (y_bar[5] = 0)
        bad_ws = {"vehicle_trips": {"0": [{"route": [0, 2, 5, 3, 0], "departure_time": 0.0}]}}
        rep3 = validate_pure_vrp_solution(self.inst, bad_ws, eps=50.0)
        self.assertFalse(rep3.feasible)
        self.assertGreater(rep3.violation_counts_by_group["G1_fixed_station_access"], 0)

        # Exceeding ws_cap=1 across fleet
        tight_cap_inst = copy.deepcopy(self.inst)
        tight_cap_inst["ws_cap"] = 1
        double_wash = {
            "vehicle_trips": {
                "0": [
                    {"route": [0, 2, 4, 0], "departure_time": 0.0},
                    {"route": [0, 3, 4, 0], "departure_time": 120.0},
                ]
            }
        }
        rep4 = validate_pure_vrp_solution(tight_cap_inst, double_wash, eps=100.0)
        self.assertFalse(rep4.feasible)
        self.assertGreater(rep4.violation_counts_by_group["G1_fixed_station_access"], 0)

    def test_g2_and_g3_biosecurity_faults(self) -> None:
        # G2 tight epsilon ceiling exceeded
        rep_eps = validate_pure_vrp_solution(self.inst, self.valid_sol, eps=5.0)
        self.assertFalse(rep_eps.feasible)
        self.assertGreater(rep_eps.violation_counts_by_group["G2_biosecurity_ceiling"], 0)

        # G3 high-risk -> low-risk laundering -> depot return rejected even at eps=1e9
        launder = {"vehicle_trips": {"0": [{"route": [0, 2, 3, 0], "departure_time": 0.0}]}}
        rep_g3 = validate_pure_vrp_solution(self.inst, launder, eps=1e9)
        self.assertFalse(rep_g3.feasible)
        self.assertGreater(rep_g3.violation_counts_by_group["G3_dirty_depot_protection"], 0)

    def test_g4_compartment_and_dynamic_onboard(self) -> None:
        bad_inst = copy.deepcopy(self.inst)
        bad_inst["demands_piglet"]["2"] = 15
        bad_inst["demands_piglet"]["3"] = 10  # sum 25 > small cap_piglet=20
        single_trip = {"vehicle_trips": {"0": [{"route": [0, 2, 4, 3, 0], "departure_time": 0.0}]}}
        rep = validate_pure_vrp_solution(bad_inst, single_trip, eps=100.0)
        self.assertFalse(rep.feasible)
        self.assertGreater(rep.violation_counts_by_group["G4_compartment_capacity"], 0)

        # Dynamic onboard backhaul spike exceeding total cap 30
        bad_inst2 = copy.deepcopy(self.inst)
        bad_inst2["demands_piglet"] = {"2": 10, "3": 10}
        bad_inst2["demands_adult"] = {"2": 0, "3": 10}
        bad_inst2["demands_backhaul"] = {"2": 10, "3": 0}
        # Initial onboard = 30 <= 30; deliver 10 at farm 2, pick up 10 backhaul -> still 30
        # Raise backhaul pickup slightly? Use medium truck with cap_backhaul=15, or bump cap_total=28:
        bad_inst2["vehicles"][0]["cap_total"] = 25
        bad_inst2["demands_piglet"] = {"2": 15, "3": 10}
        bad_inst2["demands_adult"] = {"2": 0, "3": 0}
        bad_inst2["demands_backhaul"] = {"2": 10, "3": 0}
        # Wait: sum piglet 25 > 20 caught too; test pure dynamic spike with vehicle cap_piglet=25, cap_total=25, deliver 5 at f2 + pick up 10 backhaul = 30 > 25!
        bad_inst2["vehicles"][0]["cap_piglet"] = 25
        bad_inst2["demands_piglet"] = {"2": 5, "3": 15}  # initial onboard = 20 <= 25
        bad_inst2["demands_backhaul"] = {"2": 10, "3": 0}  # after farm 2: 20 - 5 + 10 = 25 (<=25); make 11 backhaul or 6/16:
        bad_inst2["vehicles"][0]["cap_backhaul"] = 15
        bad_inst2["demands_backhaul"] = {"2": 12, "3": 0}  # after farm 2: 20 - 5 + 12 = 27 > 25!
        rep2 = validate_pure_vrp_solution(bad_inst2, single_trip, eps=100.0)
        self.assertFalse(rep2.feasible)
        self.assertGreater(rep2.violation_counts_by_group["G4_compartment_capacity"], 0)

    def test_g5_g6_g7_g8_g9_and_outsourced_gating(self) -> None:
        # G5 late arrival
        bad_tw = {"vehicle_trips": {"0": [{"route": [0, 2, 4, 0], "departure_time": 450.0}, {"route": [0, 3, 0], "departure_time": 550.0}]}}
        rep5 = validate_pure_vrp_solution(self.inst, bad_tw, eps=100.0)
        self.assertFalse(rep5.feasible)
        self.assertGreater(rep5.violation_counts_by_group["G5_time_windows"], 0)

        # G6 GIS crossings > 2
        bad_gis_inst = copy.deepcopy(self.inst)
        bad_gis_inst["zones"] = {"0": 0, "1": 3, "2": 1, "3": 2, "4": 0, "5": 0}
        bad_gis_sol = {"vehicle_trips": {"0": [{"route": [0, 2, 4, 3, 0], "departure_time": 0.0}]}}
        # 0(0)->2(1) [1], 2(1)->4(0) [2], 4(0)->3(2) [3], 3(2)->0(0) [4] -> 4 crossings > 2!
        rep6 = validate_pure_vrp_solution(bad_gis_inst, bad_gis_sol, eps=100.0)
        self.assertFalse(rep6.feasible)
        self.assertGreater(rep6.violation_counts_by_group["G6_gis_crossings"], 0)

        # G7 vehicle type incompatibility (medium truck Type 1 serves small-only farm 2)
        bad_road = {"vehicle_trips": {"1": [{"route": [0, 2, 4, 3, 0], "departure_time": 0.0}]}}
        rep7 = validate_pure_vrp_solution(self.inst, bad_road, eps=100.0)
        self.assertFalse(rep7.feasible)
        self.assertGreater(rep7.violation_counts_by_group["G7_road_access"], 0)

        # G8 reload buffer violation (< 30 min)
        bad_reload = {
            "vehicle_trips": {
                "0": [
                    {"route": [0, 2, 4, 0], "departure_time": 0.0},
                    {"route": [0, 3, 0], "departure_time": 80.0},
                ]
            }
        }
        rep8 = validate_pure_vrp_solution(self.inst, bad_reload, eps=100.0)
        self.assertFalse(rep8.feasible)
        self.assertGreater(rep8.violation_counts_by_group["G8_multidepot_multitrip"], 0)

        # G8 wrong home depot (veh 0 starts at depot 1 instead of 0)
        bad_depot = {
            "vehicle_trips": {
                "0": [
                    {"route": [1, 2, 4, 1], "departure_time": 0.0},
                    {"route": [0, 3, 0], "departure_time": 0.0},
                ]
            }
        }
        rep8b = validate_pure_vrp_solution(self.inst, bad_depot, eps=100.0)
        self.assertFalse(rep8b.feasible)
        self.assertGreater(rep8b.violation_counts_by_group["G8_multidepot_multitrip"], 0)

        # G8/Obj1 per-trip outsourced fee gating (Theorem 8): Truck 2 serves farm 3 (1 trip = 2000), idle truck = 0
        out_sol = {
            "vehicle_trips": {
                "0": [{"route": [0, 2, 4, 0], "departure_time": 0.0}],
                "2": [{"route": [0, 3, 0], "departure_time": 0.0}],
            }
        }
        rep_out = validate_pure_vrp_solution(self.inst, out_sol, eps=100.0)
        self.assertTrue(rep_out.feasible, rep_out.violations)
        self.assertEqual(rep_out.fleet_fixed_cost, 2000.0)

        # G9 missing farm coverage
        missing_farm = {"vehicle_trips": {"0": [{"route": [0, 2, 4, 0], "departure_time": 0.0}]}}
        rep9 = validate_pure_vrp_solution(self.inst, missing_farm, eps=100.0)
        self.assertFalse(rep9.feasible)
        self.assertGreater(rep9.violation_counts_by_group["G9_coverage_and_flow"], 0)


class TestBiObjectiveParetoAndSuiteIntegrity(unittest.TestCase):
    def test_pareto_and_hypervolume(self) -> None:
        self.assertTrue(is_strictly_dominated((110.0, 30.0), (100.0, 25.0)))
        self.assertFalse(is_strictly_dominated((100.0, 30.0), (120.0, 15.0)))
        pts = [(100.0, 30.0), (110.0, 35.0), (120.0, 15.0), (130.0, 20.0)]
        front = extract_pareto_front(pts)
        self.assertEqual(front, [(100.0, 30.0), (120.0, 15.0)])
        # Ref (200, 50): rect1 (200-100)*(50-30)=2000, rect2 (200-120)*(30-15)=1200 => 3200
        hv = compute_hypervolume_2d(front, (200.0, 50.0))
        self.assertAlmostEqual(hv, 3200.0, places=9)

    def test_all_56_instances_manifest_and_witnesses(self) -> None:
        manifest = json.loads((DATA_DIR / "manifest.json").read_text(encoding="utf-8"))
        witnesses = json.loads((DATA_DIR / "baseline_witnesses.json").read_text(encoding="utf-8"))

        self.assertEqual(manifest["problem_type"], "FIXED_STATION_PURE_BA_VRP")
        self.assertEqual(manifest["instance_count"], 56)
        self.assertEqual(manifest["cohorts"], {"canonical_n12": 1, "n12": 18, "n25": 17, "n50": 20})
        self.assertEqual(manifest["splits"], {"reference": 1, "train": 15, "val": 10, "test": 30})
        self.assertEqual(_sha256(DATA_DIR / manifest["witness_file"]), manifest["witness_sha256"])
        self.assertEqual(_sha256(HERE / "results" / "instance_features.csv"), manifest["features_sha256"])

        split_ids: dict[str, set[str]] = {"reference": set(), "train": set(), "val": set(), "test": set()}
        for entry in manifest["instances"]:
            iid = entry["instance_id"]
            fpath = DATA_DIR / entry["file"]
            self.assertTrue(fpath.is_file(), f"Missing {fpath}")
            self.assertEqual(_sha256(fpath), entry["sha256"], f"SHA mismatch on {iid}")
            inst = json.loads(fpath.read_text(encoding="utf-8"))

            # Pure VRP invariants: zero LRP costs, valid exogenous stations
            self.assertNotIn("station_fixed_costs", inst)
            self.assertEqual(inst["problem_type"], "FIXED_STATION_PURE_BA_VRP")
            self.assertEqual(
                {int(k) for k, v in inst["y_bar"].items() if int(v) == 1},
                set(inst["active_stations"]),
            )
            split_ids[inst["split"]].add(iid)

            # Verify Late-Defuzzification witness across ALL 9 constraints
            w_rec = witnesses[iid]
            rep_cost = validate_pure_vrp_solution(
                inst,
                w_rec["cost_witness"],
                eps=50.0,
                alpha=0.80,
                defuzz_method="right_alpha_cut",
                defuzz_timing="late",
            )
            self.assertTrue(rep_cost.feasible, f"{iid} failed: {rep_cost.violations}")
            self.assertAlmostEqual(rep_cost.total_cost, entry["witness_validation"]["total_cost"], places=6)
            self.assertAlmostEqual(
                rep_cost.omega_defuzz, entry["witness_validation"]["omega_defuzz_late"], places=5
            )

            # Evaluate bi-objective archive for this instance
            cands = [w_rec["cost_witness"]]
            if "biosecure_witness" in w_rec:
                cands.append(w_rec["biosecure_witness"])
            archive_res = evaluate_pareto_archive(inst, cands, alpha=0.80, defuzz_method="right_alpha_cut")
            self.assertEqual(archive_res["rejected_count"], 0)
            self.assertGreaterEqual(archive_res["pareto_count"], 1)

        # Zero overlap across train / val / test / reference splits
        all_seen = split_ids["reference"] | split_ids["train"] | split_ids["val"] | split_ids["test"]
        self.assertEqual(len(all_seen), 56)

    def test_unbounded_exact_a2_profile_9c_parity(self) -> None:
        from route_engine_9c import enumerate_exact_routes_9c, prepare_instance
        from solvers_eps_and_a2 import solve_a1_wang2023, solve_a2_profile_9c

        wang1_path = DATA_DIR / "wang2023_small_9c" / "wang9c_inst1_n8.json"
        inst = json.loads(wang1_path.read_text(encoding="utf-8"))
        p = prepare_instance(inst)
        cols = enumerate_exact_routes_9c(p, alpha=0.80, unbounded_exact=True)
        r_a2 = solve_a2_profile_9c(p, cols, alpha=0.80, unbounded_exact=True)
        r_a1 = solve_a1_wang2023(p, cols, alpha=0.80, max_iters=80)
        f_a2 = [(round(rec["cost"], 4), round(rec["omega_defuzz"], 4)) for rec in r_a2["front_records"]]
        f_a1 = [(round(rec["cost"], 4), round(rec["omega_defuzz"], 4)) for rec in r_a1["front_records"]]
        self.assertGreaterEqual(len(f_a2), len(f_a1))
        for c1, o1 in f_a1:
            self.assertTrue(any(c2 <= c1 + 1e-4 and o2 <= o1 + 1e-4 for c2, o2 in f_a2))
        for rec in r_a2["front_records"]:
            rep = validate_pure_vrp_solution(
                inst, rec["solution"], eps=float("inf"), alpha=0.80,
                defuzz_method="right_alpha_cut", defuzz_timing="late",
            )
            self.assertTrue(rep.feasible, rep.violations)


if __name__ == "__main__":
    unittest.main(verbosity=2)
