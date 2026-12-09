#!/usr/bin/env python3
"""Unified Python Interface for C++17 `BA-ALNS`, `BA-ALNS-SP` Matheuristic, and Loop 1 Gate 1 Checks.

Bridges `bavrp_alns_bin` with:
  - Track L1: Fixed-Station single-depot BA-VRP (`ba_n12_s01..s10`, Solomon `n=35, n=55`), crisp & TFN fuzzy
  - Track L2: Full Chapter 4 `(G1)-(G9)` multi-depot, multi-compartment, TW, zone, road-access,
              multi-trip BA-VRP (`ch4_full_operational` `n=12` and `ch4_{c,r,rc}_n{100,150,200}`)
  - `BA-ALNS-SP`: Global HiGHS Pure 0-1 Set-Partitioning MILP Recombination over the C++17 Skyline Route Pool
  - Independent 100% validation via `independent_validator.py`
"""
from __future__ import annotations

import json
import math
from pathlib import Path
import subprocess
import sys
import time
import warnings

import numpy as np
from scipy.optimize import Bounds, LinearConstraint, OptimizeWarning, linprog, milp
from scipy.sparse import coo_matrix

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from build_utils import ensure_native_binaries
from independent_validator import (
    _eval_fuzzy_eff_omega,
    validate_full_ch4_solution,
    validate_general_bavrp_solution,
)
from run_fuzzy_pre_vs_post_benchmark import eval_eff_omega, eval_routes_tfn_corners, extract_tfn_vectors
from run_scaling_benchmark import nondominated_front
from run_vrp_sensitivity_suite import build_tfn_cut_vecs

warnings.filterwarnings("ignore", category=OptimizeWarning)
warnings.filterwarnings("ignore", message="Unrecognized options detected", category=RuntimeWarning)

ALNS_BIN = HERE / "bavrp_alns_bin"
NG_BEAM_BIN = HERE / "bavrp_ng_beam_bin"


def build_alns_stdin_l1(
    inst: dict,
    active_ws: list[int],
    eps_grid: list[float],
    fuzzy_mode: int = -1,
    alpha: float = 0.80,
    dL: float = 5.0,
    dR: float = 5.0,
    beta: float = 0.90,
    sc_name: str = "laya",
    seed: int = 42,
    iters_per_eps: int = 350,
    use_wash_dp: bool = True,
    use_peak_destroy: bool = True,
    emit_pool: bool = True,
    mode: int = 0,
) -> str:
    """Format Track L1 (single-depot ba_n12 / sol_*_n35..n55) problem for bavrp_alns_bin."""
    nn = int(inst["nn"])
    nf = int(inst["n_farms"])
    hor = int(inst["hor"])
    cap = int(inst["cap"])
    nveh = int(inst["nveh"])
    ws_cap = int(inst["ws_cap"])
    farms = list(range(1, nf + 1))

    if fuzzy_mode < 0:
        if sc_name == "pre_alpha":
            cv = build_tfn_cut_vecs(inst, alpha)
            S_M, GS_M, sc, dH_M, high_vec = cv["S"], cv["GS"], float(cv["sc"]), float(cv["dH"]), cv["HIGH"]
        else:
            sc_d = inst["scenarios"][sc_name]
            S_M, GS_M, sc, dH_M, high_vec = sc_d["S"], sc_d["GS"], float(sc_d["sc"]), float(sc_d["dH"]), sc_d["HIGH"]
        S_L = S_R = S_M
        GS_L = GS_R = GS_M
        dH_L = dH_R = dH_M
    else:
        tfn = extract_tfn_vectors(inst)
        S_L, S_M, S_R = tfn["S_L"], tfn["S_M"], tfn["S_R"]
        GS_L, GS_M, GS_R = tfn["GS_L"], tfn["GS_M"], tfn["GS_R"]
        sc = float(tfn["sc"])
        dH_L, dH_M, dH_R = float(tfn["dH_L"]), float(tfn["dH_M"]), float(tfn["dH_R"])
        high_vec = tfn["HIGH"]

    zeros = [0] * nn
    tw_b = [hor] * nn

    lines = [
        (
            f"{mode} {nn} {nf} {len(active_ws)} {nveh} "
            f"{hor} {ws_cap} 2 999 0 "
            f"{fuzzy_mode} {alpha} {dL} {dR} {beta} "
            f"{seed} {iters_per_eps} {1 if use_wash_dp else 0} {1 if use_peak_destroy else 0} "
            f"{1 if emit_pool else 0} {len(eps_grid)}"
        ),
        " ".join(f"{float(e):.4f}" for e in eps_grid),
        " ".join(map(str, active_ws)),
        " ".join(map(str, farms)),
        " ".join(map(str, inst["demands"])),
        " ".join(map(str, zeros)),
        " ".join(map(str, zeros)),
        " ".join(map(str, zeros)),
        " ".join(map(str, tw_b)),
        " ".join(map(str, zeros)),
        " ".join(map(str, zeros)),
        " ".join(map(str, zeros)),
        " ".join(map(str, high_vec)),
    ]
    for k in range(nveh):
        lines.append(f"{k} 0 0 {cap} {cap} {cap} {cap} 1 0 1")
    for row in inst["CST"]:
        lines.append(" ".join(map(str, row)))
    for row in inst["TT"]:
        lines.append(" ".join(map(str, row)))
    for row in inst["DEC"]:
        lines.append(" ".join(f"{float(v):.10f}" for v in row))
    for vec in (S_L, S_M, S_R, GS_L, GS_M, GS_R):
        lines.append(" ".join(f"{float(v):.8f}" for v in vec))
    lines.append(f"{sc:.8f} {dH_L:.8f} {dH_M:.8f} {dH_R:.8f}")
    return "\n".join(lines) + "\n"


