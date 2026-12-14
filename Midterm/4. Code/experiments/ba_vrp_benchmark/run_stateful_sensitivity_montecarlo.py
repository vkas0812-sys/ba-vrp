#!/usr/bin/env python3
"""Stateful Sensitivity Analysis & Monte Carlo Stress-Testing Suite (`BA-VRP`).

Upgrades sensitivity & robustness evaluation to match path-dependent contamination memory rho in [0, 1],
in-solver TFN propagation (rho_L, rho_M, rho_R), and Full Chapter 4 (G1)-(G9) operational constraints:

  Part 1 — Stateful Multi-Parameter Sensitivity (Pre-Defuzz vs. In-Solver Fuzzy):
    S1: Pathogen exponential decay rate lambda in {0.001, 0.003, 0.005, 0.010, 0.020} km^-1 (ba_n12_s01)
    S2: C&D wash residual shift delta_shift in {-0.10, -0.05, 0.00, +0.05, +0.10, +0.15} (ba_n12_s01)
    S3: TFN epistemic spread width scaling kappa in {0.0, 0.5, 1.0, 1.5, 2.0} (ba_n12_s01)
    S4: Wash service fee c_wash in {0, 15, 30, 60, 100} & station slot cap ws_cap in {1, 2, 3, 4} (Full Ch4)
    S5: Multi-trip reload buffer t_reload in {0, 15, 30, 45, 60} min & TW scaling in {0.75, 1.00, 1.25} (Full Ch4)

  Part 2 — Vectorized Stateful Monte Carlo Stress-Testing (N_MC = 5,000 draws, 3 regimes, 5 policies):
    Regimes:
      1. Triangular_LMR       : Independent Triangular(L, M, R) draws per farm/station parameter
      2. Outbreak_RightSkew   : Right-skewed Beta(4, 2) mapped onto [L, R]
      3. Correlated_Shock_r06 : Gaussian copula (r = 0.60) mapped to exact Triangular(L, M, R) marginals
    Policies:
      M0_CostOnly, A2-PreDefuzz_a080, A2-Fuzzy-InSolver_a080, A2-Fuzzy-InSolver_cr090, A2-Fuzzy-InSolver_3cut
    Suites:
      MC-A: ba_n12_s01..s10 (10 instances x eps in {50, 25, 20} x 3 regimes x 5,000 draws) + Wilcoxon tests
      MC-B: Full Chapter 4 (G1)-(G9) 24-node model (eps in {50, 25, 20} x 3 regimes x 5,000 draws)
"""
from __future__ import annotations

import argparse
import copy
import csv
import json
import math
from pathlib import Path
import subprocess
import sys
import time

import numpy as np
from scipy.special import ndtr
from scipy.stats import wilcoxon

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from build_utils import ensure_native_binaries
from independent_validator import validate_full_ch4_solution, validate_general_bavrp_solution
from parallel_utils import pin_single_thread_env, pool_workers, run_parallel_ordered
from run_full_ch4_benchmark import (
    TABLE_4_1_NODES,
    build_full_ch4_instance,
    price_all_classes,
    solve_full_ch4_at_eps,
)
from run_fuzzy_pre_vs_post_benchmark import (
    eval_eff_omega,
    eval_routes_tfn_corners,
    extract_tfn_vectors,
    solve_fuzzy_insolver,
    solve_predefuzz,
)
from run_vrp_sensitivity_suite import TFN_TABLE_4_4, right_alpha_cut

pin_single_thread_env()

SUITE_DIR = HERE / "data" / "scaling_suite"
RESULTS_DIR = HERE / "results"
PROFILE_GEN_BIN = HERE / "bavrp_profile_gen_bin"

N_MC = 5000
MC_SEED = 20261209


# ======================================================================================
# CUSTOM TFN / DEC BUILDERS & SOLVER WRAPPERS FOR S1-S3
# ======================================================================================

def recompute_dec_from_coords(inst: dict, lam: float) -> list[list[float]]:
    nn = int(inst["nn"])
    coords = {int(k): tuple(v) for k, v in inst["coords"].items()}
    dec = [[1.0] * nn for _ in range(nn)]
    for i in range(nn):
        xi, yi = coords[i]
        for j in range(nn):
            if i != j:
                xj, yj = coords[j]
                dec[i][j] = math.exp(-lam * math.hypot(xi - xj, yi - yj))
    return dec


