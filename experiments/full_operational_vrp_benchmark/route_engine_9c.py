#!/usr/bin/env python3
"""Shared Pure Fixed-Station 9-Constraint + Late-Defuzzification Route Engine.

Supports:
  - Exact 9-constraint + end-to-end TFN route evaluation (evaluate_trip_9c)
  - Exact G5 forward/backward timing & G8 multi-depot/multi-trip reload packer (pack_trips_into_vehicles)
  - Small-scale exact label-setting enumerator (enumerate_exact_routes_9c, n <= 14)
  - Multi-start scalable initial trip harvester (harvest_initial_pool_9c, n = 12, 25, 50)
  - LP dual-guided Beam ESPPRC pricer (beam_price_routes_9c) for A2-Beam-9C

Uses ONLY pure Python 3 stdlib + fuzzy_late_engine.py + validator.py.
"""
from __future__ import annotations

from dataclasses import dataclass
import math
from pathlib import Path
import random
import sys
from typing import Any

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from fuzzy_late_engine import (  # noqa: E402
    TFN,
    build_fuzzy_risk_profile,
    defuzzify_tfn,
    fuzzy_decay,
    fuzzy_depot_exposure,
    fuzzy_farm_accumulate,
    fuzzy_farm_exposure,
    fuzzy_gis_uplift,
    fuzzy_wash_attenuate,
)


@dataclass(frozen=True)
class RouteCol:
    route: tuple[int, ...]
    depot: int
    vtype: int
    group_key: tuple[int, int]
    farm_mask: int
    farms: tuple[int, ...]
    wuse: tuple[int, ...]
    cost: float
    omega_tfn: tuple[float, float, float]
    omega_defuzz: float
    min_end_time: float
    max_dep_time: float
    crossings: int


@dataclass
class PreparedInstance:
    raw: dict[str, Any]
    depots: list[int]
    farms: list[int]
    farm_to_idx: dict[int, int]
    n_farms: int
    wash_stations: list[int]
    active_stations: list[int]
    ws_to_idx: dict[int, int]
    n_active_ws: int
    coords: dict[int, tuple[float, float]]
    dist_float: dict[tuple[int, int], float]
    dist_int: dict[tuple[int, int], int]
    zones: dict[int, int]
    high_density_zones: set[int]
    tw_open: dict[int, float]
    tw_close: dict[int, float]
    high_farms: set[int]
    q_piglet: dict[int, float]
    q_adult: dict[int, float]
    q_backhaul: dict[int, float]
    q_net: dict[int, float]
    allowed_types: dict[int, set[int]]
    horizon: float
    reload_time: float
    wash_fee: float
    wash_time: float
    service_time: float
    lambda_decay: float
    ws_cap: int
    max_washes_per_trip: int
    max_crossings: int
    max_trips_per_vehicle: int
    enable_gis_risk_uplift: bool
    gis_uplift_coeff: float
    group_specs: dict[tuple[int, int], dict[str, Any]]
    vehicles_by_group: dict[tuple[int, int], list[dict[str, Any]]]
    fuzzy_prof: dict[str, Any]
    sc_tfn: TFN


def prepare_instance(inst: dict[str, Any]) -> PreparedInstance:
    depots = [int(x) for x in inst["depots"]]
    farms = [int(x) for x in inst["farms"]]
    farm_to_idx = {f: idx for idx, f in enumerate(farms)}
    wash_stations = [int(x) for x in inst["wash_stations"]]
    active_stations = [int(w) for w in inst["active_stations"]]
    ws_to_idx = {w: idx for idx, w in enumerate(active_stations)}

    coords = {int(k): (float(v[0]), float(v[1])) for k, v in inst["coords"].items()}
    all_nodes = depots + farms + wash_stations
    dist_float: dict[tuple[int, int], float] = {}
    dist_int: dict[tuple[int, int], int] = {}
    for a in all_nodes:
        xa, ya = coords[a]
        for b in all_nodes:
            d = math.hypot(xa - coords[b][0], ya - coords[b][1])
            dist_float[(a, b)] = d
            dist_int[(a, b)] = int(d)

    zones = {int(k): int(v) for k, v in inst["zones"].items()}
    high_density_zones = {int(z) for z in inst.get("high_density_zones", [])}
    tw_open = {int(k): float(v[0]) for k, v in inst["time_windows"].items()}
    tw_close = {int(k): float(v[1]) for k, v in inst["time_windows"].items()}
    farm_risk_classes = {int(k): str(v) for k, v in inst["farm_risk_classes"].items()}
    high_farms = {f for f, cls in farm_risk_classes.items() if cls == "high"}
    q_piglet = {int(k): float(v) for k, v in inst["demands_piglet"].items()}
    q_adult = {int(k): float(v) for k, v in inst["demands_adult"].items()}
    q_backhaul = {int(k): float(v) for k, v in inst["demands_backhaul"].items()}
    q_net = {f: q_backhaul[f] - q_piglet[f] - q_adult[f] for f in farms}
    allowed_types = {int(k): {int(t) for t in v} for k, v in inst["allowed_vehicle_types"].items()}

    vehicles_by_group: dict[tuple[int, int], list[dict[str, Any]]] = {}
    group_specs: dict[tuple[int, int], dict[str, Any]] = {}
    for v in sorted(inst["vehicles"], key=lambda x: int(x["id"])):
        gk = (int(v["home_depot"]), int(v["type"]))
        vehicles_by_group.setdefault(gk, []).append(v)
        if gk not in group_specs:
            group_specs[gk] = {
                "depot": gk[0],
                "vtype": gk[1],
                "cap_piglet": float(v["cap_piglet"]),
                "cap_adult": float(v["cap_adult"]),
                "cap_backhaul": float(v["cap_backhaul"]),
                "cap_total": float(v["cap_total"]),
                "fixed_cost_per_trip": float(v.get("fixed_cost_per_trip", v.get("fixed_cost", 0.0))),
            }

    fuzzy_prof = build_fuzzy_risk_profile(inst["fuzzy_stage1"], farm_risk_classes, wash_stations)

    return PreparedInstance(
        raw=inst,
        depots=depots,
        farms=farms,
        farm_to_idx=farm_to_idx,
        n_farms=len(farms),
        wash_stations=wash_stations,
        active_stations=active_stations,
        ws_to_idx=ws_to_idx,
        n_active_ws=len(active_stations),
        coords=coords,
        dist_float=dist_float,
        dist_int=dist_int,
        zones=zones,
        high_density_zones=high_density_zones,
        tw_open=tw_open,
        tw_close=tw_close,
        high_farms=high_farms,
        q_piglet=q_piglet,
        q_adult=q_adult,
        q_backhaul=q_backhaul,
        q_net=q_net,
        allowed_types=allowed_types,
        horizon=float(inst.get("horizon", 800.0)),
        reload_time=float(inst.get("reload_time", 30.0)),
        wash_fee=float(inst.get("wash_fee", 30.0)),
        wash_time=float(inst.get("wash_time", 20.0)),
        service_time=float(inst.get("service_time", 10.0)),
        lambda_decay=float(inst.get("lambda_decay", 0.005)),
        ws_cap=int(inst.get("ws_cap", 2)),
        max_washes_per_trip=int(inst.get("max_washes_per_trip", 2)),
        max_crossings=int(inst.get("max_crossings", 2)),
        max_trips_per_vehicle=int(inst.get("max_trips_per_vehicle", 5)),
        enable_gis_risk_uplift=bool(inst.get("enable_gis_risk_uplift", True)),
        gis_uplift_coeff=float(inst.get("gis_uplift_coeff", 0.35)),
        group_specs=group_specs,
        vehicles_by_group=vehicles_by_group,
        fuzzy_prof=fuzzy_prof,
        sc_tfn=fuzzy_prof["sc_tfn"],
    )


