#!/usr/bin/env python3
"""Full Chapter 4 Operational (G1)-(G9) BA-VRP Benchmark & Pre-vs-InSolver Fuzzy Comparison.

Constructs the canonical 24-node Multi-Depot, Heterogeneous, Multi-Compartment, Time-Windowed,
Zone-Restricted, Road-Access, Multi-Trip Fixed-Station BA-VRP instance directly from Chapter 4
Tables 4.1-4.5 (`data/ch4_full_operational_instance.json`), runs exact C++17 ESPPRC route
pricing (`bavrp_full_ch4_bin`) + HiGHS Set-Partitioning MILP + exact Savelsbergh multi-trip
truck scheduling, and certifies every solution independently via `validate_full_ch4_solution`.
"""
from __future__ import annotations

import argparse
import copy
import csv
import json
import math
from pathlib import Path
import subprocess
import sys
import time
import warnings

import numpy as np
from scipy.optimize import Bounds, LinearConstraint, OptimizeWarning, milp
from scipy.sparse import coo_matrix

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from build_utils import ensure_native_binaries
from independent_validator import _eval_fuzzy_eff_omega, validate_full_ch4_solution
from run_vrp_sensitivity_suite import TFN_TABLE_4_4, right_alpha_cut

warnings.filterwarnings("ignore", category=OptimizeWarning)
warnings.filterwarnings("ignore", message="Unrecognized options detected", category=RuntimeWarning)

DATA_DIR = HERE / "data"
RESULTS_DIR = HERE / "results"
FULL_BIN = HERE / "bavrp_full_ch4_bin"

# Table 4.1 physical GIS coordinates scaled by 5 km/unit to match Ch.4 worked distances (25 km / 45 km)
TABLE_4_1_NODES = {
    0:  {"name": "Central Depot South", "xy": (0.0, -0.8),   "cat": "depot", "tier": "neutral", "zone": 0, "small_only": False},
    16: {"name": "Central Depot North", "xy": (-1.5, 3.2),   "cat": "depot", "tier": "neutral", "zone": 0, "small_only": False},
    1:  {"name": "Farm F1",             "xy": (-3.8, 2.0),   "cat": "farm",  "tier": "low",     "zone": 1, "small_only": True},
    2:  {"name": "Farm F2",             "xy": (4.0, 2.5),    "cat": "farm",  "tier": "med",     "zone": 2, "small_only": False},
    3:  {"name": "Farm F3",             "xy": (-2.5, -2.5),  "cat": "farm",  "tier": "high",    "zone": 1, "small_only": True},
    4:  {"name": "Farm F4",             "xy": (2.5, -2.5),   "cat": "farm",  "tier": "med",     "zone": 2, "small_only": False},
    5:  {"name": "Farm F5",             "xy": (1.5, 3.2),    "cat": "farm",  "tier": "low",     "zone": 2, "small_only": False},
    6:  {"name": "Farm F6",             "xy": (-5.0, -1.5),  "cat": "farm",  "tier": "high",    "zone": 1, "small_only": False},
    7:  {"name": "Farm F7",             "xy": (-1.0, 1.5),   "cat": "farm",  "tier": "low",     "zone": 1, "small_only": True},
    8:  {"name": "Farm F8",             "xy": (1.0, 1.5),    "cat": "farm",  "tier": "low",     "zone": 2, "small_only": False},
    9:  {"name": "Farm F9",             "xy": (-4.0, 0.0),   "cat": "farm",  "tier": "high",    "zone": 1, "small_only": False},
    10: {"name": "Farm F10",            "xy": (4.0, 0.0),    "cat": "farm",  "tier": "med",     "zone": 2, "small_only": False},
    11: {"name": "Farm F11",            "xy": (-1.5, -1.5),  "cat": "farm",  "tier": "low",     "zone": 1, "small_only": True},
    12: {"name": "Farm F12",            "xy": (1.5, -1.5),   "cat": "farm",  "tier": "high",    "zone": 2, "small_only": False},
    # 10 corridor C&D wash stations (13..15, 17..23)
    13: {"name": "Wash W1",             "xy": (-2.0, -0.4),  "cat": "wash",  "tier": "neutral", "zone": 0, "small_only": False},
    14: {"name": "Wash W2",             "xy": (2.0, 0.4),    "cat": "wash",  "tier": "neutral", "zone": 0, "small_only": False},
    15: {"name": "Wash W3",             "xy": (-3.0, 1.0),   "cat": "wash",  "tier": "neutral", "zone": 0, "small_only": False},
    17: {"name": "Wash W4",             "xy": (3.0, -1.0),   "cat": "wash",  "tier": "neutral", "zone": 0, "small_only": False},
    18: {"name": "Wash W5",             "xy": (-3.6, -1.6),  "cat": "wash",  "tier": "neutral", "zone": 0, "small_only": False},
    19: {"name": "Wash W6",             "xy": (3.6, 1.6),    "cat": "wash",  "tier": "neutral", "zone": 0, "small_only": False},
    20: {"name": "Wash W7",             "xy": (-1.2, 2.4),   "cat": "wash",  "tier": "neutral", "zone": 0, "small_only": False},
    21: {"name": "Wash W8",             "xy": (1.2, -2.4),   "cat": "wash",  "tier": "neutral", "zone": 0, "small_only": False},
    22: {"name": "Wash W9",             "xy": (0.0, 1.6),    "cat": "wash",  "tier": "neutral", "zone": 0, "small_only": False},
    23: {"name": "Wash W10",            "xy": (0.0, -2.0),   "cat": "wash",  "tier": "neutral", "zone": 0, "small_only": False},
}

# Table 4.2 demands & time windows
TABLE_4_2 = {
    1:  (3, 0, 0, 0,  300),
    2:  (0, 1, 1, 10, 150),
    3:  (1, 0, 0, 0,  300),
    4:  (0, 3, 0, 30, 200),
    5:  (1, 0, 0, 0,  300),
    6:  (0, 2, 1, 0,  300),
    7:  (2, 0, 0, 0,  300),
    8:  (0, 1, 0, 0,  300),
    9:  (1, 0, 0, 0,  300),
    10: (0, 2, 1, 0,  300),
    11: (1, 0, 0, 0,  300),
    12: (0, 1, 1, 0,  300),
}


