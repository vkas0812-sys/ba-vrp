#!/usr/bin/env python3
"""Exact Biosecurity Constraint-Ablation Study (B0-B5) on Pure Fixed-Station BA-VRP.

Isolates the exact marginal causal impact of each individual Chapter 4 Block A
biosecurity constraint group (G1, G2, G3, G6) while keeping all five Block B
operational transport groups (G4, G5, G7, G8, G9) strictly fixed and solving
every instance-regime pair to provable optimality (HiGHS Set-Partitioning MILP
over exact enumerated route pools + exact G8 multi-trip vehicle packing).

Instances (7 Multi-Depot |D|=2 instances):
  - wang9c_inst1_n8 .. wang9c_inst6_n13 (Wang et al., 2023 #1-#6 scale, n=8..13)
  - vrp9_ch4_canonical_n12 (Ch. 4 GIS / Table 4.1-4.5 canonical reference, n=12)

Regimes (13 total -> 91 exact solves):
  Part A — Progressive Biosecurity Layering:
    - B0_CostOnly      : G1=OFF, G3=OFF, G6=OFF, G2=OFF (pure transport baseline M0)
    - B1_Plus_G3       : +G3 (dirty-depot ban & mandatory C&D wash) + G1 baseline
    - B2_Plus_G3_G6    : +G6 (zone-crossing cap C_max=2)
    - B2s_Strict_G6    : +G6 strict (C_max=1), G2=OFF
    - B3_Full_eps50    : +G2 moderate peak risk cap (eps=50)
    - B4_Full_eps25    : +G2 strict peak risk cap (eps=25, canonical full BA-VRP)
  Part B — Leave-One-Out Non-Redundancy at eps=25:
    - LOO_NoG3_eps25   : Full BA-VRP at eps=25 WITHOUT G3 dirty-depot ban
    - LOO_NoG6_eps25   : Full BA-VRP at eps=25 WITHOUT G6 zone-crossing cap
  Part C — B5 Wash-Infrastructure Capacity Stress (G1 Ablation at eps=25):
    - B5_wmax1         : Per-route wash limit w_max=1 (vs. baseline 2)
    - B5_wscap1        : Per-station daily slot cap ws_cap=1
    - B5_wscap2        : Per-station daily slot cap ws_cap=2
    - B5_wscapInf      : Uncapacitated stations ws_cap=99
    - B5_halfStations  : Reduced exogenous active station set |W_bar| (halved / minus 1)

Dual Independent Audit via validator.py (defuzz_timing="late"):
  1. Verifies 0 violations on ALL 5 Block B transport groups (G4, G5, G7, G8, G9)
     and 0 violations on every active biosecurity group for that regime.
  2. Evaluates ex-post against the FULL 9-constraint reference specification (eps=25)
     to measure true Omega_late, dirty-depot violations (G3), zone violations (G6),
     and ceiling violations (G2).
"""
from __future__ import annotations

import copy
import csv
import json
import os
from pathlib import Path
import statistics
import sys
import time
from typing import Any
import warnings

os.environ.setdefault("MPLCONFIGDIR", "/tmp/mpl_cache_bavrp")
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from scipy.stats import wilcoxon

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[1]
DATA_DIR = HERE / "data"
WANG_DIR = DATA_DIR / "wang2023_small_9c"
RESULTS_DIR = HERE / "results"
THESIS_CH5_DIR = REPO_ROOT / "doc" / "thesis" / "chapters" / "05_results"

if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from route_engine_9c import enumerate_exact_routes_9c, prepare_instance  # noqa: E402
from solvers_eps_and_a2 import solve_sp_milp_late  # noqa: E402
from validator import validate_pure_vrp_solution  # noqa: E402

warnings.filterwarnings("ignore")

ALPHA = 0.80
TRANSPORT_GROUPS = (
    "G4_compartment_capacity",
    "G5_time_windows",
    "G7_road_access",
    "G8_multidepot_multitrip",
    "G9_coverage_and_flow",
)

INSTANCE_PATHS: list[tuple[str, Path]] = [
    ("Inst #1 (n=8)", WANG_DIR / "wang9c_inst1_n8.json"),
    ("Inst #2 (n=9)", WANG_DIR / "wang9c_inst2_n9.json"),
    ("Inst #3 (n=10)", WANG_DIR / "wang9c_inst3_n10.json"),
    ("Inst #4 (n=11)", WANG_DIR / "wang9c_inst4_n11.json"),
    ("Inst #5 (n=12)", WANG_DIR / "wang9c_inst5_n12.json"),
    ("Inst #6 (n=13)", WANG_DIR / "wang9c_inst6_n13.json"),
    ("Ch.4 Canon (n=12)", DATA_DIR / "vrp9_ch4_canonical_n12.json"),
]

