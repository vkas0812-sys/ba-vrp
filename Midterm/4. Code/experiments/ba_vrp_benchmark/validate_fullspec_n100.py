#!/usr/bin/env python3
"""Zero-Solver-Dependency 9-Constraint Independent Validator & Fault-Injection Suite (G1-G9).

Independently audits any Full-Spec Fixed-Station BA-VRP solution (routes + truck classes +
multi-trip physical truck assignments) directly from raw coordinates, compartment demands,
SINTEF time windows, biosecurity zones, road-access limits, and continuous contamination memory.

Checks ALL 9 Chapter 4.4 constraint groups plus Fixed-Station scope (c_fac = 0):
  - G1: Only active fixed stations (y_bar_w = 1) visited; total visits <= ws_cap; <= max_washes/route
  - G2: Continuous contamination memory rho & peak arc risk omega <= eps
  - G3: Hard dirty-depot blocking (high-risk farm sets z=1; unwashed return to depot 0 forbidden)
  - G4: Multi-compartment capacities (load_piglet <= Q_p, load_adult <= Q_a, total <= Q_tot)
  - G5: Exact SINTEF service time windows [a_i, b_i], wash_time=20, service_time, and return <= H
  - G6: Biosecurity zone-crossing limit per route (crossings <= C_max_cross)
  - G7: Farm road-access compatibility (V_small farms only served by can_access_small truck class)
  - G8: Physical fleet size caps |K_t|, max_trips/truck <= 5, and inter-trip reload >= 30 min
  - G9: Exact single-visit coverage for every farm 1..n and valid depot endpoints (0 -> ... -> 0)
"""
from __future__ import annotations

from dataclasses import dataclass, field
import json
import math
from pathlib import Path


@dataclass
class FullSpecValidationReport:
    valid: bool = True
    errors: list[str] = field(default_factory=list)
    total_cost: int = 0
    omega: float = 0.0
    n_routes: int = 0
    n_physical_trucks: int = 0
    n_washes: int = 0
    n_multi_trip_trucks: int = 0
    tfn_spread: tuple[float, float, float] | None = None

    def fail(self, msg: str) -> None:
        self.valid = False
        self.errors.append(msg)


def _right_alpha_cut(tfn: list[float], alpha: float) -> float:
    return float(tfn[2]) - alpha * (float(tfn[2]) - float(tfn[1]))


def evaluate_routes_tfn_spread(instance: dict, routes: list[list[int]]) -> tuple[float, float, float]:
    """R4.3 Ex-post 3-point TFN spread [Omega_L, Omega_M, Omega_R] over verified routes."""
    tfn = instance["tfn_table_4_4"]
    coords = {int(k): tuple(v) for k, v in instance["coords"].items()}
    high_set = set(instance["high_farms"])
    med_set = set(instance["med_farms"])
    active_ws = set(instance["active_wash_stations"])
    lam = float(instance["lambda_decay"])
    sc = float(tfn["sc"])

    peaks = []
    for pt_idx in (0, 1, 2):  # 0=L, 1=M, 2=R
        dH = float(tfn["dH"][pt_idx])
        peak = 0.0
        for path in routes:
            rho = sc
            for a, b in zip(path[:-1], path[1:]):
                d = math.hypot(coords[a][0] - coords[b][0], coords[a][1] - coords[b][1])
                rho *= math.exp(-lam * d)
                if 1 <= b <= int(instance["n_farms"]):
                    cat = "high" if b in high_set else ("med" if b in med_set else "low")
                    s_b = float(tfn["s"][cat][pt_idx])
                    g_b = float(tfn["g"][cat][pt_idx])
                    sus_b = float(tfn["sus"][cat][pt_idx])
                    peak = max(peak, 100.0 * rho * g_b * sus_b)
                    rho = s_b + (1.0 - s_b) * rho
                elif b in active_ws:
                    rho *= dH
                elif b == 0:
                    peak = max(peak, 100.0 * rho)
        peaks.append(round(peak, 4))
    return (peaks[0], peaks[1], peaks[2])


