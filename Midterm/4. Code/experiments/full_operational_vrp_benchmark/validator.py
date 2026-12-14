#!/usr/bin/env python3
"""Independent Feasibility Checker, Late-Defuzzification Risk Evaluator & Bi-Objective Archive Scorer
for Pure Fixed-Station Full Operational BA-VRP (`y_bar_w` Exogenous, ZERO LRP).

Enforces ALL 9 Chapter 4.4 operational & biosecurity constraint groups + Lean 4 formal repairs:
  G1_fixed_station_access : Exogenous active C&D stations y_bar_w in {0,1} (NO endogenous y_w / f_w),
                            ws_cap virtual copies (Theorem 7), max_washes_per_trip
  G2_biosecurity_ceiling  : End-to-end TFN contamination-memory propagation + final-step defuzzification
                            Omega_defuzz <= eps (Late-Defuzzification default; Early ablation supported)
  G3_dirty_depot_protection: Stateful high-risk dirty flag z in {0,1}; no depot return (or optional
                            low-farm entry) while dirty even at eps = inf (Theorems 3-5)
  G4_compartment_capacity : Piglet, adult, backhaul caps + dynamic onboard total load check
  G5_time_windows         : Farm service TW [a_i, b_i], depot TW, dwell times, shift horizon H
  G6_gis_crossings        : Max GIS regional zone transitions per trip <= max_crossings
  G7_road_access          : Rural road-access compatibility Type(k) in AllowedTypes(j)
  G8_multidepot_multitrip : Home depot enforcement, <= max_trips_per_vehicle, reload buffer >= 30 min
  G9_coverage_and_flow    : Exact 1-visit farm coverage, disjoint node sets, flow validity,
                            per-trip gated outsourced cost (Theorem 8)

Imports NO solver code; computes Stage-1 parameters strictly via fuzzy_late_engine.py.
"""
from __future__ import annotations

from dataclasses import dataclass, field
import math
from pathlib import Path
import sys
from typing import Any

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from fuzzy_late_engine import (  # noqa: E402
    TFN,
    build_early_crisp_risk_profile,
    build_fuzzy_risk_profile,
    defuzzify_tfn,
    fuzzy_decay,
    fuzzy_depot_exposure,
    fuzzy_farm_accumulate,
    fuzzy_farm_exposure,
    fuzzy_gis_uplift,
    fuzzy_wash_attenuate,
)

CONSTRAINT_GROUPS = (
    "G1_fixed_station_access",
    "G2_biosecurity_ceiling",
    "G3_dirty_depot_protection",
    "G4_compartment_capacity",
    "G5_time_windows",
    "G6_gis_crossings",
    "G7_road_access",
    "G8_multidepot_multitrip",
    "G9_coverage_and_flow",
)


@dataclass
class PureVrpValidationReport:
    feasible: bool = True
    travel_cost: float = 0.0
    wash_cost: float = 0.0
    fleet_fixed_cost: float = 0.0
    total_cost: float = 0.0
    omega_tfn: tuple[float, float, float] = (0.0, 0.0, 0.0)
    omega_defuzz: float = 0.0
    defuzz_method: str = "right_alpha_cut"
    defuzz_timing: str = "late"
    alpha: float = 0.80
    epistemic_right_spread: float = 0.0
    epistemic_support_width: float = 0.0
    violations: list[str] = field(default_factory=list)
    violation_counts_by_group: dict[str, int] = field(
        default_factory=lambda: {g: 0 for g in CONSTRAINT_GROUPS}
    )
    trip_summaries: list[dict[str, Any]] = field(default_factory=list)

    def fail(self, group: str, msg: str) -> None:
        if group not in self.violation_counts_by_group:
            raise KeyError(f"Unknown constraint group {group!r}")
        self.feasible = False
        self.violation_counts_by_group[group] += 1
        self.violations.append(f"[{group}] {msg}")


def _euclid_dist(coords: dict[int, tuple[float, float]], a: int, b: int) -> float:
    xa, ya = coords[a]
    xb, yb = coords[b]
    return math.hypot(xa - xb, ya - yb)


def _mem_add_crisp(rho: float, s: float) -> float:
    return max(0.0, min(1.0, s + (1.0 - s) * rho))


