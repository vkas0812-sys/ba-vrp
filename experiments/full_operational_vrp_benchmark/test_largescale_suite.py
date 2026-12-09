#!/usr/bin/env python3
"""Parity & Integrity Test Suite for Large-Scale Multi-Depot Pure BA-VRP (n = 100..400).

Checks:
  1. 50/50 SHA-256 manifest, exogenous y_bar LRP guard, and witness feasibility.
  2. >= 800-route differential parity between C++17 `FastVrp9cEngine.eval_trip` and Python `evaluate_trip_9c`.
  3. Solution-level parity against independent `validator.validate_pure_vrp_solution`.
  4. C++17 VND trip polisher & Beam ESPPRC subset pricer feasibility + speedup gate.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import random
import sys
import time
import unittest

HERE = Path(__file__).resolve().parent
DATA_LS_DIR = HERE / "data_largescale"
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from fast_core_bindings import FastVrp9cEngine  # noqa: E402
from route_engine_9c import evaluate_trip_9c, prepare_instance  # noqa: E402
from validator import validate_pure_vrp_solution  # noqa: E402


class TestLargeScaleIntegrityAndCppParity(unittest.TestCase):
    def test_50_instances_manifest_and_witnesses(self) -> None:
        manifest_path = DATA_LS_DIR / "manifest_largescale.json"
        witness_path = DATA_LS_DIR / "witnesses_largescale.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        witnesses = json.loads(witness_path.read_text(encoding="utf-8"))

        self.assertEqual(manifest["instance_count"], 50)
        self.assertEqual(manifest["splits"], {"train": 10, "val": 10, "test": 30})
        self.assertEqual(manifest["cohorts"], {"n100": 14, "n200": 14, "n300": 12, "n400": 10})
        self.assertEqual(
            hashlib.sha256(witness_path.read_bytes()).hexdigest(),
            manifest["witness_sha256"],
        )

        for entry in manifest["instances"]:
            ipath = DATA_LS_DIR / entry["file"]
            raw_bytes = ipath.read_bytes()
            self.assertEqual(hashlib.sha256(raw_bytes).hexdigest(), entry["sha256"])
            inst = json.loads(raw_bytes.decode("utf-8"))
            self.assertNotIn("station_fixed_costs", inst)
            w_cost = witnesses[entry["instance_id"]]["cost_witness"]
            rep = validate_pure_vrp_solution(
                inst, w_cost, eps=50.0, alpha=0.80, defuzz_method="right_alpha_cut", defuzz_timing="late"
            )
            self.assertTrue(rep.feasible, msg=f"Invalid witness on {entry['instance_id']}: {rep.violations}")

    def test_cpp_python_differential_parity_800_routes(self) -> None:
        rng = random.Random(202612)
        witnesses = json.loads((DATA_LS_DIR / "witnesses_largescale.json").read_text(encoding="utf-8"))
        test_ids = ["vrp9_n100_04", "vrp9_n200_04", "vrp9_n300_03", "vrp9_n400_03"]

        total_checked = 0
        feasible_checked = 0
        for iid in test_ids:
            inst = json.loads((DATA_LS_DIR / f"{iid}.json").read_text(encoding="utf-8"))
            p = prepare_instance(inst)
            fast = FastVrp9cEngine(p, alpha=0.80)
            veh_map = {int(v["id"]): v for v in inst["vehicles"]}

            # Seed with real witness trips
            cand_pairs: list[tuple[int, int, tuple[int, ...]]] = []
            for key in ("cost_witness", "biosecure_witness"):
                sol = witnesses[iid].get(key, {})
                for vid_s, trips in sol.get("vehicle_trips", {}).items():
                    vobj = veh_map[int(vid_s)]
                    for t in trips:
                        rt = tuple(int(x) for x in t["route"])
                        cand_pairs.append((int(vobj["home_depot"]), int(vobj["type"]), rt))

            # Generate 200 randomized candidate routes (single, multi-farm, with/without washes, infeasible probes)
            for _ in range(200):
                dep = rng.choice(p.depots)
                vt = rng.choice([0, 1, 2])
                k = rng.choice([1, 2, 3, 4])
                fs = rng.sample(p.farms, k)
                rt_list = [dep] + fs
                if rng.random() < 0.7:
                    pos = rng.randint(1, len(rt_list))
                    rt_list.insert(pos, rng.choice(p.active_stations))
                if rng.random() < 0.25:
                    pos2 = rng.randint(1, len(rt_list))
                    rt_list.insert(pos2, rng.choice(p.active_stations))
                if rng.random() < 0.08:
                    # Inject occasional invalid node / depot / repeat farm
                    rt_list.insert(1, rng.choice(p.wash_stations))
                rt_list.append(dep)
                cand_pairs.append((dep, vt, tuple(rt_list)))

            for dep, vt, rt in cand_pairs:
                py_col = evaluate_trip_9c(p, dep, vt, rt, alpha=0.80)
                cpp_col = fast.eval_trip(dep, vt, rt)
                total_checked += 1
                self.assertEqual(
                    py_col is not None,
                    cpp_col is not None,
                    msg=f"Feasibility mismatch on {iid} dep={dep} vt={vt} rt={rt}",
                )
                if py_col is not None and cpp_col is not None:
                    feasible_checked += 1
                    self.assertAlmostEqual(py_col.cost, cpp_col.cost, places=9)
                    for a, b in zip(py_col.omega_tfn, cpp_col.omega_tfn):
                        self.assertAlmostEqual(a, b, places=9)
                    self.assertAlmostEqual(py_col.omega_defuzz, cpp_col.omega_defuzz, places=9)
                    self.assertAlmostEqual(py_col.min_end_time, cpp_col.min_end_time, places=9)
                    self.assertAlmostEqual(py_col.max_dep_time, cpp_col.max_dep_time, places=9)
                    self.assertEqual(py_col.crossings, cpp_col.crossings)
                    self.assertEqual(py_col.wuse, cpp_col.wuse)
                    self.assertEqual(py_col.farm_mask, cpp_col.farm_mask)

        self.assertGreaterEqual(total_checked, 800)
        self.assertGreater(feasible_checked, 200)

    def test_cpp_polisher_and_beam_and_speedup(self) -> None:
        inst = json.loads((DATA_LS_DIR / "vrp9_n200_04.json").read_text(encoding="utf-8"))
        witnesses = json.loads((DATA_LS_DIR / "witnesses_largescale.json").read_text(encoding="utf-8"))
        p = prepare_instance(inst)
        fast = FastVrp9cEngine(p, alpha=0.80)
        w_cost = witnesses["vrp9_n200_04"]["cost_witness"]
        veh_map = {int(v["id"]): v for v in inst["vehicles"]}

        # Check polisher yields valid G1-G9 trips matching Python evaluate_trip_9c
        ws_rem = [p.ws_cap] * p.n_active_ws
        sample_cols = []
        for vid_s, trips in list(w_cost["vehicle_trips"].items())[:8]:
            vobj = veh_map[int(vid_s)]
            dep = int(vobj["home_depot"])
            vt = int(vobj["type"])
            vcols = [fast.eval_trip(dep, vt, t["route"]) for t in trips]
            assert all(c is not None for c in vcols)
            vcols_clean = [c for c in vcols if c is not None]
            sample_cols.extend(vcols_clean)
            if vcols_clean:
                pol = fast.polish_trip(
                    dep, vt, vcols_clean, 0, ws_rem, 0.0, 0.0, 50.0, 0.0, p.active_stations[:4]
                )
                if pol is not None:
                    py_check = evaluate_trip_9c(p, dep, vt, pol.route, alpha=0.80)
                    self.assertIsNotNone(py_check)
                    assert py_check is not None
                    self.assertAlmostEqual(pol.cost, py_check.cost, places=9)

        # Check Beam ESPPRC subset pricer on n=45 farms
        sub_farms = p.farms[:45]
        pi_farm = {f: 120.0 for f in sub_farms}
        mu_ws = {w: 0.0 for w in p.active_stations}
        sig_cnt = {(d, vt): 0.0 for d in p.depots for vt in range(3)}
        sig_tm = {(d, vt): 0.0 for d in p.depots for vt in range(3)}
        b_cols = fast.beam_price_subset(
            sub_farms, pi_farm, mu_ws, sig_cnt, sig_tm, [1] * p.n_active_ws, 50.0, 24, 5, 40
        )
        self.assertGreater(len(b_cols), 0)
        for c in b_cols[:15]:
            py_c = evaluate_trip_9c(p, c.depot, c.vtype, c.route, alpha=0.80)
            self.assertIsNotNone(py_c)
            assert py_c is not None
            self.assertAlmostEqual(c.omega_defuzz, py_c.omega_defuzz, places=9)

        # Throughput benchmark: compare full Python _find_best_insertions_for_farm vs C++ vehicle_best_insertions
        from alns_pure_vrp import BASELINE_ALNS_CONFIG, TripEvalCache, _find_best_insertions_for_farm, solution_from_witness

        cache = TripEvalCache(p, alpha=0.80)
        alns_state = solution_from_witness(p, cache, w_cost)
        test_farms = p.farms[:15]
        rng_bench = random.Random(7)

        t0 = time.perf_counter()
        for f in test_farms:
            _find_best_insertions_for_farm(
                p, cache, alns_state, f, 50.0, BASELINE_ALNS_CONFIG, rng_bench, mode="cost", max_cand_vehs=10
            )
        t_py = time.perf_counter() - t0

        ws_used = alns_state.ws_used
        ws_rem_cur = [p.ws_cap - ws_used[wi] for wi in range(p.n_active_ws)]
        vehs_list = p.raw["vehicles"]
        t1 = time.perf_counter()
        for f in test_farms:
            allowed = p.allowed_types[f]
            compat_v = [v for v in vehs_list if int(v["type"]) in allowed][:10]
            for vobj in compat_v:
                vid = int(vobj["id"])
                fast.vehicle_best_insertions(
                    int(vobj["home_depot"]),
                    int(vobj["type"]),
                    f,
                    alns_state.veh_cols[vid],
                    ws_rem_cur,
                    alns_state.omega_tfn[1],
                    alns_state.omega_tfn[2],
                    50.0,
                    0,
                    18.0,
                    12.0,
                    10.0,
                    p.active_stations[:3],
                )
        t_cpp = time.perf_counter() - t1
        speedup = t_py / max(1e-9, t_cpp)
        print(f"\n[Speedup n=200 batch insertions] Python={t_py:.4f}s vs C++17={t_cpp:.4f}s -> {speedup:.1f}x")
        self.assertGreater(speedup, 5.0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
