#!/usr/bin/env python3
"""Deterministic Generator for the 56-Instance Pure Fixed-Station Full Operational BA-VRP Suite.

Strict Pure VRP Scope (`y_bar_w` Exogenous, ZERO LRP):
  - Fixed exogenous active wash stations `active_stations` and `y_bar` (NO `f_w * y_w` cost).
  - Full 9 operational & biosecurity constraint groups (G1-G9).
  - Bi-objective evaluation: (Z_cost, Omega_defuzz).
  - Fuzzy-In / Defuzzify-Last pipeline: raw multi-expert SVNS or Ch.4 Table 4.4 TFN inputs
    stored inside each instance and defuzzified ONLY at the final step.

Cohorts (56 total):
  - Reference (1): vrp9_ch4_canonical_n12  (Ch.4 GIS/Table 4.1-4.5 physical layout, 2 depots, 12 farms, 10 stations / 4 active)
  - Small     (18): vrp9_n12_01..18        (12 farms, 2 depots, 6 stations, 4 GIS zones, 6 trucks)
  - Medium    (17): vrp9_n25_01..17        (25 farms, 2 depots, 8 stations, 4 GIS zones, 10 trucks)
  - Large     (20): vrp9_n50_01..20        (50 farms, 3 depots, 10 stations, 6 GIS zones, 16 trucks)

Disjoint Splits:
  - reference: 1, train: 15 (5/5/5), val: 10 (3/3/4), test: 30 (10/9/11)

Outputs under experiments/full_operational_vrp_benchmark/:
  - data/<instance_id>.json
  - data/baseline_witnesses.json
  - data/manifest.json
  - results/instance_features.csv
  - results/BENCHMARK_SUMMARY.md
"""
from __future__ import annotations

import csv
import hashlib
import io
import json
import math
from pathlib import Path
import random
import statistics
import sys
from typing import Any

HERE = Path(__file__).resolve().parent
DATA_DIR = HERE / "data"
RESULTS_DIR = HERE / "results"
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from fuzzy_late_engine import (  # noqa: E402
    TFN,
    build_fuzzy_risk_profile,
    canonical_ch4_tfn_fuzzy_spec,
    defuzzify_tfn,
    fuzzy_decay,
    fuzzy_depot_exposure,
    fuzzy_farm_accumulate,
    fuzzy_farm_exposure,
    fuzzy_gis_uplift,
    fuzzy_wash_attenuate,
    make_svns_fuzzy_spec,
)
from validator import (  # noqa: E402
    compare_early_vs_late_defuzz,
    extract_pareto_front,
    validate_pure_vrp_solution,
)

GENERATOR_VERSION = "2.0.0-pure-vrp"

VEHICLE_SPECS = {
    0: {
        "label": "small_2t_owned",
        "cap_piglet": 20,
        "cap_adult": 15,
        "cap_backhaul": 10,
        "cap_total": 30,
        "fixed_cost_per_trip": 0.0,
    },
    1: {
        "label": "medium_4t_owned",
        "cap_piglet": 40,
        "cap_adult": 30,
        "cap_backhaul": 15,
        "cap_total": 60,
        "fixed_cost_per_trip": 0.0,
    },
    2: {
        "label": "heavy_6t_outsourced",
        "cap_piglet": 60,
        "cap_adult": 45,
        "cap_backhaul": 20,
        "cap_total": 90,
        "fixed_cost_per_trip": 2000.0,
    },
}


def _build_all_configs() -> list[dict[str, Any]]:
    layouts = ("uniform", "clustered", "mixed")
    regimes = ("consensus_low_spread", "moderate_epistemic", "high_conflict_svns")

    configs: list[dict[str, Any]] = [
        {
            "id": "vrp9_ch4_canonical_n12",
            "cohort": "canonical_n12",
            "split": "reference",
            "layout": "ch4_gis",
            "fuzzy_regime": "ch4_table_4_4_tfn",
            "seed": 4400,
            "n_depots": 2,
            "n_farms": 12,
            "n_ws": 10,
            "n_active_ws": 4,
            "n_zones": 4,
            "fleet": (3, 4, 3),
        }
    ]

    for idx in range(1, 19):
        split = "train" if idx <= 5 else ("val" if idx <= 8 else "test")
        configs.append(
            {
                "id": f"vrp9_n12_{idx:02d}",
                "cohort": "n12",
                "split": split,
                "layout": layouts[(idx - 1) % 3],
                "fuzzy_regime": regimes[(idx - 1) % 3],
                "seed": 5100 + idx,
                "n_depots": 2,
                "n_farms": 12,
                "n_ws": 6,
                "n_active_ws": 2 + ((idx - 1) % 3),  # 2, 3, or 4 active stations
                "n_zones": 4,
                "fleet": (3, 2, 1),
            }
        )

    for idx in range(1, 18):
        split = "train" if idx <= 5 else ("val" if idx <= 8 else "test")
        configs.append(
            {
                "id": f"vrp9_n25_{idx:02d}",
                "cohort": "n25",
                "split": split,
                "layout": layouts[(idx - 1) % 3],
                "fuzzy_regime": regimes[(idx - 1) % 3],
                "seed": 5200 + idx,
                "n_depots": 2,
                "n_farms": 25,
                "n_ws": 8,
                "n_active_ws": 3 + ((idx - 1) % 3),  # 3, 4, or 5 active stations
                "n_zones": 4,
                "fleet": (4, 4, 2),
            }
        )

    for idx in range(1, 21):
        split = "train" if idx <= 5 else ("val" if idx <= 9 else "test")
        configs.append(
            {
                "id": f"vrp9_n50_{idx:02d}",
                "cohort": "n50",
                "split": split,
                "layout": layouts[(idx - 1) % 3],
                "fuzzy_regime": regimes[(idx - 1) % 3],
                "seed": 5500 + idx,
                "n_depots": 3,
                "n_farms": 50,
                "n_ws": 10,
                "n_active_ws": 4 + ((idx - 1) % 3),  # 4, 5, or 6 active stations
                "n_zones": 6,
                "fleet": (6, 6, 4),
            }
        )

    assert len(configs) == 56
    assert sum(1 for c in configs if c["split"] == "reference") == 1
    assert sum(1 for c in configs if c["split"] == "train") == 15
    assert sum(1 for c in configs if c["split"] == "val") == 10
    assert sum(1 for c in configs if c["split"] == "test") == 30
    return configs