def _resolve_exogenous_stations(
    instance: dict[str, Any], wash_stations: set[int], rep: PureVrpValidationReport
) -> set[int]:
    """Validate and return exogenous active C&D wash stations W_bar (Pure VRP only)."""
    if "station_fixed_costs" in instance:
        rep.fail(
            "G1_fixed_station_access",
            "Pure VRP instance must NOT contain LRP field 'station_fixed_costs'",
        )

    raw_active = instance.get("active_stations")
    raw_ybar = instance.get("y_bar")
    if raw_active is None or raw_ybar is None:
        rep.fail(
            "G1_fixed_station_access",
            "Instance must specify exogenous 'active_stations' and 'y_bar'",
        )
        return set()

    active_set = {int(w) for w in raw_active}
    if not active_set <= wash_stations:
        rep.fail(
            "G1_fixed_station_access",
            f"Exogenous active_stations out of range: {sorted(active_set - wash_stations)}",
        )
    y_bar_map = {int(k): int(v) for k, v in raw_ybar.items()}
    if set(y_bar_map.keys()) != wash_stations:
        rep.fail(
            "G1_fixed_station_access",
            "Exogenous y_bar keys must match instance wash_stations exactly",
        )
    for w, val in y_bar_map.items():
        if val not in (0, 1):
            rep.fail("G1_fixed_station_access", f"y_bar[{w}]={val} must be binary 0 or 1")
    from_ybar = {w for w, val in y_bar_map.items() if val == 1}
    if from_ybar != active_set:
        rep.fail(
            "G1_fixed_station_access",
            f"y_bar ({sorted(from_ybar)}) disagrees with active_stations ({sorted(active_set)})",
        )
    return active_set