def simulate_route_timing(p: PreparedInstance, route: tuple[int, ...], dep_time: float) -> tuple[bool, float]:
    """Exact G5 forward simulation returning (feasible, depot_return_time)."""
    dep = route[0]
    if dep_time < p.tw_open[dep] - 1e-9 or dep_time > p.tw_close[dep] + 1e-9:
        return False, 0.0
    t_cur = float(dep_time)
    farm_set = set(p.farms)
    ws_set = set(p.active_stations)
    n_arcs = len(route) - 1
    for arc_idx, (a, b) in enumerate(zip(route[:-1], route[1:])):
        d_int = p.dist_int[(a, b)]
        t_arr = t_cur + float(d_int)
        t_start = max(t_arr, p.tw_open[b])
        if t_start > p.tw_close[b] + 1e-9:
            return False, 0.0
        if arc_idx == n_arcs - 1:
            if t_arr > min(p.tw_close[b], p.horizon) + 1e-9:
                return False, 0.0
            return True, t_arr
        dwell = p.service_time if b in farm_set else (p.wash_time if b in ws_set else 0.0)
        t_cur = t_start + dwell
    return False, 0.0


def compute_max_dep_time(p: PreparedInstance, route: tuple[int, ...]) -> float | None:
    """Exact backward computation of the latest feasible depot departure time."""
    dep_end = route[-1]
    latest_time = min(p.tw_close[dep_end], p.horizon)
    farm_set = set(p.farms)
    ws_set = set(p.active_stations)
    n_arcs = len(route) - 1
    for arc_idx in range(n_arcs - 1, -1, -1):
        a, b = route[arc_idx], route[arc_idx + 1]
        d_int = float(p.dist_int[(a, b)])
        if arc_idx == n_arcs - 1:
            latest_start_b = latest_time
        else:
            dwell = p.service_time if b in farm_set else (p.wash_time if b in ws_set else 0.0)
            latest_start_b = min(p.tw_close[b], latest_time - dwell)
        if latest_start_b < p.tw_open[b] - 1e-9:
            return None
        latest_time = latest_start_b - d_int
    latest_dep = min(p.tw_close[route[0]], latest_time)
    if latest_dep < p.tw_open[route[0]] - 1e-9:
        return None
    return float(latest_dep)


