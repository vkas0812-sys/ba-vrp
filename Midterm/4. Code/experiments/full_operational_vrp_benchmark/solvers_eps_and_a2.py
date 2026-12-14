#!/usr/bin/env python3
"""Bi-Objective Solvers for Pure Fixed-Station 9-Constraint BA-VRP (Late-Defuzzification):

  1. A0-Standard   : Standard 1-stage eps-constraint SP-MILP over fixed eps grid
  2. A0-Lex        : 2-stage lexicographic eps-constraint SP-MILP over fixed eps grid
  3. A1-Wang2023   : Augmented eps-constraint (min cost + theta * Omega_defuzz) + adaptive jump
  4. A2-Profile-9C : Zero-MILP exact 3D-skyline (cost, omM, omR) bitmask Pareto-profile join (n <= 14)
  5. A2-Beam-9C    : LP-dual-guided Beam ESPPRC column generation + adaptive Late-Defuzz SP-IP

All solvers strictly respect Pure Fixed-Station scope (y_bar_w exogenous), all 9 constraints
(via G8 packing + lazy cuts), and final-step right alpha-cut defuzzification.
"""
from __future__ import annotations

from pathlib import Path
import sys
import time
from typing import Any

import numpy as np
from scipy.optimize import Bounds, LinearConstraint, linprog, milp
from scipy.sparse import coo_matrix

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from route_engine_9c import (  # noqa: E402
    PreparedInstance,
    RouteCol,
    beam_price_routes_9c,
    harvest_initial_pool_9c,
    pack_trips_into_vehicles,
    skyline_prune_3d,
)
from validator import extract_pareto_front  # noqa: E402

STANDARD_EPS_GRID = [100.0, 80.0, 65.0, 50.0, 40.0, 30.0, 25.0, 20.0, 15.0, 10.0]


def _col_late_omega(selected: list[RouteCol], alpha: float) -> float:
    if not selected:
        return 0.0
    omM = max(c.omega_tfn[1] for c in selected)
    omR = max(c.omega_tfn[2] for c in selected)
    return float(omR - alpha * (omR - omM))


def _dedup_frontier_solutions(
    records: list[dict[str, Any]], tol: float = 1e-6
) -> tuple[list[dict[str, Any]], int, int]:
    """Filter duplicates & strictly dominated points.

    Returns (front_records, weakly_dominated_count, duplicate_hits).
    """
    if not records:
        return [], 0, 0
    unique_records: list[dict[str, Any]] = []
    seen: set[tuple[float, float]] = set()
    for r in records:
        sig = (round(float(r["cost"]), 4), round(float(r["omega_defuzz"]), 4))
        if sig not in seen:
            seen.add(sig)
            unique_records.append(r)
    dup_hits = len(records) - len(unique_records)

    front_pts = extract_pareto_front([(r["cost"], r["omega_defuzz"]) for r in unique_records], tol=tol)
    front_records: list[dict[str, Any]] = []
    for fc, fo in front_pts:
        match = next(
            r for r in unique_records if abs(r["cost"] - fc) <= tol and abs(r["omega_defuzz"] - fo) <= tol
        )
        front_records.append(match)
    weakly_dom = len(unique_records) - len(front_records)
    return front_records, weakly_dom, dup_hits