def build_scaled_tfn_and_crisp(
    inst: dict,
    kappa: float = 1.0,
    delta_shift: float = 0.0,
    alpha: float = 0.80,
) -> tuple[dict, dict, dict]:
    """Build custom TFN triples (scaled by kappa, dH shifted by delta_shift) + right alpha-cut crisp vectors."""
    nn = int(inst["nn"])
    nf = int(inst["n_farms"])
    high_set = set(int(x) for x in inst["high_farms"])
    med_set = set(int(x) for x in inst["med_farms"])

    def mod_tfn(triple: tuple[float, float, float], shift: float = 0.0) -> tuple[float, float, float]:
        l_v, m_v, r_v = triple
        l_n = max(0.01, min(0.99, m_v - kappa * (m_v - l_v) + shift))
        m_n = max(0.01, min(0.99, m_v + shift))
        r_n = max(0.01, min(0.99, m_v + kappa * (r_v - m_v) + shift))
        return (min(l_n, m_n), m_n, max(m_n, r_n))

    tier_tfns = {
        "s":   {c: mod_tfn(TFN_TABLE_4_4["s"][c]) for c in ("low", "med", "high")},
        "g":   {c: mod_tfn(TFN_TABLE_4_4["g"][c]) for c in ("low", "med", "high")},
        "sus": {c: mod_tfn(TFN_TABLE_4_4["sus"][c]) for c in ("low", "med", "high")},
        "dH":  mod_tfn(TFN_TABLE_4_4["dH"], shift=delta_shift),
        "sc":  float(TFN_TABLE_4_4["sc"]),
    }

    S_L = [0.0] * nn; S_M = [0.0] * nn; S_R = [0.0] * nn
    GS_L = [0.0] * nn; GS_M = [0.0] * nn; GS_R = [0.0] * nn
    HIGH = [0] * nn
    S_cr = [0.0] * nn; GS_cr = [0.0] * nn

    for f in range(1, nf + 1):
        cat = "high" if f in high_set else ("med" if f in med_set else "low")
        HIGH[f] = 1 if cat == "high" else 0
        S_L[f], S_M[f], S_R[f] = tier_tfns["s"][cat]
        gL, gM, gR = tier_tfns["g"][cat]
        uL, uM, uR = tier_tfns["sus"][cat]
        GS_L[f], GS_M[f], GS_R[f] = gL * uL, gM * uM, gR * uR
        S_cr[f] = right_alpha_cut(tier_tfns["s"][cat], alpha)
        GS_cr[f] = right_alpha_cut(tier_tfns["g"][cat], alpha) * right_alpha_cut(tier_tfns["sus"][cat], alpha)

    tfn_vecs = {
        "S_L": S_L, "S_M": S_M, "S_R": S_R,
        "GS_L": GS_L, "GS_M": GS_M, "GS_R": GS_R,
        "HIGH": HIGH,
        "sc": tier_tfns["sc"],
        "dH_L": tier_tfns["dH"][0], "dH_M": tier_tfns["dH"][1], "dH_R": tier_tfns["dH"][2],
    }
    crisp_vecs = {
        "S": S_cr, "GS": GS_cr, "HIGH": HIGH,
        "sc": tier_tfns["sc"],
        "dH": right_alpha_cut(tier_tfns["dH"], alpha),
    }
    return tfn_vecs, crisp_vecs, tier_tfns


def solve_predefuzz_custom(inst: dict, active_ws: list[int], crisp_vecs: dict, tfn_vecs: dict, wcap: int = 2) -> list[dict]:
    nf, nw = int(inst["n_farms"]), int(inst["n_ws"])
    hor, cap, nveh, ws_cap = int(inst["hor"]), int(inst["cap"]), int(inst["nveh"]), int(inst["ws_cap"])
    lines = [
        f"{nf} {nw} 1 {hor} {cap} {nveh} {wcap} {ws_cap} 0 1 150.0 0",
        f"{len(active_ws)} " + " ".join(map(str, active_ws)),
        " ".join(map(str, inst["demands"])),
    ]
    for r in inst["CST"]:
        lines.append(" ".join(map(str, r)))
    for r in inst["TT"]:
        lines.append(" ".join(map(str, r)))
    for r in inst["DEC"]:
        lines.append(" ".join(f"{float(v):.10f}" for v in r))
    lines.append(" ".join(f"{float(v):.8f}" for v in crisp_vecs["S"]))
    lines.append(" ".join(f"{float(v):.8f}" for v in crisp_vecs["GS"]))
    lines.append(" ".join(map(str, crisp_vecs["HIGH"])))
    lines.append(f"{crisp_vecs['sc']:.8f} {crisp_vecs['dH']:.8f}")

    proc = subprocess.run([str(PROFILE_GEN_BIN)], input="\n".join(lines) + "\n", text=True, capture_output=True, check=True)
    routes_by_id: dict[int, list[int]] = {}
    raw_pareto: list[tuple[int, float, list[int]]] = []
    for ln in proc.stdout.splitlines():
        p = ln.split()
        if not p:
            continue
        if p[0] == "ROUTE":
            plen = int(p[6])
            routes_by_id[int(p[1])] = [int(x) for x in p[7:7 + plen]]
        elif p[0] == "PARETO":
            nr = int(p[3])
            raw_pareto.append((int(p[1]), float(p[2]), [int(x) for x in p[4:4 + nr]]))

    out: list[dict] = []
    for cost, om_pre, rids in raw_pareto:
        rpaths = [routes_by_id[r] for r in rids]
        rep = validate_general_bavrp_solution(
            inst, rpaths, set(active_ws), om_pre + 1e-5, mode="memory",
            S_vec=crisp_vecs["S"], GS_vec=crisp_vecs["GS"], sc=crisp_vecs["sc"], dH=crisp_vecs["dH"],
            max_washes_per_route=wcap,
        )
        assert rep.feasible and rep.routing_cost == cost, rep
        omL, omM, omR = eval_routes_tfn_corners(inst, rpaths, tfn_vecs)
        out.append({"cost": cost, "pre_om": om_pre, "omL": omL, "omM": omM, "omR": omR, "routes": rpaths})
    out.sort(key=lambda d: (d["cost"], d["pre_om"]))
    return out


# ======================================================================================
# PART 1: STATEFUL SENSITIVITY ANALYSIS (S1-S5)
# ======================================================================================