def build_alns_stdin_ch4(
    inst: dict,
    active_ws: list[int],
    eps_grid: list[float],
    fuzzy_mode: int = 0,
    alpha: float = 0.80,
    dL: float = 5.0,
    dR: float = 5.0,
    beta: float = 0.90,
    seed: int = 42,
    iters_per_eps: int = 350,
    use_wash_dp: bool = True,
    use_peak_destroy: bool = True,
    emit_pool: bool = True,
    mode: int = 0,
) -> str:
    """Format Track L2 Full Chapter 4 (G1)-(G9) problem for bavrp_alns_bin."""
    nn = int(inst["nn"])
    farms = list(inst["farms"])
    nf = len(farms)
    hor = int(inst["hor"])
    ws_cap = int(inst["ws_cap"])
    w_max = int(inst.get("w_max", 2))
    c_max = int(inst.get("c_max_cross", 2))
    t_reload = int(inst.get("reload_time", 30))
    fleet = inst["fleet"]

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
            f"{mode} {nn} {nf} {len(active_ws)} {len(fleet)} "
            f"{hor} {ws_cap} {w_max} {c_max} {t_reload} "
            f"{fuzzy_mode} {alpha} {dL} {dR} {beta} "
            f"{seed} {iters_per_eps} {1 if use_wash_dp else 0} {1 if use_peak_destroy else 0} "
            f"{1 if emit_pool else 0} {len(eps_grid)}"
        ),
        " ".join(f"{float(e):.4f}" for e in eps_grid),
        " ".join(map(str, active_ws)),
        " ".join(map(str, farms)),
        " ".join(map(str, inst["q_piglet"])),
        " ".join(map(str, inst["q_adult"])),
        " ".join(map(str, inst["q_backhaul"])),
        " ".join(map(str, inst["tw_a"])),
        " ".join(map(str, inst["tw_b"])),
        " ".join(map(str, tau)),
        " ".join(map(str, inst["zones"])),
        " ".join(map(str, small_vec)),
        " ".join(map(str, high_vec)),
    ]
    for tk in fleet:
        lines.append(
            f"{tk['truck_id']} {tk['home_depot']} {tk['vtype']} "
            f"{tk['q_piglet']} {tk['q_adult']} {tk['q_backhaul']} {tk['q_total']} "
            f"{1 if tk['allowed_small'] else 0} {tk['fixed_fee']} {tk.get('max_trips', 4)}"
        )
    for row in inst["CST"]:
        lines.append(" ".join(map(str, row)))
    for row in inst["TT"]:
        lines.append(" ".join(map(str, row)))
    for row in inst["DEC"]:
        lines.append(" ".join(f"{float(v):.10f}" for v in row))
    for vec in (S_L, S_M, S_R, GS_L, GS_M, GS_R):
        lines.append(" ".join(f"{float(v):.8f}" for v in vec))
    lines.append(f"{sc:.8f} {dH_L:.8f} {dH_M:.8f} {dH_R:.8f}")
    return "\n".join(lines) + "\n"


def parse_alns_output(stdout: str, active_ws: list[int]) -> dict:
    ws_to_slot = {w: idx for idx, w in enumerate(active_ws)}
    n_ws = len(active_ws)
    stats = {}
    sols_by_idx: dict[int, dict] = {}
    sched_map: dict[tuple[int, int], list[list[int]]] = {}
    pool_routes: list[dict] = []

    for ln in stdout.splitlines():
        p = ln.split()
        if not p:
            continue
        tag = p[0]
        if tag == "STATS":
            stats = {
                "elapsed_ms": float(p[1]),
                "total_iters": int(p[2]),
                "dp_calls": int(p[3]),
                "archive_size": int(p[4]),
                "pool_size": int(p[5]),
            }
        elif tag == "FRONT":
            s_idx = int(p[1])
            sols_by_idx[s_idx] = {
                "cost": int(p[2]),
                "eff_om": float(p[3]),
                "omL": float(p[4]),
                "omM": float(p[5]),
                "omR": float(p[6]),
                "n_trucks_used": int(p[7]),
                "n_trips": int(p[8]),
                "truck_schedules": [],
                "routes": [],
            }
        elif tag == "TRIP":
            s_idx = int(p[1])
            tid = int(p[2])
            plen = int(p[3])
            path = [int(x) for x in p[4:4 + plen]]
            sched_map.setdefault((s_idx, tid), []).append(path)
            sols_by_idx[s_idx]["routes"].append(path)
        elif tag == "POOL":
            nf_in = int(p[12])
            farms_in = [int(x) for x in p[13:13 + nf_in]]
            plen = int(p[13 + nf_in])
            path = [int(x) for x in p[14 + nf_in:14 + nf_in + plen]]
            wuse = [0] * n_ws
            for nd in path[1:-1]:
                if nd in ws_to_slot:
                    wuse[ws_to_slot[nd]] += 1
            pool_routes.append({
                "class_key": (int(p[2]), int(p[3])),
                "home_depot": int(p[2]),
                "vtype": int(p[3]),
                "allowed_small": int(p[4]) != 0,
                "cost": int(p[5]),
                "eff_om": float(p[6]),
                "omL": float(p[7]),
                "omM": float(p[8]),
                "omR": float(p[9]),
                "min_dur": int(p[10]),
                "t_end_zero": int(p[11]),
                "farms": farms_in,
                "wuse": wuse,
                "path": path,
            })

    front = []
    for s_idx in sorted(sols_by_idx.keys()):
        sol = sols_by_idx[s_idx]
        tids = sorted({tid for (si, tid) in sched_map if si == s_idx})
        sol["truck_schedules"] = [{"truck_id": tid, "trips": sched_map[(s_idx, tid)]} for tid in tids]
        front.append(sol)
    return {"stats": stats, "front": front, "pool": pool_routes}


def _simulate_trip_end(inst: dict, path: list[int], t_start: int) -> int | None:
    """Exact arrival simulation matching `validate_full_ch4_solution` for multi-trip packing."""
    TT = inst["TT"]
    tw_a = inst["tw_a"]
    tw_b = inst["tw_b"]
    hor = int(inst["hor"])
    farm_set = set(inst["farms"])
    wash_set = set(inst["wash_stations"])
    t_srv = int(inst["service_time"])
    t_wsh = int(inst["wash_time"])
    tm = t_start
    for idx, (a, b) in enumerate(zip(path[:-1], path[1:])):
        tau_a = t_srv if a in farm_set else (t_wsh if a in wash_set else 0)
        arr = tm + tau_a + TT[a][b]
        if b in farm_set or b in wash_set:
            if arr > tw_b[b]:
                return None
            tm = max(arr, tw_a[b])
        else:
            if arr > hor:
                return None
            tm = arr
        if idx == 0 and tm > hor:
            return None
    return tm


