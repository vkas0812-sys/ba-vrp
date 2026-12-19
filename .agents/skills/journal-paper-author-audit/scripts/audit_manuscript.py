#!/usr/bin/env python3
"""Editorial, 'Tầm Riêng', & Peer-Review Readiness Auditor for Q1/Q2 Manuscripts.

Combines deterministic verification from `verify_manuscript.py` with weighted
editorial scoring across 6 journal-specific pillars (100 points total), explicit
Desk-Reject blockers, and a prioritized revision roadmap.
"""

from __future__ import annotations

import argparse
import json
import pathlib
import re
import sys
from typing import Any

from verify_manuscript import load_vault_profile, strip_comments, verify_manuscript


def score_identity_signals(clean_tex: str, profile: dict[str, Any]) -> tuple[float, list[dict[str, Any]]]:
    signals = profile["identity_tam_rieng"].get("required_signals", [])
    if not signals:
        return 20.0, []
    lower_tex = clean_tex.lower()
    details: list[dict[str, Any]] = []
    earned = 0.0
    per_signal = 20.0 / len(signals)
    for sig in signals:
        matched = [p for p in sig["patterns"] if p.lower() in lower_tex]
        ratio = min(1.0, len(matched) / max(1, sig["min_hits"]))
        earned += per_signal * ratio
        details.append(
            {
                "id": sig["id"],
                "label": sig["label"],
                "matched": matched,
                "hits": len(matched),
                "target_hits": sig["min_hits"],
                "passed": ratio >= 1.0,
            }
        )
    return round(earned, 1), details