def evaluate_trip_9c(
    p: PreparedInstance,
    depot: int,
    vtype: int,
    route: tuple[int, ...] | list[int],
    alpha: float = 0.80,
    defuzz_method: str = "right_alpha_cut",
    enforce_g3: bool = True,
) -> RouteCol | None:
    """Evaluate a candidate Pure VRP trip under ALL 9 operational/biosecurity constraints & Late-Defuzz."""
    rt = tuple(int(x) for x in route)
    if len(rt) < 3 or rt[0] != depot or rt[-1] != depot:
        return None
    gk = (depot, vtype)
    gspec = p.group_specs.get(gk)
    if gspec is None:
        return None

    farm_map = p.farm_to_idx
    ws_map = p.ws_to_idx
    wuse = [0] * p.n_active_ws
    farms_in_trip: list[int] = []
    farm_mask = 0
    crossings = 0
    washes = 0

    qp = 0.0
    qa = 0.0
    qb = 0.0
    cur_net = 0.0
    max_net = 0.0

    for u in rt[1:-1]:
        if u in farm_map:
            bit = 1 << farm_map[u]
            if farm_mask & bit:
                return None  # non-elementary farm repeat
            if vtype not in p.allowed_types[u]:
                return None  # G7 road access
            farm_mask |= bit
            farms_in_trip.append(u)
            qp += p.q_piglet[u]
            qa += p.q_adult[u]
            qb += p.q_backhaul[u]
            cur_net += p.q_net[u]
            if cur_net > max_net:
                max_net = cur_net
        elif u in ws_map:
            washes += 1
            if washes > p.max_washes_per_trip:
                return None  # G1 per-trip wash limit
            wi = ws_map[u]
            wuse[wi] += 1
            if wuse[wi] > p.ws_cap:
                return None  # G1 station slot limit
        else:
            return None  # G1 inactive wash station or intermediate depot

    if not farms_in_trip:
        return None  # G9 >= 1 farm required
    if qp > gspec["cap_piglet"] + 1e-9 or qa > gspec["cap_adult"] + 1e-9 or qb > gspec["cap_backhaul"] + 1e-9:
        return None  # G4 compartment limits
    if qp + qa + max_net > gspec["cap_total"] + 1e-9:
        return None  # G4 dynamic onboard capacity

    for a, b in zip(rt[:-1], rt[1:]):
        if a == b:
            return None
        if p.zones[a] != p.zones[b]:
            crossings += 1
    if crossings > p.max_crossings:
        return None  # G6 GIS crossings

    ok_t, min_end_time = simulate_route_timing(p, rt, p.tw_open[depot])
    if not ok_t:
        return None  # G5 forward TW check
    max_dep = compute_max_dep_time(p, rt)
    if max_dep is None:
        return None

    # End-to-end TFN contamination propagation & G3 dirty-depot guard
    rho = p.sc_tfn
    dirty = False
    peak_tfn = TFN(0.0, 0.0, 0.0, unit_bounded=False)
    travel_cost = 0.0

    for a, b in zip(rt[:-1], rt[1:]):
        d = p.dist_float[(a, b)]
        travel_cost += float(p.dist_int[(a, b)])
        rho = fuzzy_decay(rho, d, p.lambda_decay)
        if p.enable_gis_risk_uplift and a in farm_map and (
            p.zones[a] in p.high_density_zones or p.zones[b] in p.high_density_zones
        ):
            rho = fuzzy_gis_uplift(rho, p.fuzzy_prof["g_tfn"][a], coeff=p.gis_uplift_coeff)

        if b in farm_map:
            r_tfn = fuzzy_farm_exposure(rho, p.fuzzy_prof["g_tfn"][b], p.fuzzy_prof["Sus_tfn"][b])
            rho = fuzzy_farm_accumulate(rho, p.fuzzy_prof["S_tfn"][b])
            if b in p.high_farms:
                dirty = True
        elif b in ws_map:
            r_tfn = TFN(0.0, 0.0, 0.0, unit_bounded=False)
            rho = fuzzy_wash_attenuate(rho, p.fuzzy_prof["delta_tfn"][b])
            dirty = False
        else:  # final depot return
            if enforce_g3 and dirty:
                return None  # G3 dirty depot return forbidden
            r_tfn = fuzzy_depot_exposure(rho)
        peak_tfn = peak_tfn.fuzzy_max(r_tfn)

    total_cost = travel_cost + p.wash_fee * washes + gspec["fixed_cost_per_trip"]
    om_defuzz = defuzzify_tfn(peak_tfn, method=defuzz_method, alpha=alpha)

    return RouteCol(
        route=rt,
        depot=depot,
        vtype=vtype,
        group_key=gk,
        farm_mask=farm_mask,
        farms=tuple(farms_in_trip),
        wuse=tuple(wuse),
        cost=float(total_cost),
        omega_tfn=peak_tfn.as_tuple(),
        omega_defuzz=float(om_defuzz),
        min_end_time=float(min_end_time),
        max_dep_time=float(max_dep),
        crossings=crossings,
    )


def pack_trips_into_vehicles(p: PreparedInstance, selected_cols: list[RouteCol]) -> dict[str, Any] | None:
    """Exact G8 multi-depot / multi-trip + reload buffer packer onto heterogeneous vehicles."""
    by_group: dict[tuple[int, int], list[RouteCol]] = {}
    for col in selected_cols:
        by_group.setdefault(col.group_key, []).append(col)

    vehicle_trips: dict[str, list[dict[str, Any]]] = {}

    for gk, cols in by_group.items():
        vehs = p.vehicles_by_group.get(gk, [])
        if not vehs:
            return None
        if len(cols) > len(vehs) * p.max_trips_per_vehicle:
            return None

        # Sort trips by earliest tightest latest-departure (EDF), then longest duration
        cols_sorted = sorted(cols, key=lambda c: (c.max_dep_time, c.min_end_time, c.route))
        n_v = len(vehs)
        dep = gk[0]
        v_prev_end: list[float | None] = [None] * n_v
        v_bins: list[list[dict[str, Any]]] = [[] for _ in range(n_v)]

        def _bt(idx: int) -> bool:
            if idx == len(cols_sorted):
                return True
            col = cols_sorted[idx]
            tried_states: set[tuple[int, float | None]] = set()
            # Prefer greedy order: vehicle that ends earliest yet leaves most slack
            veh_order = sorted(
                range(n_v),
                key=lambda vi: (-1.0 if v_prev_end[vi] is None else v_prev_end[vi], len(v_bins[vi])),
            )
            for vi in veh_order:
                if len(v_bins[vi]) >= p.max_trips_per_vehicle:
                    continue
                pe = v_prev_end[vi]
                state_sig = (len(v_bins[vi]), None if pe is None else round(pe, 6))
                if state_sig in tried_states:
                    continue
                dep_t = p.tw_open[dep] if pe is None else max(p.tw_open[dep], pe + p.reload_time)
                if dep_t > col.max_dep_time + 1e-9:
                    continue
                ok, end_t = simulate_route_timing(p, col.route, dep_t)
                if not ok:
                    continue
                tried_states.add(state_sig)
                v_bins[vi].append({"route": list(col.route), "departure_time": float(dep_t)})
                old_pe = v_prev_end[vi]
                v_prev_end[vi] = end_t
                if _bt(idx + 1):
                    return True
                v_bins[vi].pop()
                v_prev_end[vi] = old_pe
            return False

        if not _bt(0):
            return None

        for v_obj, trips in zip(vehs, v_bins):
            if trips:
                vehicle_trips[str(v_obj["id"])] = trips

    return {"vehicle_trips": vehicle_trips}