REGIME_SPECS: list[dict[str, Any]] = [
    # Part A: Progressive Biosecurity Layering
    {"id": "B0_CostOnly", "part": "A_Progressive", "label": "B0: Cost-Only (M0)", "enforce_g3": False, "w_max": 0, "max_cross": 999, "eps": float("inf"), "ws_cap": None, "half_ws": False},
    {"id": "B1_Plus_G3", "part": "A_Progressive", "label": "B1: +G3 (Dirty-Depot Ban)", "enforce_g3": True, "w_max": None, "max_cross": 999, "eps": float("inf"), "ws_cap": None, "half_ws": False},
    {"id": "B2_Plus_G3_G6", "part": "A_Progressive", "label": "B2: +G3+G6 (Zones<=2)", "enforce_g3": True, "w_max": None, "max_cross": None, "eps": float("inf"), "ws_cap": None, "half_ws": False},
    {"id": "B2s_Strict_G6", "part": "A_Progressive", "label": "B2s: +G3+G6 (Zones<=1)", "enforce_g3": True, "w_max": None, "max_cross": 1, "eps": float("inf"), "ws_cap": None, "half_ws": False},
    {"id": "B3_Full_eps50", "part": "A_Progressive", "label": "B3: Full BA-VRP (eps=50)", "enforce_g3": True, "w_max": None, "max_cross": None, "eps": 50.0, "ws_cap": None, "half_ws": False},
    {"id": "B4_Full_eps25", "part": "A_Progressive", "label": "B4: Full BA-VRP (eps=25)", "enforce_g3": True, "w_max": None, "max_cross": None, "eps": 25.0, "ws_cap": None, "half_ws": False},
    # Part B: Leave-One-Out at eps=25
    {"id": "LOO_NoG3_eps25", "part": "B_LeaveOneOut", "label": "LOO: No G3 (eps=25)", "enforce_g3": False, "w_max": None, "max_cross": None, "eps": 25.0, "ws_cap": None, "half_ws": False},
    {"id": "LOO_NoG6_eps25", "part": "B_LeaveOneOut", "label": "LOO: No G6 (eps=25)", "enforce_g3": True, "w_max": None, "max_cross": 999, "eps": 25.0, "ws_cap": None, "half_ws": False},
    # Part C: B5 G1 Wash-Infrastructure Stress at eps=25
    {"id": "B5_wmax1", "part": "C_G1_Stress", "label": "B5: w_max=1 (eps=25)", "enforce_g3": True, "w_max": 1, "max_cross": None, "eps": 25.0, "ws_cap": None, "half_ws": False},
    {"id": "B5_wscap1", "part": "C_G1_Stress", "label": "B5: ws_cap=1 (eps=25)", "enforce_g3": True, "w_max": None, "max_cross": None, "eps": 25.0, "ws_cap": 1, "half_ws": False},
    {"id": "B5_wscap2", "part": "C_G1_Stress", "label": "B5: ws_cap=2 (eps=25)", "enforce_g3": True, "w_max": None, "max_cross": None, "eps": 25.0, "ws_cap": 2, "half_ws": False},
    {"id": "B5_wscapInf", "part": "C_G1_Stress", "label": "B5: ws_cap=Inf (eps=25)", "enforce_g3": True, "w_max": None, "max_cross": None, "eps": 25.0, "ws_cap": 99, "half_ws": False},
    {"id": "B5_halfStations", "part": "C_G1_Stress", "label": "B5: Reduced |W_bar| (eps=25)", "enforce_g3": True, "w_max": None, "max_cross": None, "eps": 25.0, "ws_cap": None, "half_ws": True},
]