def audit_manuscript(
    tex_path: pathlib.Path,
    profile: dict[str, Any],
    bib_path: pathlib.Path | None = None,
    mode: str = "submission",
) -> dict[str, Any]:
    ver = verify_manuscript(tex_path, profile, bib_path=bib_path, mode=mode)
    clean_tex = strip_comments(tex_path.read_text(encoding="utf-8"))
    lower_tex = clean_tex.lower()
    snap = ver["metrics_snapshot"]
    rules = profile["format_rules"]
    gates_by_id = {g["id"]: g for g in ver["gates"]}

    desk_reject_blockers: list[str] = []
    major_gaps: list[str] = []
    minor_polish: list[str] = []

    # Pillar 1: Desk-Reject Shield & Submission Hygiene (20 pts)
    p1 = 20.0
    if gates_by_id.get("VER-DBL-BLIND", {}).get("status") == "FAIL":
        p1 -= 8.0
        desk_reject_blockers.append(
            f"Double-blind breach in `--mode {mode}`: move {snap['author_identity_hits']} to a separate Title Page."
        )
    if gates_by_id.get("VER-ABS-NOCITE", {}).get("status") == "FAIL":
        p1 -= 4.0
        desk_reject_blockers.append("Citations found inside Abstract (strictly forbidden by publisher GFA).")
    if gates_by_id.get("VER-ABS-WORDS", {}).get("status") == "FAIL":
        p1 -= 3.0
        minor_polish.append(f"Adjust Abstract word count ({snap['abstract_words']}) into {rules['abstract_words']}.")
    if gates_by_id.get("VER-HL-RULES", {}).get("status") == "FAIL":
        p1 -= 4.0
        desk_reject_blockers.append("Highlights violate count or <=85-char constraint.")
    ga_status = gates_by_id.get("VER-GRAPH-ABS", {}).get("status")
    if ga_status in ("FAIL", "WARN"):
        p1 -= 3.0 if ga_status == "FAIL" else 2.0
        msg = "CAIE requires an uploaded visual Graphical Abstract figure file (current draft has prose summary only)."
        if ga_status == "FAIL":
            desk_reject_blockers.append(msg)
        else:
            minor_polish.append(msg)
    if gates_by_id.get("VER-CITE-STYLE", {}).get("status") == "FAIL":
        p1 -= 4.0
        desk_reject_blockers.append("Citation macros or BibTeX style do not match target journal rules.")
    if gates_by_id.get("VER-KW-OVERLAP", {}).get("status") == "WARN":
        p1 -= 1.0
        minor_polish.append(gates_by_id["VER-KW-OVERLAP"]["observed"])
    p1 = max(0.0, round(p1, 1))

    # Pillar 2: Journal Identity & "Tầm Riêng" Alignment (20 pts)
    p2, identity_details = score_identity_signals(clean_tex, profile)
    for d in identity_details:
        if not d["passed"]:
            minor_polish.append(f"Strengthen '{d['label']}' signal ({d['hits']}/{d['target_hits']} markers).")

    # Pillar 3: Manuscript Depth & Length Readiness (15 pts)
    bmin, bmax = rules["body_words_target"]
    bw = snap["body_words_approx"]
    depth_ratio = min(1.0, bw / max(1, bmin))
    sections = [s.lower() for s in re.findall(r"\\section\*?\{([^}]+)\}", clean_tex)]
    has_lit = any("literature" in s or "related" in s for s in sections)
    has_insights = any(k in s for s in sections for k in ["insight", "implication", "deploy", "discussion", "managerial"])
    has_limits = "limitation" in lower_tex
    struct_score = (3.0 if has_lit else 0.0) + (3.0 if has_insights else 0.0) + (2.0 if has_limits else 0.0)
    p3 = round(7.0 * depth_ratio + struct_score, 1)
    if bw < int(0.8 * bmin):
        major_gaps.append(
            f"Body length (~{bw} prose words) is condensed vs. full {profile['journal_id'].upper()} target [{bmin}-{bmax}] words; expand worked example, algorithm exposition, deeper experimental discussion, and ablation commentary before submission."
        )

    # Pillar 4: Mathematical & Algorithmic Rigor (15 pts)
    has_nomen = "nomenclature" in lower_tex
    n_algs = len(re.findall(r"\\begin\{(?:algbox|algorithm)", clean_tex))
    has_proofs = any(k in lower_tex for k in ["theorem", "proposition", "lean", "proof"])
    p4 = round(
        (3.5 if has_nomen else 0.0)
        + min(4.5, snap["num_eq_labels"] * 0.6)
        + min(4.0, n_algs * 2.0)
        + (3.0 if has_proofs else 0.0),
        1,
    )

    # Pillar 5: Empirical, Statistical & Reproducibility Rigor (15 pts)
    has_stats = any(k in lower_tex for k in ["wilcoxon", "friedman", "holm", "p =", "p="])
    has_ablation = "ablation" in lower_tex or "sensitivity" in lower_tex
    has_val = "validator" in lower_tex or "independently verified" in lower_tex
    p5 = round(
        min(5.0, snap["num_tables"] * 0.8)
        + min(4.0, snap["num_figures"] * 0.5)
        + (2.5 if has_stats else 0.0)
        + (2.0 if has_ablation else 0.0)
        + (1.5 if has_val else 0.0),
        1,
    )
    if profile["journal_id"] == "eswa" and "monte carlo" not in lower_tex:
        major_gaps.append("ESWA requires explicit out-of-sample/Monte Carlo ablation of the intelligent DSS module.")

    # Pillar 6: Literature & Citation Quality (15 pts)
    min_refs = rules["min_refs"]
    urefs = snap["unique_cited_refs"]
    ref_ratio = min(1.0, urefs / max(1, min_refs))
    rec_ok = snap["recent_5yr_ratio"] >= rules["min_recent_5yr_ratio"]
    has_gap_tbl = snap["num_tables"] >= 1 and ("literature" in lower_tex or "positioning" in lower_tex)
    p6 = round(7.0 * ref_ratio + (5.0 if rec_ok else 2.0) + (3.0 if has_gap_tbl else 0.0), 1)
    if urefs < min_refs:
        major_gaps.append(
            f"Cited bibliography has {urefs} unique references vs. {profile['journal_id'].upper()} target >= {min_refs}; add {min_refs - urefs}+ contemporary (2023-2026) domain citations."
        )

    total_score = round(p1 + p2 + p3 + p4 + p5 + p6, 1)

    if desk_reject_blockers:
        verdict = "DESK_REJECT_RISK"
    elif major_gaps or total_score < 82.0:
        verdict = "MAJOR_REVISION"
    elif minor_polish or total_score < 92.0:
        verdict = "MINOR_REVISION"
    else:
        verdict = "SUBMISSION_READY"

    return {
        "tex_file": str(tex_path),
        "journal_id": profile["journal_id"],
        "journal_name": profile["journal_name"],
        "mode": mode,
        "verdict": verdict,
        "total_score": total_score,
        "pillars": {
            "P1_DeskReject_Hygiene_20": p1,
            "P2_Journal_Identity_20": p2,
            "P3_Depth_Structure_15": p3,
            "P4_Math_Algorithm_15": p4,
            "P5_Empirical_Stats_15": p5,
            "P6_Literature_Refs_15": p6,
        },
        "identity_signals": identity_details,
        "desk_reject_blockers": desk_reject_blockers,
        "major_revision_gaps": major_gaps,
        "minor_polish": minor_polish,
        "verification": ver,
    }


