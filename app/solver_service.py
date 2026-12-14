#!/usr/bin/env python3
"""Stateless service layer wrapping the native C++17 BA-VRP engines & validators.

Strictly enforces Fixed-Station BA-VRP scope (y_w = y_bar, R4.6): users select
exogenously active C&D wash stations and risk/uncertainty parameters; all routes
and Pareto frontiers are solved by the real compiled C++17 engines and certified
by the independent Python validators.
"""
from __future__ import annotations

import json
import math
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

import numpy as np

REPO_ROOT = Path(__file__).resolve().parent.parent
CORE_DIR = REPO_ROOT / "experiments" / "ba_vrp_benchmark"
FULL_OP_DIR = REPO_ROOT / "experiments" / "full_operational_vrp_benchmark"
LEAN_FILE = REPO_ROOT / "lean" / "BaVrpProofs.lean"

if str(CORE_DIR) not in sys.path:
    sys.path.insert(0, str(CORE_DIR))
if str(FULL_OP_DIR) not in sys.path:
    sys.path.insert(0, str(FULL_OP_DIR))

import ch4_nb_core as C  # noqa: E402
from build_utils import ensure_native_binaries  # noqa: E402
from independent_validator import (  # noqa: E402
    FARMS,
    HIGH_FARMS,
    LAMBDA,
    RAW_COORDS,
    WASH_STATIONS,
    raw_dist,
    validate_bavrp_solution,
    validate_full_ch4_solution,
)
from run_full_ch4_benchmark import (  # noqa: E402
    TABLE_4_1_NODES,
    build_full_ch4_instance,
    solve_full_ch4_at_eps,
)
from run_vrp_sensitivity_suite import TFN_TABLE_4_4, right_alpha_cut  # noqa: E402

PROFILE_BIN = CORE_DIR / "bavrp_profile_bin"
CH4_CG_JSON = json.loads((CORE_DIR / "data" / "ch4_cg_instance.json").read_text(encoding="utf-8"))

ENGINE_BINARIES: list[tuple[str, Path, str]] = [
    ("bavrp_profile_bin", CORE_DIR / "bavrp_profile_bin", "Tier 1: Canonical Exact A2-Profile (Static + Memory)"),
    ("join_only_bin", CORE_DIR / "join_only_bin", "Tier 1: Bitmask Pareto Cover Join (Canonical)"),
    ("libch4srprice.so", CORE_DIR / "libch4srprice.so", "Tier 1: Canonical ESPPRC Pricer"),
    ("bavrp_profile_gen_bin", CORE_DIR / "bavrp_profile_gen_bin", "Tier 1: Generalized Exact A2-Profile (n <= 24)"),
    ("join_only_gen_bin", CORE_DIR / "join_only_gen_bin", "Tier 1: Generalized Bitmask Pareto Join"),
    ("libbavrpsrprice_gen.so", CORE_DIR / "libbavrpsrprice_gen.so", "Tier 1: Generalized ESPPRC Pricer"),
    ("bavrp_fuzzy_engine_bin", CORE_DIR / "bavrp_fuzzy_engine_bin", "Tier 1: Native In-Solver TFN Engine"),
    ("bavrp_full_ch4_bin", CORE_DIR / "bavrp_full_ch4_bin", "Tier 1: Full Ch.4 Operational (G1)-(G9) Engine"),
    ("libbavrpbeam.so", CORE_DIR / "libbavrpbeam.so", "Tier 2: 64-bit A2-Beam-VRP Pricer (n = 35, 55)"),
    ("libbavrpfullspec.so", CORE_DIR / "libbavrpfullspec.so", "Tier 2: 128-bit A2-Beam-FullSpec (Solomon n = 100)"),
    ("libvrp9c_fast.so", FULL_OP_DIR / "libvrp9c_fast.so", "Tier 3: Multi-Depot 9C Fast Core (n = 100..400)"),
]

CANONICAL_SCENARIOS = [
    {"id": "notebook_baseline", "label": "Notebook Baseline (Table 4.4, α = 0.80)"},
    {"id": "laya", "label": "SVNS Scenario: Laya (High Epistemic Risk)"},
    {"id": "deberta_ft", "label": "SVNS Scenario: DeBERTa-FT NLI"},
    {"id": "bart_mnli", "label": "SVNS Scenario: BART-MNLI NLI"},
    {"id": "ensemble", "label": "SVNS Scenario: NLI Ensemble"},
]

_LARGESCALE_CACHE: dict[str, Any] = {}


def ensure_all_engines() -> None:
    """Ensure all native C++17 engines are compiled if missing."""
    ensure_native_binaries()
    fast_so = FULL_OP_DIR / "libvrp9c_fast.so"
    if not fast_so.exists():
        subprocess.run(
            ["make", "-C", str(FULL_OP_DIR), "build-fast"],
            check=True,
            capture_output=True,
            text=True,
        )


