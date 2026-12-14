#!/usr/bin/env python3
"""Shared Infrastructure for Large-Scale Multi-Depot Pure BA-VRP (n = 100..400).

Provides:
  - Fixed equal wall-clock time budgets T_max(n) = {100: 4.0s, 200: 6.0s, 300: 8.0s, 400: 10.0s}
  - Anytime Hypervolume checkpoint tracker (25%, 50%, 75%, 100% of T_max)
  - 100% independent `validator.py` verification & outsourced trip counter
  - Fair timeboxed baselines: `solve_alns_base_timeboxed` (0 MILP) & `solve_a2_beam_timeboxed`
"""
from __future__ import annotations

import json
import math
from pathlib import Path
import random
import sys
import time
from typing import Any

import numpy as np
from scipy.optimize import Bounds, LinearConstraint, linprog, milp
from scipy.sparse import coo_matrix

HERE = Path(__file__).resolve().parent
DATA_LS_DIR = HERE / "data_largescale"
RESULTS_DIR = HERE / "results"
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from alns_pure_vrp import (  # noqa: E402
    BASELINE_ALNS_CONFIG,
    AlnsConfig,
    AlnsSolution,
    TripEvalCache,
    _apply_move,
    _destroy_select,
    _remove_farms,
    _repair_state,
    _select_weighted,
    solution_from_witness,
)
from fast_core_bindings import FastVrp9cEngine  # noqa: E402
from route_engine_9c import (  # noqa: E402
    PreparedInstance,
    RouteCol,
    evaluate_trip_9c,
    pack_trips_into_vehicles,
    prepare_instance,
    skyline_prune_3d,
    witness_to_cols,
)
from validator import (  # noqa: E402
    compute_hypervolume_2d,
    extract_pareto_front,
    validate_pure_vrp_solution,
)

TIME_BUDGET_BY_COHORT: dict[str, float] = {
    "n100": 4.0,
    "n200": 6.0,
    "n300": 8.0,
    "n400": 10.0,
}

ANYTIME_FRACS: tuple[float, ...] = (0.25, 0.50, 0.75, 1.00)


def load_largescale_split(
    split: str,
) -> tuple[list[dict[str, Any]], dict[str, PreparedInstance], dict[str, dict[str, Any]], dict[str, tuple[float, float]]]:
    """Load `manifest_largescale.json` entries for `split` ('train'|'val'|'test')."""
    manifest = json.loads((DATA_LS_DIR / "manifest_largescale.json").read_text(encoding="utf-8"))
    witnesses = json.loads((DATA_LS_DIR / "witnesses_largescale.json").read_text(encoding="utf-8"))
    entries = [e for e in manifest["instances"] if e["split"] == split]
    preps: dict[str, PreparedInstance] = {}
    wits: dict[str, dict[str, Any]] = {}
    val_refs: dict[str, tuple[float, float]] = {}

    for e in entries:
        iid = e["instance_id"]
        inst = json.loads((DATA_LS_DIR / e["file"]).read_text(encoding="utf-8"))
        preps[iid] = prepare_instance(inst)
        wits[iid] = witnesses[iid]
        w_cost = float(e["witness_validation"]["total_cost"])
        val_refs[iid] = (round(1.15 * w_cost, 2), 65.0)
    return entries, preps, wits, val_refs


def norm_hv(front: list[tuple[float, float]], ref_pt: tuple[float, float]) -> float:
    area = float(ref_pt[0]) * float(ref_pt[1])
    if area <= 0.0:
        return 0.0
    return compute_hypervolume_2d(front, ref_pt) / area


