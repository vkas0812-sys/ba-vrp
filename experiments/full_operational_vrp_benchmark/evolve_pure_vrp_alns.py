#!/usr/bin/env python3
"""Zero-Leakage Evolutionary Heuristic Design on 15 Train / 10 Val Pure VRP Instances.

Strictly uses ONLY `split == 'train'` (15) for evolutionary fitness search and
`split == 'val'` (10) for final champion selection (`ALNS-Evolved-9C`).
Test instances (`30`) are NEVER touched during training or selection.

Saves:
  - results/evolved_alns_best.json
  - results/EVOLUTION_TRAIN_VAL_REPORT.md
"""
from __future__ import annotations

from dataclasses import replace
import json
from pathlib import Path
import random
import statistics
import sys
import time
from typing import Any

HERE = Path(__file__).resolve().parent
DATA_DIR = HERE / "data"
RESULTS_DIR = HERE / "results"
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from alns_pure_vrp import (  # noqa: E402
    BASELINE_ALNS_CONFIG,
    AlnsConfig,
    solve_biobjective_alns,
)
from route_engine_9c import PreparedInstance, prepare_instance  # noqa: E402
from validator import compute_hypervolume_2d, validate_pure_vrp_solution  # noqa: E402


def _norm_hv(front: list[tuple[float, float]], ref_pt: tuple[float, float]) -> float:
    area = float(ref_pt[0]) * float(ref_pt[1])
    if area <= 0.0:
        return 0.0
    return compute_hypervolume_2d(front, ref_pt) / area


def _seed_population() -> list[AlnsConfig]:
    """Generation 0: Baseline + 5 structured domain heuristics."""
    return [
        BASELINE_ALNS_CONFIG,
        replace(
            BASELINE_ALNS_CONFIG,
            name="Evo-RiskFocus",
            w_worst_risk=2.4,
            w_biosecure_wash=2.6,
            w_regret2=1.5,
            prewash_high_bias=24.0,
            new_trip_penalty=10.0,
        ),
        replace(
            BASELINE_ALNS_CONFIG,
            name="Evo-ZoneConsolidate",
            w_zone_consolidate=2.5,
            w_shaw=2.2,
            w_trip_ruin=1.8,
            zone_cross_penalty=24.0,
            shaw_zone_weight=25.0,
            new_trip_penalty=26.0,
        ),
        replace(
            BASELINE_ALNS_CONFIG,
            name="Evo-RegretHeavy",
            w_regret2=2.8,
            w_worst_cost=2.0,
            w_greedy_cost=1.2,
            destroy_frac_min=0.14,
            destroy_frac_max=0.32,
            sa_temp_scale=0.06,
        ),
        replace(
            BASELINE_ALNS_CONFIG,
            name="Evo-BioWashBalanced",
            w_biosecure_wash=2.2,
            w_regret2=2.0,
            w_worst_risk=1.8,
            w_shaw=1.8,
            prewash_high_bias=18.0,
            zone_cross_penalty=16.0,
            new_trip_penalty=14.0,
            cooling_rate=0.95,
        ),
        replace(
            BASELINE_ALNS_CONFIG,
            name="Evo-AggressiveRuin",
            w_trip_ruin=2.4,
            w_worst_cost=1.8,
            w_regret2=2.0,
            w_biosecure_wash=1.8,
            destroy_frac_min=0.18,
            destroy_frac_max=0.35,
            sa_temp_scale=0.08,
            cooling_rate=0.92,
        ),
    ]