def parse_lean_theorems() -> list[dict[str, Any]]:
    """Parse all formal theorem declarations directly from lean/BaVrpProofs.lean."""
    if not LEAN_FILE.exists():
        return []
    theorems: list[dict[str, Any]] = []
    lines = LEAN_FILE.read_text(encoding="utf-8").splitlines()
    decl_re = re.compile(r"^\s*(theorem|lemma)\s+([A-Za-z0-9_']+)")
    comment_buf: list[str] = []
    for lineno, line in enumerate(lines, start=1):
        stripped = line.strip()
        if stripped.startswith("--"):
            comment_buf.append(stripped.lstrip("- "))
            if len(comment_buf) > 4:
                comment_buf.pop(0)
            continue
        m = decl_re.match(line)
        if m:
            kind, name = m.group(1), m.group(2)
            note = " ".join(comment_buf[-2:]).strip() if comment_buf else ""
            theorems.append({"line": lineno, "kind": kind, "name": name, "note": note[:180]})
            comment_buf.clear()
        elif stripped == "":
            comment_buf.clear()
    return theorems


def _get_largescale_catalog() -> list[dict[str, Any]]:
    manifest_path = FULL_OP_DIR / "data_largescale" / "manifest_largescale.json"
    if not manifest_path.exists():
        return []
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    # Surface curated representative instances across n=100, 200, 300, 400 (test split first)
    by_cohort: dict[str, list[dict[str, Any]]] = {"n100": [], "n200": [], "n300": [], "n400": []}
    for e in manifest.get("instances", []):
        c = e.get("cohort", "")
        if c in by_cohort:
            by_cohort[c].append(e)
    curated: list[dict[str, Any]] = []
    for cohort in ("n100", "n200", "n300", "n400"):
        entries = sorted(by_cohort[cohort], key=lambda x: (0 if x.get("split") == "test" else 1, x["instance_id"]))
        for e in entries[:4]:
            wv = e.get("witness_validation", {})
            curated.append({
                "instance_id": e["instance_id"],
                "cohort": cohort,
                "n_farms": int(cohort[1:]),
                "split": e.get("split", ""),
                "layout": e.get("layout", ""),
                "fuzzy_regime": e.get("fuzzy_regime", ""),
                "witness_cost": round(float(wv.get("total_cost", 0.0)), 2),
                "witness_omega": round(float(wv.get("omega_defuzz_late", 0.0)), 3),
            })
    return curated


def get_catalog() -> dict[str, Any]:
    """Return UI metadata: scenarios, canonical network nodes, engines, Lean theorems, large-scale instances."""
    ensure_all_engines()
    canonical_nodes = []
    for nid in range(23):
        x, y = RAW_COORDS[nid]
        cat = C.nodes_category[nid]
        label = "Depot D0" if nid == 0 else (f"W{nid - 12}" if nid >= 13 else f"F{nid}")
        dem_p = 15 if (nid in FARMS and nid % 2 == 1) else 0
        dem_a = 10 if (nid in FARMS and nid % 2 == 0) else 0
        dem_b = 5 if nid in {2, 5, 8, 11} else 0
        canonical_nodes.append({
            "id": nid,
            "label": label,
            "x": x,
            "y": y,
            "category": cat,
            "dem_piglet": dem_p,
            "dem_adult": dem_a,
            "dem_backhaul": dem_b,
        })

    ch4_nodes = []
    for nid, info in sorted(TABLE_4_1_NODES.items()):
        ch4_nodes.append({
            "id": nid,
            "name": info["name"],
            "x": info["xy"][0] * 5.0,
            "y": info["xy"][1] * 5.0,
            "category": info["cat"],
            "tier": info["tier"],
            "zone": info["zone"],
            "small_only": info["small_only"],
        })

    engines = [
        {"name": name, "ready": path.exists(), "role": role}
        for name, path, role in ENGINE_BINARIES
    ]
    lean_bin = shutil.which("lean")
    theorems = parse_lean_theorems()

    return {
        "repo": "vkas0812-sys/ba-vrp",
        "taxonomy_coordinate": "(D3, N3, O2, U2b)",
        "scope_guard": "Fixed-Station BA-VRP (y_w = y_bar; endogenous LRP in vkas0812-sys/ba-lrp)",
        "canonical_scenarios": CANONICAL_SCENARIOS,
        "canonical_nodes": canonical_nodes,
        "ch4_nodes": ch4_nodes,
        "largescale_instances": _get_largescale_catalog(),
        "engines": engines,
        "engines_ready": sum(1 for e in engines if e["ready"]),
        "engines_total": len(engines),
        "lean_available": lean_bin is not None,
        "lean_path": lean_bin or "",
        "lean_declarations": theorems,
        "lean_declaration_count": len(theorems),
        "kpi_snapshot": {
            "static_speedup_vs_a1": "223.1× (0.176 s, 14/14 exact)",
            "memory_laya_points": "147/147 exact (2.30× vs A1)",
            "sp_milp_exact_match": "229/229 Pareto points (20/20)",
            "solomon_n55_hv": "0.8320 (#1, Friedman p = 7.35e-7)",
            "solomon_n100_wins": "6/6 Full-Spec (G1-G9) in 5.86 s",
            "largescale_n400_wins": "30/0/0 vs ALNS (p_Holm = 9.31e-9)",
            "mc_exceedance_drop": "52.56% -> 14.38% (76.8M MC)",
            "lean_theorems": "23 core VRP theorems (27 decl., 0 sorry)",
        },
    }