def solve_sp_milp_late(
    p: PreparedInstance,
    cols: list[RouteCol],
    eps: float,
    mode: str = "A1",
    alpha: float = 0.80,
    cost_cap: float | None = None,
    theta: float = 1e-4,
    time_limit: float = 10.0,
    max_lazy_cuts: int = 8,
) -> tuple[dict[str, Any] | None, int]:
    """Exact Set-Partitioning MILP enforcing Late-Defuzzification + G1-G9 (+ lazy G8 packing cuts)."""
    n_f = p.n_farms
    n_ws = p.n_active_ws
    valid = [c for c in cols if c.omega_defuzz <= eps + 1e-6]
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
        if mode in ("P1", "A1"):
            c_vec[k] = col.cost

    if mode == "P2":
        c_vec[idx_omM] = alpha
        c_vec[idx_omR] = 1.0 - alpha
    elif mode == "A1":
        c_vec[idx_omM] = theta * alpha
        c_vec[idx_omR] = theta * (1.0 - alpha)

    rows: list[int] = []
    cols_i: list[int] = []
    vals: list[float] = []
    lhs: list[float] = []
    rhs: list[float] = []
    r_id = 0

    def add_row(entries: list[tuple[int, float]], lo: float, hi: float) -> None:
        nonlocal r_id
        for cl, vl in entries:
            rows.append(r_id)
            cols_i.append(cl)
            vals.append(vl)
        lhs.append(lo)
        rhs.append(hi)
        r_id += 1

    # 1. G9 exact farm coverage (1..n_f)
    farm_cols: list[list[int]] = [[] for _ in range(n_f)]
    for k, col in enumerate(valid):
        m = col.farm_mask
        while m:
            lsb = m & -m
            fi = lsb.bit_length() - 1
            farm_cols[fi].append(k)
            m ^= lsb
    for fi in range(n_f):
        if not farm_cols[fi]:
            return None, 0
        add_row([(k, 1.0) for k in farm_cols[fi]], 1.0, 1.0)

    # 2. G1 active station capacity constraints
    for wi in range(n_ws):
        ent = [(k, float(valid[k].wuse[wi])) for k in range(nC) if valid[k].wuse[wi] > 0]
        if ent:
            add_row(ent, -np.inf, float(p.ws_cap))

    # 3. G8 group trip-count and shift-duration relaxation bounds
    for gk in sorted(p.group_specs):
        vehs = p.vehicles_by_group[gk]
        k_cnt = len(vehs)
        gk_cols = [k for k in range(nC) if valid[k].group_key == gk]
        if gk_cols:
            add_row([(k, 1.0) for k in gk_cols], -np.inf, float(k_cnt * p.max_trips_per_vehicle))
            dep = gk[0]
            dur_ent = [
                (k, float(valid[k].min_end_time - p.tw_open[dep] + p.reload_time))
                for k in gk_cols
            ]
            add_row(
                dur_ent,
                -np.inf,
                float(k_cnt) * (min(p.tw_close[dep], p.horizon) - p.tw_open[dep] + p.reload_time),
            )

    # 4. Degree-aggregated Late-Defuzzification epigraph (omM <= Omega_M, omR <= Omega_R per farm degree=1)
    for fi in range(n_f):
        ent_M = [(k, float(valid[k].omega_tfn[1])) for k in farm_cols[fi] if valid[k].omega_tfn[1] > 0.0]
        if ent_M:
            add_row(ent_M + [(idx_omM, -1.0)], -np.inf, 0.0)
        ent_R = [(k, float(valid[k].omega_tfn[2])) for k in farm_cols[fi] if valid[k].omega_tfn[2] > 0.0]
        if ent_R:
            add_row(ent_R + [(idx_omR, -1.0)], -np.inf, 0.0)

    # 5. G2 Final-step conservative right alpha-cut ceiling: alpha*Omega_M + (1-alpha)*Omega_R <= eps
    if not np.isinf(eps):
        add_row([(idx_omM, alpha), (idx_omR, 1.0 - alpha)], -np.inf, float(eps) + 1e-7)

    # 6. Optional P2 cost ceiling
    if mode == "P2" and cost_cap is not None:
        add_row([(k, float(valid[k].cost)) for k in range(nC)], -np.inf, float(cost_cap) + 1e-5)

    milp_calls = 0
    for _cut_iter in range(max_lazy_cuts):
        mat = coo_matrix((vals, (rows, cols_i)), shape=(r_id, nVars)).tocsc()
        res = milp(
            c_vec,
            integrality=integrality,
            bounds=Bounds(lb, ub),
            constraints=LinearConstraint(mat, lhs, rhs),
            options={"time_limit": time_limit, "mip_rel_gap": 0.0},
        )
        milp_calls += 1
        if res.x is None:
            return None, milp_calls

        sel_idx = [k for k in range(nC) if res.x[k] > 0.5]
        sel_cols = [valid[k] for k in sel_idx]
        sol = pack_trips_into_vehicles(p, sel_cols)
        if sol is not None:
            total_cost = float(sum(c.cost for c in sel_cols))
            omega_def = _col_late_omega(sel_cols, alpha=alpha)
            return {
                "cost": total_cost,
                "omega_defuzz": omega_def,
                "omega_tfn": (
                    max(c.omega_tfn[0] for c in sel_cols),
                    max(c.omega_tfn[1] for c in sel_cols),
                    max(c.omega_tfn[2] for c in sel_cols),
                ),
                "solution": sol,
                "selected_cols": sel_cols,
                "optimal_milp": (res.status == 0),
            }, milp_calls

        # G8 multi-trip scheduling failed for this subset -> add lazy no-good cut
        add_row([(k, 1.0) for k in sel_idx], -np.inf, float(len(sel_idx) - 1))

    return None, milp_calls