class AnytimeArchive:
    """Tracks live Pareto points & anytime HV checkpoints at 25/50/75/100% wall time."""

    def __init__(self, t_start: float, budget_s: float) -> None:
        self.t_start = t_start
        self.budget_s = max(1e-6, budget_s)
        self.deadline = t_start + budget_s
        self.events: list[tuple[float, float, float]] = []  # (elapsed_s, cost, omega_defuzz)
        self.unique_sigs: set[tuple[float, float]] = set()
        self.unique_records: list[dict[str, Any]] = []
        self.total_evaluated = 0
        self.dup_hits = 0

    def add_record(self, rec: dict[str, Any], now: float | None = None) -> None:
        self.total_evaluated += 1
        c = float(rec["cost"])
        o = float(rec["omega_defuzz"])
        sig = (round(c, 4), round(o, 4))
        if sig in self.unique_sigs:
            self.dup_hits += 1
            return
        self.unique_sigs.add(sig)
        self.unique_records.append(rec)
        el = (time.perf_counter() if now is None else now) - self.t_start
        self.events.append((el, c, o))

    def finalize_front(self, ref_pt: tuple[float, float] | None = None) -> dict[str, Any]:
        front_pts = extract_pareto_front(
            [(r["cost"], r["omega_defuzz"]) for r in self.unique_records], tol=1e-6
        )
        front_recs: list[dict[str, Any]] = []
        for fc, fo in front_pts:
            m = next(
                r
                for r in self.unique_records
                if abs(float(r["cost"]) - fc) <= 1e-6 and abs(float(r["omega_defuzz"]) - fo) <= 1e-6
            )
            front_recs.append(m)

        archive_dom = max(0, len(self.unique_records) - len(front_recs))
        anytime_pts: dict[str, list[tuple[float, float]]] = {}
        for frac in ANYTIME_FRACS:
            cutoff = frac * self.budget_s + 0.05
            pts_t = [(c, o) for el, c, o in self.events if el <= cutoff]
            f_t = extract_pareto_front(pts_t, tol=1e-6) if pts_t else []
            anytime_pts[f"{int(round(frac * 100))}pct"] = f_t

        out: dict[str, Any] = {
            "front_records": front_recs,
            "raw_records": self.unique_records,
            "weakly_dominated_count": 0,  # Pareto front filtered cleanly
            "archive_dominated_count": archive_dom,
            "duplicate_hits": self.dup_hits,
            "total_evaluated": self.total_evaluated,
            "anytime_fronts": anytime_pts,
        }
        if ref_pt is not None:
            out["anytime_hv"] = {
                k: norm_hv(v, ref_pt) for k, v in anytime_pts.items()
            }
        return out


def count_outsourced_trips(p: PreparedInstance, sol_dict: dict[str, Any]) -> int:
    vtype_by_id = {int(v["id"]): int(v["type"]) for v in p.raw["vehicles"]}
    cnt = 0
    for vid_s, trips in sol_dict.get("vehicle_trips", {}).items():
        if vtype_by_id.get(int(vid_s), 0) == 2:
            cnt += len(trips)
    return cnt


def verify_front_with_validator(
    p: PreparedInstance,
    front_recs: list[dict[str, Any]],
    alpha: float = 0.80,
) -> tuple[bool, list[str], float, float]:
    """Independently verify 100% of returned Pareto solutions via `validator.py`."""
    errors: list[str] = []
    max_c_drift = 0.0
    max_o_drift = 0.0
    for idx, rec in enumerate(front_recs):
        rep = validate_pure_vrp_solution(
            p.raw,
            rec["solution"],
            eps=float("inf"),
            alpha=alpha,
            defuzz_method="right_alpha_cut",
            defuzz_timing="late",
        )
        if not rep.feasible:
            errors.append(f"pt[{idx}] violations={rep.violations}")
            continue
        max_c_drift = max(max_c_drift, abs(rep.total_cost - float(rec["cost"])))
        max_o_drift = max(max_o_drift, abs(rep.omega_defuzz - float(rec["omega_defuzz"])))
        if max_c_drift > 1e-4 or max_o_drift > 1e-4:
            errors.append(
                f"pt[{idx}] drift cost=({rep.total_cost} vs {rec['cost']}) om=({rep.omega_defuzz} vs {rec['omega_defuzz']})"
            )
    return (len(errors) == 0), errors, max_c_drift, max_o_drift