def build_tfn_and_crisp(nn: int, node_tiers: dict[int, str], alpha: float = 0.80) -> tuple[dict, dict]:
    S_L = [0.0] * nn; S_M = [0.0] * nn; S_R = [0.0] * nn
    GS_L = [0.0] * nn; GS_M = [0.0] * nn; GS_R = [0.0] * nn
    S_cr = [0.0] * nn; GS_cr = [0.0] * nn
    for nid, tier in node_tiers.items():
        if tier not in ("low", "med", "high"):
            continue
        S_L[nid], S_M[nid], S_R[nid] = TFN_TABLE_4_4["s"][tier]
        gL, gM, gR = TFN_TABLE_4_4["g"][tier]
        uL, uM, uR = TFN_TABLE_4_4["sus"][tier]
        GS_L[nid], GS_M[nid], GS_R[nid] = gL * uL, gM * uM, gR * uR
        S_cr[nid] = right_alpha_cut(TFN_TABLE_4_4["s"][tier], alpha)
        GS_cr[nid] = right_alpha_cut(TFN_TABLE_4_4["g"][tier], alpha) * right_alpha_cut(TFN_TABLE_4_4["sus"][tier], alpha)
    tfn = {
        "S_L": S_L, "S_M": S_M, "S_R": S_R,
        "GS_L": GS_L, "GS_M": GS_M, "GS_R": GS_R,
        "sc": float(TFN_TABLE_4_4["sc"]),
        "dH_L": float(TFN_TABLE_4_4["dH"][0]),
        "dH_M": float(TFN_TABLE_4_4["dH"][1]),
        "dH_R": float(TFN_TABLE_4_4["dH"][2]),
    }
    crisp = {
        "S": S_cr, "GS": GS_cr,
        "sc": float(TFN_TABLE_4_4["sc"]),
        "dH": right_alpha_cut(TFN_TABLE_4_4["dH"], alpha),
    }
    return tfn, crisp


