#!/usr/bin/env python3
"""Independent reproducibility verifier for the Chapter 4 worked example (§4.7) & Appendix C."""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from build_utils import ensure_native_binaries  # noqa: E402
from independent_validator import validate_bavrp_solution  # noqa: E402

INSTANCE_PATH = HERE / "data" / "ch4_cg_instance.json"
PROFILE_BIN = HERE / "bavrp_profile_bin"
CH4_MD = REPO / "doc" / "thesis" / "chapters" / "04_solution_development" / "chapter_04_solution_development.md"
APP_MD = REPO / "doc" / "thesis" / "appendices" / "appendix.md"

EXPECTED_PATHS = [
    [0, 12, 22, 6, 4, 8, 2, 10, 5, 1, 13, 0],
    [0, 3, 7, 13, 0],
    [0, 9, 11, 18, 0],
]


def run_worked_example(*, full_frontier: bool = False) -> dict:
    ensure_native_binaries()
    data = json.loads(INSTANCE_PATH.read_text(encoding="utf-8"))
    sc = data["scenarios"]["notebook_baseline"]
    active_ws = [13, 18, 20, 22]
    eps_max = 120.0 if full_frontier else 25.0

    lines = [
        f"1 800 40 10 2 0 1 {eps_max:.1f}",
        f"{len(active_ws)} " + " ".join(map(str, active_ws)),
        " ".join(map(str, data["QF"])),
    ]
    for row in data["CST"]:
        lines.append(" ".join(map(str, row)))
    for row in data["TT"]:
        lines.append(" ".join(map(str, row)))
    for row in data["DEC"]:
        lines.append(" ".join(f"{float(v):.10f}" for v in row))
    lines.append(" ".join(f"{float(v):.6f}" for v in sc["S"]))
    lines.append(" ".join(f"{float(v):.6f}" for v in sc["GS"]))
    lines.append(" ".join(map(str, sc["HIGH"])))
    lines.append(f"{float(sc['sc']):.6f} {float(sc['dH']):.6f}")

    proc = subprocess.run(
        [str(PROFILE_BIN)],
        input="\n".join(lines) + "\n",
        text=True,
        capture_output=True,
        check=True,
    )

    stats: list[str] = []
    pareto: list[tuple[int, float, int, list[int]]] = []
    routes: dict[int, tuple[int, float, list[int]]] = {}
    for ln in proc.stdout.splitlines():
        pts = ln.split()
        if not pts:
            continue
        if pts[0] == "STATS":
            stats = pts[1:]
        elif pts[0] == "PARETO":
            pareto.append((int(pts[1]), float(pts[2]), int(pts[3]), [int(x) for x in pts[4:]]))
        elif pts[0] == "ROUTE":
            rid = int(pts[1])
            routes[rid] = (int(pts[4]), float(pts[5]), [int(x) for x in pts[7:]])

    feasible_25 = sorted((p for p in pareto if p[1] <= 25.0 + 1e-9), key=lambda x: (x[0], x[1]))
    assert feasible_25, "No Pareto dispatch plan found at eps <= 25.0"
    cost, omega, n_routes, rids = feasible_25[0]
    rpaths = [routes[rid][2] for rid in rids]

    assert cost == 612, f"Expected cost 612, got {cost}"
    assert abs(omega - 24.929893) < 1e-5, f"Expected omega ~24.929893, got {omega}"
    assert n_routes == 3, f"Expected 3 routes, got {n_routes}"
    assert rpaths == EXPECTED_PATHS, f"Unexpected route paths: {rpaths}"

    rep = validate_bavrp_solution(
        rpaths,
        set(active_ws),
        25.0,
        mode="memory",
        S_vec=sc["S"],
        GS_vec=sc["GS"],
        sc=sc["sc"],
        dH=sc["dH"],
        max_washes_per_route=2,
    )
    assert rep.feasible and not rep.violations, f"Validator failed: {rep}"
    assert int(rep.routing_cost) == 612 and abs(rep.omega - omega) < 1e-5

    if full_frontier:
        assert int(stats[2]) == 230093, f"Expected 230093 skyline routes, got {stats[2]}"
        assert int(stats[5]) == 90 and len(pareto) == 90, f"Expected 90 Pareto pts, got {stats[5]}"
        assert rids == [153189, 3026, 64886], f"Expected full-frontier route IDs [153189, 3026, 64886], got {rids}"

    ch4_text = CH4_MD.read_text(encoding="utf-8")
    app_text = APP_MD.read_text(encoding="utf-8")
    for label, txt in (("chapter_04_solution_development.md", ch4_text), ("appendix.md", app_text)):
        for token in ("612", "24.929893", "153189", "3026", "64886"):
            assert token in txt, f"Missing worked-example token {token!r} in {label}"
        assert ("230,093" in txt or "230093" in txt), f"Missing skyline count 230,093/230093 in {label}"
    for token in ("310", "140", "162", "24.93"):
        assert token in ch4_text, f"Missing route metric {token!r} in chapter_04_solution_development.md"

    return {
        "full_frontier": full_frontier,
        "labels": int(stats[0]),
        "raw_routes": int(stats[1]),
        "sky_routes": int(stats[2]),
        "pareto_points": int(stats[5]),
        "eps25_cost": cost,
        "eps25_omega": round(omega, 6),
        "eps25_rids": rids,
        "validator_feasible": rep.feasible,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--full-frontier",
        action="store_true",
        help="Run full eps_max=120.0 sweep (~43s) instead of fast eps_max=25.0 check (~7.5s).",
    )
    args = parser.parse_args()
    summary = run_worked_example(full_frontier=args.full_frontier)
    print("PASS:", json.dumps(summary))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
