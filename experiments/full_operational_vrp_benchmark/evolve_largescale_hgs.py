#!/usr/bin/env python3
"""Track 3A: Zero-Leakage Structural & Behavioral Evolution for Evo-HGS-LNS-9C.

Strictly uses `split == 'train'` (10 large-scale instances) for search and
`split == 'val'` (10 large-scale instances, 2 seeds) for champion selection.
NEVER accesses `split == 'test'`.

Saves:
  - results/evolved_largescale_hgs_best.json
  - appends Track 3A summary to results/RESEARCH_LOOP_LOG.md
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
RESULTS_DIR = HERE / "results"
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from fast_core_bindings import FastVrp9cEngine  # noqa: E402
from hgs_lns_9c import HgsLnsGenome, solve_hgs_lns_9c  # noqa: E402
from largescale_common import (  # noqa: E402
    TIME_BUDGET_BY_COHORT,
    count_outsourced_trips,
    load_largescale_split,
    norm_hv,
    verify_front_with_validator,
)

TRAIN_BUDGET_BY_COHORT: dict[str, float] = {
    "n100": 2.0,
    "n200": 3.0,
    "n300": 4.0,
    "n400": 5.0,
}


def _seed_population(base: HgsLnsGenome) -> list[HgsLnsGenome]:
    return [
        replace(base, name="HGS-Base"),
        replace(
            base,
            name="Evo-DeepVND-Sqrt",
            destroy_scale_mode="sqrt_n",
            destroy_coeff=1.40,
            k_nn=22,
            vnd_mode="periodic_full",
            vnd_max_inter_moves=24,
            crossover_period=4,
            bottleneck_ruin_prob=0.30,
            new_trip_penalty=26.0,
            w_regret2=3.0,
            w_shaw=2.4,
        ),
        replace(
            base,
            name="Evo-RiskFrontier",
            destroy_scale_mode="sqrt_n",
            destroy_coeff=1.75,
            k_nn=18,
            vnd_mode="touched_plus_bottleneck",
            vnd_max_inter_moves=16,
            crossover_period=5,
            bottleneck_ruin_prob=0.50,
            prewash_high_bias=24.0,
            w_worst_risk=2.4,
            w_biosecure_wash=2.6,
        ),
        replace(
            base,
            name="Evo-CostCrush",
            destroy_scale_mode="sqrt_n",
            destroy_coeff=2.05,
            k_nn=24,
            vnd_mode="touched_plus_bottleneck",
            vnd_max_inter_moves=26,
            crossover_period=4,
            bottleneck_ruin_prob=0.22,
            outsourced_crush_freq=2,
            new_trip_penalty=32.0,
            w_worst_cost=2.4,
            w_trip_ruin=2.2,
            w_regret2=2.8,
        ),
        replace(
            base,
            name="Evo-ZoneDense",
            destroy_scale_mode="linear_capped",
            k_nn=26,
            vnd_mode="touched_plus_bottleneck",
            vnd_max_inter_moves=20,
            crossover_period=6,
            zone_cross_penalty=24.0,
            w_zone_consolidate=2.5,
            w_shaw=2.6,
        ),
        replace(
            base,
            name="Evo-FixedGrid-Balanced",
            use_adaptive_hv_eps=False,
            use_crossover=True,
            use_bottleneck_ruin=True,
            destroy_scale_mode="sqrt_n",
            destroy_coeff=1.45,
            k_nn=20,
            vnd_mode="touched_plus_bottleneck",
            vnd_max_inter_moves=20,
            crossover_period=5,
            bottleneck_ruin_prob=0.20,
            sa_temp_scale=0.045,
            cooling_rate=0.93,
        ),
    ]


def _mutate(parent: HgsLnsGenome, rng: random.Random, name: str) -> HgsLnsGenome:
    def _f(val: float, lo: float, hi: float, s: float = 0.25) -> float:
        return max(lo, min(hi, float(val) * (1.0 + rng.uniform(-s, s))))

    dmode = parent.destroy_scale_mode
    if rng.random() < 0.20:
        dmode = "linear_capped" if dmode == "sqrt_n" else "sqrt_n"
    vmode = parent.vnd_mode
    if rng.random() < 0.25:
        vmode = "periodic_full" if vmode == "touched_plus_bottleneck" else "touched_plus_bottleneck"
    ahv = parent.use_adaptive_hv_eps if rng.random() > 0.20 else (not parent.use_adaptive_hv_eps)

    return replace(
        parent,
        name=name,
        use_adaptive_hv_eps=ahv,
        destroy_scale_mode=dmode,
        destroy_coeff=_f(parent.destroy_coeff, 1.0, 2.5),
        k_nn=max(14, min(28, parent.k_nn + rng.randint(-4, 4))),
        vnd_mode=vmode,
        vnd_max_inter_moves=max(8, min(30, parent.vnd_max_inter_moves + rng.randint(-6, 6))),
        crossover_period=max(3, min(10, parent.crossover_period + rng.randint(-2, 2))),
        bottleneck_ruin_prob=max(0.15, min(0.55, parent.bottleneck_ruin_prob + rng.uniform(-0.10, 0.10))),
        outsourced_crush_freq=max(2, min(8, parent.outsourced_crush_freq + rng.randint(-2, 2))),
        new_trip_penalty=_f(parent.new_trip_penalty, 10.0, 42.0),
        zone_cross_penalty=_f(parent.zone_cross_penalty, 4.0, 30.0),
        prewash_high_bias=_f(parent.prewash_high_bias, 4.0, 30.0),
        sa_temp_scale=_f(parent.sa_temp_scale, 0.015, 0.08),
        cooling_rate=max(0.88, min(0.97, parent.cooling_rate + rng.uniform(-0.02, 0.02))),
        w_shaw=_f(parent.w_shaw, 0.3, 4.0),
        w_worst_cost=_f(parent.w_worst_cost, 0.3, 4.0),
        w_worst_risk=_f(parent.w_worst_risk, 0.3, 4.0),
        w_trip_ruin=_f(parent.w_trip_ruin, 0.3, 4.0),
        w_random=_f(parent.w_random, 0.2, 2.5),
        w_regret2=_f(parent.w_regret2, 0.5, 4.5),
        w_greedy_cost=_f(parent.w_greedy_cost, 0.3, 3.5),
        w_biosecure_wash=_f(parent.w_biosecure_wash, 0.3, 4.0),
        w_zone_consolidate=_f(parent.w_zone_consolidate, 0.3, 3.5),
    )


def _crossover(p1: HgsLnsGenome, p2: HgsLnsGenome, rng: random.Random, name: str) -> HgsLnsGenome:
    d1, d2 = p1.to_dict(), p2.to_dict()
    child: dict[str, Any] = {"name": name}
    for k, v1 in d1.items():
        if k == "name":
            continue
        if isinstance(v1, bool) or isinstance(v1, str):
            child[k] = v1 if rng.random() < 0.5 else d2[k]
        elif isinstance(v1, int):
            child[k] = int(round(0.5 * (v1 + d2[k]))) if rng.random() < 0.5 else (v1 if rng.random() < 0.5 else d2[k])
        else:
            w = rng.choice([0.0, 0.5, 1.0])
            child[k] = float(v1) * w + float(d2[k]) * (1.0 - w)
    return HgsLnsGenome.from_dict(child)


def _eval_split(
    genome: HgsLnsGenome,
    entries: list[dict[str, Any]],
    fast_engines: dict[str, FastVrp9cEngine],
    preps: dict[str, Any],
    wits: dict[str, Any],
    refs: dict[str, tuple[float, float]],
    budget_map: dict[str, float],
    seeds: tuple[int, ...],
    verify: bool = False,
) -> dict[str, Any]:
    hvs, bcs, mos, pts_l, outs, times = [], [], [], [], [], []
    for idx, e in enumerate(entries):
        iid = e["instance_id"]
        p = preps[iid]
        fast = fast_engines[iid]
        b = budget_map[e["cohort"]]
        for s_off in seeds:
            res = solve_hgs_lns_9c(p, fast, wits[iid], b, seed=s_off + idx, genome=genome)
            front = res["front_records"]
            if verify:
                ok, errs, _, _ = verify_front_with_validator(p, front, alpha=0.80)
                if not ok:
                    raise RuntimeError(f"Evolution validator fail {genome.name} on {iid}: {errs[:2]}")
            pts = [(r["cost"], r["omega_defuzz"]) for r in front]
            best_r = min(front, key=lambda r: (r["cost"], r["omega_defuzz"]))
            hvs.append(norm_hv(pts, refs[iid]))
            bcs.append(float(best_r["cost"]))
            mos.append(min(float(r["omega_defuzz"]) for r in front))
            pts_l.append(len(front))
            outs.append(count_outsourced_trips(p, best_r["solution"]))
            times.append(float(res["runtime_s"]))
    return {
        "name": genome.name,
        "hv": statistics.mean(hvs),
        "best_cost": statistics.mean(bcs),
        "min_om": statistics.mean(mos),
        "n_pts": statistics.mean(pts_l),
        "out_trips": statistics.mean(outs),
        "time_s": statistics.mean(times),
    }


def main() -> None:
    t0 = time.perf_counter()
    tr_entries, tr_preps, tr_wits, tr_refs = load_largescale_split("train")
    va_entries, va_preps, va_wits, va_refs = load_largescale_split("val")

    tr_fast = {e["instance_id"]: FastVrp9cEngine(tr_preps[e["instance_id"]], alpha=0.80) for e in tr_entries}
    va_fast = {e["instance_id"]: FastVrp9cEngine(va_preps[e["instance_id"]], alpha=0.80) for e in va_entries}

    rng = random.Random(20261209)
    base = HgsLnsGenome(name="HGS-Base")
    pop = _seed_population(base)

    eval_cache: dict[str, dict[str, Any]] = {}
    history: list[dict[str, Any]] = []

    print("=== TRACK 3A: EVOLUTION ON 10 TRAIN INSTANCES (4 GENERATIONS) ===")
    for gen in range(4):
        scored: list[tuple[tuple[float, float], HgsLnsGenome, dict[str, Any]]] = []
        for cand in pop:
            key = json.dumps(cand.to_dict(), sort_keys=True)
            if key not in eval_cache:
                ev = _eval_split(
                    cand, tr_entries, tr_fast, tr_preps, tr_wits, tr_refs, TRAIN_BUDGET_BY_COHORT, (77,), verify=False
                )
                eval_cache[key] = ev
            else:
                ev = eval_cache[key]
            print(
                f"  [Gen {gen}] {cand.name:20s} | TrainHV={ev['hv']:.5f} BestC={ev['best_cost']:8.1f} "
                f"MinOm={ev['min_om']:5.2f} ({cand.destroy_scale_mode}, {cand.vnd_mode}, k={cand.k_nn})"
            )
            scored.append(((ev["hv"], -ev["best_cost"]), cand, ev))
        scored.sort(key=lambda x: x[0], reverse=True)
        history.append({"gen": gen, "top": scored[0][2]})
        if gen == 3:
            break
        elites = [scored[0][1], scored[1][1]]
        next_pop = list(elites)
        next_pop.append(_crossover(elites[0], elites[1], rng, f"Evo-G{gen+1}-Cross"))
        next_pop.append(_mutate(elites[0], rng, f"Evo-G{gen+1}-MutA"))
        next_pop.append(_mutate(elites[1], rng, f"Evo-G{gen+1}-MutB"))
        next_pop.append(_mutate(scored[2][1], rng, f"Evo-G{gen+1}-MutC"))
        pop = next_pop

    # Deduplicate top train finalists + Baseline HGS for 2-seed validation selection
    ranked_pool = [g for _, g, _ in sorted(scored, key=lambda x: x[0], reverse=True)]
    finalists: list[HgsLnsGenome] = [base]
    seen_s = {json.dumps(base.to_dict(), sort_keys=True)}
    for g in ranked_pool:
        s = json.dumps({k: v for k, v in g.to_dict().items() if k != "name"}, sort_keys=True)
        if s not in seen_s and len(finalists) < 4:
            seen_s.add(s)
            finalists.append(g)

    print("\n=== TRACK 3A: FINALIST SELECTION ON 10 VAL INSTANCES (2 SEEDS, 100% VALIDATOR) ===")
    val_rows: list[tuple[dict[str, Any], HgsLnsGenome]] = []
    for g in finalists:
        ev_v = _eval_split(
            g, va_entries, va_fast, va_preps, va_wits, va_refs, TIME_BUDGET_BY_COHORT, (100, 200), verify=True
        )
        print(
            f"  [VAL] {g.name:20s} | ValHV={ev_v['hv']:.5f} BestC={ev_v['best_cost']:8.1f} "
            f"MinOm={ev_v['min_om']:5.2f} Pts={ev_v['n_pts']:.1f} t={ev_v['time_s']:.2f}s"
        )
        val_rows.append((ev_v, g))

    val_rows.sort(key=lambda x: (x[0]["hv"], -x[0]["best_cost"]), reverse=True)
    champ_ev, champ_genome = val_rows[0]
    champ_frozen = replace(champ_genome, name="Evo-HGS-LNS-9C")
    wall_s = time.perf_counter() - t0

    out_json = {
        "champion_name": "Evo-HGS-LNS-9C",
        "selected_from_candidate": champ_genome.name,
        "evolution_wall_time_s": wall_s,
        "train_split_count": len(tr_entries),
        "val_split_count": len(va_entries),
        "val_seeds": [100, 200],
        "genome": champ_frozen.to_dict(),
        "val_leaderboard": [r for r, _ in val_rows],
    }
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    (RESULTS_DIR / "evolved_largescale_hgs_best.json").write_text(
        json.dumps(out_json, indent=2) + "\n", encoding="utf-8"
    )

    log_path = RESULTS_DIR / "RESEARCH_LOOP_LOG.md"
    existing = log_path.read_text(encoding="utf-8") if log_path.exists() else ""
    md = [
        "",
        "## Track 3A — Structural Evolution `Evo-HGS-LNS-9C` (`10 train / 10 val`, 2-seed Val Selection)",
        "",
        f"- **Selected Champion:** `{champ_genome.name}` $\\to$ frozen as `Evo-HGS-LNS-9C` (wall time `{wall_s:.1f} s`)",
        f"- **Genome Highlights:** `destroy_scale_mode={champ_frozen.destroy_scale_mode}`, `destroy_coeff={champ_frozen.destroy_coeff:.3f}`, `k_nn={champ_frozen.k_nn}`, `vnd_mode={champ_frozen.vnd_mode}`, `vnd_max_inter_moves={champ_frozen.vnd_max_inter_moves}`, `crossover_period={champ_frozen.crossover_period}`, `bottleneck_ruin_prob={champ_frozen.bottleneck_ruin_prob:.3f}`",
        "",
        "| Candidate | Val Mean Norm HV (2 seeds) | Best Cost | Min Omega_late | Pareto Pts | Outsourced Trips | Time (s) |",
        "|:---|---:|---:|---:|---:|---:|---:|",
    ]
    for r, _ in val_rows:
        md.append(
            f"| `{r['name']}` | {r['hv']:.5f} | {r['best_cost']:.1f} | {r['min_om']:.2f} | "
            f"{r['n_pts']:.2f} | {r['out_trips']:.1f} | {r['time_s']:.3f} |"
        )
    md.append("")
    log_path.write_text(existing.rstrip() + "\n" + "\n".join(md) + "\n", encoding="utf-8")
    print(f"\nFrozen Evo-HGS-LNS-9C from {champ_genome.name} (Val HV={champ_ev['hv']:.5f}) in {wall_s:.1f}s")


if __name__ == "__main__":
    main()
