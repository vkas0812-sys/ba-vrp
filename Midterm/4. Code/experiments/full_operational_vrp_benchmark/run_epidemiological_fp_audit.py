#!/usr/bin/env python3
"""First-Principles Epidemiological Sensitivity & Tyranny-of-the-Max Audit (`M0` vs `M1` FP-Epi).

Compares the canonical Eq. (4.3) exposure model (`M0`) against two First-Principles
reformations on unmodified Pure Fixed-Station BA-VRP instances (9 constraints G1-G9,
SVNS -> TFN -> Late-Defuzzification at alpha = 0.80):

  - `M0` (Canonical Eq. 4.3):
      * Farm entry exposure:  R_tilde = 100 * rho * g_j * Sus_j   (high: 0.797, med: 0.348, low: 0.150)
      * Farm departure accum: rho <- rho (+) s_j
  - `M1` (`FP-Epi`, Biological Separation of Source Shedding & Receiver Susceptibility):
      * GIS uplift (unchanged): rho <- rho (+) clamp01(coeff * g_a)
      * Farm departure accum:   rho <- rho (+) (s_j * g_j)       (source shedding stays with source)
      * Farm entry exposure:    R_tilde = 100 * rho * v_j        (naive clean-herd priority v_low=Sus_high=0.916,
                                                                   v_med=0.670, v_high=Sus_low=0.470)
  - `M1-LexOutbreak` (Breaking Tyranny of the Max):
      * Identical `M1` physics, ranking states/routes by `cost + 1e-3 * SumRisk` (verified <= 0.1% cost change)
        to minimize cumulative daily outbreak probability P_outbreak = 1 - prod_e (1 - p_e)
        and cumulative SumRisk = sum_e R_e without sacrificing bottleneck Omega or routing cost.

Outputs:
  - results/epidemiological_fp_audit.json
  - results/EPIDEMIOLOGICAL_FIRST_PRINCIPLES_AUDIT.md
"""
from __future__ import annotations

from dataclasses import dataclass
import json
import math
from pathlib import Path
import random
import statistics
import sys
import time
from typing import Any

import numpy as np
from scipy.optimize import Bounds, LinearConstraint, linprog, milp
from scipy.sparse import coo_matrix

HERE = Path(__file__).resolve().parent
DATA_DIR = HERE / "data"
RESULTS_DIR = HERE / "results"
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
    upper_alpha_cut,
)
from route_engine_9c import (  # noqa: E402
    PreparedInstance,
    compute_max_dep_time,
    enumerate_exact_routes_9c,
    pack_trips_into_vehicles,
    prepare_instance,
    simulate_route_timing,
)
from solvers_eps_and_a2 import (  # noqa: E402
    _dedup_frontier_solutions,
    solve_a2_beam_9c,
    solve_a2_profile_9c,
)
from validator import (  # noqa: E402
    compare_early_vs_late_defuzz,
    extract_pareto_front,
    validate_pure_vrp_solution,
)


PART_A_IDS = (
    "vrp9_ch4_canonical_n12",
    "vrp9_n12_01",
    "vrp9_n12_02",
    "vrp9_n12_03",
    "vrp9_n12_04",
    "vrp9_n12_05",
    "vrp9_n12_06",
)
PART_B_IDS = (
    "vrp9_n25_01",
    "vrp9_n25_02",
    "vrp9_n50_01",
    "vrp9_n50_02",
)
TIER_INVERT = {"low": "high", "med": "med", "high": "low"}
TIER_RANK = {"low": 1, "med": 2, "high": 3}


@dataclass(frozen=True)
class FpRouteCol:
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
    sum_risk: float
    log_surv: float
    log_surv_cal: float


@dataclass
class FpPhysics:
    p: PreparedInstance
    farm_classes: dict[int, str]
    g_orig_tfn: dict[int, TFN]
    s_orig_tfn: dict[int, TFN]
    s_fp_tfn: dict[int, TFN]
    v_fp_tfn: dict[int, TFN]
    sus_orig_tfn: dict[int, TFN]
    delta_tfn: dict[int, TFN]
    sc_tfn: TFN
    # Early crisp parameters at alpha
    alpha: float
    sc_early: float
    g_early: dict[int, float]
    s_early: dict[int, float]
    s_fp_early: dict[int, float]
    v_fp_early: dict[int, float]
    delta_early: dict[int, float]


def build_fp_physics(inst: dict[str, Any], p: PreparedInstance, alpha: float = 0.80) -> FpPhysics:
    """Construct First-Principles (`M1`) TFN and Early-Defuzz risk vectors cleanly from Stage-1 inputs."""
    farm_classes = {int(k): str(v) for k, v in inst["farm_risk_classes"].items()}
    inv_classes = {fid: TIER_INVERT[cls] for fid, cls in farm_classes.items()}

    prof_orig = p.fuzzy_prof
    prof_inv = build_fuzzy_risk_profile(inst["fuzzy_stage1"], inv_classes, p.wash_stations)

    g_orig_tfn = prof_orig["g_tfn"]
    s_orig_tfn = prof_orig["S_tfn"]
    sus_orig_tfn = prof_orig["Sus_tfn"]
    delta_tfn = prof_orig["delta_tfn"]
    sc_tfn = prof_orig["sc_tfn"]

    s_fp_tfn: dict[int, TFN] = {}
    v_fp_tfn: dict[int, TFN] = {}
    g_early: dict[int, float] = {}
    s_early: dict[int, float] = {}
    s_fp_early: dict[int, float] = {}
    v_fp_early: dict[int, float] = {}

    for fid in p.farms:
        s_fp_tfn[fid] = s_orig_tfn[fid].mul(g_orig_tfn[fid], unit_bounded=True)
        v_fp_tfn[fid] = prof_inv["Sus_tfn"][fid]

        g_e = upper_alpha_cut(g_orig_tfn[fid], alpha)
        s_e = upper_alpha_cut(s_orig_tfn[fid], alpha)
        g_early[fid] = g_e
        s_early[fid] = s_e
        # Early defuzzification defuzzifies Stage-1 inputs before multiplying s * g
        s_fp_early[fid] = s_e * g_e
        v_fp_early[fid] = upper_alpha_cut(v_fp_tfn[fid], alpha)

    delta_early = {w: upper_alpha_cut(delta_tfn[w], alpha) for w in p.wash_stations}
    sc_early = upper_alpha_cut(sc_tfn, alpha)

    return FpPhysics(
        p=p,
        farm_classes=farm_classes,
        g_orig_tfn=g_orig_tfn,
        s_orig_tfn=s_orig_tfn,
        s_fp_tfn=s_fp_tfn,
        v_fp_tfn=v_fp_tfn,
        sus_orig_tfn=sus_orig_tfn,
        delta_tfn=delta_tfn,
        sc_tfn=sc_tfn,
        alpha=alpha,
        sc_early=sc_early,
        g_early=g_early,
        s_early=s_early,
        s_fp_early=s_fp_early,
        v_fp_early=v_fp_early,
        delta_early=delta_early,
    )


def evaluate_trip_with_physics(
    fp: FpPhysics,
    depot: int,
    vtype: int,
    route: tuple[int, ...] | list[int],
    mode: str = "M1",
) -> FpRouteCol | None:
    """Evaluate a trip under all 9 constraints and either M0 or M1 physics + cumulative risk."""
    p = fp.p
    alpha = fp.alpha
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
                return None
            if vtype not in p.allowed_types[u]:
                return None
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
                return None
            wi = ws_map[u]
            wuse[wi] += 1
            if wuse[wi] > p.ws_cap:
                return None
        else:
            return None

    if not farms_in_trip:
        return None
    if qp > gspec["cap_piglet"] + 1e-9 or qa > gspec["cap_adult"] + 1e-9 or qb > gspec["cap_backhaul"] + 1e-9:
        return None
    if qp + qa + max_net > gspec["cap_total"] + 1e-9:
        return None

    for a, b in zip(rt[:-1], rt[1:]):
        if a == b:
            return None
        if p.zones[a] != p.zones[b]:
            crossings += 1
    if crossings > p.max_crossings:
        return None

    ok_t, min_end_time = simulate_route_timing(p, rt, p.tw_open[depot])
    if not ok_t:
        return None
    max_dep = compute_max_dep_time(p, rt)
    if max_dep is None:
        return None

    rho = fp.sc_tfn
    dirty = False
    peak_tfn = TFN(0.0, 0.0, 0.0, unit_bounded=False)
    travel_cost = 0.0
    sum_risk = 0.0
    log_surv = 0.0
    log_surv_cal = 0.0

    for a, b in zip(rt[:-1], rt[1:]):
        d = p.dist_float[(a, b)]
        travel_cost += float(p.dist_int[(a, b)])
        rho = fuzzy_decay(rho, d, p.lambda_decay)
        if p.enable_gis_risk_uplift and a in farm_map and (
            p.zones[a] in p.high_density_zones or p.zones[b] in p.high_density_zones
        ):
            rho = fuzzy_gis_uplift(rho, fp.g_orig_tfn[a], coeff=p.gis_uplift_coeff)

        if b in farm_map:
            if mode == "M0":
                r_tfn = fuzzy_farm_exposure(rho, fp.g_orig_tfn[b], fp.sus_orig_tfn[b])
                rho = fuzzy_farm_accumulate(rho, fp.s_orig_tfn[b])
            else:
                r_tfn = rho.mul(fp.v_fp_tfn[b], unit_bounded=False).scale(100.0)
                rho = fuzzy_farm_accumulate(rho, fp.s_fp_tfn[b])
            if b in p.high_farms:
                dirty = True
            r_arc = upper_alpha_cut(r_tfn, alpha)
            sum_risk += r_arc
            p_e = max(0.0, min(1.0, r_arc / 100.0))
            log_surv += -math.log(max(1e-12, 1.0 - p_e))
            p_cal = max(0.0, min(1.0, 0.10 * r_arc / 100.0))
            log_surv_cal += -math.log(max(1e-12, 1.0 - p_cal))
        elif b in ws_map:
            r_tfn = TFN(0.0, 0.0, 0.0, unit_bounded=False)
            rho = fuzzy_wash_attenuate(rho, fp.delta_tfn[b])
            dirty = False
        else:
            if dirty:
                return None
            r_tfn = fuzzy_depot_exposure(rho)
            r_arc = upper_alpha_cut(r_tfn, alpha)
            sum_risk += r_arc
            p_e = max(0.0, min(1.0, r_arc / 100.0))
            log_surv += -math.log(max(1e-12, 1.0 - p_e))
            p_cal = max(0.0, min(1.0, 0.10 * r_arc / 100.0))
            log_surv_cal += -math.log(max(1e-12, 1.0 - p_cal))
        peak_tfn = peak_tfn.fuzzy_max(r_tfn)

    total_cost = travel_cost + float(washes) * p.wash_fee + float(gspec["fixed_cost_per_trip"])
    om_def = defuzzify_tfn(peak_tfn, method="right_alpha_cut", alpha=alpha)
    return FpRouteCol(
        route=rt,
        depot=depot,
        vtype=vtype,
        group_key=gk,
        farm_mask=farm_mask,
        farms=tuple(farms_in_trip),
        wuse=tuple(wuse),
        cost=float(total_cost),
        omega_tfn=peak_tfn.as_tuple(),
        omega_defuzz=float(om_def),
        min_end_time=float(min_end_time),
        max_dep_time=float(max_dep),
        crossings=crossings,
        sum_risk=float(sum_risk),
        log_surv=float(log_surv),
        log_surv_cal=float(log_surv_cal),
    )