def _build_canonical_risk_params(
    scenario: str,
    use_alpha_cut: bool,
    alpha: float,
    delta_h_override: float | None,
) -> tuple[list[float], list[float], list[int], float, float, np.ndarray]:
    """Return (S, GS, HIGH, sc, dH, static_R) for canonical 23-node instance."""
    HIGH = [1 if i in HIGH_FARMS else 0 for i in range(23)]
    if use_alpha_cut:
        alpha = max(0.0, min(1.0, float(alpha)))
        fp = {
            tier: {
                "s": right_alpha_cut(TFN_TABLE_4_4["s"][tier], alpha),
                "g": right_alpha_cut(TFN_TABLE_4_4["g"][tier], alpha),
                "sus": right_alpha_cut(TFN_TABLE_4_4["sus"][tier], alpha),
            }
            for tier in ("low", "med", "high")
        }
        sc = float(TFN_TABLE_4_4["sc"])
        dH = right_alpha_cut(TFN_TABLE_4_4["dH"], alpha)
        if delta_h_override is not None:
            dH = max(0.01, min(0.95, float(delta_h_override)))
        S = [0.0] * 23
        GS = [0.0] * 23
        for f in range(1, 13):
            cat = C.nodes_category[f]
            S[f] = fp[cat]["s"]
            GS[f] = fp[cat]["g"] * fp[cat]["sus"]
        _, R_static = C.risk_matrices(fp, sc, dH)
        return S, GS, HIGH, sc, dH, R_static

    if scenario not in CH4_CG_JSON["scenarios"]:
        raise ValueError(f"Unknown scenario: {scenario}")
    raw = CH4_CG_JSON["scenarios"][scenario]
    S = [float(v) for v in raw["S"]]
    GS = [float(v) for v in raw["GS"]]
    sc = float(raw["sc"])
    dH = float(raw["dH"])
    if delta_h_override is not None:
        dH = max(0.01, min(0.95, float(delta_h_override)))
    # Derive consistent static matrix for static mode
    fp = {}
    for tier, rep_farm in (("low", 1), ("med", 2), ("high", 3)):
        # In static mode, s*g*sus = S[f] * GS[f]
        fp[tier] = {"s": S[rep_farm], "g": 1.0, "sus": GS[rep_farm]}
    if scenario == "notebook_baseline" and delta_h_override is None:
        _, R_static = C.risk_matrices(C.NB_FARM_PARAMS, C.NB_S_CLEAN, C.NB_DELTA_H)
    else:
        _, R_static = C.risk_matrices(fp, sc, dH)
    return S, GS, HIGH, sc, dH, R_static


def _trace_canonical_route(
    path: list[int],
    mode: str,
    S: list[float],
    GS: list[float],
    sc: float,
    dH: float,
    R_static: np.ndarray,
) -> dict[str, Any]:
    """Recompute exact step-by-step cost, load, time, contamination rho, and arc risk."""
    rho = sc
    load = 0
    tm = 0
    cost = 0
    washes = 0
    max_risk = 0.0
    steps = [{"node": path[0], "rho_after": round(rho, 4), "arc_risk": 0.0, "cum_cost": 0, "cum_time": 0, "event": "depart"}]

    for a, b in zip(path[:-1], path[1:]):
        d = raw_dist(a, b)
        d_int = int(d)
        dec = math.exp(-LAMBDA * d)
        cost += d_int + (30 if b in WASH_STATIONS else 0)
        tm += d_int + (20 if a in WASH_STATIONS else 0) + (10 if b in FARMS else 0)
        if b in FARMS:
            if b % 2 == 1:
                load += 15
            if mode == "static":
                arc_r = float(R_static[a][b])
                rho_next = rho
            else:
                arc_r = 100.0 * rho * GS[b] * dec
                rho_next = S[b] + (1.0 - S[b]) * rho
            ev = "farm_high" if b in HIGH_FARMS else "farm"
        elif b in WASH_STATIONS:
            washes += 1
            if mode == "static":
                arc_r = float(R_static[a][b])
                rho_next = sc
            else:
                arc_r = 100.0 * rho * dH * dec
                rho_next = sc + (1.0 - sc) * (dH * rho)
            ev = "wash"
        else:
            if mode == "static":
                arc_r = float(R_static[a][b])
                rho_next = sc
            else:
                arc_r = 100.0 * rho * dec
                rho_next = sc
            ev = "return"
        max_risk = max(max_risk, arc_r)
        rho = rho_next
        steps.append({
            "node": b,
            "rho_after": round(rho, 4),
            "arc_risk": round(arc_r, 3),
            "cum_cost": cost,
            "cum_time": tm,
            "event": ev,
        })

    return {
        "path": path,
        "cost": cost,
        "time": tm,
        "load_piglet": load,
        "washes": washes,
        "max_risk": round(max_risk, 3),
        "steps": steps,
    }


