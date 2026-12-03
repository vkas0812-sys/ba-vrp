#!/usr/bin/env python3
"""Bonus Experiment 4: Asymmetric vs Equal Capacity Allocation (Engine 4 of Vuong & Ngo, 2026)
Applied to BA-VRP Chapter 4 Static-Risk & Contamination-Memory Routing (Total Fleet Capacity = 105 across k=3 Trucks):
  - Tight Baseline (Delta = 0): (30, 30, 30), sum = 90 = Total Piglet Demand (6 * 15)
  - Equal Capacity Upgrade (+15 split equally): (35, 35, 35), sum = 105
  - Concentrated / Asymmetric Upgrade (+15 on 1 vehicle, Vuong & Ngo 2026 principle): (30, 30, 45), sum = 105"""
import argparse
import json
import subprocess
from pathlib import Path
import sys
import time

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import ch4_nb_core as C
from build_utils import ensure_native_binaries
from independent_validator import RAW_COORDS, validate_general_bavrp_solution
from parallel_utils import pin_single_thread_env, pool_workers, run_parallel_ordered

pin_single_thread_env()
INST_JSON = json.loads((HERE / "data" / "ch4_cg_instance.json").read_text())
PROFILE_BIN = HERE / "bavrp_profile_bin"

DESIGNS = [
    ("Tight Baseline (30, 30, 30) [Sum=90, Delta=0]",   (30, 30, 30)),
    ("Equal Upgrade  (35, 35, 35) [Sum=105, +5 each]",  (35, 35, 35)),
    ("Asymmetric     (30, 30, 45) [Sum=105, +15 on 1]", (30, 30, 45)),
]


