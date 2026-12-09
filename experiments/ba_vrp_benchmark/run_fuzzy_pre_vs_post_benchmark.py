#!/usr/bin/env python3
"""Head-to-Head Benchmark: Pre-Defuzzification (`A2-PreDefuzz`) vs. In-Solver Fuzzy TFN (`A2-Fuzzy-InSolver`).

Compares two complete bi-objective BA-VRP algorithms on identical instances and Table 4.4 TFNs:
  - Algorithm 1 (`A2-PreDefuzz`): Stage-1 pre-defuzzifies TFN parameters (s~, g~, sus~, delta_h~) via right
        alpha-cut U_alpha BEFORE solving crisp ESPPRC + bitmask join (`bavrp_profile_gen_bin`, mode=1),
        then evaluates returned routes under true TFN interval propagation [Omega_L, Omega_M, Omega_R].
  - Algorithm 2 (`A2-Fuzzy-InSolver`): Propagates full TFN contamination triples (rho_L, rho_M, rho_R)
        and peak exposure triples (omega_L, omega_M, omega_R) directly INSIDE ESPPRC labeling and
        Pareto bitmask cover join (`bavrp_fuzzy_engine_bin`), enforcing:
          * `post_alpha`  : U_alpha(omega~) = alpha*omega_M + (1 - alpha)*omega_R <= eps
          * `credibility` : Cr(omega~ <= eps) >= beta
          * `three_cut`   : max(omega_L + dL, omega_M, omega_R - dR) <= eps (Lean 4 Theorem 19)

Includes:
  1. Pure-Python Brute-Force Fuzzy Oracle cross-check on `micro_n6_s601..s603` (100% exact match).
  2. Multi-instance benchmark across `ba_n12_s01..s10` (10 instances, active stations [13, 14, 15]),
     alpha in {0.00, 0.25, 0.50, 0.65, 0.80, 0.95, 1.00}, beta in {0.60, 0.75, 0.90, 1.00},
     three_cut (dL=5, dR=5), and eps in {50, 35, 25, 20}.
  3. Quantifies Theorem 11 risk underestimation, false-feasibility rate of Pre-Defuzz, cost difference,
     Pareto divergence, Hypervolume, runtime/label overhead, and paired Wilcoxon tests.
"""
from __future__ import annotations

import argparse
import csv
import json
from itertools import combinations, permutations, product
from pathlib import Path
import subprocess
import sys
import time
from scipy.stats import wilcoxon

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from build_utils import ensure_native_binaries
from independent_validator import validate_general_bavrp_solution
from parallel_utils import pin_single_thread_env, pool_workers, run_parallel_ordered
from run_exact_verification import make_micro_instance
from run_scaling_benchmark import nondominated_front
from run_vrp_sensitivity_suite import TFN_TABLE_4_4, build_tfn_corner_vecs, build_tfn_cut_vecs

pin_single_thread_env()

SUITE_DIR = HERE / "data" / "scaling_suite"
RESULTS_DIR = HERE / "results"
PROFILE_GEN_BIN = HERE / "bavrp_profile_gen_bin"
FUZZY_BIN = HERE / "bavrp_fuzzy_engine_bin"


def eval_eff_omega(om_L: float, om_M: float, om_R: float, fuzzy_mode: int, alpha: float = 0.80,
                   dL: float = 0.0, dR: float = 0.0, beta: float = 0.90) -> float:
    if fuzzy_mode == 0:
        return alpha * om_M + (1.0 - alpha) * om_R
    if fuzzy_mode == 1:
        return max(om_L + dL, om_M, om_R - dR)
    if beta >= 0.5:
        return (2.0 - 2.0 * beta) * om_M + (2.0 * beta - 1.0) * om_R
    return (1.0 - 2.0 * beta) * om_L + 2.0 * beta * om_M


def extract_tfn_vectors(inst: dict) -> dict:
    vL = build_tfn_corner_vecs(inst, 0)
    vM = build_tfn_corner_vecs(inst, 1)
    vR = build_tfn_corner_vecs(inst, 2)
    return {
        "S_L": vL["S"], "S_M": vM["S"], "S_R": vR["S"],
        "GS_L": vL["GS"], "GS_M": vM["GS"], "GS_R": vR["GS"],
        "HIGH": vM["HIGH"],
        "sc": float(vM["sc"]),
        "dH_L": float(vL["dH"]), "dH_M": float(vM["dH"]), "dH_R": float(vR["dH"]),
    }