def _eval_expost_tfn_spread(routes: list[list[int]]) -> dict[str, float]:
    """Compute exact 3-point ex-post TFN interval [Omega_L, Omega_M, Omega_R] on Table 4.4."""
    out = {}
    for label, idx in (("omL", 0), ("omM", 1), ("omR", 2)):
        S_c = [0.0] * 23
        GS_c = [0.0] * 23
        for f in range(1, 13):
            cat = C.nodes_category[f]
            S_c[f] = TFN_TABLE_4_4["s"][cat][idx]
            GS_c[f] = TFN_TABLE_4_4["g"][cat][idx] * TFN_TABLE_4_4["sus"][cat][idx]
        dH_c = TFN_TABLE_4_4["dH"][idx]
        sc_c = TFN_TABLE_4_4["sc"]
        peak = 0.0
        for path in routes:
            rho = sc_c
            for a, b in zip(path[:-1], path[1:]):
                dec = math.exp(-LAMBDA * raw_dist(a, b))
                if b in FARMS:
                    peak = max(peak, 100.0 * rho * GS_c[b] * dec)
                    rho = S_c[b] + (1.0 - S_c[b]) * rho
                elif b in WASH_STATIONS:
                    peak = max(peak, 100.0 * rho * dH_c * dec)
                    rho = sc_c + (1.0 - sc_c) * (dH_c * rho)
                else:
                    peak = max(peak, 100.0 * rho * dec)
        out[label] = round(peak, 3)
    return out


