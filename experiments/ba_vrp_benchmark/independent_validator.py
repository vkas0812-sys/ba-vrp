#!/usr/bin/env python3
"""Independent Feasibility Checker & Objective Recomputer (Layer 1 + Layer 2 of solution-validation-testing).
Built ONLY from written Chapter 4 specification and raw coordinates/parameters — imports NO solver code."""
from dataclasses import dataclass, field
import math

RAW_COORDS = {
    0: (50, 50), 1: (20, 30), 2: (80, 20), 3: (10, 80), 4: (90, 70), 5: (30, 10),
    6: (70, 90), 7: (15, 60), 8: (85, 40), 9: (40, 85), 10: (60, 15), 11: (25, 75),
    12: (75, 85), 13: (35, 45), 14: (65, 55), 15: (45, 65), 16: (55, 35),
    17: (25, 40), 18: (75, 60), 19: (30, 70), 20: (70, 30), 21: (20, 85), 22: (80, 80),
}
HIGH_FARMS = {3, 6, 9, 12}
FARMS = set(range(1, 13))
WASH_STATIONS = set(range(13, 23))
LAMBDA = 0.005
HORIZON = 800
CAPACITY = 40
MAX_VEHICLES = 10


@dataclass
class ValidationReport:
    feasible: bool = True
    routing_cost: int = 0
    total_cost: float = 0.0
    omega: float = 0.0
    om_L: float = 0.0
    om_M: float = 0.0
    om_R: float = 0.0
    violations: list[str] = field(default_factory=list)

    def fail(self, msg: str) -> None:
        self.feasible = False
        self.violations.append(msg)


def raw_dist(a: int, b: int) -> float:
    xa, ya = RAW_COORDS[a]
    xb, yb = RAW_COORDS[b]
    return math.hypot(xa - xb, ya - yb)


def validate_bavrp_solution(
    routes: list[list[int]],
    open_stations: set[int],
    eps: float,
    mode: str,
    c_fac: float = 0.0,
    static_R: list[list[float]] | None = None,
    S_vec: list[float] | None = None,
    GS_vec: list[float] | None = None,
    sc: float = 0.15,
    dH: float = 0.25,
    max_washes_per_route: int | None = None,
) -> ValidationReport:
    rep = ValidationReport()
    if len(routes) > MAX_VEHICLES:
        rep.fail(f"Used {len(routes)} vehicles > {MAX_VEHICLES}")
    if not open_stations <= WASH_STATIONS:
        rep.fail(f"Invalid open station IDs: {open_stations - WASH_STATIONS}")

    farm_counts = {f: 0 for f in FARMS}
    station_visits = {w: 0 for w in WASH_STATIONS}
    total_rc = 0
    peak_om = 0.0

    for r_idx, path in enumerate(routes):
        if len(path) < 3 or path[0] != 0 or path[-1] != 0:
            rep.fail(f"Route {r_idx} invalid endpoints: {path}")
            continue
        load = 0
        tm = 0
        rho = sc
        dirty = False
        r_washes = 0
        for a, b in zip(path[:-1], path[1:]):
            if a == b:
                rep.fail(f"Route {r_idx} self-loop {a}->{b}")
            d = raw_dist(a, b)
            d_int = int(d)
            total_rc += d_int + (30 if b in WASH_STATIONS else 0)
            t_arc = d_int + (20 if a in WASH_STATIONS else 0) + (10 if b in FARMS else 0)
            tm += t_arc

            if b in FARMS:
                farm_counts[b] += 1
                if b % 2 == 1:
                    load += 15
                if mode == "static":
                    r_val = float(static_R[a][b])
                else:
                    rho *= math.exp(-LAMBDA * d)
                    r_val = 100.0 * rho * GS_vec[b]
                    rho = S_vec[b] + (1.0 - S_vec[b]) * rho
                    if b in HIGH_FARMS:
                        dirty = True
            elif b in WASH_STATIONS:
                station_visits[b] += 1
                r_washes += 1
                if b not in open_stations:
                    rep.fail(f"Route {r_idx} visits closed station {b}")
                if mode == "static":
                    r_val = float(static_R[a][b])
                else:
                    rho *= math.exp(-LAMBDA * d) * dH
                    r_val = 0.0
                    dirty = False
            elif b == 0:
                if mode == "static":
                    r_val = float(static_R[a][0])
                else:
                    if dirty:
                        rep.fail(f"Route {r_idx} enters depot dirty without wash: {path}")
                    rho *= math.exp(-LAMBDA * d)
                    r_val = 100.0 * rho
            else:
                rep.fail(f"Route {r_idx} unknown node {b}")
                r_val = 0.0

            peak_om = max(peak_om, r_val)
            if r_val > eps + 1e-6:
                rep.fail(f"Route {r_idx} arc ({a}->{b}) risk {r_val:.4f} > eps {eps}")

        if load > CAPACITY:
            rep.fail(f"Route {r_idx} piglet load {load} > {CAPACITY}")
        if tm > HORIZON:
            rep.fail(f"Route {r_idx} duration {tm} > {HORIZON}")
        if max_washes_per_route is not None and r_washes > max_washes_per_route:
            rep.fail(f"Route {r_idx} washes {r_washes} > {max_washes_per_route}")

    for f, cnt in farm_counts.items():
        if cnt != 1:
            rep.fail(f"Farm {f} visited {cnt} times (expected 1)")
    for w, cnt in station_visits.items():
        if cnt > 2:
            rep.fail(f"Wash station {w} visited {cnt} times > 2 virtual copies")

    rep.routing_cost = total_rc
    rep.total_cost = total_rc + c_fac * len(open_stations)
    rep.omega = peak_om
    return rep


