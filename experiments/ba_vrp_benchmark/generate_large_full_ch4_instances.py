#!/usr/bin/env python3
"""Large-Scale Full Chapter 4 (G1)-(G9) + Table 4.4 TFN Benchmark Suite Generator (n = 100, 150, 200).

Constructs 9 reproducible industrial-scale Fixed-Station BA-VRP instances derived from Solomon (1987)
100-customer spatial/temporal benchmarks (C101/C201, R101/R201, RC101/RC201) with all Chapter 4
operational constraint groups (G1)-(G9) and Table 4.4 Triangular Fuzzy Numbers:
  - n = 100 : ch4_c_n100, ch4_r_n100, ch4_rc_n100 (2 depots, 12 wash candidates, 8 fixed active)
  - n = 150 : ch4_c_n150, ch4_r_n150, ch4_rc_n150 (2 depots, 16 wash candidates, 10 fixed active)
  - n = 200 : ch4_c_n200, ch4_r_n200, ch4_rc_n200 (3 depots, 20 wash candidates, 14 fixed active)

Every generated instance conforms 100% to `validate_full_ch4_solution` in `independent_validator.py`
and is certified for guaranteed biosecure wash-trip feasibility on every farm.
"""
from __future__ import annotations

import json
import math
from pathlib import Path
import sys
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from generate_scaling_instances import sha256_file
from independent_validator import validate_full_ch4_solution
from run_full_ch4_benchmark import build_tfn_and_crisp

SOLOMON_DIR = HERE / "data" / "solomon_100"
OUT_DIR = HERE / "data" / "large_full_ch4_suite"
GENERATOR_VERSION = "1.0.0"

FAMILIES = [
    ("c", "C101.txt", "C201.txt", "clustered"),
    ("r", "R101.txt", "R201.txt", "random"),
    ("rc", "RC101.txt", "RC201.txt", "mixed_clustered_random"),
]

SCALE_SPECS = {
    100: {"n_depots": 2, "n_ws": 12, "n_active_ws": 8,  "ws_cap": 9,  "n_small": 10, "n_large": 14, "n_out": 8},
    150: {"n_depots": 2, "n_ws": 16, "n_active_ws": 10, "ws_cap": 11, "n_small": 15, "n_large": 20, "n_out": 10},
    200: {"n_depots": 3, "n_ws": 20, "n_active_ws": 14, "ws_cap": 12, "n_small": 20, "n_large": 26, "n_out": 12},
}


def parse_solomon_full(path: Path) -> dict:
    """Parse all 7 customer columns (id, x, y, demand, ready, due, service) from Solomon .txt."""
    lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    cust_start = None
    for idx, ln in enumerate(lines):
        if ln.strip().upper().startswith("CUST NO"):
            cust_start = idx + 1
            break
    if cust_start is None:
        raise ValueError(f"Missing CUSTOMER header in {path}")
    nodes: dict[int, dict] = {}
    for ln in lines[cust_start:]:
        p = ln.split()
        if len(p) < 7:
            continue
        cid = int(p[0])
        nodes[cid] = {
            "xy": (float(p[1]), float(p[2])),
            "demand": int(round(float(p[3]))),
            "ready": float(p[4]),
            "due": float(p[5]),
            "service": float(p[6]),
        }
    assert 0 in nodes and len(nodes) >= 101
    return {"nodes": nodes, "sha256": sha256_file(path), "file": path.name}