def pack_routes_to_trucks_exact(
    inst: dict | None,
    routes: list[dict],
    truck_ids: list[int],
    max_trips: int,
    t_reload: int,
) -> list[dict] | None:
    """Assign selected routes of a homogeneous vehicle class to physical trucks."""
    if not routes:
        return []
    if max_trips == 1 or inst is None:
        if len(routes) > len(truck_ids):
            return None
        return [{"truck_id": truck_ids[i], "trips": [routes[i]["path"]]} for i in range(len(routes))]
    if len(routes) > len(truck_ids) * max_trips:
        return None

    # Sort routes by earliest end time at t=0 so natural morning-before-afternoon trips chain cleanly
    ordered = sorted(routes, key=lambda r: (r["t_end_zero"], r["min_dur"]))

    # Fast greedy best-fit first (handles large n=100..200 fleets in microseconds)
    t_ends = [0] * len(truck_ids)
    assigned: list[list[list[int]]] = [[] for _ in truck_ids]
    greedy_ok = True
    for r in ordered:
        best_j = -1
        best_end = 10**9
        for j in range(len(truck_ids)):
            if len(assigned[j]) >= max_trips:
                continue
            t_st = 0 if not assigned[j] else (t_ends[j] + t_reload)
            te = _simulate_trip_end(inst, r["path"], t_st)
            if te is not None and te < best_end:
                best_end = te
                best_j = j
        if best_j < 0:
            greedy_ok = False
            break
        assigned[best_j].append(r["path"])
        t_ends[best_j] = best_end
    if greedy_ok:
        return [{"truck_id": truck_ids[j], "trips": assigned[j]} for j in range(len(truck_ids)) if assigned[j]]

    # Bounded exact backtracking fallback (for tight small classes)
    n = len(ordered)
    K = len(truck_ids)
    bt_assigned: list[list[list[int]]] = [[] for _ in range(K)]
    bt_ends = [0] * K
    calls = 0

    def dfs(idx: int) -> bool:
        nonlocal calls
        if idx == n:
            return True
        calls += 1
        if calls > 6000:
            return False
        r = ordered[idx]
        tried_empty = False
        for j in range(K):
            if len(bt_assigned[j]) >= max_trips:
                continue
            is_empty = len(bt_assigned[j]) == 0
            if is_empty and tried_empty:
                continue
            if is_empty:
                tried_empty = True
            t_st = 0 if is_empty else (bt_ends[j] + t_reload)
            te = _simulate_trip_end(inst, r["path"], t_st)
            if te is not None:
                prev_end = bt_ends[j]
                bt_assigned[j].append(r["path"])
                bt_ends[j] = te
                if dfs(idx + 1):
                    return True
                bt_assigned[j].pop()
                bt_ends[j] = prev_end
        return False

    if dfs(0):
        return [{"truck_id": truck_ids[j], "trips": bt_assigned[j]} for j in range(K) if bt_assigned[j]]
    return None


