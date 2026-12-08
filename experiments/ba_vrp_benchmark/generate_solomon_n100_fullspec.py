#!/usr/bin/env python3
"""Full Solomon n=100 9-Constraint Fixed-Station BA-VRP Benchmark Suite Generator.

Generates 6 deterministic, SHA-256-verified Full Solomon n=100 instances (C101, C201, R101,
R201, RC101, RC201) from SINTEF Solomon 100 source files, embedding ALL 9 Chapter 4.4
operational constraint groups (G1-G9) strictly under the Fixed-Station BA-VRP scope
(y_w = y_bar_w exogenous, c_fac = 0, zero endogenous LRP opening variables):

  - G1: 10 candidate corridor C&D stations with 8 pre-activated (y_bar_w = 1) and 2 inactive
        (y_bar_w = 0), daily slot cap ws_cap = 8, wash_cost = 30, wash_time = 20.
  - G2: 3-tier farm biosecurity stratification (Low/Med/High) with laya & notebook_baseline
        SVNS->TFN->right alpha-cut (alpha=0.80) vectors + Table 4.4 TFN triples (L, M, R).
  - G3: Continuous contamination memory rho in [0,1] (s_clean=0.15, lambda=0.005, dH=0.255)
        and hard dirty-depot blocking z in {0,1} for High-risk farms.
  - G4: 2-compartment demands (q_piglet + q_adult = exact SINTEF demand) & per-class caps.
  - G5: Exact SINTEF farm time windows [a_i, b_i] & service_time preserved untouched;
        shift horizon H guarantees single-farm biosecure wash-detour feasibility for all 100 farms.
  - G6: 4 geographic biosecurity zones (quadrants around depot), C_max_cross = 2 per route.
  - G7: 3 heterogeneous truck classes (Small 2t / Medium 4t / Large 6t) & rural road-access
        restricted farms V_small (accessible only by Class 0 Small trucks; 100% feasible).
  - G8: Physical fleet size caps |K_t| per class + multi-trip scheduling (max 5 trips/truck,
        inter-trip depot reload buffer t_reload = 30 min).
  - G9: Exact single-visit farm coverage and flow conservation across all n = 100 farms.

Outputs:
  - data/solomon_n100_fullspec_suite/<instance_id>.json  (6 self-contained instances)
  - data/solomon_n100_fullspec_suite/manifest.json       (versioned SHA-256 manifest)
"""
from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path
import numpy as np

from generate_scaling_instances import (
    LAMBDA,
    MEMORY_SCENARIOS,
    WASH_COST,
    WASH_TIME,
    sha256_file,
)
from generate_vrp_large_n55_instances import SOLOMON_DIR, SOLOMON_FAMILIES


def parse_solomon_full_tw_txt(path: Path) -> dict:
    """Parse all 7 SINTEF Solomon 100 columns (id, x, y, demand, ready, due, service)."""
    lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    name = lines[0].strip()
    cust_start = None
    for idx, ln in enumerate(lines):
        if ln.strip().upper().startswith("CUST NO"):
            cust_start = idx + 1
            break
    if cust_start is None:
        raise ValueError(f"Could not locate CUSTOMER table in {path}")
    nodes: dict[int, dict] = {}
    for ln in lines[cust_start:]:
        parts = ln.split()
        if len(parts) < 7:
            continue
        cid = int(parts[0])
        nodes[cid] = {
            "x": int(round(float(parts[1]))),
            "y": int(round(float(parts[2]))),
            "demand": int(round(float(parts[3]))),
            "ready": int(round(float(parts[4]))),
            "due": int(round(float(parts[5]))),
            "service": int(round(float(parts[6]))),
        }
    assert 0 in nodes and len(nodes) >= 101, f"Incomplete Solomon file {path}: {len(nodes)} rows"
    return {"source_name": name, "nodes": nodes, "source_sha256": sha256_file(path)}

HERE = Path(__file__).resolve().parent
FULLSPEC_DIR = HERE / "data" / "solomon_n100_fullspec_suite"
GENERATOR_VERSION = "1.0.0"