def solve_canonical_exact(
    mode: str = "memory",
    scenario: str = "notebook_baseline",
    use_alpha_cut: bool = False,
    alpha: float = 0.80,
    delta_h_override: float | None = None,
    active_ws: list[int] | None = None,
    eps_max: float = 58.0,
) -> dict[str, Any]:
    """Run native C++17 zero-MILP A2-Profile (bavrp_profile_bin) & verify every Pareto point."""
    ensure_all_engines()
    if mode not in ("static", "memory"):
        raise ValueError("mode must be 'static' or 'memory'")

    if not active_ws:
        active_ws = [15, 22] if mode == "static" else [13, 18, 20, 22]
    active_ws = sorted({int(w) for w in active_ws if 13 <= int(w) <= 22})
    if not active_ws:
        raise ValueError("Select at least one active C&D wash station (W1..W10).")
    if mode == "memory" and len(active_ws) > 5:
        raise ValueError("For interactive speed in memory mode, select at most 5 active C&D wash stations.")

    S, GS, HIGH, sc, dH, R_static = _build_canonical_risk_params(
        scenario=scenario,
        use_alpha_cut=use_alpha_cut,
        alpha=alpha,
        delta_h_override=delta_h_override,
    )

    mode_int = 0 if mode == "static" else 1
    wcap = 4 if mode == "static" else 2
    allow_depot_wash = 1 if mode == "static" else 0
    eps_cap = float(eps_max)

    lines = [
        f"{mode_int} 800 40 10 {wcap} {allow_depot_wash} 1 {eps_cap:.4f}",
        f"{len(active_ws)} " + " ".join(map(str, active_ws)),
        " ".join(map(str, CH4_CG_JSON["QF"])),
    ]
    for r in CH4_CG_JSON["CST"]:
        lines.append(" ".join(map(str, r)))
    for r in CH4_CG_JSON["TT"]:
        lines.append(" ".join(map(str, r)))
    if mode_int == 0:
        for r in R_static:
            lines.append(" ".join(map(str, r)))
    else:
        for r in CH4_CG_JSON["DEC"]:
            lines.append(" ".join(f"{float(v):.10f}" for v in r))
        lines.append(" ".join(f"{v:.8f}" for v in S))
        lines.append(" ".join(f"{v:.8f}" for v in GS))
        lines.append(" ".join(map(str, HIGH)))
        lines.append(f"{sc:.8f} {dH:.8f}")

    t0 = time.perf_counter()
    proc = subprocess.run(
        [str(PROFILE_BIN)],
        input="\n".join(lines) + "\n",
        text=True,
        capture_output=True,
        timeout=45,
        check=True,
    )
    wall_ms = (time.perf_counter() - t0) * 1000.0

    routes_dict: dict[int, list[int]] = {}
    pareto_raw: list[tuple[int, float, list[int]]] = []
    stats: dict[str, Any] = {}
    for ln in proc.stdout.splitlines():
        pts = ln.split()
        if not pts:
            continue
        if pts[0] == "STATS":
            stats = {
                "labels": int(pts[1]),
                "raw_routes": int(pts[2]),
                "sky_routes": int(pts[3]),
                "pricing_ms": round(float(pts[4]), 2),
                "join_ms": round(float(pts[5]), 2),
                "wall_ms": round(wall_ms, 2),
            }
        elif pts[0] == "PARETO":
            nr = int(pts[3])
            pareto_raw.append((int(pts[1]), float(pts[2]), [int(x) for x in pts[4:4 + nr]]))
        elif pts[0] == "ROUTE":
            rid, plen = int(pts[1]), int(pts[6])
            routes_dict[rid] = [int(x) for x in pts[7:7 + plen]]

    pareto_raw.sort(key=lambda x: (x[0], -x[1]))
    ws_set = set(active_ws)
    m0_cost = pareto_raw[0][0] if pareto_raw else None
    m0_omega = pareto_raw[0][1] if pareto_raw else None

    frontier: list[dict[str, Any]] = []
    all_verified = True
    for idx, (cost, om, rids) in enumerate(pareto_raw):
        rpaths = [routes_dict[r] for r in rids]
        rep = validate_bavrp_solution(
            rpaths,
            ws_set,
            om + 1e-6,
            mode=mode,
            static_R=R_static if mode == "static" else None,
            S_vec=S if mode == "memory" else None,
            GS_vec=GS if mode == "memory" else None,
            sc=sc,
            dH=dH,
        )
        ok = rep.feasible and rep.routing_cost == cost and abs(rep.omega - om) < 1e-4
        if not ok:
            all_verified = False

        detailed_routes = [_trace_canonical_route(p, mode, S, GS, sc, dH, R_static) for p in rpaths]
        total_washes = sum(rt["washes"] for rt in detailed_routes)
        pob_pct = round(100.0 * (cost - m0_cost) / m0_cost, 2) if m0_cost else 0.0
        risk_drop_pct = round(100.0 * (m0_omega - om) / m0_omega, 2) if (m0_omega and m0_omega > 1e-9) else 0.0
        tfn_spread = _eval_expost_tfn_spread(rpaths) if mode == "memory" else None

        frontier.append({
            "index": idx,
            "cost": cost,
            "omega": round(om, 3),
            "n_vehicles": len(rpaths),
            "total_washes": total_washes,
            "pob_pct": pob_pct,
            "risk_reduction_pct": risk_drop_pct,
            "verified": ok,
            "tfn_spread": tfn_spread,
            "routes": detailed_routes,
        })

    return {
        "engine": "bavrp_profile_bin (C++17 Zero-MILP A2-Profile)",
        "mode": mode,
        "scenario": f"TFN right α-cut (α={alpha:.2f})" if use_alpha_cut else scenario,
        "alpha": round(float(alpha), 3) if use_alpha_cut else None,
        "delta_h": round(dH, 4),
        "active_ws": active_ws,
        "active_ws_labels": [f"W{w - 12}" for w in active_ws],
        "eps_max": eps_cap,
        "all_verified": all_verified,
        "n_pareto": len(frontier),
        "stats": stats,
        "m0_baseline": {"cost": m0_cost, "omega": round(m0_omega, 3) if m0_omega is not None else None},
        "frontier": frontier,
    }