def validate_general_bavrp_solution(
    instance: dict,
    routes: list[list[int]],
    open_stations: set[int],
    eps: float,
    mode: str,
    c_fac: float = 0.0,
    scenario: str | None = None,
    static_R: list[list[float]] | None = None,
    S_vec: list[float] | None = None,
    GS_vec: list[float] | None = None,
    sc: float | None = None,
    dH: float | None = None,
    max_washes_per_route: int | None = None,
    vehicle_capacities: list[int] | None = None,
) -> ValidationReport:
    """Independent Feasibility Checker & Objective Recomputer for general BA-VRP instances.

    Reads ONLY raw instance coordinates, demands, risk class parameters, and problem limits.
    Imports NO solver code. Supports arbitrary n_farms, n_ws, station copy caps, and
    homogeneous or heterogeneous fleet capacities.
    """
    rep = ValidationReport()
    n_farms = int(instance["n_farms"])
    n_ws = int(instance["n_ws"])
    hor = int(instance["hor"])
    cap = int(instance["cap"])
    nveh = int(instance["nveh"])
    ws_cap = int(instance.get("ws_cap", 2))
    lam = float(instance.get("lambda_decay", 0.005))
    wash_cost = int(instance.get("wash_cost", 30))
    wash_time = int(instance.get("wash_time", 20))
    service_time = int(instance.get("service_time", 10))

    raw_coords = {int(k): tuple(v) for k, v in instance["coords"].items()}
    demands = [int(x) for x in instance["demands"]]
    high_farms = set(int(x) for x in instance["high_farms"])
    farms = set(range(1, n_farms + 1))
    wash_stations = set(range(n_farms + 1, n_farms + n_ws + 1))

    if mode == "memory":
        if scenario is not None and (S_vec is None or GS_vec is None or sc is None or dH is None):
            sc_data = instance["scenarios"][scenario]
            S_vec = sc_data["S"] if S_vec is None else S_vec
            GS_vec = sc_data["GS"] if GS_vec is None else GS_vec
            sc = float(sc_data["sc"]) if sc is None else sc
            dH = float(sc_data["dH"]) if dH is None else dH
        assert S_vec is not None and GS_vec is not None and sc is not None and dH is not None
    elif mode == "static":
        if static_R is None:
            static_R = instance["static_R"]
        assert static_R is not None
    else:
        rep.fail(f"Unknown validation mode {mode!r}")
        return rep

    max_v = len(vehicle_capacities) if vehicle_capacities is not None else nveh
    if len(routes) > max_v:
        rep.fail(f"Used {len(routes)} vehicles > {max_v}")
    if not open_stations <= wash_stations:
        rep.fail(f"Invalid open station IDs: {open_stations - wash_stations}")

    farm_counts = {f: 0 for f in farms}
    station_visits = {w: 0 for w in wash_stations}
    total_rc = 0
    peak_om = 0.0
    route_loads: list[int] = []

    for r_idx, path in enumerate(routes):
        if len(path) < 3 or path[0] != 0 or path[-1] != 0:
            rep.fail(f"Route {r_idx} invalid endpoints: {path}")
            continue
        load = 0
        tm = 0
        rho = float(sc) if sc is not None else 0.15
        dirty = False
        r_washes = 0
        for a, b in zip(path[:-1], path[1:]):
            if a == b:
                rep.fail(f"Route {r_idx} self-loop {a}->{b}")
            xa, ya = raw_coords[a]
            xb, yb = raw_coords[b]
            d = math.hypot(xa - xb, ya - yb)
            d_int = int(d)
            total_rc += d_int + (wash_cost if b in wash_stations else 0)
            t_arc = d_int + (wash_time if a in wash_stations else 0) + (service_time if b in farms else 0)
            tm += t_arc

            if b in farms:
                farm_counts[b] += 1
                load += demands[b]
                if mode == "static":
                    r_val = float(static_R[a][b])
                else:
                    rho *= math.exp(-lam * d)
                    r_val = 100.0 * rho * float(GS_vec[b])
                    rho = float(S_vec[b]) + (1.0 - float(S_vec[b])) * rho
                    if b in high_farms:
                        dirty = True
            elif b in wash_stations:
                station_visits[b] += 1
                r_washes += 1
                if b not in open_stations:
                    rep.fail(f"Route {r_idx} visits closed station {b}")
                if mode == "static":
                    r_val = float(static_R[a][b])
                else:
                    rho *= math.exp(-lam * d) * float(dH)
                    r_val = 0.0
                    dirty = False
            elif b == 0:
                if mode == "static":
                    r_val = float(static_R[a][0])
                else:
                    if dirty:
                        rep.fail(f"Route {r_idx} enters depot dirty without wash: {path}")
                    rho *= math.exp(-lam * d)
                    r_val = 100.0 * rho
            else:
                rep.fail(f"Route {r_idx} unknown node {b}")
                r_val = 0.0

            peak_om = max(peak_om, r_val)
            if r_val > eps + 1e-6:
                rep.fail(f"Route {r_idx} arc ({a}->{b}) risk {r_val:.4f} > eps {eps}")

        route_loads.append(load)
        if vehicle_capacities is None and load > cap:
            rep.fail(f"Route {r_idx} load {load} > {cap}")
        if tm > hor:
            rep.fail(f"Route {r_idx} duration {tm} > {hor}")
        if max_washes_per_route is not None and r_washes > max_washes_per_route:
            rep.fail(f"Route {r_idx} washes {r_washes} > {max_washes_per_route}")

    if vehicle_capacities is not None:
        caps_sorted = sorted(int(c) for c in vehicle_capacities)
        loads_sorted = sorted(route_loads)
        # Pad with 0s for unused vehicles and match sorted loads <= sorted capacities
        padded = [0] * (len(caps_sorted) - len(loads_sorted)) + loads_sorted
        if len(loads_sorted) <= len(caps_sorted):
            for idx, (ld, cp) in enumerate(zip(padded, caps_sorted)):
                if ld > cp:
                    rep.fail(f"Heterogeneous fleet load mismatch at slot {idx}: load {ld} > cap {cp}")

    for f, cnt in farm_counts.items():
        if cnt != 1:
            rep.fail(f"Farm {f} visited {cnt} times (expected 1)")
    for w, cnt in station_visits.items():
        if cnt > ws_cap:
            rep.fail(f"Wash station {w} visited {cnt} times > {ws_cap} virtual copies")

    rep.routing_cost = total_rc
    rep.total_cost = total_rc + c_fac * len(open_stations)
    rep.omega = peak_om
    return rep