# ---------------------------------------------------------------------------
# Baseline 1: Time-Bounded ALNS-Base-9C (0 MILPs)
# ---------------------------------------------------------------------------


def solve_alns_base_timeboxed(
    p: PreparedInstance,
    witness_entry: dict[str, Any],
    budget_s: float,
    seed: int = 42,
    alpha: float = 0.80,
    config: AlnsConfig = BASELINE_ALNS_CONFIG,
) -> dict[str, Any]:
    """PR #29 `ALNS-Base-9C` extended with strict wall-clock budget loop for fair comparison."""
    t0 = time.perf_counter()
    deadline = t0 + float(budget_s)
    rng = random.Random(seed)
    cache = TripEvalCache(p, alpha=alpha)
    tracker = AnytimeArchive(t0, budget_s)

    init_sols: list[AlnsSolution] = []
    for k in ("cost_witness", "biosecure_witness"):
        if k in witness_entry and witness_entry[k]:
            s = solution_from_witness(p, cache, witness_entry[k])
            init_sols.append(s)
            tracker.add_record(s.to_record(), now=time.perf_counter())
    if not init_sols:
        raise RuntimeError(f"No initial witness on {p.raw['instance_id']}")

    archive: list[AlnsSolution] = list(init_sols)
    destroy_ops = ["random", "worst_cost", "worst_risk", "shaw", "trip_ruin"]
    repair_ops = ["greedy_cost", "regret2", "biosecure_wash", "zone_consolidate"]
    d_weights = {
        "random": config.w_random,
        "worst_cost": config.w_worst_cost,
        "worst_risk": config.w_worst_risk,
        "shaw": config.w_shaw,
        "trip_ruin": config.w_trip_ruin,
    }
    r_weights = {
        "greedy_cost": config.w_greedy_cost,
        "regret2": config.w_regret2,
        "biosecure_wash": config.w_biosecure_wash,
        "zone_consolidate": config.w_zone_consolidate,
    }

    eps_schedule = (100.0, 50.0, 35.0, 25.0, 20.0, 16.0)
    n_f = p.n_farms
    q_lo = max(2, int(round(config.destroy_frac_min * n_f)))
    q_hi = max(q_lo + 1, min(28, int(round(config.destroy_frac_max * n_f))))

    eps_idx = 0
    while time.perf_counter() < deadline:
        eps = eps_schedule[eps_idx % len(eps_schedule)]
        eps_idx += 1
        feas_for_eps = [s for s in archive if s.omega_defuzz <= eps + 1e-6]
        if feas_for_eps:
            cur = min(feas_for_eps, key=lambda s: (s.total_cost, s.omega_defuzz)).clone()
        else:
            cur = min(archive, key=lambda s: (s.omega_defuzz, s.total_cost)).clone()

        best_c, best_o = cur.total_cost, cur.omega_defuzz
        temp = max(10.0, config.sa_temp_scale * max(100.0, cur.total_cost))

        for _it in range(25):
            if time.perf_counter() >= deadline:
                break
            d_op = _select_weighted(destroy_ops, d_weights, rng)
            r_op = _select_weighted(repair_ops, r_weights, rng)
            q = rng.randint(q_lo, min(n_f - 1, q_hi))

            victim_farms = _destroy_select(p, cur, d_op, q, config, rng)
            partial, unass = _remove_farms(p, cache, cur, victim_farms)
            cand = _repair_state(p, cache, partial, unass, r_op, eps, config, rng)
            if cand is None:
                continue

            archive.append(cand)
            tracker.add_record(cand.to_record(), now=time.perf_counter())

            cur_ok = cur.omega_defuzz <= eps + 1e-6
            cand_ok = cand.omega_defuzz <= eps + 1e-6
            accept = False
            reward = 0.0
            if cand_ok and not cur_ok:
                accept = True
                reward = 6.0
            elif not cand_ok and cur_ok:
                accept = False
            elif not cand_ok and not cur_ok:
                if cand.omega_defuzz < cur.omega_defuzz - 1e-4:
                    accept = True
                    reward = 4.0
            else:
                delta = cand.total_cost - cur.total_cost
                if cand.total_cost < best_c - 1e-4 or (
                    abs(cand.total_cost - best_c) <= 1e-4 and cand.omega_defuzz < best_o - 1e-4
                ):
                    best_c, best_o = cand.total_cost, cand.omega_defuzz
                    accept = True
                    reward = 8.0
                elif delta < -1e-4 or (abs(delta) <= 1e-4 and cand.omega_defuzz < cur.omega_defuzz - 1e-4):
                    accept = True
                    reward = 4.0
                elif rng.random() < math.exp(-delta / max(1e-6, temp)):
                    accept = True
                    reward = 1.0

            if accept:
                cur = cand
            if reward > 0.0:
                d_weights[d_op] = config.adapt_decay * d_weights[d_op] + (1.0 - config.adapt_decay) * reward
                r_weights[r_op] = config.adapt_decay * r_weights[r_op] + (1.0 - config.adapt_decay) * reward
            temp *= config.cooling_rate

    fin = tracker.finalize_front()
    fin["method"] = "ALNS-Base-9C"
    fin["runtime_s"] = time.perf_counter() - t0
    fin["milp_calls"] = 0
    fin["harvested_cols"] = skyline_prune_3d(list(cache.harvested.values()), by_group=True)
    return fin