# Canonical Table 4.4 TFN triples (L, M, R) preserved for R4.3 ex-post TFN spread auditing
TFN_TABLE_4_4 = {
    "s": {"high": [0.60, 0.70, 0.90], "med": [0.20, 0.30, 0.45], "low": [0.15, 0.25, 0.40]},
    "g": {"high": [0.70, 0.85, 0.95], "med": [0.35, 0.48, 0.60], "low": [0.18, 0.28, 0.40]},
    "sus": {"high": [0.80, 0.90, 0.98], "med": [0.50, 0.62, 0.75], "low": [0.30, 0.42, 0.55]},
    "dH": [0.15, 0.25, 0.35],
    "sc": 0.150,
}

# Heterogeneous 3-class fleet (G4, G7, G8): Small (2t), Medium (4t), Large (6t)
# Small trucks can access V_small; Medium & Large trucks cannot access V_small.
TRUCK_CLASSES = [
    {
        "class_id": 0,
        "name": "Small_2t",
        "cap_total": 60,
        "cap_piglet": 40,
        "cap_adult": 40,
        "can_access_small": True,
        "fixed_cost": 0,
        "count": 14,
        "max_trips": 5,
    },
    {
        "class_id": 1,
        "name": "Medium_4t",
        "cap_total": 120,
        "cap_piglet": 80,
        "cap_adult": 80,
        "can_access_small": False,
        "fixed_cost": 0,
        "count": 14,
        "max_trips": 5,
    },
    {
        "class_id": 2,
        "name": "Large_6t",
        "cap_total": 200,
        "cap_piglet": 130,
        "cap_adult": 130,
        "can_access_small": False,
        "fixed_cost": 0,
        "count": 10,
        "max_trips": 5,
    },
]

N_FARMS = 100
N_WS_CANDIDATES = 10
N_WS_ACTIVE = 8
WS_CAP = 8
MAX_WASHES_PER_ROUTE = 2
C_MAX_CROSS = 2
T_RELOAD = 30


def _corridor_wash_coords(
    dep_xy: tuple[float, float],
    farm_coords: dict[int, tuple[float, float]],
    n_ws: int,
) -> list[tuple[int, int]]:
    dx, dy = dep_xy
    xs = [c[0] for c in farm_coords.values()]
    ys = [c[1] for c in farm_coords.values()]
    rx = max(12.0, 0.42 * (max(xs) - min(xs)))
    ry = max(12.0, 0.42 * (max(ys) - min(ys)))
    pts: list[tuple[int, int]] = []
    # Inner ring (4 stations) + outer ring (6 stations) for corridor coverage
    for k in range(n_ws):
        if k < 4:
            ang = 2.0 * math.pi * k / 4.0 + math.pi / 4.0
            rad = 0.45
        else:
            ang = 2.0 * math.pi * (k - 4) / (n_ws - 4) + math.pi / 12.0
            rad = 0.85
        wx = int(round(dx + rad * rx * math.cos(ang)))
        wy = int(round(dy + rad * ry * math.sin(ang)))
        pts.append((wx, wy))
    return pts