def _eval_fuzzy_eff_omega(
    om_L: float,
    om_M: float,
    om_R: float,
    fuzzy_mode: int,
    alpha: float = 0.80,
    dL: float = 0.0,
    dR: float = 0.0,
    beta: float = 0.90,
) -> float:
    if fuzzy_mode < 0:
        return om_M
    if fuzzy_mode == 0:
        return alpha * om_M + (1.0 - alpha) * om_R
    if fuzzy_mode == 1:
        return max(om_L + dL, om_M, om_R - dR)
    if beta >= 0.5:
        return (2.0 - 2.0 * beta) * om_M + (2.0 * beta - 1.0) * om_R
    return (1.0 - 2.0 * beta) * om_L + 2.0 * beta * om_M


def validate_full_ch4_solution(
    instance: dict,
    truck_schedules: list[dict],
    open_stations: set[int],
    eps: float,
    fuzzy_mode: int = -1,
    alpha: float = 0.80,
    dL: float = 0.0,
    dR: float = 0.0,
    beta: float = 0.90,
    c_max_cross: int | None = None,
    max_washes_per_route: int = 2,
    tfn_params: dict | None = None,
    crisp_params: dict | None = None,
) -> ValidationReport:
    """Independent Feasibility Checker & Objective Recomputer for full Chapter 4 (G1)-(G9) BA-VRP.

    Checks all 9 operational constraint groups directly from raw instance specs:
      G1: Fixed active C&D stations, ws_cap, w_max
      G2: Peak arc biosecurity risk ceiling (pre-defuzz crisp OR in-solver TFN fuzzy_mode in {0,1,2})
      G3: Mandatory C&D wash & dirty-depot prohibition
      G4: 3-compartment (piglet, adult, backhaul) & total payload capacity
      G5: Farm time windows [a_i, b_i], service/wash stop durations, horizon H
      G6: Biosecurity zone-crossing limit C_max_cross
      G7: Rural road-access compatibility (V_small)
      G8: Multi-depot home matching, heterogeneous fleet |K|, multi-trip |T|, reload buffer, gated F_out
      G9: Exact single farm coverage (= 1) & flow conservation
    """
    rep = ValidationReport()
    depots = set(int(x) for x in instance["depots"])
    farms = set(int(x) for x in instance["farms"])
    wash_stations = set(int(x) for x in instance["wash_stations"])
    raw_coords = {int(k): tuple(v) for k, v in instance["coords"].items()}
    hor = int(instance["hor"])
    ws_cap = int(instance["ws_cap"])
    lam = float(instance.get("lambda_decay", 0.005))
    wash_cost = int(instance.get("wash_cost", 30))
    wash_time = int(instance.get("wash_time", 20))
    service_time = int(instance.get("service_time", 10))
    t_reload = int(instance.get("reload_time", 30))
    cross_limit = int(instance.get("c_max_cross", 99) if c_max_cross is None else c_max_cross)

    qp = [int(x) for x in instance["q_piglet"]]
    qa = [int(x) for x in instance["q_adult"]]
    qb = [int(x) for x in instance["q_backhaul"]]
    tw_a = [int(x) for x in instance["tw_a"]]
    tw_b = [int(x) for x in instance["tw_b"]]
    zones = [int(x) for x in instance["zones"]]
    small_only = set(int(x) for x in instance["small_only_farms"])
    high_farms = set(int(x) for x in instance["high_farms"])
    fleet = instance["fleet"]

    if not open_stations <= wash_stations:
        rep.fail(f"Invalid open station IDs: {open_stations - wash_stations}")

    if fuzzy_mode < 0:
        cp = crisp_params if crisp_params is not None else instance["crisp_params"]
        S_M = [float(x) for x in cp["S"]]
        GS_M = [float(x) for x in cp["GS"]]
        S_L, S_R = S_M, S_M
        GS_L, GS_R = GS_M, GS_M
        sc = float(cp["sc"])
        dH_L = dH_M = dH_R = float(cp["dH"])
    else:
        tp = tfn_params if tfn_params is not None else instance["tfn_params"]
        S_L = [float(x) for x in tp["S_L"]]
        S_M = [float(x) for x in tp["S_M"]]
        S_R = [float(x) for x in tp["S_R"]]
        GS_L = [float(x) for x in tp["GS_L"]]
        GS_M = [float(x) for x in tp["GS_M"]]
        GS_R = [float(x) for x in tp["GS_R"]]
        sc = float(tp["sc"])
        dH_L = float(tp["dH_L"])
        dH_M = float(tp["dH_M"])
        dH_R = float(tp["dH_R"])

    farm_counts = {f: 0 for f in farms}
    station_visits = {w: 0 for w in wash_stations}
    seen_trucks: set[int] = set()
    total_rc = 0
    total_fixed = 0
    om_L = 0.0
    om_M = 0.0
    om_R = 0.0

    fleet_by_id = {int(sp.get("truck_id", idx)): sp for idx, sp in enumerate(fleet)}
    for sched in truck_schedules:
        tid = int(sched["truck_id"])
        trips = sched.get("trips", [])
        if tid not in fleet_by_id:
            rep.fail(f"Invalid truck_id {tid}")
            continue
        if tid in seen_trucks:
            rep.fail(f"Duplicate schedule for truck {tid}")
            continue
        seen_trucks.add(tid)
        if not trips:
            continue

        spec = fleet_by_id[tid]
        home_depot = int(spec["home_depot"])
        if home_depot not in depots:
            rep.fail(f"Truck {tid} invalid home depot {home_depot}")
        max_trips = int(spec.get("max_trips", 5))
        if len(trips) > max_trips:
            rep.fail(f"Truck {tid} runs {len(trips)} trips > max {max_trips}")

        q_p_cap = int(spec["q_piglet"])
        q_a_cap = int(spec["q_adult"])
        q_b_cap = int(spec["q_backhaul"])
        q_tot_cap = int(spec["q_total"])
        allowed_small = bool(spec["allowed_small"])
        f_out = int(spec.get("fixed_fee", 0))

        t_avail = 0
        for trip_idx, path in enumerate(trips):
            if len(path) < 3 or path[0] != home_depot or path[-1] != home_depot:
                rep.fail(f"Truck {tid} trip {trip_idx} invalid endpoints (expected depot {home_depot}): {path}")
                continue
            total_fixed += f_out

            load_p = load_a = load_b = 0
            tm = t_avail
            rho_L = rho_M = rho_R = sc
            dirty = False
            r_washes = 0
            r_cross = 0

            for step_idx, (a, b) in enumerate(zip(path[:-1], path[1:])):
                if a == b:
                    rep.fail(f"Truck {tid} trip {trip_idx} self-loop {a}->{b}")
                if a not in raw_coords or b not in raw_coords:
                    rep.fail(f"Truck {tid} trip {trip_idx} unknown node in arc {a}->{b}")
                    continue
                xa, ya = raw_coords[a]
                xb, yb = raw_coords[b]
                d = math.hypot(xa - xb, ya - yb)
                d_int = int(d)
                total_rc += d_int + (wash_cost if b in wash_stations else 0)

                tau_a = service_time if a in farms else (wash_time if a in wash_stations else 0)
                arr = tm + tau_a + d_int
                if b in farms:
                    tm = max(arr, tw_a[b])
                    if tm > tw_b[b]:
                        rep.fail(f"Truck {tid} trip {trip_idx} farm {b} service {tm} > tw_b {tw_b[b]}")
                elif b in wash_stations:
                    tm = max(arr, tw_a[b])
                    if tm > tw_b[b]:
                        rep.fail(f"Truck {tid} trip {trip_idx} wash {b} service {tm} > tw_b {tw_b[b]}")
                elif b == home_depot:
                    tm = arr
                    if tm > hor:
                        rep.fail(f"Truck {tid} trip {trip_idx} return {tm} > horizon {hor}")
                else:
                    rep.fail(f"Truck {tid} trip {trip_idx} enters non-home node {b}")

                if zones[a] > 0 and zones[b] > 0 and zones[a] != zones[b]:
                    r_cross += 1

                dec = math.exp(-lam * d)
                if b in farms:
                    farm_counts[b] += 1
                    if b in small_only and not allowed_small:
                        rep.fail(f"Truck {tid} (type {spec['vtype']}) forbidden at small-only farm {b}")
                    load_p += qp[b]
                    load_a += qa[b]
                    load_b += qb[b]

                    rr_L, rr_M, rr_R = rho_L * dec, rho_M * dec, rho_R * dec
                    rL = 100.0 * rr_L * GS_L[b]
                    rM = 100.0 * rr_M * GS_M[b]
                    rR = 100.0 * rr_R * GS_R[b]
                    rho_L = S_L[b] + (1.0 - S_L[b]) * rr_L
                    rho_M = S_M[b] + (1.0 - S_M[b]) * rr_M
                    rho_R = S_R[b] + (1.0 - S_R[b]) * rr_R
                    if b in high_farms:
                        dirty = True
                elif b in wash_stations:
                    station_visits[b] += 1
                    r_washes += 1
                    if b not in open_stations:
                        rep.fail(f"Truck {tid} trip {trip_idx} visits closed station {b}")
                    rho_L *= dec * dH_L
                    rho_M *= dec * dH_M
                    rho_R *= dec * dH_R
                    rL = rM = rR = 0.0
                    dirty = False
                elif b == home_depot:
                    if dirty:
                        rep.fail(f"Truck {tid} trip {trip_idx} enters depot {home_depot} dirty without wash: {path}")
                    rho_L *= dec
                    rho_M *= dec
                    rho_R *= dec
                    rL = 100.0 * rho_L
                    rM = 100.0 * rho_M
                    rR = 100.0 * rho_R
                else:
                    rL = rM = rR = 0.0

                om_L = max(om_L, rL)
                om_M = max(om_M, rM)
                om_R = max(om_R, rR)
                if step_idx == 0 and tm > hor:
                    rep.fail(f"Truck {tid} trip {trip_idx} exceeds horizon {hor}")

            if load_p > q_p_cap:
                rep.fail(f"Truck {tid} trip {trip_idx} piglet load {load_p} > {q_p_cap}")
            if load_a > q_a_cap:
                rep.fail(f"Truck {tid} trip {trip_idx} adult load {load_a} > {q_a_cap}")
            if load_b > q_b_cap:
                rep.fail(f"Truck {tid} trip {trip_idx} backhaul load {load_b} > {q_b_cap}")
            if load_p + load_a + load_b > q_tot_cap:
                rep.fail(f"Truck {tid} trip {trip_idx} total load {load_p + load_a + load_b} > {q_tot_cap}")
            if r_washes > max_washes_per_route:
                rep.fail(f"Truck {tid} trip {trip_idx} washes {r_washes} > {max_washes_per_route}")
            if r_cross > cross_limit:
                rep.fail(f"Truck {tid} trip {trip_idx} zone crossings {r_cross} > {cross_limit}")

            t_avail = tm + t_reload

    for f, cnt in farm_counts.items():
        if cnt != 1:
            rep.fail(f"Farm {f} visited {cnt} times (expected 1)")
    for w, cnt in station_visits.items():
        if cnt > ws_cap:
            rep.fail(f"Wash station {w} visited {cnt} times > {ws_cap}")

    eff_om = _eval_fuzzy_eff_omega(om_L, om_M, om_R, fuzzy_mode, alpha=alpha, dL=dL, dR=dR, beta=beta)
    if eff_om > eps + 1e-6:
        rep.fail(f"Effective peak biosecurity risk {eff_om:.4f} > eps {eps}")

    rep.routing_cost = total_rc
    rep.total_cost = float(total_rc + total_fixed)
    rep.omega = eff_om
    rep.om_L = om_L
    rep.om_M = om_M
    rep.om_R = om_R
    return rep