# ---------------------------------------------------------------------------
# Baseline 2: Fair Time-Bounded Global A2-Beam-9C (with C++17 Beam CG)
# ---------------------------------------------------------------------------


def _harvest_fast_bounded(
    p: PreparedInstance,
    fast: FastVrp9cEngine,
    witness_entry: dict[str, Any],
    deadline: float,
    seed: int = 42,
) -> list[RouteCol]:
    """Timeboxed global column harvester using C++17 eval_trip."""
    rng = random.Random(seed)
    cols: dict[tuple[tuple[int, int], tuple[int, ...]], RouteCol] = {}

    def _add(dep: int, vt: int, rt: tuple[int, ...] | list[int]) -> None:
        c = fast.eval_trip(dep, vt, rt)
        if c is not None:
            cols[(c.group_key, c.route)] = c

    for c in witness_to_cols(p, witness_entry, alpha=fast.alpha):
        cols[(c.group_key, c.route)] = c

    # 1. Single-farm direct & washed + nearest pairwise consolidation
    for gk in sorted(p.group_specs):
        if time.perf_counter() >= deadline:
            break
        dep, vt = gk
        compat = [f for f in p.farms if vt in p.allowed_types[f]]
        ws_dep = sorted(p.active_stations, key=lambda w: p.dist_float[(dep, w)])
        for f in compat:
            if time.perf_counter() >= deadline:
                break
            _add(dep, vt, (dep, f, dep))
            ws_near = sorted(p.active_stations, key=lambda w: p.dist_float[(f, w)] + p.dist_float[(w, dep)])
            for w in ws_near[:2]:
                _add(dep, vt, (dep, f, w, dep))
            if p.dist_float[(dep, f)] <= 65.0:
                nbs = sorted((g for g in compat if g != f), key=lambda g: p.dist_float[(f, g)])[:3]
                for f2 in nbs:
                    _add(dep, vt, (dep, f, f2, dep))
                    w_b = min(p.active_stations, key=lambda w: p.dist_float[(f2, w)] + p.dist_float[(w, dep)])
                    _add(dep, vt, (dep, f, f2, w_b, dep))
                    if f in p.high_farms or f2 in p.high_farms:
                        w_m = min(p.active_stations, key=lambda w: p.dist_float[(f, w)] + p.dist_float[(w, f2)])
                        _add(dep, vt, (dep, f, w_m, f2, w_b, dep))
        if ws_dep and compat:
            # Nearest-neighbor multi-start sweeps
            gspec = p.group_specs[gk]
            for s_idx in range(4):
                if time.perf_counter() >= deadline:
                    break
                rem = list(compat)
                if s_idx == 0:
                    rem.sort(key=lambda f: p.dist_float[(dep, f)])
                elif s_idx == 1:
                    rem.sort(key=lambda f: p.tw_close[f])
                elif s_idx == 2:
                    rem.sort(key=lambda f: (0 if f not in p.high_farms else 1, p.dist_float[(dep, f)]))
                else:
                    rng.shuffle(rem)
                while rem and time.perf_counter() < deadline:
                    sf = rem.pop(0)
                    cur = [sf]
                    qp, qa, qb = p.q_piglet[sf], p.q_adult[sf], p.q_backhaul[sf]
                    cnet, mnet = p.q_net[sf], max(0.0, p.q_net[sf])
                    while len(cur) < 4 and rem:
                        lf = cur[-1]
                        nxt = None
                        best_d = 1e18
                        for cand in rem[:40]:
                            if (
                                qp + p.q_piglet[cand] <= gspec["cap_piglet"] + 1e-9
                                and qa + p.q_adult[cand] <= gspec["cap_adult"] + 1e-9
                                and qb + p.q_backhaul[cand] <= gspec["cap_backhaul"] + 1e-9
                                and qp + qa + p.q_piglet[cand] + p.q_adult[cand] + max(mnet, cnet + p.q_net[cand]) <= gspec["cap_total"] + 1e-9
                            ):
                                d = p.dist_float[(lf, cand)]
                                if d < best_d:
                                    best_d = d
                                    nxt = cand
                        if nxt is None:
                            break
                        rem.remove(nxt)
                        cur.append(nxt)
                        qp += p.q_piglet[nxt]
                        qa += p.q_adult[nxt]
                        qb += p.q_backhaul[nxt]
                        cnet += p.q_net[nxt]
                        mnet = max(mnet, cnet)
                    _add(dep, vt, [dep] + cur + [dep])
                    if any(x in p.high_farms for x in cur):
                        we = min(p.active_stations, key=lambda w: p.dist_float[(cur[-1], w)] + p.dist_float[(w, dep)])
                        _add(dep, vt, [dep] + cur + [we, dep])
    return skyline_prune_3d(list(cols.values()), by_group=True)


