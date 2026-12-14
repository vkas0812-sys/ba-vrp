#!/usr/bin/env python3
"""Bi-Objective Pure Fixed-Station 9-Constraint + Late-Defuzzification ALNS Engine.

Strictly Pure VRP (`y_bar_w` exogenous, ZERO LRP):
  - Maintains 100% feasibility across G1-G9 + Late-Defuzzification at every step.
  - Exposes configurable `AlnsConfig` operator genome for Evolutionary Heuristic Design.
  - Collects both a verified Bi-Objective Pareto archive and all visited feasible
    elementary `RouteCol` trips (for warm-starting `A2-Beam+ALNS`).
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

from route_engine_9c import (  # noqa: E402
    PreparedInstance,
    RouteCol,
    evaluate_trip_9c,
    simulate_route_timing,
    skyline_prune_3d,
)
from validator import extract_pareto_front  # noqa: E402


@dataclass
class AlnsConfig:
    """Evolvable operator weights & behavioral parameters for Pure VRP 9-Constraint ALNS."""

    name: str = "ALNS-Base-9C"
    # Destroy operator initial weights
    w_random: float = 1.0
    w_worst_cost: float = 1.0
    w_worst_risk: float = 1.0
    w_shaw: float = 1.0
    w_trip_ruin: float = 1.0
    # Repair operator initial weights
    w_greedy_cost: float = 1.0
    w_regret2: float = 1.0
    w_biosecure_wash: float = 1.0
    w_zone_consolidate: float = 1.0
    # Destroy neighborhood scale & Shaw affinities
    destroy_frac_min: float = 0.12
    destroy_frac_max: float = 0.28
    shaw_zone_weight: float = 15.0
    shaw_risk_weight: float = 12.0
    # Repair scoring biases & SA schedule
    new_trip_penalty: float = 18.0
    zone_cross_penalty: float = 12.0
    prewash_high_bias: float = 10.0
    sa_temp_scale: float = 0.04
    cooling_rate: float = 0.94
    adapt_decay: float = 0.80

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "AlnsConfig":
        return cls(**d)


BASELINE_ALNS_CONFIG = AlnsConfig(name="ALNS-Base-9C")


class TripEvalCache:
    """Memoizes exact 9-constraint + Late-Defuzz RouteCol evaluations."""

    def __init__(self, p: PreparedInstance, alpha: float = 0.80) -> None:
        self.p = p
        self.alpha = alpha
        self._cache: dict[tuple[int, int, tuple[int, ...]], RouteCol | None] = {}
        self.harvested: dict[tuple[tuple[int, int], tuple[int, ...]], RouteCol] = {}

    def eval_trip(self, depot: int, vtype: int, route: tuple[int, ...] | list[int]) -> RouteCol | None:
        rt = tuple(int(x) for x in route)
        key = (depot, vtype, rt)
        if key not in self._cache:
            col = evaluate_trip_9c(self.p, depot, vtype, rt, alpha=self.alpha)
            self._cache[key] = col
            if col is not None:
                self.harvested[(col.group_key, col.route)] = col
        return self._cache[key]

    def check_vehicle_schedule(
        self, depot: int, cols: list[RouteCol]
    ) -> tuple[bool, list[float]]:
        """Check G8 sequential reload timing for a physical truck's ordered trips."""
        if len(cols) > self.p.max_trips_per_vehicle:
            return False, []
        dep_times: list[float] = []
        prev_end: float | None = None
        for col in cols:
            dep_t = (
                self.p.tw_open[depot]
                if prev_end is None
                else max(self.p.tw_open[depot], prev_end + self.p.reload_time)
            )
            if dep_t > col.max_dep_time + 1e-9:
                return False, []
            ok, end_t = simulate_route_timing(self.p, col.route, dep_t)
            if not ok:
                return False, []
            dep_times.append(float(dep_t))
            prev_end = end_t
        return True, dep_times


