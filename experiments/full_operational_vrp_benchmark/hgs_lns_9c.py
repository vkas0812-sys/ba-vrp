#!/usr/bin/env python3
"""Large-Scale Bi-Objective HGS-LNS-9C Engine (0 MILP, C++17 Fast Core + VND + Pareto Crossover).

Strict Pure Fixed-Station BA-VRP (`y_bar_w` exogenous, ZERO LRP):
  - Enforces G1-G9 + solution-level Late-Defuzzification at every step.
  - Supports modular ablation toggles for Loop 1 & Loop 2, and full `HgsLnsGenome` evolution in Loop 3.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
import math
from pathlib import Path
import random
import sys
import time
from typing import Any

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from fast_core_bindings import FastVrp9cEngine  # noqa: E402
from largescale_common import AnytimeArchive  # noqa: E402
from route_engine_9c import (  # noqa: E402
    PreparedInstance,
    RouteCol,
    skyline_prune_3d,
)
from validator import extract_pareto_front  # noqa: E402


@dataclass
class HgsLnsGenome:
    """Structural & behavioral genome for large-scale 0-MILP HGS-LNS-9C."""

    name: str = "HGS-LNS-9C"
    # Feature toggles for controlled Loop 1 & Loop 2 ablations
    use_delta_cache: bool = True
    use_fleet_compress: bool = True
    use_vnd: bool = True
    use_adaptive_hv_eps: bool = True
    use_bottleneck_ruin: bool = True
    use_crossover: bool = True
    # Structural & neighborhood parameters (evolvable in Loop 3)
    destroy_scale_mode: str = "sqrt_n"  # "sqrt_n" or "linear_capped"
    destroy_coeff: float = 1.60         # used as coeff * sqrt(n) or frac * n
    k_nn: int = 20
    vnd_mode: str = "touched_plus_bottleneck"  # "touched_plus_bottleneck" or "periodic_full"
    vnd_max_inter_moves: int = 18
    crossover_period: int = 6
    bottleneck_ruin_prob: float = 0.35
    outsourced_crush_freq: int = 4
    outsourced_insert_penalty: float = 650.0
    wash_reserve_penalty: float = 15.0
    new_trip_penalty: float = 20.0
    zone_cross_penalty: float = 14.0
    prewash_high_bias: float = 14.0
    sa_temp_scale: float = 0.035
    cooling_rate: float = 0.94
    adapt_decay: float = 0.80
    # Operator initial weights
    w_shaw: float = 2.0
    w_worst_cost: float = 1.6
    w_worst_risk: float = 1.6
    w_trip_ruin: float = 1.4
    w_random: float = 0.8
    w_regret2: float = 2.6
    w_greedy_cost: float = 1.4
    w_biosecure_wash: float = 1.8
    w_zone_consolidate: float = 1.4

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "HgsLnsGenome":
        return cls(**d)


def _check_schedule_fast(
    fast: FastVrp9cEngine, depot: int, cols: list[RouteCol]
) -> tuple[bool, list[float]]:
    p = fast.p
    if len(cols) > p.max_trips_per_vehicle:
        return False, []
    deps: list[float] = []
    prev_end: float | None = None
    tw_open = p.tw_open
    tw_close = p.tw_close
    dist_int = p.dist_int
    reload_t = p.reload_time
    horizon = p.horizon
    serv_t = p.service_time
    wash_t = p.wash_time
    fset = fast.farm_set
    wset = fast.ws_set

    for col in cols:
        dep_t = tw_open[depot] if prev_end is None else max(tw_open[depot], prev_end + reload_t)
        if dep_t > col.max_dep_time + 1e-9:
            return False, []
        rt = col.route
        t_cur = dep_t
        ok = True
        n_arcs = len(rt) - 1
        end_t = 0.0
        for idx in range(n_arcs):
            a, b = rt[idx], rt[idx + 1]
            t_arr = t_cur + float(dist_int[(a, b)])
            t_start = t_arr if t_arr >= tw_open[b] else tw_open[b]
            if t_start > tw_close[b] + 1e-9:
                ok = False
                break
            if idx == n_arcs - 1:
                if t_arr > min(tw_close[b], horizon) + 1e-9:
                    ok = False
                    break
                end_t = t_arr
            else:
                dwell = serv_t if b in fset else (wash_t if b in wset else 0.0)
                t_cur = t_start + dwell
        if not ok:
            return False, []
        deps.append(float(end_t if False else dep_t))
        prev_end = end_t
    return True, deps


class FastState:
    """Mutable Pure VRP 9C state backed by FastVrp9cEngine."""

    def __init__(
        self,
        fast: FastVrp9cEngine,
        veh_cols: dict[int, list[RouteCol]],
        veh_deps: dict[int, list[float]],
    ) -> None:
        self.fast = fast
        self.p = fast.p
        self.veh_cols = veh_cols
        self.veh_deps = veh_deps
        self.total_cost = 0.0
        self.omL = 0.0
        self.omM = 0.0
        self.omR = 0.0
        self.omega_defuzz = 0.0
        self.ws_used = [0] * self.p.n_active_ws
        self.recompute_globals()

    def clone(self) -> "FastState":
        s = FastState.__new__(FastState)
        s.fast = self.fast
        s.p = self.p
        s.veh_cols = {vid: list(cols) for vid, cols in self.veh_cols.items()}
        s.veh_deps = {vid: list(deps) for vid, deps in self.veh_deps.items()}
        s.total_cost = self.total_cost
        s.omL = self.omL
        s.omM = self.omM
        s.omR = self.omR
        s.omega_defuzz = self.omega_defuzz
        s.ws_used = list(self.ws_used)
        return s

    def recompute_globals(self) -> None:
        cost = 0.0
        oL = oM = oR = 0.0
        n_ws = self.p.n_active_ws
        ws = [0] * n_ws
        for cols in self.veh_cols.values():
            for c in cols:
                cost += c.cost
                if c.omega_tfn[0] > oL:
                    oL = c.omega_tfn[0]
                if c.omega_tfn[1] > oM:
                    oM = c.omega_tfn[1]
                if c.omega_tfn[2] > oR:
                    oR = c.omega_tfn[2]
                for wi in range(n_ws):
                    ws[wi] += c.wuse[wi]
        self.total_cost = float(cost)
        self.omL, self.omM, self.omR = oL, oM, oR
        self.omega_defuzz = float(oR - self.fast.alpha * (oR - oM))
        self.ws_used = ws

    def ws_rem(self) -> list[int]:
        cap = self.p.ws_cap
        return [cap - u for u in self.ws_used]

    def other_peak_except(self, skip_trips: set[tuple[int, int]]) -> tuple[float, float]:
        oM = oR = 0.0
        for vid, cols in self.veh_cols.items():
            for tidx, c in enumerate(cols):
                if (vid, tidx) in skip_trips:
                    continue
                if c.omega_tfn[1] > oM:
                    oM = c.omega_tfn[1]
                if c.omega_tfn[2] > oR:
                    oR = c.omega_tfn[2]
        return oM, oR

    def to_record(self) -> dict[str, Any]:
        vt: dict[str, list[dict[str, Any]]] = {}
        sel: list[RouteCol] = []
        for vid in sorted(self.veh_cols):
            cols = self.veh_cols[vid]
            deps = self.veh_deps[vid]
            if cols:
                vt[str(vid)] = [
                    {"route": list(c.route), "departure_time": d}
                    for c, d in zip(cols, deps)
                ]
                sel.extend(cols)
        return {
            "cost": float(self.total_cost),
            "omega_defuzz": float(self.omega_defuzz),
            "omega_tfn": (self.omL, self.omM, self.omR),
            "solution": {"vehicle_trips": vt},
            "selected_cols": sel,
        }


def state_from_witness(fast: FastVrp9cEngine, raw_sol: dict[str, Any], pool: dict[Any, RouteCol]) -> FastState:
    p = fast.p
    veh_map = {int(v["id"]): v for v in p.raw["vehicles"]}
    veh_cols: dict[int, list[RouteCol]] = {int(v["id"]): [] for v in p.raw["vehicles"]}
    veh_deps: dict[int, list[float]] = {int(v["id"]): [] for v in p.raw["vehicles"]}
    for raw_vid, trips in raw_sol.get("vehicle_trips", {}).items():
        vid = int(raw_vid)
        vobj = veh_map[vid]
        dep = int(vobj["home_depot"])
        vt = int(vobj["type"])
        cols: list[RouteCol] = []
        for t in trips:
            rt = t["route"] if isinstance(t, dict) else t
            col = fast.eval_trip(dep, vt, rt)
            if col is None:
                raise RuntimeError(f"Witness trip invalid on vid={vid}: {rt}")
            pool[(col.group_key, col.route)] = col
            cols.append(col)
        ok, deps = _check_schedule_fast(fast, dep, cols)
        if not ok:
            raise RuntimeError(f"Witness G8 schedule invalid on vid={vid}")
        veh_cols[vid] = cols
        veh_deps[vid] = deps
    return FastState(fast, veh_cols, veh_deps)


def _remove_farms_smart(
    fast: FastVrp9cEngine,
    state: FastState,
    target_farms: set[int],
    pool: dict[Any, RouteCol],
) -> tuple[FastState, list[int]]:
    """Non-cascading farm removal: repairs dirty residual trips with active wash instead of ejecting."""
    p = fast.p
    veh_map = {int(v["id"]): v for v in p.raw["vehicles"]}
    new_vc: dict[int, list[RouteCol]] = {}
    new_vd: dict[int, list[float]] = {}
    unassigned = set(target_farms)
    farm_set = fast.farm_set
    ws_set = fast.ws_set

    for vid, cols in state.veh_cols.items():
        vobj = veh_map[vid]
        dep = int(vobj["home_depot"])
        vt = int(vobj["type"])
        kept: list[RouteCol] = []
        for col in cols:
            if not any(f in target_farms for f in col.farms):
                kept.append(col)
                continue
            rem_nodes = [u for u in col.route if u not in target_farms]
            cleaned = [rem_nodes[0]]
            for u in rem_nodes[1:]:
                if u in ws_set and cleaned[-1] in ws_set:
                    continue
                if u in ws_set and len(cleaned) == 1:
                    continue
                cleaned.append(u)
            while len(cleaned) > 2 and cleaned[-2] in ws_set and not any(x in farm_set for x in cleaned[1:-1]):
                cleaned.pop(-2)

            cand: RouteCol | None = None
            rem_farms = [x for x in cleaned if x in farm_set]
            if rem_farms:
                cand = fast.eval_trip(dep, vt, cleaned)
                if cand is None and rem_farms[-1] in p.high_farms:
                    # Smart non-cascading repair: append nearest active wash after tail high farm
                    last_f = rem_farms[-1]
                    ws_near = sorted(
                        p.active_stations,
                        key=lambda w: p.dist_float[(last_f, w)] + p.dist_float[(w, dep)],
                    )
                    for w in ws_near[:3]:
                        repaired_rt = cleaned[:-1] + [w, dep]
                        cand = fast.eval_trip(dep, vt, repaired_rt)
                        if cand is not None:
                            break
                if cand is None and not any(x in p.high_farms for x in rem_farms):
                    cand = fast.eval_trip(dep, vt, [dep] + rem_farms + [dep])

            if cand is not None:
                pool[(cand.group_key, cand.route)] = cand
                kept.append(cand)
            else:
                for rf in col.farms:
                    unassigned.add(rf)

        ok, deps = _check_schedule_fast(fast, dep, kept)
        if not ok:
            trimmed: list[RouteCol] = []
            for c in kept:
                ok_t, _ = _check_schedule_fast(fast, dep, trimmed + [c])
                if ok_t:
                    trimmed.append(c)
                else:
                    unassigned.update(c.farms)
            _, deps = _check_schedule_fast(fast, dep, trimmed)
            kept = trimmed
        new_vc[vid] = kept
        new_vd[vid] = deps

    out_state = FastState(fast, new_vc, new_vd)
    # Enforce global ws_cap if smart repair ever pushed a wash station over ws_cap
    for wi in range(p.n_active_ws):
        while out_state.ws_used[wi] > p.ws_cap:
            dropped = False
            for vid in sorted(out_state.veh_cols):
                for tidx, col in enumerate(out_state.veh_cols[vid]):
                    if col.wuse[wi] > 0:
                        unassigned.update(col.farms)
                        new_list = list(out_state.veh_cols[vid])
                        new_list.pop(tidx)
                        _, deps = _check_schedule_fast(fast, int(veh_map[vid]["home_depot"]), new_list)
                        out_state.veh_cols[vid] = new_list
                        out_state.veh_deps[vid] = deps
                        out_state.recompute_globals()
                        dropped = True
                        break
                if dropped:
                    break
            if not dropped:
                break
    return out_state, sorted(unassigned)


def _build_static_geo(p: PreparedInstance, max_k: int = 32) -> dict[str, Any]:
    knn_farms: dict[int, list[int]] = {}
    farm_rank_vehs: dict[int, list[dict[str, Any]]] = {}
    vehs = sorted(p.raw["vehicles"], key=lambda v: int(v["id"]))
    for f in p.farms:
        nbs = sorted((g for g in p.farms if g != f), key=lambda g: p.dist_float[(f, g)])[:max_k]
        knn_farms[f] = nbs
        allowed = p.allowed_types[f]
        compat = [v for v in vehs if int(v["type"]) in allowed]
        compat.sort(
            key=lambda v: (
                0 if int(v["type"]) < 2 else 1,
                0 if p.zones[int(v["home_depot"])] == p.zones[f] else 1,
                p.dist_float[(int(v["home_depot"]), f)],
                int(v["id"]),
            )
        )
        farm_rank_vehs[f] = compat
    ws_ranked_by_farm = {
        f: sorted(p.active_stations, key=lambda w: p.dist_float[(f, w)])
        for f in p.farms
    }
    return {
        "knn_farms": knn_farms,
        "farm_rank_vehs": farm_rank_vehs,
        "ws_ranked_by_farm": ws_ranked_by_farm,
        "veh_map": {int(v["id"]): v for v in vehs},
    }


def _candidate_vehicles_for_farm(
    geo: dict[str, Any],
    state: FastState,
    farm: int,
    farm_to_vid: dict[int, int],
    knn_set_k: int,
    max_cand_vehs: int = 12,
    forbid_outsourced: bool = False,
) -> list[dict[str, Any]]:
    veh_map = geo["veh_map"]
    allowed = state.p.allowed_types[farm]
    prioritized: list[int] = []
    seen: set[int] = set()
    # 1. Vehicles already serving k-NN neighbors of `farm`
    for nb in geo["knn_farms"][farm][:knn_set_k]:
        vid = farm_to_vid.get(nb)
        if vid is not None and vid not in seen:
            vobj = veh_map[vid]
            vt = int(vobj["type"])
            if vt in allowed and (not forbid_outsourced or vt < 2):
                seen.add(vid)
                prioritized.append(vid)
    # 2. Nearest compatible idle / depot vehicles
    for vobj in geo["farm_rank_vehs"][farm]:
        vid = int(vobj["id"])
        vt = int(vobj["type"])
        if forbid_outsourced and vt >= 2:
            continue
        if vid not in seen:
            seen.add(vid)
            prioritized.append(vid)
        if len(prioritized) >= max_cand_vehs:
            break
    return [veh_map[vid] for vid in prioritized[:max_cand_vehs]]


def _repair_state_fast(
    fast: FastVrp9cEngine,
    geo: dict[str, Any],
    partial: FastState,
    unassigned: list[int],
    op_name: str,
    eps: float,
    genome: HgsLnsGenome,
    rng: random.Random,
    pool: dict[Any, RouteCol],
    forbid_outsourced_first: bool = False,
) -> tuple[FastState | None, set[int]]:
    """C++17 Per-Vehicle Move Delta-Cached Repair (`regret2` / `greedy_cost` / `biosecure_wash` / `zone_consolidate`)."""
    p = fast.p
    cur = partial
    rem = list(unassigned)
    rem.sort(key=lambda f: (len(p.allowed_types[f]), 0 if f in p.high_farms else 1, p.tw_close[f], f))

    farm_to_vid: dict[int, int] = {}
    for vid, cols in cur.veh_cols.items():
        for col in cols:
            for f in col.farms:
                farm_to_vid[f] = vid

    mode_map = {"cost": 0, "greedy_cost": 0, "regret2": 0, "zone_consolidate": 1, "biosecure_wash": 2}
    mode_id = mode_map.get(op_name, 0)
    veh_map = geo["veh_map"]
    touched_vehs: set[int] = set()

    # Delta cache for regret2: (farm, vid) -> list of (score, cost, om_def, tidx_or_None, rt)
    delta_cache: dict[tuple[int, int], list[tuple[float, float, float, int | None, tuple[int, ...]]]] = {}
    cand_vehs_by_farm: dict[int, list[dict[str, Any]]] = {}

    def _eval_moves_for_farm_veh(f: int, vobj: dict[str, Any], eps_limit: float) -> list[tuple[float, float, float, int | None, tuple[int, ...]]]:
        vid = int(vobj["id"])
        dep = int(vobj["home_depot"])
        vt = int(vobj["type"])
        ws_rem = cur.ws_rem()
        top_ws = [w for w in geo["ws_ranked_by_farm"][f] if ws_rem[p.ws_to_idx[w]] > 0][:3]
        if not top_ws:
            top_ws = geo["ws_ranked_by_farm"][f][:2]
        out_p = genome.outsourced_insert_penalty if (vt == 2) else 0.0
        moves = fast.vehicle_best_insertions(
            dep,
            vt,
            f,
            cur.veh_cols[vid],
            ws_rem,
            cur.omM,
            cur.omR,
            eps_limit,
            mode_id,
            genome.new_trip_penalty + out_p,
            genome.zone_cross_penalty,
            genome.prewash_high_bias,
            top_ws,
        )
        return moves

    def _apply_cand(f: int, vid: int, tidx: int | None, rt: tuple[int, ...]) -> tuple[bool, bool, bool]:
        """Returns (ws_exhausted_newly, peak_increased)."""
        vobj = veh_map[vid]
        dep = int(vobj["home_depot"])
        vt = int(vobj["type"])
        col = fast.eval_trip(dep, vt, rt)
        if col is None:
            return False, False, False
        pool[(col.group_key, col.route)] = col
        old_ws_avail = [w > 0 for w in cur.ws_rem()]
        old_omM, old_omR = cur.omM, cur.omR

        vcols = list(cur.veh_cols[vid])
        if tidx is None:
            vcols.append(col)
        else:
            vcols[tidx] = col
        ok, deps = _check_schedule_fast(fast, dep, vcols)
        if not ok:
            return False, False, False
        cur.veh_cols[vid] = vcols
        cur.veh_deps[vid] = deps
        cur.recompute_globals()
        touched_vehs.add(vid)
        for cf in col.farms:
            farm_to_vid[cf] = vid

        new_ws_rem = cur.ws_rem()
        ws_tight = any(old_ws_avail[wi] and new_ws_rem[wi] <= 0 for wi in range(p.n_active_ws))
        peak_up = (cur.omM > old_omM + 1e-6) or (cur.omR > old_omR + 1e-6)
        return True, ws_tight, peak_up

    use_cache = genome.use_delta_cache and (op_name == "regret2")
    if op_name == "regret2" and len(rem) > 1:
        cur_eps = eps
        while rem:
            best_f = None
            best_pick: tuple[float, int, int | None, tuple[int, ...]] | None = None
            best_reg = -1e18

            for f in rem:
                if f not in cand_vehs_by_farm:
                    cand_vehs_by_farm[f] = _candidate_vehicles_for_farm(
                        geo, cur, f, farm_to_vid, genome.k_nn, max_cand_vehs=10, forbid_outsourced=forbid_outsourced_first
                    )
                f_moves: list[tuple[float, int, int | None, tuple[int, ...]]] = []
                for vobj in cand_vehs_by_farm[f]:
                    vid = int(vobj["id"])
                    if use_cache and (f, vid) in delta_cache:
                        mv_list = delta_cache[(f, vid)]
                    else:
                        mv_list = _eval_moves_for_farm_veh(f, vobj, cur_eps)
                        if use_cache:
                            delta_cache[(f, vid)] = mv_list
                    for sc, _c, _om, tidx, rt in mv_list:
                        f_moves.append((sc, vid, tidx, rt))

                if not f_moves:
                    # Fallback to all compatible vehicles + relaxed eps if needed
                    for alt_eps in (cur_eps, float("inf")):
                        for vobj in geo["farm_rank_vehs"][f]:
                            if forbid_outsourced_first and int(vobj["type"]) >= 2 and alt_eps <= cur_eps + 1e-9:
                                continue
                            mv_list = _eval_moves_for_farm_veh(f, vobj, alt_eps)
                            for sc, _c, _om, tidx, rt in mv_list:
                                f_moves.append((sc, int(vobj["id"]), tidx, rt))
                        if f_moves:
                            break
                if not f_moves:
                    return None, touched_vehs

                f_moves.sort(key=lambda x: x[0])
                reg = (f_moves[1][0] - f_moves[0][0]) if len(f_moves) >= 2 else 600.0
                if reg > best_reg or (
                    abs(reg - best_reg) <= 1e-6 and (best_pick is None or f_moves[0][0] < best_pick[0])
                ):
                    best_reg = reg
                    best_f = f
                    best_pick = f_moves[0]

            assert best_f is not None and best_pick is not None
            _, win_vid, win_tidx, win_rt = best_pick
            ok_a, ws_tight, peak_up = _apply_cand(best_f, win_vid, win_tidx, win_rt)
            if not ok_a:
                return None, touched_vehs
            rem.remove(best_f)
            cand_vehs_by_farm.pop(best_f, None)
            if use_cache:
                near_eps = (not math.isinf(eps)) and (max(cur.omM, cur.omR) > eps - 2.0)
                if ws_tight or (peak_up and near_eps):
                    delta_cache.clear()
                else:
                    # Per-vehicle delta invalidation: only purge entries involving win_vid or best_f
                    stale_keys = [k for k in delta_cache if k[0] == best_f or k[1] == win_vid]
                    for k in stale_keys:
                        del delta_cache[k]
    else:
        while rem:
            f = rem.pop(0)
            c_vehs = _candidate_vehicles_for_farm(
                geo, cur, f, farm_to_vid, genome.k_nn, max_cand_vehs=10, forbid_outsourced=forbid_outsourced_first
            )
            f_moves = []
            for vobj in c_vehs:
                for sc, _c, _om, tidx, rt in _eval_moves_for_farm_veh(f, vobj, eps):
                    f_moves.append((sc, int(vobj["id"]), tidx, rt))
            if not f_moves:
                for alt_eps in (eps, float("inf")):
                    for vobj in geo["farm_rank_vehs"][f]:
                        for sc, _c, _om, tidx, rt in _eval_moves_for_farm_veh(f, vobj, alt_eps):
                            f_moves.append((sc, int(vobj["id"]), tidx, rt))
                    if f_moves:
                        break
            if not f_moves:
                return None, touched_vehs
            f_moves.sort(key=lambda x: x[0])
            pick_idx = 1 if (len(f_moves) > 1 and op_name != "biosecure_wash" and rng.random() < 0.12) else 0
            _, win_vid, win_tidx, win_rt = f_moves[pick_idx]
            ok_a, _, _ = _apply_cand(f, win_vid, win_tidx, win_rt)
            if not ok_a:
                return None, touched_vehs

    return cur, touched_vehs


def _compress_outsourced_trips(
    fast: FastVrp9cEngine,
    geo: dict[str, Any],
    state: FastState,
    eps_cap: float,
    genome: HgsLnsGenome,
    rng: random.Random,
    pool: dict[Any, RouteCol],
) -> tuple[FastState, set[int]]:
    """Loop 1 Outsourced Fleet Compression: move or absorb vtype==2 trips onto owned vehicles."""
    p = fast.p
    veh_map = geo["veh_map"]
    cur = state.clone()
    touched: set[int] = set()

    out_vehs = [vid for vid, cols in cur.veh_cols.items() if cols and int(veh_map[vid]["type"]) == 2]
    if not out_vehs:
        return cur, touched

    owned_by_depot: dict[int, list[int]] = {d: [] for d in p.depots}
    for v in p.raw["vehicles"]:
        if int(v["type"]) < 2:
            owned_by_depot[int(v["home_depot"])].append(int(v["id"]))

    # Pass 1: Whole-trip migration to owned vehicles (eliminates -2000 surcharge verbatim)
    rng.shuffle(out_vehs)
    for ovid in out_vehs:
        cols_o = list(cur.veh_cols[ovid])
        kept_o: list[RouteCol] = []
        moved_any = False
        for col in cols_o:
            if not all(0 in p.allowed_types[f] or 1 in p.allowed_types[f] for f in col.farms):
                kept_o.append(col)
                continue
            migrated = False
            # Prefer same depot owned vehicles first, then nearest other depots
            dep_order = sorted(p.depots, key=lambda d: (0 if d == col.depot else 1, p.dist_float[(d, col.farms[0])]))
            for ndep in dep_order:
                for nvid in owned_by_depot[ndep]:
                    if len(cur.veh_cols[nvid]) >= p.max_trips_per_vehicle:
                        continue
                    nvt = int(veh_map[nvid]["type"])
                    if any(nvt not in p.allowed_types[f] for f in col.farms):
                        continue
                    new_rt = (ndep,) + col.route[1:-1] + (ndep,)
                    ncol = fast.eval_trip(ndep, nvt, new_rt)
                    if ncol is None or ncol.cost >= col.cost - 10.0:
                        continue
                    # Check ws_rem & eps_cap
                    ws_rem = cur.ws_rem()
                    if any(ncol.wuse[wi] - col.wuse[wi] > ws_rem[wi] for wi in range(p.n_active_ws)):
                        continue
                    oM, oR = cur.other_peak_except({(ovid, cols_o.index(col))})
                    nM = max(oM, ncol.omega_tfn[1])
                    nR = max(oR, ncol.omega_tfn[2])
                    if nR - fast.alpha * (nR - nM) > eps_cap + 1e-6:
                        continue
                    ok_s, deps_s = _check_schedule_fast(fast, ndep, cur.veh_cols[nvid] + [ncol])
                    if ok_s:
                        pool[(ncol.group_key, ncol.route)] = ncol
                        cur.veh_cols[nvid].append(ncol)
                        cur.veh_deps[nvid] = deps_s
                        touched.add(nvid)
                        migrated = True
                        moved_any = True
                        break
                if migrated:
                    break
            if not migrated:
                kept_o.append(col)
        if moved_any:
            _, deps_o = _check_schedule_fast(fast, int(veh_map[ovid]["home_depot"]), kept_o)
            cur.veh_cols[ovid] = kept_o
            cur.veh_deps[ovid] = deps_o
            cur.recompute_globals()
            touched.add(ovid)

    # Pass 2: Break one remaining outsourced trip and reinsert onto owned trucks if strictly cheaper
    rem_out = [(vid, tidx, c) for vid, cols in cur.veh_cols.items() if int(veh_map[vid]["type"]) == 2 for tidx, c in enumerate(cols)]
    if rem_out:
        vid_x, tidx_x, col_x = max(rem_out, key=lambda x: x[2].cost)
        trial = cur.clone()
        ejected = list(col_x.farms)
        tlist = list(trial.veh_cols[vid_x])
        tlist.pop(tidx_x)
        _, deps_t = _check_schedule_fast(fast, int(veh_map[vid_x]["home_depot"]), tlist)
        trial.veh_cols[vid_x] = tlist
        trial.veh_deps[vid_x] = deps_t
        trial.recompute_globals()
        repaired, t_rep = _repair_state_fast(
            fast, geo, trial, ejected, "regret2", eps_cap, genome, rng, pool, forbid_outsourced_first=True
        )
        if repaired is not None and repaired.omega_defuzz <= eps_cap + 1e-6 and repaired.total_cost < cur.total_cost - 1e-4:
            cur = repaired
            touched.update(t_rep)
            touched.add(vid_x)

    return cur, touched


def _run_biosecurity_vnd(
    fast: FastVrp9cEngine,
    geo: dict[str, Any],
    state: FastState,
    eps_cap: float,
    touched_vehs: set[int],
    genome: HgsLnsGenome,
    pool: dict[Any, RouteCol],
    risk_tie_weight: float = 0.05,
    deadline: float | None = None,
) -> FastState:
    """Loop 1 9C Biosecurity VND:
    1. C++17 Intra-Trip Polish (2-opt, Or-opt(1,2), Wash-Prune & Theorem-14 Wash-Shift)
    2. Spatial k-NN Same-Depot Inter-Trip Relocate(1)
    3. Owned Same-Depot 2-Trip Merge (eliminates deadhead depot legs)
    """
    p = fast.p
    veh_map = geo["veh_map"]
    cur = state.clone()

    target_vids = sorted(
        cur.veh_cols.keys() if genome.vnd_mode == "periodic_full" else (touched_vehs & set(cur.veh_cols.keys()))
    )
    # Also always include vehicle holding the global bottleneck risk peak
    if cur.omega_defuzz > 0.0:
        for vid, cols in cur.veh_cols.items():
            if any(abs(c.omega_tfn[2] - cur.omR) <= 1e-5 or abs(c.omega_tfn[1] - cur.omM) <= 1e-5 for c in cols):
                if vid not in target_vids:
                    target_vids.append(vid)

    # 1. Intra-trip C++17 Polish
    for vid in target_vids:
        if deadline is not None and time.perf_counter() >= deadline:
            break
        vobj = veh_map[vid]
        dep = int(vobj["home_depot"])
        vt = int(vobj["type"])
        vcols = cur.veh_cols[vid]
        for tidx in range(len(vcols)):
            old_col = vcols[tidx]
            cand_ws = sorted(p.active_stations, key=lambda w: p.dist_float[(old_col.farms[-1], w)] + p.dist_float[(w, dep)])[:4]
            oM, oR = cur.other_peak_except({(vid, tidx)})
            pol_col = fast.polish_trip(
                dep, vt, vcols, tidx, cur.ws_rem(), oM, oR, eps_cap, risk_tie_weight, cand_ws
            )
            if pol_col is not None:
                pool[(pol_col.group_key, pol_col.route)] = pol_col
                new_list = list(vcols)
                new_list[tidx] = pol_col
                ok_s, deps_s = _check_schedule_fast(fast, dep, new_list)
                if ok_s:
                    cur.veh_cols[vid] = new_list
                    cur.veh_deps[vid] = deps_s
                    cur.recompute_globals()
                    vcols = cur.veh_cols[vid]

    # 2. Fast Spatial k-NN Same-Depot Relocate(1) (fixed vid1 == vid2 + farm_loc sync)
    moves_done = 0
    farm_loc: dict[int, tuple[int, int]] = {}
    for vid, cols in cur.veh_cols.items():
        for tidx, col in enumerate(cols):
            for f in col.farms:
                farm_loc[f] = (vid, tidx)

    max_src = 48 if genome.vnd_mode == "periodic_full" else 18
    cand_src = sorted(
        [(vid, tidx, c.cost / max(1, len(c.farms))) for vid in target_vids for tidx, c in enumerate(cur.veh_cols[vid])],
        key=lambda x: -x[2],
    )[:max_src]

    for vid1, tidx1, _ in cand_src:
        if moves_done >= genome.vnd_max_inter_moves or (deadline is not None and time.perf_counter() >= deadline):
            break
        if tidx1 >= len(cur.veh_cols[vid1]):
            continue
        col1 = cur.veh_cols[vid1][tidx1]
        dep1 = col1.depot
        vt1 = col1.vtype
        ws_set = fast.ws_set

        for f in list(col1.farms):
            if moves_done >= genome.vnd_max_inter_moves or tidx1 >= len(cur.veh_cols[vid1]):
                break
            col1 = cur.veh_cols[vid1][tidx1]
            if f not in col1.farms:
                continue

            # Cross-depot & same-depot k-NN destination trips
            dest_trips: list[tuple[int, int]] = []
            seen_dt: set[tuple[int, int]] = {(vid1, tidx1)}
            for nb in geo["knn_farms"][f][:10]:
                loc = farm_loc.get(nb)
                if loc is not None and loc not in seen_dt:
                    vid2, tidx2 = loc
                    if tidx2 >= len(cur.veh_cols[vid2]):
                        continue
                    vt2 = int(veh_map[vid2]["type"])
                    if vt2 in p.allowed_types[f]:
                        seen_dt.add(loc)
                        dest_trips.append(loc)
            if not dest_trips:
                continue

            # Build residual col1 without f (with wash cleanup / trailing high repair)
            rem_rt = [u for u in col1.route if u != f]
            cleaned = [rem_rt[0]]
            for u in rem_rt[1:]:
                if u in ws_set and (cleaned[-1] in ws_set or len(cleaned) == 1):
                    continue
                cleaned.append(u)
            while len(cleaned) > 2 and cleaned[-2] in ws_set and not any(x in fast.farm_set for x in cleaned[1:-1]):
                cleaned.pop(-2)

            rem_f = [x for x in cleaned if x in fast.farm_set]
            new_col1: RouteCol | None = None
            drop_col1 = (len(rem_f) == 0)
            if not drop_col1:
                new_col1 = fast.eval_trip(dep1, vt1, cleaned)
                if new_col1 is None and rem_f[-1] in p.high_farms:
                    for w_rep in geo["ws_ranked_by_farm"][rem_f[-1]][:2]:
                        new_col1 = fast.eval_trip(dep1, vt1, cleaned[:-1] + [w_rep, dep1])
                        if new_col1 is not None:
                            break
                if new_col1 is None:
                    continue

            moved_f = False
            for vid2, tidx2 in dest_trips[:4]:
                if tidx2 >= len(cur.veh_cols[vid2]) or (vid1 == vid2 and tidx1 == tidx2):
                    continue
                col2 = cur.veh_cols[vid2][tidx2]
                oM2, oR2 = cur.other_peak_except({(vid1, tidx1), (vid2, tidx2)})
                base_c12 = col1.cost + col2.cost
                new_c1 = 0.0 if drop_col1 else new_col1.cost
                rt2 = list(col2.route)
                best_new_col2: RouteCol | None = None
                for pos in range(1, len(rt2)):
                    cand_rt2 = tuple(rt2[:pos] + [f] + rt2[pos:])
                    nc2 = fast.eval_trip(col2.depot, col2.vtype, cand_rt2)
                    if nc2 is None and f in p.high_farms:
                        w_near = geo["ws_ranked_by_farm"][f][0] if geo["ws_ranked_by_farm"][f] else None
                        if w_near is not None:
                            nc2 = fast.eval_trip(col2.depot, col2.vtype, tuple(rt2[:pos] + [f, w_near] + rt2[pos:]))
                    if nc2 is None:
                        continue
                    if new_c1 + nc2.cost >= base_c12 - 1e-4:
                        continue
                    nM = max(oM2, nc2.omega_tfn[1], 0.0 if drop_col1 else new_col1.omega_tfn[1])
                    nR = max(oR2, nc2.omega_tfn[2], 0.0 if drop_col1 else new_col1.omega_tfn[2])
                    if nR - fast.alpha * (nR - nM) > eps_cap + 1e-6:
                        continue
                    w_ok = True
                    for wi in range(p.n_active_ws):
                        nw = cur.ws_used[wi] - col1.wuse[wi] - col2.wuse[wi] + (0 if drop_col1 else new_col1.wuse[wi]) + nc2.wuse[wi]
                        if nw > p.ws_cap:
                            w_ok = False
                            break
                    if not w_ok:
                        continue
                    if best_new_col2 is None or nc2.cost < best_new_col2.cost:
                        best_new_col2 = nc2

                if best_new_col2 is not None:
                    if vid1 == vid2:
                        same_list = list(cur.veh_cols[vid1])
                        same_list[tidx2] = best_new_col2
                        if drop_col1:
                            same_list.pop(tidx1)
                        else:
                            same_list[tidx1] = new_col1
                        ok_s, deps_s = _check_schedule_fast(fast, dep1, same_list)
                        if not ok_s:
                            continue
                        cur.veh_cols[vid1] = same_list
                        cur.veh_deps[vid1] = deps_s
                        for ti_r, rc_r in enumerate(same_list):
                            for rf_r in rc_r.farms:
                                farm_loc[rf_r] = (vid1, ti_r)
                    else:
                        v2_list = list(cur.veh_cols[vid2])
                        v2_list[tidx2] = best_new_col2
                        ok2, deps2 = _check_schedule_fast(fast, col2.depot, v2_list)
                        if not ok2:
                            continue
                        v1_list = list(cur.veh_cols[vid1])
                        if drop_col1:
                            v1_list.pop(tidx1)
                        else:
                            v1_list[tidx1] = new_col1
                        ok1, deps1 = _check_schedule_fast(fast, dep1, v1_list)
                        if not ok1:
                            continue
                        cur.veh_cols[vid1] = v1_list
                        cur.veh_deps[vid1] = deps1
                        cur.veh_cols[vid2] = v2_list
                        cur.veh_deps[vid2] = deps2
                        for ti_r, rc_r in enumerate(v1_list):
                            for rf_r in rc_r.farms:
                                farm_loc[rf_r] = (vid1, ti_r)
                        for ti_r, rc_r in enumerate(v2_list):
                            for rf_r in rc_r.farms:
                                farm_loc[rf_r] = (vid2, ti_r)

                    pool[(best_new_col2.group_key, best_new_col2.route)] = best_new_col2
                    if new_col1 is not None:
                        pool[(new_col1.group_key, new_col1.route)] = new_col1
                    cur.recompute_globals()
                    moves_done += 1
                    moved_f = True
                    break
            if moved_f and drop_col1:
                break

    # 2b. Fast Spatial k-NN Inter-Trip Swap(1, 1)
    swap_done = 0
    swap_cap = max(8, genome.vnd_max_inter_moves // 2)
    for vid1 in target_vids[:24]:
        if swap_done >= swap_cap or (deadline is not None and time.perf_counter() >= deadline):
            break
        for tidx1 in range(len(cur.veh_cols[vid1])):
            if swap_done >= swap_cap or tidx1 >= len(cur.veh_cols[vid1]):
                break
            col1 = cur.veh_cols[vid1][tidx1]
            dep1, vt1 = col1.depot, col1.vtype
            swapped_t1 = False
            for f1 in list(col1.farms):
                if swapped_t1 or swap_done >= swap_cap:
                    break
                for f2 in geo["knn_farms"][f1][:6]:
                    loc2 = farm_loc.get(f2)
                    if loc2 is None:
                        continue
                    vid2, tidx2 = loc2
                    if (vid1 == vid2 and tidx1 == tidx2) or tidx2 >= len(cur.veh_cols[vid2]):
                        continue
                    col2 = cur.veh_cols[vid2][tidx2]
                    if f2 not in col2.farms or f1 in col2.farms:
                        continue
                    dep2, vt2 = col2.depot, col2.vtype
                    if vt1 not in p.allowed_types[f2] or vt2 not in p.allowed_types[f1]:
                        continue
                    rt1_sw = tuple(f2 if u == f1 else u for u in col1.route)
                    rt2_sw = tuple(f1 if u == f2 else u for u in col2.route)
                    nc1 = fast.eval_trip(dep1, vt1, rt1_sw)
                    nc2 = fast.eval_trip(dep2, vt2, rt2_sw)
                    if nc1 is None or nc2 is None:
                        continue
                    if nc1.cost + nc2.cost >= col1.cost + col2.cost - 1e-4:
                        continue
                    oM2, oR2 = cur.other_peak_except({(vid1, tidx1), (vid2, tidx2)})
                    nM = max(oM2, nc1.omega_tfn[1], nc2.omega_tfn[1])
                    nR = max(oR2, nc1.omega_tfn[2], nc2.omega_tfn[2])
                    if nR - fast.alpha * (nR - nM) > eps_cap + 1e-6:
                        continue
                    if any(cur.ws_used[wi] - col1.wuse[wi] - col2.wuse[wi] + nc1.wuse[wi] + nc2.wuse[wi] > p.ws_cap for wi in range(p.n_active_ws)):
                        continue
                    if vid1 == vid2:
                        slist = list(cur.veh_cols[vid1])
                        slist[tidx1] = nc1
                        slist[tidx2] = nc2
                        ok_s, deps_s = _check_schedule_fast(fast, dep1, slist)
                        if not ok_s:
                            continue
                        cur.veh_cols[vid1] = slist
                        cur.veh_deps[vid1] = deps_s
                    else:
                        v1l = list(cur.veh_cols[vid1]); v1l[tidx1] = nc1
                        ok1, d1 = _check_schedule_fast(fast, dep1, v1l)
                        if not ok1:
                            continue
                        v2l = list(cur.veh_cols[vid2]); v2l[tidx2] = nc2
                        ok2, d2 = _check_schedule_fast(fast, dep2, v2l)
                        if not ok2:
                            continue
                        cur.veh_cols[vid1], cur.veh_deps[vid1] = v1l, d1
                        cur.veh_cols[vid2], cur.veh_deps[vid2] = v2l, d2
                    pool[(nc1.group_key, nc1.route)] = nc1
                    pool[(nc2.group_key, nc2.route)] = nc2
                    farm_loc[f1] = (vid2, tidx2)
                    farm_loc[f2] = (vid1, tidx1)
                    cur.recompute_globals()
                    swap_done += 1
                    swapped_t1 = True
                    break

    # 3. Same-depot 2-Trip Merge across vehicles (eliminates depot deadhead legs)
    by_dep_owned: dict[int, list[int]] = {d: [] for d in p.depots}
    for vid in cur.veh_cols:
        if int(veh_map[vid]["type"]) < 2 and cur.veh_cols[vid]:
            by_dep_owned[int(veh_map[vid]["home_depot"])].append(vid)

    merge_cap = 40 if genome.vnd_mode == "periodic_full" else 16
    merge_done = 0
    for dep, dep_vids in by_dep_owned.items():
        if merge_done >= merge_cap or (deadline is not None and time.perf_counter() >= deadline):
            break
        short_trips: list[tuple[int, int, RouteCol]] = []
        for vid in dep_vids:
            for tidx, col in enumerate(cur.veh_cols[vid]):
                if len(col.farms) <= 4:
                    short_trips.append((vid, tidx, col))
        used_trip_keys: set[tuple[int, int]] = set()
        for a_idx in range(len(short_trips)):
            if merge_done >= merge_cap or (deadline is not None and time.perf_counter() >= deadline):
                break
            v1, t1, c1 = short_trips[a_idx]
            if (v1, t1) in used_trip_keys or t1 >= len(cur.veh_cols[v1]) or cur.veh_cols[v1][t1] is not c1:
                continue
            for b_idx in range(a_idx + 1, len(short_trips)):
                v2, t2, c2 = short_trips[b_idx]
                if (
                    (v2, t2) in used_trip_keys
                    or t2 >= len(cur.veh_cols[v2])
                    or cur.veh_cols[v2][t2] is not c2
                    or (v1 == v2 and t1 == t2)
                ):
                    continue
                if len(c1.farms) + len(c2.farms) > 7:
                    continue
                if min(p.dist_float[(c1.farms[-1], c2.farms[0])], p.dist_float[(c2.farms[-1], c1.farms[0])]) > 55.0:
                    continue
                # Pick compatible owned vtype (prefer larger of c1, c2 if allowed for all farms)
                target_v = v1 if int(veh_map[v1]["type"]) >= int(veh_map[v2]["type"]) else v2
                target_vt = int(veh_map[target_v]["type"])
                if any(target_vt not in p.allowed_types[f] for f in c1.farms + c2.farms):
                    continue
                other_v = v2 if target_v == v1 else v1
                c_first, c_second = (c1, c2) if p.dist_float[(c1.farms[-1], c2.farms[0])] <= p.dist_float[(c2.farms[-1], c1.farms[0])] else (c2, c1)
                cand_rt = c_first.route[:-1] + c_second.route[1:]
                mc = fast.eval_trip(dep, target_vt, cand_rt)
                if mc is None or mc.cost >= c1.cost + c2.cost - 1e-4:
                    continue
                oM, oR = cur.other_peak_except({(v1, t1), (v2, t2)})
                nM = max(oM, mc.omega_tfn[1])
                nR = max(oR, mc.omega_tfn[2])
                if nR - fast.alpha * (nR - nM) > eps_cap + 1e-6:
                    continue
                if any(cur.ws_used[wi] - c1.wuse[wi] - c2.wuse[wi] + mc.wuse[wi] > p.ws_cap for wi in range(p.n_active_ws)):
                    continue

                if v1 == v2:
                    nlist = [c for idx_c, c in enumerate(cur.veh_cols[v1]) if idx_c not in (t1, t2)]
                    nlist.append(mc)
                    ok_m, deps_m = _check_schedule_fast(fast, dep, nlist)
                    if not ok_m:
                        continue
                    cur.veh_cols[v1] = nlist
                    cur.veh_deps[v1] = deps_m
                else:
                    # Remove from other_v, replace on target_v
                    target_t = t1 if target_v == v1 else t2
                    other_t = t2 if target_v == v1 else t1
                    tlist = list(cur.veh_cols[target_v])
                    tlist[target_t] = mc
                    ok_t, deps_t = _check_schedule_fast(fast, dep, tlist)
                    if not ok_t:
                        continue
                    olist = list(cur.veh_cols[other_v])
                    olist.pop(other_t)
                    ok_o, deps_o = _check_schedule_fast(fast, dep, olist)
                    if not ok_o:
                        continue
                    cur.veh_cols[target_v] = tlist
                    cur.veh_deps[target_v] = deps_t
                    cur.veh_cols[other_v] = olist
                    cur.veh_deps[other_v] = deps_o

                pool[(mc.group_key, mc.route)] = mc
                cur.recompute_globals()
                used_trip_keys.add((v1, t1))
                used_trip_keys.add((v2, t2))
                merge_done += 1
                break

    return cur


def _select_destroy_farms(
    fast: FastVrp9cEngine,
    geo: dict[str, Any],
    state: FastState,
    op_name: str,
    q_cnt: int,
    genome: HgsLnsGenome,
    rng: random.Random,
    force_bottleneck: bool = False,
) -> set[int]:
    p = fast.p
    all_farms = p.farms
    q = max(2, min(len(all_farms) - 1, q_cnt))

    if force_bottleneck:
        # Target trips generating current peak Omega_late + spatial k-NN neighbors
        all_cols = [c for cols in state.veh_cols.values() for c in cols]
        all_cols.sort(key=lambda c: (-c.omega_defuzz, -c.cost))
        chosen: set[int] = set()
        for col in all_cols[:4]:
            chosen.update(col.farms)
            if chosen:
                seed_b = next(iter(col.farms))
                for nb in geo["knn_farms"][seed_b][:8]:
                    chosen.add(nb)
                    if len(chosen) >= q:
                        break
            if len(chosen) >= q:
                break
        return set(list(chosen)[: max(q, len(chosen))])

    if op_name == "random":
        return set(rng.sample(all_farms, q))

    if op_name == "trip_ruin":
        veh_map = geo["veh_map"]
        non_empty = [(int(veh_map[vid]["type"]), c) for vid, cols in state.veh_cols.items() for c in cols]
        non_empty.sort(key=lambda x: (0 if x[0] == 2 else 1, -(x[1].cost / max(1, len(x[1].farms)))))
        chosen = set()
        top_sl = non_empty[: max(3, len(non_empty) // 4)]
        rng.shuffle(top_sl)
        for _, c in top_sl:
            chosen.update(c.farms)
            if len(chosen) >= q:
                break
        while len(chosen) < q:
            chosen.add(rng.choice(all_farms))
        return set(list(chosen)[: max(q, len(chosen))])

    if op_name == "worst_cost":
        scores: list[tuple[float, int]] = []
        for cols in state.veh_cols.values():
            for c in cols:
                avg = c.cost / max(1, len(c.farms))
                for f in c.farms:
                    scores.append((avg + 0.25 * p.dist_float[(c.depot, f)], f))
        scores.sort(reverse=True)
        pool_f = [f for _, f in scores[: min(len(scores), q * 3)]]
        out: set[int] = set()
        while len(out) < q and pool_f:
            out.add(pool_f.pop(int((rng.random() ** 2) * len(pool_f))))
        return out

    if op_name == "worst_risk":
        scores_r = []
        for cols in state.veh_cols.values():
            for c in cols:
                for f in c.farms:
                    scores_r.append((c.omega_defuzz + (15.0 if f in p.high_farms else 0.0), f))
        scores_r.sort(reverse=True)
        pool_f = [f for _, f in scores_r[: min(len(scores_r), q * 3)]]
        out = set()
        while len(out) < q and pool_f:
            out.add(pool_f.pop(int((rng.random() ** 2) * len(pool_f))))
        return out

    # Fast spatial k-NN Shaw removal
    seed_f = rng.choice(all_farms)
    out = {seed_f}
    cands = list(geo["knn_farms"][seed_f])
    for nb in cands:
        if len(out) >= q:
            break
        if rng.random() < 0.78:
            out.add(nb)
    while len(out) < q:
        out.add(rng.choice(all_farms))
    return out


def _pareto_set_cover_crossover(
    fast: FastVrp9cEngine,
    geo: dict[str, Any],
    p1: FastState,
    p2: FastState,
    eps_cap: float,
    genome: HgsLnsGenome,
    rng: random.Random,
    pool: dict[Any, RouteCol],
    deadline: float | None = None,
) -> FastState | None:
    """Loop 2 Fast Deadline-Guarded MILP-Free Pareto Set-Cover Route-Pool Recombination."""
    if deadline is not None and time.perf_counter() >= deadline - 0.12:
        return None
    p = fast.p
    cand_cols_map: dict[tuple[tuple[int, int], tuple[int, ...]], RouteCol] = {}
    for s in (p1, p2):
        for cols in s.veh_cols.values():
            for c in cols:
                if c.omega_defuzz <= eps_cap + 1e-6:
                    cand_cols_map[(c.group_key, c.route)] = c
    extra = [c for c in pool.values() if c.omega_defuzz <= eps_cap + 1e-6 and len(c.farms) >= 2]
    if len(extra) > 100:
        extra.sort(key=lambda c: c.cost / max(1, len(c.farms)))
        extra = extra[:100]
    for c in extra:
        cand_cols_map.setdefault((c.group_key, c.route), c)

    cands = list(cand_cols_map.values())
    cands.sort(key=lambda c: (c.cost / max(1, len(c.farms)) + 0.1 * c.omega_defuzz + rng.uniform(-2.0, 2.0)))

    veh_cols: dict[int, list[RouteCol]] = {int(v["id"]): [] for v in p.raw["vehicles"]}
    veh_deps: dict[int, list[float]] = {int(v["id"]): [] for v in p.raw["vehicles"]}
    covered_mask = 0
    ws_used = [0] * p.n_active_ws

    for c in cands:
        if covered_mask & c.farm_mask:
            continue
        if any(ws_used[wi] + c.wuse[wi] > p.ws_cap for wi in range(p.n_active_ws)):
            continue
        vehs = p.vehicles_by_group.get(c.group_key, [])
        for vobj in vehs:
            vid = int(vobj["id"])
            if len(veh_cols[vid]) >= p.max_trips_per_vehicle:
                continue
            ok, deps = _check_schedule_fast(fast, c.depot, veh_cols[vid] + [c])
            if ok:
                veh_cols[vid].append(c)
                veh_deps[vid] = deps
                covered_mask |= c.farm_mask
                for wi in range(p.n_active_ws):
                    ws_used[wi] += c.wuse[wi]
                break

    uncovered = [f for f in p.farms if not (covered_mask & (1 << p.farm_to_idx[f]))]
    base_state = FastState(fast, veh_cols, veh_deps)
    if not uncovered:
        return base_state
    # Fast greedy_cost repair (O(|U| * k) instead of slow O(|U|^2) regret2) with strict deadline guard
    repaired, touched = _repair_state_fast(
        fast, geo, base_state, uncovered, "greedy_cost", eps_cap, genome, rng, pool
    )
    if repaired is None:
        return None
    if genome.use_vnd and (deadline is None or time.perf_counter() < deadline - 0.05):
        g_pol = HgsLnsGenome(use_vnd=True, vnd_mode="touched_plus_bottleneck", vnd_max_inter_moves=12)
        repaired = _run_biosecurity_vnd(fast, geo, repaired, eps_cap, touched, g_pol, pool, deadline=deadline)
    return repaired


def _build_greedy_clustered_state(
    fast: FastVrp9cEngine,
    geo: dict[str, Any],
    eps_cap: float,
    genome: HgsLnsGenome,
    rng: random.Random,
    pool: dict[Any, RouteCol],
    prefer_biosecure: bool = False,
    n_starts: int = 2,
) -> FastState | None:
    """Farthest-Seed Clarke-Wright Savings Packer (`vtype=0` V_small first, `vtype=1` next, 0 MILP)."""
    p = fast.p
    v_small_farms = {f for f in p.farms if len(p.allowed_types[f]) == 1}
    best_overall: FastState | None = None

    for s_idx in range(n_starts):
        veh_cols: dict[int, list[RouteCol]] = {int(v["id"]): [] for v in p.raw["vehicles"]}
        veh_deps: dict[int, list[float]] = {int(v["id"]): [] for v in p.raw["vehicles"]}
        ws_used = [0] * p.n_active_ws
        unassigned = set(p.farms)
        run_omM = 0.0
        run_omR = 0.0

        vehs_v0 = [v for v in p.raw["vehicles"] if int(v["type"]) == 0]
        vehs_v1 = [v for v in p.raw["vehicles"] if int(v["type"]) == 1]

        def _accepts_peak(col_try: RouteCol) -> bool:
            if math.isinf(eps_cap):
                return True
            nM = max(run_omM, col_try.omega_tfn[1])
            nR = max(run_omR, col_try.omega_tfn[2])
            return (nR - fast.alpha * (nR - nM)) <= eps_cap + 1e-6

        def _fill_vehicle_class(vehs_cls: list[dict[str, Any]], only_while_small: bool) -> None:
            nonlocal run_omM, run_omR
            v_order = list(vehs_cls)
            if s_idx > 0:
                rng.shuffle(v_order)
            for _round in range(p.max_trips_per_vehicle):
                if not unassigned or (only_while_small and not (unassigned & v_small_farms)):
                    break
                progress = False
                for vobj in v_order:
                    if not unassigned or (only_while_small and not (unassigned & v_small_farms)):
                        break
                    vid = int(vobj["id"])
                    dep = int(vobj["home_depot"])
                    vt = int(vobj["type"])
                    if len(veh_cols[vid]) >= p.max_trips_per_vehicle:
                        continue

                    compat_u = [f for f in unassigned if vt in p.allowed_types[f]]
                    if only_while_small:
                        compat_s = [f for f in compat_u if f in v_small_farms]
                        if not compat_s:
                            continue
                        compat_u = compat_s
                    if not compat_u:
                        continue

                    jit = 0.0 if s_idx == 0 else rng.uniform(-4.0, 4.0)
                    compat_u.sort(
                        key=lambda f: (
                            0 if p.dist_float[(dep, f)] <= min(p.dist_float[(d2, f)] for d2 in p.depots) + 6.0 else 1,
                            -(p.dist_float[(dep, f)] + jit),
                        )
                    )
                    seed_f = compat_u[0]
                    best_col: RouteCol | None = None
                    if seed_f not in p.high_farms and not prefer_biosecure:
                        c0 = fast.eval_trip(dep, vt, (dep, seed_f, dep))
                        if c0 is not None and _accepts_peak(c0):
                            best_col = c0
                    if best_col is None:
                        ws_opts = sorted(
                            [w for w in p.active_stations if ws_used[p.ws_to_idx[w]] < p.ws_cap],
                            key=lambda w: p.dist_float[(seed_f, w)] + p.dist_float[(w, dep)],
                        )
                        for w in ws_opts[:3]:
                            c0 = fast.eval_trip(dep, vt, (dep, seed_f, w, dep))
                            if c0 is not None and _accepts_peak(c0):
                                best_col = c0
                                break
                    if best_col is None:
                        continue

                    max_f_trip = 5 if vt == 0 else 7
                    while len(best_col.farms) < max_f_trip:
                        cand_pool_list: list[int] = []
                        seen_cp: set[int] = set(best_col.farms)
                        for cf in best_col.farms:
                            for nb in geo["knn_farms"][cf][:10]:
                                if nb in unassigned and nb not in seen_cp and vt in p.allowed_types[nb]:
                                    seen_cp.add(nb)
                                    cand_pool_list.append(nb)
                                    if len(cand_pool_list) >= 16:
                                        break
                            if len(cand_pool_list) >= 16:
                                break
                        if not cand_pool_list:
                            break

                        avail_ws = [w for w in p.active_stations if ws_used[p.ws_to_idx[w]] < p.ws_cap]
                        cur_f_seq = list(best_col.farms)
                        best_gain = 2.0
                        best_ext: RouteCol | None = None

                        for cand_f in cand_pool_list:
                            standalone_proxy = 2.0 * float(p.dist_int[(dep, cand_f)])
                            for pos in range(len(cur_f_seq) + 1):
                                f_seq = cur_f_seq[:pos] + [cand_f] + cur_f_seq[pos:]
                                rt_cands: list[list[int]] = []
                                has_h = any(x in p.high_farms for x in f_seq)
                                if not has_h and not prefer_biosecure:
                                    rt_cands.append([dep] + f_seq + [dep])
                                if avail_ws:
                                    w_end = min(avail_ws, key=lambda w: p.dist_float[(f_seq[-1], w)] + p.dist_float[(w, dep)])
                                    rt_cands.append([dep] + f_seq + [w_end, dep])
                                    if prefer_biosecure or any(x in p.high_farms for x in f_seq[:-1]):
                                        h_pos = next((i for i, x in enumerate(f_seq) if x in p.high_farms), len(f_seq) // 2)
                                        if h_pos < len(f_seq) - 1:
                                            w_mid = min(avail_ws, key=lambda w: p.dist_float[(f_seq[h_pos], w)])
                                            rt_cands.append(
                                                [dep] + f_seq[: h_pos + 1] + [w_mid] + f_seq[h_pos + 1 :]
                                                + ([w_end] if f_seq[-1] in p.high_farms else []) + [dep]
                                            )

                                for rt_try in rt_cands:
                                    ct = fast.eval_trip(dep, vt, rt_try)
                                    if ct is None or not _accepts_peak(ct):
                                        continue
                                    if any(ws_used[wi] + ct.wuse[wi] > p.ws_cap for wi in range(p.n_active_ws)):
                                        continue
                                    savings = (best_col.cost + standalone_proxy) - ct.cost
                                    if savings > best_gain:
                                        ok_s, _ = _check_schedule_fast(fast, dep, veh_cols[vid] + [ct])
                                        if ok_s:
                                            best_gain = savings
                                            best_ext = ct

                        if best_ext is None:
                            break
                        best_col = best_ext

                    cand_ws_pol = sorted(p.active_stations, key=lambda w: p.dist_float[(best_col.farms[-1], w)])[:4]
                    ws_rem_cur = [p.ws_cap - ws_used[wi] for wi in range(p.n_active_ws)]
                    pol = fast.polish_trip(
                        dep, vt, veh_cols[vid] + [best_col], len(veh_cols[vid]),
                        [r + best_col.wuse[wi] for wi, r in enumerate(ws_rem_cur)],
                        run_omM, run_omR, eps_cap, 0.05, cand_ws_pol,
                    )
                    if pol is not None and any(ws_used[wi] + pol.wuse[wi] > p.ws_cap for wi in range(p.n_active_ws)):
                        pol = None
                    final_col = pol if pol is not None else best_col

                    ok_final, deps_final = _check_schedule_fast(fast, dep, veh_cols[vid] + [final_col])
                    if ok_final and not any(ws_used[wi] + final_col.wuse[wi] > p.ws_cap for wi in range(p.n_active_ws)):
                        pool[(final_col.group_key, final_col.route)] = final_col
                        veh_cols[vid].append(final_col)
                        veh_deps[vid] = deps_final
                        for wi in range(p.n_active_ws):
                            ws_used[wi] += final_col.wuse[wi]
                        run_omM = max(run_omM, final_col.omega_tfn[1])
                        run_omR = max(run_omR, final_col.omega_tfn[2])
                        for f in final_col.farms:
                            unassigned.discard(f)
                        progress = True
                if not progress:
                    break

        _fill_vehicle_class(vehs_v0, only_while_small=True)
        _fill_vehicle_class(vehs_v1, only_while_small=False)
        _fill_vehicle_class(vehs_v0, only_while_small=False)

        base_st = FastState(fast, veh_cols, veh_deps)
        if unassigned:
            cand_st, _ = _repair_state_fast(
                fast, geo, base_st, sorted(unassigned), "greedy_cost", eps_cap, genome, rng, pool
            )
        else:
            cand_st = base_st

        if cand_st is not None:
            if best_overall is None or cand_st.total_cost < best_overall.total_cost - 1e-4:
                best_overall = cand_st

    return best_overall


def solve_hgs_lns_9c(
    p: PreparedInstance,
    fast: FastVrp9cEngine,
    witness_entry: dict[str, Any],
    budget_s: float,
    seed: int = 42,
    genome: HgsLnsGenome = HgsLnsGenome(),
    alpha: float = 0.80,
) -> dict[str, Any]:
    """Run 0-MILP Large-Scale Bi-Objective HGS-LNS-9C strictly within `budget_s`."""
    t0 = time.perf_counter()
    deadline = t0 + float(budget_s)
    rng = random.Random(seed)
    tracker = AnytimeArchive(t0, budget_s)
    geo = _build_static_geo(p, max_k=max(24, genome.k_nn + 6))
    pool: dict[tuple[tuple[int, int], tuple[int, ...]], RouteCol] = {}

    archive: list[FastState] = []
    for k in ("cost_witness", "biosecure_witness"):
        if k in witness_entry and witness_entry[k]:
            s = state_from_witness(fast, witness_entry[k], pool)
            archive.append(s)
            tracker.add_record(s.to_record(), now=time.perf_counter())
    if not archive:
        raise RuntimeError(f"No witness on {p.raw['instance_id']}")

    # Warm-up Constructive Savings + Fleet Compression + Multi-Pass VND consolidation
    if genome.use_vnd or genome.use_fleet_compress:
        warm_end = t0 + min(0.28 * budget_s, max(0.35, budget_s - 0.8))
        s0 = archive[0].clone()
        t_init: set[int] = set(s0.veh_cols.keys())
        if genome.use_fleet_compress and time.perf_counter() < warm_end:
            s0, t_c = _compress_outsourced_trips(fast, geo, s0, 55.0, genome, rng, pool)
            t_init.update(t_c)
            st_pack = _build_greedy_clustered_state(fast, geo, 55.0, genome, rng, pool, prefer_biosecure=False, n_starts=2)
            if st_pack is not None:
                archive.append(st_pack)
                tracker.add_record(st_pack.to_record(), now=time.perf_counter())
        if genome.use_vnd and time.perf_counter() < warm_end:
            g_warm = HgsLnsGenome(use_vnd=True, vnd_mode="periodic_full", vnd_max_inter_moves=36)
            anchor_c = min(archive, key=lambda x: x.total_cost).clone()
            for _wp in range(3):
                if time.perf_counter() >= warm_end:
                    break
                prev_c = anchor_c.total_cost
                anchor_c = _run_biosecurity_vnd(fast, geo, anchor_c, 55.0, set(anchor_c.veh_cols.keys()), g_warm, pool, deadline=warm_end)
                archive.append(anchor_c)
                tracker.add_record(anchor_c.to_record(), now=time.perf_counter())
                if prev_c - anchor_c.total_cost < 1.0:
                    break

            if time.perf_counter() < warm_end:
                st_b = _build_greedy_clustered_state(fast, geo, 22.0, genome, rng, pool, prefer_biosecure=True, n_starts=1)
                if st_b is not None:
                    st_b = _run_biosecurity_vnd(
                        fast, geo, st_b, 22.0, set(st_b.veh_cols.keys()), g_warm, pool, deadline=warm_end
                    )
                    archive.append(st_b)
                    tracker.add_record(st_b.to_record(), now=time.perf_counter())

    destroy_ops = ["shaw", "worst_cost", "worst_risk", "trip_ruin", "random"]
    repair_ops = ["regret2", "greedy_cost", "biosecure_wash", "zone_consolidate"]
    d_weights = {
        "shaw": max(0.1, genome.w_shaw),
        "worst_cost": max(0.1, genome.w_worst_cost),
        "worst_risk": max(0.1, genome.w_worst_risk),
        "trip_ruin": max(0.1, genome.w_trip_ruin),
        "random": max(0.1, genome.w_random),
    }
    r_weights = {
        "regret2": max(0.1, genome.w_regret2),
        "greedy_cost": max(0.1, genome.w_greedy_cost),
        "biosecure_wash": max(0.1, genome.w_biosecure_wash),
        "zone_consolidate": max(0.1, genome.w_zone_consolidate),
    }

    if genome.destroy_scale_mode == "sqrt_n":
        q_base = max(5, min(18, int(round(0.85 * genome.destroy_coeff * math.sqrt(p.n_farms)))))
        q_lo, q_hi = max(4, int(round(0.65 * q_base))), min(22, max(6, int(round(1.15 * q_base))))
    else:
        q_lo = max(4, min(12, int(round(0.05 * p.n_farms))))
        q_hi = min(24, max(q_lo + 2, int(round(0.10 * p.n_farms))))

    fixed_grid = (100.0, 55.0, 40.0, 30.0, 22.0, 16.0)
    round_idx = 0
    gap_attempts: dict[tuple[int, int], int] = {}
    phase = 0  # 0=min-cost anchor, 1=floor push, >=2=HV gap / cycle

    while time.perf_counter() < deadline:
        # Select target eps_cap
        if not genome.use_adaptive_hv_eps:
            eps = fixed_grid[round_idx % len(fixed_grid)]
            force_bn_round = False
        else:
            front_pts = extract_pareto_front(
                [(r["cost"], r["omega_defuzz"]) for r in tracker.unique_records], tol=1e-6
            )
            front_pts.sort(key=lambda pt: -pt[1])
            min_om_now = min((pt[1] for pt in front_pts), default=50.0)
            force_bn_round = False
            if phase == 0:
                eps = 100.0
                phase = 1
            elif phase == 1:
                eps = 55.0
                phase = 2
            elif phase <= 3:
                eps = max(10.0, min_om_now - (3.5 if phase == 2 else 2.5))
                force_bn_round = True
                phase += 1
            else:
                # Balanced schedule: Cost polish (eps=100), Floor push, and HV-gap bisection
                roll = round_idx % 4
                if roll == 0:
                    eps = 100.0
                elif roll == 1 and min_om_now > 12.0:
                    eps = max(10.0, min_om_now - 2.0)
                    force_bn_round = True
                elif len(front_pts) >= 2:
                    best_g = None
                    for (c_hi, o_hi), (c_lo, o_lo) in zip(front_pts[:-1], front_pts[1:]):
                        if o_hi - o_lo <= 0.8:
                            continue
                        gk_pair = (int(round(o_hi * 10)), int(round(o_lo * 10)))
                        att = gap_attempts.get(gk_pair, 0)
                        area = max(10.0, c_lo - c_hi) * (o_hi - o_lo)
                        sc = area / (1.0 + 1.5 * att)
                        if best_g is None or sc > best_g[0]:
                            best_g = (sc, 0.5 * (o_hi + o_lo), gk_pair)
                    if best_g is not None:
                        eps = best_g[1]
                        gap_attempts[best_g[2]] = gap_attempts.get(best_g[2], 0) + 1
                    else:
                        eps = fixed_grid[round_idx % len(fixed_grid)]
                else:
                    eps = fixed_grid[round_idx % len(fixed_grid)]

        round_idx += 1
        feas = [s for s in archive if s.omega_defuzz <= eps + 1e-6]
        if feas:
            cur = min(feas, key=lambda s: (s.total_cost, s.omega_defuzz)).clone()
        else:
            cur = min(archive, key=lambda s: (s.omega_defuzz, s.total_cost)).clone()

        best_c, best_o = cur.total_cost, cur.omega_defuzz
        temp = max(15.0, genome.sa_temp_scale * max(200.0, cur.total_cost))

        # Keep archive compact to avoid memory/scan bloat
        if len(archive) > 80:
            front_now = extract_pareto_front([(s.total_cost, s.omega_defuzz) for s in archive], tol=1e-4)
            f_sigs = {(round(c, 3), round(o, 3)) for c, o in front_now}
            kept_arch = [s for s in archive if (round(s.total_cost, 3), round(s.omega_defuzz, 3)) in f_sigs]
            others = [s for s in archive if (round(s.total_cost, 3), round(s.omega_defuzz, 3)) not in f_sigs][-25:]
            archive = kept_arch + others

        burst_iters = 12
        for it in range(burst_iters):
            if time.perf_counter() >= deadline:
                break

            # Periodic Deadline-Guarded MILP-Free Pareto Set-Cover Crossover (Loop 2)
            if (
                genome.use_crossover
                and it == 0
                and (round_idx % max(2, genome.crossover_period) == 0)
                and len(archive) >= 3
                and (deadline - time.perf_counter() > 0.25)
            ):
                feas_p = [s for s in archive if s.omega_defuzz <= eps + 8.0]
                if len(feas_p) >= 2:
                    p1 = min(feas_p, key=lambda s: s.total_cost)
                    p2_pool = [s for s in feas_p if s is not p1]
                    p2 = rng.choice(sorted(p2_pool, key=lambda s: s.omega_defuzz)[: max(2, len(p2_pool) // 2)])
                    x_child = _pareto_set_cover_crossover(fast, geo, p1, p2, eps, genome, rng, pool, deadline=deadline)
                    if x_child is not None:
                        archive.append(x_child)
                        tracker.add_record(x_child.to_record(), now=time.perf_counter())
                        if x_child.omega_defuzz <= eps + 1e-6 and x_child.total_cost < cur.total_cost:
                            cur = x_child

            # Select operators
            d_r = rng.random()
            acc_d = 0.0
            tot_d = sum(d_weights.values())
            d_op = destroy_ops[-1]
            for op in destroy_ops:
                acc_d += d_weights[op] / tot_d
                if acc_d >= d_r:
                    d_op = op
                    break

            r_r = rng.random()
            acc_r = 0.0
            tot_r = sum(r_weights.values())
            r_op = repair_ops[-1]
            for op in repair_ops:
                acc_r += r_weights[op] / tot_r
                if acc_r >= r_r:
                    r_op = op
                    break

            cost_anchor_mode = (eps >= 60.0)
            is_bn = genome.use_bottleneck_ruin and (not cost_anchor_mode) and (
                force_bn_round or rng.random() < genome.bottleneck_ruin_prob
            )
            if is_bn:
                r_op = "biosecure_wash"
            elif cost_anchor_mode and r_op == "biosecure_wash":
                r_op = "regret2"

            q = rng.randint(q_lo, min(p.n_farms - 1, q_hi))
            victims = _select_destroy_farms(fast, geo, cur, d_op, q, genome, rng, force_bottleneck=is_bn)
            partial, unass = _remove_farms_smart(fast, cur, victims, pool)
            cand, touched = _repair_state_fast(fast, geo, partial, unass, r_op, eps, genome, rng, pool)
            if cand is None or time.perf_counter() >= deadline:
                continue

            if genome.use_fleet_compress and (it % max(1, genome.outsourced_crush_freq) == 0):
                cand, tc = _compress_outsourced_trips(fast, geo, cand, eps, genome, rng, pool)
                touched.update(tc)

            if genome.use_vnd and time.perf_counter() < deadline:
                cand = _run_biosecurity_vnd(fast, geo, cand, eps, touched, genome, pool, deadline=deadline)

            archive.append(cand)
            tracker.add_record(cand.to_record(), now=time.perf_counter())

            cur_ok = cur.omega_defuzz <= eps + 1e-6
            cand_ok = cand.omega_defuzz <= eps + 1e-6
            accept = False
            reward = 0.0
            if cand_ok and not cur_ok:
                accept = True
                reward = 7.0
            elif not cand_ok and cur_ok:
                accept = False
            elif not cand_ok and not cur_ok:
                if cand.omega_defuzz < cur.omega_defuzz - 1e-4:
                    accept = True
                    reward = 5.0
            else:
                delta = cand.total_cost - cur.total_cost
                if cand.total_cost < best_c - 1e-4 or (
                    abs(cand.total_cost - best_c) <= 1e-4 and cand.omega_defuzz < best_o - 1e-4
                ):
                    best_c, best_o = cand.total_cost, cand.omega_defuzz
                    accept = True
                    reward = 8.0
                elif delta < -1e-4 or (abs(delta) <= 1e-4 and cand.omega_defuzz < cur.omega_defuzz - 1e-4):
                    accept = True
                    reward = 4.0
                elif rng.random() < math.exp(-delta / max(1e-6, temp)):
                    accept = True
                    reward = 1.0

            if accept:
                cur = cand
            if reward > 0.0:
                d_weights[d_op] = genome.adapt_decay * d_weights[d_op] + (1.0 - genome.adapt_decay) * reward
                r_weights[r_op] = genome.adapt_decay * r_weights[r_op] + (1.0 - genome.adapt_decay) * reward
            temp *= genome.cooling_rate

    fin = tracker.finalize_front()
    fin["method"] = genome.name
    fin["runtime_s"] = time.perf_counter() - t0
    fin["milp_calls"] = 0
    fin["harvested_cols"] = skyline_prune_3d(list(pool.values()), by_group=True)
    return fin