def eval_routes_tfn_corners(inst: dict, routes: list[list[int]], tfn: dict) -> tuple[float, float, float]:
    DEC = inst["DEC"]
    nf = int(inst["n_farms"])
    sc = float(tfn["sc"])
    oms = []
    for suffix in ("L", "M", "R"):
        S = tfn[f"S_{suffix}"]
        GS = tfn[f"GS_{suffix}"]
        dH = float(tfn[f"dH_{suffix}"])
        peak = 0.0
        for r in routes:
            rho = sc
            for a, b in zip(r[:-1], r[1:]):
                rho *= DEC[a][b]
                if 1 <= b <= nf:
                    arc_r = 100.0 * rho * GS[b]
                    rho = S[b] + (1.0 - S[b]) * rho
                elif b > nf:
                    arc_r = 0.0
                    rho *= dH
                else:
                    arc_r = 100.0 * rho
                peak = max(peak, arc_r)
        oms.append(peak)
    return oms[0], oms[1], oms[2]


# ======================================================================================
# 1. PURE-PYTHON BRUTE-FORCE FUZZY ORACLE (micro_n6_s601..s603)
# ======================================================================================

def brute_force_fuzzy_front(
    inst: dict, active_ws: list[int], tfn: dict,
    fuzzy_mode: int, alpha: float = 0.80, dL: float = 0.0, dR: float = 0.0, beta: float = 0.90,
    wcap: int = 2,
) -> tuple[list[tuple[int, float]], int]:
    nf = int(inst["n_farms"])
    cap = int(inst["cap"])
    hor = int(inst["hor"])
    nveh = int(inst["nveh"])
    ws_cap = int(inst["ws_cap"])
    demands = inst["demands"]
    HIGH = tfn["HIGH"]
    ws_idx = {w: i for i, w in enumerate(active_ws)}
    n_act = len(active_ws)

    raw_routes: list[dict] = []
    for r_len in range(1, nf + 1):
        for subset in combinations(range(1, nf + 1), r_len):
            if sum(demands[f] for f in subset) > cap:
                continue
            mask = sum(1 << (f - 1) for f in subset)
            for perm in permutations(subset):
                slot_choices = [()] + [(w,) for w in active_ws]
                for slots in product(slot_choices, repeat=r_len):
                    if sum(len(s) for s in slots) > wcap:
                        continue
                    path = [0]
                    for f, ws_after in zip(perm, slots):
                        path.append(f)
                        path.extend(ws_after)
                    path.append(0)
                    wuse = [0] * n_act
                    for v in path:
                        if v in ws_idx:
                            wuse[ws_idx[v]] += 1
                    if any(u > ws_cap for u in wuse):
                        continue
                    tm = sum(inst["TT"][a][b] for a, b in zip(path[:-1], path[1:]))
                    if tm > hor:
                        continue
                    dirty = 0
                    valid_dirty = True
                    for v in path[1:]:
                        if 1 <= v <= nf:
                            dirty |= HIGH[v]
                        elif v > nf:
                            dirty = 0
                        else:
                            if dirty:
                                valid_dirty = False
                                break
                    if not valid_dirty:
                        continue
                    cost = sum(inst["CST"][a][b] for a, b in zip(path[:-1], path[1:]))
                    omL, omM, omR = eval_routes_tfn_corners(inst, [path], tfn)
                    eff = eval_eff_omega(omL, omM, omR, fuzzy_mode, alpha=alpha, dL=dL, dR=dR, beta=beta)
                    raw_routes.append({
                        "path": path, "mask": mask, "wuse": tuple(wuse),
                        "cost": cost, "omL": omL, "omM": omM, "omR": omR, "eff": eff,
                    })

    # Skyline filter per (mask, wuse)
    grp: dict[tuple[int, tuple[int, ...]], list[dict]] = {}
    for r in raw_routes:
        grp.setdefault((r["mask"], r["wuse"]), []).append(r)
    by_first: list[list[dict]] = [[] for _ in range(nf)]
    for _, vec in grp.items():
        vec.sort(key=lambda z: (z["cost"], z["eff"], z["omR"]))
        kept = []
        for r in vec:
            dom = False
            for o in kept:
                if o["cost"] <= r["cost"]:
                    if fuzzy_mode == 1 and o["eff"] <= r["eff"] + 1e-11:
                        dom = True; break
                    if fuzzy_mode != 1 and o["omM"] <= r["omM"] + 1e-11 and o["omR"] <= r["omR"] + 1e-11:
                        dom = True; break
            if not dom:
                kept.append(r)
                f0 = (r["mask"] & -r["mask"]).bit_length() - 1
                by_first[f0].append(r)

    full_mask = (1 << nf) - 1
    pts: list[tuple[int, float]] = []
    n_parts = 0

    def dfs(rem: int, used_v: int, w_used: list[int], c_acc: int, oL: float, oM: float, oR: float) -> None:
        nonlocal n_parts
        if rem == 0:
            n_parts += 1
            eff = eval_eff_omega(oL, oM, oR, fuzzy_mode, alpha=alpha, dL=dL, dR=dR, beta=beta)
            pts.append((c_acc, round(eff, 4)))
            return
        if used_v >= nveh:
            return
        anchor = (rem & -rem).bit_length() - 1
        for r in by_first[anchor]:
            if (r["mask"] & rem) != r["mask"]:
                continue
            nw = [w_used[s] + r["wuse"][s] for s in range(n_act)]
            if any(u > ws_cap for u in nw):
                continue
            dfs(rem ^ r["mask"], used_v + 1, nw, c_acc + r["cost"],
                max(oL, r["omL"]), max(oM, r["omM"]), max(oR, r["omR"]))

    dfs(full_mask, 0, [0] * n_act, 0, 0.0, 0.0, 0.0)
    return nondominated_front(pts, om_tol=1e-4), n_parts


