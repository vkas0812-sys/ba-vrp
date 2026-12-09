#!/usr/bin/env python3
"""Deep Monte Carlo Stress-Testing & Operational Vulnerability Benchmark (N_MC = 50,000 x 8 Regimes).

Upgrades the Monte Carlo benchmark to N_MC = 50,000 vectorized stateful draws across 8 realistic
epidemiological and operational ASF regimes and 6 head-to-head policies on:
  - Suite A: Multi-instance `ba_n12_s01..s10` (10 instances x eps in {50, 25, 20})
  - Suite B: Full Chapter 4 (G1)-(G9) 24-node operational model (certified via independent validator)

8 Stress Regimes:
  R1_Endemic_Triangular          : Independent Triangular(L, M, R) draws, lambda = 0.005 km^-1
  R2_Epidemic_Wave_RightSkew     : Right-skewed Beta(4, 2) onto [L, R], lambda = 0.005 km^-1
  R3_Spatial_Zone_Cluster_r075   : Hierarchical Gaussian copula (r_within=0.75, r_between=0.20)
  R4_Wet_Cold_Monsoon_Decay      : Stochastic decay lambda ~ U(0.0005, 0.0035) + Beta(2.5, 2.0) TFNs
  R5_CD_Wash_Failure_Mixture     : 12% C&D wash bypass spike (dH ~ U(0.55, 0.85)) + Triangular rest
  R6_Silent_Subclinical_Misclass : Hidden tier drift (15% Low->Med, 12% Med->High)
  R7_Correlated_Systemic_r065    : Systemic Gaussian copula (r = 0.65) onto Triangular(L, M, R)
  R8_Compound_Crisis             : Copula r=0.55 Beta(3, 2) + Wet decay + 8% wash fail + 10% silent

6 Policies:
  M0_CostOnly, PreDefuzz_a080, InSolver_a080, InSolver_3cut, InSolver_cr090, InSolver_cr100
"""
from __future__ import annotations

import argparse
import copy
import csv
import json
import math
from pathlib import Path
import sys
import time

import numpy as np
from scipy.special import betaincinv, ndtr
from scipy.stats import wilcoxon

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from build_utils import ensure_native_binaries
from independent_validator import validate_full_ch4_solution
from parallel_utils import pin_single_thread_env, pool_workers, run_parallel_ordered
from run_full_ch4_benchmark import (
    TABLE_4_1_NODES,
    build_full_ch4_instance,
    price_all_classes,
    solve_full_ch4_at_eps,
)
from run_fuzzy_pre_vs_post_benchmark import (
    eval_routes_tfn_corners,
    extract_tfn_vectors,
    solve_fuzzy_insolver,
    solve_predefuzz,
)
from run_stateful_sensitivity_montecarlo import _inv_triangular, solve_m0_n12
from run_vrp_sensitivity_suite import TFN_TABLE_4_4

pin_single_thread_env()

SUITE_DIR = HERE / "data" / "scaling_suite"
RESULTS_DIR = HERE / "results"
DEFAULT_N_MC = 50_000
MC_SEED = 20261209

REGIMES = [
    "R1_Endemic_Triangular",
    "R2_Epidemic_Wave_RightSkew",
    "R3_Spatial_Zone_Cluster_r075",
    "R4_Wet_Cold_Monsoon_Decay",
    "R5_CD_Wash_Failure_Mixture",
    "R6_Silent_Subclinical_Misclass",
    "R7_Correlated_Systemic_r065",
    "R8_Compound_Crisis",
]

POLICIES_N12 = [
    "M0_CostOnly",
    "PreDefuzz_a080",
    "InSolver_a080",
    "InSolver_3cut",
    "InSolver_cr090",
    "InSolver_cr100",
]

POLICIES_CH4 = [
    "M0_CostOnly",
    "FullCh4-PreDefuzz_a080",
    "FullCh4-InSolver_a080",
    "FullCh4-InSolver_3cut",
    "FullCh4-InSolver_cr090",
    "FullCh4-InSolver_cr100",
]

EPS_GRID = (50.0, 25.0, 20.0)


def _dist_matrix_from_dec(DEC: list[list[float]], base_lam: float = 0.005) -> np.ndarray:
    """Recover exact pairwise distance matrix used by DEC = exp(-base_lam * dist)."""
    dec_arr = np.asarray(DEC, dtype=np.float64)
    dec_safe = np.clip(dec_arr, 1e-12, 1.0)
    dist = -np.log(dec_safe) / base_lam
    np.fill_diagonal(dist, 0.0)
    return dist


