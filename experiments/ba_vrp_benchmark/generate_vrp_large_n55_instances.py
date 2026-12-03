#!/usr/bin/env python3
"""Solomon-Derived Large-Scale Fixed-Station BA-VRP Suite Generator (n = 35, 55 Farms).

Mirrors Section 6 of Key Paper [26] (Wang et al., 2023, Expert Systems with Applications 234, 121035)
for Fixed-Station Biosecurity-Aware Vehicle Routing (y_w = y_bar, zero facility-opening variables):

  - Cohort n35 (6 instances: sol_c1_n35 .. sol_rc2_n35):
      35 farms (Solomon customers 1..35) + 4 pre-activated strategic C&D wash stations (out of 8
      corridor candidates); CAP=120, NVEH=15, WS_CAP=4, HOR=850.
  - Cohort n55 (6 instances: sol_c1_n55 .. sol_rc2_n55):
      55 farms (Solomon customers 1..55, matching Wang et al. 2023 n=55 scale) + 6 pre-activated
      strategic C&D wash stations (out of 10 corridor candidates); CAP=140, NVEH=22, WS_CAP=4, HOR=900.

Outputs:
  - data/vrp_large_n55_suite/<instance_id>.json  (12 self-contained fixed-station instance files)
  - data/vrp_large_n55_suite/manifest.json       (versioned manifest + SHA-256 checksums)
"""
from __future__ import annotations

import json
import math
from pathlib import Path
import numpy as np

from generate_scaling_instances import (
    LAMBDA,
    MEMORY_SCENARIOS,
    SERVICE_TIME,
    STATIC_DELTA_H,
    STATIC_PARAMS,
    STATIC_S_CLEAN,
    WASH_COST,
    WASH_TIME,
    sha256_file,
)

HERE = Path(__file__).resolve().parent
SOLOMON_DIR = HERE / "data" / "solomon_100"
LARGE_SUITE_DIR = HERE / "data" / "vrp_large_n55_suite"
LARGE_GENERATOR_VERSION = "1.0.0"

SOLOMON_FAMILIES = [
    ("c1", "C101.txt", "solomon_clustered_c1"),
    ("c2", "C201.txt", "solomon_clustered_c2"),
    ("r1", "R101.txt", "solomon_random_r1"),
    ("r2", "R201.txt", "solomon_random_r2"),
    ("rc1", "RC101.txt", "solomon_mixed_rc1"),
    ("rc2", "RC201.txt", "solomon_mixed_rc2"),
]


def parse_solomon_txt(path: Path) -> dict:
    """Parse a standard 100-customer Solomon .txt file (0 = depot, 1..100 = customers)."""
    lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    name = lines[0].strip()
    cap_orig = 200
    cust_start = None
    for idx, ln in enumerate(lines):
        up = ln.strip().upper()
        if up.startswith("NUMBER") and "CAPACITY" in up:
            parts = lines[idx + 1].split()
            if len(parts) >= 2:
                cap_orig = int(parts[1])
        if up.startswith("CUST NO"):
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
            "coord": [int(round(float(parts[1]))), int(round(float(parts[2])))],
            "demand": int(round(float(parts[3]))),
        }
    assert 0 in nodes and len(nodes) >= 101, f"Incomplete Solomon file {path}: {len(nodes)} rows"
    return {
        "name": name,
        "orig_cap": cap_orig,
        "nodes": nodes,
        "source_sha256": sha256_file(path),
    }


def select_solomon_wash_stations(
    depot: list[int],
    farm_coords: list[list[int]],
    candidate_pool: list[list[int]],
    high_indices_0based: list[int],
    n_ws: int,
) -> list[list[int]]:
    """Deterministically select n_ws wash station coordinates from remaining Solomon nodes."""
    occupied = {(depot[0], depot[1])} | {(c[0], c[1]) for c in farm_coords}
    avail = []
    seen_cand = set()
    for c in candidate_pool:
        pt = (c[0], c[1])
        if pt not in occupied and pt not in seen_cand:
            seen_cand.add(pt)
            avail.append(c)
    if len(avail) < n_ws:
        raise ValueError(f"Need {n_ws} distinct candidate Solomon stations, found {len(avail)}")

    dep = np.array(depot, dtype=float)
    f_pts = np.array(farm_coords, dtype=float)
    high_pts = f_pts[high_indices_0based]
    c_pts = np.array(avail, dtype=float)

    chosen_idx: list[int] = []

    t1 = 0.45 * dep + 0.55 * high_pts.mean(axis=0)
    d1 = np.linalg.norm(c_pts - t1[None, :], axis=1)
    chosen_idx.append(int(np.argmin(d1)))

    t2 = 0.40 * dep + 0.60 * f_pts.mean(axis=0)
    d2 = np.linalg.norm(c_pts - t2[None, :], axis=1)
    d2[chosen_idx[0]] = np.inf
    chosen_idx.append(int(np.argmin(d2)))

    while len(chosen_idx) < n_ws:
        refs = [dep] + [c_pts[i] for i in chosen_idx]
        min_d = np.min([np.linalg.norm(c_pts - r[None, :], axis=1) for r in refs], axis=0)
        for i in chosen_idx:
            min_d[i] = -1.0
        chosen_idx.append(int(np.argmax(min_d)))

    return [avail[i] for i in chosen_idx]