def _select_strategic_stations(
    depot_pts: list[tuple[float, float]],
    farm_pts: list[tuple[float, float]],
    high_idx: list[int],
    n_ws: int,
    rng: np.random.Generator,
) -> list[tuple[float, float]]:
    """Place n_ws strategic corridor C&D wash stations via farthest-point corridor seeding."""
    occupied = {(round(x, 2), round(y, 2)) for x, y in depot_pts + farm_pts}
    f_arr = np.asarray(farm_pts, dtype=np.float64)
    d_arr = np.asarray(depot_pts, dtype=np.float64)
    h_arr = f_arr[high_idx]

    # Build rich candidate pool: midpoints between depots and high-risk clusters + grid medoids
    cands: list[tuple[float, float]] = []
    for dp in d_arr:
        for hp in h_arr:
            mx = round(float(0.45 * dp[0] + 0.55 * hp[0]), 2)
            my = round(float(0.45 * dp[1] + 0.55 * hp[1]), 2)
            if (mx, my) not in occupied:
                cands.append((mx, my))
                occupied.add((mx, my))
    for i in range(0, len(f_arr), 3):
        j = (i + 7) % len(f_arr)
        mx = round(float(0.5 * (f_arr[i, 0] + f_arr[j, 0])) + float(rng.uniform(-2.5, 2.5)), 2)
        my = round(float(0.5 * (f_arr[i, 1] + f_arr[j, 1])) + float(rng.uniform(-2.5, 2.5)), 2)
        if (mx, my) not in occupied:
            cands.append((mx, my))
            occupied.add((mx, my))

    c_arr = np.asarray(cands, dtype=np.float64)
    chosen: list[int] = []
    # First station near centroid of high-risk farms and primary depot
    t0 = 0.40 * d_arr[0] + 0.60 * h_arr.mean(axis=0)
    chosen.append(int(np.argmin(np.linalg.norm(c_arr - t0[None, :], axis=1))))

    while len(chosen) < n_ws:
        refs = [d_arr[k] for k in range(len(d_arr))] + [c_arr[i] for i in chosen]
        min_d = np.min([np.linalg.norm(c_arr - r[None, :], axis=1) for r in refs], axis=0)
        for i in chosen:
            min_d[i] = -1.0
        chosen.append(int(np.argmax(min_d)))

    return [(float(c_arr[i, 0]), float(c_arr[i, 1])) for i in chosen]