@dataclass
class AlnsSolution:
    """Mutable working Pure VRP solution guaranteed feasible on G1-G9."""

    veh_cols: dict[int, list[RouteCol]]
    veh_deps: dict[int, list[float]]
    total_cost: float
    omega_tfn: tuple[float, float, float]
    omega_defuzz: float
    ws_used: list[int]

    def clone(self) -> "AlnsSolution":
        return AlnsSolution(
            veh_cols={vid: list(cols) for vid, cols in self.veh_cols.items()},
            veh_deps={vid: list(deps) for vid, deps in self.veh_deps.items()},
            total_cost=self.total_cost,
            omega_tfn=self.omega_tfn,
            omega_defuzz=self.omega_defuzz,
            ws_used=list(self.ws_used),
        )

    def to_record(self) -> dict[str, Any]:
        vt: dict[str, list[dict[str, Any]]] = {}
        sel_cols: list[RouteCol] = []
        for vid in sorted(self.veh_cols):
            cols = self.veh_cols[vid]
            deps = self.veh_deps[vid]
            if cols:
                vt[str(vid)] = [
                    {"route": list(c.route), "departure_time": d}
                    for c, d in zip(cols, deps)
                ]
                sel_cols.extend(cols)
        return {
            "cost": float(self.total_cost),
            "omega_defuzz": float(self.omega_defuzz),
            "omega_tfn": self.omega_tfn,
            "solution": {"vehicle_trips": vt},
            "selected_cols": sel_cols,
        }


def _recompute_summary(
    p: PreparedInstance, veh_cols: dict[int, list[RouteCol]], alpha: float
) -> tuple[float, tuple[float, float, float], float, list[int]]:
    cost = 0.0
    omL = 0.0
    omM = 0.0
    omR = 0.0
    ws_used = [0] * p.n_active_ws
    for cols in veh_cols.values():
        for col in cols:
            cost += col.cost
            omL = max(omL, col.omega_tfn[0])
            omM = max(omM, col.omega_tfn[1])
            omR = max(omR, col.omega_tfn[2])
            for wi in range(p.n_active_ws):
                ws_used[wi] += col.wuse[wi]
    om_def = float(omR - alpha * (omR - omM))
    return float(cost), (omL, omM, omR), om_def, ws_used


def solution_from_witness(
    p: PreparedInstance, cache: TripEvalCache, raw_sol: dict[str, Any]
) -> AlnsSolution:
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
            col = cache.eval_trip(dep, vt, rt)
            if col is None:
                raise RuntimeError(f"Witness trip invalid under 9C eval: vid={vid} rt={rt}")
            cols.append(col)
        ok, deps = cache.check_vehicle_schedule(dep, cols)
        if not ok:
            raise RuntimeError(f"Witness schedule invalid for vehicle {vid}")
        veh_cols[vid] = cols
        veh_deps[vid] = deps

    cost, om_tfn, om_def, ws_used = _recompute_summary(p, veh_cols, cache.alpha)
    return AlnsSolution(veh_cols, veh_deps, cost, om_tfn, om_def, ws_used)