def solve_a0_standard(
    p: PreparedInstance,
    cols: list[RouteCol],
    eps_grid: list[float] | None = None,
    alpha: float = 0.80,
    time_limit_per_call: float = 8.0,
) -> dict[str, Any]:
    """A0-Standard: 1-stage fixed-grid eps-constraint (may admit weakly dominated points)."""
    t0 = time.perf_counter()
    grid = eps_grid if eps_grid is not None else STANDARD_EPS_GRID
    raw_records: list[dict[str, Any]] = []
    total_milps = 0
    seen_sigs: set[tuple[float, float]] = set()

    for eps in grid:
        res, n_calls = solve_sp_milp_late(
            p, cols, eps=eps, mode="P1", alpha=alpha, time_limit=time_limit_per_call
        )
        total_milps += n_calls
        if res is None:
            continue
        sig = (round(res["cost"], 6), round(res["omega_defuzz"], 6))
        if sig not in seen_sigs:
            seen_sigs.add(sig)
            raw_records.append(res)

    front, weakly_dom, dup_hits = _dedup_frontier_solutions(raw_records)
    return {
        "method": "A0-Standard",
        "runtime_s": time.perf_counter() - t0,
        "milp_calls": total_milps,
        "raw_records": raw_records,
        "front_records": front,
        "weakly_dominated_count": weakly_dom,
        "duplicate_hits": dup_hits,
    }


def solve_a0_lex(
    p: PreparedInstance,
    cols: list[RouteCol],
    eps_grid: list[float] | None = None,
    alpha: float = 0.80,
    time_limit_per_call: float = 8.0,
) -> dict[str, Any]:
    """A0-Lex: 2-stage lexicographic P1 (min cost) -> P2 (min Omega_defuzz) on fixed grid."""
    t0 = time.perf_counter()
    grid = eps_grid if eps_grid is not None else STANDARD_EPS_GRID
    raw_records: list[dict[str, Any]] = []
    total_milps = 0
    seen_sigs: set[tuple[float, float]] = set()

    for eps in grid:
        r1, c1 = solve_sp_milp_late(
            p, cols, eps=eps, mode="P1", alpha=alpha, time_limit=time_limit_per_call
        )
        total_milps += c1
        if r1 is None:
            continue
        r2, c2 = solve_sp_milp_late(
            p, cols, eps=eps, mode="P2", alpha=alpha, cost_cap=r1["cost"], time_limit=time_limit_per_call
        )
        total_milps += c2
        chosen = r2 if r2 is not None else r1
        sig = (round(chosen["cost"], 6), round(chosen["omega_defuzz"], 6))
        if sig not in seen_sigs:
            seen_sigs.add(sig)
            raw_records.append(chosen)

    front, weakly_dom, dup_hits = _dedup_frontier_solutions(raw_records)
    return {
        "method": "A0-Lex",
        "runtime_s": time.perf_counter() - t0,
        "milp_calls": total_milps,
        "raw_records": raw_records,
        "front_records": front,
        "weakly_dominated_count": weakly_dom,
        "duplicate_hits": dup_hits,
    }