def skyline_prune_3d(
    cols: list[RouteCol], by_group: bool = True, check_timing: bool = True
) -> list[RouteCol]:
    """Prune strictly dominated columns in (cost, omM, omR) within identical signature buckets."""
    buckets: dict[tuple[Any, ...], list[RouteCol]] = {}
    for col in cols:
        if by_group:
            key: tuple[Any, ...] = (col.group_key, col.farm_mask, col.wuse)
        else:
            key = (col.farm_mask, col.wuse)
        buckets.setdefault(key, []).append(col)

    out: list[RouteCol] = []
    for bucket in buckets.values():
        bucket.sort(key=lambda c: (c.cost, c.omega_tfn[1], c.omega_tfn[2], -c.max_dep_time, c.route))
        kept: list[RouteCol] = []
        for c in bucket:
            dominated = False
            _, omM, omR = c.omega_tfn
            for k in kept:
                _, kM, kR = k.omega_tfn
                if (
                    k.cost <= c.cost + 1e-9
                    and kM <= omM + 1e-9
                    and kR <= omR + 1e-9
                    and (
                        not check_timing
                        or (
                            k.max_dep_time >= c.max_dep_time - 1e-9
                            and k.min_end_time <= c.min_end_time + 1e-9
                        )
                    )
                ):
                    dominated = True
                    break
            if not dominated:
                kept.append(c)
        out.extend(kept)
    return out


def witness_to_cols(
    p: PreparedInstance, witness_entry: dict[str, Any], alpha: float = 0.80
) -> list[RouteCol]:
    """Extract evaluated RouteCols from a validated witness dictionary entry."""
    veh_map = {int(v["id"]): v for v in p.raw["vehicles"]}
    out: list[RouteCol] = []
    for key in ("cost_witness", "biosecure_witness"):
        sol = witness_entry.get(key)
        if not sol:
            continue
        for raw_vid, trips in sol.get("vehicle_trips", {}).items():
            veh = veh_map[int(raw_vid)]
            dep = int(veh["home_depot"])
            vtype = int(veh["type"])
            for trip in trips:
                rt = trip["route"] if isinstance(trip, dict) else trip
                col = evaluate_trip_9c(p, dep, vtype, rt, alpha=alpha)
                if col is not None:
                    out.append(col)
    return out