def _remove_farms(
    p: PreparedInstance,
    cache: TripEvalCache,
    state: AlnsSolution,
    target_farms: set[int],
) -> tuple[AlnsSolution, list[int]]:
    """Safely remove farms; if residual trip loses clean feasibility (G3), eject whole trip cleanly."""
    veh_map = {int(v["id"]): v for v in p.raw["vehicles"]}
    new_vc: dict[int, list[RouteCol]] = {}
    new_vd: dict[int, list[float]] = {}
    unassigned = set(target_farms)
    farm_set = set(p.farms)
    ws_set = set(p.active_stations)

    for vid, cols in state.veh_cols.items():
        vobj = veh_map[vid]
        dep = int(vobj["home_depot"])
        vt = int(vobj["type"])
        kept_cols: list[RouteCol] = []
        for col in cols:
            if not any(f in target_farms for f in col.farms):
                kept_cols.append(col)
                continue
            rem_nodes = [u for u in col.route if u not in target_farms]
            # Strip trailing/adjacent redundant wash stations (e.g., depot -> w -> depot or w -> w)
            cleaned = [rem_nodes[0]]
            for u in rem_nodes[1:]:
                if u in ws_set and cleaned[-1] in ws_set:
                    continue
                if u in ws_set and len(cleaned) == 1:
                    continue
                cleaned.append(u)
            while len(cleaned) > 2 and cleaned[-2] in ws_set and not any(x in farm_set for x in cleaned[1:-1]):
                cleaned.pop(-2)
            # Also drop leading/trailing wash if no farm precedes it
            if len(cleaned) >= 3:
                candidate = cache.eval_trip(dep, vt, cleaned)
                if candidate is None and not any(x in p.high_farms for x in cleaned if x in farm_set):
                    # Try stripping washes altogether for clean residual farms
                    farms_only = [dep] + [x for x in cleaned if x in farm_set] + [dep]
                    if len(farms_only) >= 3:
                        candidate = cache.eval_trip(dep, vt, farms_only)
            else:
                candidate = None

            if candidate is not None:
                kept_cols.append(candidate)
            else:
                # Safely eject remaining farms in this trip back to unassigned
                for rf in col.farms:
                    unassigned.add(rf)

        ok, deps = cache.check_vehicle_schedule(dep, kept_cols)
        if not ok:
            # Rare TW failure after removal -> drop all farms of failing trips
            trimmed: list[RouteCol] = []
            for c in kept_cols:
                ok_t, _ = cache.check_vehicle_schedule(dep, trimmed + [c])
                if ok_t:
                    trimmed.append(c)
                else:
                    unassigned.update(c.farms)
            _, deps = cache.check_vehicle_schedule(dep, trimmed)
            kept_cols = trimmed
        new_vc[vid] = kept_cols
        new_vd[vid] = deps

    cost, om_tfn, om_def, ws_used = _recompute_summary(p, new_vc, cache.alpha)
    return AlnsSolution(new_vc, new_vd, cost, om_tfn, om_def, ws_used), sorted(unassigned)