def solve_a1_wang2023(
    p: PreparedInstance,
    cols: list[RouteCol],
    alpha: float = 0.80,
    eps_start: float = 100.0,
    delta_jump: float = 0.05,
    max_iters: int = 50,
    time_limit_per_call: float = 8.0,
) -> dict[str, Any]:
    """A1-Wang2023: Adaptive-jump augmented eps-constraint over fixed column pool."""
    t0 = time.perf_counter()
    eps = float(eps_start)
    raw_records: list[dict[str, Any]] = []
    total_milps = 0

    for _ in range(max_iters):
        res, n_calls = solve_sp_milp_late(
            p, cols, eps=eps, mode="A1", alpha=alpha, theta=1e-4, time_limit=time_limit_per_call
        )
        total_milps += n_calls
        if res is None:
            break
        raw_records.append(res)
        next_eps = res["omega_defuzz"] - delta_jump
        if next_eps < 0.0 or next_eps >= eps - 1e-6:
            break
        eps = next_eps

    front, weakly_dom, dup_hits = _dedup_frontier_solutions(raw_records)
    return {
        "method": "A1-Wang2023",
        "runtime_s": time.perf_counter() - t0,
        "milp_calls": total_milps,
        "raw_records": raw_records,
        "front_records": front,
        "weakly_dominated_count": weakly_dom,
        "duplicate_hits": dup_hits,
    }