def build_solomon_bavrp_instance(
    instance_id: str,
    cohort: str,
    geometry_kind: str,
    seed: int,
    parsed_sol: dict,
    sol_filename: str,
    n_farms: int,
    n_ws: int,
    n_active_ws: int,
    cap: int,
    nveh: int,
    ws_cap: int,
    hor: int,
    n_high: int,
    n_med: int,
) -> dict:
    """Build a self-contained Fixed-Station BA-VRP instance from parsed Solomon customer records."""
    depot_coord = parsed_sol["nodes"][0]["coord"]
    farm_coords = [parsed_sol["nodes"][i]["coord"] for i in range(1, n_farms + 1)]
    farm_demands = [max(5, int(parsed_sol["nodes"][i]["demand"])) for i in range(1, n_farms + 1)]
    cand_pool = [parsed_sol["nodes"][i]["coord"] for i in range(n_farms + 1, 101)]

    nn = 1 + n_farms + n_ws
    rng = np.random.default_rng(seed)
    perm = rng.permutation(n_farms)
    high_0 = sorted(int(i) for i in perm[:n_high])
    med_0 = sorted(int(i) for i in perm[n_high:n_high + n_med])
    low_0 = sorted(int(i) for i in perm[n_high + n_med:])

    high_farms = [i + 1 for i in high_0]
    med_farms = [i + 1 for i in med_0]
    low_farms = [i + 1 for i in low_0]

    ws_coords = select_solomon_wash_stations(depot_coord, farm_coords, cand_pool, high_0, n_ws)

    coords: dict[str, list[int]] = {"0": depot_coord}
    for i, c in enumerate(farm_coords, start=1):
        coords[str(i)] = c
    for s, c in enumerate(ws_coords, start=n_farms + 1):
        coords[str(s)] = c

    nodes_cat = {0: "depot"}
    for f in high_farms:
        nodes_cat[f] = "high"
    for f in med_farms:
        nodes_cat[f] = "med"
    for f in low_farms:
        nodes_cat[f] = "low"
    for w in range(n_farms + 1, nn):
        nodes_cat[w] = "wash"

    dist = np.zeros((nn, nn), dtype=float)
    for i in range(nn):
        xi, yi = coords[str(i)]
        for j in range(nn):
            xj, yj = coords[str(j)]
            dist[i, j] = math.hypot(xi - xj, yi - yj)

    dec = np.exp(-LAMBDA * dist)
    cst = np.zeros((nn, nn), dtype=int)
    tt = np.zeros((nn, nn), dtype=int)
    static_R = np.zeros((nn, nn), dtype=int)

    for i in range(nn):
        for j in range(nn):
            if i == j:
                continue
            d_int = int(dist[i, j])
            cst[i, j] = d_int + (WASH_COST if j > n_farms else 0)
            tt[i, j] = d_int + (WASH_TIME if i > n_farms else 0) + (SERVICE_TIME if 1 <= j <= n_farms else 0)
            ci, cj = nodes_cat[i], nodes_cat[j]
            d = dist[i, j]
            if ci == "high" and cj == "depot":
                p = max(0.95 * math.exp(-LAMBDA * d), 0.85)
            elif ci in STATIC_PARAMS and cj in STATIC_PARAMS:
                p = STATIC_PARAMS[ci]["s"] * STATIC_PARAMS[ci]["g"] * STATIC_PARAMS[cj]["sus"] * math.exp(-LAMBDA * d)
            elif ci in STATIC_PARAMS and cj == "wash":
                p = STATIC_PARAMS[ci]["s"] * STATIC_PARAMS[ci]["g"] * STATIC_DELTA_H * math.exp(-LAMBDA * d)
            elif ci == "wash" and cj in STATIC_PARAMS:
                p = STATIC_S_CLEAN * STATIC_DELTA_H * STATIC_PARAMS[cj]["sus"] * math.exp(-LAMBDA * d)
            elif ci == "wash" and cj == "depot":
                p = STATIC_S_CLEAN * STATIC_DELTA_H * math.exp(-LAMBDA * d)
            elif ci == "depot" and cj in STATIC_PARAMS:
                p = STATIC_S_CLEAN * STATIC_PARAMS[cj]["sus"] * math.exp(-LAMBDA * d)
            else:
                p = 0.05 * math.exp(-LAMBDA * d)
            static_R[i, j] = int(round(p * 100.0))

    demands = [0] + [int(q) for q in farm_demands] + [0] * n_ws
    high_vec = [1 if i in high_farms else 0 for i in range(nn)]

    scenarios = {}
    for sc_name, sc_cfg in MEMORY_SCENARIOS.items():
        S_vec = [0.0] * nn
        GS_vec = [0.0] * nn
        for f in range(1, n_farms + 1):
            cat = nodes_cat[f]
            S_vec[f] = sc_cfg["S"][cat]
            GS_vec[f] = sc_cfg["GS"][cat]
        scenarios[sc_name] = {
            "sc": sc_cfg["sc"],
            "dH": sc_cfg["dH"],
            "S": S_vec,
            "GS": GS_vec,
            "HIGH": high_vec,
        }

    fixed_active_ws = list(range(n_farms + 1, n_farms + 1 + n_active_ws))
    assert max(farm_demands) <= cap, f"{instance_id}: max demand {max(farm_demands)} > {cap}"
    assert len(fixed_active_ws) * ws_cap >= n_high + 4, f"{instance_id}: insufficient active wash slots"
    for f in range(1, n_farms + 1):
        best_wash_t = min(tt[0, f] + tt[f, w] + tt[w, 0] for w in fixed_active_ws)
        assert best_wash_t <= hor, f"{instance_id}: farm {f} active wash tour {best_wash_t} > {hor}"

    return {
        "instance_id": instance_id,
        "cohort": cohort,
        "geometry_kind": geometry_kind,
        "seed": seed,
        "generator_version": LARGE_GENERATOR_VERSION,
        "source": {
            "type": "solomon_100",
            "file": sol_filename,
            "solomon_name": parsed_sol["name"],
            "source_sha256": parsed_sol["source_sha256"],
            "reference": "Wang et al. (2023), Expert Systems with Applications 234, 121035, Section 6",
        },
        "n_farms": n_farms,
        "n_ws": n_ws,
        "nn": nn,
        "hor": hor,
        "cap": cap,
        "nveh": nveh,
        "ws_cap": ws_cap,
        "lambda_decay": LAMBDA,
        "wash_cost": WASH_COST,
        "wash_time": WASH_TIME,
        "service_time": SERVICE_TIME,
        "fixed_active_ws": fixed_active_ws,
        "coords": coords,
        "demands": demands,
        "high_farms": high_farms,
        "med_farms": med_farms,
        "low_farms": low_farms,
        "DEC": np.round(dec, 10).tolist(),
        "CST": cst.tolist(),
        "TT": tt.tolist(),
        "static_R": static_R.tolist(),
        "scenarios": scenarios,
    }