def _find_best_insertions_for_farm(
    p: PreparedInstance,
    cache: TripEvalCache,
    state: AlnsSolution,
    farm: int,
    eps: float,
    cfg: AlnsConfig,
    rng: random.Random,
    mode: str = "cost",
    max_cand_vehs: int = 8,
) -> list[tuple[float, int, int | None, RouteCol]]:
    """Return sorted feasible insertion moves (score, vid, trip_idx_or_None, new_col) for `farm`."""
    veh_map = {int(v["id"]): v for v in p.raw["vehicles"]}
    allowed = p.allowed_types[farm]
    compat_vehs = [v for v in p.raw["vehicles"] if int(v["type"]) in allowed]
    compat_vehs.sort(
        key=lambda v: (
            0 if int(v["type"]) < 2 else 1,
            0 if p.zones[int(v["home_depot"])] == p.zones[farm] else 1,
            p.dist_float[(int(v["home_depot"]), farm)],
            len(state.veh_cols[int(v["id"])]),
        )
    )
    # Always include some near vehicles + random compatible owned vehicle for diversity
    cands_v = compat_vehs[:max_cand_vehs]

    moves: list[tuple[float, int, int | None, RouteCol]] = []
    cur_omM, cur_omR = state.omega_tfn[1], state.omega_tfn[2]
    is_high = farm in p.high_farms
    ws_ranked = sorted(
        p.active_stations,
        key=lambda w: (
            0 if state.ws_used[p.ws_to_idx[w]] < p.ws_cap else 1,
            p.dist_float[(farm, w)],
        ),
    )
    top_ws = [w for w in ws_ranked if state.ws_used[p.ws_to_idx[w]] < p.ws_cap][:3]

    def _score_col(old_col: RouteCol | None, new_col: RouteCol, is_new_trip: bool) -> float | None:
        # Check G1 global ws_cap
        for wi in range(p.n_active_ws):
            old_w = old_col.wuse[wi] if old_col is not None else 0
            if state.ws_used[wi] - old_w + new_col.wuse[wi] > p.ws_cap:
                return None
        new_omM = max(cur_omM, new_col.omega_tfn[1])
        new_omR = max(cur_omR, new_col.omega_tfn[2])
        new_sol_om = new_omR - cache.alpha * (new_omR - new_omM)
        if new_sol_om > eps + 1e-6:
            return None

        delta_cost = new_col.cost - (old_col.cost if old_col is not None else 0.0)
        sc = delta_cost
        if is_new_trip:
            sc += cfg.new_trip_penalty
        if mode == "zone_consolidate":
            sc += cfg.zone_cross_penalty * new_col.crossings - (4.0 if not is_new_trip else 0.0)
        elif mode == "biosecure_wash":
            # Reward lower arc risk and pre-washing
            delta_om = max(0.0, new_col.omega_defuzz - max(cur_omM, 0.0))
            sc += 1.5 * new_col.omega_defuzz + 0.5 * delta_om
            if is_high and sum(new_col.wuse) >= 1:
                sc -= cfg.prewash_high_bias
        return sc

    # 1. Insert into existing trips of compatible vehicles
    for vobj in cands_v:
        vid = int(vobj["id"])
        dep = int(vobj["home_depot"])
        vt = int(vobj["type"])
        vcols = state.veh_cols[vid]

        for tidx, old_col in enumerate(vcols):
            # Quick G4 upper bound check before string manipulation
            base_rt = list(old_col.route)
            tested_routes: list[list[int]] = []
            for pos in range(1, len(base_rt)):
                rt1 = base_rt[:pos] + [farm] + base_rt[pos:]
                tested_routes.append(rt1)
                if (is_high or mode == "biosecure_wash") and top_ws:
                    w_near = top_ws[0]
                    # Try inserting farm followed by wash
                    tested_routes.append(base_rt[:pos] + [farm, w_near] + base_rt[pos:])
                    if pos > 1:
                        tested_routes.append(base_rt[:pos] + [w_near, farm] + base_rt[pos:])

            for rt_cand in tested_routes:
                ncol = cache.eval_trip(dep, vt, rt_cand)
                if ncol is None:
                    continue
                sc = _score_col(old_col, ncol, is_new_trip=False)
                if sc is None:
                    continue
                new_list = list(vcols)
                new_list[tidx] = ncol
                ok_t, _ = cache.check_vehicle_schedule(dep, new_list)
                if ok_t:
                    moves.append((sc, vid, tidx, ncol))

        # 2. Try opening a new trip on this vehicle
        if len(vcols) < p.max_trips_per_vehicle:
            new_trip_cands: list[list[int]] = []
            if not is_high:
                new_trip_cands.append([dep, farm, dep])
            for w in top_ws:
                new_trip_cands.append([dep, farm, w, dep])
            if rng.random() < 0.25 and len(top_ws) >= 2:
                new_trip_cands.append([dep, top_ws[0], farm, top_ws[1], dep])

            for rt_cand in new_trip_cands:
                ncol = cache.eval_trip(dep, vt, rt_cand)
                if ncol is None:
                    continue
                sc = _score_col(None, ncol, is_new_trip=True)
                if sc is None:
                    continue
                ok_t, _ = cache.check_vehicle_schedule(dep, vcols + [ncol])
                if ok_t:
                    moves.append((sc, vid, None, ncol))

    moves.sort(key=lambda x: (x[0], x[3].cost, x[3].omega_defuzz))
    return moves