def solve_a2_profile_9c(
    p: PreparedInstance,
    cols: list[RouteCol],
    alpha: float = 0.80,
    max_states_per_bucket: int = 200,
    unbounded_exact: bool = False,
) -> dict[str, Any]:
    """A2-Profile-9C: Zero-MILP symmetry-broken bitmask 3D-skyline (cost, omM, omR) cover join.

    Defuzzifies strictly at the final S = FULL cover set (no eps discretization, 0 MILP calls).
    Uses exact group/timing alternative backups on G8 packing when needed.
    """
    t0 = time.perf_counter()
    n_f = p.n_farms
    if n_f > 14:
        raise ValueError(f"A2-Profile-9C bitmask join supports n <= 14, got {n_f}")
    full_mask = (1 << n_f) - 1

    group_cols = skyline_prune_3d(cols, by_group=True, check_timing=True)
    alts_by_sig: dict[tuple[Any, ...], list[RouteCol]] = {}
    for c in group_cols:
        sig = (
            c.farm_mask,
            c.wuse,
            round(c.cost, 6),
            round(c.omega_tfn[1], 6),
            round(c.omega_tfn[2], 6),
        )
        alts_by_sig.setdefault(sig, []).append(c)

    pruned_cols = (
        group_cols
        if unbounded_exact
        else skyline_prune_3d(cols, by_group=False, check_timing=False)
    )
    eff_max_states = 0 if unbounded_exact else max_states_per_bucket
    by_lsb: dict[int, list[int]] = {}
    for idx, col in enumerate(pruned_cols):
        lsb = col.farm_mask & -col.farm_mask
        by_lsb.setdefault(lsb, []).append(idx)

    n_ws = p.n_active_ws
    zero_w = (0,) * n_ws

    # layers[pop][S] -> dict[wuse_tuple, list[(cost, omM, omR, r_indices)]]
    layers: list[dict[int, dict[tuple[int, ...], list[tuple[float, float, float, tuple[int, ...]]]]]] = [
        {} for _ in range(n_f + 1)
    ]
    layers[0][0] = {zero_w: [(0.0, 0.0, 0.0, ())]}

    def _insert_state(
        bucket: list[tuple[float, float, float, tuple[int, ...]]],
        cand: tuple[float, float, float, tuple[int, ...]],
    ) -> list[tuple[float, float, float, tuple[int, ...]]]:
        c0, m0, r0, _ = cand
        for k in bucket:
            if k[0] <= c0 + 1e-9 and k[1] <= m0 + 1e-9 and k[2] <= r0 + 1e-9:
                return bucket
        filtered = [
            k
            for k in bucket
            if not (c0 <= k[0] + 1e-9 and m0 <= k[1] + 1e-9 and r0 <= k[2] + 1e-9)
        ]
        filtered.append(cand)
        if eff_max_states > 0 and len(filtered) > eff_max_states:
            filtered.sort(key=lambda z: (z[0], alpha * z[1] + (1.0 - alpha) * z[2], z[2]))
            filtered = filtered[:eff_max_states]
        return filtered

    for pop in range(n_f):
        cur_layer = layers[pop]
        if not cur_layer:
            continue
        for S, w_dict in cur_layer.items():
            rem = full_mask ^ S
            lsb = rem & -rem
            cand_rids = by_lsb.get(lsb, ())
            if not cand_rids:
                continue
            for rid in cand_rids:
                col = pruned_cols[rid]
                if S & col.farm_mask:
                    continue
                nS = S | col.farm_mask
                npop = pop + col.farm_mask.bit_count()
                _, c_omM, c_omR = col.omega_tfn
                next_s_dict = layers[npop].setdefault(nS, {})
                zero_bucket = next_s_dict.get(zero_w, ())

                for wuse, states in w_dict.items():
                    nwuse = list(wuse)
                    ws_ok = True
                    for wi in range(n_ws):
                        if col.wuse[wi]:
                            nwuse[wi] += col.wuse[wi]
                            if nwuse[wi] > p.ws_cap:
                                ws_ok = False
                                break
                    if not ws_ok:
                        continue
                    nwuse_t = tuple(nwuse)
                    target_bucket = next_s_dict.get(nwuse_t)

                    for scost, somM, somR, srids in states:
                        ncost = scost + col.cost
                        nomM = c_omM if c_omM > somM else somM
                        nomR = c_omR if c_omR > somR else somR
                        if (not unbounded_exact) and nwuse_t != zero_w and zero_bucket:
                            if any(
                                k[0] <= ncost + 1e-9 and k[1] <= nomM + 1e-9 and k[2] <= nomR + 1e-9
                                for k in zero_bucket
                            ):
                                continue
                        cand = (ncost, nomM, nomR, srids + (rid,))
                        if target_bucket is None:
                            target_bucket = [cand]
                        else:
                            target_bucket = _insert_state(target_bucket, cand)
                    if target_bucket is not None:
                        next_s_dict[nwuse_t] = target_bucket
                        if nwuse_t == zero_w:
                            zero_bucket = target_bucket

    # Flatten FULL cover states, defuzzify at VERY END, verify G8 packing, extract Pareto front
    full_cands: list[tuple[float, float, tuple[int, ...]]] = []
    full_dict = layers[n_f].get(full_mask, {})
    for states in full_dict.values():
        for scost, somM, somR, srids in states:
            om_def = float(somR - alpha * (somR - somM))
            full_cands.append((scost, om_def, srids))

    full_cands.sort(key=lambda x: (x[0], x[1]))
    raw_records: list[dict[str, Any]] = []
    best_om_so_far = float("inf")
    last_cost = -1.0

    def _pack_with_alts(base_cols: list[RouteCol]) -> tuple[dict[str, Any], list[RouteCol]] | None:
        sol = pack_trips_into_vehicles(p, base_cols)
        if sol is not None:
            return sol, base_cols
        choices: list[list[RouteCol]] = []
        for c in base_cols:
            sig = (
                c.farm_mask,
                c.wuse,
                round(c.cost, 6),
                round(c.omega_tfn[1], 6),
                round(c.omega_tfn[2], 6),
            )
            alts = alts_by_sig.get(sig, [c])
            # Place default first, distinct group/timing alternatives next
            ordered = [c] + [a for a in alts if a.route != c.route or a.group_key != c.group_key]
            choices.append(ordered)
        if all(len(ch) <= 1 for ch in choices):
            return None
        attempts = [0]

        def _bt_alt(pos: int, cur: list[RouteCol], changed: bool) -> tuple[dict[str, Any], list[RouteCol]] | None:
            if (not unbounded_exact) and attempts[0] >= 32:
                return None
            if pos == len(choices):
                if not changed:
                    return None
                attempts[0] += 1
                s_try = pack_trips_into_vehicles(p, cur)
                if s_try is not None:
                    return s_try, list(cur)
                return None
            for idx_opt, opt in enumerate(choices[pos]):
                cur.append(opt)
                res_bt = _bt_alt(pos + 1, cur, changed or (idx_opt > 0))
                cur.pop()
                if res_bt is not None:
                    return res_bt
            return None

        return _bt_alt(0, [], False)

    for scost, om_def, srids in full_cands:
        if om_def >= best_om_so_far - 1e-6 and scost >= last_cost - 1e-6:
            continue
        base_cols = [pruned_cols[r] for r in srids]
        packed = _pack_with_alts(base_cols)
        if packed is None:
            continue
        sol, sel_cols = packed
        best_om_so_far = om_def
        last_cost = scost
        raw_records.append(
            {
                "cost": float(scost),
                "omega_defuzz": float(om_def),
                "omega_tfn": (
                    max(c.omega_tfn[0] for c in sel_cols),
                    max(c.omega_tfn[1] for c in sel_cols),
                    max(c.omega_tfn[2] for c in sel_cols),
                ),
                "solution": sol,
                "selected_cols": sel_cols,
            }
        )

    front, weakly_dom, dup_hits = _dedup_frontier_solutions(raw_records)
    return {
        "method": "A2-Profile-9C",
        "runtime_s": time.perf_counter() - t0,
        "milp_calls": 0,
        "raw_records": raw_records,
        "front_records": front,
        "weakly_dominated_count": weakly_dom,
        "duplicate_hits": dup_hits,
    }


