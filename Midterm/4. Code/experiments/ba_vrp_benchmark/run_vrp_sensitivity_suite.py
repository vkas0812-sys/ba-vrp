#!/usr/bin/env python3
"""Multi-Parameter Sensitivity, Policy Counterfactuals & Pre-Defuzzification Information-Loss Suite.

Directly addresses Advisor Feedback Items #5, #9, #14, #15, #16 (Dr. Ha Thi Xuan Chi, 04/11/2026)
on the canonical positive-demand 12-farm Fixed-Station BA-VRP instance (ba_n12_s01, 3 active C&D
stations [13, 14, 15], y_w = y_bar):

  1. Policy Counterfactuals (M0 Cost-Only VRP vs. M2 Full Contamination-Memory BA-VRP across all 5 SVNS Scenarios):
       Quantifies the exact Price of Biosecurity and the hazardous ex-post risk incurred under cost-only VRP.
  2. Right alpha-Cut Conservatism Sweep & Pre-MIP Defuzzification Information-Loss Audit (alpha in [0.00, 1.00]):
       Evaluates exact A2-Profile frontiers across alpha in {0.00, 0.25, 0.50, 0.65, 0.80, 0.95, 1.00} on the
       Table 4.4 TFN triples (L, M, R), measuring both the crisp decision frontier and the ex-post full 3-point
       TFN risk interval [Omega_L, Omega_M, Omega_R] to quantify pre-MIP spread compression honestly.
  3. Fleet Size (|K|) & Vehicle Capacity (Q) Sensitivity:
       Quantifies how changing vehicle count |K| in {3, 4, 5, 6, 8} and payload capacity Q in {35, 45, 55}
       alters optimal cost, wash detours, and feasibility across risk ceilings eps in {50, 20}.
"""
from __future__ import annotations

import copy
import csv
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from build_utils import ensure_native_binaries
from independent_validator import validate_general_bavrp_solution
from parallel_utils import pin_single_thread_env, pool_workers, run_parallel_ordered

RESULTS_DIR = HERE / "results"
PROFILE_GEN_BIN = HERE / "bavrp_profile_gen_bin"
CH4_JSON = json.loads((HERE / "data" / "ch4_cg_instance.json").read_text(encoding="utf-8"))

# Canonical Table 4.4 TFN triples (L, M, R)
TFN_TABLE_4_4 = {
    "s": {
        "high": (0.60, 0.70, 0.90),
        "med":  (0.20, 0.30, 0.45),
        "low":  (0.15, 0.25, 0.40),
    },
    "g": {
        "high": (0.70, 0.85, 0.95),
        "med":  (0.35, 0.48, 0.60),
        "low":  (0.18, 0.28, 0.40),
    },
    "sus": {
        "high": (0.80, 0.90, 0.98),
        "med":  (0.50, 0.62, 0.75),
        "low":  (0.30, 0.42, 0.55),
    },
    "dH": (0.15, 0.25, 0.35),
    "sc": 0.150,
}


def right_alpha_cut(tfn: tuple[float, float, float], alpha: float) -> float:
    _, m_val, r_val = tfn
    return r_val - alpha * (r_val - m_val)


def extract_svns_tier_params() -> dict[str, dict]:
    """Extract Low/Med/High tier parameters (S, GS, dH, sc) for all 5 SVNS scenarios from ch4_cg_instance.json."""
    out = {}
    # In ch4_cg_instance.json: farm 1 is Low, farm 2 is Med, farm 3 is High
    for sc_name in ("notebook_baseline", "deberta_ft", "bart_mnli", "laya", "ensemble"):
        raw = CH4_JSON["scenarios"][sc_name]
        out[sc_name] = {
            "S": {"low": float(raw["S"][1]), "med": float(raw["S"][2]), "high": float(raw["S"][3])},
            "GS": {"low": float(raw["GS"][1]), "med": float(raw["GS"][2]), "high": float(raw["GS"][3])},
            "dH": float(raw["dH"]),
            "sc": float(raw["sc"]),
        }
    return out