def build_large_ch4_instance(
    fam_code: str,
    sol_a: dict,
    sol_b: dict,
    geom_label: str,
    n_farms: int,
    seed: int,
    coord_scale: float = 1.8,
) -> dict:
    spec = SCALE_SPECS[n_farms]
    rng = np.random.default_rng(seed)

    hor = 1080  # 18-hour two-shift regional dispatch horizon (minutes)
    service_time = 10
    wash_time = 20
    wash_cost = 30
    reload_time = 25
    lam = 0.005
    c_max_cross = 2
    ws_cap = spec["ws_cap"]

    # Regional depots (node IDs: 0 and n_farms+n_ws+...)
    # Wait: keep node ordering clean:
    #   0 .. n_depots-1                     : Depots
    #   n_depots .. n_depots+n_farms-1      : Farms
    #   n_depots+n_farms .. nn-1            : C&D Wash Stations
    n_dep = spec["n_depots"]
    n_ws = spec["n_ws"]
    n_act = spec["n_active_ws"]
    nn = n_dep + n_farms + n_ws

    depots = list(range(n_dep))
    farms = list(range(n_dep, n_dep + n_farms))
    wash_stations = list(range(n_dep + n_farms, nn))
    fixed_active_ws = wash_stations[:n_act]

    # Basin A: customers 1..100 from sol_a; Basin B (for n=150, 200): shifted customers from sol_b
    x_shift_b = 85.0
    y_shift_b = 15.0
    depot_pts: list[tuple[float, float]] = [
        (round(sol_a["nodes"][0]["xy"][0] * coord_scale, 3),
         round(sol_a["nodes"][0]["xy"][1] * coord_scale, 3))
    ]
    if n_farms == 100:
        # Second regional depot in Northeast quadrant of Basin A
        xs_a = [sol_a["nodes"][i]["xy"][0] for i in range(1, 101)]
        ys_a = [sol_a["nodes"][i]["xy"][1] for i in range(1, 101)]
        depot_pts.append((
            round(float(np.percentile(xs_a, 72)) * coord_scale, 3),
            round(float(np.percentile(ys_a, 72)) * coord_scale, 3),
        ))
    else:
        # Second depot is Basin B's native Solomon depot shifted
        depot_pts.append((
            round((sol_b["nodes"][0]["xy"][0] + x_shift_b) * coord_scale, 3),
            round((sol_b["nodes"][0]["xy"][1] + y_shift_b) * coord_scale, 3),
        ))
        if n_dep >= 3:
            # Third central inter-basin hub depot
            depot_pts.append((
                round(0.5 * (depot_pts[0][0] + depot_pts[1][0]), 3),
                round(0.5 * (depot_pts[0][1] + depot_pts[1][1]) + 22.0, 3),
            ))

    raw_farm_records: list[dict] = []
    sol_a_hor = max(1.0, float(sol_a["nodes"][0]["due"]))
    sol_b_hor = max(1.0, float(sol_b["nodes"][0]["due"]))
    for i in range(1, min(100, n_farms) + 1):
        nd = sol_a["nodes"][i]
        raw_farm_records.append({
            "xy": (round(nd["xy"][0] * coord_scale, 3), round(nd["xy"][1] * coord_scale, 3)),
            "dem": nd["demand"],
            "r_frac": nd["ready"] / sol_a_hor,
            "d_frac": nd["due"] / sol_a_hor,
        })
    if n_farms > 100:
        extra = n_farms - 100
        for i in range(1, extra + 1):
            nd = sol_b["nodes"][i]
            raw_farm_records.append({
                "xy": (round((nd["xy"][0] + x_shift_b) * coord_scale, 3),
                       round((nd["xy"][1] + y_shift_b) * coord_scale, 3)),
                "dem": nd["demand"],
                "r_frac": nd["ready"] / sol_b_hor,
                "d_frac": nd["due"] / sol_b_hor,
            })

    # Avoid exact duplicate coordinates with depots
    seen_xy = set(depot_pts)
    farm_pts: list[tuple[float, float]] = []
    for idx, rec in enumerate(raw_farm_records):
        x, y = rec["xy"]
        while (x, y) in seen_xy:
            x = round(x + 1.25, 3)
            y = round(y + 0.75, 3)
        seen_xy.add((x, y))
        rec["xy"] = (x, y)
        farm_pts.append((x, y))

    # Risk tiers: 20% High, 30% Med, 50% Low
    n_high = int(round(0.20 * n_farms))
    n_med = int(round(0.30 * n_farms))
    perm = rng.permutation(n_farms)
    high_0 = sorted(int(i) for i in perm[:n_high])
    med_0 = sorted(int(i) for i in perm[n_high:n_high + n_med])
    high_set_0 = set(high_0)
    med_set_0 = set(med_0)

    ws_pts = _select_strategic_stations(depot_pts, farm_pts, high_0, n_ws, rng)

    coords: dict[str, list[float]] = {}
    for d_id, pt in zip(depots, depot_pts):
        coords[str(d_id)] = [pt[0], pt[1]]
    for f_id, pt in zip(farms, farm_pts):
        coords[str(f_id)] = [pt[0], pt[1]]
    for w_id, pt in zip(wash_stations, ws_pts):
        coords[str(w_id)] = [pt[0], pt[1]]

    # East/West biosecurity zones split at median farm X (depots & corridor wash stations neutral = 0)
    med_x = float(np.median([pt[0] for pt in farm_pts]))
    zones = [0] * nn
    for f_id, pt in zip(farms, farm_pts):
        zones[f_id] = 1 if pt[0] < med_x else 2

    # 15% rural road-access restricted farms (V_small)
    n_small_only = int(round(0.15 * n_farms))
    small_0 = sorted(int(i) for i in rng.choice(n_farms, size=n_small_only, replace=False))
    small_only_farms = [farms[i] for i in small_0]
    small_only_set = set(small_only_farms)
    high_farms = [farms[i] for i in high_0]

    node_tiers: dict[int, str] = {}
    for d_id in depots:
        node_tiers[d_id] = "neutral"
    for w_id in wash_stations:
        node_tiers[w_id] = "neutral"
    for idx, f_id in enumerate(farms):
        node_tiers[f_id] = "high" if idx in high_set_0 else ("med" if idx in med_set_0 else "low")

    # Distance, CST, TT, DEC matrices matching validate_full_ch4_solution exact integer truncation
    CST = [[0] * nn for _ in range(nn)]
    TT = [[0] * nn for _ in range(nn)]
    DEC = [[1.0] * nn for _ in range(nn)]
    wash_set = set(wash_stations)
    for i in range(nn):
        xi, yi = coords[str(i)]
        for j in range(nn):
            if i == j:
                continue
            xj, yj = coords[str(j)]
            d = math.hypot(xi - xj, yi - yj)
            d_int = int(d)
            CST[i][j] = d_int + (wash_cost if j in wash_set else 0)
            TT[i][j] = d_int
            DEC[i][j] = math.exp(-lam * d)

    # Multi-compartment demands (G4) & Time Windows [tw_a, tw_b] (G5)
    qp = [0] * nn
    qa = [0] * nn
    qb = [0] * nn
    tw_a = [0] * nn
    tw_b = [hor] * nn

    for idx, f_id in enumerate(farms):
        rec = raw_farm_records[idx]
        # Scale demand to realistic 1..4 multi-compartment livestock units (small_only capped <= 3)
        tot_units = max(1, min(3 if f_id in small_only_set else 4, int(round(rec["dem"] / 10.0))))
        mode_draw = int(rng.integers(0, 3))
        if mode_draw == 0:
            qp[f_id] = tot_units
            qa[f_id] = 0
            qb[f_id] = int(rng.integers(0, 2)) if tot_units < 3 else 0
        elif mode_draw == 1:
            qp[f_id] = 0
            qa[f_id] = tot_units
            qb[f_id] = int(rng.integers(0, 2)) if tot_units < 3 else 0
        else:
            qp[f_id] = max(1, tot_units // 2)
            qa[f_id] = tot_units - qp[f_id]
            qb[f_id] = 1 if (tot_units <= 2 and rng.random() < 0.5) else 0

        # Calibrate time window from Solomon fractions while guaranteeing biosecure wash-trip slack
        nearest_dep = min(depots, key=lambda d0: TT[d0][f_id])
        best_wash_ret = min(TT[f_id][w] + wash_time + TT[w][nearest_dep] for w in fixed_active_ws)
        max_safe_start = hor - service_time - best_wash_ret - 90
        raw_a = int(round(rec["r_frac"] * (hor * 0.72)))
        raw_b = int(round(rec["d_frac"] * (hor * 0.78))) + 140
        a_val = max(0, min(raw_a, max_safe_start - 120))
        b_val = max(a_val + 160, TT[nearest_dep][f_id] + 120, min(raw_b, max_safe_start))
        b_val = min(b_val, max_safe_start)
        if a_val > b_val - 90:
            a_val = max(0, b_val - 120)
        tw_a[f_id] = int(a_val)
        tw_b[f_id] = int(b_val)

    # Heterogeneous multi-depot multi-trip fleet (G8): Internal_Small, Internal_Large, Outsourced
    fleet: list[dict] = []
    tid = 0
    for k in range(spec["n_small"]):
        fleet.append({
            "truck_id": tid, "vtype": 0, "category": "Internal_Small",
            "home_depot": depots[k % n_dep],
            "q_piglet": 6, "q_adult": 6, "q_backhaul": 6, "q_total": 8,
            "allowed_small": True, "fixed_fee": 0, "max_trips": 4,
        })
        tid += 1
    for k in range(spec["n_large"]):
        fleet.append({
            "truck_id": tid, "vtype": 1, "category": "Internal_Large",
            "home_depot": depots[k % n_dep],
            "q_piglet": 10, "q_adult": 10, "q_backhaul": 10, "q_total": 14,
            "allowed_small": False, "fixed_fee": 0, "max_trips": 4,
        })
        tid += 1
    for k in range(spec["n_out"]):
        fleet.append({
            "truck_id": tid, "vtype": 2, "category": "Outsourced",
            "home_depot": depots[k % n_dep],
            "q_piglet": 14, "q_adult": 14, "q_backhaul": 14, "q_total": 18,
            "allowed_small": False, "fixed_fee": 600, "max_trips": 4,
        })
        tid += 1

    tfn_params, crisp_params = build_tfn_and_crisp(nn, node_tiers, alpha=0.80)
    iid = f"ch4_{fam_code}_n{n_farms}"
    inst = {
        "instance_id": iid,
        "cohort": f"ch4_n{n_farms}",
        "geometry_kind": geom_label,
        "seed": seed,
        "generator_version": GENERATOR_VERSION,
        "source": {
            "solomon_primary": sol_a["file"],
            "solomon_primary_sha256": sol_a["sha256"],
            "solomon_secondary": sol_b["file"],
            "solomon_secondary_sha256": sol_b["sha256"],
        },
        "nn": nn,
        "n_farms": n_farms,
        "n_ws": n_ws,
        "depots": depots,
        "farms": farms,
        "wash_stations": wash_stations,
        "fixed_active_ws": fixed_active_ws,
        "hor": hor,
        "ws_cap": ws_cap,
        "w_max": 2,
        "c_max_cross": c_max_cross,
        "lambda_decay": lam,
        "wash_cost": wash_cost,
        "wash_time": wash_time,
        "service_time": service_time,
        "reload_time": reload_time,
        "coords": coords,
        "zones": zones,
        "small_only_farms": small_only_farms,
        "high_farms": high_farms,
        "med_farms": [farms[i] for i in med_0],
        "low_farms": [f for f in farms if f not in set(high_farms) and f not in {farms[i] for i in med_0}],
        "q_piglet": qp,
        "q_adult": qa,
        "q_backhaul": qb,
        "tw_a": tw_a,
        "tw_b": tw_b,
        "CST": CST,
        "TT": TT,
        "DEC": DEC,
        "fleet": fleet,
        "tfn_params": tfn_params,
        "crisp_params": crisp_params,
    }

    # Verify every farm has a valid biosecure single-farm trip under worst-case om_R (beta=1.0)
    small_trucks_by_dep = {
        d0: next(tk for tk in fleet if tk["home_depot"] == d0 and tk["allowed_small"])
        for d0 in depots
    }
    assert len(fixed_active_ws) * ws_cap >= len(high_farms) + 15, f"{iid}: tight wash slots"
    for f_id in farms:
        d0 = min(depots, key=lambda d: TT[d][f_id])
        tk = small_trucks_by_dep[d0]
        assert qp[f_id] <= tk["q_piglet"] and qa[f_id] <= tk["q_adult"] and qb[f_id] <= tk["q_backhaul"]
        w_best = min(fixed_active_ws, key=lambda w: TT[f_id][w] + TT[w][d0])
        t_f = max(TT[d0][f_id], tw_a[f_id])
        assert t_f <= tw_b[f_id], f"{iid}: farm {f_id} infeasible TW"
        t_ret = t_f + service_time + TT[f_id][w_best] + wash_time + TT[w_best][d0]
        assert t_ret <= hor, f"{iid}: farm {f_id} wash return {t_ret} > {hor}"

    return inst


def _constructive_feasibility_certification(inst: dict) -> None:
    """Build a quick greedy feasible schedule and certify via independent `validate_full_ch4_solution`."""
    active_ws = list(inst["fixed_active_ws"])
    ws_cap = int(inst["ws_cap"])
    ws_rem = {w: ws_cap for w in active_ws}
    high_set = set(inst["high_farms"])
    small_set = set(inst["small_only_farms"])
    TT = inst["TT"]
    tw_a, tw_b = inst["tw_a"], inst["tw_b"]
    qp, qa, qb = inst["q_piglet"], inst["q_adult"], inst["q_backhaul"]
    hor = int(inst["hor"])
    t_srv = int(inst["service_time"])
    t_wsh = int(inst["wash_time"])
    t_rel = int(inst["reload_time"])
    zones = inst["zones"]
    c_max = int(inst["c_max_cross"])

    # Sort trucks: Internal_Small first, Internal_Large second, Outsourced last
    trucks = sorted(inst["fleet"], key=lambda t: (t["fixed_fee"], 0 if t["allowed_small"] else 1, t["truck_id"]))
    truck_state = {t["truck_id"]: {"t_avail": 0, "trips": [], "spec": t} for t in trucks}

    # Order farms: small_only first, then earliest tw_b
    rem_farms = sorted(inst["farms"], key=lambda f: (0 if f in small_set else 1, tw_b[f], tw_a[f]))
    unassigned = list(rem_farms)

    while unassigned:
        progressed = False
        for tk in trucks:
            if not unassigned:
                break
            st = truck_state[tk["truck_id"]]
            if len(st["trips"]) >= tk["max_trips"]:
                continue
            d0 = tk["home_depot"]
            # Try to pack up to 3 compatible farms greedily on one trip
            cur = d0
            tm = st["t_avail"]
            lp = la = lb = 0
            dirty = False
            cross = 0
            path = [d0]
            picked = []

            for _step in range(4):
                best_f = None
                best_score = 1e18
                for f in unassigned:
                    if f in small_set and not tk["allowed_small"]:
                        continue
                    if lp + qp[f] > tk["q_piglet"] or la + qa[f] > tk["q_adult"] or lb + qb[f] > tk["q_backhaul"]:
                        continue
                    if lp + la + lb + qp[f] + qa[f] + qb[f] > tk["q_total"]:
                        continue
                    cr_add = 1 if (zones[cur] > 0 and zones[f] > 0 and zones[cur] != zones[f]) else 0
                    if cross + cr_add > c_max:
                        continue
                    tau_cur = t_srv if cur in set(inst["farms"]) else 0
                    arr = tm + tau_cur + TT[cur][f]
                    if arr > tw_b[f]:
                        continue
                    t_f = max(arr, tw_a[f])
                    need_wash = dirty or (f in high_set)
                    if need_wash:
                        avail_w = [w for w in active_ws if ws_rem[w] > 0]
                        if not avail_w:
                            continue
                        w_ret = min(TT[f][w] + t_wsh + TT[w][d0] for w in avail_w)
                        if t_f + t_srv + w_ret > hor:
                            continue
                    else:
                        if t_f + t_srv + TT[f][d0] > hor:
                            continue
                    sc = (0.0 if (f in small_set or not tk["allowed_small"]) else 400.0) + TT[cur][f] + 0.3 * max(0, tw_a[f] - arr)
                    if sc < best_score:
                        best_score = sc
                        best_f = f
                if best_f is None:
                    break
                tau_cur = t_srv if cur in set(inst["farms"]) else 0
                tm = max(tm + tau_cur + TT[cur][best_f], tw_a[best_f])
                if zones[cur] > 0 and zones[best_f] > 0 and zones[cur] != zones[best_f]:
                    cross += 1
                cur = best_f
                lp += qp[best_f]; la += qa[best_f]; lb += qb[best_f]
                if best_f in high_set:
                    dirty = True
                path.append(best_f)
                picked.append(best_f)
                unassigned.remove(best_f)

            if picked:
                if dirty:
                    avail_w = [w for w in active_ws if ws_rem[w] > 0]
                    w_best = min(avail_w, key=lambda w: TT[cur][w] + TT[w][d0])
                    tm = tm + t_srv + TT[cur][w_best] + t_wsh + TT[w_best][d0]
                    ws_rem[w_best] -= 1
                    path.extend([w_best, d0])
                else:
                    tm = tm + t_srv + TT[cur][d0]
                    path.append(d0)
                st["trips"].append(path)
                st["t_avail"] = tm + t_rel
                progressed = True
        assert progressed, f"{inst['instance_id']}: greedy certification stalled with {len(unassigned)} left"

    scheds = [{"truck_id": tid, "trips": st["trips"]} for tid, st in truck_state.items() if st["trips"]]
    vr = validate_full_ch4_solution(
        inst, scheds, set(active_ws), eps=100.0, fuzzy_mode=2, beta=1.00, c_max_cross=c_max
    )
    assert vr.feasible, f"{inst['instance_id']} failed validator certification: {vr.violations}"


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    manifest_items = []
    idx_seed = 0
    for n_farms in (100, 150, 200):
        for fam_code, fa, fb, geom_label in FAMILIES:
            idx_seed += 1
            sol_a = parse_solomon_full(SOLOMON_DIR / fa)
            sol_b = parse_solomon_full(SOLOMON_DIR / fb)
            inst = build_large_ch4_instance(
                fam_code, sol_a, sol_b, geom_label, n_farms=n_farms, seed=20260400 + idx_seed * 17
            )
            _constructive_feasibility_certification(inst)
            out_path = OUT_DIR / f"{inst['instance_id']}.json"
            out_path.write_text(json.dumps(inst, indent=2), encoding="utf-8")
            manifest_items.append({
                "instance_id": inst["instance_id"],
                "n_farms": n_farms,
                "nn": inst["nn"],
                "n_depots": len(inst["depots"]),
                "n_ws": inst["n_ws"],
                "n_active_ws": len(inst["fixed_active_ws"]),
                "ws_cap": inst["ws_cap"],
                "n_trucks": len(inst["fleet"]),
                "n_high": len(inst["high_farms"]),
                "n_small_only": len(inst["small_only_farms"]),
                "sha256": sha256_file(out_path),
            })
            print(
                f"  Certified {inst['instance_id']} (nn={inst['nn']}, farms={n_farms}, "
                f"depots={len(inst['depots'])}, active_ws={len(inst['fixed_active_ws'])}x{inst['ws_cap']}, "
                f"fleet={len(inst['fleet'])})",
                flush=True,
            )

    manifest = {
        "suite": "large_full_ch4_suite",
        "generator_version": GENERATOR_VERSION,
        "count": len(manifest_items),
        "instances": manifest_items,
    }
    (OUT_DIR / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"Generated & validator-certified {len(manifest_items)} Full Ch.4 (G1)-(G9) large instances -> {OUT_DIR}", flush=True)


if __name__ == "__main__":
    main()