def _solve_lp_and_price(
    p: PreparedInstance,
    pool: dict[tuple[tuple[int, int], tuple[int, ...]], RouteCol],
    eps: float,
    alpha: float = 0.80,
    cg_rounds: int = 3,
    beam_width: int = 36,
) -> tuple[int, float]:
    """Solve Set-Partitioning LP relaxation and run dual-guided Beam ESPPRC rounds."""
    n_f = p.n_farms
    n_ws = p.n_active_ws
    group_list = sorted(p.group_specs)
    added_total = 0
    last_lp_obj = float("inf")

    for _round_idx in range(cg_rounds):
        cur_cols = [c for c in pool.values() if c.omega_defuzz <= eps + 1e-6]
        if not cur_cols:
            break
        nC = len(cur_cols)
        BIG = 1e5
        nVars = nC + n_f

        c_vec = np.array([c.cost for c in cur_cols] + [BIG] * n_f, dtype=np.float64)
        rows: list[int] = []
        cols_i: list[int] = []
        vals: list[float] = []

        # Exact farm coverage rows
        for k, col in enumerate(cur_cols):
            m = col.farm_mask
            while m:
                lsb = m & -m
                fi = lsb.bit_length() - 1
                rows.append(fi)
                cols_i.append(k)
                vals.append(1.0)
                m ^= lsb
        for fi in range(n_f):
            rows.append(fi)
            cols_i.append(nC + fi)
            vals.append(1.0)
        Aeq = coo_matrix((vals, (rows, cols_i)), shape=(n_f, nVars)).tocsc()
        beq = np.ones(n_f, dtype=np.float64)

        # Inequality constraints: ws_cap + group_cnt + group_time
        u_rows: list[int] = []
        u_cols: list[int] = []
        u_vals: list[float] = []
        bub: list[float] = []
        u_id = 0

        for wi in range(n_ws):
            for k, col in enumerate(cur_cols):
                if col.wuse[wi] > 0:
                    u_rows.append(u_id)
                    u_cols.append(k)
                    u_vals.append(float(col.wuse[wi]))
            bub.append(float(p.ws_cap))
            u_id += 1

        gk_row_cnt: dict[tuple[int, int], int] = {}
        gk_row_tm: dict[tuple[int, int], int] = {}
        for gk in group_list:
            vehs = p.vehicles_by_group[gk]
            k_cnt = len(vehs)
            dep = gk[0]
            gk_row_cnt[gk] = u_id
            for k, col in enumerate(cur_cols):
                if col.group_key == gk:
                    u_rows.append(u_id)
                    u_cols.append(k)
                    u_vals.append(1.0)
            bub.append(float(k_cnt * p.max_trips_per_vehicle))
            u_id += 1

            gk_row_tm[gk] = u_id
            for k, col in enumerate(cur_cols):
                if col.group_key == gk:
                    u_rows.append(u_id)
                    u_cols.append(k)
                    u_vals.append(float(col.min_end_time - p.tw_open[dep] + p.reload_time))
            bub.append(float(k_cnt) * (min(p.tw_close[dep], p.horizon) - p.tw_open[dep] + p.reload_time))
            u_id += 1

        Aub = coo_matrix((u_vals, (u_rows, u_cols)), shape=(u_id, nVars)).tocsc()
        lp = linprog(
            c_vec,
            A_ub=Aub,
            b_ub=np.array(bub, dtype=np.float64),
            A_eq=Aeq,
            b_eq=beq,
            bounds=(0.0, None),
            method="highs",
        )
        if not lp.success:
            break
        last_lp_obj = float(lp.fun)

        pi_farm = {p.farms[fi]: float(lp.eqlin.marginals[fi]) for fi in range(n_f)}
        mu_ws = {p.active_stations[wi]: float(lp.ineqlin.marginals[wi]) for wi in range(n_ws)}
        sig_cnt = {gk: float(lp.ineqlin.marginals[gk_row_cnt[gk]]) for gk in group_list}
        sig_tm = {gk: float(lp.ineqlin.marginals[gk_row_tm[gk]]) for gk in group_list}

        new_cols = beam_price_routes_9c(
            p,
            pi_farm=pi_farm,
            mu_ws=mu_ws,
            sig_group_cnt=sig_cnt,
            sig_group_time=sig_tm,
            eps=eps,
            alpha=alpha,
            beam_width=beam_width,
            max_depth=5,
            max_new_cols=100,
        )
        added_this = 0
        for col in new_cols:
            k = (col.group_key, col.route)
            if k not in pool:
                pool[k] = col
                added_this += 1
        added_total += added_this
        if added_this == 0:
            break

    return added_total, last_lp_obj