def build_solomon_n100_fullspec_instance(
    fam_code: str,
    filename: str,
    structure: str,
    seed: int,
) -> dict:
    parsed = parse_solomon_full_tw_txt(SOLOMON_DIR / filename)
    nodes = parsed["nodes"]
    dep = nodes[0]
    dep_xy = (float(dep["x"]), float(dep["y"]))
    dep_due_orig = int(dep["due"])

    coords: dict[int, tuple[int, int]] = {0: (int(dep["x"]), int(dep["y"]))}
    demands = [0] * (1 + N_FARMS + N_WS_CANDIDATES)
    q_piglet = [0] * (1 + N_FARMS + N_WS_CANDIDATES)
    q_adult = [0] * (1 + N_FARMS + N_WS_CANDIDATES)
    tw_ready = [0] * (1 + N_FARMS + N_WS_CANDIDATES)
    tw_due = [0] * (1 + N_FARMS + N_WS_CANDIDATES)
    service_time = [0] * (1 + N_FARMS + N_WS_CANDIDATES)
    zones = [-1] * (1 + N_FARMS + N_WS_CANDIDATES)  # -1 = depot / neutral wash corridor

    farm_xy: dict[int, tuple[float, float]] = {}
    for f in range(1, N_FARMS + 1):
        nd = nodes[f]
        fx, fy = int(nd["x"]), int(nd["y"])
        coords[f] = (fx, fy)
        farm_xy[f] = (float(fx), float(fy))
        q = max(1, int(nd["demand"]))
        demands[f] = q
        # Deterministic 2-compartment split (G4): q_piglet + q_adult == exact SINTEF demand
        # Guarantee both compartments stay <= Small_2t compartment cap (40) for V_small farms
        if f % 2 == 1:
            qp = min(40, int(math.ceil(0.55 * q)))
            qa = q - qp
            if qa > 40:
                qa = 40
                qp = q - qa
        else:
            qa = min(40, int(math.ceil(0.55 * q)))
            qp = q - qa
            if qp > 40:
                qp = 40
                qa = q - qp
        q_piglet[f] = qp
        q_adult[f] = qa
        tw_ready[f] = int(nd["ready"])
        tw_due[f] = int(nd["due"])
        service_time[f] = int(nd["service"])
        # G6: 4 geographic biosecurity zones by quadrant around depot
        z_x = 1 if fx >= dep_xy[0] else 0
        z_y = 1 if fy >= dep_xy[1] else 0
        zones[f] = 2 * z_y + z_x

    # Place 10 corridor wash stations (8 active y_bar_w=1, 2 inactive y_bar_w=0)
    ws_pts = _corridor_wash_coords(dep_xy, farm_xy, N_WS_CANDIDATES)
    for idx, (wx, wy) in enumerate(ws_pts):
        wid = N_FARMS + 1 + idx
        coords[wid] = (wx, wy)
        service_time[wid] = WASH_TIME
        tw_ready[wid] = 0
        tw_due[wid] = 10**6  # adjusted to final horizon H below

    nn = 1 + N_FARMS + N_WS_CANDIDATES
    active_ws = list(range(N_FARMS + 1, N_FARMS + 1 + N_WS_ACTIVE))
    inactive_ws = list(range(N_FARMS + 1 + N_WS_ACTIVE, nn))
    y_bar = {str(w): (1 if w in active_ws else 0) for w in range(N_FARMS + 1, nn)}

    # Deterministic 3-tier farm biosecurity stratification (~25% High, ~30% Med, ~45% Low)
    rng = np.random.default_rng(seed)
    perm = rng.permutation(np.arange(1, N_FARMS + 1)).tolist()
    n_high = 25
    n_med = 30
    high_farms = sorted(perm[:n_high])
    med_farms = sorted(perm[n_high : n_high + n_med])
    low_farms = sorted(perm[n_high + n_med :])
    high_set = set(high_farms)
    med_set = set(med_farms)

    # G7: Rural road-access restricted farms V_small (20 farms strictly feasible for Small_2t)
    small_candidates = [
        f
        for f in range(1, N_FARMS + 1)
        if demands[f] <= 55 and q_piglet[f] <= 40 and q_adult[f] <= 40
    ]
    rng_acc = np.random.default_rng(seed + 777)
    v_small = sorted(rng_acc.choice(small_candidates, size=min(20, len(small_candidates)), replace=False).tolist())

    # Exact Euclidean distance matrix
    def dist_int(a: int, b: int) -> int:
        if a == b:
            return 0
        return int(math.hypot(coords[a][0] - coords[b][0], coords[a][1] - coords[b][1]))

    # G5: Preserve exact SINTEF farm [a_i, b_i] & service_time; calibrate shift horizon H so
    # every single farm (including late high-risk farms requiring mandatory wash detour) is feasible.
    min_req_h = dep_due_orig
    for f in range(1, N_FARMS + 1):
        arr_f = max(dist_int(0, f), tw_ready[f])
        if arr_f > tw_due[f]:
            raise RuntimeError(f"SINTEF farm {f} unreachable from depot in {filename}")
        fin_f = arr_f + service_time[f]
        if f in high_set:
            best_ret = min(fin_f + dist_int(f, w) + WASH_TIME + dist_int(w, 0) for w in active_ws)
            min_req_h = max(min_req_h, best_ret + 10)
        else:
            min_req_h = max(min_req_h, fin_f + dist_int(f, 0) + 5)

    hor = int(min_req_h)
    tw_ready[0] = 0
    tw_due[0] = hor
    for w in range(N_FARMS + 1, nn):
        tw_due[w] = hor

    # Build SVNS->TFN->right alpha-cut scenarios
    scenarios: dict[str, dict] = {}
    for sc_name, sc_cfg in MEMORY_SCENARIOS.items():
        S_vec = [0.0] * nn
        GS_vec = [0.0] * nn
        for f in range(1, N_FARMS + 1):
            cat = "high" if f in high_set else ("med" if f in med_set else "low")
            S_vec[f] = float(sc_cfg["S"][cat])
            GS_vec[f] = float(sc_cfg["GS"][cat])
        scenarios[sc_name] = {
            "S": S_vec,
            "GS": GS_vec,
            "sc": float(sc_cfg["sc"]),
            "dH": float(sc_cfg["dH"]),
        }

    inst_id = f"sol_{fam_code}_n100_fullspec"
    return {
        "instance_id": inst_id,
        "cohort": "solomon_n100_fullspec",
        "source_benchmark": f"SINTEF Solomon 100 ({parsed['source_name']})",
        "structure": structure,
        "scope": "Fixed-Station Full-Spec BA-VRP (y_w = y_bar_w, c_fac = 0, G1-G9)",
        "generator_version": GENERATOR_VERSION,
        "seed": seed,
        "n_farms": N_FARMS,
        "n_ws": N_WS_CANDIDATES,
        "nn": nn,
        "hor": hor,
        "dep_due_original": dep_due_orig,
        "ws_cap": WS_CAP,
        "max_washes_per_route": MAX_WASHES_PER_ROUTE,
        "lambda_decay": LAMBDA,
        "wash_cost": WASH_COST,
        "wash_time": WASH_TIME,
        "c_fac": 0.0,
        "c_max_cross": C_MAX_CROSS,
        "t_reload": T_RELOAD,
        "active_wash_stations": active_ws,
        "inactive_wash_stations": inactive_ws,
        "y_bar": y_bar,
        "truck_classes": TRUCK_CLASSES,
        "v_small": v_small,
        "high_farms": high_farms,
        "med_farms": med_farms,
        "low_farms": low_farms,
        "zones": zones,
        "coords": {str(k): [v[0], v[1]] for k, v in coords.items()},
        "demands": demands,
        "q_piglet": q_piglet,
        "q_adult": q_adult,
        "tw_ready": tw_ready,
        "tw_due": tw_due,
        "service_time": service_time,
        "scenarios": scenarios,
        "tfn_table_4_4": TFN_TABLE_4_4,
    }