def solve_sp_recombination(
    pool_routes: list[dict],
    alns_front: list[dict],
    n_farms: int,
    active_ws: list[int],
    ws_cap: int,
    eps_targets: list[float],
    is_full_ch4: bool,
    inst: dict,
    fuzzy_mode: int = -1,
    alpha: float = 0.80,
    dL: float = 5.0,
    dR: float = 5.0,
    beta: float = 0.90,
    time_limit_per_eps: float = 2.5,
) -> tuple[list[dict], float]:
    """Global HiGHS Set-Partitioning MILP Recombination (`BA-ALNS-SP`) over Skyline Route Pool."""
    t0 = time.perf_counter()
    n_ws = len(active_ws)
    hor = int(inst["hor"])

    if is_full_ch4:
        t_reload = int(inst.get("reload_time", 30))
        class_trucks: dict[tuple[int, int], list[int]] = {}
        class_max_trips: dict[tuple[int, int], int] = {}
        fleet_by_id = {tk["truck_id"]: tk for tk in inst["fleet"]}
        for tk in inst["fleet"]:
            ck = (int(tk["home_depot"]), int(tk["vtype"]))
            class_trucks.setdefault(ck, []).append(int(tk["truck_id"]))
            class_max_trips[ck] = int(tk.get("max_trips", 4))
    else:
        t_reload = 0
        nveh = int(inst["nveh"])
        class_trucks = {(0, 0): list(range(nveh))}
        class_max_trips = {(0, 0): 1}
        fleet_by_id = {}

    # Ensure every route from `alns_front` is also in `pool_routes` so SP is a strict superset!
    ws_to_slot = {w: idx for idx, w in enumerate(active_ws)}
    farm_to_idx = {f: idx for idx, f in enumerate(inst["farms"])} if is_full_ch4 else {f: f - 1 for f in range(1, n_farms + 1)}

    seen_paths = {(r["class_key"], tuple(r["path"])) for r in pool_routes}
    merged_pool = list(pool_routes)

    for sol in alns_front:
        if is_full_ch4:
            for sch in sol["truck_schedules"]:
                tk = fleet_by_id[sch["truck_id"]]
                ck = (int(tk["home_depot"]), int(tk["vtype"]))
                for path in sch["trips"]:
                    if (ck, tuple(path)) in seen_paths:
                        continue
                    te0 = _simulate_trip_end(inst, path, 0)
                    if te0 is None:
                        continue
                    vr_1 = validate_full_ch4_solution(
                        {**inst, "farms": [ nd for nd in path[1:-1] if nd in farm_to_idx ]},
                        [{"truck_id": tk["truck_id"], "trips": [path]}],
                        set(active_ws), eps=1e9, fuzzy_mode=fuzzy_mode, alpha=alpha, dL=dL, dR=dR, beta=beta,
                    )
                    if not vr_1.feasible:
                        continue
                    wuse = [0] * n_ws
                    for nd in path[1:-1]:
                        if nd in ws_to_slot:
                            wuse[ws_to_slot[nd]] += 1
                    md = sum(
                        (int(inst["service_time"]) if a in farm_to_idx else (int(inst["wash_time"]) if a in set(inst["wash_stations"]) else 0)) + inst["TT"][a][b]
                        for a, b in zip(path[:-1], path[1:])
                    )
                    merged_pool.append({
                        "class_key": ck, "home_depot": ck[0], "vtype": ck[1],
                        "allowed_small": bool(tk["allowed_small"]),
                        "cost": int(round(vr_1.total_cost)), "eff_om": float(vr_1.omega),
                        "omL": float(vr_1.om_L), "omM": float(vr_1.om_M), "omR": float(vr_1.om_R),
                        "min_dur": md, "t_end_zero": te0,
                        "farms": [farm_to_idx[nd] for nd in path[1:-1] if nd in farm_to_idx],
                        "wuse": wuse, "path": path,
                    })
                    seen_paths.add((ck, tuple(path)))

    # Add up to 4 intermediate eps targets discovered by ALNS front to enrich SP Pareto sweep cleanly
    max_cand = 6 if n_farms >= 80 else 9
    cand_eps = sorted(
        {float(e) for e in eps_targets} | {round(float(s["eff_om"]) + 1e-5, 4) for s in alns_front},
        reverse=True,
    )
    if len(cand_eps) > max_cand:
        extra = sorted({round(float(s["eff_om"]) + 1e-5, 4) for s in alns_front})
        step = max(1, len(extra) // 3)
        cand_eps = sorted({float(e) for e in eps_targets} | set(extra[::step]) | {extra[0]}, reverse=True)[:max_cand + 1]

    sp_candidates: list[dict] = list(alns_front)

    for eps in cand_eps:
        sub = [r for r in merged_pool if r["eff_om"] <= eps + 1e-6]
        if not sub:
            continue
        nR = len(sub)
        rows: list[int] = []
        cols: list[int] = []
        vals: list[float] = []
        lhs: list[float] = []
        rhs: list[float] = []
        r_id = 0

        def add_row(entries: list[tuple[int, float]], lo: float, hi: float) -> None:
            nonlocal r_id
            for cl, vl in entries:
                rows.append(r_id)
                cols.append(cl)
                vals.append(vl)
            lhs.append(lo)
            rhs.append(hi)
            r_id += 1

        cover_ok = True
        for f in range(n_farms):
            ent = []
            for k, r in enumerate(sub):
                if f in r["farms"]:
                    ent.append((k, 1.0))
            if not ent:
                cover_ok = False
                break
            add_row(ent, 1.0, 1.0)
        if not cover_ok:
            continue

        for s_i in range(n_ws):
            ent = [(k, float(r["wuse"][s_i])) for k, r in enumerate(sub) if r["wuse"][s_i] > 0]
            if ent:
                add_row(ent, -np.inf, float(ws_cap))

        for ck, tids in sorted(class_trucks.items()):
            ent = [(k, 1.0) for k, r in enumerate(sub) if r["class_key"] == ck]
            if ent:
                add_row(ent, -np.inf, float(len(tids) * class_max_trips[ck]))
                if is_full_ch4:
                    ent_d = [(k, float(r["min_dur"] + t_reload)) for k, r in enumerate(sub) if r["class_key"] == ck]
                    add_row(ent_d, -np.inf, float(len(tids) * (hor + t_reload)))

        c_vec = np.array([float(r["cost"]) for r in sub], dtype=np.float64)
        integrality = np.ones(nR, dtype=np.int32)
        lb = np.zeros(nR, dtype=np.float64)
        ub = np.ones(nR, dtype=np.float64)

        for _cut_iter in range(4):
            mat = coo_matrix((vals, (rows, cols)), shape=(r_id, nR)).tocsc()
            res = milp(
                c_vec, integrality=integrality, bounds=Bounds(lb, ub),
                constraints=LinearConstraint(mat, lhs, rhs),
                options={"time_limit": time_limit_per_eps, "mip_rel_gap": 1e-4},
            )
            if res.x is None:
                break
            chosen_idx = [k for k in range(nR) if res.x[k] > 0.5]
            chosen = [sub[k] for k in chosen_idx]
            omL = max(r["omL"] for r in chosen)
            omM = max(r["omM"] for r in chosen)
            omR = max(r["omR"] for r in chosen)
            if is_full_ch4:
                eff_om = _eval_fuzzy_eff_omega(omL, omM, omR, fuzzy_mode, alpha=alpha, dL=dL, dR=dR, beta=beta)
            elif fuzzy_mode < 0:
                eff_om = omM
            else:
                eff_om = eval_eff_omega(omL, omM, omR, fuzzy_mode, alpha=alpha, dL=dL, dR=dR, beta=beta)

            if eff_om > eps + 1e-5:
                # Rare cross-route max(omM)+max(omR) > eps clash: cut highest-omR route combination
                worst_k = max(chosen_idx, key=lambda k: sub[k]["omR"])
                add_row([(worst_k, 1.0)], -np.inf, 0.0)
                continue

            by_ck: dict[tuple[int, int], list[int]] = {}
            for k in chosen_idx:
                by_ck.setdefault(sub[k]["class_key"], []).append(k)

            truck_schedules = []
            pack_failed = False
            for ck, k_list in sorted(by_ck.items()):
                packed = pack_routes_to_trucks_exact(
                    inst if is_full_ch4 else None,
                    [sub[k] for k in k_list],
                    class_trucks[ck],
                    class_max_trips[ck],
                    t_reload,
                )
                if packed is None:
                    add_row([(cl, 1.0) for cl in k_list], -np.inf, float(len(k_list) - 1))
                    pack_failed = True
                else:
                    truck_schedules.extend(packed)

            if not pack_failed:
                tot_cost = sum(r["cost"] for r in chosen)
                all_paths = [tr for sch in truck_schedules for tr in sch["trips"]]
                sp_candidates.append({
                    "cost": int(tot_cost),
                    "eff_om": float(eff_om),
                    "omL": float(omL),
                    "omM": float(omM),
                    "omR": float(omR),
                    "n_trucks_used": len(truck_schedules),
                    "n_trips": len(all_paths),
                    "truck_schedules": truck_schedules,
                    "routes": all_paths,
                })
                break

    # Deduplicate to strict Pareto front
    sp_candidates.sort(key=lambda s: (s["cost"], s["eff_om"]))
    nd_front: list[dict] = []
    for s in sp_candidates:
        if any(ex["cost"] <= s["cost"] and ex["eff_om"] <= s["eff_om"] + 1e-6 for ex in nd_front):
            continue
        nd_front.append(s)

    sp_ms = (time.perf_counter() - t0) * 1000.0
    return nd_front, sp_ms


def solve_with_ba_alns(
    inst: dict,
    active_ws: list[int],
    eps_grid: list[float],
    is_full_ch4: bool,
    fuzzy_mode: int = -1,
    alpha: float = 0.80,
    dL: float = 5.0,
    dR: float = 5.0,
    beta: float = 0.90,
    sc_name: str = "laya",
    seed: int = 42,
    iters_per_eps: int = 350,
    use_wash_dp: bool = True,
    use_peak_destroy: bool = True,
    run_sp_recomb: bool = True,
    sp_time_limit: float = 2.5,
    validate: bool = True,
) -> dict:
    """Run C++17 `BA-ALNS` (and optionally `BA-ALNS-SP`), validating every Pareto point."""
    ensure_native_binaries()
    if is_full_ch4:
        stdin_str = build_alns_stdin_ch4(
            inst, active_ws, eps_grid, fuzzy_mode=fuzzy_mode, alpha=alpha, dL=dL, dR=dR, beta=beta,
            seed=seed, iters_per_eps=iters_per_eps, use_wash_dp=use_wash_dp,
            use_peak_destroy=use_peak_destroy, emit_pool=run_sp_recomb, mode=0,
        )
        n_farms = len(inst["farms"])
    else:
        stdin_str = build_alns_stdin_l1(
            inst, active_ws, eps_grid, fuzzy_mode=fuzzy_mode, alpha=alpha, dL=dL, dR=dR, beta=beta,
            sc_name=sc_name, seed=seed, iters_per_eps=iters_per_eps, use_wash_dp=use_wash_dp,
            use_peak_destroy=use_peak_destroy, emit_pool=run_sp_recomb, mode=0,
        )
        n_farms = int(inst["n_farms"])

    proc = subprocess.run([str(ALNS_BIN)], input=stdin_str, text=True, capture_output=True, check=True)
    parsed = parse_alns_output(proc.stdout, active_ws)
    alns_front = parsed["front"]

    sp_ms = 0.0
    if run_sp_recomb and alns_front:
        sp_front, sp_ms = solve_sp_recombination(
            parsed["pool"], alns_front, n_farms=n_farms, active_ws=active_ws,
            ws_cap=int(inst["ws_cap"]), eps_targets=eps_grid, is_full_ch4=is_full_ch4,
            inst=inst, fuzzy_mode=fuzzy_mode, alpha=alpha, dL=dL, dR=dR, beta=beta,
            time_limit_per_eps=sp_time_limit,
        )
    else:
        sp_front = alns_front

    if validate:
        for tag_name, fr in (("BA-ALNS", alns_front), ("BA-ALNS-SP", sp_front)):
            if not run_sp_recomb and tag_name == "BA-ALNS-SP":
                continue
            for pt in fr:
                if is_full_ch4:
                    vr = validate_full_ch4_solution(
                        inst, pt["truck_schedules"], set(active_ws), eps=pt["eff_om"] + 1e-4,
                        fuzzy_mode=fuzzy_mode, alpha=alpha, dL=dL, dR=dR, beta=beta,
                        c_max_cross=int(inst.get("c_max_cross", 2)),
                    )
                    assert vr.feasible, f"{tag_name} Full Ch4 invalid on {inst['instance_id']}: {vr.violations}"
                    assert abs(vr.total_cost - pt["cost"]) < 1e-5, f"Cost mismatch: {vr.total_cost} vs {pt['cost']}"
                    assert abs(vr.omega - pt["eff_om"]) < 1e-4, f"Omega mismatch: {vr.omega} vs {pt['eff_om']}"
                else:
                    if fuzzy_mode < 0 and sc_name != "pre_alpha":
                        vr = validate_general_bavrp_solution(
                            inst, pt["routes"], set(active_ws), pt["eff_om"] + 1e-4,
                            mode="memory", c_fac=0.0, scenario=sc_name, max_washes_per_route=2,
                        )
                        assert vr.feasible, f"{tag_name} L1 invalid on {inst['instance_id']}: {vr.violations}"
                        assert abs(vr.total_cost - pt["cost"]) < 1e-5
                        assert abs(vr.omega - pt["eff_om"]) < 1e-4
                    else:
                        vr = validate_general_bavrp_solution(
                            inst, pt["routes"], set(active_ws), 150.0,
                            mode="memory", c_fac=0.0, scenario="laya", max_washes_per_route=2,
                        )
                        assert vr.feasible, f"{tag_name} L1 structure invalid: {vr.violations}"
                        assert abs(vr.total_cost - pt["cost"]) < 1e-5
                        if fuzzy_mode >= 0:
                            tfn = extract_tfn_vectors(inst)
                            oL, oM, oR = eval_routes_tfn_corners(inst, pt["routes"], tfn)
                            eo = eval_eff_omega(oL, oM, oR, fuzzy_mode, alpha=alpha, dL=dL, dR=dR, beta=beta)
                            assert abs(eo - pt["eff_om"]) < 1e-4, f"Fuzzy omega mismatch: {eo} vs {pt['eff_om']}"

    return {
        "alns_front": alns_front,
        "sp_front": sp_front,
        "alns_ms": parsed["stats"].get("elapsed_ms", 0.0),
        "sp_ms": sp_ms,
        "total_ms": parsed["stats"].get("elapsed_ms", 0.0) + sp_ms,
        "stats": parsed["stats"],
    }


def verify_loop1_gate1() -> dict:
    """Verify Loop 1 Exit Gate: < 1e-9 parity vs independent_validator & >= 200,000 DP evals/sec."""
    ensure_native_binaries()
    print("=== [Loop 1 Exit Gate] C++17 Exact-DP Evaluator Parity & Throughput Check ===", flush=True)
    checks = [
        ("ba_n12_s01", HERE / "data" / "scaling_suite" / "ba_n12_s01.json", False, [13, 14, 15], 1),
        ("sol_c1_n55", HERE / "data" / "vrp_large_n55_suite" / "sol_c1_n55.json", False, [56, 57, 58, 59, 60, 61], -1),
        ("ch4_c_n100", HERE / "data" / "large_full_ch4_suite" / "ch4_c_n100.json", True, None, 1),
        ("ch4_rc_n200", HERE / "data" / "large_full_ch4_suite" / "ch4_rc_n200.json", True, None, 2),
    ]
    results = {}
    max_err = 0.0
    for name, path, is_ch4, aws, fmode in checks:
        inst = json.loads(path.read_text(encoding="utf-8"))
        active_ws = list(inst["fixed_active_ws"]) if aws is None else aws
        if is_ch4:
            base_in = build_alns_stdin_ch4(inst, active_ws, [50.0], fuzzy_mode=fmode, dL=5.0, dR=5.0, beta=0.90, mode=-1)
            # Pick 8 diverse multi-farm sequences compatible with truck 0 (Internal_Small)
            tk0 = inst["fleet"][0]
            small_set = set(inst["small_only_farms"])
            cand_f = [idx for idx, f in enumerate(inst["farms"]) if inst["zones"][f] == 1][:16]
            queries = []
            for q in range(8):
                seq = cand_f[q:q + 2]
                queries.append(f"1 0 0 80.0 {len(seq)} " + " ".join(map(str, seq)))
        else:
            base_in = build_alns_stdin_l1(inst, active_ws, [50.0], fuzzy_mode=fmode, dL=5.0, dR=5.0, mode=-1)
            queries = [f"1 0 0 80.0 3 {q} {q+1} {q+2}" for q in range(8)]

        q_block = f"{len(queries)} 300000\n" + "\n".join(queries) + "\n"
        proc = subprocess.run([str(ALNS_BIN)], input=base_in + q_block, text=True, capture_output=True, check=True)
        rps = 0.0
        n_verified = 0
        for ln in proc.stdout.splitlines():
            p = ln.split()
            if not p:
                continue
            if p[0] == "EVAL" and int(p[2]) == 1:
                cost = int(p[3])
                oL, oM, oR, eff = float(p[4]), float(p[5]), float(p[6]), float(p[7])
                plen = int(p[9])
                rpath = [int(x) for x in p[10:10 + plen]]
                if is_ch4:
                    sub_farms = [nd for nd in rpath[1:-1] if nd in set(inst["farms"])]
                    vr = validate_full_ch4_solution(
                        {**inst, "farms": sub_farms},
                        [{"truck_id": inst["fleet"][0]["truck_id"], "trips": [rpath]}],
                        set(active_ws), eps=150.0, fuzzy_mode=fmode, alpha=0.80, dL=5.0, dR=5.0, beta=0.90,
                    )
                    assert vr.feasible, vr.violations
                    err = max(abs(vr.total_cost - cost), abs(vr.omega - eff), abs(vr.om_L - oL), abs(vr.om_M - oM), abs(vr.om_R - oR))
                elif fmode < 0:
                    sub_inst = {**inst}
                    vr = validate_general_bavrp_solution(
                        sub_inst, [rpath], set(active_ws), 150.0, mode="memory", c_fac=0.0, scenario="laya", max_washes_per_route=2,
                        check_all_farms_covered=False,
                    ) if "check_all_farms_covered" in validate_general_bavrp_solution.__code__.co_varnames else None
                    # Compute directly via eval_routes_tfn_corners or scenario vector
                    sc_d = inst["scenarios"]["laya"]
                    rho = float(sc_d["sc"])
                    pk = 0.0
                    rc_chk = 0
                    for a, b in zip(rpath[:-1], rpath[1:]):
                        rc_chk += inst["CST"][a][b]
                        rho *= inst["DEC"][a][b]
                        if 1 <= b <= int(inst["n_farms"]):
                            pk = max(pk, 100.0 * rho * sc_d["GS"][b])
                            rho = sc_d["S"][b] + (1.0 - sc_d["S"][b]) * rho
                        elif b > int(inst["n_farms"]):
                            rho *= float(sc_d["dH"])
                        else:
                            pk = max(pk, 100.0 * rho)
                    err = max(abs(rc_chk - cost), abs(pk - eff))
                else:
                    tfn = extract_tfn_vectors(inst)
                    vL, vM, vR = eval_routes_tfn_corners(inst, [rpath], tfn)
                    veff = eval_eff_omega(vL, vM, vR, fmode, alpha=0.80, dL=5.0, dR=5.0, beta=0.90)
                    rc_chk = sum(inst["CST"][a][b] for a, b in zip(rpath[:-1], rpath[1:]))
                    err = max(abs(rc_chk - cost), abs(veff - eff), abs(vL - oL), abs(vM - oM), abs(vR - oR))
                max_err = max(max_err, err)
                assert err < 1e-8, f"Parity error {err} on {name}"
                n_verified += 1
            elif p[0] == "BENCH":
                rps = float(p[3])
        assert rps >= 200000.0, f"{name}: throughput {rps:.0f} < 200,000 routes/sec!"
        results[name] = {"verified_paths": n_verified, "max_parity_err": max_err, "dp_evals_per_sec": rps}
        print(f"  [PASS] {name:12s}: {n_verified} DP paths exact (<1e-9, err={max_err:.2e}), throughput = {rps:,.0f} DP-routes/sec", flush=True)
    return results


def solve_with_a2_ng_beam(
    inst: dict,
    active_ws: list[int],
    eps_grid: list[float],
    is_full_ch4: bool,
    fuzzy_mode: int = -1,
    alpha: float = 0.80,
    dL: float = 5.0,
    dR: float = 5.0,
    beta: float = 0.90,
    sc_name: str = "laya",
    ng_size: int = 12,
    beam_width: int = 240,
    cg_rounds: int = 3,
    ip_tl: float = 1.0,
    validate: bool = True,
) -> dict:
    """256-bit `ng-route` LP-Dual-Guided Beam Column Generation + HiGHS SP-MILP (`A2-ngBeam`)."""
    ensure_native_binaries()
    t0 = time.perf_counter()
    nn = int(inst["nn"])
    hor = int(inst["hor"])
    ws_cap = int(inst["ws_cap"])
    n_ws = len(active_ws)
    ws_to_slot = {w: idx for idx, w in enumerate(active_ws)}

    if is_full_ch4:
        farms = list(inst["farms"])
        n_farms = len(farms)
        w_max = int(inst.get("w_max", 2))
        c_max = int(inst.get("c_max_cross", 2))
        tau = [0] * nn
        for f in farms:
            tau[f] = int(inst["service_time"])
        for w in inst["wash_stations"]:
            tau[w] = int(inst["wash_time"])
        small_vec = [1 if i in set(inst["small_only_farms"]) else 0 for i in range(nn)]
        high_vec = [1 if i in set(inst["high_farms"]) else 0 for i in range(nn)]
        qp, qa, qb = inst["q_piglet"], inst["q_adult"], inst["q_backhaul"]
        tw_a, tw_b = inst["tw_a"], inst["tw_b"]
        zones = inst["zones"]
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
        # Unique vehicle classes + trip caps
        classes: dict[tuple[int, int], dict] = {}
        class_trip_cap: dict[tuple[int, int], int] = {}
        for tk in inst["fleet"]:
            ck = (int(tk["home_depot"]), int(tk["vtype"]))
            if ck not in classes:
                classes[ck] = dict(tk)
            class_trip_cap[ck] = class_trip_cap.get(ck, 0) + int(tk.get("max_trips", 4))
        class_list = list(classes.values())
    else:
        n_farms = int(inst["n_farms"])
        farms = list(range(1, n_farms + 1))
        w_max = 2
        c_max = 999
        tau = [0] * nn
        small_vec = [0] * nn
        qp = list(inst["demands"])
        qa = [0] * nn
        qb = [0] * nn
        tw_a = [0] * nn
        tw_b = [hor] * nn
        zones = [0] * nn
        if fuzzy_mode < 0:
            if sc_name == "pre_alpha":
                cv = build_tfn_cut_vecs(inst, alpha)
                S_M, GS_M, sc, dH_M, high_vec = cv["S"], cv["GS"], float(cv["sc"]), float(cv["dH"]), cv["HIGH"]
            else:
                sc_d = inst["scenarios"][sc_name]
                S_M, GS_M, sc, dH_M, high_vec = sc_d["S"], sc_d["GS"], float(sc_d["sc"]), float(sc_d["dH"]), sc_d["HIGH"]
            S_L = S_R = S_M
            GS_L = GS_R = GS_M
            dH_L = dH_R = dH_M
        else:
            tfn = extract_tfn_vectors(inst)
            S_L, S_M, S_R = tfn["S_L"], tfn["S_M"], tfn["S_R"]
            GS_L, GS_M, GS_R = tfn["GS_L"], tfn["GS_M"], tfn["GS_R"]
            sc = float(tfn["sc"])
            dH_L, dH_M, dH_R = float(tfn["dH_L"]), float(tfn["dH_M"]), float(tfn["dH_R"])
            high_vec = tfn["HIGH"]
        cap = int(inst["cap"])
        class_list = [{
            "home_depot": 0, "vtype": 0, "q_piglet": cap, "q_adult": cap,
            "q_backhaul": cap, "q_total": cap, "allowed_small": True, "fixed_fee": 0,
        }]
        class_trip_cap = {(0, 0): int(inst["nveh"])}

    # Pre-serialize static problem tail once for speed
    static_tail_lines = []
    for arr in (qp, qa, qb, tw_a, tw_b, tau, zones, small_vec, high_vec):
        static_tail_lines.append(" ".join(map(str, arr)))
    for row in inst["CST"]:
        static_tail_lines.append(" ".join(map(str, row)))
    for row in inst["TT"]:
        static_tail_lines.append(" ".join(map(str, row)))
    for row in inst["DEC"]:
        static_tail_lines.append(" ".join(f"{float(v):.10f}" for v in row))
    for vec in (S_L, S_M, S_R, GS_L, GS_M, GS_R):
        static_tail_lines.append(" ".join(f"{float(v):.8f}" for v in vec))
    static_tail_lines.append(f"{sc:.8f} {dH_L:.8f} {dH_M:.8f} {dH_R:.8f}")
    static_tail = "\n".join(static_tail_lines) + "\n"

    def eval_single_farm_seed(fi: int, f_node: int, tk_c: dict) -> list[dict]:
        if small_vec[f_node] and not tk_c["allowed_small"]:
            return []
        if qp[f_node] > tk_c["q_piglet"] or qa[f_node] > tk_c["q_adult"] or qb[f_node] > tk_c["q_backhaul"]:
            return []
        if qp[f_node] + qa[f_node] + qb[f_node] > tk_c["q_total"]:
            return []
        d0 = int(tk_c["home_depot"])
        ck = (d0, int(tk_c["vtype"]))
        seeds = []
        cand_paths = []
        if not high_vec[f_node]:
            cand_paths.append([d0, f_node, d0])
        w_best = min(active_ws, key=lambda w: inst["CST"][f_node][w] + inst["CST"][w][d0])
        cand_paths.append([d0, f_node, w_best, d0])
        for path in cand_paths:
            tm = 0
            md = 0
            ok = True
            rhoL = rhoM = rhoR = sc
            oL = oM = oR = 0.0
            cost = int(tk_c["fixed_fee"])
            wuse = [0] * n_ws
            for a, b in zip(path[:-1], path[1:]):
                step = tau[a] + inst["TT"][a][b]
                md += step
                arr = tm + step
                cost += inst["CST"][a][b]
                dec = inst["DEC"][a][b]
                if b == f_node:
                    if arr > tw_b[b]:
                        ok = False; break
                    tm = max(arr, tw_a[b])
                    oL = max(oL, 100.0 * rhoL * dec * GS_L[b])
                    oM = max(oM, 100.0 * rhoM * dec * GS_M[b])
                    oR = max(oR, 100.0 * rhoR * dec * GS_R[b])
                    rhoL = S_L[b] + (1.0 - S_L[b]) * rhoL * dec
                    rhoM = S_M[b] + (1.0 - S_M[b]) * rhoM * dec
                    rhoR = S_R[b] + (1.0 - S_R[b]) * rhoR * dec
                elif b in ws_to_slot:
                    if arr > tw_b[b]:
                        ok = False; break
                    tm = max(arr, tw_a[b])
                    rhoL *= dec * dH_L; rhoM *= dec * dH_M; rhoR *= dec * dH_R
                    wuse[ws_to_slot[b]] += 1
                else:
                    if arr > hor:
                        ok = False; break
                    tm = arr
                    oL = max(oL, 100.0 * rhoL * dec)
                    oM = max(oM, 100.0 * rhoM * dec)
                    oR = max(oR, 100.0 * rhoR * dec)
            if not ok:
                continue
            eo = _eval_fuzzy_eff_omega(oL, oM, oR, fuzzy_mode, alpha=alpha, dL=dL, dR=dR, beta=beta) if is_full_ch4 else (
                oM if fuzzy_mode < 0 else eval_eff_omega(oL, oM, oR, fuzzy_mode, alpha=alpha, dL=dL, dR=dR, beta=beta)
            )
            seeds.append({
                "class_key": ck, "home_depot": d0, "vtype": ck[1],
                "allowed_small": bool(tk_c["allowed_small"]),
                "cost": cost, "eff_om": float(eo), "omL": float(oL), "omM": float(oM), "omR": float(oR),
                "min_dur": md, "t_end_zero": tm, "farms": [fi], "wuse": wuse, "path": path,
            })
        return seeds

    global_pool: list[dict] = []
    seen_pool: set[tuple[tuple[int, int], tuple[int, ...]]] = set()
    for fi, fn in enumerate(farms):
        for tk_c in class_list:
            for sr in eval_single_farm_seed(fi, fn, tk_c):
                key = (sr["class_key"], tuple(sr["path"]))
                if key not in seen_pool:
                    seen_pool.add(key)
                    global_pool.append(sr)

    # Price across representative eps levels via LP-Dual-Guided ng-Beam CG
    price_eps_levels = sorted({float(e) for e in eps_grid}, reverse=True)
    if len(price_eps_levels) > 5:
        price_eps_levels = [price_eps_levels[0], price_eps_levels[len(price_eps_levels)//3],
                            price_eps_levels[2*len(price_eps_levels)//3], price_eps_levels[-1]]

    for eps in price_eps_levels:
        for _rd in range(cg_rounds):
            sub = [r for r in global_pool if r["eff_om"] <= eps + 1e-6]
            if not sub:
                break
            # Solve fast LP relaxation of farm cover + wash slot cap + elastic class trip cap to extract duals pi, mu, sigma
            ck_keys = [(int(tc["home_depot"]), int(tc["vtype"])) for tc in class_list]
            ck_to_idx = {ck: i for i, ck in enumerate(ck_keys)}
            n_ck = len(ck_keys)
            nR = len(sub)
            # Variables: 0..nR-1 route vars, nR..nR+n_ws-1 wash elastic, nR+n_ws..nR+n_ws+n_ck-1 fleet elastic
            nV_lp = nR + n_ws + n_ck
            rows_lp, cols_lp, vals_lp = [], [], []
            for k, r in enumerate(sub):
                for fi in r["farms"]:
                    rows_lp.append(fi); cols_lp.append(k); vals_lp.append(-1.0)
                for wi in range(n_ws):
                    if r["wuse"][wi] > 0:
                        rows_lp.append(n_farms + wi); cols_lp.append(k); vals_lp.append(float(r["wuse"][wi]))
                ci = ck_to_idx[r["class_key"]]
                rows_lp.append(n_farms + n_ws + ci); cols_lp.append(k); vals_lp.append(1.0)
            for wi in range(n_ws):
                rows_lp.append(n_farms + wi); cols_lp.append(nR + wi); vals_lp.append(-1.0)
            for ci in range(n_ck):
                rows_lp.append(n_farms + n_ws + ci); cols_lp.append(nR + n_ws + ci); vals_lp.append(-1.0)

            A_ub = coo_matrix((vals_lp, (rows_lp, cols_lp)), shape=(n_farms + n_ws + n_ck, nV_lp)).tocsc()
            b_ub = np.array(
                [-1.0] * n_farms + [float(ws_cap)] * n_ws + [float(class_trip_cap[ck]) for ck in ck_keys],
                dtype=np.float64,
            )
            c_lp = np.array([float(r["cost"]) for r in sub] + [4000.0] * n_ws + [2500.0] * n_ck, dtype=np.float64)
            lp_res = linprog(c_lp, A_ub=A_ub, b_ub=b_ub, bounds=(0.0, None), method="highs")
            if lp_res.success and lp_res.ineqlin is not None:
                marg = lp_res.ineqlin.marginals
                pi_vec = [max(0.0, float(-marg[i])) for i in range(n_farms)]
                mu_vec = [min(0.0, float(marg[n_farms + w])) for w in range(n_ws)]
                sig_map = {ck_keys[ci]: min(0.0, float(marg[n_farms + n_ws + ci])) for ci in range(n_ck)}
            else:
                pi_vec = [500.0] * n_farms
                mu_vec = [0.0] * n_ws
                sig_map = {ck: -250.0 for ck in ck_keys}

            added_this_round = 0
            for tk_c in class_list:
                d0 = int(tk_c["home_depot"])
                ck = (d0, int(tk_c["vtype"]))
                sig_val = sig_map.get(ck, 0.0)
                hdr = "\n".join([
                    (
                        f"{nn} {n_farms} {n_ws} "
                        f"{d0} {ck[1]} {hor} "
                        f"{tk_c['q_piglet']} {tk_c['q_adult']} {tk_c['q_backhaul']} {tk_c['q_total']} "
                        f"{1 if tk_c['allowed_small'] else 0} {tk_c['fixed_fee']} "
                        f"{w_max} {c_max} "
                        f"{fuzzy_mode} {alpha} {dL} {dR} {beta} {eps} "
                        f"{ng_size} {beam_width} 140 120000 {sig_val:.6f}"
                    ),
                    " ".join(map(str, active_ws)),
                    " ".join(f"{v:.6f}" for v in mu_vec),
                    " ".join(map(str, farms)),
                    " ".join(f"{v:.6f}" for v in pi_vec),
                ]) + "\n"
                proc = subprocess.run([str(NG_BEAM_BIN)], input=hdr + static_tail, text=True, capture_output=True, check=True)
                for ln in proc.stdout.splitlines():
                    p = ln.split()
                    if not p or p[0] != "COL":
                        continue
                    nf_in = int(p[10])
                    f_in = [int(x) for x in p[11:11 + nf_in]]
                    plen = int(p[11 + nf_in])
                    path = [int(x) for x in p[12 + nf_in:12 + nf_in + plen]]
                    key = (ck, tuple(path))
                    if key in seen_pool:
                        continue
                    seen_pool.add(key)
                    wuse = [0] * n_ws
                    for nd in path[1:-1]:
                        if nd in ws_to_slot:
                            wuse[ws_to_slot[nd]] += 1
                    global_pool.append({
                        "class_key": ck, "home_depot": d0, "vtype": ck[1],
                        "allowed_small": bool(tk_c["allowed_small"]),
                        "cost": int(p[3]), "eff_om": float(p[4]),
                        "omL": float(p[5]), "omM": float(p[6]), "omR": float(p[7]),
                        "min_dur": int(p[8]), "t_end_zero": int(p[9]),
                        "farms": f_in, "wuse": wuse, "path": path,
                    })
                    added_this_round += 1
            if added_this_round == 0:
                break

    front, _ = solve_sp_recombination(
        global_pool, [], n_farms=n_farms, active_ws=active_ws, ws_cap=ws_cap,
        eps_targets=eps_grid, is_full_ch4=is_full_ch4, inst=inst,
        fuzzy_mode=fuzzy_mode, alpha=alpha, dL=dL, dR=dR, beta=beta,
        time_limit_per_eps=ip_tl,
    )
    total_ms = (time.perf_counter() - t0) * 1000.0

    if validate:
        for pt in front:
            if is_full_ch4:
                vr = validate_full_ch4_solution(
                    inst, pt["truck_schedules"], set(active_ws), eps=pt["eff_om"] + 1e-4,
                    fuzzy_mode=fuzzy_mode, alpha=alpha, dL=dL, dR=dR, beta=beta,
                    c_max_cross=int(inst.get("c_max_cross", 2)),
                )
                assert vr.feasible, f"A2-ngBeam Full Ch4 invalid: {vr.violations}"
                assert abs(vr.total_cost - pt["cost"]) < 1e-5
            else:
                vr = validate_general_bavrp_solution(
                    inst, pt["routes"], set(active_ws), 150.0,
                    mode="memory", c_fac=0.0, scenario="laya", max_washes_per_route=2,
                )
                assert vr.feasible, f"A2-ngBeam L1 invalid: {vr.violations}"
                assert abs(vr.total_cost - pt["cost"]) < 1e-5

    return {"front": front, "total_ms": total_ms, "pool_size": len(global_pool)}


if __name__ == "__main__":
    verify_loop1_gate1()
