#!/usr/bin/env python3
"""Large-Scale Corridor Subproblem Matheuristic: Corridor-A2-LNS-9C.

Scales exact Set-Partitioning MILP + Dual-Guided Beam ESPPRC to n = 100..400 by:
  1. Warm-starting from C++17 Fleet-Compressed & VND-polished witness anchors.
  2. Extracting trip-aligned Spatial + Bottleneck-Risk Corridors (K_sub ~ 28..48 farms).
  3. Solving exact Residual-Capacity & Residual-Late-Defuzz-Epigraph SP-MILPs over F_sub
     (`ws_cap_rem`, `Omega_M >= omM_fix`, `Omega_R >= omR_fix`, `U_alpha(Omega) <= eps`)
     enriched by C++17 `vrp9c_beam_price_subset` column generation.
  4. Polishing modified corridors with C++17 `polish_trip` (2-opt / Or-opt / Theorem-14 shift).
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
import math
from pathlib import Path
import random
import sys
import time
from typing import Any

import numpy as np
from scipy.optimize import Bounds, LinearConstraint, linprog, milp
from scipy.sparse import coo_matrix

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from fast_core_bindings import FastVrp9cEngine  # noqa: E402
from hgs_lns_9c import (  # noqa: E402
    HgsLnsGenome,
    FastState,
    _build_greedy_clustered_state,
    _build_static_geo,
    _check_schedule_fast,
    _compress_outsourced_trips,
    _run_biosecurity_vnd,
    state_from_witness,
)
from largescale_common import AnytimeArchive  # noqa: E402
from route_engine_9c import PreparedInstance, RouteCol, skyline_prune_3d  # noqa: E402
from validator import extract_pareto_front  # noqa: E402


@dataclass
class CorridorA2Config:
    """Calibrated hyperparameters for Corridor-A2-LNS-9C."""

    name: str = "Corridor-A2-LNS-9C"
    k_sub: int = 38
    corridor_mode: str = "hybrid_bottleneck_spatial"  # "spatial_radial" or "hybrid_bottleneck_spatial"
    beam_width: int = 28
    cg_rounds: int = 2
    sp_milp_cap_s: float = 0.25
    warmup_frac: float = 0.16
    use_vnd_polish: bool = True

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "CorridorA2Config":
        return cls(**d)


def _select_trip_aligned_corridor(
    p: PreparedInstance,
    geo: dict[str, Any],
    state: FastState,
    eps_target: float,
    cfg: CorridorA2Config,
    rng: random.Random,
    target_kind: str,  # "cost" | "risk_push" | "gap"
) -> tuple[list[tuple[int, int, RouteCol]], list[tuple[int, int, RouteCol]], set[int]]:
    """Partition all current trips into (sub_trips, fix_trips, sub_farm_set).

    Trip-aligned so `T_fix` strictly partitions `F \\ F_sub`, guaranteeing exact residual bounds!
    """
    veh_map = geo["veh_map"]
    all_trips: list[tuple[int, int, RouteCol]] = [
        (vid, tidx, col) for vid, cols in state.veh_cols.items() for tidx, col in enumerate(cols)
    ]
    if not all_trips:
        return [], [], set()

    # Select seed trip(s)
    if target_kind == "risk_push" or state.omega_defuzz > eps_target + 1e-4:
        # Include all trips currently exceeding eps_target or defining the bottleneck peak
        priority_trips = sorted(
            all_trips,
            key=lambda x: (-x[2].omega_defuzz, -x[2].cost),
        )
        seed_trip = priority_trips[0]
    elif target_kind == "cost":
        out_trips = [x for x in all_trips if int(veh_map[x[0]]["type"]) == 2]
        if out_trips and rng.random() < 0.75:
            seed_trip = rng.choice(out_trips)
        else:
            high_c = sorted(all_trips, key=lambda x: -(x[2].cost / max(1, len(x[2].farms))))
            seed_trip = rng.choice(high_c[: max(1, len(high_c) // 4)])
    else:
        # HV gap diversification
        seed_trip = rng.choice(all_trips)

    sf = seed_trip[2].farms[0]
    sx, sy = p.coords[sf]

    def _trip_dist_to_seed(item: tuple[int, int, RouteCol]) -> tuple[float, float]:
        col = item[2]
        cx = sum(p.coords[f][0] for f in col.farms) / max(1, len(col.farms))
        cy = sum(p.coords[f][1] for f in col.farms) / max(1, len(col.farms))
        d = math.hypot(cx - sx, cy - sy)
        if cfg.corridor_mode == "hybrid_bottleneck_spatial" and col.omega_defuzz > eps_target - 2.0:
            d -= 25.0  # Pull near-bottleneck trips into the corridor
        return (d, -col.omega_defuzz)

    # Always include trips above eps_target when attempting feasibility/risk push
    must_include: set[tuple[int, int]] = set()
    if target_kind == "risk_push" or state.omega_defuzz > eps_target + 1e-4:
        for vid, tidx, col in sorted(all_trips, key=lambda x: -x[2].omega_defuzz):
            if col.omega_defuzz >= max(eps_target - 1.0, state.omega_defuzz - 3.0) and len(must_include) < 6:
                must_include.add((vid, tidx))

    ordered = sorted(all_trips, key=_trip_dist_to_seed)
    sub_trips: list[tuple[int, int, RouteCol]] = []
    fix_trips: list[tuple[int, int, RouteCol]] = []
    sub_farms: set[int] = set()
    used_keys: set[tuple[int, int]] = set()

    for vid, tidx, col in ordered:
        if (vid, tidx) in must_include:
            sub_trips.append((vid, tidx, col))
            sub_farms.update(col.farms)
            used_keys.add((vid, tidx))

    for vid, tidx, col in ordered:
        if (vid, tidx) in used_keys:
            continue
        if len(sub_farms) < cfg.k_sub and (len(sub_farms) + len(col.farms) <= cfg.k_sub + 6 or not sub_trips):
            sub_trips.append((vid, tidx, col))
            sub_farms.update(col.farms)
        else:
            fix_trips.append((vid, tidx, col))

    return sub_trips, fix_trips, sub_farms


def _pack_group_with_fixed(
    fast: FastVrp9cEngine,
    depot: int,
    vehs: list[dict[str, Any]],
    fix_cols: list[RouteCol],
    new_sub_cols: list[RouteCol],
) -> tuple[dict[int, list[RouteCol]], dict[int, list[float]]] | None:
    """Pack `fix_cols + new_sub_cols` onto vehicles in group `(depot, vtype)` satisfying G8."""
    all_c = fix_cols + new_sub_cols
    n_v = len(vehs)
    if len(all_c) > n_v * fast.p.max_trips_per_vehicle:
        return None
    ordered = sorted(all_c, key=lambda c: (c.max_dep_time, c.min_end_time, c.route))
    bins: list[list[RouteCol]] = [[] for _ in range(n_v)]
    deps_bins: list[list[float]] = [[] for _ in range(n_v)]

    for col in ordered:
        best_vi = -1
        best_deps: list[float] = []
        best_end = 1e18
        for vi in range(n_v):
            if len(bins[vi]) >= fast.p.max_trips_per_vehicle:
                continue
            cand = bins[vi] + [col]
            ok, deps = _check_schedule_fast(fast, depot, cand)
            if ok:
                end_est = deps[-1] + (col.min_end_time - fast.p.tw_open[depot])
                if end_est < best_end:
                    best_end = end_est
                    best_vi = vi
                    best_deps = deps
        if best_vi < 0:
            return None
        bins[best_vi].append(col)
        deps_bins[best_vi] = best_deps

    out_vc: dict[int, list[RouteCol]] = {}
    out_vd: dict[int, list[float]] = {}
    for vobj, c_list, d_list in zip(vehs, bins, deps_bins):
        vid = int(vobj["id"])
        out_vc[vid] = c_list
        out_vd[vid] = d_list
    return out_vc, out_vd


def _solve_corridor_step(
    fast: FastVrp9cEngine,
    geo: dict[str, Any],
    state: FastState,
    eps_target: float,
    cfg: CorridorA2Config,
    pool: dict[tuple[tuple[int, int], tuple[int, ...]], RouteCol],
    rng: random.Random,
    target_kind: str,
    alpha: float,
    deadline: float,
) -> tuple[FastState | None, int]:
    """Run one Corridor Subproblem (Local Beam Pricing + Residual Late-Defuzz SP-MILP)."""
    p = fast.p
    sub_trips, fix_trips, sub_farms = _select_trip_aligned_corridor(
        p, geo, state, eps_target, cfg, rng, target_kind
    )
    if not sub_trips or not sub_farms:
        return None, 0

    sub_farm_list = sorted(sub_farms)
    sub_mask = 0
    for f in sub_farm_list:
        sub_mask |= (1 << p.farm_to_idx[f])
    sub_farm_to_local = {f: idx for idx, f in enumerate(sub_farm_list)}
    n_sub = len(sub_farm_list)
    n_ws = p.n_active_ws

    # Compute exact residual constraints from T_fix
    fix_by_gk: dict[tuple[int, int], list[RouteCol]] = {}
    ws_used_fix = [0] * n_ws
    omL_fix = omM_fix = omR_fix = 0.0
    for _vid, _tidx, col in fix_trips:
        fix_by_gk.setdefault(col.group_key, []).append(col)
        for wi in range(n_ws):
            ws_used_fix[wi] += col.wuse[wi]
        omL_fix = max(omL_fix, col.omega_tfn[0])
        omM_fix = max(omM_fix, col.omega_tfn[1])
        omR_fix = max(omR_fix, col.omega_tfn[2])

    fix_om_def = float(omR_fix - alpha * (omR_fix - omM_fix))
    if fix_om_def > eps_target + 1e-6:
        # Outside fixed trips already exceed eps_target -> push target slightly above fix peak to optimize cost/risk inside corridor
        effective_eps = fix_om_def
    else:
        effective_eps = eps_target

    ws_rem = [max(0, p.ws_cap - ws_used_fix[wi]) for wi in range(n_ws)]
    allowed_ws_flags = [1 if r > 0 else 0 for r in ws_rem]
    if omR_fix - alpha * (omR_fix - omM_fix) > eps_target + 1e-6:
        pass

    # Local column pool: keep all columns strictly contained in sub_farms (`(col.farm_mask & ~sub_mask) == 0`)
    # plus current sub_trips + fast single/pair candidates on sub_farms
    local_pool: dict[tuple[tuple[int, int], tuple[int, ...]], RouteCol] = {}
    for _, _, col in sub_trips:
        local_pool[(col.group_key, col.route)] = col
        pool[(col.group_key, col.route)] = col
    for col in pool.values():
        if (col.farm_mask & ~sub_mask) == 0 and col.omega_defuzz <= effective_eps + 1e-6:
            if all(col.wuse[wi] <= ws_rem[wi] for wi in range(n_ws)):
                local_pool[(col.group_key, col.route)] = col

    # Quick local single/washed/2-farm/3-farm k-NN seeds on sub_farms in C++17
    cx_sub = sum(p.coords[f][0] for f in sub_farm_list) / max(1, n_sub)
    cy_sub = sum(p.coords[f][1] for f in sub_farm_list) / max(1, n_sub)
    near_depots = sorted(p.depots, key=lambda d: math.hypot(p.coords[d][0] - cx_sub, p.coords[d][1] - cy_sub))[:3]
    near_depot_set = set(near_depots)
    avail_ws_list = [p.active_stations[wi] for wi in range(n_ws) if ws_rem[wi] > 0] or p.active_stations

    def _add_loc(dep: int, vt: int, rt_try: tuple[int, ...] | list[int]) -> None:
        c_try = fast.eval_trip(dep, vt, rt_try)
        if c_try is not None and c_try.omega_defuzz <= effective_eps + 1e-6 and all(
            c_try.wuse[wi] <= ws_rem[wi] for wi in range(n_ws)
        ):
            local_pool[(c_try.group_key, c_try.route)] = c_try
            pool[(c_try.group_key, c_try.route)] = c_try

    for gk in sorted(p.group_specs):
        dep, vt = gk
        if dep not in near_depot_set:
            continue
        compat_sub = [f for f in sub_farm_list if vt in p.allowed_types[f]]
        for f in compat_sub:
            if f not in p.high_farms:
                _add_loc(dep, vt, (dep, f, dep))
            w_best = min(avail_ws_list, key=lambda w: p.dist_float[(f, w)] + p.dist_float[(w, dep)])
            _add_loc(dep, vt, (dep, f, w_best, dep))
            nbs_sub = [g for g in geo["knn_farms"][f][:5] if g in sub_farms and vt in p.allowed_types[g]]
            for f2 in nbs_sub[:3]:
                if f not in p.high_farms and f2 not in p.high_farms:
                    _add_loc(dep, vt, (dep, f, f2, dep))
                w2 = min(avail_ws_list, key=lambda w: p.dist_float[(f2, w)] + p.dist_float[(w, dep)])
                _add_loc(dep, vt, (dep, f, f2, w2, dep))
                if f in p.high_farms:
                    wm = min(avail_ws_list, key=lambda w: p.dist_float[(f, w)] + p.dist_float[(w, f2)])
                    _add_loc(dep, vt, (dep, f, wm, f2, w2, dep))
            if len(nbs_sub) >= 2:
                f2, f3 = nbs_sub[0], nbs_sub[1]
                _add_loc(dep, vt, (dep, f, f2, f3, dep))
                w3 = min(avail_ws_list, key=lambda w: p.dist_float[(f3, w)] + p.dist_float[(w, dep)])
                _add_loc(dep, vt, (dep, f, f2, f3, w3, dep))

    # Build group residual limits
    group_list = sorted(p.group_specs)
    gk_cap_cnt: dict[tuple[int, int], int] = {}
    gk_cap_dur: dict[tuple[int, int], float] = {}
    for gk in group_list:
        dep, _vt = gk
        vehs = p.vehicles_by_group[gk]
        fcols = fix_by_gk.get(gk, [])
        gk_cap_cnt[gk] = max(0, len(vehs) * p.max_trips_per_vehicle - len(fcols))
        tot_dur = float(len(vehs)) * (min(p.tw_close[dep], p.horizon) - p.tw_open[dep] + p.reload_time)
        used_dur = sum(float(fc.min_end_time - p.tw_open[dep] + p.reload_time) for fc in fcols)
        gk_cap_dur[gk] = max(0.0, tot_dur - used_dur)

    # Local LP + C++17 Beam Pricing rounds
    for _cg in range(cfg.cg_rounds):
        if time.perf_counter() >= deadline - 0.05:
            break
        cur_cols = [c for c in local_pool.values() if c.omega_defuzz <= effective_eps + 1e-6]
        if not cur_cols:
            break
        nC = len(cur_cols)
        nVars = nC + n_sub
        c_vec = np.array([c.cost for c in cur_cols] + [1e5] * n_sub, dtype=np.float64)
        rows: list[int] = []
        cols_i: list[int] = []
        vals: list[float] = []
        for k, col in enumerate(cur_cols):
            for f in col.farms:
                rows.append(sub_farm_to_local[f])
                cols_i.append(k)
                vals.append(1.0)
        for fi in range(n_sub):
            rows.append(fi); cols_i.append(nC + fi); vals.append(1.0)
        Aeq = coo_matrix((vals, (rows, cols_i)), shape=(n_sub, nVars)).tocsc()
        beq = np.ones(n_sub, dtype=np.float64)

        u_rows: list[int] = []
        u_cols: list[int] = []
        u_vals: list[float] = []
        bub: list[float] = []
        u_id = 0
        for wi in range(n_ws):
            for k, col in enumerate(cur_cols):
                if col.wuse[wi] > 0:
                    u_rows.append(u_id); u_cols.append(k); u_vals.append(float(col.wuse[wi]))
            bub.append(float(ws_rem[wi]))
            u_id += 1

        gk_rc: dict[tuple[int, int], int] = {}
        gk_rt: dict[tuple[int, int], int] = {}
        for gk in group_list:
            dep = gk[0]
            gk_rc[gk] = u_id
            for k, col in enumerate(cur_cols):
                if col.group_key == gk:
                    u_rows.append(u_id); u_cols.append(k); u_vals.append(1.0)
            bub.append(float(gk_cap_cnt[gk]))
            u_id += 1
            gk_rt[gk] = u_id
            for k, col in enumerate(cur_cols):
                if col.group_key == gk:
                    u_rows.append(u_id); u_cols.append(k)
                    u_vals.append(float(col.min_end_time - p.tw_open[dep] + p.reload_time))
            bub.append(gk_cap_dur[gk])
            u_id += 1

        Aub = coo_matrix((u_vals, (u_rows, u_cols)), shape=(u_id, nVars)).tocsc()
        lp = linprog(c_vec, A_ub=Aub, b_ub=np.array(bub), A_eq=Aeq, b_eq=beq, bounds=(0.0, None), method="highs")
        if not lp.success:
            break
        pi_f = {sub_farm_list[fi]: float(lp.eqlin.marginals[fi]) for fi in range(n_sub)}
        mu_w = {p.active_stations[wi]: float(lp.ineqlin.marginals[wi]) for wi in range(n_ws)}
        sc_g = {gk: float(lp.ineqlin.marginals[gk_rc[gk]]) for gk in group_list}
        st_g = {gk: float(lp.ineqlin.marginals[gk_rt[gk]]) for gk in group_list}

        priced = fast.beam_price_subset(
            sub_farm_list, pi_f, mu_w, sc_g, st_g, allowed_ws_flags, effective_eps, cfg.beam_width, 5, 160
        )
        added = 0
        for col in priced:
            k = (col.group_key, col.route)
            pool[k] = col
            if k not in local_pool and all(col.wuse[wi] <= ws_rem[wi] for wi in range(n_ws)):
                local_pool[k] = col
                added += 1
        if added == 0:
            break

    # Build exact Restricted Subproblem SP-MILP with Residual Late-Defuzz Epigraph
    valid = [
        c
        for c in local_pool.values()
        if c.omega_defuzz <= effective_eps + 1e-6 and all(c.wuse[wi] <= ws_rem[wi] for wi in range(n_ws))
    ]
    if not valid:
        return None, 0

    nC = len(valid)
    idx_omM = nC
    idx_omR = nC + 1
    nVars = nC + 2
    c_vec = np.zeros(nVars, dtype=np.float64)
    integrality = np.zeros(nVars, dtype=np.float64)
    lb = np.zeros(nVars, dtype=np.float64)
    ub = np.full(nVars, np.inf, dtype=np.float64)
    for k, col in enumerate(valid):
        integrality[k] = 1.0
        ub[k] = 1.0
        c_vec[k] = col.cost

    theta = 0.5 if target_kind == "risk_push" else 1e-3
    c_vec[idx_omM] = theta * alpha
    c_vec[idx_omR] = theta * (1.0 - alpha)
    lb[idx_omM] = omM_fix
    lb[idx_omR] = omR_fix

    rows_m: list[int] = []
    cols_m: list[int] = []
    vals_m: list[float] = []
    lhs_m: list[float] = []
    rhs_m: list[float] = []
    rid_m = 0

    def add_m(entries: list[tuple[int, float]], lo: float, hi: float) -> None:
        nonlocal rid_m
        for cl, vl in entries:
            rows_m.append(rid_m); cols_m.append(cl); vals_m.append(vl)
        lhs_m.append(lo); rhs_m.append(hi)
        rid_m += 1

    f_cols: list[list[int]] = [[] for _ in range(n_sub)]
    for k, col in enumerate(valid):
        for f in col.farms:
            f_cols[sub_farm_to_local[f]].append(k)
    for li in range(n_sub):
        if not f_cols[li]:
            return None, 0
        add_m([(k, 1.0) for k in f_cols[li]], 1.0, 1.0)

    for wi in range(n_ws):
        ent = [(k, float(valid[k].wuse[wi])) for k in range(nC) if valid[k].wuse[wi] > 0]
        if ent:
            add_m(ent, -np.inf, float(ws_rem[wi]))

    for gk in group_list:
        dep = gk[0]
        gks = [k for k in range(nC) if valid[k].group_key == gk]
        if gks:
            add_m([(k, 1.0) for k in gks], -np.inf, float(gk_cap_cnt[gk]))
            add_m([(k, float(valid[k].min_end_time - p.tw_open[dep] + p.reload_time)) for k in gks], -np.inf, gk_cap_dur[gk])

    for li in range(n_sub):
        entM = [(k, float(valid[k].omega_tfn[1])) for k in f_cols[li] if valid[k].omega_tfn[1] > 0.0]
        if entM:
            add_m(entM + [(idx_omM, -1.0)], -np.inf, 0.0)
        entR = [(k, float(valid[k].omega_tfn[2])) for k in f_cols[li] if valid[k].omega_tfn[2] > 0.0]
        if entR:
            add_m(entR + [(idx_omR, -1.0)], -np.inf, 0.0)

    if not np.isinf(effective_eps):
        add_m([(idx_omM, alpha), (idx_omR, 1.0 - alpha)], -np.inf, float(effective_eps) + 1e-7)

    milp_calls = 0
    for _cut in range(3):
        tlim = min(cfg.sp_milp_cap_s, deadline - time.perf_counter())
        if tlim < 0.04:
            break
        mat = coo_matrix((vals_m, (rows_m, cols_m)), shape=(rid_m, nVars)).tocsc()
        res = milp(
            c_vec,
            integrality=integrality,
            bounds=Bounds(lb, ub),
            constraints=LinearConstraint(mat, lhs_m, rhs_m),
            options={"time_limit": max(0.04, tlim), "mip_rel_gap": 0.0},
        )
        milp_calls += 1
        if res.x is None:
            return None, milp_calls

        sel_idx = [k for k in range(nC) if res.x[k] > 0.5]
        sel_cols = [valid[k] for k in sel_idx]
        sel_by_gk: dict[tuple[int, int], list[RouteCol]] = {}
        for col in sel_cols:
            sel_by_gk.setdefault(col.group_key, []).append(col)

        new_vc: dict[int, list[RouteCol]] = {}
        new_vd: dict[int, list[float]] = {}
        pack_ok = True
        touched_vids: set[int] = set()
        for gk in group_list:
            vehs = p.vehicles_by_group[gk]
            fcols = fix_by_gk.get(gk, [])
            scols = sel_by_gk.get(gk, [])
            packed = _pack_group_with_fixed(fast, gk[0], vehs, fcols, scols)
            if packed is None:
                pack_ok = False
                break
            g_vc, g_vd = packed
            new_vc.update(g_vc)
            new_vd.update(g_vd)
            if scols:
                for vid, vlist in g_vc.items():
                    if any(c in scols for c in vlist):
                        touched_vids.add(vid)

        if pack_ok:
            new_state = FastState(fast, new_vc, new_vd)
            if cfg.use_vnd_polish and time.perf_counter() < deadline - 0.03:
                vnd_g = HgsLnsGenome(use_vnd=True, vnd_mode="touched_plus_bottleneck", vnd_max_inter_moves=8)
                new_state = _run_biosecurity_vnd(
                    fast, geo, new_state, effective_eps, touched_vids, vnd_g, pool, risk_tie_weight=0.05, deadline=deadline
                )
            return new_state, milp_calls

        add_m([(k, 1.0) for k in sel_idx], -np.inf, float(len(sel_idx) - 1))

    return None, milp_calls


def solve_corridor_a2_lns_9c(
    p: PreparedInstance,
    fast: FastVrp9cEngine,
    witness_entry: dict[str, Any],
    budget_s: float,
    seed: int = 42,
    cfg: CorridorA2Config = CorridorA2Config(),
    alpha: float = 0.80,
) -> dict[str, Any]:
    """Run Large-Scale Corridor-A2-LNS-9C strictly within `budget_s`."""
    t0 = time.perf_counter()
    deadline = t0 + float(budget_s)
    rng = random.Random(seed)
    tracker = AnytimeArchive(t0, budget_s)
    geo = _build_static_geo(p, max_k=24)
    pool: dict[tuple[tuple[int, int], tuple[int, ...]], RouteCol] = {}

    archive: list[FastState] = []
    for k in ("cost_witness", "biosecure_witness"):
        if k in witness_entry and witness_entry[k]:
            s = state_from_witness(fast, witness_entry[k], pool)
            archive.append(s)
            tracker.add_record(s.to_record(), now=time.perf_counter())
    if not archive:
        raise RuntimeError(f"No witness on {p.raw['instance_id']}")

    # Phase-A warm-start: Clarke-Wright savings anchors + Fleet Compression + multi-pass VND within warmup_frac
    warm_g = HgsLnsGenome(use_fleet_compress=True, use_vnd=True, vnd_mode="periodic_full", vnd_max_inter_moves=32)
    warm_deadline = t0 + cfg.warmup_frac * budget_s
    if time.perf_counter() < warm_deadline:
        st_c = _build_greedy_clustered_state(fast, geo, 55.0, warm_g, rng, pool, prefer_biosecure=False, n_starts=2)
        if st_c is not None:
            for _wp in range(2):
                if time.perf_counter() >= warm_deadline:
                    break
                st_c = _run_biosecurity_vnd(fast, geo, st_c, 55.0, set(st_c.veh_cols.keys()), warm_g, pool, deadline=warm_deadline)
            archive.append(st_c)
            tracker.add_record(st_c.to_record(), now=time.perf_counter())
        if time.perf_counter() < warm_deadline:
            st_b = _build_greedy_clustered_state(fast, geo, 22.0, warm_g, rng, pool, prefer_biosecure=True, n_starts=1)
            if st_b is not None:
                st_b = _run_biosecurity_vnd(fast, geo, st_b, 22.0, set(st_b.veh_cols.keys()), warm_g, pool, deadline=warm_deadline)
                archive.append(st_b)
                tracker.add_record(st_b.to_record(), now=time.perf_counter())

    total_milps = 0
    step_idx = 0
    gap_attempts: dict[tuple[int, int], int] = {}

    while time.perf_counter() < deadline - 0.08:
        front_pts = extract_pareto_front(
            [(r["cost"], r["omega_defuzz"]) for r in tracker.unique_records], tol=1e-6
        )
        front_pts.sort(key=lambda pt: -pt[1])
        min_om = min((pt[1] for pt in front_pts), default=50.0)

        if step_idx % 4 == 0:
            eps_t = 55.0
            tkind = "cost"
        elif step_idx % 4 == 1 or len(front_pts) < 2:
            eps_t = max(10.0, min_om - 3.0)
            tkind = "risk_push"
        else:
            best_g = None
            for (c_hi, o_hi), (c_lo, o_lo) in zip(front_pts[:-1], front_pts[1:]):
                if o_hi - o_lo <= 0.8:
                    continue
                gk_p = (int(round(o_hi * 10)), int(round(o_lo * 10)))
                att = gap_attempts.get(gk_p, 0)
                sc = max(10.0, c_lo - c_hi) * (o_hi - o_lo) / (1.0 + 1.5 * att)
                if best_g is None or sc > best_g[0]:
                    best_g = (sc, 0.5 * (o_hi + o_lo), gk_p)
            if best_g is not None:
                eps_t = best_g[1]
                gap_attempts[best_g[2]] = gap_attempts.get(best_g[2], 0) + 1
                tkind = "gap"
            else:
                eps_t = 55.0
                tkind = "cost"

        step_idx += 1
        feas = [s for s in archive if s.omega_defuzz <= eps_t + 1e-6]
        cur = (
            min(feas, key=lambda s: (s.total_cost, s.omega_defuzz)).clone()
            if feas
            else min(archive, key=lambda s: (s.omega_defuzz, s.total_cost)).clone()
        )

        cand, nc = _solve_corridor_step(
            fast, geo, cur, eps_t, cfg, pool, rng, tkind, alpha, deadline
        )
        total_milps += nc
        if cand is not None:
            archive.append(cand)
            tracker.add_record(cand.to_record(), now=time.perf_counter())
            if len(archive) > 70:
                f_pts = extract_pareto_front([(s.total_cost, s.omega_defuzz) for s in archive], tol=1e-4)
                fsigs = {(round(c, 3), round(o, 3)) for c, o in f_pts}
                archive = [s for s in archive if (round(s.total_cost, 3), round(s.omega_defuzz, 3)) in fsigs] + archive[-20:]

    fin = tracker.finalize_front()
    fin["method"] = cfg.name
    fin["runtime_s"] = time.perf_counter() - t0
    fin["milp_calls"] = total_milps
    fin["harvested_cols"] = skyline_prune_3d(list(pool.values()), by_group=True)
    return fin