def validate_pure_vrp_solution(
    instance: dict[str, Any],
    solution: dict[str, Any],
    eps: float = float("inf"),
    alpha: float | None = None,
    defuzz_method: str = "right_alpha_cut",
    defuzz_timing: str = "late",
) -> PureVrpValidationReport:
    """Validate a Pure Fixed-Station BA-VRP solution against all 9 constraint groups."""
    if defuzz_timing not in ("late", "early"):
        raise ValueError(f"defuzz_timing must be 'late' or 'early', got {defuzz_timing!r}")

    rep = PureVrpValidationReport(defuzz_method=defuzz_method, defuzz_timing=defuzz_timing)

    depots = {int(x) for x in instance["depots"]}
    farms = {int(x) for x in instance["farms"]}
    wash_stations = {int(x) for x in instance["wash_stations"]}
    if (depots & farms) or (depots & wash_stations) or (farms & wash_stations):
        rep.fail(
            "G9_coverage_and_flow",
            "Instance node sets depots/farms/wash_stations are not pairwise disjoint",
        )
        return rep
    all_nodes = depots | farms | wash_stations

    # Pure VRP scope guard: solution cannot decide station openings (no LRP y_w)
    if "open_stations" in solution:
        rep.fail(
            "G1_fixed_station_access",
            "Pure VRP solution must NOT specify 'open_stations' (y_bar_w is fixed exogenous)",
        )
    active_stations = _resolve_exogenous_stations(instance, wash_stations, rep)

    coords = {int(k): (float(v[0]), float(v[1])) for k, v in instance["coords"].items()}
    zones = {int(k): int(v) for k, v in instance["zones"].items()}
    high_density_zones = {int(z) for z in instance.get("high_density_zones", [])}
    tw_open = {int(k): float(v[0]) for k, v in instance["time_windows"].items()}
    tw_close = {int(k): float(v[1]) for k, v in instance["time_windows"].items()}

    farm_risk_classes = {int(k): str(v) for k, v in instance["farm_risk_classes"].items()}
    high_farms = {f for f, cls in farm_risk_classes.items() if cls == "high"}
    low_farms = {f for f, cls in farm_risk_classes.items() if cls == "low"}

    q_piglet = {int(k): float(v) for k, v in instance["demands_piglet"].items()}
    q_adult = {int(k): float(v) for k, v in instance["demands_adult"].items()}
    q_backhaul = {int(k): float(v) for k, v in instance["demands_backhaul"].items()}
    allowed_types = {
        int(k): {int(t) for t in v} for k, v in instance["allowed_vehicle_types"].items()
    }
    vehicles_by_id = {int(v["id"]): v for v in instance["vehicles"]}

    horizon = float(instance.get("horizon", 800.0))
    reload_time = float(instance.get("reload_time", 30.0))
    wash_fee = float(instance.get("wash_fee", 30.0))
    wash_time = float(instance.get("wash_time", 20.0))
    service_time = float(instance.get("service_time", 10.0))
    lambda_decay = float(instance.get("lambda_decay", 0.005))
    ws_cap = int(instance.get("ws_cap", 2))
    max_washes_per_trip = instance.get("max_washes_per_trip", 2)
    if max_washes_per_trip is not None:
        max_washes_per_trip = int(max_washes_per_trip)
    max_crossings = int(instance.get("max_crossings", 2))
    max_trips_per_vehicle = int(instance.get("max_trips_per_vehicle", 5))
    enable_gis_risk_uplift = bool(instance.get("enable_gis_risk_uplift", True))
    gis_uplift_coeff = float(instance.get("gis_uplift_coeff", 0.35))
    block_dirty_to_clean_farm = bool(instance.get("block_dirty_to_clean_farm", False))
    return_to_home_depot = bool(instance.get("return_to_home_depot", True))

    resolved_alpha = (
        float(instance["fuzzy_stage1"].get("alpha_default", 0.80))
        if alpha is None
        else float(alpha)
    )
    rep.alpha = resolved_alpha

    fuzzy_prof = build_fuzzy_risk_profile(
        instance["fuzzy_stage1"], farm_risk_classes, sorted(wash_stations)
    )
    early_prof = (
        build_early_crisp_risk_profile(
            instance["fuzzy_stage1"],
            farm_risk_classes,
            sorted(wash_stations),
            alpha=resolved_alpha,
        )
        if defuzz_timing == "early"
        else None
    )

    raw_vehicle_trips = solution.get("vehicle_trips", {})
    normalized_trips: dict[int, list[dict[str, Any]]] = {}
    for raw_vid, trips in raw_vehicle_trips.items():
        vid = int(raw_vid)
        if vid not in vehicles_by_id:
            rep.fail("G8_multidepot_multitrip", f"Unknown vehicle ID {vid}")
            continue
        parsed_list: list[dict[str, Any]] = []
        for trip in trips:
            if isinstance(trip, dict):
                route = [int(x) for x in trip.get("route", [])]
                dep_t = trip.get("departure_time")
                parsed_list.append(
                    {
                        "route": route,
                        "departure_time": float(dep_t) if dep_t is not None else None,
                    }
                )
            else:
                parsed_list.append({"route": [int(x) for x in trip], "departure_time": None})
        if parsed_list:
            normalized_trips[vid] = parsed_list

    farm_visits = {f: 0 for f in farms}
    station_visits = {w: 0 for w in wash_stations}
    total_travel_cost = 0.0
    total_washes = 0
    total_fleet_fixed_cost = 0.0
    omega_tfn_peak = TFN(0.0, 0.0, 0.0, unit_bounded=False)
    omega_early_peak = 0.0

    for vid in sorted(normalized_trips):
        veh = vehicles_by_id[vid]
        v_type = int(veh["type"])
        home_depot = int(veh["home_depot"])
        q_cap_piglet = float(veh["cap_piglet"])
        q_cap_adult = float(veh["cap_adult"])
        q_cap_backhaul = float(veh["cap_backhaul"])
        q_cap_total = float(veh["cap_total"])
        trip_fee = float(veh.get("fixed_cost_per_trip", veh.get("fixed_cost", 0.0)))
        trips = normalized_trips[vid]

        if len(trips) > max_trips_per_vehicle:
            rep.fail(
                "G8_multidepot_multitrip",
                f"Vehicle {vid} executes {len(trips)} trips > max {max_trips_per_vehicle}",
            )

        prev_trip_end: float | None = None

        for t_idx, trip_obj in enumerate(trips):
            route = trip_obj["route"]
            dep_spec = trip_obj["departure_time"]

            if len(route) < 3:
                rep.fail("G9_coverage_and_flow", f"Vehicle {vid} trip {t_idx} too short: {route}")
                continue
            unknown = [u for u in route if u not in all_nodes]
            if unknown:
                rep.fail(
                    "G9_coverage_and_flow",
                    f"Vehicle {vid} trip {t_idx} unknown nodes {unknown}",
                )
                continue

            start_node, end_node = route[0], route[-1]
            if start_node not in depots or end_node not in depots:
                rep.fail(
                    "G8_multidepot_multitrip",
                    f"Vehicle {vid} trip {t_idx} endpoints ({start_node}, {end_node}) not in depots",
                )
                continue
            if return_to_home_depot and (start_node != home_depot or end_node != home_depot):
                rep.fail(
                    "G8_multidepot_multitrip",
                    f"Vehicle {vid} trip {t_idx} endpoints ({start_node}, {end_node}) != home_depot {home_depot}",
                )

            trip_farms = [u for u in route[1:-1] if u in farms]
            if not trip_farms:
                rep.fail(
                    "G9_coverage_and_flow",
                    f"Vehicle {vid} trip {t_idx} serves 0 farms (idle/degenerate trip): {route}",
                )
            else:
                # Lean Theorem 8: outsourced surcharge charged ONLY for trips with >= 1 productive farm visit
                total_fleet_fixed_cost += trip_fee

            # G4: Compartment totals & initial onboard total check
            init_piglet = sum(q_piglet.get(f, 0.0) for f in trip_farms)
            init_adult = sum(q_adult.get(f, 0.0) for f in trip_farms)
            tot_backhaul = sum(q_backhaul.get(f, 0.0) for f in trip_farms)

            if init_piglet > q_cap_piglet + 1e-9:
                rep.fail(
                    "G4_compartment_capacity",
                    f"Vehicle {vid} trip {t_idx} piglet load {init_piglet} > {q_cap_piglet}",
                )
            if init_adult > q_cap_adult + 1e-9:
                rep.fail(
                    "G4_compartment_capacity",
                    f"Vehicle {vid} trip {t_idx} adult load {init_adult} > {q_cap_adult}",
                )
            if tot_backhaul > q_cap_backhaul + 1e-9:
                rep.fail(
                    "G4_compartment_capacity",
                    f"Vehicle {vid} trip {t_idx} backhaul load {tot_backhaul} > {q_cap_backhaul}",
                )

            onboard = init_piglet + init_adult
            if onboard > q_cap_total + 1e-9:
                rep.fail(
                    "G4_compartment_capacity",
                    f"Vehicle {vid} trip {t_idx} initial onboard {onboard} > total {q_cap_total}",
                )

            # G5 & G8: Departure time & inter-trip reload buffer
            if dep_spec is not None:
                t_cur = float(dep_spec)
                if t_cur < tw_open[start_node] - 1e-9 or t_cur > tw_close[start_node] + 1e-9:
                    rep.fail(
                        "G5_time_windows",
                        f"Vehicle {vid} trip {t_idx} departure {t_cur} outside depot window [{tw_open[start_node]}, {tw_close[start_node]}]",
                    )
            else:
                t_cur = (
                    tw_open[start_node]
                    if prev_trip_end is None
                    else max(tw_open[start_node], prev_trip_end + reload_time)
                )

            if prev_trip_end is not None and t_cur < prev_trip_end + reload_time - 1e-9:
                rep.fail(
                    "G8_multidepot_multitrip",
                    f"Vehicle {vid} trip {t_idx} departure {t_cur:.2f} < prev_end + reload ({prev_trip_end:.2f} + {reload_time:.2f})",
                )
            trip_start_time = t_cur

            rho_tfn: TFN = fuzzy_prof["sc_tfn"]
            rho_early = float(early_prof["sc"]) if early_prof is not None else 0.0
            dirty = False
            r_washes = 0
            r_crossings = 0
            trip_travel_cost = 0.0
            trip_omega_tfn = TFN(0.0, 0.0, 0.0, unit_bounded=False)
            trip_omega_early = 0.0
            trip_end_time = t_cur

            for arc_idx, (a, b) in enumerate(zip(route[:-1], route[1:])):
                if a == b:
                    rep.fail(
                        "G9_coverage_and_flow",
                        f"Vehicle {vid} trip {t_idx} self-loop {a}->{b}",
                    )
                    continue

                if arc_idx > 0 and a in depots:
                    rep.fail(
                        "G9_coverage_and_flow",
                        f"Vehicle {vid} trip {t_idx} visits intermediate depot {a} mid-trip",
                    )

                d = _euclid_dist(coords, a, b)
                d_int = int(d)
                trip_travel_cost += d_int
                total_travel_cost += d_int

                if zones[a] != zones[b]:
                    r_crossings += 1

                # G5: Arrival and service start time
                t_arr = t_cur + float(d_int)
                t_start = max(t_arr, tw_open[b])
                if t_start > tw_close[b] + 1e-9:
                    rep.fail(
                        "G5_time_windows",
                        f"Vehicle {vid} trip {t_idx} arrives node {b} at {t_start:.1f} > close {tw_close[b]:.1f}",
                    )
                if arc_idx == len(route) - 2:
                    if t_arr > min(tw_close[b], horizon) + 1e-9:
                        rep.fail(
                            "G5_time_windows",
                            f"Vehicle {vid} trip {t_idx} returns to depot {b} at {t_arr:.1f} > horizon/close {min(tw_close[b], horizon):.1f}",
                        )
                    trip_end_time = t_arr
                    t_cur = t_arr
                else:
                    dwell = service_time if b in farms else (wash_time if b in wash_stations else 0.0)
                    t_cur = t_start + dwell

                # G2: Natural decay & GIS zone shedding uplift (full TFN vs early ablation)
                if defuzz_timing == "late":
                    rho_tfn = fuzzy_decay(rho_tfn, d, lambda_decay)
                    if enable_gis_risk_uplift and a in farms and (
                        zones[a] in high_density_zones or zones[b] in high_density_zones
                    ):
                        rho_tfn = fuzzy_gis_uplift(
                            rho_tfn, fuzzy_prof["g_tfn"][a], coeff=gis_uplift_coeff
                        )
                else:
                    assert early_prof is not None
                    rho_early *= math.exp(-lambda_decay * d)
                    if enable_gis_risk_uplift and a in farms and (
                        zones[a] in high_density_zones or zones[b] in high_density_zones
                    ):
                        p_gis = min(1.0, max(0.0, gis_uplift_coeff * float(early_prof["g"][a])))
                        rho_early = _mem_add_crisp(rho_early, p_gis)

                if b in farms:
                    farm_visits[b] += 1
                    if v_type not in allowed_types[b]:
                        rep.fail(
                            "G7_road_access",
                            f"Vehicle {vid} (type {v_type}) cannot access farm {b} (allowed {sorted(allowed_types[b])})",
                        )
                    onboard = (
                        onboard
                        - q_piglet.get(b, 0.0)
                        - q_adult.get(b, 0.0)
                        + q_backhaul.get(b, 0.0)
                    )
                    if onboard > q_cap_total + 1e-9:
                        rep.fail(
                            "G4_compartment_capacity",
                            f"Vehicle {vid} trip {t_idx} onboard {onboard} > total {q_cap_total} after farm {b}",
                        )
                    if block_dirty_to_clean_farm and dirty and b in low_farms:
                        rep.fail(
                            "G3_dirty_depot_protection",
                            f"Vehicle {vid} trip {t_idx} enters low-risk farm {b} dirty without wash",
                        )

                    if defuzz_timing == "late":
                        r_tfn = fuzzy_farm_exposure(
                            rho_tfn, fuzzy_prof["g_tfn"][b], fuzzy_prof["Sus_tfn"][b]
                        )
                        rho_tfn = fuzzy_farm_accumulate(rho_tfn, fuzzy_prof["S_tfn"][b])
                    else:
                        assert early_prof is not None
                        r_early = 100.0 * rho_early * float(early_prof["GS"][b])
                        rho_early = _mem_add_crisp(rho_early, float(early_prof["S"][b]))
                    if b in high_farms:
                        dirty = True

                elif b in wash_stations:
                    station_visits[b] += 1
                    total_washes += 1
                    r_washes += 1
                    if b not in active_stations:
                        rep.fail(
                            "G1_fixed_station_access",
                            f"Vehicle {vid} trip {t_idx} visits inactive exogenous station {b} (y_bar[{b}]=0)",
                        )
                    if defuzz_timing == "late":
                        r_tfn = TFN(0.0, 0.0, 0.0, unit_bounded=False)
                        rho_tfn = fuzzy_wash_attenuate(rho_tfn, fuzzy_prof["delta_tfn"][b])
                    else:
                        assert early_prof is not None
                        r_early = 0.0
                        rho_early = max(0.0, min(1.0, rho_early * float(early_prof["dH"][b])))
                    dirty = False

                elif b in depots:
                    if dirty:
                        rep.fail(
                            "G3_dirty_depot_protection",
                            f"Vehicle {vid} trip {t_idx} enters depot {b} dirty without wash: {route}",
                        )
                    if defuzz_timing == "late":
                        r_tfn = fuzzy_depot_exposure(rho_tfn)
                    else:
                        r_early = 100.0 * rho_early

                else:
                    if defuzz_timing == "late":
                        r_tfn = TFN(0.0, 0.0, 0.0, unit_bounded=False)
                    else:
                        r_early = 0.0

                if defuzz_timing == "late":
                    trip_omega_tfn = trip_omega_tfn.fuzzy_max(r_tfn)
                    omega_tfn_peak = omega_tfn_peak.fuzzy_max(r_tfn)
                else:
                    trip_omega_early = max(trip_omega_early, r_early)
                    omega_early_peak = max(omega_early_peak, r_early)

            if r_crossings > max_crossings:
                rep.fail(
                    "G6_gis_crossings",
                    f"Vehicle {vid} trip {t_idx} crossings {r_crossings} > {max_crossings}",
                )
            if max_washes_per_trip is not None and r_washes > max_washes_per_trip:
                rep.fail(
                    "G1_fixed_station_access",
                    f"Vehicle {vid} trip {t_idx} washes {r_washes} > {max_washes_per_trip}",
                )

            prev_trip_end = trip_end_time
            trip_omega_scalar = (
                defuzzify_tfn(trip_omega_tfn, method=defuzz_method, alpha=resolved_alpha)
                if defuzz_timing == "late"
                else trip_omega_early
            )
            rep.trip_summaries.append(
                {
                    "vehicle_id": vid,
                    "trip_index": t_idx,
                    "route": route,
                    "start_time": trip_start_time,
                    "end_time": trip_end_time,
                    "travel_cost": trip_travel_cost,
                    "washes": r_washes,
                    "crossings": r_crossings,
                    "peak_omega_tfn": trip_omega_tfn.as_tuple() if defuzz_timing == "late" else None,
                    "peak_omega_defuzz": trip_omega_scalar,
                }
            )

    for f in sorted(farms):
        cnt = farm_visits[f]
        if cnt != 1:
            rep.fail("G9_coverage_and_flow", f"Farm {f} visited {cnt} times (expected 1)")

    for w in sorted(wash_stations):
        cnt = station_visits[w]
        if cnt > ws_cap:
            rep.fail(
                "G1_fixed_station_access",
                f"Wash station {w} visited {cnt} times > {ws_cap} virtual copies",
            )

    # Final-step defuzzification ONLY after computing full solution peak Omega_tilde
    if defuzz_timing == "late":
        rep.omega_tfn = omega_tfn_peak.as_tuple()
        rep.omega_defuzz = defuzzify_tfn(
            omega_tfn_peak, method=defuzz_method, alpha=resolved_alpha
        )
        rep.epistemic_right_spread = omega_tfn_peak.R - omega_tfn_peak.M
        rep.epistemic_support_width = omega_tfn_peak.R - omega_tfn_peak.L
    else:
        rep.omega_tfn = (omega_early_peak, omega_early_peak, omega_early_peak)
        rep.omega_defuzz = omega_early_peak
        rep.epistemic_right_spread = 0.0
        rep.epistemic_support_width = 0.0

    if not math.isinf(eps) and rep.omega_defuzz > float(eps) + 1e-6:
        rep.fail(
            "G2_biosecurity_ceiling",
            f"Solution peak risk Omega_defuzz={rep.omega_defuzz:.4f} > eps={eps:.4f} "
            f"(Omega_tfn={tuple(round(x, 4) for x in rep.omega_tfn)})",
        )

    rep.travel_cost = total_travel_cost
    rep.wash_cost = wash_fee * total_washes
    rep.fleet_fixed_cost = total_fleet_fixed_cost
    rep.total_cost = rep.travel_cost + rep.wash_cost + rep.fleet_fixed_cost
    return rep