def solve_sp_milp_late_deadline(
    p: PreparedInstance,
    cols: list[RouteCol],
    eps: float,
    alpha: float,
    deadline: float,
    call_cap_s: float = 1.5,
    theta: float = 1e-4,
    max_lazy_cuts: int = 4,
) -> tuple[dict[str, Any] | None, int]:
    """Global SP-MILP with strict wall-clock deadline cap."""
    rem_t = deadline - time.perf_counter()
    if rem_t < 0.08:
        return None, 0
    n_f = p.n_farms
    n_ws = p.n_active_ws
    valid = [c for c in cols if c.omega_defuzz <= eps + 1e-6]
    if not valid:
        return None, 0

    nC = len(valid)
    idx_omM = nC
    idx_omR = nC + 1
    nVars = nC + 2

    c_vec = np.zeros(nVars, dtype=np.float64)
    integrality = np.zeros(nVars, dtype=np.float64)
    lb = np.zeros(nVars, dtype=np.float64)
    ub = np.full(nVars, np.inf, dtype=np.float64)

    for k, col in enumerate(valid):
        integrality[k] = 1.0
        ub[k] = 1.0
        c_vec[k] = col.cost
    c_vec[idx_omM] = theta * alpha
    c_vec[idx_omR] = theta * (1.0 - alpha)

    rows: list[int] = []
    cols_i: list[int] = []
    vals: list[float] = []
    lhs: list[float] = []
    rhs: list[float] = []
    r_id = 0

    def add_row(entries: list[tuple[int, float]], lo: float, hi: float) -> None:
        nonlocal r_id
        for cl, vl in entries:
            rows.append(r_id)
            cols_i.append(cl)
            vals.append(vl)
        lhs.append(lo)
        rhs.append(hi)
        r_id += 1

    farm_cols: list[list[int]] = [[] for _ in range(n_f)]
    for k, col in enumerate(valid):
        m = col.farm_mask
        while m:
            lsb = m & -m
            fi = lsb.bit_length() - 1
            farm_cols[fi].append(k)
            m ^= lsb
    for fi in range(n_f):
        if not farm_cols[fi]:
            return None, 0
        add_row([(k, 1.0) for k in farm_cols[fi]], 1.0, 1.0)

    for wi in range(n_ws):
        ent = [(k, float(valid[k].wuse[wi])) for k in range(nC) if valid[k].wuse[wi] > 0]
        if ent:
            add_row(ent, -np.inf, float(p.ws_cap))

    for gk in sorted(p.group_specs):
        vehs = p.vehicles_by_group[gk]
        k_cnt = len(vehs)
        gk_cols = [k for k in range(nC) if valid[k].group_key == gk]
        if gk_cols:
            add_row([(k, 1.0) for k in gk_cols], -np.inf, float(k_cnt * p.max_trips_per_vehicle))
            dep = gk[0]
            dur_ent = [
                (k, float(valid[k].min_end_time - p.tw_open[dep] + p.reload_time))
                for k in gk_cols
            ]
            add_row(
                dur_ent,
                -np.inf,
                float(k_cnt) * (min(p.tw_close[dep], p.horizon) - p.tw_open[dep] + p.reload_time),
            )

    for fi in range(n_f):
        ent_M = [(k, float(valid[k].omega_tfn[1])) for k in farm_cols[fi] if valid[k].omega_tfn[1] > 0.0]
        if ent_M:
            add_row(ent_M + [(idx_omM, -1.0)], -np.inf, 0.0)
        ent_R = [(k, float(valid[k].omega_tfn[2])) for k in farm_cols[fi] if valid[k].omega_tfn[2] > 0.0]
        if ent_R:
            add_row(ent_R + [(idx_omR, -1.0)], -np.inf, 0.0)

    if not np.isinf(eps):
        add_row([(idx_omM, alpha), (idx_omR, 1.0 - alpha)], -np.inf, float(eps) + 1e-7)

    milp_calls = 0
    for _ in range(max_lazy_cuts):
        tlim = min(call_cap_s, deadline - time.perf_counter())
        if tlim < 0.06:
            break
        mat = coo_matrix((vals, (rows, cols_i)), shape=(r_id, nVars)).tocsc()
        res = milp(
            c_vec,
            integrality=integrality,
            bounds=Bounds(lb, ub),
            constraints=LinearConstraint(mat, lhs, rhs),
            options={"time_limit": max(0.06, tlim), "mip_rel_gap": 0.0},
        )
        milp_calls += 1
        if res.x is None:
            return None, milp_calls
        sel_idx = [k for k in range(nC) if res.x[k] > 0.5]
        sel_cols = [valid[k] for k in sel_idx]
        sol = pack_trips_into_vehicles(p, sel_cols)
        if sol is not None:
            omM = max(c.omega_tfn[1] for c in sel_cols)
            omR = max(c.omega_tfn[2] for c in sel_cols)
            om_def = float(omR - alpha * (omR - omM))
            return {
                "cost": float(sum(c.cost for c in sel_cols)),
                "omega_defuzz": om_def,
                "omega_tfn": (
                    max(c.omega_tfn[0] for c in sel_cols),
                    omM,
                    omR,
                ),
                "solution": sol,
                "selected_cols": sel_cols,
            }, milp_calls
        add_row([(k, 1.0) for k in sel_idx], -np.inf, float(len(sel_idx) - 1))

    return None, milp_calls