def _make_regime_instance(orig_inst: dict[str, Any], spec: dict[str, Any]) -> dict[str, Any]:
    inst = copy.deepcopy(orig_inst)
    if spec["w_max"] is not None:
        inst["max_washes_per_trip"] = int(spec["w_max"])
    if spec["max_cross"] is not None:
        inst["max_crossings"] = int(spec["max_cross"])
    if spec["ws_cap"] is not None:
        inst["ws_cap"] = int(spec["ws_cap"])
    if spec["half_ws"]:
        orig_act = list(orig_inst["active_stations"])
        keep_n = max(1, len(orig_act) // 2)
        kept = orig_act[:keep_n]
        inst["active_stations"] = kept
        inst["y_bar"] = {str(w): (1 if w in kept else 0) for w in orig_inst["wash_stations"]}
    return inst


def _safe_wilcoxon(xs: list[float], ys: list[float]) -> float:
    diffs = [x - y for x, y in zip(xs, ys)]
    if not any(abs(d) > 1e-9 for d in diffs):
        return 1.0
    _, pval = wilcoxon(xs, ys, zero_method="wilcox")
    return float(pval)


def plot_ablation_figure(
    rows: list[dict[str, Any]],
    out_paths: list[Path],
) -> None:
    """Generate 600-dpi 2-panel publication figure for Biosecurity Constraint Ablation (B0-B5)."""
    plt.rcParams.update(
        {
            "font.family": "serif",
            "font.serif": ["Times New Roman", "DejaVu Serif", "Liberation Serif"],
            "mathtext.fontset": "stix",
            "font.size": 9.5,
            "axes.titlesize": 10.5,
            "axes.titleweight": "bold",
            "axes.labelsize": 9.5,
            "axes.edgecolor": "#333333",
            "axes.linewidth": 0.85,
            "xtick.labelsize": 8.4,
            "ytick.labelsize": 8.5,
            "legend.fontsize": 8.0,
            "grid.color": "#D9D9D9",
            "grid.linestyle": "--",
            "grid.linewidth": 0.55,
            "figure.facecolor": "white",
            "axes.facecolor": "white",
        }
    )

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.2, 4.9), dpi=600)

    # ------------------------------------------------------------------
    # Panel (a): Progressive Biosecurity Layering (B0 -> B4)
    # ------------------------------------------------------------------
    prog_ids = ["B0_CostOnly", "B1_Plus_G3", "B2_Plus_G3_G6", "B3_Full_eps50", "B4_Full_eps25"]
    prog_labels = [
        "B0\nCost-Only\n(M0)",
        "B1\n+G3\n(Dirty Ban)",
        "B2\n+G3+G6\n(Zone<=2)",
        "B3\nFull\n(eps=50)",
        "B4\nFull\n(eps=25)",
    ]

    travel_means, wash_means, fixed_means, omega_means, g3_viols = [], [], [], [], []
    for rid in prog_ids:
        rr = [r for r in rows if r["regime_id"] == rid and r["feasible"]]
        travel_means.append(statistics.mean(r["travel_cost"] for r in rr))
        wash_means.append(statistics.mean(r["wash_cost"] for r in rr))
        fixed_means.append(statistics.mean(r["fleet_fixed_cost"] for r in rr))
        omega_means.append(statistics.mean(r["true_omega_late"] for r in rr))
        g3_viols.append(sum(r["expost_g3_dirty_viols"] for r in rr))

    x = np.arange(len(prog_ids))
    width = 0.52
    b_trav = ax1.bar(x, travel_means, width, color="#2B6CB0", edgecolor="#1A365D", linewidth=0.6, label="Travel cost", zorder=3)
    b_wash = ax1.bar(
        x, wash_means, width, bottom=travel_means, color="#63B3ED", edgecolor="#1A365D", linewidth=0.6, label="C&D wash fees", zorder=3
    )
    bot2 = [t + w for t, w in zip(travel_means, wash_means)]
    if any(f > 0 for f in fixed_means):
        ax1.bar(x, fixed_means, width, bottom=bot2, color="#CBD5E0", edgecolor="#1A365D", linewidth=0.6, label="Outsourced fee", zorder=3)
    totals = [t + w + f for t, w, f in zip(travel_means, wash_means, fixed_means)]

    for xi, tot in zip(x, totals):
        ax1.text(xi, tot + 12.0, f"{tot:.1f}", ha="center", va="bottom", fontsize=8.0, fontweight="bold", color="#1A365D")

    ax1.set_xticks(x)
    ax1.set_xticklabels(prog_labels)
    ax1.set_ylabel(r"Mean total logistics cost ($Z_{\mathrm{cost}}$)")
    ax1.set_ylim(0, max(totals) * 1.28)
    ax1.grid(axis="y", alpha=0.75, zorder=0)
    ax1.set_title("(a) Progressive Biosecurity Layering (B0 → B4)")

    ax1r = ax1.twinx()
    ax1r.plot(
        x, omega_means, color="#C53030", marker="o", linewidth=2.1, markersize=6.2,
        label=r"True peak risk ($\Omega_{\mathrm{late}}$)", zorder=5
    )
    for xi, om, gv in zip(x, omega_means, g3_viols):
        tag = f"{om:.1f}\n({gv} dirty)" if gv > 0 else f"{om:.1f}"
        # Place B1/B2/B3/B4 risk labels cleanly below marker (with white pill box) to guarantee zero overlap with bar tops
        if xi == 0:
            y_pos, va = om + 4.0, "bottom"
        elif xi in (1, 2):
            y_pos, va = om - 4.5, "top"
        else:
            y_pos, va = om - 4.2, "top"
        ax1r.text(
            xi, y_pos, tag, ha="center", va=va, fontsize=7.6, color="#9B2C2C", fontweight="bold",
            bbox=dict(boxstyle="round,pad=0.18", facecolor="white", edgecolor="#FEB2B2", alpha=0.92, linewidth=0.6),
            zorder=6,
        )

    ax1r.set_ylabel(r"Mean true peak biosecurity risk ($\Omega_{\mathrm{late}}$)", color="#9B2C2C")
    ax1r.tick_params(axis="y", colors="#9B2C2C")
    ax1r.set_ylim(0, 108.0)

    # Combined legend for Panel (a)
    h1, lab1 = ax1.get_legend_handles_labels()
    h2, lab2 = ax1r.get_legend_handles_labels()
    ax1.legend(h1 + h2, lab1 + lab2, loc="upper right", frameon=True, framealpha=0.94, edgecolor="#CCCCCC", fontsize=7.5)

    # ------------------------------------------------------------------
    # Panel (b): G1 Wash-Infrastructure Stress (B5) — Paired Cost Premium vs B0 (%)
    # (Using paired delta % vs B0 eliminates survivorship bias on partial feasibility!)
    # ------------------------------------------------------------------
    b0_map = {r["instance_id"]: r["total_cost"] for r in rows if r["regime_id"] == "B0_CostOnly"}
    stress_ids = ["B5_wscapInf", "B4_Full_eps25", "B5_wmax1", "B5_wscap2", "B5_halfStations", "B5_wscap1"]
    stress_labels = [
        "ws_cap=∞\n(Uncap.)",
        "Baseline B4\n(Full G1-G9)",
        "w_max=1\n(1 Wash/Trip)",
        "ws_cap=2\n(Tight)",
        "Reduced\n|W_bar|",
        "ws_cap=1\n(Severe)",
    ]

    paired_pcts_b, bar_colors = [], []
    b4_pct = statistics.mean(
        100.0 * (r["total_cost"] - b0_map[r["instance_id"]]) / b0_map[r["instance_id"]]
        for r in rows if r["regime_id"] == "B4_Full_eps25" and r["feasible"]
    )
    for rid in stress_ids:
        all_r = [r for r in rows if r["regime_id"] == rid]
        feas_r = [r for r in all_r if r["feasible"]]
        pct = (
            statistics.mean(
                100.0 * (r["total_cost"] - b0_map[r["instance_id"]]) / b0_map[r["instance_id"]]
                for r in feas_r
            )
            if feas_r
            else 0.0
        )
        paired_pcts_b.append(pct)
        if rid == "B4_Full_eps25":
            bar_colors.append("#2B6CB0")
        elif len(feas_r) < len(all_r):
            bar_colors.append("#E53E3E")
        else:
            bar_colors.append("#38A169")

    xb = np.arange(len(stress_ids))
    cap_y = 115.0
    heights_b = [min(p, cap_y) for p in paired_pcts_b]
    bars_b = ax2.bar(xb, heights_b, 0.56, color=bar_colors, edgecolor="#222222", linewidth=0.65, zorder=3)
    for bar, pct in zip(bars_b, paired_pcts_b):
        if pct > cap_y:
            bar.set_hatch("///")
    ax2.axhline(b4_pct, color="#1A365D", linestyle=":", linewidth=1.2, zorder=4, label=f"Full B4 ref. (+{b4_pct:.2f}%)")

    for xi, h_val, pct, rid in zip(xb, heights_b, paired_pcts_b, stress_ids):
        feas_cnt = sum(1 for r in rows if r["regime_id"] == rid and r["feasible"])
        tot_cnt = sum(1 for r in rows if r["regime_id"] == rid)
        if feas_cnt == 0:
            label_txt = f"INFEAS\n[0/{tot_cnt}]"
        elif pct > cap_y:
            label_txt = f"+{pct:.0f}%\n[{feas_cnt}/{tot_cnt} feas;\n3PL +2000]"
        else:
            label_txt = f"+{pct:.1f}%\n[{feas_cnt}/{tot_cnt} feas]"
        ax2.text(xi, h_val + 2.2, label_txt, ha="center", va="bottom", fontsize=7.4, fontweight="bold", color="#222222")

    ax2.set_xticks(xb)
    ax2.set_xticklabels(stress_labels, fontsize=7.9)
    ax2.set_ylabel(r"Paired cost premium vs. B0 ($\Delta Z_{\mathrm{cost}}$ %)")
    ax2.set_ylim(0, 148.0)
    ax2.grid(axis="y", alpha=0.75, zorder=0)
    ax2.set_title(r"(b) G1 Wash-Infrastructure Capacity Stress (B5, $\varepsilon = 25$)")
    ax2.legend(loc="upper left", frameon=True, framealpha=0.94, edgecolor="#CCCCCC", fontsize=7.6)

    fig.tight_layout(w_pad=2.4)
    for out_p in out_paths:
        out_p.parent.mkdir(parents=True, exist_ok=True)
        fig.savefig(out_p, dpi=600)
    plt.close(fig)


