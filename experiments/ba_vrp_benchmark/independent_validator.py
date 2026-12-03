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