def solve_a2_hybrid_sweep(
    p: PreparedInstance,
    cols: list[RouteCol],
    alpha: float = 0.80,
    anchor_grid: tuple[float, ...] = (100.0, 80.0, 65.0, 50.0, 40.0, 30.0, 25.0, 20.0, 15.0, 10.0),
    delta_jump: float = 0.25,
    max_iters: int = 25,
    time_limit_per_call: float = 5.0,
) -> dict[str, Any]:
    """Coarse-Anchor + Floor-Push + Hypervolume-Guided Bisection sweep over SP-MILP."""
    t0 = time.perf_counter()
    raw_records: list[dict[str, Any]] = []
    total_milps = 0
    current_min_om = float("inf")
    best_infeas_eps = -1.0

    # Pass 1: Coarse descending anchors
    for anc in anchor_grid:
        if total_milps >= max_iters or anc <= best_infeas_eps + 1e-6:
            break
        if anc >= current_min_om - 1e-4:
            continue
        res, n_calls = solve_sp_milp_late(
            p, cols, eps=anc, mode="A1", alpha=alpha, theta=1e-4, time_limit=time_limit_per_call
        )
        total_milps += n_calls
        if res is None:
            best_infeas_eps = anc
            break
        raw_records.append(res)
        current_min_om = min(current_min_om, float(res["omega_defuzz"]))

    # Pass 2a: Floor push below current_min_om down toward true achievable Omega_min
    while total_milps < max_iters and raw_records and current_min_om > 0.0:
        eps_try = current_min_om - delta_jump
        if eps_try <= best_infeas_eps + 1e-4 or eps_try <= 0.0:
            break
        res, n_calls = solve_sp_milp_late(
            p, cols, eps=eps_try, mode="A1", alpha=alpha, theta=1e-4, time_limit=time_limit_per_call
        )
        total_milps += n_calls
        if res is None:
            best_infeas_eps = eps_try
            break
        raw_records.append(res)
        new_om = float(res["omega_defuzz"])
        if new_om >= current_min_om - 1e-6:
            break
        current_min_om = new_om

    # Pass 2b: Largest-gap HV bisection between adjacent Pareto points
    split_intervals: set[tuple[int, int]] = set()
    while total_milps < max_iters:
        front_recs, _, _ = _dedup_frontier_solutions(raw_records)
        if len(front_recs) < 2:
            break
        front_recs.sort(key=lambda r: -float(r["omega_defuzz"]))
        best_pair: tuple[float, float, int, int] | None = None
        for r_hi, r_lo in zip(front_recs[:-1], front_recs[1:]):
            om_hi = float(r_hi["omega_defuzz"])
            om_lo = float(r_lo["omega_defuzz"])
            c_hi = float(r_hi["cost"])
            c_lo = float(r_lo["cost"])
            if om_hi - om_lo <= delta_jump + 1e-4:
                continue
            key = (int(round(om_hi * 1000)), int(round(om_lo * 1000)))
            if key in split_intervals:
                continue
            hv_gain_bound = max(0.0, c_lo - c_hi) * (om_hi - om_lo)
            score = hv_gain_bound if hv_gain_bound > 0.0 else (om_hi - om_lo)
            if best_pair is None or score > best_pair[0]:
                best_pair = (score, 0.5 * (om_hi + om_lo), key[0], key[1])
        if best_pair is None:
            break
        _, mid_eps, k_hi, k_lo = best_pair
        split_intervals.add((k_hi, k_lo))
        res, n_calls = solve_sp_milp_late(
            p, cols, eps=mid_eps, mode="A1", alpha=alpha, theta=1e-4, time_limit=time_limit_per_call
        )
        total_milps += n_calls
        if res is not None:
            raw_records.append(res)

    front, weakly_dom, dup_hits = _dedup_frontier_solutions(raw_records)
    return {
        "method": "A2-HybridSweep",
        "runtime_s": time.perf_counter() - t0,
        "milp_calls": total_milps,
        "raw_records": raw_records,
        "front_records": front,
        "weakly_dominated_count": weakly_dom,
        "duplicate_hits": dup_hits,
    }