def compare_early_vs_late_defuzz(
    instance: dict[str, Any],
    solution: dict[str, Any],
    alpha: float = 0.80,
    defuzz_method: str = "right_alpha_cut",
) -> dict[str, Any]:
    """Audit difference between Late-Defuzzification and Early-Defuzzification (Lock #5)."""
    rep_late = validate_pure_vrp_solution(
        instance,
        solution,
        eps=float("inf"),
        alpha=alpha,
        defuzz_method=defuzz_method,
        defuzz_timing="late",
    )
    rep_early = validate_pure_vrp_solution(
        instance,
        solution,
        eps=float("inf"),
        alpha=alpha,
        defuzz_method="right_alpha_cut",
        defuzz_timing="early",
    )
    return {
        "alpha": alpha,
        "defuzz_method": defuzz_method,
        "feasible_ops": rep_late.feasible and rep_early.feasible,
        "total_cost": rep_late.total_cost,
        "omega_tfn": rep_late.omega_tfn,
        "omega_late": rep_late.omega_defuzz,
        "omega_early": rep_early.omega_defuzz,
        "delta_late_minus_early": rep_late.omega_defuzz - rep_early.omega_defuzz,
        "epistemic_right_spread": rep_late.epistemic_right_spread,
        "epistemic_support_width": rep_late.epistemic_support_width,
    }