def _mutate_config(parent: AlnsConfig, rng: random.Random, new_name: str) -> AlnsConfig:
    def _jit(val: float, lo: float, hi: float, scale: float = 0.25) -> float:
        factor = math.exp(rng.uniform(-scale, scale)) if "math" in globals() else 1.0 + rng.uniform(-scale, scale)
        return max(lo, min(hi, float(val * factor)))

    # Pure multiplicative/bounded jitter
    def _jit_lin(val: float, lo: float, hi: float, scale: float = 0.30) -> float:
        return max(lo, min(hi, float(val) * (1.0 + rng.uniform(-scale, scale))))

    dmin = _jit_lin(parent.destroy_frac_min, 0.08, 0.22, 0.20)
    dmax = max(dmin + 0.05, _jit_lin(parent.destroy_frac_max, 0.16, 0.38, 0.20))
    return AlnsConfig(
        name=new_name,
        w_random=_jit_lin(parent.w_random, 0.2, 4.0),
        w_worst_cost=_jit_lin(parent.w_worst_cost, 0.2, 4.0),
        w_worst_risk=_jit_lin(parent.w_worst_risk, 0.2, 4.0),
        w_shaw=_jit_lin(parent.w_shaw, 0.2, 4.0),
        w_trip_ruin=_jit_lin(parent.w_trip_ruin, 0.2, 4.0),
        w_greedy_cost=_jit_lin(parent.w_greedy_cost, 0.2, 4.0),
        w_regret2=_jit_lin(parent.w_regret2, 0.2, 4.0),
        w_biosecure_wash=_jit_lin(parent.w_biosecure_wash, 0.2, 4.0),
        w_zone_consolidate=_jit_lin(parent.w_zone_consolidate, 0.2, 4.0),
        destroy_frac_min=dmin,
        destroy_frac_max=dmax,
        shaw_zone_weight=_jit_lin(parent.shaw_zone_weight, 4.0, 35.0),
        shaw_risk_weight=_jit_lin(parent.shaw_risk_weight, 4.0, 30.0),
        new_trip_penalty=_jit_lin(parent.new_trip_penalty, 4.0, 40.0),
        zone_cross_penalty=_jit_lin(parent.zone_cross_penalty, 2.0, 35.0),
        prewash_high_bias=_jit_lin(parent.prewash_high_bias, 0.0, 35.0),
        sa_temp_scale=_jit_lin(parent.sa_temp_scale, 0.015, 0.12),
        cooling_rate=max(0.88, min(0.98, parent.cooling_rate + rng.uniform(-0.02, 0.02))),
        adapt_decay=max(0.65, min(0.92, parent.adapt_decay + rng.uniform(-0.05, 0.05))),
    )


def _crossover(p1: AlnsConfig, p2: AlnsConfig, rng: random.Random, new_name: str) -> AlnsConfig:
    d1 = p1.to_dict()
    d2 = p2.to_dict()
    child = {"name": new_name}
    for k in d1:
        if k == "name":
            continue
        alpha_mix = rng.choice([0.0, 0.5, 1.0])
        child[k] = float(d1[k]) * alpha_mix + float(d2[k]) * (1.0 - alpha_mix)
    child["destroy_frac_max"] = max(child["destroy_frac_min"] + 0.05, child["destroy_frac_max"])
    return AlnsConfig(**child)


def _eval_config_on_split(
    cfg: AlnsConfig,
    prepared: dict[str, PreparedInstance],
    raw_insts: dict[str, dict[str, Any]],
    witnesses: dict[str, dict[str, Any]],
    ref_pts: dict[str, tuple[float, float]],
    iids: list[str],
    eps_schedule: tuple[float, ...],
    iters_per_eps: int,
    seed_offset: int = 0,
    verify_validator: bool = False,
) -> dict[str, Any]:
    hvs: list[float] = []
    bcs: list[float] = []
    mos: list[float] = []
    times: list[float] = []

    for idx, iid in enumerate(iids):
        p = prepared[iid]
        res = solve_biobjective_alns(
            p,
            witnesses[iid],
            config=cfg,
            alpha=0.80,
            eps_schedule=eps_schedule,
            iters_per_eps=iters_per_eps,
            seed=p.raw["seed"] + seed_offset + idx,
        )
        if verify_validator:
            inst = raw_insts[iid]
            for rec in res["front_records"]:
                rep = validate_pure_vrp_solution(
                    inst, rec["solution"], eps=float("inf"), alpha=0.80, defuzz_timing="late"
                )
                if not rep.feasible:
                    raise AssertionError(f"ALNS produced infeasible solution on {iid}: {rep.violations}")

        front = [(r["cost"], r["omega_defuzz"]) for r in res["front_records"]]
        hvs.append(_norm_hv(front, ref_pts[iid]))
        bcs.append(min(c for c, _ in front))
        mos.append(min(o for _, o in front))
        times.append(res["runtime_s"])

    return {
        "name": cfg.name,
        "mean_hv": statistics.mean(hvs),
        "mean_best_cost": statistics.mean(bcs),
        "mean_min_om": statistics.mean(mos),
        "mean_time_s": statistics.mean(times),
        "config": cfg.to_dict(),
    }