def _apply_move(
    p: PreparedInstance,
    cache: TripEvalCache,
    state: AlnsSolution,
    vid: int,
    tidx: int | None,
    new_col: RouteCol,
) -> AlnsSolution:
    dep = new_col.depot
    vcols = list(state.veh_cols[vid])
    old_col = vcols[tidx] if tidx is not None else None
    if tidx is None:
        vcols.append(new_col)
    else:
        vcols[tidx] = new_col
    ok, deps = cache.check_vehicle_schedule(dep, vcols)
    if not ok:
        raise RuntimeError(f"Applied move broke vehicle {vid} G8 schedule")

    new_vc = dict(state.veh_cols)
    new_vd = dict(state.veh_deps)
    new_vc[vid] = vcols
    new_vd[vid] = deps

    new_ws = list(state.ws_used)
    for wi in range(p.n_active_ws):
        new_ws[wi] += new_col.wuse[wi] - (old_col.wuse[wi] if old_col is not None else 0)

    # Recompute cost and exact solution peak TFN
    cost = sum(c.cost for cols in new_vc.values() for c in cols)
    omL = max((c.omega_tfn[0] for cols in new_vc.values() for c in cols), default=0.0)
    omM = max((c.omega_tfn[1] for cols in new_vc.values() for c in cols), default=0.0)
    omR = max((c.omega_tfn[2] for cols in new_vc.values() for c in cols), default=0.0)
    om_def = float(omR - cache.alpha * (omR - omM))
    return AlnsSolution(new_vc, new_vd, float(cost), (omL, omM, omR), om_def, new_ws)