def run_part1_sensitivity() -> tuple[list[dict], list[dict]]:
    print("=== [Part 1] Stateful Sensitivity Analysis (S1-S3 on ba_n12_s01; S4-S5 on Full Ch4 G1-G9) ===", flush=True)
    inst_base = json.loads((SUITE_DIR / "ba_n12_s01.json").read_text(encoding="utf-8"))
    ws_n12 = [13, 14, 15]
    bio_rows: list[dict] = []

    def eval_s1_s3_pair(study: str, pname: str, pval: str, inst_m: dict, tfn_v: dict, crisp_v: dict) -> None:
        pre_front = solve_predefuzz_custom(inst_m, ws_n12, crisp_v, tfn_v)
        ins_res = solve_fuzzy_insolver(inst_m, ws_n12, tfn_v, fuzzy_mode=0, alpha=0.80)
        for eps in (50.0, 25.0):
            p_feas = [p for p in pre_front if p["pre_om"] <= eps + 1e-9]
            i_feas = [p for p in ins_res["front"] if p["eff_om"] <= eps + 1e-9]
            pp = min(p_feas, key=lambda d: (d["cost"], d["pre_om"])) if p_feas else None
            ip = min(i_feas, key=lambda d: (d["cost"], d["eff_om"])) if i_feas else None
            p_true = eval_eff_omega(pp["omL"], pp["omM"], pp["omR"], 0, alpha=0.80) if pp else None
            false_f = bool(pp is not None and p_true > eps + 1e-6)
            bio_rows.append({
                "study": study, "param_name": pname, "param_value": pval, "eps": int(eps),
                "pre_cost": pp["cost"] if pp else "",
                "pre_claimed_om": round(pp["pre_om"], 3) if pp else "",
                "pre_true_eff_om": round(p_true, 3) if p_true is not None else "",
                "pre_false_feasible": false_f,
                "underest_gap": round(p_true - pp["pre_om"], 3) if pp else "",
                "ins_cost": ip["cost"] if ip else "",
                "ins_eff_om": round(ip["eff_om"], 3) if ip else "",
                "ins_tfn_spread_R_minus_M": round(ip["omR"] - ip["omM"], 3) if ip else "",
            })

    # S1: Pathogen decay lambda
    for lam in (0.001, 0.003, 0.005, 0.010, 0.020):
        inst_l = copy.deepcopy(inst_base)
        inst_l["lambda_decay"] = lam
        inst_l["DEC"] = recompute_dec_from_coords(inst_l, lam)
        tfn_v, crisp_v, _ = build_scaled_tfn_and_crisp(inst_l, kappa=1.0, delta_shift=0.0, alpha=0.80)
        eval_s1_s3_pair("S1_decay_lambda", "lambda", f"{lam:.3f}", inst_l, tfn_v, crisp_v)

    # S2: C&D wash residual shift
    for dshift in (-0.10, -0.05, 0.00, 0.05, 0.10, 0.15):
        tfn_v, crisp_v, _ = build_scaled_tfn_and_crisp(inst_base, kappa=1.0, delta_shift=dshift, alpha=0.80)
        eval_s1_s3_pair("S2_wash_residual_shift", "delta_shift", f"{dshift:+.2f}", inst_base, tfn_v, crisp_v)

    # S3: TFN spread scaling kappa (across eps in {50, 35, 25, 20})
    for kappa in (0.0, 0.5, 1.0, 1.5, 2.0):
        tfn_v, crisp_v, _ = build_scaled_tfn_and_crisp(inst_base, kappa=kappa, delta_shift=0.0, alpha=0.80)
        pre_front = solve_predefuzz_custom(inst_base, ws_n12, crisp_v, tfn_v)
        ins_res = solve_fuzzy_insolver(inst_base, ws_n12, tfn_v, fuzzy_mode=0, alpha=0.80)
        for eps in (50.0, 35.0, 25.0, 20.0):
            p_feas = [p for p in pre_front if p["pre_om"] <= eps + 1e-9]
            i_feas = [p for p in ins_res["front"] if p["eff_om"] <= eps + 1e-9]
            pp = min(p_feas, key=lambda d: (d["cost"], d["pre_om"])) if p_feas else None
            ip = min(i_feas, key=lambda d: (d["cost"], d["eff_om"])) if i_feas else None
            p_true = eval_eff_omega(pp["omL"], pp["omM"], pp["omR"], 0, alpha=0.80) if pp else None
            false_f = bool(pp is not None and p_true > eps + 1e-6)
            bio_rows.append({
                "study": "S3_tfn_spread_kappa", "param_name": "kappa", "param_value": f"{kappa:.1f}", "eps": int(eps),
                "pre_cost": pp["cost"] if pp else "",
                "pre_claimed_om": round(pp["pre_om"], 3) if pp else "",
                "pre_true_eff_om": round(p_true, 3) if p_true is not None else "",
                "pre_false_feasible": false_f,
                "underest_gap": round(p_true - pp["pre_om"], 3) if pp else "",
                "ins_cost": ip["cost"] if ip else "",
                "ins_eff_om": round(ip["eff_om"], 3) if ip else "",
                "ins_tfn_spread_R_minus_M": round(ip["omR"] - ip["omM"], 3) if ip else "",
            })

    print(f"  Completed S1-S3 ({len(bio_rows)} rows)", flush=True)

    # S4 & S5 on Full Chapter 4 (G1)-(G9)
    op_rows: list[dict] = []
    ch4_base = build_full_ch4_instance(q_small=3, alpha=0.80)
    ws_ch4 = list(ch4_base["fixed_active_ws"])
    wash_set = set(ch4_base["wash_stations"])

    # S4: c_wash & ws_cap
    for cw in (0, 15, 30, 60, 100):
        for wscap in (1, 2, 3, 4):
            inst_op = copy.deepcopy(ch4_base)
            inst_op["wash_cost"] = cw
            inst_op["ws_cap"] = wscap
            for i in range(inst_op["nn"]):
                for j in range(inst_op["nn"]):
                    if i != j:
                        inst_op["CST"][i][j] = inst_op["TT"][i][j] + (cw if j in wash_set else 0)
            for eps in (50.0, 25.0):
                sol = solve_full_ch4_at_eps(inst_op, ws_ch4, eps, fuzzy_mode=0, alpha=0.80, c_max_cross=2)
                n_washes = 0
                if sol is not None:
                    rep = validate_full_ch4_solution(
                        inst_op, sol["truck_schedules"], set(ws_ch4), eps,
                        fuzzy_mode=0, alpha=0.80, c_max_cross=2,
                    )
                    assert rep.feasible and int(rep.total_cost) == sol["total_cost"], rep
                    n_washes = sum(1 for ts in sol["truck_schedules"] for tr in ts["trips"] for v in tr if v in wash_set)
                op_rows.append({
                    "study": "S4_cwash_wscap", "param_a": f"c_wash={cw}", "param_b": f"ws_cap={wscap}",
                    "eps": int(eps), "feasible": sol is not None,
                    "total_cost": sol["total_cost"] if sol else "",
                    "eff_om": round(sol["eff_om"], 3) if sol else "",
                    "n_trips": sol["n_trips"] if sol else "",
                    "n_trucks": sol["n_trucks_used"] if sol else "",
                    "n_washes": n_washes if sol else "",
                })

    # S5: t_reload & tw_scale
    tw_b_orig = list(ch4_base["tw_b"])
    for tw_sc in (0.75, 1.00, 1.25):
        for trel in (0, 15, 30, 45, 60):
            inst_tw = copy.deepcopy(ch4_base)
            inst_tw["reload_time"] = trel
            for f in inst_tw["farms"]:
                inst_tw["tw_b"][f] = max(inst_tw["tw_a"][f] + 10, int(round(tw_b_orig[f] * tw_sc)))
            for eps in (50.0, 25.0):
                sol = solve_full_ch4_at_eps(inst_tw, ws_ch4, eps, fuzzy_mode=0, alpha=0.80, c_max_cross=2)
                n_washes = 0
                if sol is not None:
                    rep = validate_full_ch4_solution(
                        inst_tw, sol["truck_schedules"], set(ws_ch4), eps,
                        fuzzy_mode=0, alpha=0.80, c_max_cross=2,
                    )
                    assert rep.feasible and int(rep.total_cost) == sol["total_cost"], rep
                    n_washes = sum(1 for ts in sol["truck_schedules"] for tr in ts["trips"] for v in tr if v in wash_set)
                op_rows.append({
                    "study": "S5_reload_tw", "param_a": f"tw_scale={tw_sc:.2f}", "param_b": f"t_reload={trel}",
                    "eps": int(eps), "feasible": sol is not None,
                    "total_cost": sol["total_cost"] if sol else "",
                    "eff_om": round(sol["eff_om"], 3) if sol else "",
                    "n_trips": sol["n_trips"] if sol else "",
                    "n_trucks": sol["n_trucks_used"] if sol else "",
                    "n_washes": n_washes if sol else "",
                })

    print(f"  Completed S4-S5 ({len(op_rows)} rows)", flush=True)
    return bio_rows, op_rows


