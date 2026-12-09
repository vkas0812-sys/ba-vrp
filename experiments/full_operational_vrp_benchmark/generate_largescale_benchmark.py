#!/usr/bin/env python3
"""Deterministic Generator for the 50-Instance Large-Scale Multi-Depot Pure BA-VRP Suite (n = 100..400).

Strict Pure VRP Scope (`y_bar_w` Exogenous, ZERO LRP):
  - Fixed exogenous active wash stations `active_stations` and `y_bar` (NO `f_w * y_w` cost).
  - Identical `schema_version = 2.0.0-pure-vrp`, FULL 9 constraint groups (G1-G9),
    Bi-Objective (Z_cost, Omega_defuzz), and Fuzzy-In / Defuzzify-Last pipeline.

Cohorts (50 total):
  - n100 (14): vrp9_n100_01..14 (3 train, 3 val, 8 test | 4 depots, 14 WS / 7..9 active, 6 zones, 28 trucks)
  - n200 (14): vrp9_n200_01..14 (3 train, 3 val, 8 test | 4 depots, 18 WS / 9..11 active, 6 zones, 54 trucks)
  - n300 (12): vrp9_n300_01..12 (2 train, 2 val, 8 test | 5 depots, 22 WS / 11..13 active, 9 zones, 80 trucks)
  - n400 (10): vrp9_n400_01..10 (2 train, 2 val, 6 test | 5 depots, 26 WS / 13..15 active, 9 zones, 106 trucks)

Disjoint Splits: 10 train / 10 val / 30 test.

Outputs under experiments/full_operational_vrp_benchmark/:
  - data_largescale/<instance_id>.json
  - data_largescale/witnesses_largescale.json
  - data_largescale/manifest_largescale.json
  - results/largescale_instance_features.csv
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
DATA_LS_DIR = HERE / "data_largescale"
RESULTS_DIR = HERE / "results"
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from fuzzy_late_engine import (  # noqa: E402
    TFN,
    build_fuzzy_risk_profile,
    defuzzify_tfn,
    make_svns_fuzzy_spec,
)
from generate_benchmark import (  # noqa: E402
    VEHICLE_SPECS,
    _build_fleet,
    _dist,
    _sha256_bytes,
    _simulate_trip_late,
    build_pure_vrp_witness,
)
from validator import (  # noqa: E402
    compare_early_vs_late_defuzz,
    extract_pareto_front,
    validate_pure_vrp_solution,
)

LARGESCALE_GENERATOR_VERSION = "2.1.0-pure-vrp-largescale"


def _build_largescale_configs() -> list[dict[str, Any]]:
    layouts = ("uniform", "clustered", "mixed")
    regimes = ("consensus_low_spread", "moderate_epistemic", "high_conflict_svns")
    configs: list[dict[str, Any]] = []

    for idx in range(1, 15):
        split = "train" if idx <= 3 else ("val" if idx <= 6 else "test")
        configs.append(
            {
                "id": f"vrp9_n100_{idx:02d}",
                "cohort": "n100",
                "split": split,
                "layout": layouts[(idx - 1) % 3],
                "fuzzy_regime": regimes[(idx - 1) % 3],
                "seed": 6100 + idx,
                "n_depots": 4,
                "n_farms": 100,
                "n_ws": 14,
                "n_active_ws": 7 + ((idx - 1) % 3),
                "n_zones": 6,
                "fleet": (10, 11, 7),
            }
        )

    for idx in range(1, 15):
        split = "train" if idx <= 3 else ("val" if idx <= 6 else "test")
        configs.append(
            {
                "id": f"vrp9_n200_{idx:02d}",
                "cohort": "n200",
                "split": split,
                "layout": layouts[(idx - 1) % 3],
                "fuzzy_regime": regimes[(idx - 1) % 3],
                "seed": 6200 + idx,
                "n_depots": 4,
                "n_farms": 200,
                "n_ws": 18,
                "n_active_ws": 9 + ((idx - 1) % 3),
                "n_zones": 6,
                "fleet": (20, 20, 14),
            }
        )

    for idx in range(1, 13):
        split = "train" if idx <= 2 else ("val" if idx <= 4 else "test")
        configs.append(
            {
                "id": f"vrp9_n300_{idx:02d}",
                "cohort": "n300",
                "split": split,
                "layout": layouts[(idx - 1) % 3],
                "fuzzy_regime": regimes[(idx - 1) % 3],
                "seed": 6300 + idx,
                "n_depots": 5,
                "n_farms": 300,
                "n_ws": 22,
                "n_active_ws": 11 + ((idx - 1) % 3),
                "n_zones": 9,
                "fleet": (30, 30, 20),
            }
        )

    for idx in range(1, 11):
        split = "train" if idx <= 2 else ("val" if idx <= 4 else "test")
        configs.append(
            {
                "id": f"vrp9_n400_{idx:02d}",
                "cohort": "n400",
                "split": split,
                "layout": layouts[(idx - 1) % 3],
                "fuzzy_regime": regimes[(idx - 1) % 3],
                "seed": 6400 + idx,
                "n_depots": 5,
                "n_farms": 400,
                "n_ws": 26,
                "n_active_ws": 13 + ((idx - 1) % 3),
                "n_zones": 9,
                "fleet": (40, 40, 26),
            }
        )

    assert len(configs) == 50
    assert sum(1 for c in configs if c["split"] == "train") == 10
    assert sum(1 for c in configs if c["split"] == "val") == 10
    assert sum(1 for c in configs if c["split"] == "test") == 30
    return configs


LARGESCALE_CONFIGS = _build_largescale_configs()


def _zone_of_point_ls(x: float, y: float, n_zones: int) -> int:
    col = 0 if x < 34.0 else (1 if x < 67.0 else 2)
    if n_zones == 6:
        row = 0 if y < 50.0 else 1
        return 3 * row + col
    if n_zones == 9:
        row = 0 if y < 34.0 else (1 if y < 67.0 else 2)
        return 3 * row + col
    raise ValueError(f"Unsupported n_zones={n_zones}")


def generate_largescale_instance(cfg: dict[str, Any]) -> dict[str, Any]:
    """Generate a deterministic Multi-Depot Pure BA-VRP instance for n = 100..400."""
    rng = random.Random(cfg["seed"])
    n_depots = int(cfg["n_depots"])
    n_farms = int(cfg["n_farms"])
    n_ws = int(cfg["n_ws"])
    n_active_ws = int(cfg["n_active_ws"])
    n_zones = int(cfg["n_zones"])

    depots = list(range(0, n_depots))
    farms = list(range(n_depots, n_depots + n_farms))
    wash_stations = list(range(n_depots + n_farms, n_depots + n_farms + n_ws))

    if n_depots == 4:
        depot_coords = [(18, 25), (82, 25), (18, 75), (82, 75)]
    elif n_depots == 5:
        depot_coords = [(18, 18), (82, 18), (50, 50), (18, 82), (82, 82)]
    else:
        raise ValueError(f"Unsupported n_depots={n_depots}")

    coords: dict[str, list[int]] = {}
    used_xy: set[tuple[int, int]] = set()
    for d, (dx, dy) in zip(depots, depot_coords):
        coords[str(d)] = [dx, dy]
        used_xy.add((dx, dy))

    layout = cfg["layout"]
    if layout == "clustered":
        off_centers = [(48, 28), (52, 72)] if n_depots == 4 else [(50, 20), (20, 50), (80, 50), (50, 80)]
        cluster_centers = list(depot_coords) + [
            (
                max(14, min(86, cx + rng.randint(-6, 6))),
                max(14, min(86, cy + rng.randint(-6, 6))),
            )
            for cx, cy in off_centers
        ]
    else:
        cluster_centers = []

    for f in farms:
        placed = False
        for attempt in range(800):
            if layout == "mixed":
                if f % 3 == 0:
                    ax, ay = depot_coords[f % n_depots]
                    x = max(8, min(92, ax + rng.randint(-22, 22)))
                    y = max(8, min(92, ay + rng.randint(-22, 22)))
                else:
                    x = rng.randint(8, 92)
                    y = rng.randint(8, 92)
            elif layout == "uniform":
                x = rng.randint(8, 92)
                y = rng.randint(8, 92)
            elif layout == "clustered":
                cx, cy = cluster_centers[f % len(cluster_centers)]
                rad = 14 if attempt < 400 else 24
                x = max(8, min(92, cx + rng.randint(-rad, rad)))
                y = max(8, min(92, cy + rng.randint(-rad, rad)))
            else:
                raise ValueError(f"Unsupported layout={layout!r}")
            if (x, y) not in used_xy:
                used_xy.add((x, y))
                coords[str(f)] = [x, y]
                placed = True
                break
        if not placed:
            raise RuntimeError(f"Failed farm placement on {cfg['id']}")

    # Rich corridor targets distributed across zones for up to 26 total wash stations
    corridor_targets = [
        (50, 22), (50, 78), (22, 50), (78, 50), (36, 36), (64, 36),
        (36, 64), (64, 64), (48, 48), (24, 34), (76, 34), (24, 66),
        (76, 66), (50, 36), (50, 64), (30, 20), (70, 20), (30, 80),
        (70, 80), (14, 52), (86, 52), (42, 16), (58, 84), (16, 38),
    ]
    for idx, w in enumerate(wash_stations):
        if idx < n_depots:
            bx, by = depot_coords[idx]
            dep_z = _zone_of_point_ls(bx, by, n_zones)
            placed_ws = False
            for _ in range(300):
                x = max(10, min(90, bx + rng.randint(-6, 6)))
                y = max(10, min(90, by + rng.randint(-6, 6)))
                if _zone_of_point_ls(x, y, n_zones) == dep_z and (x, y) not in used_xy:
                    used_xy.add((x, y))
                    coords[str(w)] = [x, y]
                    placed_ws = True
                    break
            if not placed_ws:
                raise RuntimeError(f"Failed depot-zone wash placement in {cfg['id']}")
        else:
            tx, ty = corridor_targets[(idx - n_depots) % len(corridor_targets)]
            placed_ws = False
            for attempt in range(500):
                rad = 4 if attempt < 250 else 10
                x = max(10, min(90, tx + rng.randint(-rad, rad)))
                y = max(10, min(90, ty + rng.randint(-rad, rad)))
                if (x, y) not in used_xy:
                    used_xy.add((x, y))
                    coords[str(w)] = [x, y]
                    placed_ws = True
                    break
            if not placed_ws:
                raise RuntimeError(f"Failed corridor wash placement in {cfg['id']}")

    zones = {nid: _zone_of_point_ls(xy[0], xy[1], n_zones) for nid, xy in coords.items()}
    high_density_zones = [1, 4] if n_zones == 6 else [1, 4, 7]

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

    active_stations = sorted(wash_stations[:n_active_ws])
    y_bar = {str(w): (1 if w in active_stations else 0) for w in wash_stations}
    ws_cap = max(6, math.ceil((n_high + n_farms // 2) / len(active_stations)))
    vehicles = _build_fleet(n_depots, depots, cfg["fleet"])

    return {
        "schema_version": "2.0.0-pure-vrp",
        "generator_version": LARGESCALE_GENERATOR_VERSION,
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


def main() -> None:
    DATA_LS_DIR.mkdir(parents=True, exist_ok=True)
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)

    manifest_entries: list[dict[str, Any]] = []
    witnesses: dict[str, Any] = {}
    feature_rows: list[dict[str, Any]] = []

    for cfg in LARGESCALE_CONFIGS:
        inst = generate_largescale_instance(cfg)

        w_cost = build_pure_vrp_witness(
            inst, eps=50.0, prefer_washed_clean_return=False, alpha=0.80, defuzz_method="right_alpha_cut"
        )
        rep_cost = validate_pure_vrp_solution(
            inst, w_cost, eps=50.0, alpha=0.80, defuzz_method="right_alpha_cut", defuzz_timing="late"
        )
        if not rep_cost.feasible:
            raise RuntimeError(f"Primary witness invalid on {inst['instance_id']}: {rep_cost.violations}")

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

        out_path = DATA_LS_DIR / f"{inst['instance_id']}.json"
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
            f"[OK] {inst['instance_id']:14s} | {inst['cohort']:4s} {inst['split']:5s} "
            f"| cost={rep_cost.total_cost:8.1f} Omega_late={rep_cost.omega_defuzz:5.2f} "
            f"(d_EL={audit_el['delta_late_minus_early']:+.4f}) pareto_pts={len(pareto_front)}"
        )

    witness_path = DATA_LS_DIR / "witnesses_largescale.json"
    witness_bytes = (json.dumps(witnesses, indent=2) + "\n").encode("utf-8")
    witness_path.write_bytes(witness_bytes)

    features_path = RESULTS_DIR / "largescale_instance_features.csv"
    fieldnames = list(feature_rows[0].keys())
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=fieldnames, lineterminator="\n")
    writer.writeheader()
    writer.writerows(feature_rows)
    features_bytes = buf.getvalue().encode("utf-8")
    features_path.write_bytes(features_bytes)

    cohorts_summary = {
        c: sum(1 for e in manifest_entries if e["cohort"] == c)
        for c in ("n100", "n200", "n300", "n400")
    }
    splits_summary = {
        s: sum(1 for e in manifest_entries if e["split"] == s)
        for s in ("train", "val", "test")
    }
    manifest = {
        "schema_version": "2.0.0-pure-vrp",
        "suite_name": "bavrp-pure-vrp-largescale-9c-late-defuzz-m50",
        "generator_version": LARGESCALE_GENERATOR_VERSION,
        "problem_type": "FIXED_STATION_PURE_BA_VRP",
        "instance_count": len(manifest_entries),
        "cohorts": cohorts_summary,
        "splits": splits_summary,
        "witness_file": witness_path.name,
        "witness_sha256": _sha256_bytes(witness_bytes),
        "features_file": "../results/largescale_instance_features.csv",
        "features_sha256": _sha256_bytes(features_bytes),
        "instances": manifest_entries,
    }
    (DATA_LS_DIR / "manifest_largescale.json").write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
    )
    deltas = [r["delta_late_minus_early"] for r in feature_rows]
    print(
        f"\nGenerated {len(manifest_entries)}/50 large-scale Pure BA-VRP instances "
        f"(mean delta_EL={statistics.mean(deltas):+.4f})."
    )


if __name__ == "__main__":
    main()