def _destroy_select(
    p: PreparedInstance,
    state: AlnsSolution,
    op_name: str,
    q_count: int,
    cfg: AlnsConfig,
    rng: random.Random,
) -> set[int]:
    all_farms = list(p.farms)
    q = max(1, min(len(all_farms) - 1, q_count))

    if op_name == "random":
        return set(rng.sample(all_farms, q))

    if op_name == "trip_ruin":
        non_empty = [
            col for cols in state.veh_cols.values() for col in cols
        ]
        # Prefer outsourced or worst cost/farm trips
        non_empty.sort(
            key=lambda c: (-(c.cost / max(1, len(c.farms))), -c.omega_defuzz)
        )
        chosen: set[int] = set()
        top_slice = non_empty[: max(2, len(non_empty) // 3)]
        rng.shuffle(top_slice)
        for col in top_slice:
            chosen.update(col.farms)
            if len(chosen) >= q:
                break
        while len(chosen) < q:
            chosen.add(rng.choice(all_farms))
        return set(list(chosen)[: max(q, len(chosen))])

    if op_name == "worst_cost":
        scores: list[tuple[float, int]] = []
        for cols in state.veh_cols.values():
            for col in cols:
                avg_c = col.cost / max(1, len(col.farms))
                for f in col.farms:
                    scores.append((avg_c + 0.3 * p.dist_float[(col.depot, f)], f))
        scores.sort(reverse=True)
        # Randomized roulette bias over top half
        out: set[int] = set()
        pool = [f for _, f in scores[: min(len(scores), q * 3)]]
        while len(out) < q and pool:
            pick = pool.pop(int((rng.random() ** 2) * len(pool)))
            out.add(pick)
        return out

    if op_name == "worst_risk":
        scores_r: list[tuple[float, int]] = []
        for cols in state.veh_cols.values():
            for col in cols:
                for f in col.farms:
                    tier_b = 15.0 if f in p.high_farms else 0.0
                    scores_r.append((col.omega_defuzz + tier_b, f))
        scores_r.sort(reverse=True)
        out = set()
        pool = [f for _, f in scores_r[: min(len(scores_r), q * 3)]]
        while len(out) < q and pool:
            pick = pool.pop(int((rng.random() ** 2) * len(pool)))
            out.add(pick)
        return out

    # Shaw relatedness
    seed_f = rng.choice(all_farms)
    farm_tier = {f: (2 if f in p.high_farms else 0) for f in all_farms}
    cands = [f for f in all_farms if f != seed_f]
    cands.sort(
        key=lambda f: (
            p.dist_float[(seed_f, f)]
            + (cfg.shaw_zone_weight if p.zones[seed_f] != p.zones[f] else 0.0)
            + cfg.shaw_risk_weight * abs(farm_tier[seed_f] - farm_tier[f])
        )
    )
    out = {seed_f}
    while len(out) < q and cands:
        pick = cands.pop(int((rng.random() ** 2) * len(cands)))
        out.add(pick)
    return out


def _repair_state(
    p: PreparedInstance,
    cache: TripEvalCache,
    partial: AlnsSolution,
    unassigned: list[int],
    op_name: str,
    eps: float,
    cfg: AlnsConfig,
    rng: random.Random,
) -> AlnsSolution | None:
    cur = partial
    rem = list(unassigned)
    # Process small-only and high-risk farms earlier for safer packing
    rem.sort(
        key=lambda f: (len(p.allowed_types[f]), 0 if f in p.high_farms else 1, p.tw_close[f], f)
    )

    while rem:
        if op_name == "regret2" and len(rem) > 1:
            best_f = None
            best_move = None
            best_regret = -1e18
            fallback_f = None
            for f in rem:
                moves = _find_best_insertions_for_farm(p, cache, cur, f, eps, cfg, rng, mode="cost")
                if not moves:
                    moves = _find_best_insertions_for_farm(
                        p, cache, cur, f, float("inf"), cfg, rng, mode="cost", max_cand_vehs=len(p.raw["vehicles"])
                    )
                if not moves:
                    return None
                reg = (moves[1][0] - moves[0][0]) if len(moves) >= 2 else 500.0
                if reg > best_regret or (abs(reg - best_regret) < 1e-6 and moves[0][0] < (best_move[0] if best_move else 1e18)):
                    best_regret = reg
                    best_f = f
                    best_move = moves[0]
                    fallback_f = f
            assert best_f is not None and best_move is not None
            _, vid, tidx, ncol = best_move
            cur = _apply_move(p, cache, cur, vid, tidx, ncol)
            rem.remove(fallback_f)
        else:
            # Ordered greedy / biosecure_wash / zone_consolidate
            f = rem.pop(0)
            moves = _find_best_insertions_for_farm(p, cache, cur, f, eps, cfg, rng, mode=op_name)
            if not moves:
                moves = _find_best_insertions_for_farm(
                    p, cache, cur, f, float("inf"), cfg, rng, mode=op_name, max_cand_vehs=len(p.raw["vehicles"])
                )
            if not moves:
                return None
            # Slight RCL randomness for top-2 when op_name != biosecure_wash
            pick_idx = 0
            if len(moves) > 1 and rng.random() < 0.15:
                pick_idx = 1
            _, vid, tidx, ncol = moves[pick_idx]
            cur = _apply_move(p, cache, cur, vid, tidx, ncol)

    return cur


def _select_weighted(ops: list[str], weights: dict[str, float], rng: random.Random) -> str:
    tot = sum(max(1e-6, weights[o]) for o in ops)
    r = rng.random() * tot
    acc = 0.0
    for o in ops:
        acc += max(1e-6, weights[o])
        if acc >= r:
            return o
    return ops[-1]


def solve_biobjective_alns(
    p: PreparedInstance,
    witness_entry: dict[str, Any],
    config: AlnsConfig = BASELINE_ALNS_CONFIG,
    alpha: float = 0.80,
    eps_schedule: tuple[float, ...] = (100.0, 50.0, 35.0, 25.0, 20.0, 16.0),
    iters_per_eps: int = 40,
    seed: int = 42,
) -> dict[str, Any]:
    """Run Pure Fixed-Station 9-Constraint Bi-Objective ALNS over a multi-eps schedule."""
    t0 = time.perf_counter()
    rng = random.Random(seed)
    cache = TripEvalCache(p, alpha=alpha)

    init_sols: list[AlnsSolution] = []
    for k in ("cost_witness", "biosecure_witness"):
        if k in witness_entry and witness_entry[k]:
            init_sols.append(solution_from_witness(p, cache, witness_entry[k]))
    if not init_sols:
        raise RuntimeError(f"No initial witness solution on {p.raw['instance_id']}")

    archive: list[AlnsSolution] = list(init_sols)
    destroy_ops = ["random", "worst_cost", "worst_risk", "shaw", "trip_ruin"]
    repair_ops = ["greedy_cost", "regret2", "biosecure_wash", "zone_consolidate"]

    d_weights = {
        "random": max(0.1, config.w_random),
        "worst_cost": max(0.1, config.w_worst_cost),
        "worst_risk": max(0.1, config.w_worst_risk),
        "shaw": max(0.1, config.w_shaw),
        "trip_ruin": max(0.1, config.w_trip_ruin),
    }
    r_weights = {
        "greedy_cost": max(0.1, config.w_greedy_cost),
        "regret2": max(0.1, config.w_regret2),
        "biosecure_wash": max(0.1, config.w_biosecure_wash),
        "zone_consolidate": max(0.1, config.w_zone_consolidate),
    }

    n_f = p.n_farms
    q_lo = max(2, int(round(config.destroy_frac_min * n_f)))
    q_hi = max(q_lo + 1, int(round(config.destroy_frac_max * n_f)))

    for eps in eps_schedule:
        # Pick best feasible starting incumbent for this eps (or lowest risk if none <= eps)
        feas_for_eps = [s for s in archive if s.omega_defuzz <= eps + 1e-6]
        if feas_for_eps:
            cur = min(feas_for_eps, key=lambda s: (s.total_cost, s.omega_defuzz)).clone()
        else:
            cur = min(archive, key=lambda s: (s.omega_defuzz, s.total_cost)).clone()

        best_c = cur.total_cost
        best_o = cur.omega_defuzz
        temp = max(10.0, config.sa_temp_scale * max(100.0, cur.total_cost))

        for _it in range(iters_per_eps):
            d_op = _select_weighted(destroy_ops, d_weights, rng)
            r_op = _select_weighted(repair_ops, r_weights, rng)
            q = rng.randint(q_lo, min(n_f - 1, q_hi))

            victim_farms = _destroy_select(p, cur, d_op, q, config, rng)
            partial, unass = _remove_farms(p, cache, cur, victim_farms)
            cand = _repair_state(p, cache, partial, unass, r_op, eps, config, rng)
            if cand is None:
                continue

            archive.append(cand)
            cur_ok = cur.omega_defuzz <= eps + 1e-6
            cand_ok = cand.omega_defuzz <= eps + 1e-6

            accept = False
            reward = 0.0
            if cand_ok and not cur_ok:
                accept = True
                reward = 6.0
            elif not cand_ok and cur_ok:
                accept = False
            elif not cand_ok and not cur_ok:
                if cand.omega_defuzz < cur.omega_defuzz - 1e-4:
                    accept = True
                    reward = 4.0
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
                d_weights[d_op] = config.adapt_decay * d_weights[d_op] + (1.0 - config.adapt_decay) * reward
                r_weights[r_op] = config.adapt_decay * r_weights[r_op] + (1.0 - config.adapt_decay) * reward
            temp *= config.cooling_rate

    raw_records = [s.to_record() for s in archive]
    # Deduplicate exact repeats & extract Pareto front
    unique_recs: list[dict[str, Any]] = []
    seen_sig: set[tuple[float, float]] = set()
    for r in raw_records:
        sig = (round(float(r["cost"]), 4), round(float(r["omega_defuzz"]), 4))
        if sig not in seen_sig:
            seen_sig.add(sig)
            unique_recs.append(r)
    dup_hits = len(raw_records) - len(unique_recs)

    front_pts = extract_pareto_front([(r["cost"], r["omega_defuzz"]) for r in unique_recs], tol=1e-6)
    front_recs: list[dict[str, Any]] = []
    for fc, fo in front_pts:
        m = next(r for r in unique_recs if abs(r["cost"] - fc) <= 1e-6 and abs(r["omega_defuzz"] - fo) <= 1e-6)
        front_recs.append(m)
    weakly_dom = len(unique_recs) - len(front_recs)

    harvested_cols = skyline_prune_3d(list(cache.harvested.values()), by_group=True)
    return {
        "method": config.name,
        "runtime_s": time.perf_counter() - t0,
        "milp_calls": 0,
        "raw_records": unique_recs,
        "front_records": front_recs,
        "weakly_dominated_count": weakly_dom,
        "duplicate_hits": dup_hits,
        "harvested_cols": harvested_cols,
        "n_archive_evaluated": len(raw_records),
    }