def main() -> None:
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    all_rows: list[dict[str, Any]] = []
    # Cache route pools keyed by (inst_id, enforce_g3, w_max, max_cross, ws_cap, half_ws)
    pool_cache: dict[tuple[Any, ...], tuple[Any, list[Any], float]] = {}

    print("=" * 98, flush=True)
    print("EXACT BIOSECURITY CONSTRAINT-ABLATION STUDY (B0-B5) | 7 MULTI-DEPOT INSTANCES x 13 REGIMES = 91 RUNS", flush=True)
    print("=" * 98, flush=True)

    for inst_label, inst_path in INSTANCE_PATHS:
        orig_inst = json.loads(inst_path.read_text(encoding="utf-8"))
        iid = orig_inst["instance_id"]
        print(f"\n--- {inst_label} ({iid}, |D|={len(orig_inst['depots'])}, n={len(orig_inst['farms'])}, |W_bar|={len(orig_inst['active_stations'])}, ws_cap={orig_inst['ws_cap']}) ---", flush=True)

        for spec in REGIME_SPECS:
            rid = spec["id"]
            reg_inst = _make_regime_instance(orig_inst, spec)
            # Owned-only exact check first: any outsourced trip carries F_out = 2000.0, so any
            # owned-only optimum < 2000.0 is provably globally optimal across the unbounded pool.
            cache_owned = (
                iid,
                spec["enforce_g3"],
                reg_inst["max_washes_per_trip"],
                reg_inst["max_crossings"],
                reg_inst["ws_cap"],
                tuple(reg_inst["active_stations"]),
                "owned",
            )
            if cache_owned in pool_cache:
                p_reg, exact_pool, enum_s = pool_cache[cache_owned]
            else:
                t_e0 = time.perf_counter()
                p_reg = prepare_instance(reg_inst)
                exact_pool = enumerate_exact_routes_9c(
                    p_reg,
                    alpha=ALPHA,
                    enforce_g3=spec["enforce_g3"],
                    unbounded_exact=True,
                    max_trip_fixed_cost=0.0,
                )
                enum_s = time.perf_counter() - t_e0
                pool_cache[cache_owned] = (p_reg, exact_pool, enum_s)

            t_s0 = time.perf_counter()
            sol_rec, milp_calls = solve_sp_milp_late(
                p_reg,
                exact_pool,
                eps=spec["eps"],
                mode="A1",
                alpha=ALPHA,
                theta=1e-4,
                time_limit=60.0,
            )
            if sol_rec is None or sol_rec["cost"] >= 2000.0:
                cache_all = cache_owned[:-1] + ("all",)
                if cache_all in pool_cache:
                    p_reg, full_pool, _ = pool_cache[cache_all]
                else:
                    p_reg = prepare_instance(reg_inst)
                    full_pool = enumerate_exact_routes_9c(
                        p_reg,
                        alpha=ALPHA,
                        enforce_g3=spec["enforce_g3"],
                        unbounded_exact=True,
                        max_trip_fixed_cost=None,
                    )
                    pool_cache[cache_all] = (p_reg, full_pool, 0.0)
                exact_pool = full_pool
                sol_rec, milp_all = solve_sp_milp_late(
                    p_reg,
                    exact_pool,
                    eps=spec["eps"],
                    mode="A1",
                    alpha=ALPHA,
                    theta=1e-4,
                    time_limit=60.0,
                )
                milp_calls += milp_all
            solve_s = time.perf_counter() - t_s0

            if sol_rec is None:
                row = {
                    "instance_label": inst_label,
                    "instance_id": iid,
                    "n_farms": len(orig_inst["farms"]),
                    "n_depots": len(orig_inst["depots"]),
                    "regime_id": rid,
                    "part": spec["part"],
                    "regime_label": spec["label"],
                    "feasible": False,
                    "travel_cost": float("nan"),
                    "wash_cost": float("nan"),
                    "fleet_fixed_cost": float("nan"),
                    "total_cost": float("nan"),
                    "true_omega_late": float("nan"),
                    "epistemic_spread": float("nan"),
                    "n_washes": 0,
                    "n_trips": 0,
                    "n_outsourced": 0,
                    "expost_g1_viols": 0,
                    "expost_g2_eps25_viols": 0,
                    "expost_g3_dirty_viols": 0,
                    "expost_g6_zone_viols": 0,
                    "transport_viols": 0,
                    "pool_size": len(exact_pool),
                    "milp_calls": milp_calls,
                    "solve_s": round(solve_s, 4),
                }
                all_rows.append(row)
                print(f"  {rid:18s} | INFEASIBLE (pool={len(exact_pool)}, {solve_s:.2f}s)", flush=True)
                continue

            sol = sol_rec["solution"]

            # Audit 1: Check regime-level transport & active biosecurity compliance
            rep_reg = validate_pure_vrp_solution(
                reg_inst, sol, eps=spec["eps"], alpha=ALPHA, defuzz_method="right_alpha_cut", defuzz_timing="late"
            )
            trans_v = sum(rep_reg.violation_counts_by_group[g] for g in TRANSPORT_GROUPS)
            if trans_v != 0:
                raise AssertionError(f"Transport violation in {iid}/{rid}: {rep_reg.violations}")
            if spec["enforce_g3"] and rep_reg.violation_counts_by_group["G3_dirty_depot_protection"] != 0:
                raise AssertionError(f"Unexpected G3 violation in {iid}/{rid}: {rep_reg.violations}")
            if rep_reg.violation_counts_by_group["G1_fixed_station_access"] != 0:
                raise AssertionError(f"Unexpected G1 violation in {iid}/{rid}: {rep_reg.violations}")
            if rep_reg.violation_counts_by_group["G6_gis_crossings"] != 0:
                raise AssertionError(f"Unexpected G6 violation in {iid}/{rid}: {rep_reg.violations}")
            if not np.isinf(spec["eps"]) and rep_reg.violation_counts_by_group["G2_biosecurity_ceiling"] != 0:
                raise AssertionError(f"Unexpected G2 violation in {iid}/{rid}: {rep_reg.violations}")

            # Audit 2: Ex-post evaluation against FULL 9-constraint reference (eps=25)
            rep_full = validate_pure_vrp_solution(
                orig_inst, sol, eps=25.0, alpha=ALPHA, defuzz_method="right_alpha_cut", defuzz_timing="late"
            )
            n_washes = int(round(rep_full.wash_cost / float(orig_inst.get("wash_fee", 30.0))))
            n_trips = len(rep_full.trip_summaries)
            n_out = int(round(rep_full.fleet_fixed_cost / 2000.0))

            row = {
                "instance_label": inst_label,
                "instance_id": iid,
                "n_farms": len(orig_inst["farms"]),
                "n_depots": len(orig_inst["depots"]),
                "regime_id": rid,
                "part": spec["part"],
                "regime_label": spec["label"],
                "feasible": True,
                "travel_cost": round(rep_full.travel_cost, 2),
                "wash_cost": round(rep_full.wash_cost, 2),
                "fleet_fixed_cost": round(rep_full.fleet_fixed_cost, 2),
                "total_cost": round(rep_full.total_cost, 2),
                "true_omega_late": round(rep_full.omega_defuzz, 4),
                "epistemic_spread": round(rep_full.epistemic_right_spread, 4),
                "n_washes": n_washes,
                "n_trips": n_trips,
                "n_outsourced": n_out,
                "expost_g1_viols": int(rep_full.violation_counts_by_group["G1_fixed_station_access"]),
                "expost_g2_eps25_viols": int(rep_full.violation_counts_by_group["G2_biosecurity_ceiling"]),
                "expost_g3_dirty_viols": int(rep_full.violation_counts_by_group["G3_dirty_depot_protection"]),
                "expost_g6_zone_viols": int(rep_full.violation_counts_by_group["G6_gis_crossings"]),
                "transport_viols": trans_v,
                "pool_size": len(exact_pool),
                "milp_calls": milp_calls,
                "solve_s": round(solve_s, 4),
            }
            all_rows.append(row)
            print(
                f"  {rid:18s} | cost={row['total_cost']:6.1f} (trav={row['travel_cost']:5.1f}, wash={row['wash_cost']:4.0f}) "
                f"| Omega={row['true_omega_late']:5.2f} | washes={n_washes} | trips={n_trips} "
                f"| expost_viols(G3={row['expost_g3_dirty_viols']}, G6={row['expost_g6_zone_viols']}, G2@25={row['expost_g2_eps25_viols']}) "
                f"| {solve_s:.2f}s",
                flush=True,
            )

    # Compute paired aggregates vs B0_CostOnly and B4_Full_eps25
    b0_by_i = {r["instance_id"]: r for r in all_rows if r["regime_id"] == "B0_CostOnly"}
    b4_by_i = {r["instance_id"]: r for r in all_rows if r["regime_id"] == "B4_Full_eps25"}

    summary_list: list[dict[str, Any]] = []
    for spec in REGIME_SPECS:
        rid = spec["id"]
        rr = [r for r in all_rows if r["regime_id"] == rid]
        feas_r = [r for r in rr if r["feasible"]]
        if feas_r:
            mean_cost = statistics.mean(r["total_cost"] for r in feas_r)
            mean_trav = statistics.mean(r["travel_cost"] for r in feas_r)
            mean_wash = statistics.mean(r["wash_cost"] for r in feas_r)
            mean_om = statistics.mean(r["true_omega_late"] for r in feas_r)
            mean_w = statistics.mean(r["n_washes"] for r in feas_r)
            mean_t = statistics.mean(r["n_trips"] for r in feas_r)
            d_cost_b0 = statistics.mean(
                100.0 * (r["total_cost"] - b0_by_i[r["instance_id"]]["total_cost"]) / b0_by_i[r["instance_id"]]["total_cost"]
                for r in feas_r
            )
            d_om_b0 = statistics.mean(
                100.0 * (r["true_omega_late"] - b0_by_i[r["instance_id"]]["true_omega_late"]) / b0_by_i[r["instance_id"]]["true_omega_late"]
                for r in feas_r
            )
            d_cost_b4 = statistics.mean(
                100.0 * (r["total_cost"] - b4_by_i[r["instance_id"]]["total_cost"]) / b4_by_i[r["instance_id"]]["total_cost"]
                for r in feas_r if b4_by_i[r["instance_id"]]["feasible"]
            )
            p_cost_b0 = _safe_wilcoxon(
                [r["total_cost"] for r in feas_r],
                [b0_by_i[r["instance_id"]]["total_cost"] for r in feas_r],
            )
            p_om_b0 = _safe_wilcoxon(
                [r["true_omega_late"] for r in feas_r],
                [b0_by_i[r["instance_id"]]["true_omega_late"] for r in feas_r],
            )
        else:
            mean_cost = mean_trav = mean_wash = mean_om = mean_w = mean_t = float("nan")
            d_cost_b0 = d_om_b0 = d_cost_b4 = float("nan")
            p_cost_b0 = p_om_b0 = 1.0

        summary_list.append(
            {
                "regime_id": rid,
                "part": spec["part"],
                "regime_label": spec["label"],
                "feasible_count": len(feas_r),
                "total_instances": len(rr),
                "mean_total_cost": round(mean_cost, 2) if feas_r else None,
                "mean_travel_cost": round(mean_trav, 2) if feas_r else None,
                "mean_wash_cost": round(mean_wash, 2) if feas_r else None,
                "delta_cost_vs_B0_pct": round(d_cost_b0, 2) if feas_r else None,
                "delta_cost_vs_B4_pct": round(d_cost_b4, 2) if feas_r else None,
                "mean_true_omega_late": round(mean_om, 2) if feas_r else None,
                "delta_omega_vs_B0_pct": round(d_om_b0, 2) if feas_r else None,
                "mean_washes": round(mean_w, 2) if feas_r else None,
                "mean_trips": round(mean_t, 2) if feas_r else None,
                "total_g3_dirty_viols": sum(r["expost_g3_dirty_viols"] for r in feas_r),
                "total_g6_zone_viols": sum(r["expost_g6_zone_viols"] for r in feas_r),
                "total_g2_eps25_viols": sum(r["expost_g2_eps25_viols"] for r in feas_r),
                "wilcoxon_p_cost_vs_B0": round(p_cost_b0, 5),
                "wilcoxon_p_omega_vs_B0": round(p_om_b0, 5),
            }
        )

    # Save CSV & JSON
    csv_path = RESULTS_DIR / "biosecurity_ablation_runs.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(all_rows[0].keys()))
        w.writeheader()
        w.writerows(all_rows)

    json_path = RESULTS_DIR / "biosecurity_ablation_summary.json"
    json_path.write_text(
        json.dumps({"alpha": ALPHA, "summary": summary_list, "runs": all_rows}, indent=2),
        encoding="utf-8",
    )

    # Plot 600-dpi Figure 5.9
    fig_exp = RESULTS_DIR / "fig_biosecurity_ablation.png"
    fig_thesis = THESIS_CH5_DIR / "fig_5_9_biosecurity_ablation.png"
    plot_ablation_figure(all_rows, [fig_exp, fig_thesis])

    # Write Markdown Report
    md = [
        "# Exact Biosecurity Constraint-Ablation Study (`B0`–`B5`) on Pure Fixed-Station `BA-VRP`",
        "",
        "- **Scope:** Pure Fixed-Station Multi-Depot `BA-VRP` (`7` instances: Wang `#1–#6` `n = 8..13` + Ch. 4 Canonical `n = 12`; `|D| = 2`; `13` regimes = `91` exact Set-Partitioning MILP solves).",
        "- **Verification:** `100%` of feasible solutions passed `0` violations across ALL five Block B transport groups (`G4, G5, G7, G8, G9`) and were audited ex-post against the full 9-constraint reference specification (`eps = 25`, Late-Defuzzification $\\alpha = 0.80$) via `validator.py`.",
        "",
        "## Aggregate Impact of Block A Biosecurity Constraints (`G1, G2, G3, G6`)",
        "",
        "| Regime | Feasible | Mean Cost | $\\Delta$Cost vs `B0` | Mean $\\Omega_{\\text{late}}$ | $\\Delta\\Omega$ vs `B0` | Mean Washes | Ex-Post `G3` Dirty Viols | Ex-Post `G6` Zone Viols | Ex-Post `G2@25` Viols |",
        "|:---|:---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for s in summary_list:
        c_str = f"{s['mean_total_cost']:.1f}" if s["mean_total_cost"] is not None else "INFEAS"
        dc_str = f"{s['delta_cost_vs_B0_pct']:+.2f}%" if s["delta_cost_vs_B0_pct"] is not None else "—"
        om_str = f"{s['mean_true_omega_late']:.2f}" if s["mean_true_omega_late"] is not None else "—"
        dom_str = f"{s['delta_omega_vs_B0_pct']:+.2f}%" if s["delta_omega_vs_B0_pct"] is not None else "—"
        w_str = f"{s['mean_washes']:.2f}" if s["mean_washes"] is not None else "—"
        md.append(
            f"| `{s['regime_id']}` ({s['regime_label']}) | `{s['feasible_count']}/{s['total_instances']}` "
            f"| {c_str} | {dc_str} | {om_str} | {dom_str} | {w_str} "
            f"| {s['total_g3_dirty_viols']} | {s['total_g6_zone_viols']} | {s['total_g2_eps25_viols']} |"
        )

    md.extend(
        [
            "",
            "## Visualization",
            "",
            "![Biosecurity constraint ablation across B0-B5](fig_biosecurity_ablation.png)",
        ]
    )
    rep_path = RESULTS_DIR / "BIOSECURITY_ABLATION_REPORT.md"
    rep_path.write_text("\n".join(md) + "\n", encoding="utf-8")
    print(f"\nSaved report: {rep_path}", flush=True)
    print(f"Saved thesis figure: {fig_thesis}", flush=True)


if __name__ == "__main__":
    main()