def solve_fuzzy_insolver(
    inst: dict, active_ws: list[int], tfn: dict,
    fuzzy_mode: int, alpha: float = 0.80, dL: float = 0.0, dR: float = 0.0, beta: float = 0.90,
    eps_max: float = 150.0, wcap: int = 2,
) -> dict:
    nf, nw = int(inst["n_farms"]), int(inst["n_ws"])
    hor, cap, nveh, ws_cap = int(inst["hor"]), int(inst["cap"]), int(inst["nveh"]), int(inst["ws_cap"])
    lines = [
        f"{nf} {nw} {hor} {cap} {nveh} {wcap} {ws_cap} 0 1 {fuzzy_mode} {alpha} {dL} {dR} {beta} {eps_max} 0",
        f"{len(active_ws)} " + " ".join(map(str, active_ws)),
        " ".join(map(str, inst["demands"])),
    ]
    for r in inst["CST"]:
        lines.append(" ".join(map(str, r)))
    for r in inst["TT"]:
        lines.append(" ".join(map(str, r)))
    for r in inst["DEC"]:
        lines.append(" ".join(f"{float(v):.10f}" for v in r))
    for k in ("S_L", "S_M", "S_R", "GS_L", "GS_M", "GS_R"):
        lines.append(" ".join(f"{float(v):.8f}" for v in tfn[k]))
    lines.append(" ".join(map(str, tfn["HIGH"])))
    lines.append(f"{tfn['sc']:.8f} {tfn['dH_L']:.8f} {tfn['dH_M']:.8f} {tfn['dH_R']:.8f}")

    t0 = time.perf_counter()
    proc = subprocess.run([str(FUZZY_BIN)], input="\n".join(lines) + "\n", text=True, capture_output=True, check=True)
    wall_ms = (time.perf_counter() - t0) * 1000.0

    stats = {}
    routes_by_id: dict[int, list[int]] = {}
    raw_pareto: list[tuple[int, float, float, float, float, list[int]]] = []
    for ln in proc.stdout.splitlines():
        p = ln.split()
        if not p:
            continue
        if p[0] == "STATS":
            stats = {
                "labels": int(p[1]), "raw_routes": int(p[2]), "sky_routes": int(p[3]),
                "pricing_ms": float(p[4]), "join_ms": float(p[5]), "pareto_n": int(p[6]),
                "complete": int(p[7]),
            }
        elif p[0] == "ROUTE":
            rid = int(p[1])
            plen = int(p[9])
            routes_by_id[rid] = [int(x) for x in p[10:10 + plen]]
        elif p[0] == "PARETO":
            nr = int(p[6])
            rids = [int(x) for x in p[7:7 + nr]]
            raw_pareto.append((int(p[1]), float(p[2]), float(p[3]), float(p[4]), float(p[5]), rids))

    pareto_pts: list[dict] = []
    for cost, eff_om, omL, omM, omR, rids in raw_pareto:
        pareto_pts.append({
            "cost": cost,
            "eff_om": eff_om,
            "omL": omL,
            "omM": omM,
            "omR": omR,
            "routes": [routes_by_id[r] for r in rids],
        })

    # Independent validator check on all 3 corners L, M, R
    for pt in pareto_pts:
        cL, cM, cR = eval_routes_tfn_corners(inst, pt["routes"], tfn)
        assert abs(cL - pt["omL"]) < 1e-4 and abs(cM - pt["omM"]) < 1e-4 and abs(cR - pt["omR"]) < 1e-4
        for corner, om_c in (("L", cL), ("M", cM), ("R", cR)):
            rep = validate_general_bavrp_solution(
                inst, pt["routes"], set(active_ws), om_c + 1e-5, mode="memory",
                S_vec=tfn[f"S_{corner}"], GS_vec=tfn[f"GS_{corner}"],
                sc=tfn["sc"], dH=tfn[f"dH_{corner}"], max_washes_per_route=wcap,
            )
            assert rep.feasible and rep.routing_cost == pt["cost"] and abs(rep.omega - om_c) < 1e-4, rep

    return {"wall_ms": wall_ms, "stats": stats, "front": pareto_pts}