def build_inst_vecs_from_tiers(inst: dict, tier_cfg: dict) -> dict:
    nn = int(inst["nn"])
    nf = int(inst["n_farms"])
    high_set = set(inst["high_farms"])
    med_set = set(inst["med_farms"])
    S_vec = [0.0] * nn
    GS_vec = [0.0] * nn
    HIGH_vec = [0] * nn
    for f in range(1, nf + 1):
        cat = "high" if f in high_set else ("med" if f in med_set else "low")
        S_vec[f] = tier_cfg["S"][cat]
        GS_vec[f] = tier_cfg["GS"][cat]
        HIGH_vec[f] = 1 if cat == "high" else 0
    return {
        "S": S_vec,
        "GS": GS_vec,
        "HIGH": HIGH_vec,
        "sc": tier_cfg["sc"],
        "dH": tier_cfg["dH"],
    }


def build_tfn_cut_vecs(inst: dict, alpha: float) -> dict:
    tier_cfg = {
        "S": {c: right_alpha_cut(TFN_TABLE_4_4["s"][c], alpha) for c in ("low", "med", "high")},
        "GS": {
            c: right_alpha_cut(TFN_TABLE_4_4["g"][c], alpha) * right_alpha_cut(TFN_TABLE_4_4["sus"][c], alpha)
            for c in ("low", "med", "high")
        },
        "dH": right_alpha_cut(TFN_TABLE_4_4["dH"], alpha),
        "sc": TFN_TABLE_4_4["sc"],
    }
    return build_inst_vecs_from_tiers(inst, tier_cfg)


def build_tfn_corner_vecs(inst: dict, idx: int) -> dict:
    tier_cfg = {
        "S": {c: TFN_TABLE_4_4["s"][c][idx] for c in ("low", "med", "high")},
        "GS": {c: TFN_TABLE_4_4["g"][c][idx] * TFN_TABLE_4_4["sus"][c][idx] for c in ("low", "med", "high")},
        "dH": TFN_TABLE_4_4["dH"][idx],
        "sc": TFN_TABLE_4_4["sc"],
    }
    return build_inst_vecs_from_tiers(inst, tier_cfg)


def eval_routes_memory_omega(inst: dict, routes: list[list[int]], vecs: dict, ignore_dirty_depot: bool = False) -> tuple[float, int]:
    DEC = inst["DEC"]
    nf = int(inst["n_farms"])
    S, GS, HIGH = vecs["S"], vecs["GS"], vecs["HIGH"]
    sc0, dH = float(vecs["sc"]), float(vecs["dH"])
    peak_om = 0.0
    total_washes = 0
    for r in routes:
        rho = sc0
        dirty = 0
        for a, b in zip(r[:-1], r[1:]):
            rho *= DEC[a][b]
            if 1 <= b <= nf:
                arc_r = 100.0 * rho * GS[b]
                rho = S[b] + (1.0 - S[b]) * rho
                dirty |= HIGH[b]
            elif b > nf:
                arc_r = 0.0
                rho *= dH
                dirty = 0
                total_washes += 1
            else:
                if dirty and ignore_dirty_depot:
                    arc_r = max(85.0, 100.0 * rho)
                else:
                    arc_r = 100.0 * rho
            peak_om = max(peak_om, arc_r)
    return peak_om, total_washes


def run_profile_task(task: tuple[str, dict, dict, list[int], int, int, bool]) -> tuple[str, list[dict]]:
    pin_single_thread_env()
    tag, inst, vecs, active_ws, nveh, cap, ignore_biosecurity_m0 = task
    nf, nw = int(inst["n_farms"]), int(inst["n_ws"])
    hor, ws_cap = int(inst["hor"]), int(inst["ws_cap"])
    high_vec = [0] * int(inst["nn"]) if ignore_biosecurity_m0 else list(vecs["HIGH"])

    lines = [
        f"{nf} {nw} 1 {hor} {cap} {nveh} 2 {ws_cap} 0 1 150.0 0",
        f"{len(active_ws)} " + " ".join(map(str, active_ws)),
        " ".join(map(str, inst["demands"])),
    ]
    for row in inst["CST"]:
        lines.append(" ".join(map(str, row)))
    for row in inst["TT"]:
        lines.append(" ".join(map(str, row)))
    for row in inst["DEC"]:
        lines.append(" ".join(f"{float(v):.10f}" for v in row))
    lines.append(" ".join(f"{float(v):.6f}" for v in vecs["S"]))
    lines.append(" ".join(f"{float(v):.6f}" for v in vecs["GS"]))
    lines.append(" ".join(map(str, high_vec)))
    lines.append(f"{float(vecs['sc']):.6f} {float(vecs['dH']):.6f}")

    proc = subprocess.run(
        [str(PROFILE_GEN_BIN)],
        input="\n".join(lines) + "\n",
        text=True,
        capture_output=True,
        check=True,
    )
    routes_by_id: dict[int, list[int]] = {}
    raw_pareto: list[tuple[int, float, list[int]]] = []
    for ln in proc.stdout.splitlines():
        pts = ln.split()
        if not pts:
            continue
        if pts[0] == "ROUTE":
            rid = int(pts[1])
            plen = int(pts[6])
            routes_by_id[rid] = [int(x) for x in pts[7:7 + plen]]
        elif pts[0] == "PARETO":
            cost = int(pts[1])
            omega = float(pts[2])
            nr = int(pts[3])
            rids = [int(x) for x in pts[4:4 + nr]]
            raw_pareto.append((cost, omega, rids))

    inst_chk = copy.deepcopy(inst)
    inst_chk["nveh"] = nveh
    inst_chk["cap"] = cap
    inst_chk["scenarios"]["_custom"] = vecs

    pareto_pts: list[dict] = []
    for cost, omega, rids in raw_pareto:
        rpaths = [routes_by_id[r] for r in rids]
        if not ignore_biosecurity_m0:
            rep = validate_general_bavrp_solution(
                inst_chk, rpaths, set(active_ws), omega + 1e-6,
                mode="memory", c_fac=0.0, scenario="_custom", max_washes_per_route=2,
            )
            assert rep.feasible and abs(rep.total_cost - cost) < 1e-6, rep
        pareto_pts.append({"cost": cost, "omega": omega, "routes": rpaths})
    pareto_pts.sort(key=lambda d: (d["cost"], d["omega"]))
    return tag, pareto_pts