def _worker_exp4_eps(eps: float) -> dict:
    pin_single_thread_env()
    t0 = time.perf_counter()
    _, R_nb = C.risk_matrices(C.NB_FARM_PARAMS, C.NB_S_CLEAN, C.NB_DELTA_H)
    QF = INST_JSON["QF"]
    ODD_MASK = 0b010101010101
    ch4_general = {
        "n_farms": 12, "n_ws": 10, "hor": 800, "cap": 45, "nveh": 3, "ws_cap": 2,
        "lambda_decay": 0.005, "wash_cost": 30, "wash_time": 20, "service_time": 10,
        "coords": {str(k): list(v) for k, v in RAW_COORDS.items()},
        "demands": QF, "high_farms": [3, 6, 9, 12], "static_R": R_nb.tolist(),
    }

    # Price all routes up to CAP=45 in C++ (~0.8s!)
    lines = [f"0 800 45 3 4 1 0 {eps}", "2 15 22", " ".join(map(str, QF))]
    for r in INST_JSON["CST"]: lines.append(" ".join(map(str, r)))
    for r in INST_JSON["TT"]:  lines.append(" ".join(map(str, r)))
    for r in R_nb:             lines.append(" ".join(map(str, r)))
    proc = subprocess.run([str(PROFILE_BIN)], input="\n".join(lines) + "\n", text=True, capture_output=True, check=True)

    # Keep single min-cost route per (mask, wcode) at this eps
    best_r = {}
    for ln in proc.stdout.splitlines():
        if not ln.startswith("ROUTE"): continue
        pts = ln.split()
        mask, wcode, cost, om, plen = int(pts[2]), int(pts[3]), int(pts[4]), float(pts[5]), int(pts[6])
        if om > eps + 1e-9: continue
        key = (mask, wcode)
        if key not in best_r or cost < best_r[key][0]:
            best_r[key] = (cost, om, [int(x) for x in pts[7:7 + plen]])

    by_first = [[] for _ in range(12)]
    for (mask, wcode), (cost, om, path) in best_r.items():
        load = 15 * bin(mask & ODD_MASK).count("1")
        wuse = (wcode % 3, (wcode // 3) % 3)
        by_first[(mask & -mask).bit_length() - 1].append((mask, load, wuse, cost, om, path))

    FULL = (1 << 12) - 1
    res = {d[0]: (float("inf"), float("inf"), 0, None) for d in DESIGNS}
    for m1, l1, w1, c1, o1, p1 in by_first[0]:
        rem1 = FULL ^ m1
        if rem1 == 0: continue
        f2 = (rem1 & -rem1).bit_length() - 1
        for m2, l2, w2, c2, o2, p2 in by_first[f2]:
            if m1 & m2: continue
            if w1[0] + w2[0] > 2 or w1[1] + w2[1] > 2: continue
            rem2 = rem1 ^ m2
            if rem2 == 0:
                loads = tuple(sorted((0, l1, l2)))
                tot = c1 + c2; omx = max(o1, o2)
                for dname, dtup in DESIGNS:
                    if all(a <= b for a, b in zip(loads, dtup)):
                        oc, oom, cnt, op = res[dname]
                        res[dname] = (tot, omx, cnt + 1, [p1, p2]) if (tot, omx) < (oc, oom) else (oc, oom, cnt + 1, op)
                continue
            f3 = (rem2 & -rem2).bit_length() - 1
            for m3, l3, w3, c3, o3, p3 in by_first[f3]:
                if m3 != rem2: continue
                if w1[0] + w2[0] + w3[0] > 2 or w1[1] + w2[1] + w3[1] > 2: continue
                loads = tuple(sorted((l1, l2, l3)))
                tot = c1 + c2 + c3; omx = max(o1, o2, o3)
                for dname, dtup in DESIGNS:
                    if all(a <= b for a, b in zip(loads, dtup)):
                        oc, oom, cnt, op = res[dname]
                        res[dname] = (tot, omx, cnt + 1, [p1, p2, p3]) if (tot, omx) < (oc, oom) else (oc, oom, cnt + 1, op)

    verified_rows = []
    for dname, dtup in DESIGNS:
        best_c, best_om, n_part, rpaths = res[dname]
        if rpaths:
            rep = validate_general_bavrp_solution(
                ch4_general, rpaths, {15, 22}, eps, mode="static", vehicle_capacities=list(dtup)
            )
            assert rep.feasible and rep.routing_cost == best_c and abs(rep.omega - best_om) < 1e-6, rep
            verified_rows.append((dname, best_c, int(best_om), n_part, len(rpaths)))
        else:
            verified_rows.append((dname, None, None, 0, 0))
    return {"eps": eps, "elapsed_ms": (time.perf_counter() - t0) * 1000.0, "rows": verified_rows}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workers", type=int, default=None,
                        help="Parallel worker processes (default: auto / BAVRP_WORKERS; 1 = sequential)")
    args = parser.parse_args()
    ensure_native_binaries()
    workers = pool_workers(args.workers)

    print("=" * 118)
    print(f"EXPERIMENT 4: TIGHT-FLEET ASYMMETRIC CAPACITY ALLOCATION (Vuong & Ngo 2026 Engine 4 on BA-VRP, Total Cap = 105, k=3) | workers={workers}")
    print("=" * 118, flush=True)

    wall_t0 = time.perf_counter()
    results = run_parallel_ordered(_worker_exp4_eps, [50.0, 20.0], workers=workers)
    wall_ms = (time.perf_counter() - wall_t0) * 1000.0

    for item in results:
        eps = item["eps"]
        print(f"\nBiosecurity Ceiling eps = {int(eps)} (Fixed Open Stations: W3, W10, Fleet Size k = 3) [{item['elapsed_ms']:.1f} ms]")
        for dname, best_c, best_om, n_part, n_trucks in item["rows"]:
            if best_c is not None:
                print(f"  {dname:<48} -> Min Cost = {best_c:4d} (Omega={best_om:2d}) | Partitions = {n_part:7d} | Active Trucks = {n_trucks} [VERIFIED]")
            else:
                print(f"  {dname:<48} -> INFEASIBLE")
    print(f"\n  [Exp 4 parallel wall-clock: {wall_ms:.1f} ms]", flush=True)


if __name__ == "__main__":
    main()