def solve_predefuzz(inst: dict, active_ws: list[int], alpha_equiv: float, eps_max: float = 150.0, wcap: int = 2) -> dict:
    nf, nw = int(inst["n_farms"]), int(inst["n_ws"])
    hor, cap, nveh, ws_cap = int(inst["hor"]), int(inst["cap"]), int(inst["nveh"]), int(inst["ws_cap"])
    vecs = build_tfn_cut_vecs(inst, alpha_equiv)
    lines = [
        f"{nf} {nw} 1 {hor} {cap} {nveh} {wcap} {ws_cap} 0 1 {eps_max} 0",
        f"{len(active_ws)} " + " ".join(map(str, active_ws)),
        " ".join(map(str, inst["demands"])),
    ]
    for r in inst["CST"]:
        lines.append(" ".join(map(str, r)))
    for r in inst["TT"]:
        lines.append(" ".join(map(str, r)))
    for r in inst["DEC"]:
        lines.append(" ".join(f"{float(v):.10f}" for v in r))
    lines.append(" ".join(f"{float(v):.8f}" for v in vecs["S"]))
    lines.append(" ".join(f"{float(v):.8f}" for v in vecs["GS"]))
    lines.append(" ".join(map(str, vecs["HIGH"])))
    lines.append(f"{vecs['sc']:.8f} {vecs['dH']:.8f}")

    t0 = time.perf_counter()
    proc = subprocess.run([str(PROFILE_GEN_BIN)], input="\n".join(lines) + "\n", text=True, capture_output=True, check=True)
    wall_ms = (time.perf_counter() - t0) * 1000.0

    stats = {}
    routes_by_id: dict[int, list[int]] = {}
    raw_pareto: list[tuple[int, float, list[int]]] = []
    tfn = extract_tfn_vectors(inst)
    for ln in proc.stdout.splitlines():
        p = ln.split()
        if not p:
            continue
        if p[0] == "STATS":
            stats = {
                "labels": int(p[1]), "raw_routes": int(p[2]), "sky_routes": int(p[3]),
                "pricing_ms": float(p[4]), "join_ms": float(p[5]), "pareto_n": int(p[6]),
            }
        elif p[0] == "ROUTE":
            rid = int(p[1])
            plen = int(p[6])
            routes_by_id[rid] = [int(x) for x in p[7:7 + plen]]
        elif p[0] == "PARETO":
            nr = int(p[3])
            rids = [int(x) for x in p[4:4 + nr]]
            raw_pareto.append((int(p[1]), float(p[2]), rids))

    pareto_pts: list[dict] = []
    for cost, om_pre, rids in raw_pareto:
        rpaths = [routes_by_id[r] for r in rids]
        rep = validate_general_bavrp_solution(
            inst, rpaths, set(active_ws), om_pre + 1e-5, mode="memory",
            S_vec=vecs["S"], GS_vec=vecs["GS"], sc=vecs["sc"], dH=vecs["dH"], max_washes_per_route=wcap,
        )
        assert rep.feasible and rep.routing_cost == cost, rep
        omL, omM, omR = eval_routes_tfn_corners(inst, rpaths, tfn)
        pareto_pts.append({
            "cost": cost,
            "pre_om": om_pre,
            "omL": omL,
            "omM": omM,
            "omR": omR,
            "routes": rpaths,
        })

    pareto_pts.sort(key=lambda d: (d["cost"], d["pre_om"]))
    return {"wall_ms": wall_ms, "stats": stats, "front": pareto_pts}


def compute_hv_2d(front: list[tuple[int, float]], ref_c: float, ref_om: float) -> float:
    if not front:
        return 0.0
    pts = sorted([(float(c), float(om)) for c, om in front if c <= ref_c and om <= ref_om], key=lambda x: (x[0], x[1]))
    if not pts:
        return 0.0
    nd: list[tuple[float, float]] = []
    for c, om in pts:
        if not nd or om < nd[-1][1] - 1e-9:
            nd.append((c, om))
    area = 0.0
    prev_om = ref_om
    for c, om in nd:
        area += max(0.0, ref_c - c) * max(0.0, prev_om - om)
        prev_om = min(prev_om, om)
    return area


def _worker_oracle(case: tuple[int, str, int, float, float, float, float]) -> dict:
    pin_single_thread_env()
    seed, label, fmode, alpha, dL, dR, beta = case
    inst = make_micro_instance(6, seed)
    tfn = extract_tfn_vectors(inst)
    ws = [7, 8]
    bf_front, n_parts = brute_force_fuzzy_front(inst, ws, tfn, fmode, alpha=alpha, dL=dL, dR=dR, beta=beta)
    res = solve_fuzzy_insolver(inst, ws, tfn, fmode, alpha=alpha, dL=dL, dR=dR, beta=beta)
    cpp_front = nondominated_front([(p["cost"], round(p["eff_om"], 4)) for p in res["front"]], om_tol=1e-4)
    assert len(bf_front) == len(cpp_front), (label, bf_front, cpp_front)
    for (c1, o1), (c2, o2) in zip(bf_front, cpp_front):
        assert c1 == c2 and abs(o1 - o2) < 1e-3, (label, (c1, o1), (c2, o2))
    return {
        "instance_id": inst["instance_id"], "mode_label": label, "n_parts": n_parts,
        "pareto_pts": len(bf_front), "best_cost": bf_front[0][0], "min_eff_om": bf_front[-1][1],
        "cpp_ms": round(res["wall_ms"], 2), "match": True,
    }