def build_full_ch4_instance(q_small: int = 3, coord_scale: float = 5.0, alpha: float = 0.80) -> dict:
    nn = 24
    hor = 800
    ws_cap = 3
    wash_cost = 30
    wash_time = 20
    service_time = 10
    reload_time = 30
    lam = 0.005

    depots = [0, 16]
    farms = list(range(1, 13))
    wash_stations = [13, 14, 15, 17, 18, 19, 20, 21, 22, 23]
    fixed_active_ws = [13, 14, 15, 17]

    coords = {
        str(nid): [round(meta["xy"][0] * coord_scale, 3), round(meta["xy"][1] * coord_scale, 3)]
        for nid, meta in TABLE_4_1_NODES.items()
    }
    node_tiers = {nid: meta["tier"] for nid, meta in TABLE_4_1_NODES.items()}
    zones = [int(TABLE_4_1_NODES[i]["zone"]) for i in range(nn)]
    small_only_farms = [i for i in farms if TABLE_4_1_NODES[i]["small_only"]]
    high_farms = [i for i in farms if TABLE_4_1_NODES[i]["tier"] == "high"]

    qp = [0] * nn; qa = [0] * nn; qb = [0] * nn
    tw_a = [0] * nn; tw_b = [hor] * nn
    for f, (p, a, b, ta, tb) in TABLE_4_2.items():
        qp[f], qa[f], qb[f] = p, a, b
        tw_a[f], tw_b[f] = ta, tb

    dist = np.zeros((nn, nn), dtype=float)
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
            dist[i, j] = d
            d_int = int(d)
            CST[i][j] = d_int + (wash_cost if j in wash_set else 0)
            TT[i][j] = d_int
            DEC[i][j] = math.exp(-lam * d)

    # Table 4.3 heterogeneous 10-truck fleet (Q_small = 3 operational repair vs literal Q_small = 2)
    fleet = []
    for k in range(10):
        if k in (0, 3, 8):
            fleet.append({
                "truck_id": k, "vtype": 0, "category": "Internal_Small",
                "home_depot": 0, "q_piglet": q_small, "q_adult": q_small, "q_backhaul": q_small,
                "q_total": q_small, "allowed_small": True, "fixed_fee": 0, "max_trips": 5,
            })
        elif k in (1, 4, 6, 7):
            fleet.append({
                "truck_id": k, "vtype": 1, "category": "Internal_Large",
                "home_depot": 16, "q_piglet": 4, "q_adult": 4, "q_backhaul": 4,
                "q_total": 4, "allowed_small": False, "fixed_fee": 0, "max_trips": 5,
            })
        elif k in (2, 9):
            fleet.append({
                "truck_id": k, "vtype": 2, "category": "Outsourced",
                "home_depot": 16, "q_piglet": 6, "q_adult": 6, "q_backhaul": 6,
                "q_total": 6, "allowed_small": False, "fixed_fee": 2000, "max_trips": 5,
            })
        else:
            fleet.append({
                "truck_id": k, "vtype": 2, "category": "Outsourced",
                "home_depot": 0, "q_piglet": 6, "q_adult": 6, "q_backhaul": 6,
                "q_total": 6, "allowed_small": False, "fixed_fee": 2000, "max_trips": 5,
            })

    tfn_params, crisp_params = build_tfn_and_crisp(nn, node_tiers, alpha=alpha)
    return {
        "instance_id": "ch4_full_operational",
        "nn": nn,
        "depots": depots,
        "farms": farms,
        "wash_stations": wash_stations,
        "fixed_active_ws": fixed_active_ws,
        "hor": hor,
        "ws_cap": ws_cap,
        "w_max": 2,
        "c_max_cross": 2,
        "lambda_decay": lam,
        "wash_cost": wash_cost,
        "wash_time": wash_time,
        "service_time": service_time,
        "reload_time": reload_time,
        "coords": coords,
        "zones": zones,
        "small_only_farms": small_only_farms,
        "high_farms": high_farms,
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


def price_routes_for_class(
    inst: dict,
    active_ws: list[int],
    class_spec: dict,
    fuzzy_mode: int,
    alpha: float,
    dL: float,
    dR: float,
    beta: float,
    eps_max: float,
    c_max_cross: int,
    wcap: int = 2,
) -> tuple[list[dict], dict]:
    nn = int(inst["nn"])
    farms = list(inst["farms"])
    n_farms = len(farms)
    hor = int(inst["hor"])
    ws_cap = int(inst["ws_cap"])
    tau = [0] * nn
    for f in farms:
        tau[f] = int(inst["service_time"])
    for w in inst["wash_stations"]:
        tau[w] = int(inst["wash_time"])
    small_vec = [1 if i in set(inst["small_only_farms"]) else 0 for i in range(nn)]
    high_vec = [1 if i in set(inst["high_farms"]) else 0 for i in range(nn)]

    if fuzzy_mode < 0:
        cp = inst["crisp_params"]
        S_L = S_M = S_R = cp["S"]
        GS_L = GS_M = GS_R = cp["GS"]
        sc = float(cp["sc"])
        dH_L = dH_M = dH_R = float(cp["dH"])
    else:
        tp = inst["tfn_params"]
        S_L, S_M, S_R = tp["S_L"], tp["S_M"], tp["S_R"]
        GS_L, GS_M, GS_R = tp["GS_L"], tp["GS_M"], tp["GS_R"]
        sc = float(tp["sc"])
        dH_L, dH_M, dH_R = float(tp["dH_L"]), float(tp["dH_M"]), float(tp["dH_R"])

    lines = [
        (
            f"{nn} {n_farms} {class_spec['home_depot']} {hor} "
            f"{class_spec['q_piglet']} {class_spec['q_adult']} {class_spec['q_backhaul']} {class_spec['q_total']} "
            f"{1 if class_spec['allowed_small'] else 0} {class_spec['fixed_fee']} "
            f"{wcap} {ws_cap} {c_max_cross} 0 "
            f"{fuzzy_mode} {alpha} {dL} {dR} {beta} {eps_max} 1000000"
        ),
        f"{len(active_ws)} " + " ".join(map(str, active_ws)),
        " ".join(map(str, farms)),
    ]
    for arr in (
        inst["q_piglet"], inst["q_adult"], inst["q_backhaul"],
        inst["tw_a"], inst["tw_b"], tau, inst["zones"], small_vec, high_vec,
    ):
        lines.append(" ".join(map(str, arr)))
    for row in inst["CST"]:
        lines.append(" ".join(map(str, row)))
    for row in inst["TT"]:
        lines.append(" ".join(map(str, row)))
    for row in inst["DEC"]:
        lines.append(" ".join(f"{float(v):.10f}" for v in row))
    for vec in (S_L, S_M, S_R, GS_L, GS_M, GS_R):
        lines.append(" ".join(f"{float(v):.8f}" for v in vec))
    lines.append(f"{sc:.8f} {dH_L:.8f} {dH_M:.8f} {dH_R:.8f}")

    proc = subprocess.run([str(FULL_BIN)], input="\n".join(lines) + "\n", text=True, capture_output=True, check=True)
    ws_map = {w: idx for idx, w in enumerate(active_ws)}
    base = ws_cap + 1
    stats = {}
    routes = []
    for ln in proc.stdout.splitlines():
        p = ln.split()
        if not p:
            continue
        if p[0] == "STATS":
            stats = {
                "labels": int(p[1]), "raw_routes": int(p[2]), "sky_routes": int(p[3]),
                "pricing_ms": float(p[4]), "complete": int(p[5]),
            }
        elif p[0] == "ROUTE":
            wcode = int(p[3])
            wuse = []
            tmp = wcode
            for _ in range(len(active_ws)):
                wuse.append(tmp % base)
                tmp //= base
            plen = int(p[13])
            routes.append({
                "class_key": (class_spec["home_depot"], class_spec["vtype"]),
                "mask": int(p[2]),
                "wcode": wcode,
                "wuse": wuse,
                "cost": int(p[4]),
                "eff_om": float(p[5]),
                "omL": float(p[6]),
                "omM": float(p[7]),
                "omR": float(p[8]),
                "earliest_end": int(p[9]),
                "pure_dur": int(p[10]),
                "latest_dep": int(p[11]),
                "cross": int(p[12]),
                "path": [int(x) for x in p[14:14 + plen]],
            })
    return routes, stats


def pack_trips_to_trucks(
    routes: list[dict],
    truck_ids: list[int],
    max_trips: int,
    t_reload: int,
) -> list[dict] | None:
    """Exact backtracking assignment of selected routes to physical trucks respecting t_reload and max_trips."""
    if not routes:
        return []
    # Sort routes by earliest_end ascending (tightest first)
    ordered = sorted(routes, key=lambda r: (r["earliest_end"], r["latest_dep"]))
    n_k = len(truck_ids)
    if len(ordered) > n_k * max_trips:
        return None

    truck_avail = [0] * n_k
    truck_trips: list[list[dict]] = [[] for _ in range(n_k)]

    def dfs(idx: int) -> bool:
        if idx == len(ordered):
            return True
        r = ordered[idx]
        seen_state = set()
        for k in range(n_k):
            if len(truck_trips[k]) >= max_trips:
                continue
            t_dep = truck_avail[k]
            if t_dep > r["latest_dep"]:
                continue
            state_sig = (t_dep, len(truck_trips[k]))
            if state_sig in seen_state:
                continue
            seen_state.add(state_sig)
            old_avail = truck_avail[k]
            t_end = max(t_dep + r["pure_dur"], r["earliest_end"])
            truck_avail[k] = t_end + t_reload
            truck_trips[k].append(r)
            if dfs(idx + 1):
                return True
            truck_trips[k].pop()
            truck_avail[k] = old_avail
        return False

    if not dfs(0):
        return None
    out = []
    for k, tid in enumerate(truck_ids):
        if truck_trips[k]:
            out.append({"truck_id": tid, "trips": [r["path"] for r in truck_trips[k]]})
    return out


def solve_full_ch4_at_eps(
    inst: dict,
    active_ws: list[int],
    eps: float,
    fuzzy_mode: int = 0,
    alpha: float = 0.80,
    dL: float = 0.0,
    dR: float = 0.0,
    beta: float = 0.90,
    c_max_cross: int = 2,
    wcap: int = 2,
    prepriced: dict | None = None,
) -> dict | None:
    """Solve exact (G1)-(G9) Set-Partitioning MILP + exact multi-trip physical truck scheduler."""
    fleet = inst["fleet"]
    class_trucks: dict[tuple[int, int], list[int]] = {}
    class_specs: dict[tuple[int, int], dict] = {}
    for spec in fleet:
        ck = (int(spec["home_depot"]), int(spec["vtype"]))
        class_trucks.setdefault(ck, []).append(int(spec["truck_id"]))
        class_specs[ck] = spec

    t0 = time.perf_counter()
    all_routes: list[dict] = []
    total_labels = 0
    for ck, spec in sorted(class_specs.items()):
        if prepriced is not None and ck in prepriced:
            rs, st = prepriced[ck]
        else:
            rs, st = price_routes_for_class(
                inst, active_ws, spec, fuzzy_mode, alpha, dL, dR, beta, eps, c_max_cross, wcap=wcap
            )
            total_labels += st.get("labels", 0)
        for r in rs:
            if r["eff_om"] <= eps + 1e-9:
                all_routes.append(r)

    if not all_routes:
        return None

    nf = len(inst["farms"])
    n_ws = len(active_ws)
    hor = int(inst["hor"])
    ws_cap = int(inst["ws_cap"])
    t_reload = int(inst["reload_time"])
    class_max_trips = {ck: int(spec.get("max_trips", 5)) for ck, spec in class_specs.items()}

    def filter_cost_risk_skyline(routes_in: list[dict]) -> list[dict]:
        grp: dict[tuple, list[dict]] = {}
        for r in routes_in:
            grp.setdefault((r["class_key"], r["mask"], r["wcode"]), []).append(r)
        out: list[dict] = []
        for vec in grp.values():
            vec.sort(key=lambda r: (r["cost"], r["eff_om"], r["omR"], r["earliest_end"], -r["latest_dep"], r["pure_dur"]))
            kept: list[dict] = []
            for r in vec:
                dom = False
                for o in kept:
                    if o["cost"] <= r["cost"]:
                        if fuzzy_mode in (-1, 1) and o["eff_om"] <= r["eff_om"] + 1e-11:
                            dom = True; break
                        if fuzzy_mode in (0, 2):
                            if fuzzy_mode == 2 and beta < 0.5:
                                if o["omL"] <= r["omL"] + 1e-11 and o["omM"] <= r["omM"] + 1e-11:
                                    dom = True; break
                            elif o["omM"] <= r["omM"] + 1e-11 and o["omR"] <= r["omR"] + 1e-11:
                                dom = True; break
                if not dom:
                    kept.append(r)
            out.extend(kept)
        return out

    def filter_min_cost_skyline(routes_in: list[dict]) -> list[dict]:
        grp: dict[tuple, dict] = {}
        for r in routes_in:
            k = (r["class_key"], r["mask"], r["wcode"])
            cur = grp.get(k)
            if cur is None or (r["cost"], r["eff_om"], r["earliest_end"], -r["latest_dep"]) < (
                cur["cost"], cur["eff_om"], cur["earliest_end"], -cur["latest_dep"]
            ):
                grp[k] = r
        return list(grp.values())

    def make_result(chosen_routes: list[dict], truck_schedules: list[dict], pool_len: int) -> dict:
        omL = max(r["omL"] for r in chosen_routes)
        omM = max(r["omM"] for r in chosen_routes)
        omR = max(r["omR"] for r in chosen_routes)
        eff_om = _eval_fuzzy_eff_omega(omL, omM, omR, max(fuzzy_mode, -1), alpha=alpha, dL=dL, dR=dR, beta=beta)
        total_cost = sum(r["cost"] for r in chosen_routes)
        return {
            "total_cost": int(total_cost),
            "eff_om": float(eff_om),
            "omL": float(omL),
            "omM": float(omM),
            "omR": float(omR),
            "n_trips": len(chosen_routes),
            "n_trucks_used": len(truck_schedules),
            "outsourced_trips": sum(1 for r in chosen_routes if r["class_key"][1] == 2),
            "truck_schedules": truck_schedules,
            "elapsed_ms": (time.perf_counter() - t0) * 1000.0,
            "labels": total_labels,
            "n_sky_routes": pool_len,
        }

    def add_base_constraints(pool_routes: list[dict]) -> tuple[list[int], list[int], list[float], list[float], list[float], int] | None:
        rows: list[int] = []; cols: list[int] = []; vals: list[float] = []
        lhs: list[float] = []; rhs: list[float] = []; r_id = 0

        def add_r(entries: list[tuple[int, float]], lo: float, hi: float) -> None:
            nonlocal r_id
            for cl, vl in entries:
                rows.append(r_id); cols.append(cl); vals.append(vl)
            lhs.append(lo); rhs.append(hi); r_id += 1

        for f in range(nf):
            ent = [(k, 1.0) for k, r in enumerate(pool_routes) if (r["mask"] >> f) & 1]
            if not ent:
                return None
            add_r(ent, 1.0, 1.0)
        for s_idx in range(n_ws):
            ent = [(k, float(r["wuse"][s_idx])) for k, r in enumerate(pool_routes) if r["wuse"][s_idx] > 0]
            if ent:
                add_r(ent, -np.inf, float(ws_cap))
        for ck, tids in sorted(class_trucks.items()):
            ent = [(k, 1.0) for k, r in enumerate(pool_routes) if r["class_key"] == ck]
            if ent:
                add_r(ent, -np.inf, float(len(tids) * class_max_trips[ck]))
                ent_dur = [(k, float(r["pure_dur"] + t_reload)) for k, r in enumerate(pool_routes) if r["class_key"] == ck]
                add_r(ent_dur, -np.inf, float(len(tids) * (hor + t_reload)))
        return rows, cols, vals, lhs, rhs, r_id

    def solve_pure01_stage1(pool_routes: list[dict], max_cuts: int) -> tuple[str, dict | None]:
        nR = len(pool_routes)
        if nR == 0:
            return "infeasible", None
        base_mat = add_base_constraints(pool_routes)
        if base_mat is None:
            return "infeasible", None
        rows, cols, vals, lhs, rhs, r_id = base_mat
        c_vec = np.array([float(r["cost"]) for r in pool_routes], dtype=np.float64)
        integrality = np.ones(nR, dtype=np.int32)
        lb = np.zeros(nR, dtype=np.float64)
        ub = np.ones(nR, dtype=np.float64)

        saw_pack_fail = False
        saw_risk_clash = False
        for _ in range(max_cuts):
            mat = coo_matrix((vals, (rows, cols)), shape=(r_id, nR)).tocsc()
            res = milp(
                c_vec, integrality=integrality, bounds=Bounds(lb, ub),
                constraints=LinearConstraint(mat, lhs, rhs),
                options={"time_limit": 10.0, "mip_rel_gap": 0.0, "threads": 1},
            )
            if res.x is None:
                if saw_risk_clash:
                    return "risk_clash", None
                return ("packing_failed" if saw_pack_fail else "infeasible"), None
            chosen_idx = [k for k in range(nR) if res.x[k] > 0.5]
            chosen_routes = [pool_routes[k] for k in chosen_idx]

            omL = max(r["omL"] for r in chosen_routes)
            omM = max(r["omM"] for r in chosen_routes)
            omR = max(r["omR"] for r in chosen_routes)
            eff_om = _eval_fuzzy_eff_omega(omL, omM, omR, max(fuzzy_mode, -1), alpha=alpha, dL=dL, dR=dR, beta=beta)
            if eff_om > eps + 1e-6:
                saw_risk_clash = True
                return "risk_clash", None

            by_ck: dict[tuple[int, int], list[int]] = {}
            for k in chosen_idx:
                by_ck.setdefault(pool_routes[k]["class_key"], []).append(k)
            truck_schedules = []
            cut_added = False
            for ck, k_list in sorted(by_ck.items()):
                packed = pack_trips_to_trucks(
                    [pool_routes[k] for k in k_list], class_trucks[ck], class_max_trips[ck], t_reload
                )
                if packed is None:
                    for cl in k_list:
                        rows.append(r_id); cols.append(cl); vals.append(1.0)
                    lhs.append(-np.inf); rhs.append(float(len(k_list) - 1)); r_id += 1
                    cut_added = True
                    saw_pack_fail = True
                else:
                    truck_schedules.extend(packed)
            if not cut_added:
                return "ok", make_result(chosen_routes, truck_schedules, nR)
        return "packing_failed", None

    def solve_epigraph_pool(pool_routes: list[dict], cost_cap: int | None, tl: float, max_cuts: int) -> tuple[str, dict | None]:
        nR = len(pool_routes)
        if nR == 0:
            return "infeasible", None
        base_mat = add_base_constraints(pool_routes)
        if base_mat is None:
            return "infeasible", None
        rows, cols, vals, lhs, rhs, r_id = base_mat

        use_3var = (fuzzy_mode in (0, 2))
        idx_OmM = nR
        idx_OmR = nR + 1
        idx_Eff = nR + 2 if use_3var else nR
        nVars = nR + (3 if use_3var else 1)

        c_vec = np.zeros(nVars, dtype=np.float64)
        integrality = np.zeros(nVars, dtype=np.int32)
        lb = np.zeros(nVars, dtype=np.float64)
        ub = np.ones(nVars, dtype=np.float64)
        for k, r in enumerate(pool_routes):
            integrality[k] = 1
            if cost_cap is None:
                c_vec[k] = float(r["cost"])
        if use_3var:
            ub[idx_OmM] = 1000.0
            ub[idx_OmR] = 1000.0
        ub[idx_Eff] = float(eps)
        c_vec[idx_Eff] = 1.0 if cost_cap is not None else 0.0

        def add_r(entries: list[tuple[int, float]], lo: float, hi: float) -> None:
            nonlocal r_id
            for cl, vl in entries:
                rows.append(r_id); cols.append(cl); vals.append(vl)
            lhs.append(lo); rhs.append(hi); r_id += 1

        if cost_cap is not None:
            add_r([(k, float(r["cost"])) for k, r in enumerate(pool_routes)], -np.inf, float(cost_cap) + 0.5)

        if use_3var:
            for f in range(nf):
                entM = [(k, r["omM"]) for k, r in enumerate(pool_routes) if ((r["mask"] >> f) & 1) and r["omM"] > 0]
                if entM:
                    add_r(entM + [(idx_OmM, -1.0)], -np.inf, 0.0)
                key_hi = "omL" if (fuzzy_mode == 2 and beta < 0.5) else "omR"
                entR = [(k, r[key_hi]) for k, r in enumerate(pool_routes) if ((r["mask"] >> f) & 1) and r[key_hi] > 0]
                if entR:
                    add_r(entR + [(idx_OmR, -1.0)], -np.inf, 0.0)
            if fuzzy_mode == 0:
                add_r([(idx_OmM, alpha), (idx_OmR, 1.0 - alpha), (idx_Eff, -1.0)], 0.0, 0.0)
            elif beta >= 0.5:
                add_r([(idx_OmM, 2.0 - 2.0 * beta), (idx_OmR, 2.0 * beta - 1.0), (idx_Eff, -1.0)], 0.0, 0.0)
            else:
                add_r([(idx_OmR, 1.0 - 2.0 * beta), (idx_OmM, 2.0 * beta), (idx_Eff, -1.0)], 0.0, 0.0)
        else:
            for f in range(nf):
                ent = [(k, r["eff_om"]) for k, r in enumerate(pool_routes) if ((r["mask"] >> f) & 1) and r["eff_om"] > 0]
                if ent:
                    add_r(ent + [(idx_Eff, -1.0)], -np.inf, 0.0)

        saw_pack_fail = False
        for _ in range(max_cuts):
            mat = coo_matrix((vals, (rows, cols)), shape=(r_id, nVars)).tocsc()
            res = milp(
                c_vec, integrality=integrality, bounds=Bounds(lb, ub),
                constraints=LinearConstraint(mat, lhs, rhs),
                options={"time_limit": tl, "mip_rel_gap": 0.0, "threads": 1},
            )
            if res.x is None:
                return ("packing_failed" if saw_pack_fail else "infeasible"), None
            chosen_idx = [k for k in range(nR) if res.x[k] > 0.5]
            by_ck: dict[tuple[int, int], list[int]] = {}
            for k in chosen_idx:
                by_ck.setdefault(pool_routes[k]["class_key"], []).append(k)
            truck_schedules = []
            cut_added = False
            for ck, k_list in sorted(by_ck.items()):
                packed = pack_trips_to_trucks(
                    [pool_routes[k] for k in k_list], class_trucks[ck], class_max_trips[ck], t_reload
                )
                if packed is None:
                    add_r([(k, 1.0) for k in k_list], -np.inf, float(len(k_list) - 1))
                    cut_added = True
                    saw_pack_fail = True
                else:
                    truck_schedules.extend(packed)
            if not cut_added:
                return "ok", make_result([pool_routes[k] for k in chosen_idx], truck_schedules, nR)
        return "packing_failed", None

    sky_routes = filter_cost_risk_skyline(all_routes)
    min_cost_pool = filter_min_cost_skyline(sky_routes)

    st1, sol1 = solve_pure01_stage1(min_cost_pool, max_cuts=10)
    if st1 == "infeasible":
        return None
    if st1 != "ok":
        st_epi, sol_epi = solve_epigraph_pool(sky_routes, cost_cap=None, tl=5.0, max_cuts=5)
        if st_epi == "ok":
            sol1 = sol_epi
        elif st_epi == "infeasible":
            return None
        else:
            st_full, sol_full = solve_epigraph_pool(all_routes, cost_cap=None, tl=5.0, max_cuts=5)
            return sol_full if st_full == "ok" else None

    # Stage 2: optional risk tie-breaker at fixed optimal cost C*
    c_star = sol1["total_cost"]
    tie_pool = [r for r in sky_routes if r["cost"] <= c_star]
    st2, sol2 = solve_epigraph_pool(tie_pool, cost_cap=c_star, tl=2.0, max_cuts=3)
    if st2 == "ok" and sol2 is not None and sol2["total_cost"] == c_star and sol2["eff_om"] < sol1["eff_om"] - 1e-6:
        return sol2
    return sol1


def price_all_classes(
    inst: dict, active_ws: list[int], fuzzy_mode: int, alpha: float, dL: float, dR: float, beta: float,
    eps_max: float, c_max_cross: int,
) -> tuple[dict, int, float]:
    t0 = time.perf_counter()
    class_specs = {}
    for spec in inst["fleet"]:
        class_specs[(int(spec["home_depot"]), int(spec["vtype"]))] = spec
    prepriced = {}
    tot_lbl = 0
    for ck, spec in sorted(class_specs.items()):
        rs, st = price_routes_for_class(inst, active_ws, spec, fuzzy_mode, alpha, dL, dR, beta, eps_max, c_max_cross)
        prepriced[ck] = (rs, st)
        tot_lbl += st["labels"]
    return prepriced, tot_lbl, (time.perf_counter() - t0) * 1000.0


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workers", type=int, default=1)
    args = parser.parse_args()
    _ = args.workers

    ensure_native_binaries()
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)

    inst = build_full_ch4_instance(q_small=3, alpha=0.80)
    inst_path = DATA_DIR / "ch4_full_operational_instance.json"
    inst_path.write_text(json.dumps(inst, indent=2), encoding="utf-8")
    active_ws = list(inst["fixed_active_ws"])

    print("=== [Part A] Full Chapter 4 (G1)-(G9): Pre-Defuzz vs In-Solver Fuzzy ===", flush=True)
    part_a_configs = [
        ("post_alpha", 0, 0.00, 0.0, 0.0, 0.90, 0.00),
        ("post_alpha", 0, 0.50, 0.0, 0.0, 0.90, 0.50),
        ("post_alpha", 0, 0.80, 0.0, 0.0, 0.90, 0.80),
        ("post_alpha", 0, 1.00, 0.0, 0.0, 0.90, 1.00),
        ("credibility", 2, 0.80, 0.0, 0.0, 0.90, 0.20),
        ("three_cut", 1, 0.80, 5.0, 5.0, 0.90, 0.80),
    ]

    runs_rows: list[dict] = []
    part_a_rows: list[dict] = []
    for fam, fmode, alpha, dL, dR, beta, a_eq in part_a_configs:
        inst_c = build_full_ch4_instance(q_small=3, alpha=a_eq)
        pre_pool, pre_lbl, pre_p_ms = price_all_classes(inst_c, active_ws, -1, a_eq, 0.0, 0.0, 0.90, 150.0, 2)
        ins_pool, ins_lbl, ins_p_ms = price_all_classes(inst_c, active_ws, fmode, alpha, dL, dR, beta, 150.0, 2)
        param_str = f"alpha={alpha:.2f}" if fmode == 0 else (f"beta={beta:.2f}" if fmode == 2 else "dL=5,dR=5")

        for eps in (50.0, 35.0, 25.0, 20.0):
            s_pre = solve_full_ch4_at_eps(inst_c, active_ws, eps, -1, a_eq, 0.0, 0.0, 0.90, 2, prepriced=pre_pool)
            s_ins = solve_full_ch4_at_eps(inst_c, active_ws, eps, fmode, alpha, dL, dR, beta, 2, prepriced=ins_pool)

            true_eff_pre = None
            false_feas = False
            underest = None
            if s_pre is not None:
                rep_pre = validate_full_ch4_solution(
                    inst_c, s_pre["truck_schedules"], set(active_ws), eps, fuzzy_mode=-1, c_max_cross=2
                )
                assert rep_pre.feasible and int(rep_pre.total_cost) == s_pre["total_cost"], rep_pre
                rep_true = validate_full_ch4_solution(
                    inst_c, s_pre["truck_schedules"], set(active_ws), 1e9,
                    fuzzy_mode=fmode, alpha=alpha, dL=dL, dR=dR, beta=beta, c_max_cross=2,
                )
                assert rep_true.feasible, rep_true
                true_eff_pre = rep_true.omega
                underest = true_eff_pre - s_pre["eff_om"]
                false_feas = true_eff_pre > eps + 1e-6

            if s_ins is not None:
                rep_ins = validate_full_ch4_solution(
                    inst_c, s_ins["truck_schedules"], set(active_ws), eps,
                    fuzzy_mode=fmode, alpha=alpha, dL=dL, dR=dR, beta=beta, c_max_cross=2,
                )
                assert rep_ins.feasible and int(rep_ins.total_cost) == s_ins["total_cost"], rep_ins

            row = {
                "experiment": "PartA_Fuzzy_vs_PreDefuzz",
                "family": fam,
                "param": param_str,
                "eps": int(eps),
                "pre_feasible": s_pre is not None,
                "pre_cost": s_pre["total_cost"] if s_pre else "",
                "pre_claimed_om": round(s_pre["eff_om"], 3) if s_pre else "",
                "pre_true_eff_om": round(true_eff_pre, 3) if true_eff_pre is not None else "",
                "false_feasibility": false_feas,
                "underest_gap": round(underest, 3) if underest is not None else "",
                "ins_feasible": s_ins is not None,
                "ins_cost": s_ins["total_cost"] if s_ins else "",
                "ins_eff_om": round(s_ins["eff_om"], 3) if s_ins else "",
                "ins_tfn": f"[{s_ins['omL']:.2f}, {s_ins['omM']:.2f}, {s_ins['omR']:.2f}]" if s_ins else "",
                "ins_trips": s_ins["n_trips"] if s_ins else "",
                "ins_trucks": s_ins["n_trucks_used"] if s_ins else "",
                "ins_outsourced": s_ins["outsourced_trips"] if s_ins else "",
                "pre_labels": pre_lbl,
                "ins_labels": ins_lbl,
                "pre_price_ms": round(pre_p_ms, 1),
                "ins_price_ms": round(ins_p_ms, 1),
            }
            part_a_rows.append(row)
            runs_rows.append(row)
            print(
                f"  {fam:11s} {param_str:10s} eps={int(eps):2d} | "
                f"Pre: cost={str(row['pre_cost']):>4s} claim={str(row['pre_claimed_om']):>6s} true={str(row['pre_true_eff_om']):>6s} false={str(false_feas):5s} | "
                f"InSolv: cost={str(row['ins_cost']):>4s} om={str(row['ins_eff_om']):>6s} trips={row['ins_trips']} out={row['ins_outsourced']}",
                flush=True,
            )

    print("\n=== [Part B] Constraint-Group (G4)-(G8) Ablation on Full Ch4 Instance (alpha=0.80, In-Solver Fuzzy) ===", flush=True)
    ablation_cases = []

    # 1. Baseline Full (G1)-(G9)
    ablation_cases.append(("Full_G1_G9_Baseline", build_full_ch4_instance(q_small=3), 2))
    # 2. Tighter G6 Zone Crossing (c_max_cross = 1 and 0)
    ablation_cases.append(("G6_Cross_Max1", build_full_ch4_instance(q_small=3), 1))
    ablation_cases.append(("G6_Cross_Max0_Strict", build_full_ch4_instance(q_small=3), 0))
    # 3. G8 Single Depot Only (Depot 0 only) -> compare vs Multi-Depot
    inst_sd = build_full_ch4_instance(q_small=3)
    for sp in inst_sd["fleet"]:
        if sp["home_depot"] == 16:
            sp["home_depot"] = 0
    ablation_cases.append(("G8_SingleDepot_Only", inst_sd, 2))
    # 4. G8 Tight Internal Fleet (internal trucks 0,1,3,8 capped at max_trips=1 -> forces outsourced F_out=2000)
    inst_tight = build_full_ch4_instance(q_small=3)
    inst_tight["fleet"] = [sp for sp in inst_tight["fleet"] if sp["truck_id"] in (0, 1, 2, 3, 5, 8, 9)]
    for sp in inst_tight["fleet"]:
        if sp["truck_id"] in (0, 1, 3, 8):
            sp["max_trips"] = 1
    ablation_cases.append(("G8_Forced_Outsourced_Fout2000", inst_tight, 2))
    # 5. G5 Relaxed Time Windows [0, 800]
    inst_notw = build_full_ch4_instance(q_small=3)
    inst_notw["tw_a"] = [0] * inst_notw["nn"]
    inst_notw["tw_b"] = [800] * inst_notw["nn"]
    ablation_cases.append(("G5_TimeWindows_Relaxed", inst_notw, 2))
    # 6. G7 Road-Access Relaxed (V_small = empty)
    inst_nosm = build_full_ch4_instance(q_small=3)
    inst_nosm["small_only_farms"] = []
    ablation_cases.append(("G7_RoadAccess_Relaxed", inst_nosm, 2))
    # 7. Literal Table 4.3 Q_small = 2 Infeasibility Audit
    ablation_cases.append(("Table43_Literal_Qsmall2", build_full_ch4_instance(q_small=2), 2))

    part_b_rows: list[dict] = []
    for cname, cinst, cmc in ablation_cases:
        for eps in (50.0, 25.0):
            s = solve_full_ch4_at_eps(cinst, active_ws, eps, fuzzy_mode=0, alpha=0.80, c_max_cross=cmc)
            if s is not None:
                rep = validate_full_ch4_solution(
                    cinst, s["truck_schedules"], set(active_ws), eps,
                    fuzzy_mode=0, alpha=0.80, c_max_cross=cmc,
                )
                assert rep.feasible and int(rep.total_cost) == s["total_cost"], rep
            brow = {
                "case": cname,
                "c_max_cross": cmc,
                "eps": int(eps),
                "feasible": s is not None,
                "total_cost": s["total_cost"] if s else "",
                "eff_om": round(s["eff_om"], 3) if s else "",
                "n_trips": s["n_trips"] if s else "",
                "n_trucks": s["n_trucks_used"] if s else "",
                "outsourced_trips": s["outsourced_trips"] if s else "",
                "elapsed_ms": round(s["elapsed_ms"], 1) if s else "",
            }
            part_b_rows.append(brow)
            print(
                f"  {cname:30s} eps={int(eps):2d} | feas={str(brow['feasible']):5s} | "
                f"cost={str(brow['total_cost']):>5s} | om={str(brow['eff_om']):>6s} | "
                f"trips={brow['n_trips']} trucks={brow['n_trucks']} out={brow['outsourced_trips']}",
                flush=True,
            )

    csv_path = RESULTS_DIR / "full_ch4_g1_g9_runs.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(part_a_rows[0].keys()))
        w.writeheader()
        w.writerows(part_a_rows)

    md = [
        "# Full Chapter 4 Operational `(G1)–(G9)` BA-VRP Benchmark Report",
        "",
        "Generated by `run_full_ch4_benchmark.py` using `bavrp_full_ch4_bin` + HiGHS Set-Partitioning MILP + exact Savelsbergh multi-trip truck scheduler, independently certified via `validate_full_ch4_solution`.",
        "",
        "## Model Coverage Summary (`9/9` Chapter 4 Constraint Groups Implemented & Verified)",
        "",
        "- **G1–G3:** Fixed active stations `[13, 14, 15, 17]`, `ws_cap = 3`, `w_max = 2`, peak risk ceiling $\\Omega \\le \\varepsilon$, mandatory C&D wash & dirty-depot flag.",
        "- **G4:** 3-compartment loads `(piglet, adult, backhaul)` + total payload cap.",
        "- **G5:** Farm time windows `[a_i, b_i]` (`[10, 150]` for F2, `[30, 200]` for F4, `[0, 300]` others), stop durations (`10` min farm, `20` min wash), shift horizon `800` min.",
        "- **G6:** Biosecurity zone-crossing cap (`West <-> East <= C_max_cross`).",
        "- **G7:** Rural road-access restriction (`V_small = {1, 3, 7, 11}` restricted to Type 0 Small trucks).",
        "- **G8:** Multi-depot (`Depot 0` & `Depot 16`), heterogeneous 10-truck fleet (`Q_small = 3` operational repair; literal Table 4.3 `Q_small = 2` audited as infeasible for Farm 1 `q_piglet = 3`), multi-trip (`|T| <= 5`, `t_reload = 30` min), and gated outsourced fee `F_out = 2000`.",
        "- **G9:** Exact single visit per farm (`= 1`) and depot-to-depot flow conservation.",
        "",
        "## Part A — Pre-Defuzzification vs. In-Solver Fuzzy on Full `(G1)–(G9)` Model",
        "",
        "| Family | Param | $\\varepsilon$ | Pre Feas | Pre Cost | Pre Claimed $\\Omega$ | Pre True Eff. $\\Omega$ | False Feas? | In-Solver Cost | In-Solver Eff. $\\Omega$ | In-Solver TFN $[\\Omega_L, \\Omega_M, \\Omega_R]$ | Trips / Trucks / Outsourced |",
        "| :--- | :--- | :---: | :---: | ---: | ---: | ---: | :---: | ---: | ---: | :---: | :---: |",
    ]
    for r in part_a_rows:
        md.append(
            f"| `{r['family']}` | `{r['param']}` | {r['eps']} | `{r['pre_feasible']}` | {r['pre_cost'] or '—'} | "
            f"{r['pre_claimed_om'] or '—'} | {r['pre_true_eff_om'] or '—'} | `{r['false_feasibility']}` | "
            f"{r['ins_cost'] or '—'} | {r['ins_eff_om'] or '—'} | `{r['ins_tfn'] or '—'}` | "
            f"{r['ins_trips'] or '—'} / {r['ins_trucks'] or '—'} / {r['ins_outsourced'] if r['ins_outsourced'] != '' else '—'} |"
        )

    md.extend([
        "",
        "## Part B — Operational Constraint-Group `(G4)–(G8)` Ablation (`alpha = 0.80`, In-Solver Fuzzy)",
        "",
        "| Scenario / Ablation | $C_{\\max}^{\\text{cross}}$ | $\\varepsilon$ | Feasible | Total Cost | Eff. $\\Omega$ | Trips | Trucks | Outsourced Trips |",
        "| :--- | :---: | :---: | :---: | ---: | ---: | :---: | :---: | :---: |",
    ])
    for r in part_b_rows:
        md.append(
            f"| `{r['case']}` | {r['c_max_cross']} | {r['eps']} | `{r['feasible']}` | "
            f"{r['total_cost'] if r['total_cost'] != '' else 'INFEASIBLE'} | "
            f"{r['eff_om'] if r['eff_om'] != '' else '—'} | "
            f"{r['n_trips'] if r['n_trips'] != '' else '—'} | "
            f"{r['n_trucks'] if r['n_trucks'] != '' else '—'} | "
            f"{r['outsourced_trips'] if r['outsourced_trips'] != '' else '—'} |"
        )

    rep_path = RESULTS_DIR / "FULL_CH4_G1_G9_BENCHMARK_REPORT.md"
    rep_path.write_text("\n".join(md) + "\n", encoding="utf-8")
    print(f"\nWrote {inst_path}, {csv_path}, & {rep_path}", flush=True)


if __name__ == "__main__":
    main()