# ======================================================================================
# PART 2: VECTORIZED STATEFUL MONTE CARLO STRESS-TESTING
# ======================================================================================

def _inv_triangular(u: np.ndarray, lo: float, mid: float, hi: float) -> np.ndarray:
    span = hi - lo
    if span <= 1e-12:
        return np.full_like(u, mid, dtype=np.float64)
    fc = (mid - lo) / span
    left = lo + np.sqrt(np.maximum(0.0, u * span * (mid - lo)))
    right = hi - np.sqrt(np.maximum(0.0, (1.0 - u) * span * (hi - mid)))
    return np.where(u < fc, left, right)


def generate_mc_draws(
    nn: int,
    node_cats: list[str],  # "depot", "low", "med", "high", "wash"
    regime: str,
    n_mc: int,
    seed: int,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Generate (S_draw, G_draw, Sus_draw, dH_draw) arrays of shape (n_mc, nn)."""
    rng = np.random.default_rng(seed)
    S_d = np.zeros((n_mc, nn), dtype=np.float64)
    G_d = np.zeros((n_mc, nn), dtype=np.float64)
    U_d = np.zeros((n_mc, nn), dtype=np.float64)
    dH_d = np.zeros((n_mc, nn), dtype=np.float64)

    # Identify active variable indices: 3 per farm + 1 per wash station
    items: list[tuple[str, int, tuple[float, float, float]]] = []
    for nid, cat in enumerate(node_cats):
        if cat in ("low", "med", "high"):
            items.append(("S", nid, TFN_TABLE_4_4["s"][cat]))
            items.append(("G", nid, TFN_TABLE_4_4["g"][cat]))
            items.append(("U", nid, TFN_TABLE_4_4["sus"][cat]))
        elif cat == "wash":
            items.append(("dH", nid, TFN_TABLE_4_4["dH"]))

    if regime == "Correlated_Shock_r06":
        r = 0.60
        z_common = rng.standard_normal((n_mc, 1))
        z_ind = rng.standard_normal((n_mc, len(items)))
        u_mat = ndtr(math.sqrt(r) * z_common + math.sqrt(1.0 - r) * z_ind)
    elif regime == "Outbreak_RightSkew":
        u_mat = rng.beta(4.0, 2.0, size=(n_mc, len(items)))
    else:
        u_mat = None

    for idx, (kind, nid, (lo, mid, hi)) in enumerate(items):
        if regime == "Triangular_LMR":
            vals = rng.triangular(lo, mid, hi, size=n_mc)
        elif regime == "Outbreak_RightSkew":
            vals = lo + u_mat[:, idx] * (hi - lo)
        elif regime == "Correlated_Shock_r06":
            vals = _inv_triangular(u_mat[:, idx], lo, mid, hi)
        else:
            raise ValueError(regime)
        if kind == "S":
            S_d[:, nid] = vals
        elif kind == "G":
            G_d[:, nid] = vals
        elif kind == "U":
            U_d[:, nid] = vals
        else:
            dH_d[:, nid] = vals
    return S_d, G_d, U_d, dH_d


def simulate_routes_mc(
    routes: list[list[int]],
    DEC: list[list[float]],
    farm_set: set[int],
    wash_set: set[int],
    high_set: set[int],
    S_d: np.ndarray,
    G_d: np.ndarray,
    U_d: np.ndarray,
    dH_d: np.ndarray,
    sc: float = 0.150,
    ignore_dirty_depot: bool = False,
) -> np.ndarray:
    """Exact vectorized stateful path-dependent exposure simulator returning peak_omega (shape (N_MC,))."""
    n_mc = S_d.shape[0]
    peak = np.zeros(n_mc, dtype=np.float64)
    GS_d = G_d * U_d
    for path in routes:
        rho = np.full(n_mc, sc, dtype=np.float64)
        dirty = False
        for a, b in zip(path[:-1], path[1:]):
            rho = rho * float(DEC[a][b])
            if b in farm_set:
                arc_r = 100.0 * rho * GS_d[:, b]
                s_b = S_d[:, b]
                rho = s_b + (1.0 - s_b) * rho
                if b in high_set:
                    dirty = True
            elif b in wash_set:
                arc_r = 0.0
                rho = rho * dH_d[:, b]
                dirty = False
            else:
                if dirty and ignore_dirty_depot:
                    arc_r = np.maximum(85.0, 100.0 * rho)
                else:
                    arc_r = 100.0 * rho
            if not np.isscalar(arc_r):
                peak = np.maximum(peak, arc_r)
    return peak


def mc_metrics(om_vec: np.ndarray, eps: float) -> dict:
    p95 = float(np.percentile(om_vec, 95.0))
    tail = om_vec[om_vec >= p95]
    cvar95 = float(tail.mean()) if tail.size > 0 else p95
    return {
        "mc_mean": round(float(om_vec.mean()), 3),
        "mc_p95": round(p95, 3),
        "mc_cvar95": round(cvar95, 3),
        "mc_p99": round(float(np.percentile(om_vec, 99.0)), 3),
        "prob_violate_eps_pct": round(100.0 * float(np.mean(om_vec > eps + 1e-9)), 2),
        "prob_catastrophe_gt50_pct": round(100.0 * float(np.mean(om_vec > 50.0 + 1e-9)), 2),
    }


def solve_m0_n12(inst: dict, active_ws: list[int]) -> dict:
    """Solve M0 Cost-Only VRP on n12 (ignoring biosecurity & dirty-depot rule)."""
    nf, nw = int(inst["n_farms"]), int(inst["n_ws"])
    hor, cap, nveh, ws_cap = int(inst["hor"]), int(inst["cap"]), int(inst["nveh"]), int(inst["ws_cap"])
    tfn = extract_tfn_vectors(inst)
    lines = [
        f"{nf} {nw} 1 {hor} {cap} {nveh} 2 {ws_cap} 0 1 150.0 0",
        f"{len(active_ws)} " + " ".join(map(str, active_ws)),
        " ".join(map(str, inst["demands"])),
    ]
    for r in inst["CST"]:
        lines.append(" ".join(map(str, r)))
    for r in inst["TT"]:
        lines.append(" ".join(map(str, r)))
    for r in inst["DEC"]:
        lines.append(" ".join(f"{float(v):.10f}" for v in r))
    lines.append(" ".join(f"{float(v):.8f}" for v in tfn["S_M"]))
    lines.append(" ".join(f"{float(v):.8f}" for v in tfn["GS_M"]))
    lines.append(" ".join(["0"] * int(inst["nn"])))  # ignore dirty-depot constraint
    lines.append(f"{tfn['sc']:.8f} {tfn['dH_M']:.8f}")

    proc = subprocess.run([str(PROFILE_GEN_BIN)], input="\n".join(lines) + "\n", text=True, capture_output=True, check=True)
    routes_by_id: dict[int, list[int]] = {}
    raw_pareto: list[tuple[int, list[int]]] = []
    for ln in proc.stdout.splitlines():
        p = ln.split()
        if p and p[0] == "ROUTE":
            plen = int(p[6])
            routes_by_id[int(p[1])] = [int(x) for x in p[7:7 + plen]]
        elif p and p[0] == "PARETO":
            nr = int(p[3])
            raw_pareto.append((int(p[1]), [int(x) for x in p[4:4 + nr]]))
    best_c, best_rids = min(raw_pareto, key=lambda t: t[0])
    return {"cost": best_c, "routes": [routes_by_id[r] for r in best_rids]}


def _worker_mc_n12(iid: str) -> list[dict]:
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

    m0_sol = solve_m0_n12(inst, active_ws)
    pre_a80 = solve_predefuzz(inst, active_ws, 0.80)
    ins_a80 = solve_fuzzy_insolver(inst, active_ws, tfn, fuzzy_mode=0, alpha=0.80)
    ins_cr90 = solve_fuzzy_insolver(inst, active_ws, tfn, fuzzy_mode=2, beta=0.90)
    ins_3cut = solve_fuzzy_insolver(inst, active_ws, tfn, fuzzy_mode=1, dL=5.0, dR=5.0)

    # Pre-generate 3 regimes deterministically per instance
    draws = {
        reg: generate_mc_draws(nn, cats, reg, N_MC, seed=MC_SEED + int(iid[-2:]) * 10 + idx)
        for idx, reg in enumerate(("Triangular_LMR", "Outbreak_RightSkew", "Correlated_Shock_r06"))
    }

    rows: list[dict] = []
    for eps in (50.0, 25.0, 20.0):
        picks = {}
        picks["M0_CostOnly"] = (m0_sol["cost"], 85.0, m0_sol["routes"], True)

        p_cand = [p for p in pre_a80["front"] if p["pre_om"] <= eps + 1e-9]
        if p_cand:
            bp = min(p_cand, key=lambda d: (d["cost"], d["pre_om"]))
            picks["A2-PreDefuzz_a080"] = (bp["cost"], bp["pre_om"], bp["routes"], False)

        for pname, res_obj in (
            ("A2-Fuzzy-InSolver_a080", ins_a80),
            ("A2-Fuzzy-InSolver_cr090", ins_cr90),
            ("A2-Fuzzy-InSolver_3cut", ins_3cut),
        ):
            cand = [p for p in res_obj["front"] if p["eff_om"] <= eps + 1e-9]
            if cand:
                bp = min(cand, key=lambda d: (d["cost"], d["eff_om"]))
                picks[pname] = (bp["cost"], bp["eff_om"], bp["routes"], False)

        for reg, (Sd, Gd, Ud, dHd) in draws.items():
            for pname, (cost, ana_om, rpaths, ign_dirty) in picks.items():
                om_vec = simulate_routes_mc(
                    rpaths, inst["DEC"], farm_set, wash_set, high_set, Sd, Gd, Ud, dHd,
                    sc=tfn["sc"], ignore_dirty_depot=ign_dirty,
                )
                mm = mc_metrics(om_vec, eps)
                rows.append({
                    "instance_id": iid, "regime": reg, "eps": int(eps), "policy": pname,
                    "cost": cost, "analytical_omega": round(ana_om, 3), **mm,
                })
    return rows


def run_part2_mc_full_ch4() -> list[dict]:
    print("=== [Part 2B] Monte Carlo Stress-Test on Full Chapter 4 (G1)-(G9) Model ===", flush=True)
    inst = build_full_ch4_instance(q_small=3, alpha=0.80)
    active_ws = list(inst["fixed_active_ws"])
    nn = int(inst["nn"])
    farm_set = set(inst["farms"])
    wash_set = set(inst["wash_stations"])
    high_set = set(inst["high_farms"])
    cats = [TABLE_4_1_NODES[i]["tier"] for i in range(nn)]

    # M0 Cost-Only on Full (G1)-(G9): disable dirty-depot rule (high_farms=[]) & eps=150
    inst_m0 = copy.deepcopy(inst)
    inst_m0["high_farms"] = []
    m0_sol = solve_full_ch4_at_eps(inst_m0, active_ws, eps=150.0, fuzzy_mode=-1, c_max_cross=2)
    assert m0_sol is not None

    pre_pool, _, _ = price_all_classes(inst, active_ws, -1, 0.80, 0.0, 0.0, 0.90, 150.0, 2)
    a80_pool, _, _ = price_all_classes(inst, active_ws, 0, 0.80, 0.0, 0.0, 0.90, 150.0, 2)
    cr90_pool, _, _ = price_all_classes(inst, active_ws, 2, 0.80, 0.0, 0.0, 0.90, 150.0, 2)
    cut3_pool, _, _ = price_all_classes(inst, active_ws, 1, 0.80, 5.0, 5.0, 0.90, 150.0, 2)

    draws = {
        reg: generate_mc_draws(nn, cats, reg, N_MC, seed=MC_SEED + 900 + idx)
        for idx, reg in enumerate(("Triangular_LMR", "Outbreak_RightSkew", "Correlated_Shock_r06"))
    }

    rows: list[dict] = []
    for eps in (50.0, 25.0, 20.0):
        pol_sols = [
            ("M0_CostOnly", m0_sol, True),
            ("FullCh4-PreDefuzz_a080", solve_full_ch4_at_eps(inst, active_ws, eps, -1, 0.80, 0, 0, 0.90, 2, prepriced=pre_pool), False),
            ("FullCh4-InSolver_a080", solve_full_ch4_at_eps(inst, active_ws, eps, 0, 0.80, 0, 0, 0.90, 2, prepriced=a80_pool), False),
            ("FullCh4-InSolver_cr090", solve_full_ch4_at_eps(inst, active_ws, eps, 2, 0.80, 0, 0, 0.90, 2, prepriced=cr90_pool), False),
            ("FullCh4-InSolver_3cut", solve_full_ch4_at_eps(inst, active_ws, eps, 1, 0.80, 5.0, 5.0, 0.90, 2, prepriced=cut3_pool), False),
        ]
        for reg, (Sd, Gd, Ud, dHd) in draws.items():
            for pname, sol, ign_dirty in pol_sols:
                if sol is None:
                    continue
                routes = [tr for ts in sol["truck_schedules"] for tr in ts["trips"]]
                om_vec = simulate_routes_mc(
                    routes, inst["DEC"], farm_set, wash_set, high_set, Sd, Gd, Ud, dHd,
                    sc=inst["tfn_params"]["sc"], ignore_dirty_depot=ign_dirty,
                )
                mm = mc_metrics(om_vec, eps)
                rows.append({
                    "regime": reg, "eps": int(eps), "policy": pname,
                    "cost": sol["total_cost"],
                    "analytical_omega": round(85.0 if ign_dirty else sol["eff_om"], 3),
                    "trips": sol["n_trips"], "trucks": sol["n_trucks_used"],
                    **mm,
                })
    return rows


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workers", type=int, default=None)
    args = parser.parse_args()

    ensure_native_binaries()
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    workers = pool_workers(args.workers)
    t0 = time.perf_counter()

    # Part 1: Stateful Sensitivity
    bio_rows, op_rows = run_part1_sensitivity()
    with (RESULTS_DIR / "stateful_sensitivity_biosecurity.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(bio_rows[0].keys()))
        w.writeheader(); w.writerows(bio_rows)
    with (RESULTS_DIR / "stateful_sensitivity_operational.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(op_rows[0].keys()))
        w.writeheader(); w.writerows(op_rows)

    # Part 2A: Monte Carlo on ba_n12_s01..s10
    print("=== [Part 2A] Monte Carlo Stress-Test across ba_n12_s01..s10 (N_MC=5,000 x 3 regimes) ===", flush=True)
    inst_ids = [f"ba_n12_s{i:02d}" for i in range(1, 11)]
    mc_n12_nested = run_parallel_ordered(_worker_mc_n12, inst_ids, workers=workers)
    mc_n12_rows = [r for sub in mc_n12_nested for r in sub]
    with (RESULTS_DIR / "montecarlo_stress_n12_suite.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(mc_n12_rows[0].keys()))
        w.writeheader(); w.writerows(mc_n12_rows)

    # Part 2B: Monte Carlo on Full Ch4
    mc_ch4_rows = run_part2_mc_full_ch4()
    with (RESULTS_DIR / "montecarlo_stress_full_ch4.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(mc_ch4_rows[0].keys()))
        w.writeheader(); w.writerows(mc_ch4_rows)

    # Aggregate MC-A summary & Wilcoxon tests vs A2-PreDefuzz_a080
    mc_grp: dict[tuple[str, int, str], list[dict]] = {}
    for r in mc_n12_rows:
        mc_grp.setdefault((r["regime"], int(r["eps"]), r["policy"]), []).append(r)

    mc_summary_rows = []
    pol_order = ["M0_CostOnly", "A2-PreDefuzz_a080", "A2-Fuzzy-InSolver_a080", "A2-Fuzzy-InSolver_cr090", "A2-Fuzzy-InSolver_3cut"]
    for reg in ("Triangular_LMR", "Outbreak_RightSkew", "Correlated_Shock_r06"):
        for eps in (50, 25, 20):
            for pol in pol_order:
                grp = mc_grp.get((reg, eps, pol), [])
                if not grp:
                    continue
                n = len(grp)
                mc_summary_rows.append({
                    "regime": reg, "eps": eps, "policy": pol, "n": n,
                    "mean_cost": round(sum(r["cost"] for r in grp) / n, 1),
                    "mean_mc_mean": round(sum(r["mc_mean"] for r in grp) / n, 2),
                    "mean_mc_p95": round(sum(r["mc_p95"] for r in grp) / n, 2),
                    "mean_mc_cvar95": round(sum(r["mc_cvar95"] for r in grp) / n, 2),
                    "mean_viol_pct": round(sum(r["prob_violate_eps_pct"] for r in grp) / n, 2),
                    "mean_cat50_pct": round(sum(r["prob_catastrophe_gt50_pct"] for r in grp) / n, 2),
                })

    # Paired Wilcoxon tests across matched (instance, regime, eps)
    idx_n12 = {(r["instance_id"], r["regime"], int(r["eps"]), r["policy"]): r for r in mc_n12_rows}
    wilcoxon_tests = {}
    for pol in ("A2-Fuzzy-InSolver_a080", "A2-Fuzzy-InSolver_cr090", "A2-Fuzzy-InSolver_3cut"):
        v_diffs, c_diffs = [], []
        for iid in inst_ids:
            for reg in ("Triangular_LMR", "Outbreak_RightSkew", "Correlated_Shock_r06"):
                for eps in (50, 25, 20):
                    r_pre = idx_n12.get((iid, reg, eps, "A2-PreDefuzz_a080"))
                    r_ins = idx_n12.get((iid, reg, eps, pol))
                    if r_pre and r_ins:
                        v_diffs.append(r_ins["prob_violate_eps_pct"] - r_pre["prob_violate_eps_pct"])
                        c_diffs.append(r_ins["mc_cvar95"] - r_pre["mc_cvar95"])
        v_nz = [x for x in v_diffs if abs(x) > 1e-9]
        c_nz = [x for x in c_diffs if abs(x) > 1e-9]
        wilcoxon_tests[pol] = {
            "n_pairs": len(v_diffs),
            "mean_viol_delta_pp": round(sum(v_diffs) / max(len(v_diffs), 1), 3),
            "viol_wilcoxon_p": float(wilcoxon(v_nz).pvalue) if v_nz else 1.0,
            "mean_cvar95_delta": round(sum(c_diffs) / max(len(c_diffs), 1), 3),
            "cvar95_wilcoxon_p": float(wilcoxon(c_nz).pvalue) if c_nz else 1.0,
        }

    elapsed_s = time.perf_counter() - t0
    summary = {
        "n_mc_draws": N_MC,
        "mc_seed": MC_SEED,
        "elapsed_s": round(elapsed_s, 2),
        "bio_sensitivity_rows": len(bio_rows),
        "op_sensitivity_rows": len(op_rows),
        "mc_n12_rows": len(mc_n12_rows),
        "mc_ch4_rows": len(mc_ch4_rows),
        "wilcoxon_vs_predefuzz_a080": wilcoxon_tests,
    }
    (RESULTS_DIR / "stateful_sa_mc_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")

    # Write clean comprehensive Markdown report
    md = [
        "# Stateful Sensitivity Analysis & Monte Carlo Stress-Testing Report (`BA-VRP`)",
        "",
        f"Generated automatically by `run_stateful_sensitivity_montecarlo.py` in `{elapsed_s:.1f} s` ($N_{{\\text{{MC}}}} = {N_MC:,}$ draws per policy/regime, seed `{MC_SEED}`).",
        "",
        "## Part 1 — Stateful Biosecurity Sensitivity (`ba_n12_s01`, Pre-Defuzz vs. In-Solver Fuzzy at $\\alpha = 0.80$)",
        "",
        "| Study | Parameter | Value | $\\varepsilon$ | Pre Cost | Pre Claimed $\\Omega$ | Pre True Eff. $\\Omega$ | False Feas? | In-Solver Cost | In-Solver Eff. $\\Omega$ | TFN Spread $(\\Omega_R - \\Omega_M)$ |",
        "| :--- | :--- | :---: | :---: | ---: | ---: | ---: | :---: | ---: | ---: | ---: |",
    ]
    for r in bio_rows:
        md.append(
            f"| `{r['study']}` | `{r['param_name']}` | `{r['param_value']}` | {r['eps']} | "
            f"{r['pre_cost'] or '—'} | {r['pre_claimed_om'] or '—'} | {r['pre_true_eff_om'] or '—'} | "
            f"`{r['pre_false_feasible']}` | {r['ins_cost'] or '—'} | {r['ins_eff_om'] or '—'} | "
            f"{r['ins_tfn_spread_R_minus_M'] or '—'} |"
        )

    md.extend([
        "",
        "## Part 1B — Full Chapter 4 `(G1)–(G9)` Operational Sensitivity (`S4: c_wash x ws_cap`, `S5: t_reload x tw_scale`)",
        "",
        "| Study | Param A | Param B | $\\varepsilon$ | Feasible | Total Cost | Eff. $\\Omega$ | Trips | Trucks | Washes |",
        "| :--- | :--- | :--- | :---: | :---: | ---: | ---: | :---: | :---: | :---: |",
    ])
    for r in op_rows:
        md.append(
            f"| `{r['study']}` | `{r['param_a']}` | `{r['param_b']}` | {r['eps']} | `{r['feasible']}` | "
            f"{r['total_cost'] if r['total_cost'] != '' else 'INFEASIBLE'} | "
            f"{r['eff_om'] if r['eff_om'] != '' else '—'} | "
            f"{r['n_trips'] if r['n_trips'] != '' else '—'} | "
            f"{r['n_trucks'] if r['n_trucks'] != '' else '—'} | "
            f"{r['n_washes'] if r['n_washes'] != '' else '—'} |"
        )

    md.extend([
        "",
        "## Part 2A — Stateful Monte Carlo Stress-Test Across `ba_n12_s01..s10` (10-Instance Means, $N_{\\text{MC}} = 5,000$)",
        "",
        "### Paired Wilcoxon Tests vs. `A2-PreDefuzz_a080` (across all matched `(instance, regime, eps)` cells)",
        "",
        "| In-Solver Fuzzy Policy | Paired Cells | Mean Violation $\\Delta$ (pp) | Violation Wilcoxon $p$ | Mean $\\text{CVaR}_{95}$ $\\Delta$ | $\\text{CVaR}_{95}$ Wilcoxon $p$ |",
        "| :--- | :---: | ---: | ---: | ---: | ---: |",
    ])
    for pol, wt in wilcoxon_tests.items():
        md.append(
            f"| `{pol}` | {wt['n_pairs']} | {wt['mean_viol_delta_pp']:+.2f} pp | `{wt['viol_wilcoxon_p']:.2e}` | "
            f"{wt['mean_cvar95_delta']:+.3f} | `{wt['cvar95_wilcoxon_p']:.2e}` |"
        )

    md.extend([
        "",
        "| Stress Regime | $\\varepsilon$ | Policy | Mean Cost | Mean $\\Omega_{\\text{MC}}$ | Mean $P_{95}$ | Mean $\\text{CVaR}_{95}$ | Mean $P(\\Omega > \\varepsilon)$ | Mean $P(\\Omega > 50)$ |",
        "| :--- | :---: | :--- | ---: | ---: | ---: | ---: | ---: | ---: |",
    ])
    for r in mc_summary_rows:
        md.append(
            f"| `{r['regime']}` | {r['eps']} | `{r['policy']}` | {r['mean_cost']:.1f} | "
            f"{r['mean_mc_mean']:.2f} | {r['mean_mc_p95']:.2f} | {r['mean_mc_cvar95']:.2f} | "
            f"{r['mean_viol_pct']:.2f}% | {r['mean_cat50_pct']:.2f}% |"
        )

    md.extend([
        "",
        "## Part 2B — Stateful Monte Carlo Stress-Test on Full Chapter 4 `(G1)–(G9)` 24-Node Model ($N_{\\text{MC}} = 5,000$)",
        "",
        "| Stress Regime | $\\varepsilon$ | Policy | Cost | Ana. $\\Omega$ | Mean $\\Omega_{\\text{MC}}$ | $P_{95}$ | $\\text{CVaR}_{95}$ | $P_{99}$ | $P(\\Omega > \\varepsilon)$ | $P(\\Omega > 50)$ |",
        "| :--- | :---: | :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ])
    for r in mc_ch4_rows:
        md.append(
            f"| `{r['regime']}` | {r['eps']} | `{r['policy']}` | {r['cost']} | {r['analytical_omega']:.2f} | "
            f"{r['mc_mean']:.2f} | {r['mc_p95']:.2f} | {r['mc_cvar95']:.2f} | {r['mc_p99']:.2f} | "
            f"{r['prob_violate_eps_pct']:.2f}% | {r['prob_catastrophe_gt50_pct']:.2f}% |"
        )

    rep_path = RESULTS_DIR / "STATEFUL_SENSITIVITY_AND_MONTECARLO_REPORT.md"
    rep_path.write_text("\n".join(md) + "\n", encoding="utf-8")
    print(f"Wrote {rep_path} in {elapsed_s:.1f}s", flush=True)


if __name__ == "__main__":
    main()