def enumerate_exact_routes_9c(
    p: PreparedInstance,
    alpha: float = 0.80,
    max_farms_owned: int = 4,
    max_farms_outsourced: int = 3,
    max_labels_per_bucket: int = 36,
    witness_entry: dict[str, Any] | None = None,
    enforce_g3: bool = True,
    unbounded_exact: bool = False,
    max_trip_fixed_cost: float | None = None,
) -> list[RouteCol]:
    """Label-setting elementary 9-constraint route enumerator for small-scale (n <= 14) benchmarks."""
    farm_set = set(p.farms)
    ws_set = set(p.active_stations)
    cols_by_key: dict[tuple[tuple[int, int], tuple[int, ...]], RouteCol] = {}

    if witness_entry is not None:
        for c in witness_to_cols(p, witness_entry, alpha=alpha):
            cols_by_key[(c.group_key, c.route)] = c

    eff_bucket_cap = 0 if unbounded_exact else max_labels_per_bucket
    for gk in sorted(p.group_specs):
        dep, vtype = gk
        gspec = p.group_specs[gk]
        if max_trip_fixed_cost is not None and gspec["fixed_cost_per_trip"] > max_trip_fixed_cost + 1e-9:
            continue
        max_f = p.n_farms if unbounded_exact else (
            max_farms_outsourced if gspec["fixed_cost_per_trip"] > 0 else max_farms_owned
        )
        valid_farms = [f for f in p.farms if vtype in p.allowed_types[f]]

        # Label: (node, path, mask, qp, qa, qb, cur_net, max_net, wuse, dirty, washes, crossings, tm, cost, rho, om_M, om_R)
        init_rho = p.sc_tfn
        # Frontier BFS/label extension by hop count
        frontier: list[tuple[Any, ...]] = [
            (dep, (dep,), 0, 0.0, 0.0, 0.0, 0.0, 0.0, (0,) * p.n_active_ws, False, 0, 0, p.tw_open[dep], gspec["fixed_cost_per_trip"], init_rho, 0.0, 0.0)
        ]

        for _step in range(max_f + p.max_washes_per_trip + 1):
            if not frontier:
                break
            next_buckets: dict[tuple[int, int, tuple[int, ...], bool], list[tuple[Any, ...]]] = {}

            for lbl in frontier:
                (u, path, mask, qp, qa, qb, cur_net, max_net, wuse, dirty, washes, crossings, tm, cost, rho, omM, omR) = lbl
                n_visited = mask.bit_count()

                # Option 1: Try returning to home depot if >= 1 farm visited (and clean when G3 enforced)
                if n_visited >= 1 and (not enforce_g3 or not dirty):
                    cand_cross = crossings + (1 if p.zones[u] != p.zones[dep] else 0)
                    if cand_cross <= p.max_crossings:
                        rt = path + (dep,)
                        col = evaluate_trip_9c(p, dep, vtype, rt, alpha=alpha, enforce_g3=enforce_g3)
                        if col is not None:
                            cols_by_key[(gk, rt)] = col

                # Option 2: Extend to unvisited compatible farm
                if n_visited < max_f:
                    for b in valid_farms:
                        bit = 1 << p.farm_to_idx[b]
                        if mask & bit:
                            continue
                        cand_cross = crossings + (1 if p.zones[u] != p.zones[b] else 0)
                        # Must still leave <= max_crossings for eventual return (at least 0 if zone==dep, else 1)
                        min_rem_cross = 0 if p.zones[b] == p.zones[dep] else 1
                        if cand_cross > p.max_crossings or (cand_cross + min_rem_cross > p.max_crossings and washes == 0 and b in p.high_farms and all(p.zones[w] != p.zones[b] and p.zones[w] != p.zones[dep] for w in ws_set)):
                            pass
                        if cand_cross > p.max_crossings:
                            continue
                        nqp = qp + p.q_piglet[b]
                        nqa = qa + p.q_adult[b]
                        nqb = qb + p.q_backhaul[b]
                        if nqp > gspec["cap_piglet"] + 1e-9 or nqa > gspec["cap_adult"] + 1e-9 or nqb > gspec["cap_backhaul"] + 1e-9:
                            continue
                        ncur_net = cur_net + p.q_net[b]
                        nmax_net = max(max_net, ncur_net)
                        if nqp + nqa + nmax_net > gspec["cap_total"] + 1e-9:
                            continue

                        d_int = p.dist_int[(u, b)]
                        t_start = max(tm + float(d_int), p.tw_open[b])
                        if t_start > p.tw_close[b] + 1e-9:
                            continue
                        ntm = t_start + p.service_time
                        min_ret = float(p.dist_int[(b, dep)])
                        if ntm + min_ret > min(p.tw_close[dep], p.horizon) + 1e-9:
                            continue

                        d = p.dist_float[(u, b)]
                        nrho = fuzzy_decay(rho, d, p.lambda_decay)
                        if p.enable_gis_risk_uplift and u in farm_set and (
                            p.zones[u] in p.high_density_zones or p.zones[b] in p.high_density_zones
                        ):
                            nrho = fuzzy_gis_uplift(nrho, p.fuzzy_prof["g_tfn"][u], coeff=p.gis_uplift_coeff)
                        r_tfn = fuzzy_farm_exposure(nrho, p.fuzzy_prof["g_tfn"][b], p.fuzzy_prof["Sus_tfn"][b])
                        nrho = fuzzy_farm_accumulate(nrho, p.fuzzy_prof["S_tfn"][b])
                        nomM = max(omM, r_tfn.M)
                        nomR = max(omR, r_tfn.R)
                        # Only track paths that have feasible max eps=120 to bound combinatorics (disabled in unbounded_exact)
                        if (not unbounded_exact) and (0.80 * nomM + 0.20 * nomR > 120.0):
                            continue
                        ndirty = dirty or (b in p.high_farms)
                        nmask = mask | bit
                        ncost = cost + float(d_int)
                        bkey = (b, nmask, wuse, ndirty)
                        next_buckets.setdefault(bkey, []).append(
                            (b, path + (b,), nmask, nqp, nqa, nqb, ncur_net, nmax_net, wuse, ndirty, washes, cand_cross, ntm, ncost, nrho, nomM, nomR)
                        )

                # Option 3: Extend to active wash station (only useful if dirty or rho elevated, avoids loops)
                if washes < p.max_washes_per_trip and n_visited >= 1 and (u not in ws_set):
                    for w in p.active_stations:
                        wi = p.ws_to_idx[w]
                        if wuse[wi] >= p.ws_cap:
                            continue
                        cand_cross = crossings + (1 if p.zones[u] != p.zones[w] else 0)
                        if cand_cross > p.max_crossings:
                            continue
                        d_int = p.dist_int[(u, w)]
                        t_start = max(tm + float(d_int), p.tw_open[w])
                        if t_start > p.tw_close[w] + 1e-9:
                            continue
                        ntm = t_start + p.wash_time
                        if ntm + float(p.dist_int[(w, dep)]) > min(p.tw_close[dep], p.horizon) + 1e-9:
                            continue
                        d = p.dist_float[(u, w)]
                        nrho = fuzzy_decay(rho, d, p.lambda_decay)
                        if p.enable_gis_risk_uplift and u in farm_set and (
                            p.zones[u] in p.high_density_zones or p.zones[w] in p.high_density_zones
                        ):
                            nrho = fuzzy_gis_uplift(nrho, p.fuzzy_prof["g_tfn"][u], coeff=p.gis_uplift_coeff)
                        nrho = fuzzy_wash_attenuate(nrho, p.fuzzy_prof["delta_tfn"][w])
                        nwuse = list(wuse)
                        nwuse[wi] += 1
                        nwuse_t = tuple(nwuse)
                        ncost = cost + float(d_int) + p.wash_fee
                        bkey = (w, mask, nwuse_t, False)
                        next_buckets.setdefault(bkey, []).append(
                            (w, path + (w,), mask, qp, qa, qb, cur_net, max_net, nwuse_t, False, washes + 1, cand_cross, ntm, ncost, nrho, omM, omR)
                        )

            # Prune within identical (node, mask, wuse, dirty) buckets
            new_frontier: list[tuple[Any, ...]] = []
            for bucket in next_buckets.values():
                # Sort by cost + risk score
                bucket.sort(key=lambda z: (z[13], z[15], z[16], z[12], z[11]))
                kept: list[tuple[Any, ...]] = []
                for lbl in bucket:
                    dom = False
                    for k in kept:
                        if (
                            k[13] <= lbl[13] + 1e-9  # cost
                            and k[12] <= lbl[12] + 1e-9  # time
                            and k[11] <= lbl[11]  # crossings
                            and k[7] <= lbl[7] + 1e-9  # max_net
                            and k[14].M <= lbl[14].M + 1e-9  # rho_M
                            and k[14].R <= lbl[14].R + 1e-9  # rho_R
                            and k[15] <= lbl[15] + 1e-9  # om_M
                            and k[16] <= lbl[16] + 1e-9  # om_R
                        ):
                            dom = True
                            break
                    if not dom:
                        kept.append(lbl)
                        if eff_bucket_cap > 0 and len(kept) >= eff_bucket_cap:
                            break
                new_frontier.extend(kept)
            frontier = new_frontier

    return skyline_prune_3d(list(cols_by_key.values()), by_group=True)