def solve_full_ch4(
    eps: float = 35.0,
    fuzzy_mode: int = 2,
    alpha: float = 0.80,
    beta: float = 0.90,
    c_max_cross: int = 2,
    active_ws: list[int] | None = None,
) -> dict[str, Any]:
    """Run Full Chapter 4 (G1)-(G9) multi-depot engine (bavrp_full_ch4_bin) + validator."""
    ensure_all_engines()
    inst = build_full_ch4_instance(q_small=3, coord_scale=5.0, alpha=alpha)
    valid_ws = set(inst["wash_stations"])
    if not active_ws:
        active_ws = list(inst["fixed_active_ws"])
    active_ws = sorted({int(w) for w in active_ws if int(w) in valid_ws})
    if not active_ws:
        raise ValueError("Select at least one active C&D wash station for Full Ch.4.")

    t0 = time.perf_counter()
    sol = solve_full_ch4_at_eps(
        inst=inst,
        active_ws=active_ws,
        eps=float(eps),
        fuzzy_mode=int(fuzzy_mode),
        alpha=float(alpha),
        dL=0.0,
        dR=0.0,
        beta=float(beta),
        c_max_cross=int(c_max_cross),
        wcap=2,
    )
    wall_ms = (time.perf_counter() - t0) * 1000.0

    fuzzy_labels = {
        -1: f"Pre-Defuzz Right α-cut (α={alpha:.2f})",
        0: f"In-Solver TFN Post-α (α={alpha:.2f})",
        2: f"In-Solver TFN Credibility (Cr ≥ {beta:.2f})",
    }
    if sol is None:
        return {
            "engine": "bavrp_full_ch4_bin (C++17 Full Ch.4 G1-G9)",
            "feasible": False,
            "message": f"No feasible multi-depot G1-G9 schedule found at risk cap ε = {eps:.1f}. Try raising ε or activating more C&D stations.",
            "fuzzy_label": fuzzy_labels.get(int(fuzzy_mode), str(fuzzy_mode)),
            "active_ws": active_ws,
            "wall_ms": round(wall_ms, 2),
        }

    rep = validate_full_ch4_solution(
        inst,
        sol["truck_schedules"],
        set(active_ws),
        float(eps),
        fuzzy_mode=int(fuzzy_mode),
        alpha=float(alpha),
        beta=float(beta),
        c_max_cross=int(c_max_cross),
    )

    fleet_map = {int(v["truck_id"]): v for v in inst["fleet"]}
    coords_map = inst["coords"]
    node_meta = {
        nid: {
            "id": nid,
            "name": TABLE_4_1_NODES[nid]["name"],
            "x": float((coords_map[nid] if nid in coords_map else coords_map[str(nid)])[0]),
            "y": float((coords_map[nid] if nid in coords_map else coords_map[str(nid)])[1]),
            "cat": TABLE_4_1_NODES[nid]["cat"],
            "tier": TABLE_4_1_NODES[nid]["tier"],
            "zone": inst["zones"][nid],
            "small_only": nid in inst["small_only_farms"],
            "qp": inst["q_piglet"][nid],
            "qa": inst["q_adult"][nid],
            "qb": inst["q_backhaul"][nid],
            "tw": [inst["tw_a"][nid], inst["tw_b"][nid]],
        }
        for nid in sorted(TABLE_4_1_NODES.keys())
    }

    schedules_out = []
    wash_set = set(inst["wash_stations"])
    farm_set = set(inst["farms"])
    for ts in sol["truck_schedules"]:
        tid = int(ts["truck_id"])
        vspec = fleet_map[tid]
        trips_out = []
        for t_idx, path in enumerate(ts["trips"]):
            trip_cost = int(vspec["fixed_fee"])
            trip_washes = 0
            qp_tot = qa_tot = qb_tot = 0
            for a, b in zip(path[:-1], path[1:]):
                trip_cost += int(inst["CST"][a][b])
                if b in wash_set:
                    trip_washes += 1
                if b in farm_set:
                    qp_tot += int(inst["q_piglet"][b])
                    qa_tot += int(inst["q_adult"][b])
                    qb_tot += int(inst["q_backhaul"][b])
            trips_out.append({
                "trip_index": t_idx + 1,
                "path": path,
                "cost": trip_cost,
                "washes": trip_washes,
                "loads": {"piglet": qp_tot, "adult": qa_tot, "backhaul": qb_tot},
            })
        schedules_out.append({
            "truck_id": tid,
            "vtype": vspec.get("category", f"Type-{vspec['vtype']}"),
            "home_depot": int(vspec["home_depot"]),
            "allowed_small": bool(vspec["allowed_small"]),
            "is_outsourced": int(vspec["vtype"]) == 2,
            "trips": trips_out,
        })

    return {
        "engine": "bavrp_full_ch4_bin + HiGHS SP-MILP + Savelsbergh Scheduler",
        "feasible": True,
        "verified": bool(rep.feasible),
        "violations": list(rep.violations),
        "fuzzy_mode": int(fuzzy_mode),
        "fuzzy_label": fuzzy_labels.get(int(fuzzy_mode), str(fuzzy_mode)),
        "eps": float(eps),
        "c_max_cross": int(c_max_cross),
        "active_ws": active_ws,
        "total_cost": int(sol["total_cost"]),
        "eff_om": round(float(sol["eff_om"]), 3),
        "tfn_spread": {
            "omL": round(float(sol["omL"]), 3),
            "omM": round(float(sol["omM"]), 3),
            "omR": round(float(sol["omR"]), 3),
        },
        "n_trips": int(sol["n_trips"]),
        "n_trucks_used": int(sol["n_trucks_used"]),
        "outsourced_trips": int(sol["outsourced_trips"]),
        "labels": int(sol["labels"]),
        "n_sky_routes": int(sol["n_sky_routes"]),
        "wall_ms": round(wall_ms, 2),
        "nodes": list(node_meta.values()),
        "schedules": schedules_out,
    }