def main() -> None:
    t_start = time.perf_counter()
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    manifest = json.loads((DATA_DIR / "manifest.json").read_text(encoding="utf-8"))
    witnesses = json.loads((DATA_DIR / "baseline_witnesses.json").read_text(encoding="utf-8"))

    train_ids = [e["instance_id"] for e in manifest["instances"] if e["split"] == "train"]
    val_ids = [e["instance_id"] for e in manifest["instances"] if e["split"] == "val"]
    test_ids = [e["instance_id"] for e in manifest["instances"] if e["split"] == "test"]
    assert len(train_ids) == 15 and len(val_ids) == 10 and len(test_ids) == 30
    assert not (set(train_ids) & set(test_ids)) and not (set(val_ids) & set(test_ids))

    raw_insts: dict[str, dict[str, Any]] = {}
    prepared: dict[str, PreparedInstance] = {}
    ref_pts: dict[str, tuple[float, float]] = {}

    for iid in train_ids + val_ids:
        inst = json.loads((DATA_DIR / f"{iid}.json").read_text(encoding="utf-8"))
        raw_insts[iid] = inst
        prepared[iid] = prepare_instance(inst)
        wc = witnesses[iid]["cost_witness"]
        rep = validate_pure_vrp_solution(inst, wc, eps=float("inf"), alpha=0.80, defuzz_timing="late")
        assert rep.feasible
        ref_pts[iid] = (rep.total_cost * 1.15 + 100.0, 100.0)

    # Stratified 9-instance train mini-batch (3 n12 + 3 n25 + 3 n50) for fast generational screening
    train_mini = (
        [i for i in train_ids if "_n12_" in i][:3]
        + [i for i in train_ids if "_n25_" in i][:3]
        + [i for i in train_ids if "_n50_" in i][:3]
    )

    rng = random.Random(2026)
    pop = _seed_population()
    history: list[dict[str, Any]] = []
    seen_elites: dict[str, tuple[AlnsConfig, float]] = {}

    print("=" * 88, flush=True)
    print(f"EVOLUTIONARY HEURISTIC DESIGN (Train={len(train_ids)}, MiniBatch={len(train_mini)}, Val={len(val_ids)})", flush=True)
    print("=" * 88, flush=True)

    for gen in range(4):
        gen_scores: list[tuple[dict[str, Any], AlnsConfig]] = []
        print(f"\n--- Generation {gen} (pop={len(pop)}) ---", flush=True)
        for cfg in pop:
            ev = _eval_config_on_split(
                cfg,
                prepared,
                raw_insts,
                witnesses,
                ref_pts,
                train_mini,
                eps_schedule=(60.0, 35.0, 22.0, 17.0),
                iters_per_eps=16,
                seed_offset=100,
                verify_validator=False,
            )
            gen_scores.append((ev, cfg))
            seen_elites[cfg.name] = (cfg, ev["mean_hv"])
            print(
                f"  {cfg.name:24s} | train9_HV={ev['mean_hv']:.5f} | bestC={ev['mean_best_cost']:7.1f} "
                f"| minOm={ev['mean_min_om']:5.2f} | {ev['mean_time_s']:.2f}s/inst",
                flush=True,
            )

        gen_scores.sort(key=lambda pair: (-pair[0]["mean_hv"], pair[0]["mean_best_cost"], pair[0]["mean_min_om"]))
        history.append({"generation": gen, "ranking": [x[0] for x in gen_scores]})

        if gen < 3:
            elite1 = gen_scores[0][1]
            elite2 = gen_scores[1][1]
            next_pop = [elite1, elite2]
            next_pop.append(_crossover(elite1, elite2, rng, f"Evo-G{gen+1}-Cross"))
            for m_idx in range(3):
                parent = elite1 if m_idx < 2 else elite2
                next_pop.append(_mutate_config(parent, rng, f"Evo-G{gen+1}-Mut{m_idx+1}"))
            pop = next_pop

    # Full 15-train confirmation on baseline + top 3 unique configs from Gen 3
    final_pool: list[AlnsConfig] = [BASELINE_ALNS_CONFIG]
    for _, cfg in gen_scores[:3]:
        if cfg.name != BASELINE_ALNS_CONFIG.name:
            final_pool.append(cfg)

    print(f"\n--- Validation Screening on ALL {len(val_ids)} Unseen Val Instances ---", flush=True)
    val_results: list[tuple[dict[str, Any], AlnsConfig]] = []
    for cfg in final_pool:
        ev_val = _eval_config_on_split(
            cfg,
            prepared,
            raw_insts,
            witnesses,
            ref_pts,
            val_ids,
            eps_schedule=(100.0, 50.0, 35.0, 25.0, 20.0, 16.0),
            iters_per_eps=28,
            seed_offset=700,
            verify_validator=True,
        )
        val_results.append((ev_val, cfg))
        print(
            f"  [VAL-10] {cfg.name:24s} | val_HV={ev_val['mean_hv']:.5f} | bestC={ev_val['mean_best_cost']:7.1f} "
            f"| minOm={ev_val['mean_min_om']:5.2f} | {ev_val['mean_time_s']:.2f}s/inst",
            flush=True,
        )

    val_results.sort(key=lambda pair: (-pair[0]["mean_hv"], pair[0]["mean_best_cost"], pair[0]["mean_min_om"]))
    best_val_eval, best_cfg = val_results[0]
    frozen_cfg = replace(best_cfg, name="ALNS-Evolved-9C")

    base_val = next(ev for ev, c in val_results if c.name == BASELINE_ALNS_CONFIG.name)
    hv_gain_pct = 100.0 * (best_val_eval["mean_hv"] - base_val["mean_hv"]) / max(1e-9, base_val["mean_hv"])

    payload = {
        "chosen_source_name": best_cfg.name,
        "frozen_name": "ALNS-Evolved-9C",
        "train_instances": train_ids,
        "val_instances": val_ids,
        "total_wall_s": time.perf_counter() - t_start,
        "frozen_config": frozen_cfg.to_dict(),
        "baseline_config": BASELINE_ALNS_CONFIG.to_dict(),
        "val_comparison": [ev for ev, _ in val_results],
        "evolution_history": history,
    }
    (RESULTS_DIR / "evolved_alns_best.json").write_text(
        json.dumps(payload, indent=2) + "\n", encoding="utf-8"
    )

    md_lines = [
        "# Evolutionary Heuristic Design Report (`15 Train / 10 Val`, Zero Test Leakage)",
        "",
        f"- **Selected Champion:** `{best_cfg.name}` $\\to$ frozen as `ALNS-Evolved-9C`",
        f"- **Validation Split (`10` unseen instances):** Baseline HV `{base_val['mean_hv']:.5f}` $\\to$ Evolved HV `{best_val_eval['mean_hv']:.5f}` (`{hv_gain_pct:+.2f}%`)",
        f"- **Validation Best Cost:** `{base_val['mean_best_cost']:.1f}` $\\to$ `{best_val_eval['mean_best_cost']:.1f}` | **Min $\\Omega_{{\\text{{late}}}}$:** `{base_val['mean_min_om']:.2f}` $\\to$ `{best_val_eval['mean_min_om']:.2f}`",
        f"- **Total evolution wall time:** `{payload['total_wall_s']:.1f} s`",
        "",
        "## Validation Leaderboard (`M = 10`, 100% Validator Verified)",
        "",
        "| Candidate | Val Mean Norm HV | Val Best Cost | Val Min Omega_late | Mean Time (s) |",
        "|:---|---:|---:|---:|---:|",
    ]
    for ev, _ in val_results:
        md_lines.append(
            f"| `{ev['name']}` | {ev['mean_hv']:.5f} | {ev['mean_best_cost']:.1f} | {ev['mean_min_om']:.2f} | {ev['mean_time_s']:.3f} |"
        )
    (RESULTS_DIR / "EVOLUTION_TRAIN_VAL_REPORT.md").write_text(
        "\n".join(md_lines) + "\n", encoding="utf-8"
    )
    print(f"\nSaved evolved champion `{best_cfg.name}` as `ALNS-Evolved-9C` ({hv_gain_pct:+.2f}% val HV).", flush=True)


if __name__ == "__main__":
    main()