def harvest_initial_pool_9c(
    p: PreparedInstance,
    alpha: float = 0.80,
    seed: int = 42,
    witness_entry: dict[str, Any] | None = None,
    max_tour_len: int = 5,
    n_starts: int = 18,
) -> list[RouteCol]:
    """Scalable multi-start greedy + 2-opt route harvester for n = 12, 25, 50."""
    rng = random.Random(seed)
    cols_by_key: dict[tuple[tuple[int, int], tuple[int, ...]], RouteCol] = {}

    def _try_add(dep: int, vtype: int, rt: tuple[int, ...] | list[int]) -> RouteCol | None:
        rt_t = tuple(int(x) for x in rt)
        col = evaluate_trip_9c(p, dep, vtype, rt_t, alpha=alpha)
        if col is not None:
            cols_by_key[(col.group_key, col.route)] = col
        return col

    if witness_entry is not None:
        for c in witness_to_cols(p, witness_entry, alpha=alpha):
            cols_by_key[(c.group_key, c.route)] = c

    # 1. All single-farm direct and washed routes across compatible (depot, vtype) groups
    for gk in p.group_specs:
        dep, vtype = gk
        for f in p.farms:
            if vtype not in p.allowed_types[f]:
                continue
            _try_add(dep, vtype, (dep, f, dep))
            ws_sorted = sorted(p.active_stations, key=lambda w: p.dist_float[(f, w)] + p.dist_float[(w, dep)])
            for w in ws_sorted[: min(3, len(ws_sorted))]:
                _try_add(dep, vtype, (dep, f, w, dep))

    # 2. Pairwise Consolidation around every farm + wash insertions
    for gk in p.group_specs:
        dep, vtype = gk
        compat = [f for f in p.farms if vtype in p.allowed_types[f]]
        for f1 in compat:
            nearest = sorted(
                (f2 for f2 in compat if f2 != f1),
                key=lambda f2: p.dist_float[(f1, f2)],
            )[:5]
            for f2 in nearest:
                _try_add(dep, vtype, (dep, f1, f2, dep))
                _try_add(dep, vtype, (dep, f2, f1, dep))
                w_best = min(p.active_stations, key=lambda w: p.dist_float[(f2, w)] + p.dist_float[(w, dep)])
                _try_add(dep, vtype, (dep, f1, f2, w_best, dep))
                w_mid = min(p.active_stations, key=lambda w: p.dist_float[(f1, w)] + p.dist_float[(w, f2)])
                _try_add(dep, vtype, (dep, f1, w_mid, f2, dep))
                if f2 in p.high_farms:
                    _try_add(dep, vtype, (dep, f1, w_mid, f2, w_best, dep))

    # 2b. Ultra-low-risk pre-washed high-farm pairs (dep -> low_f -> w1 -> high_f -> w2 -> dep)
    for gk in p.group_specs:
        dep, vtype = gk
        compat_low = [f for f in p.farms if f not in p.high_farms and vtype in p.allowed_types[f]]
        compat_high = [f for f in p.farms if f in p.high_farms and vtype in p.allowed_types[f]]
        for fh in compat_high:
            near_low = sorted(compat_low, key=lambda fl: p.dist_float[(fh, fl)])[:3]
            w_h = min(p.active_stations, key=lambda w: p.dist_float[(fh, w)] + p.dist_float[(w, dep)])
            for fl in near_low:
                w_m = min(p.active_stations, key=lambda w: p.dist_float[(fl, w)] + p.dist_float[(w, fh)])
                _try_add(dep, vtype, (dep, fl, w_m, fh, w_h, dep))

    # 3. Multi-start randomized giant-tour construction + wash splitting & intra-trip 2-opt
    for gk in p.group_specs:
        dep, vtype = gk
        compat = [f for f in p.farms if vtype in p.allowed_types[f]]
        if len(compat) < 2:
            continue
        gspec = p.group_specs[gk]

        for s_idx in range(n_starts):
            order = list(compat)
            mode = s_idx % 4
            if mode == 0:
                order.sort(key=lambda f: (p.dist_float[(dep, f)], p.tw_open[f]))
            elif mode == 1:
                order.sort(key=lambda f: (p.tw_close[f], p.dist_float[(dep, f)]))
            elif mode == 2:
                order.sort(key=lambda f: (0 if f not in p.high_farms else 1, p.dist_float[(dep, f)]))
            else:
                rng.shuffle(order)

            # Build nearest-neighbor segments from unassigned
            rem = list(order)
            while rem:
                start_f = rem.pop(0) if mode != 3 else rem.pop(rng.randrange(len(rem)))
                cur_farms = [start_f]
                qp = p.q_piglet[start_f]
                qa = p.q_adult[start_f]
                qb = p.q_backhaul[start_f]
                cur_net = p.q_net[start_f]
                max_net = max(0.0, cur_net)

                while len(cur_farms) < max_tour_len and rem:
                    last_f = cur_farms[-1]
                    cands = [
                        f for f in rem
                        if (qp + p.q_piglet[f] <= gspec["cap_piglet"] + 1e-9)
                        and (qa + p.q_adult[f] <= gspec["cap_adult"] + 1e-9)
                        and (qb + p.q_backhaul[f] <= gspec["cap_backhaul"] + 1e-9)
                        and (qp + qa + p.q_piglet[f] + p.q_adult[f] + max(max_net, cur_net + p.q_net[f]) <= gspec["cap_total"] + 1e-9)
                    ]
                    if not cands:
                        break
                    cands.sort(key=lambda f: p.dist_float[(last_f, f)] + (15.0 if p.zones[last_f] != p.zones[f] else 0.0))
                    pick = cands[0] if (len(cands) == 1 or rng.random() < 0.75) else cands[min(len(cands) - 1, 1 + rng.randrange(min(2, len(cands) - 1)))]
                    rem.remove(pick)
                    cur_farms.append(pick)
                    qp += p.q_piglet[pick]
                    qa += p.q_adult[pick]
                    qb += p.q_backhaul[pick]
                    cur_net += p.q_net[pick]
                    max_net = max(max_net, cur_net)

                    # Register prefix with and without washes
                    sub_variants = [tuple([dep] + cur_farms + [dep])]
                    if any(x in p.high_farms for x in cur_farms):
                        last_x = cur_farms[-1]
                        w_end = min(p.active_stations, key=lambda w: p.dist_float[(last_x, w)] + p.dist_float[(w, dep)])
                        sub_variants.append(tuple([dep] + cur_farms + [w_end, dep]))
                        # Also wash after first high farm
                        h_pos = next(i for i, x in enumerate(cur_farms) if x in p.high_farms)
                        hf = cur_farms[h_pos]
                        w_mid = min(p.active_stations, key=lambda w: p.dist_float[(hf, w)])
                        if h_pos < len(cur_farms) - 1:
                            sub_variants.append(tuple([dep] + cur_farms[: h_pos + 1] + [w_mid] + cur_farms[h_pos + 1 :] + [dep]))
                            if any(x in p.high_farms for x in cur_farms[h_pos + 1 :]):
                                sub_variants.append(tuple([dep] + cur_farms[: h_pos + 1] + [w_mid] + cur_farms[h_pos + 1 :] + [w_end, dep]))
                    for sv in sub_variants:
                        _try_add(dep, vtype, sv)

    return skyline_prune_3d(list(cols_by_key.values()), by_group=True)