# ---------------------------------------------------------------------------
# Bi-Objective Pareto Archive & 2D Hypervolume Utilities
# ---------------------------------------------------------------------------


def is_strictly_dominated(p1: tuple[float, float], p2: tuple[float, float], tol: float = 1e-9) -> bool:
    """Return True if p1 = (cost1, omega1) is strictly Pareto-dominated by p2 = (cost2, omega2)."""
    c1, o1 = p1
    c2, o2 = p2
    return (c2 <= c1 + tol and o2 <= o1 + tol) and (c2 < c1 - tol or o2 < o1 - tol)


def extract_pareto_front(points: list[tuple[float, float]], tol: float = 1e-9) -> list[tuple[float, float]]:
    """Return non-dominated points sorted by non-decreasing cost and decreasing omega."""
    unique: list[tuple[float, float]] = []
    for c, o in sorted(points, key=lambda x: (x[0], x[1])):
        if not unique or abs(c - unique[-1][0]) > tol or abs(o - unique[-1][1]) > tol:
            unique.append((float(c), float(o)))
    front: list[tuple[float, float]] = []
    best_o = float("inf")
    for c, o in unique:
        if o < best_o - tol:
            front.append((c, o))
            best_o = o
    return front


def compute_hypervolume_2d(
    front: list[tuple[float, float]], ref_point: tuple[float, float]
) -> float:
    """Exact 2D dominated Hypervolume relative to nadir reference point (ref_cost, ref_omega)."""
    ref_c, ref_o = float(ref_point[0]), float(ref_point[1])
    pts = [p for p in extract_pareto_front(front) if p[0] <= ref_c and p[1] <= ref_o]
    if not pts:
        return 0.0
    # pts are strictly increasing in cost and strictly decreasing in omega
    hv = 0.0
    prev_o = ref_o
    for c, o in pts:
        width = ref_c - c
        height = prev_o - o
        if width > 0.0 and height > 0.0:
            hv += width * height
        prev_o = o
    return hv