def evaluate_solution_diagnostics(
    fp: FpPhysics,
    sol_dict: dict[str, Any],
    verify_g1_g9: bool = True,
) -> dict[str, Any]:
    """Compute exact M0, M1-Late, M1-Early, P_outbreak, SumRisk, and route biosecurity ordering."""
    p = fp.p
    alpha = fp.alpha
    veh_map = {int(v["id"]): v for v in p.raw["vehicles"]}
    farm_set = set(p.farms)
    ws_set = set(p.active_stations)
    all_ws = set(p.wash_stations)
    depots = set(p.depots)

    # Full independent G1-G9 check under M1 when verifying M1 solutions
    seen_farms: dict[int, int] = {f: 0 for f in p.farms}
    ws_visits: dict[int, int] = {w: 0 for w in p.active_stations}

    total_cost = 0.0
    m0_om_tfn = TFN(0.0, 0.0, 0.0, unit_bounded=False)
    m1_om_tfn = TFN(0.0, 0.0, 0.0, unit_bounded=False)
    m1_early_peak = 0.0

    m0_sum_risk = 0.0
    m0_log_surv = 0.0
    m0_log_surv_cal = 0.0
    m1_sum_risk = 0.0
    m1_log_surv = 0.0
    m1_log_surv_cal = 0.0

    dirty_to_clean_arcs = 0
    tier_downgrade_arcs = 0
    clean_to_red_arcs = 0
    total_trips = 0
    monotone_trips = 0

    for raw_vid, trips in sol_dict.get("vehicle_trips", {}).items():
        vid = int(raw_vid)
        if vid not in veh_map:
            raise AssertionError(f"Unknown vehicle {vid}")
        veh = veh_map[vid]
        dep = int(veh["home_depot"])
        vtype = int(veh["type"])
        if len(trips) > p.max_trips_per_vehicle:
            raise AssertionError(f"G8 max_trips violated on vehicle {vid}")
        prev_end = -1e9

        for trip in trips:
            rt = [int(x) for x in (trip["route"] if isinstance(trip, dict) else trip)]
            dep_t = trip.get("departure_time") if isinstance(trip, dict) else None
            if len(rt) < 3 or rt[0] != dep or rt[-1] != dep:
                raise AssertionError(f"G8/G9 invalid endpoints {rt} for depot {dep}")
            col_m1 = evaluate_trip_with_physics(fp, dep, vtype, rt, mode="M1")
            col_m0 = evaluate_trip_with_physics(fp, dep, vtype, rt, mode="M0")
            if col_m1 is None or col_m0 is None:
                raise AssertionError(f"G1-G9 trip feasibility failure on route {rt}, gk={(dep, vtype)}")

            if verify_g1_g9:
                chosen_dep = float(dep_t) if dep_t is not None else max(p.tw_open[dep], prev_end + p.reload_time)
                if prev_end > -1e8 and chosen_dep < prev_end + p.reload_time - 1e-6:
                    raise AssertionError(f"G8 reload gap violated on veh {vid}: {chosen_dep} < {prev_end + p.reload_time}")
                if chosen_dep > col_m1.max_dep_time + 1e-6:
                    raise AssertionError(f"G5 TW exceeded on veh {vid}: {chosen_dep} > {col_m1.max_dep_time}")
                ok_t, end_t = simulate_route_timing(p, tuple(rt), chosen_dep)
                if not ok_t:
                    raise AssertionError(f"G5 timing check failed on veh {vid}")
                prev_end = end_t

            for f in col_m1.farms:
                seen_farms[f] += 1
            for wi, cnt in enumerate(col_m1.wuse):
                ws_visits[p.active_stations[wi]] += cnt

            total_cost += col_m1.cost
            m0_om_tfn = m0_om_tfn.fuzzy_max(TFN(*col_m0.omega_tfn, unit_bounded=False))
            m1_om_tfn = m1_om_tfn.fuzzy_max(TFN(*col_m1.omega_tfn, unit_bounded=False))
            m0_sum_risk += col_m0.sum_risk
            m0_log_surv += col_m0.log_surv
            m0_log_surv_cal += col_m0.log_surv_cal
            m1_sum_risk += col_m1.sum_risk
            m1_log_surv += col_m1.log_surv
            m1_log_surv_cal += col_m1.log_surv_cal

            # M1 Early-Defuzz route replay
            rho_e = fp.sc_early
            dirty_e = False
            for a, b in zip(rt[:-1], rt[1:]):
                d = p.dist_float[(a, b)]
                rho_e *= math.exp(-p.lambda_decay * d)
                if p.enable_gis_risk_uplift and a in farm_set and (
                    p.zones[a] in p.high_density_zones or p.zones[b] in p.high_density_zones
                ):
                    u_e = min(1.0, p.gis_uplift_coeff * fp.g_early[a])
                    rho_e = max(0.0, min(1.0, rho_e + u_e - rho_e * u_e))
                if b in farm_set:
                    m1_early_peak = max(m1_early_peak, 100.0 * rho_e * fp.v_fp_early[b])
                    s_b = fp.s_fp_early[b]
                    rho_e = max(0.0, min(1.0, s_b + (1.0 - s_b) * rho_e))
                    if b in p.high_farms:
                        dirty_e = True
                elif b in ws_set:
                    rho_e *= fp.delta_early[b]
                    dirty_e = False
                elif b in depots:
                    if dirty_e:
                        raise AssertionError("G3 dirty depot in early replay")
                    m1_early_peak = max(m1_early_peak, 100.0 * rho_e)
                elif b in all_ws:
                    raise AssertionError(f"G1 inactive wash station {b}")

            # Biosecurity ordering metrics
            total_trips += 1
            trip_monotone = True
            dirty_seq = False
            max_tier_since_wash = 0
            prev_tier: str | None = None
            for b in rt[1:-1]:
                if b in farm_set:
                    cls = fp.farm_classes[b]
                    rk = TIER_RANK[cls]
                    if dirty_seq and cls == "low":
                        dirty_to_clean_arcs += 1
                    if rk < max_tier_since_wash:
                        tier_downgrade_arcs += 1
                        trip_monotone = False
                    if prev_tier == "low" and cls == "high":
                        clean_to_red_arcs += 1
                    if rk > max_tier_since_wash:
                        max_tier_since_wash = rk
                    if cls == "high":
                        dirty_seq = True
                    prev_tier = cls
                elif b in ws_set:
                    dirty_seq = False
                    max_tier_since_wash = 0
                    prev_tier = None
            if trip_monotone:
                monotone_trips += 1

    if verify_g1_g9:
        missing = [f for f, c in seen_farms.items() if c != 1]
        if missing:
            raise AssertionError(f"G9 coverage mismatch: {missing}")
        over_ws = [w for w, c in ws_visits.items() if c > p.ws_cap]
        if over_ws:
            raise AssertionError(f"G1 ws_cap exceeded: {over_ws}")

    m0_late = defuzzify_tfn(m0_om_tfn, "right_alpha_cut", alpha=alpha)
    m1_late = defuzzify_tfn(m1_om_tfn, "right_alpha_cut", alpha=alpha)
    return {
        "cost": float(total_cost),
        "m0_omega_late": float(m0_late),
        "m0_sum_risk": float(m0_sum_risk),
        "m0_p_outbreak": float(1.0 - math.exp(-m0_log_surv)),
        "m0_p_outbreak_cal": float(1.0 - math.exp(-m0_log_surv_cal)),
        "m1_omega_late": float(m1_late),
        "m1_omega_early": float(m1_early_peak),
        "m1_delta_early_late": float(m1_late - m1_early_peak),
        "m1_sum_risk": float(m1_sum_risk),
        "m1_p_outbreak": float(1.0 - math.exp(-m1_log_surv)),
        "m1_p_outbreak_cal": float(1.0 - math.exp(-m1_log_surv_cal)),
        "dirty_to_clean_arcs": int(dirty_to_clean_arcs),
        "tier_downgrade_arcs": int(tier_downgrade_arcs),
        "clean_to_red_arcs": int(clean_to_red_arcs),
        "total_trips": int(total_trips),
        "monotone_trips": int(monotone_trips),
        "pct_monotone_trips": (100.0 * monotone_trips / total_trips) if total_trips > 0 else 100.0,
    }