def solve_a2_beam_timeboxed(
    p: PreparedInstance,
    fast: FastVrp9cEngine,
    witness_entry: dict[str, Any],
    budget_s: float,
    seed: int = 42,
    alpha: float = 0.80,
) -> dict[str, Any]:
    """Fair wall-clock-bounded global A2-Beam-9C using C++17 Beam CG + global SP-MILP."""
    t0 = time.perf_counter()
    deadline = t0 + float(budget_s)
    tracker = AnytimeArchive(t0, budget_s)
    cache = TripEvalCache(p, alpha=alpha)

    # Seed baseline witnesses unconditionally in tracker
    init_wit_cols: list[RouteCol] = []
    for k in ("cost_witness", "biosecure_witness"):
        if k in witness_entry and witness_entry[k]:
            s = solution_from_witness(p, cache, witness_entry[k])
            rec = s.to_record()
            tracker.add_record(rec, now=time.perf_counter())
            init_wit_cols.extend(rec["selected_cols"])

    harvest_deadline = t0 + min(0.20 * budget_s, max(0.25, budget_s - 1.0))
    init_cols = _harvest_fast_bounded(p, fast, witness_entry, harvest_deadline, seed=seed)
    pool: dict[tuple[tuple[int, int], tuple[int, ...]], RouteCol] = {
        (c.group_key, c.route): c for c in init_cols
    }
    for c in init_wit_cols:
        pool[(c.group_key, c.route)] = c

    # Global LP + C++17 Beam ESPPRC CG up to 42% of budget
    cg_deadline = t0 + 0.42 * budget_s
    n_f = p.n_farms
    n_ws = p.n_active_ws
    group_list = sorted(p.group_specs)
    ws_flags = [1] * n_ws

    for eps_a in (60.0, 35.0, 22.0):
        if time.perf_counter() >= cg_deadline:
            break
        cur_cols = [c for c in pool.values() if c.omega_defuzz <= eps_a + 1e-6]
        if not cur_cols:
            continue
        nC = len(cur_cols)
        nVars = nC + n_f
        c_vec = np.array([c.cost for c in cur_cols] + [1e5] * n_f, dtype=np.float64)
        rows: list[int] = []
        cols_i: list[int] = []
        vals: list[float] = []
        for k, col in enumerate(cur_cols):
            m = col.farm_mask
            while m:
                lsb = m & -m
                fi = lsb.bit_length() - 1
                rows.append(fi)
                cols_i.append(k)
                vals.append(1.0)
                m ^= lsb
        for fi in range(n_f):
            rows.append(fi)
            cols_i.append(nC + fi)
            vals.append(1.0)
        Aeq = coo_matrix((vals, (rows, cols_i)), shape=(n_f, nVars)).tocsc()
        beq = np.ones(n_f, dtype=np.float64)

        u_rows: list[int] = []
        u_cols: list[int] = []
        u_vals: list[float] = []
        bub: list[float] = []
        u_id = 0
        for wi in range(n_ws):
            for k, col in enumerate(cur_cols):
                if col.wuse[wi] > 0:
                    u_rows.append(u_id); u_cols.append(k); u_vals.append(float(col.wuse[wi]))
            bub.append(float(p.ws_cap))
            u_id += 1
        gk_rc: dict[tuple[int, int], int] = {}
        gk_rt: dict[tuple[int, int], int] = {}
        for gk in group_list:
            vehs = p.vehicles_by_group[gk]
            k_cnt = len(vehs)
            dep = gk[0]
            gk_rc[gk] = u_id
            for k, col in enumerate(cur_cols):
                if col.group_key == gk:
                    u_rows.append(u_id); u_cols.append(k); u_vals.append(1.0)
            bub.append(float(k_cnt * p.max_trips_per_vehicle))
            u_id += 1
            gk_rt[gk] = u_id
            for k, col in enumerate(cur_cols):
                if col.group_key == gk:
                    u_rows.append(u_id); u_cols.append(k)
                    u_vals.append(float(col.min_end_time - p.tw_open[dep] + p.reload_time))
            bub.append(float(k_cnt) * (min(p.tw_close[dep], p.horizon) - p.tw_open[dep] + p.reload_time))
            u_id += 1
        Aub = coo_matrix((u_vals, (u_rows, u_cols)), shape=(u_id, nVars)).tocsc()
        lp = linprog(c_vec, A_ub=Aub, b_ub=np.array(bub), A_eq=Aeq, b_eq=beq, bounds=(0.0, None), method="highs")
        if lp.success:
            pi_f = {p.farms[fi]: float(lp.eqlin.marginals[fi]) for fi in range(n_f)}
            mu_w = {p.active_stations[wi]: float(lp.ineqlin.marginals[wi]) for wi in range(n_ws)}
            sc_g = {gk: float(lp.ineqlin.marginals[gk_rc[gk]]) for gk in group_list}
            st_g = {gk: float(lp.ineqlin.marginals[gk_rt[gk]]) for gk in group_list}
            priced = fast.beam_price_subset(p.farms, pi_f, mu_w, sc_g, st_g, ws_flags, eps_a, 24, 5, 120)
            for col in priced:
                pool[(col.group_key, col.route)] = col

    final_cols = skyline_prune_3d(list(pool.values()), by_group=True)
    fmap = {(c.group_key, c.route): c for c in final_cols}
    for c in init_wit_cols:
        fmap.setdefault((c.group_key, c.route), c)
    final_cols = list(fmap.values())

    # Hybrid SP-MILP Sweep bounded by remaining deadline
    total_milps = 0
    call_cap = max(0.8, 0.22 * budget_s)
    current_min_om = float("inf")
    best_infeas = -1.0

    for anc in (80.0, 50.0, 35.0, 25.0, 18.0):
        if time.perf_counter() >= deadline - 0.10:
            break
        if anc <= best_infeas + 1e-6 or anc >= current_min_om - 1e-4:
            continue
        res, nc = solve_sp_milp_late_deadline(p, final_cols, anc, alpha, deadline, call_cap_s=call_cap)
        total_milps += nc
        if res is None:
            best_infeas = anc
            break
        tracker.add_record(res, now=time.perf_counter())
        current_min_om = min(current_min_om, float(res["omega_defuzz"]))

    # HV-gap bisection / floor push while time remains
    split_intervals: set[tuple[int, int]] = set()
    while time.perf_counter() < deadline - 0.12 and total_milps < 18:
        cur_f = extract_pareto_front([(r["cost"], r["omega_defuzz"]) for r in tracker.unique_records], tol=1e-6)
        if len(cur_f) < 2:
            eps_try = current_min_om - 2.0
            if eps_try <= best_infeas + 0.1 or eps_try <= 0.0:
                break
        else:
            cur_f.sort(key=lambda pt: -pt[1])
            best_sc = -1.0
            eps_try = -1.0
            best_k = None
            for (c_hi, o_hi), (c_lo, o_lo) in zip(cur_f[:-1], cur_f[1:]):
                if o_hi - o_lo <= 0.5:
                    continue
                k = (int(round(o_hi * 100)), int(round(o_lo * 100)))
                if k in split_intervals:
                    continue
                sc = max(1.0, c_lo - c_hi) * (o_hi - o_lo)
                if sc > best_sc:
                    best_sc = sc
                    eps_try = 0.5 * (o_hi + o_lo)
                    best_k = k
            if best_k is None:
                break
            split_intervals.add(best_k)
        res, nc = solve_sp_milp_late_deadline(p, final_cols, eps_try, alpha, deadline, call_cap_s=call_cap)
        total_milps += nc
        if res is not None:
            tracker.add_record(res, now=time.perf_counter())
            current_min_om = min(current_min_om, float(res["omega_defuzz"]))

    fin = tracker.finalize_front()
    fin["method"] = "A2-Beam-9C"
    fin["runtime_s"] = time.perf_counter() - t0
    fin["milp_calls"] = total_milps
    fin["pool_size"] = len(final_cols)
    return fin