def beam_price_routes_9c(
    p: PreparedInstance,
    pi_farm: dict[int, float],
    mu_ws: dict[int, float],
    sig_group_cnt: dict[tuple[int, int], float],
    sig_group_time: dict[tuple[int, int], float],
    eps: float,
    alpha: float = 0.80,
    beam_width: int = 36,
    max_depth: int = 5,
    max_new_cols: int = 120,
    prioritize_farms: set[int] | None = None,
) -> list[RouteCol]:
    """Dual-guided Beam ESPPRC pricer generating negative-reduced-cost 9-constraint columns."""
    farm_set = set(p.farms)
    ws_set = set(p.active_stations)
    found: list[tuple[float, RouteCol]] = []

    for gk in sorted(p.group_specs):
        dep, vtype = gk
        gspec = p.group_specs[gk]
        d_cnt = float(sig_group_cnt.get(gk, 0.0))
        d_tm = float(sig_group_time.get(gk, 0.0))

        compat = [f for f in p.farms if vtype in p.allowed_types[f]]
        if prioritize_farms is not None:
            compat.sort(key=lambda f: (0 if f in prioritize_farms else 1, -pi_farm.get(f, 0.0)))
        else:
            compat.sort(key=lambda f: -pi_farm.get(f, 0.0))

        # Precompute top-k candidate neighbors per node sorted by (dist - pi_farm)
        adj_farms: dict[int, list[int]] = {}
        for u in [dep] + compat + p.active_stations:
            nbs = [f for f in compat if f != u]
            nbs.sort(key=lambda f: float(p.dist_int[(u, f)]) - pi_farm.get(f, 0.0))
            adj_farms[u] = nbs[:10]

        # Beam state: (rc_score, u, path, mask, qp, qa, qb, cur_net, max_net, wuse, dirty, washes, crossings, tm, min_end_t_est, cost, rho, omM, omR)
        init_base_rc = gspec["fixed_cost_per_trip"] - d_cnt - d_tm * p.reload_time
        beam: list[tuple[Any, ...]] = [
            (init_base_rc, dep, (dep,), 0, 0.0, 0.0, 0.0, 0.0, 0.0, (0,) * p.n_active_ws, False, 0, 0, p.tw_open[dep], gspec["fixed_cost_per_trip"], p.sc_tfn, 0.0, 0.0)
        ]

        for _depth in range(max_depth + p.max_washes_per_trip):
            if not beam:
                break
            next_beam: list[tuple[Any, ...]] = []

            for st in beam:
                rc, u, path, mask, qp, qa, qb, cur_net, max_net, wuse, dirty, washes, crossings, tm, cost, rho, omM, omR = st
                n_vis = mask.bit_count()

                # Close route to depot
                if n_vis >= 1 and not dirty:
                    cand_cross = crossings + (1 if p.zones[u] != p.zones[dep] else 0)
                    if cand_cross <= p.max_crossings:
                        rt = path + (dep,)
                        col = evaluate_trip_9c(p, dep, vtype, rt, alpha=alpha)
                        if col is not None and col.omega_defuzz <= eps + 1e-6:
                            true_rc = (
                                col.cost
                                - sum(pi_farm.get(f, 0.0) for f in col.farms)
                                - sum(mu_ws.get(w, 0.0) * col.wuse[p.ws_to_idx[w]] for w in p.active_stations if col.wuse[p.ws_to_idx[w]] > 0)
                                - d_cnt
                                - d_tm * (col.min_end_time - p.tw_open[dep] + p.reload_time)
                            )
                            if true_rc < -1e-4:
                                found.append((true_rc, col))

                # Expand to farms
                if n_vis < max_depth:
                    for b in adj_farms[u]:
                        bit = 1 << p.farm_to_idx[b]
                        if mask & bit:
                            continue
                        cand_cross = crossings + (1 if p.zones[u] != p.zones[b] else 0)
                        if cand_cross > p.max_crossings:
                            continue
                        nqp = qp + p.q_piglet[b]
                        nqa = qa + p.q_adult[b]
                        nqb = qb + p.q_backhaul[b]
                        if nqp > gspec["cap_piglet"] + 1e-9 or nqa > gspec["cap_adult"] + 1e-9 or nqb > gspec["cap_backhaul"] + 1e-9:
                            continue
                        ncur_net = cur_net + p.q_net[b]
                        nmax_net = max(max_net, ncur_net)
                        if nqp + nqa + nmax_net > gspec["cap_total"] + 1e-9:
                            continue
                        d_int = p.dist_int[(u, b)]
                        t_start = max(tm + float(d_int), p.tw_open[b])
                        if t_start > p.tw_close[b] + 1e-9:
                            continue
                        ntm = t_start + p.service_time
                        if ntm + float(p.dist_int[(b, dep)]) > min(p.tw_close[dep], p.horizon) + 1e-9:
                            continue

                        d = p.dist_float[(u, b)]
                        nrho = fuzzy_decay(rho, d, p.lambda_decay)
                        if p.enable_gis_risk_uplift and u in farm_set and (
                            p.zones[u] in p.high_density_zones or p.zones[b] in p.high_density_zones
                        ):
                            nrho = fuzzy_gis_uplift(nrho, p.fuzzy_prof["g_tfn"][u], coeff=p.gis_uplift_coeff)
                        r_tfn = fuzzy_farm_exposure(nrho, p.fuzzy_prof["g_tfn"][b], p.fuzzy_prof["Sus_tfn"][b])
                        nrho = fuzzy_farm_accumulate(nrho, p.fuzzy_prof["S_tfn"][b])
                        nomM = max(omM, r_tfn.M)
                        nomR = max(omR, r_tfn.R)
                        if nomR - alpha * (nomR - nomM) > eps + 1e-6:
                            continue

                        ndirty = dirty or (b in p.high_farms)
                        ncost = cost + float(d_int)
                        nrc = rc + float(d_int) - pi_farm.get(b, 0.0) - d_tm * (ntm - tm)
                        next_beam.append(
                            (nrc, b, path + (b,), mask | bit, nqp, nqa, nqb, ncur_net, nmax_net, wuse, ndirty, washes, cand_cross, ntm, ncost, nrho, nomM, nomR)
                        )

                # Expand to wash station if beneficial (dirty or high rho)
                if washes < p.max_washes_per_trip and n_vis >= 1 and (u not in ws_set):
                    ws_cands = sorted(p.active_stations, key=lambda w: p.dist_int[(u, w)])[:3]
                    for w in ws_cands:
                        wi = p.ws_to_idx[w]
                        if wuse[wi] >= p.ws_cap:
                            continue
                        cand_cross = crossings + (1 if p.zones[u] != p.zones[w] else 0)
                        if cand_cross > p.max_crossings:
                            continue
                        d_int = p.dist_int[(u, w)]
                        t_start = max(tm + float(d_int), p.tw_open[w])
                        if t_start > p.tw_close[w] + 1e-9:
                            continue
                        ntm = t_start + p.wash_time
                        if ntm + float(p.dist_int[(w, dep)]) > min(p.tw_close[dep], p.horizon) + 1e-9:
                            continue
                        d = p.dist_float[(u, w)]
                        nrho = fuzzy_decay(rho, d, p.lambda_decay)
                        if p.enable_gis_risk_uplift and u in farm_set and (
                            p.zones[u] in p.high_density_zones or p.zones[w] in p.high_density_zones
                        ):
                            nrho = fuzzy_gis_uplift(nrho, p.fuzzy_prof["g_tfn"][u], coeff=p.gis_uplift_coeff)
                        nrho = fuzzy_wash_attenuate(nrho, p.fuzzy_prof["delta_tfn"][w])
                        nwuse = list(wuse)
                        nwuse[wi] += 1
                        ncost = cost + float(d_int) + p.wash_fee
                        nrc = rc + float(d_int) + p.wash_fee - mu_ws.get(w, 0.0) - d_tm * (ntm - tm)
                        next_beam.append(
                            (nrc, w, path + (w,), mask, qp, qa, qb, cur_net, max_net, tuple(nwuse), False, washes + 1, cand_cross, ntm, ncost, nrho, omM, omR)
                        )

            next_beam.sort(key=lambda z: z[0])
            # Deduplicate identical (u, mask, wuse, dirty) keeping best rc
            seen_sig: set[tuple[int, int, tuple[int, ...], bool]] = set()
            pruned: list[tuple[Any, ...]] = []
            for item in next_beam:
                sig = (item[1], item[3], item[9], item[10])
                if sig in seen_sig:
                    continue
                seen_sig.add(sig)
                pruned.append(item)
                if len(pruned) >= beam_width:
                    break
            beam = pruned

    found.sort(key=lambda pair: pair[0])
    unique_cols: dict[tuple[tuple[int, int], tuple[int, ...]], RouteCol] = {}
    for _, col in found:
        k = (col.group_key, col.route)
        if k not in unique_cols:
            unique_cols[k] = col
            if len(unique_cols) >= max_new_cols:
                break
    return list(unique_cols.values())