def main() -> None:
    FULLSPEC_DIR.mkdir(parents=True, exist_ok=True)
    manifest_entries = []
    for idx, (fam_code, fname, structure) in enumerate(SOLOMON_FAMILIES):
        seed = 2026100 + idx
        inst = build_solomon_n100_fullspec_instance(fam_code, fname, structure, seed)
        out_path = FULLSPEC_DIR / f"{inst['instance_id']}.json"
        out_path.write_text(json.dumps(inst, indent=2) + "\n", encoding="utf-8")
        manifest_entries.append({
            "instance_id": inst["instance_id"],
            "source_file": fname,
            "n_farms": inst["n_farms"],
            "n_ws_active": len(inst["active_wash_stations"]),
            "n_ws_inactive": len(inst["inactive_wash_stations"]),
            "n_v_small": len(inst["v_small"]),
            "hor": inst["hor"],
            "dep_due_original": inst["dep_due_original"],
            "sha256": sha256_file(out_path),
        })
        print(
            f"Generated {inst['instance_id']:24s} | n=100 | active_ws=8/10 | "
            f"V_small={len(inst['v_small']):2d} | H={inst['hor']:4d} (orig {inst['dep_due_original']:4d})"
        )

    manifest = {
        "suite": "Full Solomon n=100 9-Constraint Fixed-Station BA-VRP (G1-G9)",
        "generator_version": GENERATOR_VERSION,
        "n_instances": len(manifest_entries),
        "instances": manifest_entries,
    }
    manifest_path = FULLSPEC_DIR / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote manifest: {manifest_path}")


if __name__ == "__main__":
    main()