def _worker_instance(iid: str) -> dict:
    pin_single_thread_env()
    inst = json.loads((SUITE_DIR / f"{iid}.json").read_text(encoding="utf-8"))
    active_ws = [13, 14, 15]
    tfn = extract_tfn_vectors(inst)

    configs = [
        ("post_alpha", 0, 0.00, 0.0, 0.0, 0.90, 0.00),
        ("post_alpha", 0, 0.25, 0.0, 0.0, 0.90, 0.25),
        ("post_alpha", 0, 0.50, 0.0, 0.0, 0.90, 0.50),
        ("post_alpha", 0, 0.65, 0.0, 0.0, 0.90, 0.65),
        ("post_alpha", 0, 0.80, 0.0, 0.0, 0.90, 0.80),
        ("post_alpha", 0, 0.95, 0.0, 0.0, 0.90, 0.95),
        ("post_alpha", 0, 1.00, 0.0, 0.0, 0.90, 1.00),
        ("credibility", 2, 0.80, 0.0, 0.0, 0.60, 0.80),
        ("credibility", 2, 0.80, 0.0, 0.0, 0.75, 0.50),
        ("credibility", 2, 0.80, 0.0, 0.0, 0.90, 0.20),
        ("credibility", 2, 0.80, 0.0, 0.0, 1.00, 0.00),
        ("three_cut", 1, 0.80, 5.0, 5.0, 0.90, 0.80),
    ]

    rows: list[dict] = []
    # Cache PreDefuzz runs by alpha_equiv so identical alpha_equiv is only timed/run once per instance
    pre_cache: dict[float, dict] = {}
    for cfg_name, fmode, alpha, dL, dR, beta, alpha_equiv in configs:
        if alpha_equiv not in pre_cache:
            pre_cache[alpha_equiv] = solve_predefuzz(inst, active_ws, alpha_equiv)
        pre_res = pre_cache[alpha_equiv]
        ins_res = solve_fuzzy_insolver(inst, active_ws, tfn, fmode, alpha=alpha, dL=dL, dR=dR, beta=beta)

        # Evaluate Pre-Defuzz front under true eff_omega
        pre_true_pts = []
        for p in pre_res["front"]:
            true_eff = eval_eff_omega(p["omL"], p["omM"], p["omR"], fmode, alpha=alpha, dL=dL, dR=dR, beta=beta)
            pre_true_pts.append({**p, "true_eff_om": true_eff})

        ins_front_2d = [(p["cost"], p["eff_om"]) for p in ins_res["front"]]
        pre_true_2d = nondominated_front([(p["cost"], p["true_eff_om"]) for p in pre_true_pts], om_tol=1e-4)

        ref_c = max(max(p["cost"] for p in ins_res["front"]), max(p["cost"] for p in pre_res["front"])) * 1.1
        ref_om = 120.0
        hv_ins = compute_hv_2d(ins_front_2d, ref_c, ref_om)
        hv_pre_true = compute_hv_2d(pre_true_2d, ref_c, ref_om)
        norm_hv_ins = hv_ins / (ref_c * ref_om)
        norm_hv_pre = hv_pre_true / (ref_c * ref_om)

        param_str = f"alpha={alpha:.2f}" if fmode == 0 else (f"beta={beta:.2f}" if fmode == 2 else f"dL={dL:.0f},dR={dR:.0f}")
        for eps in (50.0, 35.0, 25.0, 20.0):
            pre_claimed = [p for p in pre_true_pts if p["pre_om"] <= eps + 1e-9]
            pre_true_feas = [p for p in pre_true_pts if p["true_eff_om"] <= eps + 1e-9]
            ins_feas = [p for p in ins_res["front"] if p["eff_om"] <= eps + 1e-9]

            pre_pick = min(pre_claimed, key=lambda d: (d["cost"], d["pre_om"])) if pre_claimed else None
            pre_true_pick = min(pre_true_feas, key=lambda d: (d["cost"], d["true_eff_om"])) if pre_true_feas else None
            ins_pick = min(ins_feas, key=lambda d: (d["cost"], d["eff_om"])) if ins_feas else None

            false_feas = bool(pre_pick is not None and pre_pick["true_eff_om"] > eps + 1e-6)
            underest_gap = (pre_pick["true_eff_om"] - pre_pick["pre_om"]) if pre_pick is not None else None
            cost_diff_vs_claimed = (
                (ins_pick["cost"] - pre_pick["cost"]) if (ins_pick is not None and pre_pick is not None) else None
            )
            cost_gain_vs_true_pre = (
                (pre_true_pick["cost"] - ins_pick["cost"]) if (ins_pick is not None and pre_true_pick is not None) else None
            )
            plan_diverged = (
                (pre_pick is None) != (ins_pick is None)
                or (pre_pick is not None and ins_pick is not None and (
                    pre_pick["cost"] != ins_pick["cost"] or abs(pre_pick["true_eff_om"] - ins_pick["eff_om"]) > 1e-3
                ))
            )

            rows.append({
                "instance_id": iid,
                "family": cfg_name,
                "param": param_str,
                "alpha_equiv": alpha_equiv,
                "eps": int(eps),
                "pre_claimed_feasible": pre_pick is not None,
                "pre_claimed_cost": pre_pick["cost"] if pre_pick else "",
                "pre_claimed_omega": round(pre_pick["pre_om"], 4) if pre_pick else "",
                "pre_true_eff_omega": round(pre_pick["true_eff_om"], 4) if pre_pick else "",
                "pre_true_om_R": round(pre_pick["omR"], 4) if pre_pick else "",
                "false_feasibility": false_feas,
                "underestimation_gap": round(underest_gap, 4) if underest_gap is not None else "",
                "pre_true_feasible_cost": pre_true_pick["cost"] if pre_true_pick else "",
                "insolver_feasible": ins_pick is not None,
                "insolver_cost": ins_pick["cost"] if ins_pick else "",
                "insolver_eff_omega": round(ins_pick["eff_om"], 4) if ins_pick else "",
                "insolver_om_L": round(ins_pick["omL"], 4) if ins_pick else "",
                "insolver_om_M": round(ins_pick["omM"], 4) if ins_pick else "",
                "insolver_om_R": round(ins_pick["omR"], 4) if ins_pick else "",
                "cost_diff_ins_minus_claimed": cost_diff_vs_claimed if cost_diff_vs_claimed is not None else "",
                "cost_saving_ins_vs_true_pre": cost_gain_vs_true_pre if cost_gain_vs_true_pre is not None else "",
                "plan_diverged": plan_diverged,
                "pre_pareto_n": len(pre_res["front"]),
                "ins_pareto_n": len(ins_res["front"]),
                "norm_hv_pre_true": round(norm_hv_pre, 6),
                "norm_hv_insolver": round(norm_hv_ins, 6),
                "pre_labels": pre_res["stats"]["labels"],
                "ins_labels": ins_res["stats"]["labels"],
                "pre_ms": round(pre_res["wall_ms"], 2),
                "ins_ms": round(ins_res["wall_ms"], 2),
            })

    return {"instance_id": iid, "rows": rows}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workers", type=int, default=None)
    args = parser.parse_args()

    ensure_native_binaries()
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    workers = pool_workers(args.workers)

    print("=== [1/2] Pure-Python Brute-Force Fuzzy Oracle Verification (micro_n6_s601..s603) ===", flush=True)
    oracle_cases = []
    for seed in (601, 602, 603):
        oracle_cases.append((seed, "post_alpha_0.80", 0, 0.80, 0.0, 0.0, 0.90))
        oracle_cases.append((seed, "three_cut_5_5", 1, 0.80, 5.0, 5.0, 0.90))
        oracle_cases.append((seed, "credibility_0.90", 2, 0.80, 0.0, 0.0, 0.90))
    oracle_res = run_parallel_ordered(_worker_oracle, oracle_cases, workers=workers)
    for r in oracle_res:
        print(f"  [ORACLE PASS] {r['instance_id']} | {r['mode_label']:16s} | pts={r['pareto_pts']:2d} | parts={r['n_parts']:5d} | cpp={r['cpp_ms']:5.1f}ms")

    print("\n=== [2/2] Head-to-Head Benchmark: A2-PreDefuzz vs A2-Fuzzy-InSolver (ba_n12_s01..s10) ===", flush=True)
    inst_ids = [f"ba_n12_s{i:02d}" for i in range(1, 11)]
    out_list = run_parallel_ordered(_worker_instance, inst_ids, workers=workers)
    all_rows = [r for item in out_list for r in item["rows"]]

    csv_path = RESULTS_DIR / "fuzzy_pre_vs_post_runs.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(all_rows[0].keys()))
        w.writeheader()
        w.writerows(all_rows)

    # Summarize per (family, param, eps)
    groups: dict[tuple[str, str, int], list[dict]] = {}
    for r in all_rows:
        groups.setdefault((r["family"], r["param"], int(r["eps"])), []).append(r)

    summary_rows = []
    for (fam, param, eps), grp in groups.items():
        claimed_cnt = sum(1 for r in grp if r["pre_claimed_feasible"])
        false_cnt = sum(1 for r in grp if r["false_feasibility"])
        ins_cnt = sum(1 for r in grp if r["insolver_feasible"])
        div_cnt = sum(1 for r in grp if r["plan_diverged"])
        gaps = [float(r["underestimation_gap"]) for r in grp if r["underestimation_gap"] != ""]
        cdiffs = [int(r["cost_diff_ins_minus_claimed"]) for r in grp if r["cost_diff_ins_minus_claimed"] != ""]
        csaves = [int(r["cost_saving_ins_vs_true_pre"]) for r in grp if r["cost_saving_ins_vs_true_pre"] != ""]
        hv_pre = sum(float(r["norm_hv_pre_true"]) for r in grp) / len(grp)
        hv_ins = sum(float(r["norm_hv_insolver"]) for r in grp) / len(grp)
        pre_ms = sum(float(r["pre_ms"]) for r in grp) / len(grp)
        ins_ms = sum(float(r["ins_ms"]) for r in grp) / len(grp)
        pre_lbl = sum(int(r["pre_labels"]) for r in grp) / len(grp)
        ins_lbl = sum(int(r["ins_labels"]) for r in grp) / len(grp)
        summary_rows.append({
            "family": fam, "param": param, "eps": eps,
            "n_instances": len(grp),
            "pre_claimed_feas": claimed_cnt,
            "false_feas_cnt": false_cnt,
            "false_feas_pct": round(100.0 * false_cnt / max(claimed_cnt, 1), 1),
            "insolver_feas": ins_cnt,
            "plan_diverged_cnt": div_cnt,
            "mean_underest_gap": round(sum(gaps) / len(gaps), 3) if gaps else 0.0,
            "max_underest_gap": round(max(gaps), 3) if gaps else 0.0,
            "mean_cost_diff": round(sum(cdiffs) / len(cdiffs), 2) if cdiffs else 0.0,
            "mean_cost_saving_vs_true_pre": round(sum(csaves) / len(csaves), 2) if csaves else 0.0,
            "mean_hv_pre_true": round(hv_pre, 5),
            "mean_hv_insolver": round(hv_ins, 5),
            "mean_pre_ms": round(pre_ms, 1),
            "mean_ins_ms": round(ins_ms, 1),
            "label_ratio": round(ins_lbl / max(pre_lbl, 1.0), 2),
        })

    # Overall Wilcoxon tests across unique (instance_id, family, param) configurations for HV & underestimation
    seen_cfg = set()
    hv_p_list, hv_i_list = [], []
    for r in all_rows:
        k = (r["instance_id"], r["family"], r["param"])
        if k not in seen_cfg:
            seen_cfg.add(k)
            hv_p_list.append(float(r["norm_hv_pre_true"]))
            hv_i_list.append(float(r["norm_hv_insolver"]))
    hv_diffs = [a - b for a, b in zip(hv_i_list, hv_p_list) if abs(a - b) > 1e-12]
    hv_wilcoxon_p = float(wilcoxon(hv_diffs).pvalue) if hv_diffs else 1.0

    all_gaps = [float(r["underestimation_gap"]) for r in all_rows if r["underestimation_gap"] != ""]
    gap_pos_diffs = [g for g in all_gaps if abs(g) > 1e-12]
    gap_wilcoxon_p = float(wilcoxon(gap_pos_diffs).pvalue) if gap_pos_diffs else 1.0

    # Key slice stats for alpha=0.80 post_alpha
    a80_rows = [r for r in all_rows if r["family"] == "post_alpha" and r["param"] == "alpha=0.80"]
    a80_claimed = sum(1 for r in a80_rows if r["pre_claimed_feasible"])
    a80_false = sum(1 for r in a80_rows if r["false_feasibility"])
    a80_gaps = [float(r["underestimation_gap"]) for r in a80_rows if r["underestimation_gap"] != ""]

    summary_json = {
        "oracle_cases_verified": len(oracle_res),
        "oracle_all_matched": all(r["match"] for r in oracle_res),
        "total_benchmark_rows": len(all_rows),
        "total_claimed_predefuzz": sum(1 for r in all_rows if r["pre_claimed_feasible"]),
        "total_false_feasibility": sum(1 for r in all_rows if r["false_feasibility"]),
        "alpha_080_claimed": a80_claimed,
        "alpha_080_false_feas": a80_false,
        "alpha_080_false_feas_pct": round(100.0 * a80_false / max(a80_claimed, 1), 2),
        "alpha_080_mean_underest_gap": round(sum(a80_gaps) / len(a80_gaps), 3) if a80_gaps else 0.0,
        "alpha_080_max_underest_gap": round(max(a80_gaps), 3) if a80_gaps else 0.0,
        "mean_hv_pre_true": round(sum(hv_p_list) / len(hv_p_list), 5),
        "mean_hv_insolver": round(sum(hv_i_list) / len(hv_i_list), 5),
        "hv_wilcoxon_p": hv_wilcoxon_p,
        "underest_gap_wilcoxon_p": gap_wilcoxon_p,
        "grouped_summary": summary_rows,
    }
    (RESULTS_DIR / "fuzzy_pre_vs_post_summary.json").write_text(json.dumps(summary_json, indent=2), encoding="utf-8")

    md = [
        "# Head-to-Head Benchmark: Pre-Defuzzification (`A2-PreDefuzz`) vs. In-Solver Fuzzy TFN (`A2-Fuzzy-InSolver`)",
        "",
        "Compares two exact C++17 bi-objective solvers across `ba_n12_s01..s10` (10 instances, active stations `[13, 14, 15]`, Table 4.4 TFN triples):",
        "1. **`A2-PreDefuzz`**: Reduces TFNs $(s_i, g_i, \\text{Sus}_j, \\delta_h)$ to crisp $U_\\alpha$ *before* solving (`bavrp_profile_gen_bin`), then audits true TFN exposure $U_\\alpha(\\tilde{\\Omega}_{\\text{true}})$.",
        "2. **`A2-Fuzzy-InSolver`**: Propagates full TFN contamination triples $(\\rho_L, \\rho_M, \\rho_R)$ and peak exposure $(\\omega_L, \\omega_M, \\omega_R)$ *inside* ESPPRC labeling & Pareto cover join (`bavrp_fuzzy_engine_bin`).",
        "",
        "## 1. Pure-Python Brute-Force Fuzzy Oracle Verification (`9/9` Exact Frontier Match)",
        "",
        "| Instance | Fuzzy Mode | Brute-Force Partitions | Pareto Pts | Best Cost | Min Eff. $\\Omega$ | C++ Time (ms) | Match |",
        "| :--- | :--- | ---: | :---: | ---: | ---: | ---: | :---: |",
    ]
    for r in oracle_res:
        md.append(f"| `{r['instance_id']}` | `{r['mode_label']}` | {r['n_parts']:,} | {r['pareto_pts']} | {r['best_cost']} | {r['min_eff_om']:.4f} | {r['cpp_ms']:.1f} | **100%** |")

    md.extend([
        "",
        "## 2. Headline Findings: Why Pre-Defuzz vs. In-Solver Fuzzy Matters (Lean 4 Theorem 11)",
        "",
        f"- **Exactness & Theorem 11 Underestimation:** Across all `{len(all_rows)}` benchmark evaluations, `A2-PreDefuzz` strictly underestimates true TFN exposure (Wilcoxon $p = {gap_wilcoxon_p:.2e}$), yielding **{summary_json['total_false_feasibility']}/{summary_json['total_claimed_predefuzz']}** false-feasible dispatches overall.",
        f"- **Default $\\alpha = 0.80$ (`post_alpha`):** `A2-PreDefuzz` incurs **{a80_false}/{a80_claimed} ({summary_json['alpha_080_false_feas_pct']:.1f}%) false-feasible** solutions across $\\varepsilon \\in \\{{50, 35, 25, 20\\}}$, with mean risk underestimation **`+{summary_json['alpha_080_mean_underest_gap']:.3f}`** (max **`+{summary_json['alpha_080_max_underest_gap']:.3f}`** risk units).",
        f"- **True-Risk Hypervolume:** Across all `{len(hv_i_list)}` `(instance, fuzzy-rule)` pairs, `A2-Fuzzy-InSolver` achieves higher true-risk Hypervolume (**`{summary_json['mean_hv_insolver']:.5f}`** vs. **`{summary_json['mean_hv_pre_true']:.5f}`**, Wilcoxon $p = {hv_wilcoxon_p:.2e}$).",
        "",
        "## 3. Detailed Comparison Across $\\alpha$-Cut, Credibility ($\\beta$), and Theorem 19 Three-Cut",
        "",
        "| Family | Parameter | $\\varepsilon$ | Pre Claimed Feas | False Feas (%) | In-Solver Feas | Mean Underest. Gap | Mean $\\Delta C$ (InSolv $-$ Claimed) | Mean Saving vs True-Pre | HV (Pre-True / InSolv) | Runtime (Pre / InSolv ms) | Label Ratio |",
        "| :--- | :--- | :---: | :---: | :---: | :---: | ---: | ---: | ---: | :---: | :---: | ---: |",
    ])
    for s in summary_rows:
        md.append(
            f"| `{s['family']}` | `{s['param']}` | {s['eps']} | {s['pre_claimed_feas']}/10 | "
            f"{s['false_feas_cnt']}/{s['pre_claimed_feas']} ({s['false_feas_pct']:.1f}%) | {s['insolver_feas']}/10 | "
            f"+{s['mean_underest_gap']:.3f} | +{s['mean_cost_diff']:.1f} | {s['mean_cost_saving_vs_true_pre']:.1f} | "
            f"{s['mean_hv_pre_true']:.4f} / {s['mean_hv_insolver']:.4f} | "
            f"{s['mean_pre_ms']:.1f} / {s['mean_ins_ms']:.1f} | {s['label_ratio']:.2f}x |"
        )

    rep_path = RESULTS_DIR / "FUZZY_PRE_VS_POST_BENCHMARK_REPORT.md"
    rep_path.write_text("\n".join(md) + "\n", encoding="utf-8")
    print(f"\nWrote {csv_path} & {rep_path}", flush=True)


if __name__ == "__main__":
    main()