def main() -> None:
    LARGE_SUITE_DIR.mkdir(parents=True, exist_ok=True)
    manifest_entries = []

    specs = [
        # (cohort, n_farms, n_ws, n_active_ws, cap, nveh, ws_cap, hor, n_high, n_med, seed_base)
        ("n35", 35, 8, 4, 120, 15, 4, 850, 10, 11, 35000),
        ("n55", 55, 10, 6, 140, 22, 4, 900, 16, 17, 55000),
    ]

    for cohort, n_farms, n_ws, n_active_ws, cap, nveh, ws_cap, hor, n_high, n_med, seed_base in specs:
        for idx, (short_tag, fname, geom_kind) in enumerate(SOLOMON_FAMILIES, start=1):
            sol_path = SOLOMON_DIR / fname
            parsed = parse_solomon_txt(sol_path)
            iid = f"sol_{short_tag}_{cohort}"
            seed = seed_base + idx
            inst = build_solomon_bavrp_instance(
                instance_id=iid,
                cohort=cohort,
                geometry_kind=geom_kind,
                seed=seed,
                parsed_sol=parsed,
                sol_filename=fname,
                n_farms=n_farms,
                n_ws=n_ws,
                n_active_ws=n_active_ws,
                cap=cap,
                nveh=nveh,
                ws_cap=ws_cap,
                hor=hor,
                n_high=n_high,
                n_med=n_med,
            )
            out_path = LARGE_SUITE_DIR / f"{iid}.json"
            out_path.write_text(json.dumps(inst, indent=2), encoding="utf-8")
            manifest_entries.append({
                "instance_id": iid,
                "cohort": cohort,
                "solomon_family": short_tag.upper(),
                "n_farms": n_farms,
                "n_ws": n_ws,
                "n_active_ws": n_active_ws,
                "file": out_path.name,
                "sha256": sha256_file(out_path),
            })

    manifest = {
        "suite_name": "ba-vrp-fixed-station-solomon-n35-n55-v1",
        "generator_version": LARGE_GENERATOR_VERSION,
        "reference": "Mirrors Key Paper [26] Wang et al. (2023) Section 6 Solomon-derived large instances (n=35, n=55) under fixed active C&D stations",
        "cohorts": {"n35": 6, "n55": 6},
        "total_instances": len(manifest_entries),
        "instances": manifest_entries,
    }
    (LARGE_SUITE_DIR / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"Generated {len(manifest_entries)} Fixed-Station Solomon BA-VRP instances -> {LARGE_SUITE_DIR}")


if __name__ == "__main__":
    main()