def generate_regime_draws(
    nn: int,
    node_cats: list[str],
    node_zones: list[int],
    regime: str,
    n_mc: int,
    seed: int,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Generate (S_d, G_d, U_d, dH_d, lam_vec) for one regime. Shapes: (n_mc, nn) and (n_mc,)."""
    rng = np.random.default_rng(seed)
    S_d = np.zeros((n_mc, nn), dtype=np.float64)
    G_d = np.zeros((n_mc, nn), dtype=np.float64)
    U_d = np.zeros((n_mc, nn), dtype=np.float64)
    dH_d = np.zeros((n_mc, nn), dtype=np.float64)

    items: list[tuple[str, int, str, tuple[float, float, float]]] = []
    for nid, cat in enumerate(node_cats):
        if cat in ("low", "med", "high"):
            items.append(("S", nid, cat, TFN_TABLE_4_4["s"][cat]))
            items.append(("G", nid, cat, TFN_TABLE_4_4["g"][cat]))
            items.append(("U", nid, cat, TFN_TABLE_4_4["sus"][cat]))
        elif cat == "wash":
            items.append(("dH", nid, cat, TFN_TABLE_4_4["dH"]))

    # Default fixed lambda = 0.005 km^-1 unless monsoon/compound regime
    if regime == "R4_Wet_Cold_Monsoon_Decay":
        lam_vec = rng.uniform(0.0005, 0.0035, size=n_mc)
    elif regime == "R8_Compound_Crisis":
        lam_vec = rng.uniform(0.0010, 0.0040, size=n_mc)
    else:
        lam_vec = np.full(n_mc, 0.005, dtype=np.float64)

    # Shared copula uniforms if correlated regime
    u_mat: np.ndarray | None = None
    if regime == "R3_Spatial_Zone_Cluster_r075":
        z_glob = rng.standard_normal(n_mc)
        unique_zones = sorted({z for z in node_zones if z > 0})
        z_zone = {z: rng.standard_normal(n_mc) for z in unique_zones}
        u_mat = np.empty((n_mc, len(items)), dtype=np.float64)
        for idx, (kind, nid, _cat, _tri) in enumerate(items):
            zid = node_zones[nid]
            z_ind = rng.standard_normal(n_mc)
            if kind != "dH" and zid in z_zone:
                # r_within = 0.20 + 0.55 = 0.75; r_between = 0.20; var = 1.0
                z_val = math.sqrt(0.20) * z_glob + math.sqrt(0.55) * z_zone[zid] + math.sqrt(0.25) * z_ind
            else:
                z_val = math.sqrt(0.20) * z_glob + math.sqrt(0.80) * z_ind
            u_mat[:, idx] = ndtr(z_val)
    elif regime in ("R7_Correlated_Systemic_r065", "R8_Compound_Crisis"):
        r = 0.65 if regime == "R7_Correlated_Systemic_r065" else 0.55
        z_common = rng.standard_normal((n_mc, 1))
        z_ind = rng.standard_normal((n_mc, len(items)))
        u_mat = ndtr(math.sqrt(r) * z_common + math.sqrt(1.0 - r) * z_ind)

    for idx, (kind, nid, cat, (lo, mid, hi)) in enumerate(items):
        if regime == "R1_Endemic_Triangular":
            vals = rng.triangular(lo, mid, hi, size=n_mc)
        elif regime == "R2_Epidemic_Wave_RightSkew":
            vals = lo + rng.beta(4.0, 2.0, size=n_mc) * (hi - lo)
        elif regime in ("R3_Spatial_Zone_Cluster_r075", "R7_Correlated_Systemic_r065"):
            vals = _inv_triangular(u_mat[:, idx], lo, mid, hi)
        elif regime == "R4_Wet_Cold_Monsoon_Decay":
            vals = lo + rng.beta(2.5, 2.0, size=n_mc) * (hi - lo)
        elif regime == "R5_CD_Wash_Failure_Mixture":
            vals = rng.triangular(lo, mid, hi, size=n_mc)
            if kind == "dH":
                fail_mask = rng.random(n_mc) < 0.12
                n_fail = int(fail_mask.sum())
                if n_fail > 0:
                    vals[fail_mask] = rng.uniform(0.55, 0.85, size=n_fail)
        elif regime == "R6_Silent_Subclinical_Misclass":
            vals = rng.triangular(lo, mid, hi, size=n_mc)
            if kind in ("S", "G", "U") and cat == "low":
                sub_key = "s" if kind == "S" else ("g" if kind == "G" else "sus")
                lo2, mid2, hi2 = TFN_TABLE_4_4[sub_key]["med"]
                drift = rng.random(n_mc) < 0.15
                n_drift = int(drift.sum())
                if n_drift > 0:
                    vals[drift] = rng.triangular(lo2, mid2, hi2, size=n_drift)
            elif kind in ("S", "G", "U") and cat == "med":
                sub_key = "s" if kind == "S" else ("g" if kind == "G" else "sus")
                lo2, mid2, hi2 = TFN_TABLE_4_4[sub_key]["high"]
                drift = rng.random(n_mc) < 0.12
                n_drift = int(drift.sum())
                if n_drift > 0:
                    vals[drift] = rng.triangular(lo2, mid2, hi2, size=n_drift)
        elif regime == "R8_Compound_Crisis":
            # Map correlated uniform through right-skewed Beta(3, 2) onto [lo, hi]
            u_col = np.clip(u_mat[:, idx], 1e-12, 1.0 - 1e-12)
            q_beta = betaincinv(3.0, 2.0, u_col)
            vals = lo + q_beta * (hi - lo)
            if kind == "dH":
                fail_mask = rng.random(n_mc) < 0.08
                n_fail = int(fail_mask.sum())
                if n_fail > 0:
                    vals[fail_mask] = rng.uniform(0.50, 0.80, size=n_fail)
            elif kind in ("S", "G", "U") and cat in ("low", "med"):
                next_cat = "med" if cat == "low" else "high"
                sub_key = "s" if kind == "S" else ("g" if kind == "G" else "sus")
                lo2, mid2, hi2 = TFN_TABLE_4_4[sub_key][next_cat]
                drift = rng.random(n_mc) < 0.10
                if np.any(drift):
                    q_alt = betaincinv(3.0, 2.0, u_col[drift])
                    vals[drift] = lo2 + q_alt * (hi2 - lo2)
        else:
            raise ValueError(f"Unknown regime: {regime}")

        if kind == "S":
            S_d[:, nid] = vals
        elif kind == "G":
            G_d[:, nid] = vals
        elif kind == "U":
            U_d[:, nid] = vals
        else:
            dH_d[:, nid] = vals

    return S_d, G_d, U_d, dH_d, lam_vec


def simulate_routes_mc_deep(
    routes: list[list[int]],
    dist_mat: np.ndarray,
    farm_set: set[int],
    wash_set: set[int],
    high_set: set[int],
    S_d: np.ndarray,
    G_d: np.ndarray,
    U_d: np.ndarray,
    dH_d: np.ndarray,
    lam_vec: np.ndarray,
    sc: float = 0.150,
    ignore_dirty_depot: bool = False,
) -> np.ndarray:
    """Exact vectorized stateful path-dependent exposure simulator supporting stochastic lambda."""
    n_mc = S_d.shape[0]
    peak = np.zeros(n_mc, dtype=np.float64)
    GS_d = G_d * U_d

    # Cache unique arc decays across routes in this policy
    arc_dec_cache: dict[tuple[int, int], np.ndarray] = {}
    for path in routes:
        rho = np.full(n_mc, sc, dtype=np.float64)
        dirty = False
        for a, b in zip(path[:-1], path[1:]):
            key = (a, b)
            dec_ab = arc_dec_cache.get(key)
            if dec_ab is None:
                d_ab = float(dist_mat[a, b])
                dec_ab = np.exp(-lam_vec * d_ab) if d_ab > 0.0 else np.ones(n_mc, dtype=np.float64)
                arc_dec_cache[key] = dec_ab
            rho = rho * dec_ab
            if b in farm_set:
                arc_r = 100.0 * rho * GS_d[:, b]
                s_b = S_d[:, b]
                rho = s_b + (1.0 - s_b) * rho
                if b in high_set:
                    dirty = True
            elif b in wash_set:
                arc_r = None
                rho = rho * dH_d[:, b]
                dirty = False
            else:
                if dirty and ignore_dirty_depot:
                    arc_r = np.maximum(85.0, 100.0 * rho)
                else:
                    arc_r = 100.0 * rho
            if arc_r is not None:
                peak = np.maximum(peak, arc_r)
    return peak


def mc_metrics_deep(om_vec: np.ndarray, eps: float) -> dict:
    p50 = float(np.percentile(om_vec, 50.0))
    p90 = float(np.percentile(om_vec, 90.0))
    p95 = float(np.percentile(om_vec, 95.0))
    p99 = float(np.percentile(om_vec, 99.0))
    t95 = om_vec[om_vec >= p95]
    t99 = om_vec[om_vec >= p99]
    cvar95 = float(t95.mean()) if t95.size > 0 else p95
    cvar99 = float(t99.mean()) if t99.size > 0 else p99
    return {
        "mc_mean": round(float(om_vec.mean()), 3),
        "mc_std": round(float(om_vec.std()), 3),
        "mc_p50": round(p50, 3),
        "mc_p90": round(p90, 3),
        "mc_p95": round(p95, 3),
        "mc_p99": round(p99, 3),
        "mc_max": round(float(om_vec.max()), 3),
        "mc_cvar95": round(cvar95, 3),
        "mc_cvar99": round(cvar99, 3),
        "tail_ratio_p99_p50": round(p99 / max(p50, 1e-6), 3),
        "prob_violate_eps_pct": round(100.0 * float(np.mean(om_vec > eps + 1e-9)), 3),
        "prob_catastrophe_gt50_pct": round(100.0 * float(np.mean(om_vec > 50.0 + 1e-9)), 3),
    }


def _verify_deterministic_parity(inst: dict, routes: list[list[int]], tfn: dict) -> None:
    """Assert vectorized deep simulator matches TFN M-corner evaluation at lambda=0.005."""
    nn = int(inst["nn"])
    nf = int(inst["n_farms"])
    _, omM, _ = eval_routes_tfn_corners(inst, routes, tfn)
    S_m = np.asarray(tfn["S_M"], dtype=np.float64)[None, :]
    GS_m = np.asarray(tfn["GS_M"], dtype=np.float64)[None, :]
    G_m = GS_m
    U_m = np.ones((1, nn), dtype=np.float64)
    dH_m = np.full((1, nn), float(tfn["dH_M"]), dtype=np.float64)
    lam_m = np.full(1, 0.005, dtype=np.float64)
    dist_mat = _dist_matrix_from_dec(inst["DEC"], base_lam=0.005)
    sim_val = float(
        simulate_routes_mc_deep(
            routes, dist_mat, set(range(1, nf + 1)), set(range(nf + 1, nn)),
            set(int(x) for x in inst["high_farms"]),
            S_m, G_m, U_m, dH_m, lam_m, sc=float(tfn["sc"]), ignore_dirty_depot=False,
        )[0]
    )
    assert abs(sim_val - omM) < 1e-7, f"Simulator parity mismatch: {sim_val} vs {omM}"


def _n12_zones(inst: dict) -> list[int]:
    """Assign spatial East/West zone (1 or 2) relative to depot x-coordinate."""
    coords = inst["coords"]
    x0 = float(coords["0"][0])
    nn = int(inst["nn"])
    nf = int(inst["n_farms"])
    zones = [0]
    for nid in range(1, nn):
        if nid <= nf:
            xf = float(coords[str(nid)][0])
            zones.append(1 if xf < x0 else 2)
        else:
            zones.append(0)
    return zones


def _worker_mc_deep_n12(task: tuple[str, int]) -> list[dict]:
    iid, n_mc = task
    pin_single_thread_env()
    inst = json.loads((SUITE_DIR / f"{iid}.json").read_text(encoding="utf-8"))
    active_ws = [13, 14, 15]
    tfn = extract_tfn_vectors(inst)
    nn = int(inst["nn"])
    nf = int(inst["n_farms"])
    high_set = set(int(x) for x in inst["high_farms"])
    med_set = set(int(x) for x in inst["med_farms"])
    farm_set = set(range(1, nf + 1))
    wash_set = set(range(nf + 1, nn))
    cats = ["depot"] + [
        ("high" if f in high_set else ("med" if f in med_set else "low")) for f in range(1, nf + 1)
    ] + ["wash"] * int(inst["n_ws"])
    zones = _n12_zones(inst)
    dist_mat = _dist_matrix_from_dec(inst["DEC"], base_lam=0.005)

    m0_sol = solve_m0_n12(inst, active_ws)
    pre_a80 = solve_predefuzz(inst, active_ws, 0.80)
    ins_a80 = solve_fuzzy_insolver(inst, active_ws, tfn, fuzzy_mode=0, alpha=0.80)
    ins_3cut = solve_fuzzy_insolver(inst, active_ws, tfn, fuzzy_mode=1, dL=5.0, dR=5.0)
    ins_cr90 = solve_fuzzy_insolver(inst, active_ws, tfn, fuzzy_mode=2, beta=0.90)
    ins_cr100 = solve_fuzzy_insolver(inst, active_ws, tfn, fuzzy_mode=2, beta=1.00)

    if iid == "ba_n12_s01" and ins_a80["front"]:
        _verify_deterministic_parity(inst, ins_a80["front"][0]["routes"], tfn)

    # Pick winning policy route plan per eps
    picks_by_eps: dict[float, dict[str, tuple[int, float, float, float, float, list[list[int]], bool]]] = {}
    for eps in EPS_GRID:
        picks: dict[str, tuple[int, float, float, float, float, list[list[int]], bool]] = {}
        omL0, omM0, omR0 = eval_routes_tfn_corners(inst, m0_sol["routes"], tfn)
        picks["M0_CostOnly"] = (m0_sol["cost"], 85.0, omL0, omM0, omR0, m0_sol["routes"], True)

        p_cand = [p for p in pre_a80["front"] if p["pre_om"] <= eps + 1e-9]
        if p_cand:
            bp = min(p_cand, key=lambda d: (d["cost"], d["pre_om"]))
            picks["PreDefuzz_a080"] = (bp["cost"], bp["pre_om"], bp["omL"], bp["omM"], bp["omR"], bp["routes"], False)

        for pname, res_obj in (
            ("InSolver_a080", ins_a80),
            ("InSolver_3cut", ins_3cut),
            ("InSolver_cr090", ins_cr90),
            ("InSolver_cr100", ins_cr100),
        ):
            cand = [p for p in res_obj["front"] if p["eff_om"] <= eps + 1e-9]
            if cand:
                bp = min(cand, key=lambda d: (d["cost"], d["eff_om"]))
                picks[pname] = (bp["cost"], bp["eff_om"], bp["omL"], bp["omM"], bp["omR"], bp["routes"], False)
        picks_by_eps[eps] = picks

    # Generate and evaluate ONE regime at a time to bound peak worker RAM
    rows: list[dict] = []
    inst_idx = int(iid[-2:])
    for r_idx, reg in enumerate(REGIMES):
        Sd, Gd, Ud, dHd, lam_vec = generate_regime_draws(
            nn, cats, zones, reg, n_mc, seed=MC_SEED + inst_idx * 100 + r_idx
        )
        for eps in EPS_GRID:
            picks = picks_by_eps[eps]
            for pname in POLICIES_N12:
                if pname not in picks:
                    continue
                cost, ana_om, omL, omM, omR, rpaths, ign_dirty = picks[pname]
                om_vec = simulate_routes_mc_deep(
                    rpaths, dist_mat, farm_set, wash_set, high_set,
                    Sd, Gd, Ud, dHd, lam_vec, sc=tfn["sc"], ignore_dirty_depot=ign_dirty,
                )
                mm = mc_metrics_deep(om_vec, eps)
                rows.append({
                    "instance_id": iid, "regime": reg, "eps": int(eps), "policy": pname,
                    "cost": cost, "analytical_omega": round(ana_om, 3),
                    "om_L": round(omL, 3), "om_M": round(omM, 3), "om_R": round(omR, 3),
                    **mm,
                })
        del Sd, Gd, Ud, dHd, lam_vec

    print(f"  [Suite A] {iid}: {len(rows)} rows evaluated at N_MC={n_mc:,}", flush=True)
    return rows


def run_suite_b_full_ch4(n_mc: int) -> list[dict]:
    print(f"=== [Suite B] Full Chapter 4 (G1)-(G9) Deep Stress-Test (N_MC={n_mc:,} x 8 regimes) ===", flush=True)
    inst = build_full_ch4_instance(q_small=3, alpha=0.80)
    active_ws = list(inst["fixed_active_ws"])
    nn = int(inst["nn"])
    farm_set = set(inst["farms"])
    wash_set = set(inst["wash_stations"])
    high_set = set(inst["high_farms"])
    cats = [TABLE_4_1_NODES[i]["tier"] for i in range(nn)]
    zones = [int(TABLE_4_1_NODES[i]["zone"]) for i in range(nn)]
    dist_mat = _dist_matrix_from_dec(inst["DEC"], base_lam=0.005)
    sc_val = float(inst["tfn_params"]["sc"])

    inst_m0 = copy.deepcopy(inst)
    inst_m0["high_farms"] = []
    m0_sol = solve_full_ch4_at_eps(inst_m0, active_ws, eps=150.0, fuzzy_mode=-1, c_max_cross=2)
    assert m0_sol is not None

    pre_pool, _, _ = price_all_classes(inst, active_ws, -1, 0.80, 0.0, 0.0, 0.90, 150.0, 2)
    a80_pool, _, _ = price_all_classes(inst, active_ws, 0, 0.80, 0.0, 0.0, 0.90, 150.0, 2)
    cut3_pool, _, _ = price_all_classes(inst, active_ws, 1, 0.80, 5.0, 5.0, 0.90, 150.0, 2)
    cr90_pool, _, _ = price_all_classes(inst, active_ws, 2, 0.80, 0.0, 0.0, 0.90, 150.0, 2)
    cr100_pool, _, _ = price_all_classes(inst, active_ws, 2, 0.80, 0.0, 0.0, 1.00, 150.0, 2)

    sols_by_eps: dict[float, list[tuple[str, dict | None, bool]]] = {}
    for eps in EPS_GRID:
        candidates = [
            ("M0_CostOnly", m0_sol, True, -1, 0.80, 0.0, 0.0, 0.90),
            ("FullCh4-PreDefuzz_a080", solve_full_ch4_at_eps(inst, active_ws, eps, -1, 0.80, 0, 0, 0.90, 2, prepriced=pre_pool), False, -1, 0.80, 0.0, 0.0, 0.90),
            ("FullCh4-InSolver_a080", solve_full_ch4_at_eps(inst, active_ws, eps, 0, 0.80, 0, 0, 0.90, 2, prepriced=a80_pool), False, 0, 0.80, 0.0, 0.0, 0.90),
            ("FullCh4-InSolver_3cut", solve_full_ch4_at_eps(inst, active_ws, eps, 1, 0.80, 5.0, 5.0, 0.90, 2, prepriced=cut3_pool), False, 1, 0.80, 5.0, 5.0, 0.90),
            ("FullCh4-InSolver_cr090", solve_full_ch4_at_eps(inst, active_ws, eps, 2, 0.80, 0, 0, 0.90, 2, prepriced=cr90_pool), False, 2, 0.80, 0.0, 0.0, 0.90),
            ("FullCh4-InSolver_cr100", solve_full_ch4_at_eps(inst, active_ws, eps, 2, 0.80, 0, 0, 1.00, 2, prepriced=cr100_pool), False, 2, 0.80, 0.0, 0.0, 1.00),
        ]
        verified: list[tuple[str, dict | None, bool]] = []
        for pname, sol, ign_dirty, fm, al, dL, dR, be in candidates:
            if sol is not None and not ign_dirty:
                vr = validate_full_ch4_solution(
                    inst, sol["truck_schedules"], set(active_ws), eps=eps,
                    fuzzy_mode=fm, alpha=al, dL=dL, dR=dR, beta=be, c_max_cross=2,
                )
                assert vr.feasible, f"Full Ch4 validation failed for {pname} at eps={eps}: {vr.violations}"
            verified.append((pname, sol, ign_dirty))
        sols_by_eps[eps] = verified

    rows: list[dict] = []
    for r_idx, reg in enumerate(REGIMES):
        Sd, Gd, Ud, dHd, lam_vec = generate_regime_draws(
            nn, cats, zones, reg, n_mc, seed=MC_SEED + 9000 + r_idx
        )
        for eps in EPS_GRID:
            for pname, sol, ign_dirty in sols_by_eps[eps]:
                if sol is None:
                    continue
                routes = [tr for ts in sol["truck_schedules"] for tr in ts["trips"]]
                om_vec = simulate_routes_mc_deep(
                    routes, dist_mat, farm_set, wash_set, high_set,
                    Sd, Gd, Ud, dHd, lam_vec, sc=sc_val, ignore_dirty_depot=ign_dirty,
                )
                mm = mc_metrics_deep(om_vec, eps)
                rows.append({
                    "regime": reg, "eps": int(eps), "policy": pname,
                    "cost": sol["total_cost"],
                    "analytical_omega": round(85.0 if ign_dirty else sol["eff_om"], 3),
                    "om_L": round(sol["omL"], 3),
                    "om_M": round(sol["omM"], 3),
                    "om_R": round(sol["omR"], 3),
                    "trips": sol["n_trips"], "trucks": sol["n_trucks_used"],
                    **mm,
                })
        del Sd, Gd, Ud, dHd, lam_vec
    return rows


def _wilcoxon_with_effect(diffs: list[float]) -> dict:
    """Paired two-sided Wilcoxon signed-rank test + rank-biserial r (diffs = InSolver - PreDefuzz)."""
    n_pairs = len(diffs)
    if n_pairs == 0:
        return {"n_pairs": 0, "n_nonzero": 0, "mean_delta": None, "median_delta": None, "p_value": None, "rank_biserial_r": None}
    arr = np.asarray(diffs, dtype=np.float64)
    nz = arr[np.abs(arr) > 1e-9]
    n_nz = int(nz.size)
    if n_nz == 0:
        return {"n_pairs": n_pairs, "n_nonzero": 0, "mean_delta": 0.0, "median_delta": 0.0, "p_value": 1.0, "rank_biserial_r": 0.0}
    w_res = wilcoxon(nz, alternative="two-sided", method="auto")
    # Signed rank-biserial correlation: negative means InSolver < PreDefuzz (risk reduction)
    from scipy.stats import rankdata
    ranks = rankdata(np.abs(nz))
    w_pos = float(np.sum(ranks[nz > 0.0]))
    w_neg = float(np.sum(ranks[nz < 0.0]))
    total_rank_sum = n_nz * (n_nz + 1) / 2.0
    r_rb = (w_pos - w_neg) / total_rank_sum
    return {
        "n_pairs": n_pairs,
        "n_nonzero": n_nz,
        "mean_delta": round(float(arr.mean()), 3),
        "median_delta": round(float(np.median(arr)), 3),
        "p_value": float(w_res.pvalue),
        "rank_biserial_r": round(float(r_rb), 4),
    }


def _agg_group(rows: list[dict], ref_map: dict[tuple[str, str, int], dict] | None = None) -> dict:
    n = len(rows)
    out = {
        "n": n,
        "mean_cost": round(sum(r["cost"] for r in rows) / n, 1),
        "mean_ana_om": round(sum(r["analytical_omega"] for r in rows) / n, 2),
        "mean_mc_mean": round(sum(r["mc_mean"] for r in rows) / n, 2),
        "mean_mc_p95": round(sum(r["mc_p95"] for r in rows) / n, 2),
        "mean_mc_p99": round(sum(r["mc_p99"] for r in rows) / n, 2),
        "mean_mc_cvar95": round(sum(r["mc_cvar95"] for r in rows) / n, 2),
        "mean_mc_cvar99": round(sum(r["mc_cvar99"] for r in rows) / n, 2),
        "mean_viol_pct": round(sum(r["prob_violate_eps_pct"] for r in rows) / n, 2),
        "mean_cat50_pct": round(sum(r["prob_catastrophe_gt50_pct"] for r in rows) / n, 2),
        "calib_gap_p95": round(sum(r["mc_p95"] - r["analytical_omega"] for r in rows) / n, 2),
    }
    if ref_map is not None:
        dc_list, dv_list, dcvar_list = [], [], []
        for r in rows:
            ref = ref_map.get((r["instance_id"], r["regime"], int(r["eps"])))
            if ref is not None:
                dc_list.append(r["cost"] - ref["cost"])
                dv_list.append(ref["prob_violate_eps_pct"] - r["prob_violate_eps_pct"])
                dcvar_list.append(ref["mc_cvar95"] - r["mc_cvar95"])
        if dc_list:
            mean_dc = sum(dc_list) / len(dc_list)
            mean_dv = sum(dv_list) / len(dv_list)
            mean_dcvar = sum(dcvar_list) / len(dcvar_list)
            out["delta_cost_vs_pre"] = round(mean_dc, 1)
            out["viol_saved_pp_per_100cost"] = round(100.0 * mean_dv / mean_dc, 2) if mean_dc > 0.5 else None
            out["cvar95_saved_per_100cost"] = round(100.0 * mean_dcvar / mean_dc, 2) if mean_dc > 0.5 else None
    return out


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workers", type=int, default=None)
    parser.add_argument("--n-mc", type=int, default=DEFAULT_N_MC)
    args = parser.parse_args()

    n_mc = int(args.n_mc)
    ensure_native_binaries()
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    workers = pool_workers(args.workers)
    t0 = time.perf_counter()

    # Suite A: 10 instances x 8 regimes x 3 eps x up to 6 policies
    print(f"=== [Suite A] Deep Stress-Test on ba_n12_s01..s10 (N_MC={n_mc:,} x 8 regimes, workers={workers}) ===", flush=True)
    inst_ids = [f"ba_n12_s{i:02d}" for i in range(1, 11)]
    nested = run_parallel_ordered(_worker_mc_deep_n12, [(iid, n_mc) for iid in inst_ids], workers=workers)
    n12_rows = [r for sub in nested for r in sub]
    with (RESULTS_DIR / "montecarlo_deep_n12_50k.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(n12_rows[0].keys()))
        w.writeheader()
        w.writerows(n12_rows)

    # Suite B: Full Ch4 (G1)-(G9)
    ch4_rows = run_suite_b_full_ch4(n_mc)
    with (RESULTS_DIR / "montecarlo_deep_full_ch4_50k.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(ch4_rows[0].keys()))
        w.writeheader()
        w.writerows(ch4_rows)

    # Build lookup indices
    idx_n12 = {(r["instance_id"], r["regime"], int(r["eps"]), r["policy"]): r for r in n12_rows}
    pre_ref_map = {(iid, reg, int(eps)): idx_n12[(iid, reg, int(eps), "PreDefuzz_a080")]
                   for iid in inst_ids for reg in REGIMES for eps in EPS_GRID
                   if (iid, reg, int(eps), "PreDefuzz_a080") in idx_n12}

    # Aggregations
    by_reg_pol: dict[tuple[str, str], list[dict]] = {}
    by_reg_eps_pol: dict[tuple[str, int, str], list[dict]] = {}
    by_eps_pol: dict[tuple[int, str], list[dict]] = {}
    for r in n12_rows:
        by_reg_pol.setdefault((r["regime"], r["policy"]), []).append(r)
        by_reg_eps_pol.setdefault((r["regime"], int(r["eps"]), r["policy"]), []).append(r)
        by_eps_pol.setdefault((int(r["eps"]), r["policy"]), []).append(r)

    # Wilcoxon overall and per-regime (matched vs PreDefuzz_a080)
    ins_pols = ["InSolver_a080", "InSolver_3cut", "InSolver_cr090", "InSolver_cr100"]
    wilcoxon_overall = {}
    wilcoxon_by_regime: dict[str, dict] = {reg: {} for reg in REGIMES}

    for pol in ins_pols:
        v_all, c95_all, c99_all, cost_all = [], [], [], []
        for reg in REGIMES:
            v_r, c95_r, cost_r = [], [], []
            for iid in inst_ids:
                for eps in EPS_GRID:
                    rp = idx_n12.get((iid, reg, int(eps), "PreDefuzz_a080"))
                    ri = idx_n12.get((iid, reg, int(eps), pol))
                    if rp and ri:
                        dv = ri["prob_violate_eps_pct"] - rp["prob_violate_eps_pct"]
                        dc95 = ri["mc_cvar95"] - rp["mc_cvar95"]
                        dc99 = ri["mc_cvar99"] - rp["mc_cvar99"]
                        dcost = ri["cost"] - rp["cost"]
                        v_r.append(dv); c95_r.append(dc95); cost_r.append(dcost)
                        v_all.append(dv); c95_all.append(dc95); c99_all.append(dc99); cost_all.append(dcost)
            wilcoxon_by_regime[reg][pol] = {
                "viol_pct": _wilcoxon_with_effect(v_r),
                "cvar95": _wilcoxon_with_effect(c95_r),
                "cost": _wilcoxon_with_effect(cost_r),
            }
        wilcoxon_overall[pol] = {
            "viol_pct": _wilcoxon_with_effect(v_all),
            "cvar95": _wilcoxon_with_effect(c95_all),
            "cvar99": _wilcoxon_with_effect(c99_all),
            "cost": _wilcoxon_with_effect(cost_all),
        }

    # Cost-reliability efficiency summary by policy across matched pairs
    efficiency_summary = {}
    for pol in POLICIES_N12:
        rows_pol = [r for r in n12_rows if r["policy"] == pol]
        if rows_pol:
            efficiency_summary[pol] = _agg_group(rows_pol, ref_map=(pre_ref_map if pol != "M0_CostOnly" else None))

    elapsed_s = time.perf_counter() - t0
    total_route_evals = (len(n12_rows) + len(ch4_rows)) * n_mc
    summary = {
        "n_mc_draws": n_mc,
        "mc_seed": MC_SEED,
        "n_regimes": len(REGIMES),
        "regimes": REGIMES,
        "elapsed_s": round(elapsed_s, 2),
        "suite_a_rows": len(n12_rows),
        "suite_b_rows": len(ch4_rows),
        "total_mc_route_evaluations": total_route_evals,
        "efficiency_overall_n12": efficiency_summary,
        "wilcoxon_overall_vs_predefuzz_a080": wilcoxon_overall,
        "wilcoxon_by_regime_vs_predefuzz_a080": wilcoxon_by_regime,
    }
    (RESULTS_DIR / "montecarlo_deep_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")

    # Write comprehensive Markdown report
    md: list[str] = [
        "# Deep Monte Carlo Operational & Epidemiological Stress-Testing Report (`BA-VRP`)",
        "",
        f"Generated by `run_montecarlo_deep_stress.py` in `{elapsed_s:.1f} s` "
        f"($N_{{\\text{{MC}}}} = {n_mc:,}$ draws $\\times$ `8` regimes, seed `{MC_SEED}`, "
        f"`{total_route_evals:,}` total simulated route-network trajectories; worst-case binomial SE $\\le 0.224$ pp).",
        "",
        "## 1. Suite A Overall Policy Comparison (`ba_n12_s01..s10`, Averaged Over 8 Regimes & $\\varepsilon \\in \\{50, 25, 20\\}$)",
        "",
        "| Policy | Feasible ($/240$) | Mean Cost | Mean $\\Omega_{\\text{ana}}$ | MC Mean | MC P95 | MC P99 | CVaR95 | CVaR99 | $P(\\Omega>\\varepsilon)$% | $P(\\Omega>50)$% | $\\Delta$Cost | Viol Saved / +100 Cost | CVaR95 Saved / +100 Cost |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for pol in POLICIES_N12:
        st = efficiency_summary.get(pol)
        if not st:
            continue
        dc = f"{st.get('delta_cost_vs_pre', 0.0):+.1f}" if "delta_cost_vs_pre" in st else "—"
        vs100 = f"{st['viol_saved_pp_per_100cost']:.2f} pp" if st.get("viol_saved_pp_per_100cost") is not None else "—"
        cs100 = f"{st['cvar95_saved_per_100cost']:.2f}" if st.get("cvar95_saved_per_100cost") is not None else "—"
        md.append(
            f"| `{pol}` | {st['n']}/240 | {st['mean_cost']:.1f} | {st['mean_ana_om']:.2f} | "
            f"{st['mean_mc_mean']:.2f} | {st['mean_mc_p95']:.2f} | {st['mean_mc_p99']:.2f} | "
            f"{st['mean_mc_cvar95']:.2f} | {st['mean_mc_cvar99']:.2f} | {st['mean_viol_pct']:.2f}% | "
            f"{st['mean_cat50_pct']:.2f}% | {dc} | {vs100} | {cs100} |"
        )

    md.extend([
        "",
        "## 2. Suite A Stress Breakdown by Regime (Pooled Across $\\varepsilon \\in \\{50, 25, 20\\}$)",
        "",
        "| Regime | Policy | $n$ | Mean Cost | MC Mean | MC P95 | MC P99 | CVaR95 | CVaR99 | $P(\\Omega>\\varepsilon)$% | $P(\\Omega>50)$% |",
        "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ])
    for reg in REGIMES:
        for pol in POLICIES_N12:
            grp = by_reg_pol.get((reg, pol), [])
            if not grp:
                continue
            st = _agg_group(grp)
            md.append(
                f"| `{reg}` | `{pol}` | {st['n']} | {st['mean_cost']:.1f} | {st['mean_mc_mean']:.2f} | "
                f"{st['mean_mc_p95']:.2f} | {st['mean_mc_p99']:.2f} | {st['mean_mc_cvar95']:.2f} | "
                f"{st['mean_mc_cvar99']:.2f} | {st['mean_viol_pct']:.2f}% | {st['mean_cat50_pct']:.2f}% |"
            )

    md.extend([
        "",
        "## 3. Suite A Deep Breakdown at Critical Biosecurity Caps ($\\varepsilon = 25$ and $\\varepsilon = 20$)",
        "",
        "| $\\varepsilon$ | Regime | Policy | $n$ | Mean Cost | MC P95 | CVaR95 | CVaR99 | $P(\\Omega>\\varepsilon)$% | $P(\\Omega>50)$% |",
        "|---:|---|---|---:|---:|---:|---:|---:|---:|---:|",
    ])
    for eps in (25, 20):
        for reg in REGIMES:
            for pol in ("PreDefuzz_a080", "InSolver_a080", "InSolver_3cut", "InSolver_cr090", "InSolver_cr100"):
                grp = by_reg_eps_pol.get((reg, eps, pol), [])
                if not grp:
                    continue
                st = _agg_group(grp)
                md.append(
                    f"| {eps} | `{reg}` | `{pol}` | {st['n']} | {st['mean_cost']:.1f} | "
                    f"{st['mean_mc_p95']:.2f} | {st['mean_mc_cvar95']:.2f} | {st['mean_mc_cvar99']:.2f} | "
                    f"{st['mean_viol_pct']:.2f}% | {st['mean_cat50_pct']:.2f}% |"
                )

    md.extend([
        "",
        "## 4. Paired Wilcoxon Tests & Rank-Biserial Effect Size vs. `PreDefuzz_a080`",
        "",
        "*(Negative $\\Delta$ and negative rank-biserial $r$ indicate strictly lower violation probability / lower tail risk than `PreDefuzz_a080` on identical paired `(instance, regime, eps)` cases.)*",
        "",
        "### 4.1 Overall Across All 8 Regimes",
        "",
        "| In-Solver Policy | Matched Pairs | $\\Delta P_{\\text{viol}}$ Mean (pp) | Viol $p$-value | Viol $r_{\\text{rb}}$ | $\\Delta$CVaR95 Mean | CVaR95 $p$-value | CVaR95 $r_{\\text{rb}}$ | $\\Delta$CVaR99 Mean | $\\Delta$Cost Mean |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ])
    for pol in ins_pols:
        wo = wilcoxon_overall[pol]
        vp, c95, c99, co = wo["viol_pct"], wo["cvar95"], wo["cvar99"], wo["cost"]
        md.append(
            f"| `{pol}` | {vp['n_pairs']} | {vp['mean_delta']:+.2f} | {vp['p_value']:.3e} | {vp['rank_biserial_r']:+.3f} | "
            f"{c95['mean_delta']:+.2f} | {c95['p_value']:.3e} | {c95['rank_biserial_r']:+.3f} | "
            f"{c99['mean_delta']:+.2f} | {co['mean_delta']:+.1f} |"
        )

    md.extend([
        "",
        "### 4.2 Per-Regime Wilcoxon Significance (`InSolver_3cut` & `InSolver_cr090` vs. `PreDefuzz_a080`)",
        "",
        "| Regime | Policy | Pairs | $\\Delta P_{\\text{viol}}$ (pp) | $p$-value | $r_{\\text{rb}}$ | $\\Delta$CVaR95 | $p$-value | $r_{\\text{rb}}$ |",
        "|---|---|---:|---:|---:|---:|---:|---:|---:|",
    ])
    for reg in REGIMES:
        for pol in ("InSolver_3cut", "InSolver_cr090"):
            wr = wilcoxon_by_regime[reg][pol]
            vp, c95 = wr["viol_pct"], wr["cvar95"]
            md.append(
                f"| `{reg}` | `{pol}` | {vp['n_pairs']} | {vp['mean_delta']:+.2f} | {vp['p_value']:.3e} | {vp['rank_biserial_r']:+.3f} | "
                f"{c95['mean_delta']:+.2f} | {c95['p_value']:.3e} | {c95['rank_biserial_r']:+.3f} |"
            )

    md.extend([
        "",
        "## 5. Suite B Full Chapter 4 `(G1)-(G9)` 24-Node Deep Stress-Test ($N_{\\text{MC}} = 50{,}000$, All Non-M0 Solutions Validator-Certified)",
        "",
        "| $\\varepsilon$ | Regime | Policy | Cost | $\\Omega_{\\text{ana}}$ | MC Mean | MC P95 | MC P99 | CVaR95 | CVaR99 | $P(\\Omega>\\varepsilon)$% | $P(\\Omega>50)$% |",
        "|---:|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ])
    for eps in (50, 25, 20):
        for reg in REGIMES:
            for r in ch4_rows:
                if int(r["eps"]) == eps and r["regime"] == reg:
                    md.append(
                        f"| {r['eps']} | `{r['regime']}` | `{r['policy']}` | {r['cost']} | {r['analytical_omega']} | "
                        f"{r['mc_mean']} | {r['mc_p95']} | {r['mc_p99']} | {r['mc_cvar95']} | {r['mc_cvar99']} | "
                        f"{r['prob_violate_eps_pct']}% | {r['prob_catastrophe_gt50_pct']}% |"
                    )

    md.extend([
        "",
        "## 6. CSV & JSON Artifacts",
        "",
        "- `results/montecarlo_deep_n12_50k.csv`",
        "- `results/montecarlo_deep_full_ch4_50k.csv`",
        "- `results/montecarlo_deep_summary.json`",
        "",
    ])
    (RESULTS_DIR / "MONTECARLO_DEEP_STRESS_REPORT.md").write_text("\n".join(md), encoding="utf-8")
    print(f"Deep Monte Carlo suite complete in {elapsed_s:.2f} s -> MONTECARLO_DEEP_STRESS_REPORT.md", flush=True)


if __name__ == "__main__":
    main()