ALL_CONFIGS = _build_all_configs()


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _dist(c1: list[int], c2: list[int]) -> float:
    return math.hypot(c1[0] - c2[0], c1[1] - c2[1])


def _zone_of_point(x: float, y: float, n_zones: int) -> int:
    if n_zones == 4:
        return 2 * (0 if y < 50.0 else 1) + (0 if x < 50.0 else 1)
    if n_zones == 6:
        col = 0 if x < 34.0 else (1 if x < 67.0 else 2)
        row = 0 if y < 50.0 else 1
        return 3 * row + col
    raise ValueError(f"Unsupported n_zones={n_zones}")


def _build_fleet(n_depots: int, depots: list[int], fleet_tuple: tuple[int, int, int]) -> list[dict[str, Any]]:
    vehicles: list[dict[str, Any]] = []
    vid = 0
    for vtype, count in zip((0, 1, 2), fleet_tuple):
        spec = VEHICLE_SPECS[vtype]
        for idx in range(count):
            home_dep = depots[idx % n_depots]
            vehicles.append(
                {
                    "id": vid,
                    "type": vtype,
                    "label": spec["label"],
                    "home_depot": home_dep,
                    "cap_piglet": spec["cap_piglet"],
                    "cap_adult": spec["cap_adult"],
                    "cap_backhaul": spec["cap_backhaul"],
                    "cap_total": spec["cap_total"],
                    "fixed_cost_per_trip": spec["fixed_cost_per_trip"],
                }
            )
            vid += 1
    return vehicles


def generate_ch4_canonical_instance(cfg: dict[str, Any]) -> dict[str, Any]:
    """Generate the canonical Chapter 4 Table 4.1-4.5 Fixed-Station Pure VRP reference instance."""
    rng = random.Random(cfg["seed"])
    depots = [0, 1]
    farms = list(range(2, 14))  # 12 farms representing Ch.4 F1..F12
    wash_stations = list(range(14, 24))  # 10 candidate wash sites W1..W10

    # Scaled physical coordinates from Ch.4 Table 4.1 into [0, 100]^2 preserving quadrant & GIS distances
    def _scale_xy(x_raw: float, y_raw: float) -> list[int]:
        return [int(round(50.0 + 8.0 * x_raw)), int(round(50.0 + 10.0 * y_raw))]

    # Ch.4 Depots: Depot 0 South (0.0, -0.8), Depot 16 North (-1.5, 3.2)
    coords: dict[str, list[int]] = {
        "0": _scale_xy(0.0, -0.8),    # (50, 42) -> zone 1
        "1": _scale_xy(-1.5, 3.2),   # (38, 82) -> zone 2
    }
    ch4_farm_specs = [
        # (farm_id, X, Y, tier, small_only, qp, qa, qb, tw)
        # Note: Ch.4 Table 4.2 demands scaled to fit 2t/4t/6t fleet capacities cleanly
        (2,  -3.8,  2.0, "low",  True,  12, 0, 0, [0, 480]),   # F1
        (3,   4.0,  2.5, "med",  False, 0,  8, 6, [10, 360]),  # F2
        (4,  -2.5, -2.5, "high", True,  8,  0, 0, [0, 540]),   # F3
        (5,   2.5, -2.5, "med",  False, 0, 16, 0, [30, 420]),  # F4
        (6,   1.5,  3.2, "low",  False, 8,  0, 0, [0, 540]),   # F5
        (7,  -5.0, -1.5, "high", False, 0, 12, 6, [0, 600]),   # F6
        (8,  -1.0,  1.5, "low",  True,  10, 0, 0, [0, 540]),   # F7
        (9,   1.0,  1.5, "low",  False, 0,  8, 0, [0, 600]),   # F8
        (10, -4.0,  0.0, "high", False, 8,  0, 0, [0, 540]),   # F9
        (11,  4.0,  0.0, "med",  False, 0, 12, 6, [0, 600]),   # F10
        (12, -1.5, -1.5, "low",  True,  8,  0, 0, [0, 540]),   # F11
        (13,  1.5, -1.5, "high", False, 0,  8, 5, [0, 600]),   # F12
    ]
    used_xy = {(c[0], c[1]) for c in coords.values()}
    farm_risk_classes: dict[str, str] = {}
    demands_piglet: dict[str, int] = {}
    demands_adult: dict[str, int] = {}
    demands_backhaul: dict[str, int] = {}
    allowed_vehicle_types: dict[str, list[int]] = {}
    time_windows: dict[str, list[int]] = {"0": [0, 800], "1": [0, 800]}

    for fid, xr, yr, tier, is_small, qp, qa, qb, tw in ch4_farm_specs:
        xy = _scale_xy(xr, yr)
        while (xy[0], xy[1]) in used_xy:
            xy[0] += 1
        used_xy.add((xy[0], xy[1]))
        coords[str(fid)] = xy
        farm_risk_classes[str(fid)] = tier
        demands_piglet[str(fid)] = qp
        demands_adult[str(fid)] = qa
        demands_backhaul[str(fid)] = qb
        allowed_vehicle_types[str(fid)] = [0] if is_small else [0, 1, 2]
        time_windows[str(fid)] = tw

    # 10 candidate wash stations along corridor sites; W14 near Depot 0 (same zone), W15 near Depot 1 (same zone)
    ws_targets = [
        (54, 44), (36, 76), (30, 35), (72, 60), (24, 58),
        (76, 36), (44, 60), (62, 74), (20, 40), (80, 72),
    ]
    for w, (wx, wy) in zip(wash_stations, ws_targets):
        xy = [wx, wy]
        while (xy[0], xy[1]) in used_xy:
            xy[0] += 1
        used_xy.add((xy[0], xy[1]))
        coords[str(w)] = xy
        time_windows[str(w)] = [0, 800]

    # Exogenous active subset: 4 active out of 10 stations (strictly fixed y_bar_w)
    active_stations = [14, 15, 16, 17]
    y_bar = {str(w): (1 if w in active_stations else 0) for w in wash_stations}

    zones = {nid: _zone_of_point(xy[0], xy[1], 4) for nid, xy in coords.items()}
    high_density_zones = [0, 2]  # Western corridor zones matching F3, F6, F9 dense region
    vehicles = _build_fleet(2, depots, cfg["fleet"])

    # Consume rng once to keep structure consistent
    _ = rng.random()

    return {
        "schema_version": "2.0.0-pure-vrp",
        "generator_version": GENERATOR_VERSION,
        "problem_type": "FIXED_STATION_PURE_BA_VRP",
        "instance_id": cfg["id"],
        "cohort": cfg["cohort"],
        "split": cfg["split"],
        "layout": cfg["layout"],
        "fuzzy_regime": cfg["fuzzy_regime"],
        "seed": cfg["seed"],
        "depots": depots,
        "farms": farms,
        "wash_stations": wash_stations,
        "active_stations": active_stations,
        "y_bar": y_bar,
        "coords": coords,
        "zones": zones,
        "n_zones": 4,
        "high_density_zones": high_density_zones,
        "farm_risk_classes": farm_risk_classes,
        "demands_piglet": demands_piglet,
        "demands_adult": demands_adult,
        "demands_backhaul": demands_backhaul,
        "allowed_vehicle_types": allowed_vehicle_types,
        "time_windows": time_windows,
        "vehicles": vehicles,
        "horizon": 800,
        "reload_time": 30,
        "wash_fee": 30,
        "wash_time": 20,
        "service_time": 10,
        "lambda_decay": 0.005,
        "ws_cap": 3,
        "max_washes_per_trip": 2,
        "max_crossings": 2,
        "max_trips_per_vehicle": 5,
        "enable_gis_risk_uplift": True,
        "gis_uplift_coeff": 0.35,
        "block_dirty_to_clean_farm": False,
        "return_to_home_depot": True,
        "eps_grid": [50.0, 35.0, 20.0],
        "alpha_default": 0.80,
        "defuzz_method_default": "right_alpha_cut",
        "defuzz_timing_default": "late",
        "fuzzy_stage1": canonical_ch4_tfn_fuzzy_spec(alpha_default=0.80),
    }