def _load_largescale_assets() -> tuple[dict[str, Any], Any]:
    if "witnesses" not in _LARGESCALE_CACHE:
        from hgs_lns_9c import HgsLnsGenome  # noqa: E402

        wits = json.loads((FULL_OP_DIR / "data_largescale" / "witnesses_largescale.json").read_text(encoding="utf-8"))
        evo_blob = json.loads((FULL_OP_DIR / "results" / "evolved_largescale_hgs_best.json").read_text(encoding="utf-8"))
        _LARGESCALE_CACHE["witnesses"] = wits
        _LARGESCALE_CACHE["evo_genome"] = HgsLnsGenome.from_dict(evo_blob["genome"])
    return _LARGESCALE_CACHE["witnesses"], _LARGESCALE_CACHE["evo_genome"]


def solve_largescale_9c(
    instance_id: str = "vrp9_n100_01",
    budget_s: float = 2.0,
    alpha: float = 0.80,
    seed: int = 42,
) -> dict[str, Any]:
    """Run Tier 3 zero-MILP Evo-HGS-LNS-9C (libvrp9c_fast.so) on n = 100..400 instances."""
    ensure_all_engines()
    if not re.fullmatch(r"vrp9_n(100|200|300|400)_\d{2}", instance_id):
        raise ValueError(f"Invalid large-scale instance ID: {instance_id}")
    inst_path = FULL_OP_DIR / "data_largescale" / f"{instance_id}.json"
    if not inst_path.exists():
        raise ValueError(f"Instance not found: {instance_id}")

    budget_s = max(0.8, min(10.0, float(budget_s)))
    alpha = max(0.0, min(1.0, float(alpha)))
    seed = int(seed)

    from fast_core_bindings import FastVrp9cEngine  # noqa: E402
    from hgs_lns_9c import solve_hgs_lns_9c  # noqa: E402
    from route_engine_9c import prepare_instance  # noqa: E402
    from validator import validate_pure_vrp_solution  # noqa: E402

    wits, evo_genome = _load_largescale_assets()
    inst = json.loads(inst_path.read_text(encoding="utf-8"))
    p = prepare_instance(inst)
    fast = FastVrp9cEngine(p, alpha=alpha)

    t0 = time.perf_counter()
    res = solve_hgs_lns_9c(
        p=p,
        fast=fast,
        witness_entry=wits[instance_id],
        budget_s=budget_s,
        seed=seed,
        genome=evo_genome,
        alpha=alpha,
    )
    wall_ms = (time.perf_counter() - t0) * 1000.0

    front_records = sorted(res.get("front_records", []), key=lambda r: (float(r["cost"]), -float(r["omega_defuzz"])))
    veh_map = {int(v["id"]): v for v in inst["vehicles"]}
    wash_set = set(inst["wash_stations"])

    # Prepare node geometry for SVG map
    coords_raw = inst["coords"]
    farm_classes = inst.get("farm_risk_classes", {})
    active_set = set(inst["active_stations"])
    nodes_out = []
    for nid_str, xy in coords_raw.items():
        nid = int(nid_str)
        if nid in inst["depots"]:
            cat = "depot"
        elif nid in wash_set:
            cat = "wash_active" if nid in active_set else "wash_inactive"
        else:
            cat = farm_classes.get(str(nid), "low")
        nodes_out.append({"id": nid, "x": float(xy[0]), "y": float(xy[1]), "category": cat})

    m0_cost = float(front_records[0]["cost"]) if front_records else None
    m0_omega = float(front_records[0]["omega_defuzz"]) if front_records else None

    frontier_out = []
    all_verified = True
    for idx, rec in enumerate(front_records):
        sol = rec["solution"]
        om = float(rec["omega_defuzz"])
        cost = float(rec["cost"])
        rep = validate_pure_vrp_solution(
            inst,
            sol,
            eps=om + 1e-4,
            alpha=alpha,
            defuzz_method="right_alpha_cut",
            defuzz_timing="late",
        )
        if not rep.feasible:
            all_verified = False
        routes_flat = []
        total_washes = 0
        outsourced = 0
        for vid_s, trips in sol.get("vehicle_trips", {}).items():
            vspec = veh_map[int(vid_s)]
            is_out = int(vspec["type"]) == 2
            for t in trips:
                path = [int(x) for x in t["route"]]
                w_cnt = sum(1 for x in path if x in wash_set)
                total_washes += w_cnt
                if is_out:
                    outsourced += 1
                routes_flat.append({
                    "vehicle_id": int(vid_s),
                    "home_depot": int(vspec["home_depot"]),
                    "vtype": int(vspec["type"]),
                    "is_outsourced": is_out,
                    "washes": w_cnt,
                    "path": path,
                })
        om_tfn = rec.get("omega_tfn", (om, om, om))
        pob_pct = round(100.0 * (cost - m0_cost) / m0_cost, 2) if m0_cost else 0.0
        risk_drop = round(100.0 * (m0_omega - om) / m0_omega, 2) if (m0_omega and m0_omega > 1e-9) else 0.0
        frontier_out.append({
            "index": idx,
            "cost": round(cost, 2),
            "omega": round(om, 3),
            "tfn_spread": {
                "omL": round(float(om_tfn[0]), 3),
                "omM": round(float(om_tfn[1]), 3),
                "omR": round(float(om_tfn[2]), 3),
            },
            "n_trips": len(routes_flat),
            "n_vehicles": len(sol.get("vehicle_trips", {})),
            "total_washes": total_washes,
            "outsourced_trips": outsourced,
            "pob_pct": pob_pct,
            "risk_reduction_pct": risk_drop,
            "verified": bool(rep.feasible),
            "routes": routes_flat,
        })

    return {
        "engine": "Evo-HGS-LNS-9C + libvrp9c_fast.so (C++17 Zero-MILP)",
        "instance_id": instance_id,
        "n_farms": len(inst["farms"]),
        "n_depots": len(inst["depots"]),
        "n_active_ws": len(inst["active_stations"]),
        "layout": inst.get("layout", ""),
        "fuzzy_regime": inst.get("fuzzy_regime", ""),
        "budget_s": budget_s,
        "alpha": alpha,
        "seed": seed,
        "wall_ms": round(wall_ms, 2),
        "total_evaluated": int(res.get("total_evaluated", 0)),
        "milp_calls": int(res.get("milp_calls", 0)),
        "all_verified": all_verified,
        "n_pareto": len(frontier_out),
        "nodes": nodes_out,
        "frontier": frontier_out,
    }


