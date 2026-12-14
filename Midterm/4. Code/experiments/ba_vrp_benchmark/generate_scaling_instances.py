#!/usr/bin/env python3
"""Deterministic Multi-Size BA-VRP Benchmark Suite Generator (v1.1 — 55 Instances).

Builds 55 reproducible instances across 3 cohorts mirroring vkas0812-sys/vrp-capacity-allocation-profiles:
  - n12 (18 instances: ba_n12_s01..s18): 12 farms (9 uniform + 9 clustered), 6 candidate wash stations
  - n16 (17 instances: ba_n16_s01..s17): 16 farms (9 uniform + 8 clustered), 6 candidate wash stations
  - n20 (20 instances: ba_n20_xsh01..xsh20): 20 farms inheriting exact depot, farm coordinates,
        demands, and tight base vehicle capacity from QOBLIB XSH-n20-k4-01..20.vrp, + 6 candidate wash stations

Outputs:
  - data/scaling_suite/<instance_id>.json  (55 self-contained instance files; original 30 SHA-256 preserved)
  - data/scaling_suite/manifest.json       (versioned manifest + SHA-256 checksums)
  - results/instance_features.csv          (tidy instance-space feature table)
"""
from __future__ import annotations

import csv
import hashlib
import json
import math
from pathlib import Path
import numpy as np

HERE = Path(__file__).resolve().parent
XSH_DIR = HERE / "data" / "xsh_n20_k4"
SUITE_DIR = HERE / "data" / "scaling_suite"
RESULTS_DIR = HERE / "results"

GENERATOR_VERSION = "1.0.0"
LAMBDA = 0.005
HOR = 800
WS_CAP = 2
WASH_COST = 30
WASH_TIME = 20
SERVICE_TIME = 10

# Exact Chapter 4 static-risk parameters (ch4_nb_core.py)
STATIC_PARAMS = {
    "high": {"s": 0.740, "g": 0.870, "sus": 0.916},
    "med":  {"s": 0.330, "g": 0.520, "sus": 0.670},
    "low":  {"s": 0.280, "g": 0.320, "sus": 0.470},
}
STATIC_S_CLEAN = 0.150
STATIC_DELTA_H = 0.250

# Exact Chapter 4 contamination-memory fuzzy-neutrosophic scenarios (ch4_cg_instance.json)
MEMORY_SCENARIOS = {
    "laya": {
        "sc": 0.150, "dH": 0.255,
        "S":  {"high": 0.415, "med": 0.325, "low": 0.246},
        "GS": {"high": 0.289, "med": 0.149, "low": 0.144},
    },
    "notebook_baseline": {
        "sc": 0.150, "dH": 0.250,
        "S":  {"high": 0.740, "med": 0.330, "low": 0.280},
        "GS": {"high": 0.797, "med": 0.348, "low": 0.150},
    },
}


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def parse_xsh_vrp(path: Path) -> dict:
    """Parse a QOBLIB XSH-n20-k4 .vrp file (1-based IDs -> 0-based: 0=depot, 1..n=farms)."""
    txt = path.read_text(encoding="utf-8")
    header = {}
    for ln in txt.splitlines():
        if ":" in ln and not ln.lstrip().startswith("#"):
            k, _, v = ln.partition(":")
            header[k.strip().upper()] = v.strip()
    coord_sec = txt.split("NODE_COORD_SECTION")[1].split("DEMAND_SECTION")[0].strip().splitlines()
    dem_sec = txt.split("DEMAND_SECTION")[1].split("DEPOT_SECTION")[0].strip().splitlines()

    coords = {}
    for ln in coord_sec:
        parts = ln.split()
        nid = int(parts[0]) - 1
        coords[nid] = [int(round(float(parts[1]))), int(round(float(parts[2])))]
    demands = [0] * len(coords)
    for ln in dem_sec:
        parts = ln.split()
        nid = int(parts[0]) - 1
        demands[nid] = int(parts[1])

    return {
        "name": header.get("NAME", path.stem),
        "comment": header.get("COMMENT", ""),
        "n_farms": len(coords) - 1,
        "cap": int(header["CAPACITY"]),
        "coords": coords,
        "demands": demands,
        "source_sha256": sha256_file(path),
    }