def solve_a2_beam_9c(
    p: PreparedInstance,
    alpha: float = 0.80,
    seed: int = 42,
    witness_entry: dict[str, Any] | None = None,
    eps_anchors: tuple[float, ...] = (60.0, 35.0, 22.0, 15.0),
    cg_rounds: int = 3,
    beam_width: int = 36,
    delta_jump: float = 0.05,
    max_iters: int = 45,
    time_limit_per_call: float = 8.0,
    use_hybrid_sweep: bool = False,
    extra_init_cols: list[RouteCol] | None = None,
) -> dict[str, Any]:
    """A2-Beam-9C: Multi-start 9-constraint harvest + LP dual Beam ESPPRC + Adaptive/Hybrid SP-IP."""
    t0 = time.perf_counter()
    init_cols = harvest_initial_pool_9c(
        p, alpha=alpha, seed=seed, witness_entry=witness_entry, max_tour_len=5, n_starts=20
    )
    pool: dict[tuple[tuple[int, int], tuple[int, ...]], RouteCol] = {
        (c.group_key, c.route): c for c in init_cols
    }
    if extra_init_cols:
        for c in extra_init_cols:
            pool[(c.group_key, c.route)] = c

    priced_count = 0
    for eps_a in eps_anchors:
        added, _ = _solve_lp_and_price(
            p, pool, eps=eps_a, alpha=alpha, cg_rounds=cg_rounds, beam_width=beam_width
        )
        priced_count += added

    final_cols = skyline_prune_3d(list(pool.values()), by_group=True)
    # Keep witness columns unconditionally for baseline feasibility guarantee
    if witness_entry is not None:
        final_map = {(c.group_key, c.route): c for c in final_cols}
        for c in init_cols:
            final_map.setdefault((c.group_key, c.route), c)
        final_cols = list(final_map.values())

    if use_hybrid_sweep:
        sweep_res = solve_a2_hybrid_sweep(
            p,
            final_cols,
            alpha=alpha,
            delta_jump=max(0.25, delta_jump),
            max_iters=max_iters,
            time_limit_per_call=time_limit_per_call,
        )
    else:
        sweep_res = solve_a1_wang2023(
            p,
            final_cols,
            alpha=alpha,
            eps_start=100.0,
            delta_jump=delta_jump,
            max_iters=max_iters,
            time_limit_per_call=time_limit_per_call,
        )
    return {
        "method": "A2-Beam-9C",
        "runtime_s": time.perf_counter() - t0,
        "milp_calls": sweep_res["milp_calls"],
        "init_pool_size": len(init_cols),
        "priced_cols_added": priced_count,
        "final_pool_size": len(final_cols),
        "raw_records": sweep_res["raw_records"],
        "front_records": sweep_res["front_records"],
        "weakly_dominated_count": sweep_res["weakly_dominated_count"],
        "duplicate_hits": sweep_res.get("duplicate_hits", 0),
    }