def evaluate_pareto_archive(
    instance: dict[str, Any],
    solutions: list[dict[str, Any]],
    alpha: float | None = None,
    defuzz_method: str = "right_alpha_cut",
    ref_point: tuple[float, float] | None = None,
) -> dict[str, Any]:
    """Validate an archive of candidate Pure VRP solutions and score its Bi-Objective Pareto front."""
    feasible_records: list[dict[str, Any]] = []
    rejected = 0
    for idx, sol in enumerate(solutions):
        rep = validate_pure_vrp_solution(
            instance,
            sol,
            eps=float("inf"),
            alpha=alpha,
            defuzz_method=defuzz_method,
            defuzz_timing="late",
        )
        if rep.feasible:
            feasible_records.append(
                {
                    "index": idx,
                    "cost": rep.total_cost,
                    "omega_defuzz": rep.omega_defuzz,
                    "omega_tfn": rep.omega_tfn,
                }
            )
        else:
            rejected += 1

    raw_pts = [(r["cost"], r["omega_defuzz"]) for r in feasible_records]
    front = extract_pareto_front(raw_pts)
    if ref_point is None:
        if front:
            max_c = max(p[0] for p in front) * 1.10 + 100.0
            max_o = max(100.0, max(p[1] for p in front) * 1.10)
            resolved_ref = (max_c, max_o)
        else:
            resolved_ref = (1.0, 100.0)
    else:
        resolved_ref = (float(ref_point[0]), float(ref_point[1]))

    hv = compute_hypervolume_2d(front, resolved_ref)
    return {
        "feasible_count": len(feasible_records),
        "rejected_count": rejected,
        "pareto_front": front,
        "pareto_count": len(front),
        "ref_point": resolved_ref,
        "hypervolume": hv,
        "min_cost": front[0][0] if front else None,
        "min_omega": front[-1][1] if front else None,
    }
