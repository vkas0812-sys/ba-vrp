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