def validate_fullspec_solution(
    instance: dict,
    trips: list[dict],
    eps: float,
    scenario: str = "laya",
) -> FullSpecValidationReport:
    """Validate a list of trip dicts: {path, class_id, truck_id, dep_time}."""
    rep = FullSpecValidationReport()

    if float(instance.get("c_fac", 0.0)) != 0.0:
        rep.fail(f"Fixed-Station scope violation: c_fac={instance.get('c_fac')} != 0")

    n_farms = int(instance["n_farms"])
    n_ws = int(instance["n_ws"])
    hor = int(instance["hor"])
    ws_cap = int(instance["ws_cap"])
    max_washes = int(instance["max_washes_per_route"])
    lam = float(instance["lambda_decay"])
    wash_cost = int(instance["wash_cost"])
    wash_time = int(instance["wash_time"])
    c_max_cross = int(instance["c_max_cross"])
    t_reload = int(instance["t_reload"])

    active_ws = set(int(w) for w in instance["active_wash_stations"])
    all_ws = set(range(n_farms + 1, n_farms + 1 + n_ws))
    high_set = set(int(f) for f in instance["high_farms"])
    v_small = set(int(f) for f in instance["v_small"])
    coords = {int(k): tuple(v) for k, v in instance["coords"].items()}
    demands = instance["demands"]
    q_piglet = instance["q_piglet"]
    q_adult = instance["q_adult"]
    tw_ready = instance["tw_ready"]
    tw_due = instance["tw_due"]
    service_time = instance["service_time"]
    zones = instance["zones"]

    sc_data = instance["scenarios"][scenario]
    S_vec = sc_data["S"]
    GS_vec = sc_data["GS"]
    sc = float(sc_data["sc"])
    dH = float(sc_data["dH"])

    class_map = {int(tc["class_id"]): tc for tc in instance["truck_classes"]}

    farm_counts = {f: 0 for f in range(1, n_farms + 1)}
    station_visits = {w: 0 for w in all_ws}
    truck_schedules: dict[tuple[int, int], list[tuple[int, int, int]]] = {}

    total_cost = 0
    peak_om = 0.0
    total_washes = 0

    for t_idx, trip in enumerate(trips):
        path = [int(x) for x in trip["path"]]
        cid = int(trip["class_id"])
        tid = int(trip["truck_id"])
        dep_time = int(trip["dep_time"])

        if cid not in class_map:
            rep.fail(f"G7: Trip {t_idx} unknown truck class_id={cid}")
            continue
        tc = class_map[cid]
        if tid < 0 or tid >= int(tc["count"]):
            rep.fail(f"G8: Trip {t_idx} truck_id={tid} out of class {cid} fleet cap {tc['count']}")
        if dep_time < 0:
            rep.fail(f"G5/G8: Trip {t_idx} negative dep_time={dep_time}")

        if len(path) < 3 or path[0] != 0 or path[-1] != 0:
            rep.fail(f"G9: Trip {t_idx} invalid depot endpoints: {path}")
            continue

        load_tot = 0
        load_p = 0
        load_a = 0
        tm = dep_time
        rho = sc
        dirty = False
        r_washes = 0
        last_farm_zone = -1
        zone_crossings = 0
        route_cost = int(tc.get("fixed_cost", 0))

        for a, b in zip(path[:-1], path[1:]):
            if a == b:
                rep.fail(f"G9: Trip {t_idx} self-loop {a}->{b}")
                continue
            d = math.hypot(coords[a][0] - coords[b][0], coords[a][1] - coords[b][1])
            d_int = int(d)
            route_cost += d_int + (wash_cost if b in all_ws else 0)
            arr = tm + d_int

            if 1 <= b <= n_farms:
                # G9: farm coverage
                farm_counts[b] += 1
                # G7: road-access compatibility
                if b in v_small and not bool(tc["can_access_small"]):
                    rep.fail(f"G7: Trip {t_idx} class {tc['name']} forbidden from V_small farm {b}")
                # G4: multi-compartment + total payload
                load_tot += int(demands[b])
                load_p += int(q_piglet[b])
                load_a += int(q_adult[b])
                # G5: exact time window [a_b, b_b] + service_time
                if arr > int(tw_due[b]):
                    rep.fail(f"G5: Trip {t_idx} arrives at farm {b} at {arr} > due {tw_due[b]}")
                tm = max(arr, int(tw_ready[b])) + int(service_time[b])
                # G6: biosecurity zone-crossing
                zb = int(zones[b])
                if last_farm_zone >= 0 and zb != last_farm_zone:
                    zone_crossings += 1
                last_farm_zone = zb
                # G2 & G3: continuous contamination memory
                rho *= math.exp(-lam * d)
                r_val = 100.0 * rho * float(GS_vec[b])
                rho = float(S_vec[b]) + (1.0 - float(S_vec[b])) * rho
                if b in high_set:
                    dirty = True
            elif b in all_ws:
                # G1: only active stations (y_bar_w = 1)
                if b not in active_ws:
                    rep.fail(f"G1: Trip {t_idx} visits INACTIVE wash station {b} (y_bar=0)")
                station_visits[b] += 1
                r_washes += 1
                total_washes += 1
                tm = arr + wash_time
                rho *= math.exp(-lam * d) * dH
                r_val = 0.0
                dirty = False
            elif b == 0:
                # G3: dirty-depot barrier
                if dirty:
                    rep.fail(f"G3: Trip {t_idx} returns to depot dirty without C&D wash: {path}")
                tm = arr
                if tm > hor:
                    rep.fail(f"G5: Trip {t_idx} returns to depot at {tm} > horizon {hor}")
                rho *= math.exp(-lam * d)
                r_val = 100.0 * rho
            else:
                rep.fail(f"G9: Trip {t_idx} unknown node {b}")
                r_val = 0.0

            peak_om = max(peak_om, r_val)
            if r_val > eps + 1e-6:
                rep.fail(f"G2: Trip {t_idx} arc ({a}->{b}) risk {r_val:.4f} > eps {eps}")

        if load_tot > int(tc["cap_total"]):
            rep.fail(f"G4: Trip {t_idx} total load {load_tot} > {tc['cap_total']}")
        if load_p > int(tc["cap_piglet"]):
            rep.fail(f"G4: Trip {t_idx} piglet load {load_p} > {tc['cap_piglet']}")
        if load_a > int(tc["cap_adult"]):
            rep.fail(f"G4: Trip {t_idx} adult load {load_a} > {tc['cap_adult']}")
        if r_washes > max_washes:
            rep.fail(f"G1: Trip {t_idx} washes {r_washes} > max_washes {max_washes}")
        if zone_crossings > c_max_cross:
            rep.fail(f"G6: Trip {t_idx} zone crossings {zone_crossings} > C_max_cross {c_max_cross}")

        total_cost += route_cost
        truck_schedules.setdefault((cid, tid), []).append((dep_time, tm, t_idx))

    # G1: daily station slot caps
    for w, cnt in station_visits.items():
        if cnt > ws_cap:
            rep.fail(f"G1: Wash station {w} total visits {cnt} > ws_cap {ws_cap}")

    # G8: multi-trip max_trips & inter-trip reload buffer (>= 30 min)
    n_multi = 0
    for (cid, tid), intervals in truck_schedules.items():
        tc = class_map[cid]
        if len(intervals) > int(tc["max_trips"]):
            rep.fail(f"G8: Truck ({cid},{tid}) assigned {len(intervals)} trips > max {tc['max_trips']}")
        if len(intervals) > 1:
            n_multi += 1
        intervals.sort(key=lambda x: (x[0], x[1]))
        for (d1, r1, i1), (d2, r2, i2) in zip(intervals[:-1], intervals[1:]):
            if d2 < r1 + t_reload:
                rep.fail(
                    f"G8: Truck ({cid},{tid}) reload buffer violated between trip {i1} "
                    f"(ret={r1}) and trip {i2} (dep={d2} < {r1 + t_reload})"
                )

    # G9: exact farm coverage
    for f, cnt in farm_counts.items():
        if cnt != 1:
            rep.fail(f"G9: Farm {f} visited {cnt} times (expected exactly 1)")

    rep.total_cost = total_cost
    rep.omega = peak_om
    rep.n_routes = len(trips)
    rep.n_physical_trucks = len(truck_schedules)
    rep.n_washes = total_washes
    rep.n_multi_trip_trucks = n_multi
    if rep.valid:
        rep.tfn_spread = evaluate_routes_tfn_spread(instance, [[int(x) for x in t["path"]] for t in trips])
    return rep