def run_verification(suite: str) -> dict[str, Any]:
    """Run a whitelisted reproducibility verification suite and return stdout + status."""
    py = sys.executable
    suites: dict[str, tuple[list[str], Path, str]] = {
        "core_tests": (
            [py, "test_validator_fault_injection.py"],
            CORE_DIR,
            "Core Validator Fault-Injection (6/6) + 14/14 Engine Differential + n=6 Brute-Force Oracle",
        ),
        "full_ch4_tests": (
            [py, "test_full_ch4_g1_g9.py"],
            CORE_DIR,
            "Full Chapter 4 Operational (G1)-(G9) Fault-Injection & Multi-Trip Tests (12/12)",
        ),
        "largescale_tests": (
            [py, "test_largescale_suite.py"],
            FULL_OP_DIR,
            "Large-Scale Multi-Depot n=100..400 SHA-256 Witnesses & 800+ Route C++/Python Parity",
        ),
        "lean4": (
            ["lean", "-DwarningAsError=true", str(LEAN_FILE)],
            REPO_ROOT,
            "Lean 4 Machine-Check of 23 Core VRP Theorems (27 declarations, 0 sorry)",
        ),
        "ref_sync": (
            [py, "scripts/audit_references/build_ref_views.py", "doc/references", "--check"],
            REPO_ROOT,
            "SSOT 40-Entry Q1/Q2 Bibliography & DOI Sync Check",
        ),
    }
    if suite not in suites:
        raise ValueError(f"Unknown verification suite: {suite}")

    cmd, cwd, desc = suites[suite]
    if suite == "lean4" and shutil.which("lean") is None:
        return {
            "suite": suite,
            "description": desc,
            "ok": False,
            "exit_code": 127,
            "skipped_reason": "lean binary is not installed in this slim image; run target 'verify' (docker compose --profile verify run --rm verify) to machine-check Lean 4.",
            "stdout": "",
            "stderr": "",
            "elapsed_ms": 0.0,
        }

    ensure_all_engines()
    t0 = time.perf_counter()
    proc = subprocess.run(cmd, cwd=str(cwd), text=True, capture_output=True, timeout=120)
    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    return {
        "suite": suite,
        "description": desc,
        "ok": proc.returncode == 0,
        "exit_code": proc.returncode,
        "stdout": proc.stdout[-8000:],
        "stderr": proc.stderr[-4000:],
        "elapsed_ms": round(elapsed_ms, 1),
    }