def place_wash_stations(
    depot: list[int],
    farm_coords: list[list[int]],
    high_indices_0based: list[int],
    n_ws: int,
    rng: np.random.Generator,
) -> list[list[int]]:
    """Deterministically place n_ws candidate wash stations covering depot & farm corridors."""
    occupied = {(depot[0], depot[1])} | {(c[0], c[1]) for c in farm_coords}
    pts = np.array(farm_coords, dtype=float)
    dep = np.array(depot, dtype=float)
    high_pts = pts[high_indices_0based]

    raw_targets: list[np.ndarray] = []
    # W1: midpoint between depot and high-risk centroid (primary biosecurity corridor)
    raw_targets.append(0.45 * dep + 0.55 * high_pts.mean(axis=0))
    # W2: midpoint between depot and overall farm centroid (shifted slightly away from W1)
    raw_targets.append(0.35 * dep + 0.65 * pts.mean(axis=0) + rng.uniform(-6.0, 6.0, size=2))

    # W3..W{n_ws}: farthest-point seeded corridors across farm clusters
    chosen_refs = [dep, raw_targets[0], raw_targets[1]]
    while len(raw_targets) < n_ws:
        dists = np.min(
            [np.linalg.norm(pts - ref[None, :], axis=1) for ref in chosen_refs],
            axis=0,
        )
        far_pt = pts[int(np.argmax(dists))]
        cand = 0.25 * dep + 0.75 * far_pt + rng.uniform(-4.0, 4.0, size=2)
        raw_targets.append(cand)
        chosen_refs.append(cand)

    stations: list[list[int]] = []
    for tgt in raw_targets[:n_ws]:
        x = int(np.clip(round(float(tgt[0])), 2, 98))
        y = int(np.clip(round(float(tgt[1])), 2, 98))
        step = 0
        while (x, y) in occupied:
            step += 1
            x = int(np.clip(x + ((step % 3) - 1), 1, 99))
            y = int(np.clip(y + (((step // 3) % 3) - 1), 1, 99))
        occupied.add((x, y))
        stations.append([x, y])
    return stations


def build_instance_payload(
    instance_id: str,
    cohort: str,
    geometry_kind: str,
    seed: int,
    depot_coord: list[int],
    farm_coords: list[list[int]],
    farm_demands: list[int],
    cap: int,
    nveh: int,
    n_ws: int,
    n_high: int,
    n_med: int,
    source_meta: dict,
) -> dict:
    """Assemble full instance dict with exact Chapter 4 distance, cost, time, and risk matrices."""
    n_farms = len(farm_coords)
    nn = 1 + n_farms + n_ws
    rng = np.random.default_rng(seed)

    # Biosecurity class assignment (high / med / low)
    perm = rng.permutation(n_farms)
    high_0 = sorted(int(i) for i in perm[:n_high])
    med_0 = sorted(int(i) for i in perm[n_high:n_high + n_med])
    low_0 = sorted(int(i) for i in perm[n_high + n_med:])

    high_farms = [i + 1 for i in high_0]
    med_farms = [i + 1 for i in med_0]
    low_farms = [i + 1 for i in low_0]

    ws_coords = place_wash_stations(depot_coord, farm_coords, high_0, n_ws, rng)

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

    # Raw Euclidean distance, cost, travel/service time, decay, and static risk matrices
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

    # Verify trivial single-farm feasibility (each farm <= cap, and 0 -> f -> w -> 0 <= hor)
    assert max(farm_demands) <= cap, f"{instance_id}: demand exceeds cap"
    for f in range(1, n_farms + 1):
        best_wash_t = min(tt[0, f] + tt[f, w] + tt[w, 0] for w in range(n_farms + 1, nn))
        assert best_wash_t <= HOR, f"{instance_id}: farm {f} wash tour {best_wash_t} > {HOR}"

    return {
        "instance_id": instance_id,
        "cohort": cohort,
        "geometry_kind": geometry_kind,
        "seed": seed,
        "generator_version": GENERATOR_VERSION,
        "source": source_meta,
        "n_farms": n_farms,
        "n_ws": n_ws,
        "nn": nn,
        "hor": HOR,
        "cap": int(cap),
        "nveh": int(nveh),
        "ws_cap": WS_CAP,
        "lambda_decay": LAMBDA,
        "wash_cost": WASH_COST,
        "wash_time": WASH_TIME,
        "service_time": SERVICE_TIME,
        "fixed_active_ws": [n_farms + 1, n_farms + 2],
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


def generate_synthetic_geometry(n_farms: int, kind: str, seed: int) -> tuple[list[int], list[list[int]], list[int], int]:
    """Generate deterministic depot, farm coordinates, positive tight demands, and vehicle capacity."""
    rng = np.random.default_rng(seed)
    depot = [int(rng.integers(25, 76)), int(rng.integers(25, 76))]
    occupied = {(depot[0], depot[1])}
    farms: list[list[int]] = []

    if kind == "uniform":
        while len(farms) < n_farms:
            pt = (int(rng.integers(5, 96)), int(rng.integers(5, 96)))
            if pt not in occupied:
                occupied.add(pt)
                farms.append([pt[0], pt[1]])
    elif kind == "clustered":
        n_clusters = 3 if n_farms <= 12 else 4
        centers = rng.uniform(15.0, 85.0, size=(n_clusters, 2))
        while len(farms) < n_farms:
            c = centers[len(farms) % n_clusters]
            xy = c + rng.normal(0.0, 11.0, size=2)
            pt = (int(np.clip(round(float(xy[0])), 4, 96)), int(np.clip(round(float(xy[1])), 4, 96)))
            if pt not in occupied:
                occupied.add(pt)
                farms.append([pt[0], pt[1]])
    else:
        raise ValueError(f"Unknown kind {kind}")

    # Tight 4-vehicle demand structure (modeled on vrp-capacity-allocation-profiles):
    # Partition farms into 4 balanced groups summing to cap (=100), so sum(q) == 4 * cap (tight per-route load).
    cap = 100
    k_base = 4
    order = rng.permutation(n_farms)
    demands = [0] * n_farms
    offset = 0
    for v in range(k_base):
        sz = n_farms // k_base + int(v < (n_farms % k_base))
        grp = order[offset:offset + sz]
        offset += sz
        vals = [cap // sz + int(i < (cap % sz)) for i in range(sz)]
        for _ in range(3 * sz):
            a, b = rng.choice(sz, size=2, replace=False)
            if vals[a] > max(10, cap // sz - 10) and vals[b] < cap // sz + 11:
                vals[a] -= 1
                vals[b] += 1
        for idx, val in zip(grp, vals):
            demands[int(idx)] = int(val)
    return depot, farms, demands, cap


def compute_features(inst: dict) -> dict:
    """Compute instance-space summary features (Pattern 8 of instance-generation-and-benchmarks)."""
    n_farms = inst["n_farms"]
    pts = np.array([inst["coords"][str(i)] for i in range(1, n_farms + 1)], dtype=float)
    dep = np.array(inst["coords"]["0"], dtype=float)
    diff = pts[:, None, :] - pts[None, :, :]
    d = np.sqrt((diff * diff).sum(axis=2))
    off = d[~np.eye(n_farms, dtype=bool)]
    nn_d = np.where(np.eye(n_farms, dtype=bool), np.inf, d).min(axis=1)
    dep_d = np.linalg.norm(pts - dep[None, :], axis=1)
    q = np.array(inst["demands"][1:n_farms + 1], dtype=float)
    return {
        "instance_id": inst["instance_id"],
        "cohort": inst["cohort"],
        "geometry_kind": inst["geometry_kind"],
        "seed": inst["seed"],
        "n_farms": n_farms,
        "n_ws": inst["n_ws"],
        "cap": inst["cap"],
        "nveh": inst["nveh"],
        "total_demand": int(q.sum()),
        "demand_cap_ratio": round(float(q.sum() / inst["cap"]), 4),
        "demand_cv": round(float(q.std() / q.mean()), 4),
        "high_share": round(len(inst["high_farms"]) / n_farms, 4),
        "dist_mean": round(float(off.mean()), 2),
        "dist_cv": round(float(off.std() / off.mean()), 4),
        "nn_mean": round(float(nn_d.mean()), 2),
        "depot_dist_mean": round(float(dep_d.mean()), 2),
    }


def main() -> None:
    SUITE_DIR.mkdir(parents=True, exist_ok=True)
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)

    manifest_entries = []
    feature_rows = []

    # 1. Cohort n12: 18 seeded instances (s01..s05, s11..s14 uniform; s06..s10, s15..s18 clustered)
    for idx in range(1, 19):
        kind = "uniform" if (idx <= 5 or 11 <= idx <= 14) else "clustered"
        seed = 12000 + idx
        iid = f"ba_n12_s{idx:02d}"
        depot, fcoords, fdems, cap = generate_synthetic_geometry(12, kind, seed)
        inst = build_instance_payload(
            instance_id=iid, cohort="n12", geometry_kind=kind, seed=seed,
            depot_coord=depot, farm_coords=fcoords, farm_demands=fdems,
            cap=cap, nveh=6, n_ws=6, n_high=4, n_med=3,
            source_meta={"type": "synthetic", "generator": "generate_scaling_instances.py"},
        )
        out_path = SUITE_DIR / f"{iid}.json"
        out_path.write_text(json.dumps(inst, indent=2), encoding="utf-8")
        manifest_entries.append({"instance_id": iid, "cohort": "n12", "n_farms": 12,
                                 "file": out_path.name, "sha256": sha256_file(out_path)})
        feature_rows.append(compute_features(inst))

    # 2. Cohort n16: 17 seeded instances (s01..s05, s11..s14 uniform; s06..s10, s15..s17 clustered)
    for idx in range(1, 18):
        kind = "uniform" if (idx <= 5 or 11 <= idx <= 14) else "clustered"
        seed = 16000 + idx
        iid = f"ba_n16_s{idx:02d}"
        depot, fcoords, fdems, cap = generate_synthetic_geometry(16, kind, seed)
        inst = build_instance_payload(
            instance_id=iid, cohort="n16", geometry_kind=kind, seed=seed,
            depot_coord=depot, farm_coords=fcoords, farm_demands=fdems,
            cap=cap, nveh=6, n_ws=6, n_high=5, n_med=4,
            source_meta={"type": "synthetic", "generator": "generate_scaling_instances.py"},
        )
        out_path = SUITE_DIR / f"{iid}.json"
        out_path.write_text(json.dumps(inst, indent=2), encoding="utf-8")
        manifest_entries.append({"instance_id": iid, "cohort": "n16", "n_farms": 16,
                                 "file": out_path.name, "sha256": sha256_file(out_path)})
        feature_rows.append(compute_features(inst))

    # 3. Cohort n20: 20 QOBLIB XSH-n20-k4-inherited instances (XSH-n20-k4-01..20.vrp)
    xsh_files = [XSH_DIR / f"XSH-n20-k4-{idx:02d}.vrp" for idx in range(1, 21)]
    missing_xsh = [p.name for p in xsh_files if not p.is_file()]
    assert not missing_xsh, f"Missing canonical Track-1A XSH files in {XSH_DIR}: {missing_xsh}"
    for idx, xsh_path in enumerate(xsh_files, start=1):
        parsed = parse_xsh_vrp(xsh_path)
        assert parsed["n_farms"] == 20
        seed = 20000 + idx
        iid = f"ba_n20_xsh{idx:02d}"
        depot = parsed["coords"][0]
        fcoords = [parsed["coords"][f] for f in range(1, 21)]
        fdems = [parsed["demands"][f] for f in range(1, 21)]
        inst = build_instance_payload(
            instance_id=iid, cohort="n20", geometry_kind="qoblib_xsh", seed=seed,
            depot_coord=depot, farm_coords=fcoords, farm_demands=fdems,
            cap=parsed["cap"], nveh=6, n_ws=6, n_high=6, n_med=5,
            source_meta={
                "type": "qoblib_xsh_n20_k4",
                "file": xsh_path.name,
                "comment": parsed["comment"],
                "source_sha256": parsed["source_sha256"],
            },
        )
        out_path = SUITE_DIR / f"{iid}.json"
        out_path.write_text(json.dumps(inst, indent=2), encoding="utf-8")
        manifest_entries.append({"instance_id": iid, "cohort": "n20", "n_farms": 20,
                                 "file": out_path.name, "sha256": sha256_file(out_path)})
        feature_rows.append(compute_features(inst))

    manifest = {
        "suite_name": "ba-vrp-scaling-v1.1-m55",
        "suite_version": "1.1.0",
        "generator_version": GENERATOR_VERSION,
        "distance_convention": "truncated Euclidean int(hypot) matching Chapter 4 ch4_nb_core.py",
        "cohorts": {"n12": 18, "n16": 17, "n20": 20},
        "total_instances": len(manifest_entries),
        "instances": manifest_entries,
    }
    (SUITE_DIR / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    feat_path = RESULTS_DIR / "instance_features.csv"
    with feat_path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(feature_rows[0].keys()))
        writer.writeheader()
        writer.writerows(feature_rows)

    print(f"Generated {len(manifest_entries)} verified BA-VRP instances in {SUITE_DIR}")
    print(f"Wrote manifest -> {SUITE_DIR / 'manifest.json'}")
    print(f"Wrote feature table -> {feat_path}")


if __name__ == "__main__":
    main()