def run_10_fault_injection_tests() -> None:
    """Self-test: 10 fault-injection checks (G1-G9 + Fixed-Station scope guard)."""
    suite_dir = Path(__file__).resolve().parent / "data" / "solomon_n100_fullspec_suite"
    inst = json.loads((suite_dir / "sol_c1_n100_fullspec.json").read_text(encoding="utf-8"))

    # Build a guaranteed-valid baseline 100-trip witness (1 farm/trip, Small_2t for V_small,
    # Medium_4t for others, multi-trip packed cleanly to fit fleet caps)
    coords = {int(k): tuple(v) for k, v in inst["coords"].items()}
    active_ws = inst["active_wash_stations"]
    inactive_ws = inst["inactive_wash_stations"]
    high_set = set(inst["high_farms"])
    v_small = set(inst["v_small"])
    tw_ready = inst["tw_ready"]
    tw_due = inst["tw_due"]
    serv = inst["service_time"]
    t_reload = int(inst["t_reload"])

    def d_int(a: int, b: int) -> int:
        return int(math.hypot(coords[a][0] - coords[b][0], coords[a][1] - coords[b][1]))

    # Construct valid single-farm trips and assign to physical trucks across eligible classes
    raw_trips = []
    ws_load = {w: 0 for w in active_ws}
    for f in range(1, 101):
        eligible = [0] if f in v_small else [1, 2, 0]
        if f in high_set:
            w = min(
                (w for w in active_ws if ws_load[w] < int(inst["ws_cap"])),
                key=lambda w: d_int(f, w) + d_int(w, 0),
            )
            ws_load[w] += 1
            path = [0, f, w, 0]
            dep = max(0, tw_ready[f] - d_int(0, f))
            ret = max(dep + d_int(0, f), tw_ready[f]) + serv[f] + d_int(f, w) + int(inst["wash_time"]) + d_int(w, 0)
        else:
            path = [0, f, 0]
            dep = max(0, tw_ready[f] - d_int(0, f))
            ret = max(dep + d_int(0, f), tw_ready[f]) + serv[f] + d_int(f, 0)
        raw_trips.append({"path": path, "eligible": eligible, "dep_time": dep, "ret_time": ret})

    # Greedy earliest-finish packing onto physical trucks across eligible classes
    class_caps = {int(tc["class_id"]): int(tc["count"]) for tc in inst["truck_classes"]}
    class_trucks: dict[int, list[list[tuple[int, int]]]] = {0: [], 1: [], 2: []}
    base_trips = []
    for rt in sorted(raw_trips, key=lambda x: (x["dep_time"], x["ret_time"])):
        placed = False
        for cid in rt["eligible"]:
            for tid, slots in enumerate(class_trucks[cid]):
                if len(slots) < 5 and slots[-1][1] + t_reload <= rt["dep_time"]:
                    slots.append((rt["dep_time"], rt["ret_time"]))
                    base_trips.append({"path": rt["path"], "class_id": cid, "truck_id": tid, "dep_time": rt["dep_time"]})
                    placed = True
                    break
            if placed:
                break
        if not placed:
            for cid in rt["eligible"]:
                if len(class_trucks[cid]) < class_caps[cid]:
                    tid = len(class_trucks[cid])
                    class_trucks[cid].append([(rt["dep_time"], rt["ret_time"])])
                    base_trips.append({"path": rt["path"], "class_id": cid, "truck_id": tid, "dep_time": rt["dep_time"]})
                    placed = True
                    break
        assert placed, f"Could not pack witness trip {rt['path']}"

    # Verify clean baseline passes 100%
    rep_ok = validate_fullspec_solution(inst, base_trips, eps=100.0)
    assert rep_ok.valid, f"Clean witness failed: {rep_ok.errors[:5]}"

    # 10 targeted fault injections (G1..G9 + Fixed-Station scope guard)
    def clone(ts):
        return [dict(t, path=list(t["path"])) for t in ts]

    # Fault 1 (G1): visit inactive wash station
    t1 = clone(base_trips)
    for t in t1:
        if len(t["path"]) == 4:
            t["path"][2] = inactive_ws[0]
            break
    assert not validate_fullspec_solution(inst, t1, eps=100.0).valid, "Fault G1 not caught"

    # Fault 2 (G2): violate risk ceiling eps
    assert not validate_fullspec_solution(inst, base_trips, eps=0.5).valid, "Fault G2 not caught"

    # Fault 3 (G3): high-risk farm returns dirty to depot without wash
    t3 = clone(base_trips)
    for t in t3:
        if len(t["path"]) == 4:
            t["path"] = [0, t["path"][1], 0]
            break
    assert not validate_fullspec_solution(inst, t3, eps=100.0).valid, "Fault G3 not caught"

    # Fault 4 (G4): compartment/total payload overload
    inst_g4 = json.loads(json.dumps(inst))
    inst_g4["truck_classes"][0]["cap_piglet"] = 1
    assert not validate_fullspec_solution(inst_g4, base_trips, eps=100.0).valid, "Fault G4 not caught"

    # Fault 5 (G5): time window violation
    t5 = clone(base_trips)
    t5[0]["dep_time"] = int(inst["hor"]) + 50
    assert not validate_fullspec_solution(inst, t5, eps=100.0).valid, "Fault G5 not caught"

    # Fault 6 (G6): zone-crossing limit exceeded
    t6 = clone(base_trips)
    z0 = next(f for f in range(1, 101) if inst["zones"][f] == 0 and f not in high_set)
    z1 = next(f for f in range(1, 101) if inst["zones"][f] == 1 and f not in high_set)
    z2 = next(f for f in range(1, 101) if inst["zones"][f] == 2 and f not in high_set)
    z3 = next(f for f in range(1, 101) if inst["zones"][f] == 3 and f not in high_set)
    t6[0]["path"] = [0, z0, z1, z2, z3, 0]
    assert not validate_fullspec_solution(inst, t6, eps=100.0).valid, "Fault G6 not caught"

    # Fault 7 (G7): Medium truck enters V_small farm
    t7 = clone(base_trips)
    for t in t7:
        if t["path"][1] in v_small:
            t["class_id"] = 1
            break
    assert not validate_fullspec_solution(inst, t7, eps=100.0).valid, "Fault G7 not caught"

    # Fault 8 (G8): inter-trip reload buffer (< 30 min) violated
    t8 = clone(base_trips)
    # Force two trips onto same truck at same dep_time
    t8[1]["class_id"] = t8[0]["class_id"]
    t8[1]["truck_id"] = t8[0]["truck_id"]
    t8[1]["dep_time"] = t8[0]["dep_time"]
    assert not validate_fullspec_solution(inst, t8, eps=100.0).valid, "Fault G8 not caught"

    # Fault 9 (G9): missing farm coverage
    t9 = clone(base_trips[:-1])
    assert not validate_fullspec_solution(inst, t9, eps=100.0).valid, "Fault G9 not caught"

    # Fault 10 (Scope Guard): non-zero c_fac rejected
    inst_g10 = json.loads(json.dumps(inst))
    inst_g10["c_fac"] = 500.0
    assert not validate_fullspec_solution(inst_g10, base_trips, eps=100.0).valid, "Fault Scope not caught"

    print(
        f"PASS 10/10 Full-Spec (G1-G9 + Scope) fault-injection tests! "
        f"(Clean witness: cost={rep_ok.total_cost}, omega={rep_ok.omega:.2f}, "
        f"routes={rep_ok.n_routes}, trucks={rep_ok.n_physical_trucks}, multi_trip={rep_ok.n_multi_trip_trucks}, "
        f"TFN={rep_ok.tfn_spread})"
    )


if __name__ == "__main__":
    run_10_fault_injection_tests()