def _witness_to_fp_cols(
    fp: FpPhysics, witness_entry: dict[str, Any] | None, mode: str
) -> list[FpRouteCol]:
    if not witness_entry:
        return []
    veh_map = {int(v["id"]): v for v in fp.p.raw["vehicles"]}
    out: list[FpRouteCol] = []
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
                col = evaluate_trip_with_physics(fp, dep, vtype, rt, mode=mode)
                if col is not None:
                    out.append(col)
    return out


def skyline_prune_fp(
    cols: list[FpRouteCol],
    by_group: bool = True,
    check_timing: bool = True,
    lex_weight: float = 0.0,
) -> list[FpRouteCol]:
    """Prune strictly dominated FpRouteCols in (eff_cost, omM, omR)."""
    buckets: dict[tuple[Any, ...], list[FpRouteCol]] = {}
    for col in cols:
        key: tuple[Any, ...] = (
            (col.group_key, col.farm_mask, col.wuse) if by_group else (col.farm_mask, col.wuse)
        )
        buckets.setdefault(key, []).append(col)

    out: list[FpRouteCol] = []
    for bucket in buckets.values():
        if lex_weight > 0.0:
            bucket.sort(
                key=lambda c: (
                    c.cost + lex_weight * c.sum_risk,
                    c.omega_tfn[1],
                    c.omega_tfn[2],
                    c.sum_risk,
                    -c.max_dep_time,
                    c.route,
                )
            )
        else:
            bucket.sort(
                key=lambda c: (
                    c.cost,
                    c.omega_tfn[1],
                    c.omega_tfn[2],
                    -c.max_dep_time,
                    c.route,
                )
            )
        kept: list[FpRouteCol] = []
        for c in bucket:
            ec = c.cost + lex_weight * c.sum_risk
            _, omM, omR = c.omega_tfn
            dom = False
            for k in kept:
                ek = k.cost + lex_weight * k.sum_risk
                _, kM, kR = k.omega_tfn
                if (
                    ek <= ec + 1e-9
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
                    dom = True
                    break
            if not dom:
                kept.append(c)
        out.extend(kept)
    return out


def enumerate_exact_routes_fp_epi(
    fp: FpPhysics,
    max_farms_owned: int = 4,
    max_farms_outsourced: int = 3,
    max_labels_per_bucket: int = 28,
    witness_entry: dict[str, Any] | None = None,
) -> list[FpRouteCol]:
    """Exact label-setting 9-constraint route enumerator for M1 (`FP-Epi`) with strict 3D dominance."""
    p = fp.p
    alpha = fp.alpha
    farm_set = set(p.farms)
    ws_set = set(p.active_stations)
    cols_by_key: dict[tuple[tuple[int, int], tuple[int, ...]], FpRouteCol] = {}

    for c in _witness_to_fp_cols(fp, witness_entry, mode="M1"):
        cols_by_key[(c.group_key, c.route)] = c

    for gk in sorted(p.group_specs):
        dep, vtype = gk
        gspec = p.group_specs[gk]
        max_f = max_farms_outsourced if gspec["fixed_cost_per_trip"] > 0 else max_farms_owned
        valid_farms = [f for f in p.farms if vtype in p.allowed_types[f]]

        # Label: (node, path, mask, qp, qa, qb, cur_net, max_net, wuse, dirty, washes, crossings, tm, cost, rho, omM, omR)
        frontier: list[tuple[Any, ...]] = [
            (dep, (dep,), 0, 0.0, 0.0, 0.0, 0.0, 0.0, (0,) * p.n_active_ws, False, 0, 0, p.tw_open[dep], gspec["fixed_cost_per_trip"], fp.sc_tfn, 0.0, 0.0)
        ]

        for _step in range(max_f + p.max_washes_per_trip + 1):
            if not frontier:
                break
            next_buckets: dict[tuple[int, int, tuple[int, ...], bool], list[tuple[Any, ...]]] = {}

            for lbl in frontier:
                (u, path, mask, qp, qa, qb, cur_net, max_net, wuse, dirty, washes, crossings, tm, cost, rho, omM, omR) = lbl
                n_visited = mask.bit_count()

                if n_visited >= 1 and not dirty:
                    cand_cross = crossings + (1 if p.zones[u] != p.zones[dep] else 0)
                    if cand_cross <= p.max_crossings:
                        rt = path + (dep,)
                        col = evaluate_trip_with_physics(fp, dep, vtype, rt, mode="M1")
                        if col is not None:
                            cols_by_key[(gk, rt)] = col

                if n_visited < max_f:
                    for b in valid_farms:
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
                            nrho = fuzzy_gis_uplift(nrho, fp.g_orig_tfn[u], coeff=p.gis_uplift_coeff)
                        r_tfn = nrho.mul(fp.v_fp_tfn[b], unit_bounded=False).scale(100.0)
                        nrho = fuzzy_farm_accumulate(nrho, fp.s_fp_tfn[b])
                        nomM = max(omM, r_tfn.M)
                        nomR = max(omR, r_tfn.R)
                        if alpha * nomM + (1.0 - alpha) * nomR > 120.0:
                            continue
                        ndirty = dirty or (b in p.high_farms)
                        nmask = mask | bit
                        ncost = cost + float(d_int)
                        bkey = (b, nmask, wuse, ndirty)
                        next_buckets.setdefault(bkey, []).append(
                            (b, path + (b,), nmask, nqp, nqa, nqb, ncur_net, nmax_net, wuse, ndirty, washes, cand_cross, ntm, ncost, nrho, nomM, nomR)
                        )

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
                            nrho = fuzzy_gis_uplift(nrho, fp.g_orig_tfn[u], coeff=p.gis_uplift_coeff)
                        nrho = fuzzy_wash_attenuate(nrho, fp.delta_tfn[w])
                        nwuse = list(wuse)
                        nwuse[wi] += 1
                        nwuse_t = tuple(nwuse)
                        ncost = cost + float(d_int) + p.wash_fee
                        bkey = (w, mask, nwuse_t, False)
                        next_buckets.setdefault(bkey, []).append(
                            (w, path + (w,), mask, qp, qa, qb, cur_net, max_net, nwuse_t, False, washes + 1, cand_cross, ntm, ncost, nrho, omM, omR)
                        )

            new_frontier: list[tuple[Any, ...]] = []
            for bucket in next_buckets.values():
                bucket.sort(key=lambda z: (z[13], z[15], z[16], z[12], z[11]))
                kept: list[tuple[Any, ...]] = []
                for lbl in bucket:
                    dom = False
                    for k in kept:
                        if (
                            k[13] <= lbl[13] + 1e-9
                            and k[12] <= lbl[12] + 1e-9
                            and k[11] <= lbl[11]
                            and k[7] <= lbl[7] + 1e-9
                            and k[14].M <= lbl[14].M + 1e-9
                            and k[14].R <= lbl[14].R + 1e-9
                            and k[15] <= lbl[15] + 1e-9
                            and k[16] <= lbl[16] + 1e-9
                        ):
                            dom = True
                            break
                    if not dom:
                        kept.append(lbl)
                        if len(kept) >= max_labels_per_bucket:
                            break
                new_frontier.extend(kept)
            frontier = new_frontier

    return list(cols_by_key.values())


def solve_a2_profile_fp_epi(
    fp: FpPhysics,
    raw_cols: list[FpRouteCol],
    lex_weight: float = 0.0,
    max_states_per_bucket: int = 160,
    method_name: str = "M1-PureMax",
) -> dict[str, Any]:
    """Zero-MILP strict 3D-skyline bitmask join for M1-PureMax / M1-LexTie / M1-SoftSum."""
    t0 = time.perf_counter()
    p = fp.p
    alpha = fp.alpha
    n_f = p.n_farms
    full_mask = (1 << n_f) - 1

    group_cols = skyline_prune_fp(raw_cols, by_group=True, check_timing=True, lex_weight=lex_weight)
    alts_by_sig: dict[tuple[Any, ...], list[FpRouteCol]] = {}
    for c in group_cols:
        sig = (
            c.farm_mask,
            c.wuse,
            round(c.cost + lex_weight * c.sum_risk, 6),
            round(c.omega_tfn[1], 6),
            round(c.omega_tfn[2], 6),
        )
        alts_by_sig.setdefault(sig, []).append(c)

    pruned_cols = skyline_prune_fp(raw_cols, by_group=False, check_timing=False, lex_weight=lex_weight)
    by_lsb: dict[int, list[int]] = {}
    for idx, col in enumerate(pruned_cols):
        lsb = col.farm_mask & -col.farm_mask
        by_lsb.setdefault(lsb, []).append(idx)

    n_ws = p.n_active_ws
    zero_w = (0,) * n_ws
    # State tuple: (eff_cost, omM, omR, true_cost, sum_risk, log_surv, log_surv_cal, srids)
    layers: list[dict[int, dict[tuple[int, ...], list[tuple[float, float, float, float, float, float, float, tuple[int, ...]]]]]] = [
        {} for _ in range(n_f + 1)
    ]
    layers[0][0] = {zero_w: [(0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, ())]}

    def _insert_state(
        bucket: list[tuple[float, float, float, float, float, float, float, tuple[int, ...]]],
        cand: tuple[float, float, float, float, float, float, float, tuple[int, ...]],
    ) -> list[tuple[float, float, float, float, float, float, float, tuple[int, ...]]]:
        ec0, m0, r0, _, _, _, _, _ = cand
        for k in bucket:
            if k[0] <= ec0 + 1e-9 and k[1] <= m0 + 1e-9 and k[2] <= r0 + 1e-9:
                return bucket
        filtered = [
            k
            for k in bucket
            if not (ec0 <= k[0] + 1e-9 and m0 <= k[1] + 1e-9 and r0 <= k[2] + 1e-9)
        ]
        filtered.append(cand)
        if len(filtered) > max_states_per_bucket:
            filtered.sort(key=lambda z: (z[0], alpha * z[1] + (1.0 - alpha) * z[2], z[2]))
            filtered = filtered[:max_states_per_bucket]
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
                c_eff = col.cost + lex_weight * col.sum_risk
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

                    for secost, somM, somR, stcost, ssumr, slogs, slogsc, srids in states:
                        necost = secost + c_eff
                        nomM = c_omM if c_omM > somM else somM
                        nomR = c_omR if c_omR > somR else somR
                        ntcost = stcost + col.cost
                        nsumr = ssumr + col.sum_risk
                        nlogs = slogs + col.log_surv
                        nlogsc = slogsc + col.log_surv_cal
                        if nwuse_t != zero_w and zero_bucket:
                            if any(
                                k[0] <= necost + 1e-9
                                and k[1] <= nomM + 1e-9
                                and k[2] <= nomR + 1e-9
                                for k in zero_bucket
                            ):
                                continue
                        cand = (necost, nomM, nomR, ntcost, nsumr, nlogs, nlogsc, srids + (rid,))
                        if target_bucket is None:
                            target_bucket = [cand]
                        else:
                            target_bucket = _insert_state(target_bucket, cand)
                    if target_bucket is not None:
                        next_s_dict[nwuse_t] = target_bucket
                        if nwuse_t == zero_w:
                            zero_bucket = target_bucket

    full_cands: list[tuple[float, float, float, float, float, float, tuple[int, ...]]] = []
    full_dict = layers[n_f].get(full_mask, {})
    for states in full_dict.values():
        for secost, somM, somR, stcost, ssumr, slogs, slogsc, srids in states:
            om_def = float(somR - alpha * (somR - somM))
            full_cands.append((secost, om_def, stcost, ssumr, slogs, slogsc, srids))

    full_cands.sort(key=lambda x: (x[0], x[1]) if lex_weight == 0.0 else (x[0], x[1], x[3]))
    raw_records: list[dict[str, Any]] = []
    best_om_so_far = float("inf")
    last_eff = -1.0

    def _pack_with_alts(base_cols: list[FpRouteCol]) -> tuple[dict[str, Any], list[FpRouteCol]] | None:
        sol = pack_trips_into_vehicles(p, base_cols)  # type: ignore[arg-type]
        if sol is not None:
            return sol, base_cols
        choices: list[list[FpRouteCol]] = []
        for c in base_cols:
            sig = (
                c.farm_mask,
                c.wuse,
                round(c.cost + lex_weight * c.sum_risk, 6),
                round(c.omega_tfn[1], 6),
                round(c.omega_tfn[2], 6),
            )
            alts = alts_by_sig.get(sig, [c])
            ordered = [c] + [a for a in alts if a.route != c.route or a.group_key != c.group_key]
            choices.append(ordered)
        if all(len(ch) <= 1 for ch in choices):
            return None
        attempts = [0]

        def _bt_alt(pos: int, cur: list[FpRouteCol], changed: bool) -> tuple[dict[str, Any], list[FpRouteCol]] | None:
            if attempts[0] >= 32:
                return None
            if pos == len(choices):
                if not changed:
                    return None
                attempts[0] += 1
                s_try = pack_trips_into_vehicles(p, cur)  # type: ignore[arg-type]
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

    for secost, om_def, stcost, ssumr, slogs, slogsc, srids in full_cands:
        if om_def < best_om_so_far - 1e-6 or secost < last_eff - 1e-6:
            base_cols = [pruned_cols[r] for r in srids]
            packed = _pack_with_alts(base_cols)
            if packed is None:
                continue
            sol, sel_cols = packed
            best_om_so_far = min(best_om_so_far, om_def)
            last_eff = secost
            raw_records.append(
                {
                    "cost": float(stcost),
                    "eff_cost": float(secost),
                    "omega_defuzz": float(om_def),
                    "omega_tfn": (
                        max(c.omega_tfn[0] for c in sel_cols),
                        max(c.omega_tfn[1] for c in sel_cols),
                        max(c.omega_tfn[2] for c in sel_cols),
                    ),
                    "sum_risk": float(ssumr),
                    "p_outbreak": float(1.0 - math.exp(-slogs)),
                    "p_outbreak_cal": float(1.0 - math.exp(-slogsc)),
                    "solution": sol,
                    "selected_cols": sel_cols,
                }
            )

    front, _, _ = _dedup_frontier_solutions(raw_records)
    bio_om = min((r["omega_defuzz"] for r in front), default=float("inf"))
    bio_cost = min((r["cost"] for r in front if r["omega_defuzz"] <= bio_om + 1e-6), default=float("inf"))
    same_cost_band_p = [
        1.0 - math.exp(-x[4])
        for x in full_cands
        if x[1] <= bio_om + 0.50 and x[2] <= bio_cost * 1.01 + 1e-6
    ]
    same_cost_band_pcal = [
        1.0 - math.exp(-x[5])
        for x in full_cands
        if x[1] <= bio_om + 0.50 and x[2] <= bio_cost * 1.01 + 1e-6
    ]
    same_cost_band_sumr = [
        x[3]
        for x in full_cands
        if x[1] <= bio_om + 0.50 and x[2] <= bio_cost * 1.01 + 1e-6
    ]
    return {
        "method": method_name,
        "runtime_s": time.perf_counter() - t0,
        "front_records": front,
        "full_cands_count": len(full_cands),
        "bio_anchor_p_spread_1pct_cost": (min(same_cost_band_p), max(same_cost_band_p)) if same_cost_band_p else (0.0, 0.0),
        "bio_anchor_pcal_spread_1pct_cost": (min(same_cost_band_pcal), max(same_cost_band_pcal)) if same_cost_band_pcal else (0.0, 0.0),
        "bio_anchor_sumr_spread_1pct_cost": (min(same_cost_band_sumr), max(same_cost_band_sumr)) if same_cost_band_sumr else (0.0, 0.0),
    }


def _harvest_fp_bounded(
    fp: FpPhysics,
    witness_entry: dict[str, Any] | None,
    deadline: float,
    seed: int = 42,
    mode: str = "M1",
) -> list[FpRouteCol]:
    """Fast time-bounded route harvester for Part B (n=25, 50) under M1 physics."""
    p = fp.p
    rng = random.Random(seed)
    cols_by_key: dict[tuple[tuple[int, int], tuple[int, ...]], FpRouteCol] = {}

    def _try_add(dep: int, vtype: int, rt: tuple[int, ...] | list[int]) -> None:
        col = evaluate_trip_with_physics(fp, dep, vtype, rt, mode=mode)
        if col is not None:
            cols_by_key[(col.group_key, col.route)] = col

    for c in _witness_to_fp_cols(fp, witness_entry, mode=mode):
        cols_by_key[(c.group_key, c.route)] = c

    for gk in p.group_specs:
        dep, vtype = gk
        for f in p.farms:
            if time.perf_counter() >= deadline:
                break
            if vtype not in p.allowed_types[f]:
                continue
            _try_add(dep, vtype, (dep, f, dep))
            ws_sorted = sorted(p.active_stations, key=lambda w: p.dist_float[(f, w)] + p.dist_float[(w, dep)])
            for w in ws_sorted[: min(2, len(ws_sorted))]:
                _try_add(dep, vtype, (dep, f, w, dep))

    for gk in p.group_specs:
        if time.perf_counter() >= deadline:
            break
        dep, vtype = gk
        compat = [f for f in p.farms if vtype in p.allowed_types[f]]
        for f1 in compat:
            if time.perf_counter() >= deadline:
                break
            nearest = sorted((f2 for f2 in compat if f2 != f1), key=lambda f2: p.dist_float[(f1, f2)])[:4]
            for f2 in nearest:
                _try_add(dep, vtype, (dep, f1, f2, dep))
                _try_add(dep, vtype, (dep, f2, f1, dep))
                w_best = min(p.active_stations, key=lambda w: p.dist_float[(f2, w)] + p.dist_float[(w, dep)])
                _try_add(dep, vtype, (dep, f1, f2, w_best, dep))
                if f1 in p.high_farms and f2 not in p.high_farms:
                    w_mid = min(p.active_stations, key=lambda w: p.dist_float[(f1, w)] + p.dist_float[(w, f2)])
                    _try_add(dep, vtype, (dep, f1, w_mid, f2, dep))
                if f2 in p.high_farms and f1 not in p.high_farms:
                    # Clean -> Red -> Wash -> Depot monotone route
                    _try_add(dep, vtype, (dep, f1, f2, w_best, dep))

    for gk in p.group_specs:
        if time.perf_counter() >= deadline:
            break
        dep, vtype = gk
        compat = [f for f in p.farms if vtype in p.allowed_types[f]]
        if len(compat) < 2:
            continue
        gspec = p.group_specs[gk]
        for s_idx in range(10):
            if time.perf_counter() >= deadline:
                break
            order = list(compat)
            if s_idx % 4 == 0:
                order.sort(key=lambda f: (p.dist_float[(dep, f)], p.tw_open[f]))
            elif s_idx % 4 == 1:
                order.sort(key=lambda f: (p.tw_close[f], p.dist_float[(dep, f)]))
            elif s_idx % 4 == 2:
                # Monotone clean -> med -> red order
                order.sort(key=lambda f: (TIER_RANK[fp.farm_classes[f]], p.dist_float[(dep, f)]))
            else:
                rng.shuffle(order)

            rem = list(order)
            while rem and time.perf_counter() < deadline:
                start_f = rem.pop(0)
                cur = [start_f]
                qp, qa, qb = p.q_piglet[start_f], p.q_adult[start_f], p.q_backhaul[start_f]
                cur_net = p.q_net[start_f]
                max_net = max(0.0, cur_net)
                while len(cur) < 5 and rem:
                    last_f = cur[-1]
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
                    pick = cands[0] if rng.random() < 0.8 else cands[min(len(cands) - 1, 1)]
                    rem.remove(pick)
                    cur.append(pick)
                    qp += p.q_piglet[pick]
                    qa += p.q_adult[pick]
                    qb += p.q_backhaul[pick]
                    cur_net += p.q_net[pick]
                    max_net = max(max_net, cur_net)
                    # Try both direct and monotone sorted order
                    for seq in (cur, sorted(cur, key=lambda f: (TIER_RANK[fp.farm_classes[f]], p.dist_float[(dep, f)]))):
                        _try_add(dep, vtype, [dep] + seq + [dep])
                        if any(x in p.high_farms for x in seq):
                            w_end = min(p.active_stations, key=lambda w: p.dist_float[(seq[-1], w)] + p.dist_float[(w, dep)])
                            _try_add(dep, vtype, [dep] + seq + [w_end, dep])

    return skyline_prune_fp(list(cols_by_key.values()), by_group=True)


def _beam_price_fp(
    fp: FpPhysics,
    pi_farm: dict[int, float],
    mu_ws: dict[int, float],
    sig_cnt: dict[tuple[int, int], float],
    sig_tm: dict[tuple[int, int], float],
    eps: float,
    deadline: float,
    beam_width: int = 28,
    mode: str = "M1",
) -> list[FpRouteCol]:
    p = fp.p
    alpha = fp.alpha
    farm_set = set(p.farms)
    ws_set = set(p.active_stations)
    found: list[tuple[float, FpRouteCol]] = []

    for gk in sorted(p.group_specs):
        if time.perf_counter() >= deadline:
            break
        dep, vtype = gk
        gspec = p.group_specs[gk]
        d_cnt = float(sig_cnt.get(gk, 0.0))
        d_tm = float(sig_tm.get(gk, 0.0))
        compat = [f for f in p.farms if vtype in p.allowed_types[f]]
        adj = {}
        for u in [dep] + compat + p.active_stations:
            nbs = [f for f in compat if f != u]
            nbs.sort(key=lambda f: float(p.dist_int[(u, f)]) - pi_farm.get(f, 0.0))
            adj[u] = nbs[:8]

        init_rc = gspec["fixed_cost_per_trip"] - d_cnt - d_tm * p.reload_time
        beam: list[tuple[Any, ...]] = [
            (init_rc, dep, (dep,), 0, 0.0, 0.0, 0.0, 0.0, 0.0, (0,) * p.n_active_ws, False, 0, 0, p.tw_open[dep], gspec["fixed_cost_per_trip"], fp.sc_tfn, 0.0, 0.0)
        ]

        for _depth in range(6):
            if not beam or time.perf_counter() >= deadline:
                break
            next_beam: list[tuple[Any, ...]] = []
            for st in beam:
                rc, u, path, mask, qp, qa, qb, cur_net, max_net, wuse, dirty, washes, crossings, tm, cost, rho, omM, omR = st
                n_vis = mask.bit_count()
                if n_vis >= 1 and not dirty and crossings + (1 if p.zones[u] != p.zones[dep] else 0) <= p.max_crossings:
                    col = evaluate_trip_with_physics(fp, dep, vtype, path + (dep,), mode=mode)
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

                if n_vis < 5:
                    for b in adj[u]:
                        bit = 1 << p.farm_to_idx[b]
                        if mask & bit:
                            continue
                        cc = crossings + (1 if p.zones[u] != p.zones[b] else 0)
                        if cc > p.max_crossings:
                            continue
                        nqp, nqa, nqb = qp + p.q_piglet[b], qa + p.q_adult[b], qb + p.q_backhaul[b]
                        if nqp > gspec["cap_piglet"] + 1e-9 or nqa > gspec["cap_adult"] + 1e-9 or nqb > gspec["cap_backhaul"] + 1e-9:
                            continue
                        ncnet = cur_net + p.q_net[b]
                        nmnet = max(max_net, ncnet)
                        if nqp + nqa + nmnet > gspec["cap_total"] + 1e-9:
                            continue
                        d_int = p.dist_int[(u, b)]
                        t_st = max(tm + float(d_int), p.tw_open[b])
                        if t_st > p.tw_close[b] + 1e-9:
                            continue
                        ntm = t_st + p.service_time
                        if ntm + float(p.dist_int[(b, dep)]) > min(p.tw_close[dep], p.horizon) + 1e-9:
                            continue
                        nrho = fuzzy_decay(rho, p.dist_float[(u, b)], p.lambda_decay)
                        if p.enable_gis_risk_uplift and u in farm_set and (
                            p.zones[u] in p.high_density_zones or p.zones[b] in p.high_density_zones
                        ):
                            nrho = fuzzy_gis_uplift(nrho, fp.g_orig_tfn[u], coeff=p.gis_uplift_coeff)
                        if mode == "M0":
                            r_tfn = fuzzy_farm_exposure(nrho, fp.g_orig_tfn[b], fp.sus_orig_tfn[b])
                            nrho = fuzzy_farm_accumulate(nrho, fp.s_orig_tfn[b])
                        else:
                            r_tfn = nrho.mul(fp.v_fp_tfn[b], unit_bounded=False).scale(100.0)
                            nrho = fuzzy_farm_accumulate(nrho, fp.s_fp_tfn[b])
                        nomM, nomR = max(omM, r_tfn.M), max(omR, r_tfn.R)
                        if nomR - alpha * (nomR - nomM) > eps + 1e-6:
                            continue
                        ndirty = dirty or (b in p.high_farms)
                        nrc = rc + float(d_int) - pi_farm.get(b, 0.0) - d_tm * (ntm - tm)
                        next_beam.append(
                            (nrc, b, path + (b,), mask | bit, nqp, nqa, nqb, ncnet, nmnet, wuse, ndirty, washes, cc, ntm, cost + float(d_int), nrho, nomM, nomR)
                        )

                if washes < p.max_washes_per_trip and n_vis >= 1 and (u not in ws_set):
                    for w in sorted(p.active_stations, key=lambda x: p.dist_int[(u, x)])[:2]:
                        wi = p.ws_to_idx[w]
                        if wuse[wi] >= p.ws_cap:
                            continue
                        cc = crossings + (1 if p.zones[u] != p.zones[w] else 0)
                        if cc > p.max_crossings:
                            continue
                        d_int = p.dist_int[(u, w)]
                        t_st = max(tm + float(d_int), p.tw_open[w])
                        if t_st > p.tw_close[w] + 1e-9:
                            continue
                        ntm = t_st + p.wash_time
                        if ntm + float(p.dist_int[(w, dep)]) > min(p.tw_close[dep], p.horizon) + 1e-9:
                            continue
                        nrho = fuzzy_decay(rho, p.dist_float[(u, w)], p.lambda_decay)
                        if p.enable_gis_risk_uplift and u in farm_set and (
                            p.zones[u] in p.high_density_zones or p.zones[w] in p.high_density_zones
                        ):
                            nrho = fuzzy_gis_uplift(nrho, fp.g_orig_tfn[u], coeff=p.gis_uplift_coeff)
                        nrho = fuzzy_wash_attenuate(nrho, fp.delta_tfn[w])
                        nw = list(wuse)
                        nw[wi] += 1
                        nrc = rc + float(d_int) + p.wash_fee - mu_ws.get(w, 0.0) - d_tm * (ntm - tm)
                        next_beam.append(
                            (nrc, w, path + (w,), mask, qp, qa, qb, cur_net, max_net, tuple(nw), False, washes + 1, cc, ntm, cost + float(d_int) + p.wash_fee, nrho, omM, omR)
                        )

            next_beam.sort(key=lambda z: z[0])
            seen: set[tuple[int, int, tuple[int, ...], bool]] = set()
            pruned: list[tuple[Any, ...]] = []
            for item in next_beam:
                sig = (item[1], item[3], item[9], item[10])
                if sig in seen:
                    continue
                seen.add(sig)
                pruned.append(item)
                if len(pruned) >= beam_width:
                    break
            beam = pruned

    found.sort(key=lambda x: x[0])
    uniq: dict[tuple[tuple[int, int], tuple[int, ...]], FpRouteCol] = {}
    for _, col in found:
        uniq[(col.group_key, col.route)] = col
        if len(uniq) >= 80:
            break
    return list(uniq.values())


def _solve_sp_milp_bounded(
    p: PreparedInstance,
    cols: list[Any],
    eps: float,
    deadline: float,
    alpha: float = 0.80,
    lex_weight: float = 0.0,
) -> dict[str, Any] | None:
    n_f = p.n_farms
    n_ws = p.n_active_ws
    valid = [c for c in cols if c.omega_defuzz <= eps + 1e-6]
    if not valid:
        return None
    nC = len(valid)
    idx_omM, idx_omR = nC, nC + 1
    nVars = nC + 2

    c_vec = np.zeros(nVars, dtype=np.float64)
    lb = np.zeros(nVars, dtype=np.float64)
    ub = np.full(nVars, np.inf, dtype=np.float64)
    integrality = np.zeros(nVars, dtype=np.float64)
    for k, col in enumerate(valid):
        integrality[k] = 1.0
        ub[k] = 1.0
        c_vec[k] = col.cost + lex_weight * getattr(col, "sum_risk", 0.0)
    c_vec[idx_omM] = 1e-4 * alpha
    c_vec[idx_omR] = 1e-4 * (1.0 - alpha)

    rows, cols_i, vals, lhs, rhs = [], [], [], [], []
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

    farm_cols: list[list[int]] = [[] for _ in range(n_f)]
    for k, col in enumerate(valid):
        m = col.farm_mask
        while m:
            lsb = m & -m
            farm_cols[lsb.bit_length() - 1].append(k)
            m ^= lsb
    for fi in range(n_f):
        if not farm_cols[fi]:
            return None
        add_row([(k, 1.0) for k in farm_cols[fi]], 1.0, 1.0)

    for wi in range(n_ws):
        ent = [(k, float(valid[k].wuse[wi])) for k in range(nC) if valid[k].wuse[wi] > 0]
        if ent:
            add_row(ent, -np.inf, float(p.ws_cap))

    for gk in sorted(p.group_specs):
        k_cnt = len(p.vehicles_by_group[gk])
        gk_cols = [k for k in range(nC) if valid[k].group_key == gk]
        if gk_cols:
            add_row([(k, 1.0) for k in gk_cols], -np.inf, float(k_cnt * p.max_trips_per_vehicle))
            dep = gk[0]
            add_row(
                [(k, float(valid[k].min_end_time - p.tw_open[dep] + p.reload_time)) for k in gk_cols],
                -np.inf,
                float(k_cnt) * (min(p.tw_close[dep], p.horizon) - p.tw_open[dep] + p.reload_time),
            )

    for fi in range(n_f):
        ent_M = [(k, float(valid[k].omega_tfn[1])) for k in farm_cols[fi] if valid[k].omega_tfn[1] > 0.0]
        if ent_M:
            add_row(ent_M + [(idx_omM, -1.0)], -np.inf, 0.0)
        ent_R = [(k, float(valid[k].omega_tfn[2])) for k in farm_cols[fi] if valid[k].omega_tfn[2] > 0.0]
        if ent_R:
            add_row(ent_R + [(idx_omR, -1.0)], -np.inf, 0.0)

    if not np.isinf(eps):
        add_row([(idx_omM, alpha), (idx_omR, 1.0 - alpha)], -np.inf, float(eps) + 1e-7)

    for _ in range(6):
        rem_t = deadline - time.perf_counter()
        if rem_t < 0.08:
            break
        mat = coo_matrix((vals, (rows, cols_i)), shape=(r_id, nVars)).tocsc()
        res = milp(
            c_vec,
            integrality=integrality,
            bounds=Bounds(lb, ub),
            constraints=LinearConstraint(mat, lhs, rhs),
            options={"time_limit": min(1.0, max(0.08, rem_t)), "mip_rel_gap": 0.0},
        )
        if res.x is None:
            return None
        sel_idx = [k for k in range(nC) if res.x[k] > 0.5]
        sel_cols = [valid[k] for k in sel_idx]
        sol = pack_trips_into_vehicles(p, sel_cols)  # type: ignore[arg-type]
        if sol is not None:
            omM = max(c.omega_tfn[1] for c in sel_cols)
            omR = max(c.omega_tfn[2] for c in sel_cols)
            return {
                "cost": float(sum(c.cost for c in sel_cols)),
                "omega_defuzz": float(omR - alpha * (omR - omM)),
                "solution": sol,
                "selected_cols": sel_cols,
            }
        add_row([(k, 1.0) for k in sel_idx], -np.inf, float(len(sel_idx) - 1))
    return None


def solve_a2_beam_fp_timeboxed(
    fp: FpPhysics,
    witness_entry: dict[str, Any],
    budget_s: float = 3.0,
    seed: int = 42,
    lex_weight: float = 1e-4,
    mode: str = "M1",
) -> dict[str, Any]:
    """Equal-budget 3.0s scalable A2-Beam solver parameterized cleanly by mode (`M0` or `M1`)."""
    t0 = time.perf_counter()
    deadline = t0 + budget_s
    p = fp.p
    alpha = fp.alpha

    wit_cols = _witness_to_fp_cols(fp, witness_entry, mode=mode)
    harvest_dl = t0 + min(0.9, 0.30 * budget_s)
    init_cols = _harvest_fp_bounded(fp, witness_entry, deadline=harvest_dl, seed=seed, mode=mode)
    pool: dict[tuple[tuple[int, int], tuple[int, ...]], FpRouteCol] = {
        (c.group_key, c.route): c for c in init_cols
    }
    for c in wit_cols:
        pool[(c.group_key, c.route)] = c

    cg_dl = t0 + 0.55 * budget_s
    n_f, n_ws = p.n_farms, p.n_active_ws
    group_list = sorted(p.group_specs)
    for eps_a in (90.0, 50.0, 28.0):
        if time.perf_counter() >= cg_dl:
            break
        cur_cols = [c for c in pool.values() if c.omega_defuzz <= eps_a + 1e-6]
        if not cur_cols:
            continue
        nC = len(cur_cols)
        nVars = nC + n_f
        c_vec = np.array([c.cost for c in cur_cols] + [1e5] * n_f, dtype=np.float64)
        rows, cols_i, vals = [], [], []
        for k, col in enumerate(cur_cols):
            m = col.farm_mask
            while m:
                lsb = m & -m
                rows.append(lsb.bit_length() - 1)
                cols_i.append(k)
                vals.append(1.0)
                m ^= lsb
        for fi in range(n_f):
            rows.append(fi)
            cols_i.append(nC + fi)
            vals.append(1.0)
        Aeq = coo_matrix((vals, (rows, cols_i)), shape=(n_f, nVars)).tocsc()
        u_rows, u_cols, u_vals, bub = [], [], [], []
        u_id = 0
        for wi in range(n_ws):
            for k, col in enumerate(cur_cols):
                if col.wuse[wi] > 0:
                    u_rows.append(u_id)
                    u_cols.append(k)
                    u_vals.append(float(col.wuse[wi]))
            bub.append(float(p.ws_cap))
            u_id += 1
        gk_rc, gk_rt = {}, {}
        for gk in group_list:
            k_cnt = len(p.vehicles_by_group[gk])
            dep = gk[0]
            gk_rc[gk] = u_id
            for k, col in enumerate(cur_cols):
                if col.group_key == gk:
                    u_rows.append(u_id)
                    u_cols.append(k)
                    u_vals.append(1.0)
            bub.append(float(k_cnt * p.max_trips_per_vehicle))
            u_id += 1
            gk_rt[gk] = u_id
            for k, col in enumerate(cur_cols):
                if col.group_key == gk:
                    u_rows.append(u_id)
                    u_cols.append(k)
                    u_vals.append(float(col.min_end_time - p.tw_open[dep] + p.reload_time))
            bub.append(float(k_cnt) * (min(p.tw_close[dep], p.horizon) - p.tw_open[dep] + p.reload_time))
            u_id += 1
        Aub = coo_matrix((u_vals, (u_rows, u_cols)), shape=(u_id, nVars)).tocsc()
        lp = linprog(c_vec, A_ub=Aub, b_ub=np.array(bub, dtype=np.float64), A_eq=Aeq, b_eq=np.ones(n_f), bounds=(0.0, None), method="highs")
        if lp.success:
            pi_f = {p.farms[fi]: float(lp.eqlin.marginals[fi]) for fi in range(n_f)}
            mu_w = {p.active_stations[wi]: float(lp.ineqlin.marginals[wi]) for wi in range(n_ws)}
            sig_c = {gk: float(lp.ineqlin.marginals[gk_rc[gk]]) for gk in group_list}
            sig_t = {gk: float(lp.ineqlin.marginals[gk_rt[gk]]) for gk in group_list}
            for col in _beam_price_fp(fp, pi_f, mu_w, sig_c, sig_t, eps=eps_a, deadline=cg_dl, mode=mode):
                pool[(col.group_key, col.route)] = col

    final_cols = list(pool.values())
    raw_records: list[dict[str, Any]] = []
    eps_cur = 150.0
    while time.perf_counter() < deadline - 0.10 and len(raw_records) < 18:
        rec = _solve_sp_milp_bounded(fp.p, final_cols, eps=eps_cur, deadline=deadline, alpha=alpha, lex_weight=lex_weight)
        if rec is None:
            break
        raw_records.append(rec)
        nxt = float(rec["omega_defuzz"]) - 0.50
        if nxt < 0.0 or nxt >= eps_cur - 1e-6:
            break
        eps_cur = nxt

    if not raw_records:
        for wkey in ("cost_witness", "biosecure_witness"):
            if wkey in witness_entry and witness_entry[wkey]:
                diag = evaluate_solution_diagnostics(fp, witness_entry[wkey], verify_g1_g9=True)
                raw_records.append(
                    {
                        "cost": diag["cost"],
                        "omega_defuzz": diag["m0_omega_late"] if mode == "M0" else diag["m1_omega_late"],
                        "solution": witness_entry[wkey],
                    }
                )
    front, _, _ = _dedup_frontier_solutions(raw_records)
    return {"front_records": front, "runtime_s": time.perf_counter() - t0}


def _summarize_front(
    fp: FpPhysics,
    front_recs: list[dict[str, Any]],
    own_mode: str,
    verify_m0_validator: bool = False,
) -> dict[str, Any]:
    """Summarize frontier under both own physics and cross-evaluation under M1."""
    diags: list[dict[str, Any]] = []
    for rec in front_recs:
        if verify_m0_validator:
            rep = validate_pure_vrp_solution(fp.p.raw, rec["solution"], eps=float("inf"), alpha=fp.alpha, defuzz_timing="late")
            if not rep.feasible:
                raise AssertionError(f"M0 validator failed: {rep.violations}")
        d = evaluate_solution_diagnostics(fp, rec["solution"], verify_g1_g9=True)
        diags.append(d)

    if own_mode == "M0":
        own_oms = [d["m0_omega_late"] for d in diags]
        own_pouts = [d["m0_p_outbreak"] for d in diags]
        own_pouts_cal = [d["m0_p_outbreak_cal"] for d in diags]
        own_sums = [d["m0_sum_risk"] for d in diags]
        low_rec = min(diags, key=lambda d: (d["m0_omega_late"], d["cost"]))
    else:
        own_oms = [d["m1_omega_late"] for d in diags]
        own_pouts = [d["m1_p_outbreak"] for d in diags]
        own_pouts_cal = [d["m1_p_outbreak_cal"] for d in diags]
        own_sums = [d["m1_sum_risk"] for d in diags]
        low_rec = min(diags, key=lambda d: (d["m1_omega_late"], d["cost"]))

    m1_low_rec = min(diags, key=lambda d: (d["m1_omega_late"], d["cost"]))
    return {
        "n_pts": len(diags),
        "best_cost": min(d["cost"] for d in diags),
        "mean_cost": statistics.fmean(d["cost"] for d in diags),
        "min_omega_own": min(own_oms),
        "mean_omega_own": statistics.fmean(own_oms),
        "mean_p_outbreak_own": statistics.fmean(own_pouts),
        "min_p_outbreak_own": min(own_pouts),
        "max_p_outbreak_own": max(own_pouts),
        "mean_p_outbreak_cal_own": statistics.fmean(own_pouts_cal),
        "min_p_outbreak_cal_own": min(own_pouts_cal),
        "mean_sum_risk_own": statistics.fmean(own_sums),
        "eval_under_m1_min_omega": min(d["m1_omega_late"] for d in diags),
        "eval_under_m1_mean_omega": statistics.fmean(d["m1_omega_late"] for d in diags),
        "eval_under_m1_mean_p_outbreak": statistics.fmean(d["m1_p_outbreak"] for d in diags),
        "eval_under_m1_min_p_outbreak": min(d["m1_p_outbreak"] for d in diags),
        "eval_under_m1_mean_p_outbreak_cal": statistics.fmean(d["m1_p_outbreak_cal"] for d in diags),
        "eval_under_m1_min_p_outbreak_cal": min(d["m1_p_outbreak_cal"] for d in diags),
        "eval_under_m1_mean_sum_risk": statistics.fmean(d["m1_sum_risk"] for d in diags),
        "dirty_to_clean_mean": statistics.fmean(d["dirty_to_clean_arcs"] for d in diags),
        "tier_downgrade_mean": statistics.fmean(d["tier_downgrade_arcs"] for d in diags),
        "clean_to_red_mean": statistics.fmean(d["clean_to_red_arcs"] for d in diags),
        "pct_monotone_mean": statistics.fmean(d["pct_monotone_trips"] for d in diags),
        "low_anchor_dirty_to_clean": m1_low_rec["dirty_to_clean_arcs"],
        "low_anchor_pct_monotone": m1_low_rec["pct_monotone_trips"],
        "low_anchor_m1_omega": low_rec["m1_omega_late"],
        "diags": diags,
    }


def main() -> None:
    t_all = time.perf_counter()
    wits = json.loads((DATA_DIR / "baseline_witnesses.json").read_text(encoding="utf-8"))

    part_a_rows: list[dict[str, Any]] = []
    el_rows: list[dict[str, Any]] = []

    print("=== Part A: Exact Zero-MILP A2-Profile-9C Audit on 7 n=12 Instances ===")
    for iid in PART_A_IDS:
        inst = json.loads((DATA_DIR / f"{iid}.json").read_text(encoding="utf-8"))
        p = prepare_instance(inst)
        fp = build_fp_physics(inst, p, alpha=0.80)
        w_entry = wits.get(iid)

        # 1. M0 Exact
        t0 = time.perf_counter()
        cols_m0 = enumerate_exact_routes_9c(p, alpha=0.80, witness_entry=w_entry)
        res_m0 = solve_a2_profile_9c(p, cols_m0, alpha=0.80)
        rt_m0 = time.perf_counter() - t0
        sum_m0 = _summarize_front(fp, res_m0["front_records"], own_mode="M0", verify_m0_validator=True)

        # 2. M1 Enumerate once, then join for M1-PureMax, M1-LexTie, M1-SoftSum
        t1 = time.perf_counter()
        cols_m1_raw = enumerate_exact_routes_fp_epi(fp, witness_entry=w_entry)
        enum_m1_t = time.perf_counter() - t1

        res_m1 = solve_a2_profile_fp_epi(fp, cols_m1_raw, lex_weight=0.0, method_name="M1-PureMax")
        sum_m1 = _summarize_front(fp, res_m1["front_records"], own_mode="M1", verify_m0_validator=False)

        res_m1_tie = solve_a2_profile_fp_epi(fp, cols_m1_raw, lex_weight=1e-4, method_name="M1-LexTie")
        sum_m1_tie = _summarize_front(fp, res_m1_tie["front_records"], own_mode="M1", verify_m0_validator=False)
        tie_cost_delta_pct = (
            100.0 * (sum_m1_tie["mean_cost"] - sum_m1["mean_cost"]) / sum_m1["mean_cost"]
            if sum_m1["mean_cost"] > 0
            else 0.0
        )

        res_m1_soft = solve_a2_profile_fp_epi(fp, cols_m1_raw, lex_weight=0.15, method_name="M1-SoftSum")
        sum_m1_soft = _summarize_front(fp, res_m1_soft["front_records"], own_mode="M1", verify_m0_validator=False)
        soft_cost_delta_pct = (
            100.0 * (sum_m1_soft["mean_cost"] - sum_m1["mean_cost"]) / sum_m1["mean_cost"]
            if sum_m1["mean_cost"] > 0
            else 0.0
        )

        # Early-vs-Late Defuzz under M1 across M1-PureMax Pareto points
        for d in sum_m1["diags"]:
            el_rows.append(
                {
                    "instance_id": iid,
                    "regime": inst["fuzzy_regime"],
                    "m1_late": d["m1_omega_late"],
                    "m1_early": d["m1_omega_early"],
                    "delta": d["m1_delta_early_late"],
                }
            )

        row = {
            "instance_id": iid,
            "regime": inst["fuzzy_regime"],
            "rt_m0_s": round(rt_m0, 3),
            "rt_m1_s": round(enum_m1_t + res_m1["runtime_s"], 3),
            "rt_m1_tie_s": round(enum_m1_t + res_m1_tie["runtime_s"], 3),
            "rt_m1_soft_s": round(enum_m1_t + res_m1_soft["runtime_s"], 3),
            "m0": {k: v for k, v in sum_m0.items() if k != "diags"},
            "m1": {k: v for k, v in sum_m1.items() if k != "diags"},
            "m1_tie": {k: v for k, v in sum_m1_tie.items() if k != "diags"},
            "m1_soft": {k: v for k, v in sum_m1_soft.items() if k != "diags"},
            "m1_tie_mean_cost_delta_pct": round(tie_cost_delta_pct, 5),
            "m1_soft_mean_cost_delta_pct": round(soft_cost_delta_pct, 5),
            "bio_anchor_p_spread_1pct_cost": res_m1["bio_anchor_p_spread_1pct_cost"],
            "bio_anchor_pcal_spread_1pct_cost": res_m1["bio_anchor_pcal_spread_1pct_cost"],
            "bio_anchor_sumr_spread_1pct_cost": res_m1["bio_anchor_sumr_spread_1pct_cost"],
        }
        part_a_rows.append(row)
        print(
            f"[{iid}] ({row['rt_m1_s']:.1f}s) M0->M1 minOm={sum_m0['eval_under_m1_min_omega']:.2f} vs M1={sum_m1['min_omega_own']:.2f} | "
            f"d2c {sum_m0['dirty_to_clean_mean']:.2f}->{sum_m1['dirty_to_clean_mean']:.2f} | "
            f"mono {sum_m0['pct_monotone_mean']:.1f}%->{sum_m1['pct_monotone_mean']:.1f}% | "
            f"SumR Pure={sum_m1['mean_sum_risk_own']:.1f} Tie={sum_m1_tie['mean_sum_risk_own']:.1f} Soft={sum_m1_soft['mean_sum_risk_own']:.1f} (dC={soft_cost_delta_pct:+.2f}%)"
        )

    print("\n=== Part B: Equal-Budget (3.0s) Multi-Depot A2-Beam Verification (4 n=25,50 Instances) ===")
    part_b_rows: list[dict[str, Any]] = []
    for iid in PART_B_IDS:
        inst = json.loads((DATA_DIR / f"{iid}.json").read_text(encoding="utf-8"))
        p = prepare_instance(inst)
        fp = build_fp_physics(inst, p, alpha=0.80)
        w_entry = wits.get(iid)

        # Both M0 and M1 use identical 3.0s timeboxed Beam engine
        res_b0 = solve_a2_beam_fp_timeboxed(fp, w_entry, budget_s=3.0, seed=42, lex_weight=1e-4, mode="M0")
        sum_b0 = _summarize_front(fp, res_b0["front_records"], own_mode="M0", verify_m0_validator=True)

        res_b1 = solve_a2_beam_fp_timeboxed(fp, w_entry, budget_s=3.0, seed=42, lex_weight=1e-4, mode="M1")
        sum_b1 = _summarize_front(fp, res_b1["front_records"], own_mode="M1", verify_m0_validator=False)

        row_b = {
            "instance_id": iid,
            "cohort": inst["cohort"],
            "rt_m0_s": round(res_b0["runtime_s"], 3),
            "rt_m1_s": round(res_b1["runtime_s"], 3),
            "m0": {k: v for k, v in sum_b0.items() if k != "diags"},
            "m1": {k: v for k, v in sum_b1.items() if k != "diags"},
        }
        part_b_rows.append(row_b)
        print(
            f"[{iid}] M0->M1 minOm={sum_b0['eval_under_m1_min_omega']:.2f} vs M1={sum_b1['min_omega_own']:.2f} | "
            f"d2c {sum_b0['dirty_to_clean_mean']:.2f}->{sum_b1['dirty_to_clean_mean']:.2f} | "
            f"mono {sum_b0['pct_monotone_mean']:.1f}%->{sum_b1['pct_monotone_mean']:.1f}% | "
            f"SumR {sum_b0['eval_under_m1_mean_sum_risk']:.1f}->{sum_b1['mean_sum_risk_own']:.1f} | "
            f"P_cal {sum_b0['eval_under_m1_mean_p_outbreak_cal']:.4f}->{sum_b1['mean_p_outbreak_cal_own']:.4f}"
        )

    # Aggregates
    regimes: dict[str, list[dict[str, Any]]] = {}
    for r in el_rows:
        regimes.setdefault(r["regime"], []).append(r)

    summary_json = {
        "total_runtime_s": round(time.perf_counter() - t_all, 2),
        "part_a": part_a_rows,
        "part_b": part_b_rows,
        "m1_early_vs_late_by_regime": {
            reg: {
                "samples": len(lst),
                "mean_delta": statistics.fmean(x["delta"] for x in lst),
                "min_delta": min(x["delta"] for x in lst),
                "max_delta": max(x["delta"] for x in lst),
            }
            for reg, lst in regimes.items()
        },
    }
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    (RESULTS_DIR / "epidemiological_fp_audit.json").write_text(
        json.dumps(summary_json, indent=2), encoding="utf-8"
    )

    # Render Markdown report
    lines = [
        "# First-Principles Epidemiological Sensitivity Audit (`M0` Eq. 4.3 vs `M1` FP-Epi vs `M1-LexTie` / `M1-SoftSum`)",
        "",
        f"- **Total Wall Time:** `{summary_json['total_runtime_s']:.2f} s` | **Verification:** `100%` `M0` via unmodified `validator.py`, `100%` `M1`/`M1-LexTie`/`M1-SoftSum` via independent `G1–G9` + `M1` replay.",
        "- **`M0` (Canonical Eq. 4.3):** `R = 100 * rho * g_j * Sus_j` (`F3=0.797 > F2=0.348 > F1=0.150`), `rho (+) s_j`.",
        "- **`M1` (`FP-Epi`):** Source shedding stays with source `rho (+) (s_j * g_j)` (`0.644 / 0.172 / 0.090`); naive clean-herd protection vulnerability at receiver `v_j` (`F1=0.916 > F2=0.670 > F3=0.470`).",
        "- **Cumulative Daily Outbreak Metrics:** `SumRisk = sum_e R_e`, `P_out_raw = 1 - prod_e (1 - clip(R_e/100))`, and calibrated `P_out_cal = 1 - prod_e (1 - clip(0.10*R_e/100))` (`beta = 0.10` per-exposure transmission factor).",
        "- **Tyranny-of-the-Max Treatments (`M1` Pool):** `M1-PureMax` (`lex=0.0`), `M1-LexTie` (`lex=1e-4`, zero integer cost loss), and `M1-SoftSum` (`lex=0.15`, secondary `SumRisk` pressure).",
        "",
        "## 1. Part A — Exact Zero-MILP (`A2-Profile-9C`, `n = 12`, `7` Instances)",
        "",
        "### 1A. Cross-Evaluation Mis-Specification Regret & Route Biosecurity Ordering (`M0` Evaluated Under `M1` vs True `M1`)",
        "",
        "| Instance | M0→M1 Min $\\Omega$ | True M1 Min $\\Omega$ | M0→M1 $\\Sigma R$ | True M1 $\\Sigma R$ | M0→M1 $P_{\\text{cal}}$ | True M1 $P_{\\text{cal}}$ | Dirty→Clean (M0 vs M1) | Monotone Trips % (M0 vs M1) |",
        "|:---|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for r in part_a_rows:
        m0, m1 = r["m0"], r["m1"]
        lines.append(
            f"| `{r['instance_id']}` | {m0['eval_under_m1_min_omega']:.2f} | {m1['min_omega_own']:.2f} | "
            f"{m0['eval_under_m1_mean_sum_risk']:.1f} | {m1['mean_sum_risk_own']:.1f} | "
            f"{m0['eval_under_m1_mean_p_outbreak_cal']:.4f} | {m1['mean_p_outbreak_cal_own']:.4f} | "
            f"{m0['dirty_to_clean_mean']:.2f} vs {m1['dirty_to_clean_mean']:.2f} | "
            f"{m0['pct_monotone_mean']:.1f}% vs {m1['pct_monotone_mean']:.1f}% |"
        )

    lines.extend(
        [
            "",
            f"- **Part A Mean (`7` exact instances):** `M0->M1 Min Omega = {statistics.fmean(r['m0']['eval_under_m1_min_omega'] for r in part_a_rows):.2f}` vs `M1 Min Omega = {statistics.fmean(r['m1']['min_omega_own'] for r in part_a_rows):.2f}` | "
            f"`M0->M1 SumRisk = {statistics.fmean(r['m0']['eval_under_m1_mean_sum_risk'] for r in part_a_rows):.1f}` vs `M1 SumRisk = {statistics.fmean(r['m1']['mean_sum_risk_own'] for r in part_a_rows):.1f}` | "
            f"`P_cal = {statistics.fmean(r['m0']['eval_under_m1_mean_p_outbreak_cal'] for r in part_a_rows):.4f} -> {statistics.fmean(r['m1']['mean_p_outbreak_cal_own'] for r in part_a_rows):.4f}` | "
            f"`Dirty->Clean = {statistics.fmean(r['m0']['dirty_to_clean_mean'] for r in part_a_rows):.2f} -> {statistics.fmean(r['m1']['dirty_to_clean_mean'] for r in part_a_rows):.2f}` | "
            f"`Monotone Trips = {statistics.fmean(r['m0']['pct_monotone_mean'] for r in part_a_rows):.1f}% -> {statistics.fmean(r['m1']['pct_monotone_mean'] for r in part_a_rows):.1f}%`.",
            "",
            "### 1B. Tyranny of the Max Quantification (`M1-PureMax` vs `M1-LexTie` vs `M1-SoftSum`)",
            "",
            "| Instance | PureMax $\\Sigma R$ | LexTie $\\Sigma R$ | SoftSum $\\Sigma R$ (Cost $\\Delta\\%$) | PureMax $P_{\\text{cal}}$ | SoftSum $P_{\\text{cal}}$ | Anchor $\\Sigma R$ Range (≤1% Cost) |",
            "|:---|---:|---:|:---:|---:|---:|:---:|",
        ]
    )
    for r in part_a_rows:
        m1, tie, soft = r["m1"], r["m1_tie"], r["m1_soft"]
        lo_s, hi_s = r["bio_anchor_sumr_spread_1pct_cost"]
        lines.append(
            f"| `{r['instance_id']}` | {m1['mean_sum_risk_own']:.1f} | {tie['mean_sum_risk_own']:.1f} | "
            f"{soft['mean_sum_risk_own']:.1f} ({r['m1_soft_mean_cost_delta_pct']:+.2f}%) | "
            f"{m1['mean_p_outbreak_cal_own']:.4f} | {soft['mean_p_outbreak_cal_own']:.4f} | [{lo_s:.1f}, {hi_s:.1f}] |"
        )

    lines.extend(
        [
            "",
            "### 1C. Early-vs-Late Defuzzification Survival Under `M1` (`alpha = 0.80`)",
            "",
            "| Uncertainty Regime | Samples | Mean `Omega_late - Omega_early` | Min Gap | Max Gap |",
            "|:---|---:|---:|---:|---:|",
        ]
    )
    for reg, stats_d in summary_json["m1_early_vs_late_by_regime"].items():
        lines.append(
            f"| `{reg}` | {stats_d['samples']} | {stats_d['mean_delta']:+.4f} | {stats_d['min_delta']:+.4f} | {stats_d['max_delta']:+.4f} |"
        )

    lines.extend(
        [
            "",
            "## 2. Part B — Equal-Budget (`3.0s`) Multi-Depot Verification (`n = 25, 50`, `4` Instances)",
            "",
            "| Instance | M0→M1 Min $\\Omega$ | True M1 Min $\\Omega$ | M0→M1 $\\Sigma R$ | True M1 $\\Sigma R$ | M0→M1 $P_{\\text{cal}}$ | True M1 $P_{\\text{cal}}$ | Dirty→Clean (M0 vs M1) | Monotone Trips % (M0 vs M1) | Time (M0 / M1 s) |",
            "|:---|---:|---:|---:|---:|---:|---:|---:|---:|:---:|",
        ]
    )
    for r in part_b_rows:
        m0, m1 = r["m0"], r["m1"]
        lines.append(
            f"| `{r['instance_id']}` | {m0['eval_under_m1_min_omega']:.2f} | {m1['min_omega_own']:.2f} | "
            f"{m0['eval_under_m1_mean_sum_risk']:.1f} | {m1['mean_sum_risk_own']:.1f} | "
            f"{m0['eval_under_m1_mean_p_outbreak_cal']:.4f} | {m1['mean_p_outbreak_cal_own']:.4f} | "
            f"{m0['dirty_to_clean_mean']:.2f} vs {m1['dirty_to_clean_mean']:.2f} | "
            f"{m0['pct_monotone_mean']:.1f}% vs {m1['pct_monotone_mean']:.1f}% | {r['rt_m0_s']:.2f} / {r['rt_m1_s']:.2f} |"
        )

    (RESULTS_DIR / "EPIDEMIOLOGICAL_FIRST_PRINCIPLES_AUDIT.md").write_text(
        "\n".join(lines) + "\n", encoding="utf-8"
    )
    print(f"\nAudit complete in {summary_json['total_runtime_s']:.2f}s.")


if __name__ == "__main__":
    main()