def generate_scaling_instance(cfg: dict[str, Any]) -> dict[str, Any]:
    """Generate a deterministic Pure Fixed-Station BA-VRP instance for n12/n25/n50 cohorts."""
    rng = random.Random(cfg["seed"])
    n_depots = int(cfg["n_depots"])
    n_farms = int(cfg["n_farms"])
    n_ws = int(cfg["n_ws"])
    n_active_ws = int(cfg["n_active_ws"])
    n_zones = int(cfg["n_zones"])

    depots = list(range(0, n_depots))
    farms = list(range(n_depots, n_depots + n_farms))
    wash_stations = list(range(n_depots + n_farms, n_depots + n_farms + n_ws))

    if n_depots == 2:
        depot_coords = [(26, 30), (74, 70)]
    elif n_depots == 3:
        depot_coords = [(22, 26), (78, 26), (50, 74)]
    else:
        raise ValueError(f"Unsupported n_depots={n_depots}")

    coords: dict[str, list[int]] = {}
    used_xy: set[tuple[int, int]] = set()
    for d, (dx, dy) in zip(depots, depot_coords):
        coords[str(d)] = [dx, dy]
        used_xy.add((dx, dy))

    layout = cfg["layout"]
    if layout == "clustered":
        off_centers = [(28, 72), (72, 28)] if n_depots == 2 else [(24, 72), (76, 72)]
        cluster_centers = list(depot_coords) + [
            (
                max(15, min(85, cx + rng.randint(-8, 8))),
                max(15, min(85, cy + rng.randint(-8, 8))),
            )
            for cx, cy in off_centers
        ]
    else:
        cluster_centers = []

    for f in farms:
        for _ in range(500):
            if layout == "mixed":
                if f % 3 == 0:
                    ax, ay = depot_coords[f % n_depots]
                    x = max(8, min(92, ax + rng.randint(-24, 24)))
                    y = max(8, min(92, ay + rng.randint(-24, 24)))
                else:
                    x = rng.randint(8, 92)
                    y = rng.randint(8, 92)
            elif layout == "uniform":
                x = rng.randint(8, 92)
                y = rng.randint(8, 92)
            elif layout == "clustered":
                cx, cy = cluster_centers[f % len(cluster_centers)]
                x = max(8, min(92, cx + rng.randint(-14, 14)))
                y = max(8, min(92, cy + rng.randint(-14, 14)))
            else:
                raise ValueError(f"Unsupported layout={layout!r}")
            if (x, y) not in used_xy:
                used_xy.add((x, y))
                coords[str(f)] = [x, y]
                break

    # Place first n_depots wash stations inside home depot GIS zones so every depot has an active local C&D site
    corridor_targets = [
        (32, 68), (68, 32), (44, 44), (56, 56),
        (20, 48), (80, 52), (48, 20), (52, 80),
        (18, 76), (82, 24),
    ]
    for idx, w in enumerate(wash_stations):
        if idx < n_depots:
            bx, by = depot_coords[idx]
            dep_z = _zone_of_point(bx, by, n_zones)
            # Keep station close to depot and strictly in same GIS zone
            placed_ws = False
            for _ in range(200):
                x = max(10, min(90, bx + rng.randint(-6, 6)))
                y = max(10, min(90, by + rng.randint(-6, 6)))
                if _zone_of_point(x, y, n_zones) == dep_z and (x, y) not in used_xy:
                    used_xy.add((x, y))
                    coords[str(w)] = [x, y]
                    placed_ws = True
                    break
            if not placed_ws:
                raise RuntimeError(f"Failed depot-zone wash placement in {cfg['id']}")
        else:
            tx, ty = corridor_targets[(idx - n_depots) % len(corridor_targets)]
            for _ in range(500):
                x = max(10, min(90, tx + rng.randint(-5, 5)))
                y = max(10, min(90, ty + rng.randint(-5, 5)))
                if (x, y) not in used_xy:
                    used_xy.add((x, y))
                    coords[str(w)] = [x, y]
                    break

    zones = {nid: _zone_of_point(xy[0], xy[1], n_zones) for nid, xy in coords.items()}
    high_density_zones = [1, 2] if n_zones == 4 else [1, 4]

    # Risk classes: ~1/3 high, ~1/4 med, rest low
    shuffled_farms = list(farms)
    rng.shuffle(shuffled_farms)
    n_high = max(2, round(n_farms / 3))
    n_med = max(2, round(n_farms / 4))
    farm_risk_classes: dict[str, str] = {}
    for idx, f in enumerate(shuffled_farms):
        if idx < n_high:
            farm_risk_classes[str(f)] = "high"
        elif idx < n_high + n_med:
            farm_risk_classes[str(f)] = "med"
        else:
            farm_risk_classes[str(f)] = "low"

    # Road access compatibility (~28% small-truck only)
    small_only_count = max(2, round(n_farms * 0.28))
    small_only_farms = set(shuffled_farms[:small_only_count])
    allowed_vehicle_types: dict[str, list[int]] = {
        str(f): ([0] if f in small_only_farms else [0, 1, 2]) for f in farms
    }

    # Demands respecting small-truck capacity (20, 15, 10, 30) for V_small farms
    demands_piglet: dict[str, int] = {}
    demands_adult: dict[str, int] = {}
    demands_backhaul: dict[str, int] = {}
    for f in farms:
        if f in small_only_farms:
            qp = rng.choice([0, 6, 8, 10, 12])
            qa = rng.choice([0, 5, 8, 10]) if qp == 0 else rng.choice([0, 5, 8])
            if qp == 0 and qa == 0:
                qp = 10
            qb = rng.choice([0, 3, 5])
        else:
            qp = rng.choice([0, 8, 12, 15, 18])
            qa = rng.choice([0, 6, 10, 12]) if qp <= 15 else rng.choice([0, 6, 8])
            if qp == 0 and qa == 0:
                qa = 10
            qb = rng.choice([0, 4, 5, 7])
        demands_piglet[str(f)] = qp
        demands_adult[str(f)] = qa
        demands_backhaul[str(f)] = qb

    # Time windows
    horizon = 800
    time_windows: dict[str, list[int]] = {}
    for d in depots:
        time_windows[str(d)] = [0, horizon]
    for w in wash_stations:
        time_windows[str(w)] = [0, horizon]
    tw_templates = [(0, 480), (0, 600), (60, 620), (120, 680), (0, 740)]
    for f in farms:
        nearest_dep = min(depots, key=lambda d: _dist(coords[str(d)], coords[str(f)]))
        min_reach = int(_dist(coords[str(nearest_dep)], coords[str(f)]))
        a_w, b_w = rng.choice(tw_templates)
        b_w = max(b_w, min_reach + 150)
        b_w = min(horizon - 60, b_w)
        a_w = min(a_w, max(0, b_w - 200))
        time_windows[str(f)] = [a_w, b_w]

    # Exogenous fixed active wash stations: guarantee first n_depots depot-corridor sites are active + extra corridor sites
    active_stations = sorted(wash_stations[:n_active_ws])
    y_bar = {str(w): (1 if w in active_stations else 0) for w in wash_stations}

    # Adequate daily wash slot cap per active station for tight eps=20 regimes
    ws_cap = max(3, math.ceil((n_high + max(4, n_farms // 2)) / len(active_stations)))

    vehicles = _build_fleet(n_depots, depots, cfg["fleet"])

    return {
        "schema_version": "2.0.0-pure-vrp",
        "generator_version": GENERATOR_VERSION,
        "problem_type": "FIXED_STATION_PURE_BA_VRP",
        "instance_id": cfg["id"],
        "cohort": cfg["cohort"],
        "split": cfg["split"],
        "layout": cfg["layout"],
        "fuzzy_regime": cfg["fuzzy_regime"],
        "seed": cfg["seed"],
        "depots": depots,
        "farms": farms,
        "wash_stations": wash_stations,
        "active_stations": active_stations,
        "y_bar": y_bar,
        "coords": coords,
        "zones": zones,
        "n_zones": n_zones,
        "high_density_zones": high_density_zones,
        "farm_risk_classes": farm_risk_classes,
        "demands_piglet": demands_piglet,
        "demands_adult": demands_adult,
        "demands_backhaul": demands_backhaul,
        "allowed_vehicle_types": allowed_vehicle_types,
        "time_windows": time_windows,
        "vehicles": vehicles,
        "horizon": horizon,
        "reload_time": 30,
        "wash_fee": 30,
        "wash_time": 20,
        "service_time": 10,
        "lambda_decay": 0.005,
        "ws_cap": ws_cap,
        "max_washes_per_trip": 2,
        "max_crossings": 2,
        "max_trips_per_vehicle": 5,
        "enable_gis_risk_uplift": True,
        "gis_uplift_coeff": 0.35,
        "block_dirty_to_clean_farm": False,
        "return_to_home_depot": True,
        "eps_grid": [50.0, 35.0, 20.0],
        "alpha_default": 0.80,
        "defuzz_method_default": "right_alpha_cut",
        "defuzz_timing_default": "late",
        "fuzzy_stage1": make_svns_fuzzy_spec(regime=cfg["fuzzy_regime"], alpha_default=0.80),
    }


def _simulate_trip_late(
    inst: dict[str, Any],
    fuzzy_prof: dict[str, Any],
    veh: dict[str, Any],
    route: list[int],
    start_time: float,
    eps: float,
    alpha: float,
    defuzz_method: str,
) -> tuple[bool, float, float, TFN]:
    """Simulate a single trip under FULL 9 constraint groups and Late-Defuzzification."""
    coords = {int(k): [int(v[0]), int(v[1])] for k, v in inst["coords"].items()}
    zones = {int(k): int(v) for k, v in inst["zones"].items()}
    high_zones = set(int(z) for z in inst["high_density_zones"])
    farms = set(inst["farms"])
    active_ws = set(inst["active_stations"])
    depots = set(inst["depots"])
    tw = {int(k): v for k, v in inst["time_windows"].items()}
    high_farms = {int(k) for k, v in inst["farm_risk_classes"].items() if v == "high"}
    lam = float(inst["lambda_decay"])
    gis_coeff = float(inst["gis_uplift_coeff"])

    trip_farms = [u for u in route[1:-1] if u in farms]
    if not trip_farms:
        return False, 0.0, 0.0, TFN(0.0, 0.0, 0.0, unit_bounded=False)

    for f in trip_farms:
        if veh["type"] not in inst["allowed_vehicle_types"][str(f)]:
            return False, 0.0, 0.0, TFN(0.0, 0.0, 0.0, unit_bounded=False)

    qp = sum(inst["demands_piglet"][str(f)] for f in trip_farms)
    qa = sum(inst["demands_adult"][str(f)] for f in trip_farms)
    qb = sum(inst["demands_backhaul"][str(f)] for f in trip_farms)
    if qp > veh["cap_piglet"] or qa > veh["cap_adult"] or qb > veh["cap_backhaul"]:
        return False, 0.0, 0.0, TFN(0.0, 0.0, 0.0, unit_bounded=False)
    onboard = qp + qa
    if onboard > veh["cap_total"]:
        return False, 0.0, 0.0, TFN(0.0, 0.0, 0.0, unit_bounded=False)

    crossings = sum(1 for a, b in zip(route[:-1], route[1:]) if zones[a] != zones[b])
    if crossings > inst["max_crossings"]:
        return False, 0.0, 0.0, TFN(0.0, 0.0, 0.0, unit_bounded=False)

    t_cur = start_time
    rho_tfn: TFN = fuzzy_prof["sc_tfn"]
    dirty = False
    end_time = start_time
    peak_tfn = TFN(0.0, 0.0, 0.0, unit_bounded=False)
    travel_cost = float(veh.get("fixed_cost_per_trip", 0.0))

    for idx, (a, b) in enumerate(zip(route[:-1], route[1:])):
        d = _dist(coords[a], coords[b])
        d_int = int(d)
        travel_cost += float(d_int)
        t_arr = t_cur + float(d_int)
        t_start = max(t_arr, float(tw[b][0]))
        if t_start > float(tw[b][1]):
            return False, 0.0, 0.0, peak_tfn
        if idx == len(route) - 2:
            if t_arr > min(float(tw[b][1]), float(inst["horizon"])):
                return False, 0.0, 0.0, peak_tfn
            end_time = t_arr
        else:
            dwell = inst["service_time"] if b in farms else (inst["wash_time"] if b in active_ws else 0)
            t_cur = t_start + dwell

        rho_tfn = fuzzy_decay(rho_tfn, d, lam)
        if inst["enable_gis_risk_uplift"] and a in farms and (zones[a] in high_zones or zones[b] in high_zones):
            rho_tfn = fuzzy_gis_uplift(rho_tfn, fuzzy_prof["g_tfn"][a], coeff=gis_coeff)

        if b in farms:
            onboard = (
                onboard
                - inst["demands_piglet"][str(b)]
                - inst["demands_adult"][str(b)]
                + inst["demands_backhaul"][str(b)]
            )
            if onboard > veh["cap_total"]:
                return False, 0.0, 0.0, peak_tfn
            r_tfn = fuzzy_farm_exposure(rho_tfn, fuzzy_prof["g_tfn"][b], fuzzy_prof["Sus_tfn"][b])
            rho_tfn = fuzzy_farm_accumulate(rho_tfn, fuzzy_prof["S_tfn"][b])
            if b in high_farms:
                dirty = True
        elif b in active_ws:
            travel_cost += float(inst["wash_fee"])
            r_tfn = TFN(0.0, 0.0, 0.0, unit_bounded=False)
            rho_tfn = fuzzy_wash_attenuate(rho_tfn, fuzzy_prof["delta_tfn"][b])
            dirty = False
        elif b in depots:
            if dirty:
                return False, 0.0, 0.0, peak_tfn
            r_tfn = fuzzy_depot_exposure(rho_tfn)
        else:
            return False, 0.0, 0.0, peak_tfn

        peak_tfn = peak_tfn.fuzzy_max(r_tfn)

    omega_defuzz = defuzzify_tfn(peak_tfn, method=defuzz_method, alpha=alpha)
    if not math.isinf(eps) and omega_defuzz > eps - 1e-4:
        return False, 0.0, 0.0, peak_tfn
    return True, end_time, travel_cost, peak_tfn


def build_pure_vrp_witness(
    inst: dict[str, Any],
    eps: float = 50.0,
    prefer_washed_clean_return: bool = False,
    alpha: float = 0.80,
    defuzz_method: str = "right_alpha_cut",
) -> dict[str, Any]:
    """Build a deterministic feasible Pure VRP witness solution (valid under Late-Defuzzification).

    Packs up to 3 compatible farms on a single trip when capacity/TW/GIS/risk permit,
    keeping total fleet usage realistic across n12, n25, and n50.
    """
    farms = list(inst["farms"])
    active_ws = list(inst["active_stations"])
    coords = {int(k): [int(v[0]), int(v[1])] for k, v in inst["coords"].items()}
    zones = {int(k): int(v) for k, v in inst["zones"].items()}
    tw = {int(k): v for k, v in inst["time_windows"].items()}
    farm_risk_classes = {int(k): str(v) for k, v in inst["farm_risk_classes"].items()}

    fuzzy_prof = build_fuzzy_risk_profile(inst["fuzzy_stage1"], farm_risk_classes, inst["wash_stations"])

    ws_cap = int(inst["ws_cap"])
    ws_used = {w: 0 for w in active_ws}
    running_peak_tfn = TFN(0.0, 0.0, 0.0, unit_bounded=False)

    vehicles_sorted = sorted(inst["vehicles"], key=lambda v: (v["type"], v["id"]))
    veh_state: dict[int, dict[str, Any]] = {
        v["id"]: {"trips": [], "prev_end": None} for v in vehicles_sorted
    }

    # Priority: rural small-only farms first, tightest closing TW, then high risk
    unassigned = sorted(
        farms,
        key=lambda f: (
            len(inst["allowed_vehicle_types"][str(f)]),
            tw[f][1],
            0 if farm_risk_classes[f] == "high" else 1,
            f,
        ),
    )

    while unassigned:
        f = unassigned.pop(0)
        allowed = set(inst["allowed_vehicle_types"][str(f)])
        is_high = farm_risk_classes[f] == "high"

        cand_vehs = [v for v in vehicles_sorted if v["type"] in allowed]
        cand_vehs.sort(
            key=lambda v: (
                0 if v["type"] < 2 else 1,
                0 if zones[v["home_depot"]] == zones[f] else 1,
                len(veh_state[v["id"]]["trips"]),
                _dist(coords[v["home_depot"]], coords[f]),
                v["id"],
            )
        )
        cand_ws = [w for w in active_ws if ws_used[w] < ws_cap]
        placed = False

        for veh in cand_vehs:
            st = veh_state[veh["id"]]
            if len(st["trips"]) >= inst["max_trips_per_vehicle"]:
                continue
            home = veh["home_depot"]
            dep_t = 0.0 if st["prev_end"] is None else st["prev_end"] + float(inst["reload_time"])

            ws_ranked = sorted(
                cand_ws,
                key=lambda w: (
                    0 if zones[w] == zones[home] else (1 if zones[w] == zones[f] else 2),
                    _dist(coords[f], coords[w]) + _dist(coords[w], coords[home]),
                    w,
                ),
            )

            # Try greedy 2-farm consolidation first to avoid blowing fleet/ws_cap on n25/n50, then 1-farm fallback
            best_choice: tuple[list[int], int | None, list[int], float, float, TFN] | None = None

            def _accepts_solution_peak(trip_tfn: TFN) -> bool:
                if math.isinf(eps):
                    return True
                cand_peak = running_peak_tfn.fuzzy_max(trip_tfn)
                return defuzzify_tfn(cand_peak, method=defuzz_method, alpha=alpha) <= eps - 1e-4

            # Look ahead up to 8 compatible nearby partner farms
            partners = [
                p for p in unassigned
                if veh["type"] in inst["allowed_vehicle_types"][str(p)]
            ]
            partners.sort(key=lambda p: _dist(coords[f], coords[p]))
            partners = partners[:8]

            # 1) Try consolidating (f, partner)
            if not prefer_washed_clean_return:
                for p in partners:
                    p_high = farm_risk_classes[p] == "high"
                    seqs = [[home, f, p, home], [home, p, f, home]] if (not is_high and not p_high) else []
                    for seq in seqs:
                        ok, end_t, cost, trip_tfn = _simulate_trip_late(
                            inst, fuzzy_prof, veh, seq, dep_t, eps, alpha, defuzz_method
                        )
                        if ok and _accepts_solution_peak(trip_tfn):
                            best_choice = (seq, None, [p], end_t, cost, trip_tfn)
                            break
                    if best_choice is not None:
                        break
                    for w in ws_ranked[:3]:
                        seq = [home, f, p, w, home]
                        ok, end_t, cost, trip_tfn = _simulate_trip_late(
                            inst, fuzzy_prof, veh, seq, dep_t, eps, alpha, defuzz_method
                        )
                        if ok and _accepts_solution_peak(trip_tfn):
                            best_choice = (seq, w, [p], end_t, cost, trip_tfn)
                            break
                    if best_choice is not None:
                        break

            # 2) Fallback: single-farm route [home, f, home] or [home, f, w, home]
            if best_choice is None:
                route_opts: list[tuple[list[int], int | None]] = []
                if not is_high and not prefer_washed_clean_return:
                    route_opts.append(([home, f, home], None))
                for w in ws_ranked:
                    route_opts.append(([home, f, w, home], w))
                if not is_high and prefer_washed_clean_return:
                    route_opts.append(([home, f, home], None))

                for route, w in route_opts:
                    ok, end_t, cost, trip_tfn = _simulate_trip_late(
                        inst, fuzzy_prof, veh, route, dep_t, eps, alpha, defuzz_method
                    )
                    if ok and _accepts_solution_peak(trip_tfn):
                        best_choice = (route, w, [], end_t, cost, trip_tfn)
                        break

            if best_choice is not None:
                route, chosen_w, extra_farms, end_t, _, trip_tfn = best_choice
                st["trips"].append({"route": route, "departure_time": dep_t})
                st["prev_end"] = end_t
                running_peak_tfn = running_peak_tfn.fuzzy_max(trip_tfn)
                if chosen_w is not None:
                    ws_used[chosen_w] += 1
                for pf in extra_farms:
                    unassigned.remove(pf)
                placed = True
                break

        if not placed:
            raise RuntimeError(
                f"Failed to construct Pure VRP witness for farm {f} on {inst['instance_id']} (eps={eps})"
            )

    return {
        "vehicle_trips": {
            str(vid): st["trips"]
            for vid, st in sorted(veh_state.items())
            if st["trips"]
        }
    }


def main() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)

    manifest_entries: list[dict[str, Any]] = []
    witnesses: dict[str, Any] = {}
    feature_rows: list[dict[str, Any]] = []

    for cfg in ALL_CONFIGS:
        if cfg["cohort"] == "canonical_n12":
            inst = generate_ch4_canonical_instance(cfg)
        else:
            inst = generate_scaling_instance(cfg)

        # Primary feasible witness (eps=50.0, cost-oriented wash usage, Late-Defuzzification)
        w_cost = build_pure_vrp_witness(
            inst, eps=50.0, prefer_washed_clean_return=False, alpha=0.80, defuzz_method="right_alpha_cut"
        )
        rep_cost = validate_pure_vrp_solution(
            inst, w_cost, eps=50.0, alpha=0.80, defuzz_method="right_alpha_cut", defuzz_timing="late"
        )
        if not rep_cost.feasible:
            raise RuntimeError(f"Primary witness invalid on {inst['instance_id']}: {rep_cost.violations}")

        # Secondary low-risk biosecurity witness (wash-prioritized / eps=35 -> eps=50 fallback)
        w_risk = None
        rep_risk = None
        for target_eps in (20.0, 35.0, 50.0):
            try:
                cand = build_pure_vrp_witness(
                    inst,
                    eps=target_eps,
                    prefer_washed_clean_return=True,
                    alpha=0.80,
                    defuzz_method="right_alpha_cut",
                )
                rep_cand = validate_pure_vrp_solution(
                    inst, cand, eps=50.0, alpha=0.80, defuzz_method="right_alpha_cut", defuzz_timing="late"
                )
                if rep_cand.feasible:
                    w_risk = cand
                    rep_risk = rep_cand
                    break
            except RuntimeError:
                continue

        audit_el = compare_early_vs_late_defuzz(inst, w_cost, alpha=0.80, defuzz_method="right_alpha_cut")

        pareto_pts_raw = [(rep_cost.total_cost, rep_cost.omega_defuzz)]
        if rep_risk is not None:
            pareto_pts_raw.append((rep_risk.total_cost, rep_risk.omega_defuzz))
        pareto_front = extract_pareto_front(pareto_pts_raw)

        out_path = DATA_DIR / f"{inst['instance_id']}.json"
        raw_bytes = (json.dumps(inst, indent=2) + "\n").encode("utf-8")
        out_path.write_bytes(raw_bytes)
        sha = _sha256_bytes(raw_bytes)

        witness_record: dict[str, Any] = {"cost_witness": w_cost}
        if w_risk is not None:
            witness_record["biosecure_witness"] = w_risk
        witnesses[inst["instance_id"]] = witness_record

        n_trips = sum(len(ts) for ts in w_cost["vehicle_trips"].values())
        manifest_entries.append(
            {
                "instance_id": inst["instance_id"],
                "cohort": inst["cohort"],
                "split": inst["split"],
                "layout": inst["layout"],
                "fuzzy_regime": inst["fuzzy_regime"],
                "file": out_path.name,
                "sha256": sha,
                "n_depots": len(inst["depots"]),
                "n_farms": len(inst["farms"]),
                "n_ws": len(inst["wash_stations"]),
                "n_active_ws": len(inst["active_stations"]),
                "active_stations": inst["active_stations"],
                "n_vehicles": len(inst["vehicles"]),
                "ws_cap": inst["ws_cap"],
                "witness_validation": {
                    "eps": 50.0,
                    "alpha": 0.80,
                    "defuzz_method": "right_alpha_cut",
                    "defuzz_timing": "late",
                    "feasible": rep_cost.feasible,
                    "total_cost": rep_cost.total_cost,
                    "travel_cost": rep_cost.travel_cost,
                    "wash_cost": rep_cost.wash_cost,
                    "fleet_fixed_cost": rep_cost.fleet_fixed_cost,
                    "omega_tfn": [round(x, 6) for x in rep_cost.omega_tfn],
                    "omega_defuzz_late": round(rep_cost.omega_defuzz, 6),
                    "omega_defuzz_early": round(audit_el["omega_early"], 6),
                    "delta_late_minus_early": round(audit_el["delta_late_minus_early"], 6),
                    "pareto_witness_points": [[round(c, 2), round(o, 6)] for c, o in pareto_front],
                    "active_vehicles": len(w_cost["vehicle_trips"]),
                    "total_trips": n_trips,
                },
            }
        )

        coords = inst["coords"]
        depots = inst["depots"]
        farms = inst["farms"]
        risk_vals = list(inst["farm_risk_classes"].values())
        mean_df_dist = sum(
            min(_dist(coords[str(d)], coords[str(f)]) for d in depots) for f in farms
        ) / len(farms)
        feature_rows.append(
            {
                "instance_id": inst["instance_id"],
                "cohort": inst["cohort"],
                "split": inst["split"],
                "layout": inst["layout"],
                "fuzzy_regime": inst["fuzzy_regime"],
                "seed": inst["seed"],
                "n_depots": len(depots),
                "n_farms": len(farms),
                "n_ws": len(inst["wash_stations"]),
                "n_active_ws": len(inst["active_stations"]),
                "n_vehicles": len(inst["vehicles"]),
                "ws_cap": inst["ws_cap"],
                "n_high_farms": sum(1 for v in risk_vals if v == "high"),
                "n_med_farms": sum(1 for v in risk_vals if v == "med"),
                "n_low_farms": sum(1 for v in risk_vals if v == "low"),
                "n_small_only_farms": sum(
                    1 for v in inst["allowed_vehicle_types"].values() if v == [0]
                ),
                "mean_depot_farm_dist": round(mean_df_dist, 4),
                "witness_cost": rep_cost.total_cost,
                "witness_omega_L": round(rep_cost.omega_tfn[0], 6),
                "witness_omega_M": round(rep_cost.omega_tfn[1], 6),
                "witness_omega_R": round(rep_cost.omega_tfn[2], 6),
                "witness_omega_late": round(rep_cost.omega_defuzz, 6),
                "witness_omega_early": round(audit_el["omega_early"], 6),
                "delta_late_minus_early": round(audit_el["delta_late_minus_early"], 6),
                "bio_witness_cost": rep_risk.total_cost if rep_risk is not None else "",
                "bio_witness_omega_late": round(rep_risk.omega_defuzz, 6) if rep_risk is not None else "",
                "pareto_witness_count": len(pareto_front),
            }
        )
        print(
            f"[OK] {inst['instance_id']:22s} | {inst['cohort']:13s} {inst['split']:9s} "
            f"| cost={rep_cost.total_cost:7.1f} Omega_late={rep_cost.omega_defuzz:5.2f} "
            f"(d_EL={audit_el['delta_late_minus_early']:+.4f}) pareto_pts={len(pareto_front)}"
        )

    witness_path = DATA_DIR / "baseline_witnesses.json"
    witness_bytes = (json.dumps(witnesses, indent=2) + "\n").encode("utf-8")
    witness_path.write_bytes(witness_bytes)

    features_path = RESULTS_DIR / "instance_features.csv"
    fieldnames = list(feature_rows[0].keys())
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=fieldnames, lineterminator="\n")
    writer.writeheader()
    writer.writerows(feature_rows)
    features_bytes = buf.getvalue().encode("utf-8")
    features_path.write_bytes(features_bytes)

    cohorts_summary = {
        c: sum(1 for e in manifest_entries if e["cohort"] == c)
        for c in ("canonical_n12", "n12", "n25", "n50")
    }
    splits_summary = {
        s: sum(1 for e in manifest_entries if e["split"] == s)
        for s in ("reference", "train", "val", "test")
    }
    manifest = {
        "schema_version": "2.0.0-pure-vrp",
        "suite_name": "bavrp-pure-vrp-9constraints-late-defuzz-m56",
        "generator_version": GENERATOR_VERSION,
        "problem_type": "FIXED_STATION_PURE_BA_VRP",
        "instance_count": len(manifest_entries),
        "cohorts": cohorts_summary,
        "splits": splits_summary,
        "witness_file": witness_path.name,
        "witness_sha256": _sha256_bytes(witness_bytes),
        "features_file": "../results/instance_features.csv",
        "features_sha256": _sha256_bytes(features_bytes),
        "instances": manifest_entries,
    }
    (DATA_DIR / "manifest.json").write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
    )

    deltas = [r["delta_late_minus_early"] for r in feature_rows]
    n_tradeoff = sum(1 for r in feature_rows if r["pareto_witness_count"] >= 2)
    summary_md = [
        "# Pure Fixed-Station BA-VRP Benchmark Suite Summary (`M = 56`)",
        "",
        "- **Scope:** Pure Fixed-Station BA-VRP (`y_bar_w` exogenous, **ZERO LRP** `y_w` or `f_w` terms).",
        "- **Constraints:** Full 9 operational & biosecurity groups (`G1`–`G9`).",
        "- **Objectives:** Minimize `(Z_cost, Omega_defuzz)`.",
        "- **Uncertainty Pipeline:** Fuzzy-In (`SVNS -> TFN` propagated end-to-end) / Defuzzify-Last (`U_{0.80}(Omega_tilde)`).",
        "",
        "## Cohort & Split Summary",
        "",
        f"- **Total instances:** `{len(manifest_entries)}` (`canonical_n12`: `{cohorts_summary['canonical_n12']}`, `n12`: `{cohorts_summary['n12']}`, `n25`: `{cohorts_summary['n25']}`, `n50`: `{cohorts_summary['n50']}`)",
        f"- **Disjoint splits:** `reference={splits_summary['reference']}`, `train={splits_summary['train']}`, `val={splits_summary['val']}`, `test={splits_summary['test']}`",
        f"- **Baseline witness validation (`eps = 50.0`, Late-Defuzzification):** `{sum(1 for e in manifest_entries if e['witness_validation']['feasible'])}/{len(manifest_entries)}` feasible (`100%`)",
        f"- **Instances with >= 2 non-dominated witness Pareto points:** `{n_tradeoff}/{len(manifest_entries)}`",
        f"- **Early-vs-Late Defuzzification gap (`Omega_late - Omega_early` at `alpha = 0.80`):** mean `{statistics.mean(deltas):+.4f}`, range `[{min(deltas):+.4f}, {max(deltas):+.4f}]`",
        "",
        "Generated by `generate_benchmark.py` (`python3 generate_benchmark.py`).",
    ]
    (RESULTS_DIR / "BENCHMARK_SUMMARY.md").write_text(
        "\n".join(summary_md) + "\n", encoding="utf-8"
    )
    print(f"\nGenerated {len(manifest_entries)}/56 validated Pure Fixed-Station BA-VRP instances.")


if __name__ == "__main__":
    main()