def format_markdown_report(audits: list[dict[str, Any]]) -> str:
    lines = [
        "# Journal Manuscript Audit Report (`journal-paper-author-audit`)",
        "",
        "| Manuscript | Journal | Mode | Total Score | Forecast | Body Words | Cited Refs | 5-Yr Recency | Desk-Reject Blockers |",
        "| :--- | :---: | :---: | :---: | :---: | ---: | ---: | :---: | :---: |",
    ]
    for a in audits:
        s = a["verification"]["metrics_snapshot"]
        lines.append(
            f"| `{pathlib.Path(a['tex_file']).name}` | {a['journal_id'].upper()} | `{a['mode']}` | "
            f"**{a['total_score']}/100** | **{a['verdict']}** | ~{s['body_words_approx']} | "
            f"{s['unique_cited_refs']} | {100*s['recent_5yr_ratio']:.1f}% | {len(a['desk_reject_blockers'])} |"
        )
    lines.append("")
    for a in audits:
        p = a["pillars"]
        lines.extend(
            [
                f"## {pathlib.Path(a['tex_file']).name} — {a['journal_name']} (`{a['mode']}`)",
                "",
                f"- **Editorial Forecast:** **{a['verdict']}** (**{a['total_score']}/100**)",
                f"- **Pillar Breakdown:** Desk-Reject Hygiene `{p['P1_DeskReject_Hygiene_20']}/20` | "
                f"Journal Identity `{p['P2_Journal_Identity_20']}/20` | "
                f"Depth & Structure `{p['P3_Depth_Structure_15']}/15` | "
                f"Math & Alg `{p['P4_Math_Algorithm_15']}/15` | "
                f"Empirical & Stats `{p['P5_Empirical_Stats_15']}/15` | "
                f"Literature `{p['P6_Literature_Refs_15']}/15`",
            ]
        )
        if a["desk_reject_blockers"]:
            lines.append("- **Desk-Reject Blockers:**")
            for b in a["desk_reject_blockers"]:
                lines.append(f"  - `[BLOCKER]` {b}")
        if a["major_revision_gaps"]:
            lines.append("- **Major Revision Gaps (Target Q1/Q2 Full-Paper Standard):**")
            for g in a["major_revision_gaps"]:
                lines.append(f"  - `[MAJOR]` {g}")
        if a["minor_polish"]:
            lines.append("- **Minor / Formatting Polish:**")
            for m in a["minor_polish"]:
                lines.append(f"  - `[MINOR]` {m}")
        lines.append("")
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description="Audit a LaTeX manuscript for journal fit and readiness.")
    parser.add_argument("--tex", required=True, help="Path to target .tex manuscript.")
    parser.add_argument("--journal", required=True, help="Journal alias (caie, eswa, jipe) or path to JSON profile.")
    parser.add_argument("--bib", default=None, help="Optional path to .bib file.")
    parser.add_argument("--mode", choices=["submission", "camera_ready"], default="submission", help="Audit mode.")
    parser.add_argument("--md", default=None, help="Optional Markdown report path.")
    parser.add_argument("--json", default=None, help="Optional JSON output path.")
    args = parser.parse_args()

    tex_path = pathlib.Path(args.tex).resolve()
    bib_path = pathlib.Path(args.bib).resolve() if args.bib else None
    profile = load_vault_profile(args.journal)
    res = audit_manuscript(tex_path, profile, bib_path=bib_path, mode=args.mode)

    print(f"=== AUDIT [{res['journal_id'].upper()} | mode={args.mode}] {tex_path.name}: {res['total_score']}/100 ({res['verdict']}) ===")
    print("  Pillars:", res["pillars"])
    if res["desk_reject_blockers"]:
        print("  Desk-Reject Blockers:", res["desk_reject_blockers"])
    if res["major_revision_gaps"]:
        print("  Major Revision Gaps:", res["major_revision_gaps"])

    if args.md:
        pathlib.Path(args.md).write_text(format_markdown_report([res]), encoding="utf-8")
    if args.json:
        pathlib.Path(args.json).write_text(json.dumps(res, indent=2), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