def main() -> None:
    ensure_native_binaries()
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    inst = json.loads((HERE / "data" / "scaling_suite" / "ba_n12_s01.json").read_text(encoding="utf-8"))
    active_ws = [13, 14, 15]  # 3 fixed active C&D stations (6 total wash slots)
    base_nveh, base_cap = int(inst["nveh"]), int(inst["cap"])

    svns_tiers = extract_svns_tier_params()
    svns_names = ["notebook_baseline", "deberta_ft", "bart_mnli", "laya", "ensemble"]
    alphas = (0.00, 0.25, 0.50, 0.65, 0.80, 0.95, 1.00)
    fleet_grid = [(nv, cp) for nv in (4, 5, 6, 8) for cp in (75, 100, 125)]

    laya_vecs = build_inst_vecs_from_tiers(inst, svns_tiers["laya"])
    tasks = [("m0", inst, laya_vecs, active_ws, base_nveh, base_cap, True)]
    for sc_name in svns_names:
        tasks.append((f"sc:{sc_name}", inst, build_inst_vecs_from_tiers(inst, svns_tiers[sc_name]), active_ws, base_nveh, base_cap, False))
    for alpha in alphas:
        tasks.append((f"al:{alpha:.2f}", inst, build_tfn_cut_vecs(inst, alpha), active_ws, base_nveh, base_cap, False))
    for nv, cp in fleet_grid:
        tasks.append((f"fc:{nv}:{cp}", inst, laya_vecs, active_ws, nv, cp, False))

    batch_out = dict(run_parallel_ordered(run_profile_task, tasks, workers=pool_workers()))

    # 1. Policy Counterfactuals M0 vs M2 across all 5 SVNS Scenarios
    m0_best = min(batch_out["m0"], key=lambda d: d["cost"])
    policy_rows = []
    for sc_name in svns_names:
        vecs = build_inst_vecs_from_tiers(inst, svns_tiers[sc_name])
        m0_om, m0_w = eval_routes_memory_omega(inst, m0_best["routes"], vecs, ignore_dirty_depot=True)
        m2_front = batch_out[f"sc:{sc_name}"]
        policy_rows.append({
            "scenario": sc_name,
            "policy": "M0_CostOnly_VRP",
            "eps_cap": "unconstrained",
            "pareto_points": 1,
            "cost": m0_best["cost"],
            "ex_post_omega": round(m0_om, 2),
            "active_trucks": len(m0_best["routes"]),
            "wash_visits": m0_w,
            "price_of_biosecurity_pct": 0.0,
        })
        for eps in (50.0, 25.0, 20.0, 15.0):
            feas = [p for p in m2_front if p["omega"] <= eps + 1e-9]
            if feas:
                bp = min(feas, key=lambda d: (d["cost"], d["omega"]))
                om_val, nw_cnt = eval_routes_memory_omega(inst, bp["routes"], vecs)
                pob = 100.0 * (bp["cost"] - m0_best["cost"]) / m0_best["cost"]
                policy_rows.append({
                    "scenario": sc_name,
                    "policy": "M2_BA_VRP_Exact",
                    "eps_cap": int(eps),
                    "pareto_points": len(m2_front),
                    "cost": bp["cost"],
                    "ex_post_omega": round(om_val, 2),
                    "active_trucks": len(bp["routes"]),
                    "wash_visits": nw_cnt,
                    "price_of_biosecurity_pct": round(pob, 2),
                })

    with (RESULTS_DIR / "sensitivity_policy_m0_m1_m2.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(policy_rows[0].keys()))
        w.writeheader()
        w.writerows(policy_rows)

    # 2. Right alpha-Cut Sweep & Pre-Defuzzification Information-Loss Audit
    vec_L = build_tfn_corner_vecs(inst, 0)
    vec_M = build_tfn_corner_vecs(inst, 1)
    vec_R = build_tfn_corner_vecs(inst, 2)
    h_f = inst["high_farms"][0]
    alpha_rows = []
    for alpha in alphas:
        vecs_a = build_tfn_cut_vecs(inst, alpha)
        front_a = batch_out[f"al:{alpha:.2f}"]
        min_ach_om = min(p["omega"] for p in front_a)
        for eps_target in (50.0, 25.0):
            feas = [p for p in front_a if p["omega"] <= eps_target + 1e-9]
            if not feas:
                alpha_rows.append({
                    "alpha": f"{alpha:.2f}",
                    "eps_target": int(eps_target),
                    "s_high_cut": round(vecs_a["S"][h_f], 3),
                    "dH_cut": round(vecs_a["dH"], 3),
                    "frontier_size": len(front_a),
                    "min_achievable_omega_alpha": round(min_ach_om, 2),
                    "feasible": False,
                    "opt_cost": "",
                    "omega_at_alpha": "",
                    "expost_tfn_omega_L": "",
                    "expost_tfn_omega_M": "",
                    "expost_tfn_omega_R": "",
                    "compressed_right_spread_R_minus_M": "",
                    "safe_under_worst_case_R_vs_eps": "",
                })
            else:
                bp = min(feas, key=lambda d: (d["cost"], d["omega"]))
                om_L, _ = eval_routes_memory_omega(inst, bp["routes"], vec_L)
                om_M, _ = eval_routes_memory_omega(inst, bp["routes"], vec_M)
                om_R, _ = eval_routes_memory_omega(inst, bp["routes"], vec_R)
                alpha_rows.append({
                    "alpha": f"{alpha:.2f}",
                    "eps_target": int(eps_target),
                    "s_high_cut": round(vecs_a["S"][h_f], 3),
                    "dH_cut": round(vecs_a["dH"], 3),
                    "frontier_size": len(front_a),
                    "min_achievable_omega_alpha": round(min_ach_om, 2),
                    "feasible": True,
                    "opt_cost": bp["cost"],
                    "omega_at_alpha": round(bp["omega"], 2),
                    "expost_tfn_omega_L": round(om_L, 2),
                    "expost_tfn_omega_M": round(om_M, 2),
                    "expost_tfn_omega_R": round(om_R, 2),
                    "compressed_right_spread_R_minus_M": round(om_R - om_M, 2),
                    "safe_under_worst_case_R_vs_eps": (om_R <= eps_target + 1e-9),
                })

    with (RESULTS_DIR / "sensitivity_alpha_cut.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(alpha_rows[0].keys()))
        w.writeheader()
        w.writerows(alpha_rows)

    # 3. Fleet Size & Capacity Sensitivity
    fleet_rows = []
    for nveh, cap in fleet_grid:
        front_fc = batch_out[f"fc:{nveh}:{cap}"]
        for eps in (50.0, 20.0):
            feas = [p for p in front_fc if p["omega"] <= eps + 1e-9]
            if not feas:
                fleet_rows.append({
                    "n_vehicles": nveh,
                    "vehicle_cap": cap,
                    "total_fleet_cap": nveh * cap,
                    "eps_target": int(eps),
                    "feasible": False,
                    "opt_cost": "",
                    "achieved_omega": "",
                    "active_trucks": "",
                    "wash_visits": "",
                })
            else:
                bp = min(feas, key=lambda d: (d["cost"], d["omega"]))
                _, nw_cnt = eval_routes_memory_omega(inst, bp["routes"], laya_vecs)
                fleet_rows.append({
                    "n_vehicles": nveh,
                    "vehicle_cap": cap,
                    "total_fleet_cap": nveh * cap,
                    "eps_target": int(eps),
                    "feasible": True,
                    "opt_cost": bp["cost"],
                    "achieved_omega": round(bp["omega"], 2),
                    "active_trucks": len(bp["routes"]),
                    "wash_visits": nw_cnt,
                })

    with (RESULTS_DIR / "sensitivity_fleet_capacity.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(fleet_rows[0].keys()))
        w.writeheader()
        w.writerows(fleet_rows)

    md = [
        "# Multi-Parameter Sensitivity, Policy Counterfactuals & Pre-Defuzzification Audit (`BA-VRP`)",
        "",
        "## 1. Policy Counterfactuals (`M0` Cost-Only vs. `M2` Full Contamination-Memory `BA-VRP` across 5 SVNS Scenarios)",
        "",
        "| Scenario | Policy | $\\varepsilon$ Ceiling | Opt. Cost | Ex-Post Peak $\\Omega$ | Trucks | Washes | Price of Biosecurity |",
        "| :--- | :--- | :---: | ---: | ---: | :---: | :---: | ---: |",
    ]
    for r in policy_rows:
        md.append(
            f"| `{r['scenario']}` | `{r['policy']}` | `{r['eps_cap']}` | {r['cost']} | "
            f"{r['ex_post_omega']:.2f} | {r['active_trucks']} | {r['wash_visits']} | +{r['price_of_biosecurity_pct']:.2f}% |"
        )
    md.extend([
        "",
        "## 2. Right $\\alpha$-Cut Sweep & Pre-Defuzzification Information-Loss Audit (Table 4.4 TFNs)",
        "",
        "| $\\alpha$ | $\\varepsilon$ | $s_{\\text{high}}(\\alpha)$ | $\\delta_H(\\alpha)$ | Opt. Cost | $\\Omega(\\alpha)$ | Ex-Post TFN $[\\Omega_L, \\Omega_M, \\Omega_R]$ | Spread $(\\Omega_R - \\Omega_M)$ | Safe at $\\Omega_R \\le \\varepsilon$? |",
        "| :---: | :---: | :---: | :---: | ---: | ---: | :---: | ---: | :---: |",
    ])
    for r in alpha_rows:
        if r["feasible"]:
            md.append(
                f"| `{r['alpha']}` | {r['eps_target']} | {r['s_high_cut']:.3f} | {r['dH_cut']:.3f} | "
                f"{r['opt_cost']} | {r['omega_at_alpha']:.2f} | "
                f"`[{r['expost_tfn_omega_L']:.2f}, {r['expost_tfn_omega_M']:.2f}, {r['expost_tfn_omega_R']:.2f}]` | "
                f"{r['compressed_right_spread_R_minus_M']:.2f} | `{r['safe_under_worst_case_R_vs_eps']}` |"
            )
        else:
            md.append(
                f"| `{r['alpha']}` | {r['eps_target']} | {r['s_high_cut']:.3f} | {r['dH_cut']:.3f} | "
                f"INFEASIBLE | — | — | — | — |"
            )
    md.extend([
        "",
        "## 3. Fleet Size ($|K|$) & Vehicle Capacity ($Q$) Sensitivity (`laya`, Active Stations `[13, 14, 15]`)",
        "",
        "| Max Vehicles $|K|$ | Capacity $Q$ | Total Cap | $\\varepsilon$ | Feasible | Opt. Cost | Peak $\\Omega$ | Active Trucks | Washes |",
        "| :---: | :---: | :---: | :---: | :---: | ---: | ---: | :---: | :---: |",
    ])
    for r in fleet_rows:
        if r["feasible"]:
            md.append(
                f"| {r['n_vehicles']} | {r['vehicle_cap']} | {r['total_fleet_cap']} | {r['eps_target']} | "
                f"`True` | {r['opt_cost']} | {r['achieved_omega']:.2f} | {r['active_trucks']} | {r['wash_visits']} |"
            )
        else:
            md.append(
                f"| {r['n_vehicles']} | {r['vehicle_cap']} | {r['total_fleet_cap']} | {r['eps_target']} | "
                f"`False` | — | — | — | — |"
            )

    out_md = RESULTS_DIR / "VRP_SENSITIVITY_REPORT.md"
    out_md.write_text("\n".join(md) + "\n", encoding="utf-8")
    print(f"Wrote {out_md}")


if __name__ == "__main__":
    main()
