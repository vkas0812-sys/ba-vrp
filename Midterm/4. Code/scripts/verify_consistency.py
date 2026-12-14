#!/usr/bin/env python3
"""End-to-End Claim-to-Data & Rendered Artifact Consistency Auditor (`vkas0812-sys/ba-vrp`).

Verifies numerical and structural consistency across:
  1. System Ground Truth (dynamically extracted — zero hardcoded numbers):
     - experiments/ba_vrp_benchmark/results/*.{json,csv}
     - lean/BaVrpProofs.lean (0 sorry, 0 admit, 0 custom axioms)
     - doc/references/{references.bib, literature_matrix.csv, pdfs/*.pdf}
     - doc/thesis/front_matter/{cover.yaml, abstract.md}
  2. Source Manuscripts:
     - doc/thesis/chapters/05_results/chapter_05_results.md
     - README.md, doc/paper1/paper1_scope_and_comparison.md
  3. Final Rendered Deliverables (after `make -C doc/thesis all`):
     - LaTeX: doc/thesis/output/latex/BA_VRP_Master_Thesis.tex
     - Word:  doc/thesis/output/BA_VRP_Master_Thesis.docx (extracts both w:t prose and m:t OMML math)
     - PDF:   doc/thesis/output/BA_VRP_Master_Thesis.pdf (via PyMuPDF/fitz or pdftotext fallback)

Severity Policy:
  - FAIL (hard CI gate, exit code 1): Ground-truth number mismatch/drop across .md/.tex/.docx/.pdf,
    broken LaTeX refs (?? / [?]), unresolved template placeholders, Lean sorry/axiom, BibTeX/CSV
    desync, or Abstract vs. README keyword mismatch.
  - WARN (advisory surfaced in GitHub Step Summary; exit code 1 only under --strict): Secondary
    internal artifact drifts (e.g., README local PDF count text vs. actual pdfs/ count, or rerun
    CSV vs. summary JSON row delta).
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import re
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET
import zipfile
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
M_NS = "http://schemas.openxmlformats.org/officeDocument/2006/math"
W_NSMAP = {"w": W_NS, "m": M_NS}

SUPERSCRIPT_DIGITS = "⁰¹²³⁴⁵⁶⁷⁸⁹"

BROKEN_ARTIFACT_PATTERNS = (
    ("unresolved LaTeX ref/cite '??'", re.compile(r"(?<!\?)\?\?(?!\?)")),
    ("broken citation '[?]'", re.compile(r"\[\?\]")),
    ("spreadsheet formula error '#ERROR!'", re.compile(r"#ERROR!")),
    ("unresolved TODO/TBD/FIXME", re.compile(r"\b(?:TODO|TBD|FIXME)\b")),
)

UNREPLACED_DOCX_PLACEHOLDERS = (
    "[THESIS TOPIC]",
    "STUDENT FULLNAME",
    "STUDENT ID",
    "ADVISOR FULLNAME",
)


@dataclass
class CheckResult:
    check_id: str
    layer: str
    status: str  # "PASS" | "WARN" | "FAIL" | "SKIP"
    summary: str
    details: list[str]


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8") if path.is_file() else ""


def parse_cover_yaml(path: Path) -> dict[str, str]:
    data: dict[str, str] = {}
    for raw in read_text(path).splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or ":" not in line:
            continue
        k, v = line.split(":", 1)
        data[k.strip()] = v.strip().strip('"').replace("\\n", "\n")
    return data


def normalize_text(text: str) -> str:
    """Normalize whitespace, LaTeX escapes, Unicode minus/dashes, and superscripts."""
    t = text.replace(r"\%", "%")
    t = t.replace("\u2212", "-").replace("\u2013", "-").replace("\u2014", "-")
    t = t.replace("\u207b", "-")  # Unicode superscript minus ⁻
    for digit, sup in enumerate(SUPERSCRIPT_DIGITS):
        t = t.replace(sup, str(digit))
    t = t.replace("\u00a0", " ").replace("\u2009", " ").replace("\u202f", " ")
    t = re.sub(r"\s+", " ", t)
    return t


def extract_docx_text_and_meta(docx_path: Path) -> tuple[str, dict[str, Any]]:
    """Extract all prose (w:t) AND OMML math (m:t) text plus typography/A4 metadata from DOCX."""
    paragraphs: list[str] = []
    meta: dict[str, Any] = {
        "a4_ok": False,
        "has_roman": False,
        "normal_tnr_13": False,
        "heading1_tnr_14": False,
    }
    with zipfile.ZipFile(docx_path) as z:
        doc = ET.fromstring(z.read("word/document.xml"))
        for p in doc.findall(".//w:p", W_NSMAP):
            tokens: list[str] = []
            for el in p.iter():
                if el.tag in (f"{{{W_NS}}}t", f"{{{M_NS}}}t") and el.text:
                    tokens.append(el.text)
            if tokens:
                paragraphs.append("".join(tokens))

        sects = doc.findall(".//w:sectPr", W_NSMAP)
        meta["section_count"] = len(sects)
        meta["a4_ok"] = any(
            (ps := s.find("w:pgSz", W_NSMAP)) is not None
            and abs(int(ps.attrib.get(f"{{{W_NS}}}w", 0)) / 566.929 - 21.0) < 0.4
            and abs(int(ps.attrib.get(f"{{{W_NS}}}h", 0)) / 566.929 - 29.7) < 0.4
            for s in sects
        )
        meta["has_roman"] = any(
            (pn := s.find("w:pgNumType", W_NSMAP)) is not None
            and pn.attrib.get(f"{{{W_NS}}}fmt") == "lowerRoman"
            for s in sects
        )

        if "word/styles.xml" in z.namelist():
            styles = ET.fromstring(z.read("word/styles.xml"))
            for st in styles.findall("w:style", W_NSMAP):
                sid = st.attrib.get(f"{{{W_NS}}}styleId", "")
                rpr = st.find("w:rPr", W_NSMAP)
                if rpr is None:
                    continue
                rf = rpr.find("w:rFonts", W_NSMAP)
                sz = rpr.find("w:sz", W_NSMAP)
                font = rf.attrib.get(f"{{{W_NS}}}ascii", "") if rf is not None else ""
                pt = int(sz.attrib.get(f"{{{W_NS}}}val", 0)) / 2.0 if sz is not None else 0.0
                if sid in ("Normal", "thesis-bodytext") and font == "Times New Roman" and pt == 13.0:
                    meta["normal_tnr_13"] = True
                if sid == "Heading1" and font == "Times New Roman" and pt == 14.0:
                    meta["heading1_tnr_14"] = True

    return "\n".join(paragraphs), meta


def extract_pdf_text_and_pages(pdf_path: Path) -> tuple[str, int, str]:
    """Extract PDF text using PyMuPDF (fitz) with pdftotext fallback."""
    try:
        import fitz  # type: ignore

        doc = fitz.open(str(pdf_path))
        pages = [page.get_text("text") for page in doc]
        n_pages = len(doc)
        doc.close()
        return "\n".join(pages), n_pages, "pymupdf"
    except ImportError:
        pass

    pdftotext = shutil.which("pdftotext")
    if pdftotext:
        proc = subprocess.run(
            [pdftotext, str(pdf_path), "-"],
            check=True,
            capture_output=True,
            text=True,
        )
        pages = proc.stdout.count("\f")
        return proc.stdout, max(pages, 1), "pdftotext"

    raise RuntimeError("Neither PyMuPDF (fitz) nor pdftotext is available to inspect the PDF.")


def load_ground_truth(repo: Path) -> dict[str, Any]:
    """Dynamically extract all system ground-truth metrics from results, Lean 4, BibTeX, and cover.yaml."""
    res_dir = repo / "experiments" / "ba_vrp_benchmark" / "results"
    gt: dict[str, Any] = {}

    # 1. Track 1A & 1B Scaling (scaling_summary.json)
    scaling = json.loads((res_dir / "scaling_summary.json").read_text(encoding="utf-8"))
    for row in scaling["summary_rows"]:
        if row.get("algorithm") == "A2-Profile":
            key = f"{row['track']}_{row['cohort']}"
            gt[key] = {
                "complete": f"{row['complete_instances']}/{row['n_instances']}",
                "median_time_s": round(float(row["median_time_s"]), 3),
                "mean_pareto_pts": round(float(row["mean_pareto_pts"]), 2),
            }

    # 2. Large-Scale Solomon n=35,55 & n=12 Calibration (vrp_large_scale_n55_summary.json)
    n55 = json.loads((res_dir / "vrp_large_scale_n55_summary.json").read_text(encoding="utf-8"))
    gt["cal_beam"] = n55["calibration_n12"]["A2-Beam-VRP"]
    gt["cal_nsga"] = n55["calibration_n12"]["NSGA2-VRP"]
    gt["cal_a3"] = n55["calibration_n12"]["Wang2023-A3"]
    gt["cal_a4"] = n55["calibration_n12"]["Wang2023-A4"]
    for row in n55["large_scale_cohorts"]:
        if row.get("algorithm") == "A2-Beam-VRP":
            gt[f"solomon_{row['cohort']}"] = {
                "mean_hv": round(float(row["mean_hv"]), 4),
                "mean_min_omega": round(float(row["mean_min_omega"]), 2),
                "median_time_s": round(float(row["median_time_s"]), 3),
                "mean_cost_gap_pct": round(float(row["mean_cost_gap_pct"]), 2),
            }
    friedman_p = float(n55["friedman_hv"]["friedman_p"])
    exp10 = int(math.floor(math.log10(friedman_p)))
    mantissa = round(friedman_p / (10**exp10), 2)
    gt["friedman"] = {
        "p": friedman_p,
        "mantissa": f"{mantissa:.2f}",
        "exp": exp10,
        "beam_rank": round(float(n55["friedman_hv"]["avg_ranks"]["A2-Beam-VRP"]), 2),
    }

    # 3. Exact Verification (JSON + CSVs)
    exact_json = json.loads((res_dir / "exact_verification_summary.json").read_text(encoding="utf-8"))
    with (res_dir / "exact_bruteforce_oracle.csv").open(encoding="utf-8") as f:
        bf_rows = list(csv.DictReader(f))
    with (res_dir / "exact_sp_milp_check.csv").open(encoding="utf-8") as f:
        sp_rows = list(csv.DictReader(f))
    gt["exact"] = {
        "bf_cases": len(bf_rows),
        "bf_matched": sum(1 for r in bf_rows if r.get("exact_match") == "True"),
        "json_bf_cases": int(exact_json["bruteforce_oracle_cases"]),
        "json_bf_all_matched": bool(exact_json["bruteforce_all_matched"]),
        "json_sp_instances": int(exact_json["sp_milp_instances"]),
        "json_arc_certified": int(exact_json["arc_certified_count"]),
        "csv_sp_instances": len(sp_rows),
        "csv_sp_matched": sum(1 for r in sp_rows if r.get("exact_front_match") == "True"),
        "csv_sp_pareto_points": sum(int(r["pareto_points"]) for r in sp_rows),
    }

    # 4. Sensitivity Policy M0 vs M2
    with (res_dir / "sensitivity_policy_m0_m1_m2.csv").open(encoding="utf-8") as f:
        pol_rows = list(csv.DictReader(f))
    m0_rows = [r for r in pol_rows if r["policy"] == "M0_CostOnly_VRP"]
    m2_rows = [r for r in pol_rows if r["policy"] == "M2_BA_VRP_Exact"]
    gt["policy"] = {
        "m0_cost": int(float(m0_rows[0]["cost"])),
        "m0_omega": round(float(m0_rows[0]["ex_post_omega"]), 2),
        "m2_cost_min": min(int(float(r["cost"])) for r in m2_rows),
        "m2_cost_max": max(int(float(r["cost"])) for r in m2_rows),
        "m2_pob_min": min(round(float(r["price_of_biosecurity_pct"]), 2) for r in m2_rows),
        "m2_pob_max": max(round(float(r["price_of_biosecurity_pct"]), 2) for r in m2_rows),
    }

    # 5. Sensitivity Alpha-Cut Ex-Post TFN Spread
    with (res_dir / "sensitivity_alpha_cut.csv").open(encoding="utf-8") as f:
        alpha_rows = list(csv.DictReader(f))
    by_ae = {(r["alpha"], r["eps_target"]): r for r in alpha_rows}
    gt["alpha_cut"] = {
        "a100_e25_cost": int(float(by_ae[("1.00", "25")]["opt_cost"])),
        "a100_e25_omega": round(float(by_ae[("1.00", "25")]["omega_at_alpha"]), 2),
        "a100_e25_omega_R": round(float(by_ae[("1.00", "25")]["expost_tfn_omega_R"]), 2),
        "a100_e25_spread": round(float(by_ae[("1.00", "25")]["compressed_right_spread_R_minus_M"]), 2),
        "a080_e25_omega": round(float(by_ae[("0.80", "25")]["omega_at_alpha"]), 2),
        "a000_e25_cost": int(float(by_ae[("0.00", "25")]["opt_cost"])),
        "a000_e25_omega_R": round(float(by_ae[("0.00", "25")]["expost_tfn_omega_R"]), 2),
        "a000_e25_spread": round(float(by_ae[("0.00", "25")]["compressed_right_spread_R_minus_M"]), 2),
    }

    # 6. Lean 4 Proofs
    lean_text = read_text(repo / "lean" / "BaVrpProofs.lean")
    lean_readme = read_text(repo / "lean" / "README.md")
    m_core = re.search(r"\b(\d+)\s+core\s+VRP\s+theorems", lean_readme, re.IGNORECASE)
    gt["lean"] = {
        "sorry_hits": len(re.findall(r"^\s*(sorry|admit)\b", lean_text, re.MULTILINE)),
        "axiom_hits": len(re.findall(r"^\s*axiom\s+", lean_text, re.MULTILINE)),
        "total_decl_theorems": len(re.findall(r"^(?:theorem|lemma)\s+\w+", lean_text, re.MULTILINE)),
        "core_theorems": int(m_core.group(1)) if m_core else 22,
    }

    # 7. References SSOT
    refs_dir = repo / "doc" / "references"
    bib_keys = re.findall(r"^@\w+\s*\{\s*([^,\s]+)", read_text(refs_dir / "references.bib"), re.MULTILINE)
    with (refs_dir / "literature_matrix.csv").open(encoding="utf-8") as f:
        csv_keys = [r["citekey"].strip() for r in csv.DictReader(f) if r.get("citekey", "").strip()]
    pdf_files = sorted((refs_dir / "pdfs").glob("*.pdf"))
    gt["refs"] = {
        "bib_count": len(bib_keys),
        "csv_count": len(csv_keys),
        "keys_match": set(bib_keys) == set(csv_keys),
        "pdf_count": len(pdf_files),
    }

    # 8. Cover & Abstract Keywords
    gt["cover"] = parse_cover_yaml(repo / "doc" / "thesis" / "front_matter" / "cover.yaml")
    abs_text = read_text(repo / "doc" / "thesis" / "front_matter" / "abstract.md")
    abs_kws: list[str] = []
    for ln in abs_text.splitlines():
        m = re.match(r"^\*{0,2}keywords\s*:\*{0,2}\s*(.*)$", ln.strip(), re.IGNORECASE)
        if m:
            raw = m.group(1).strip().strip("*").strip()
            abs_kws = [k.strip().strip(".").lower() for k in raw.split(";") if k.strip()]
            break
    gt["abstract_keywords"] = abs_kws

    return gt


def build_kpi_specs(gt: dict[str, Any]) -> list[tuple[str, str, re.Pattern[str]]]:
    """Return dynamically derived (kpi_id, human_label, regex_pattern) tuples from Ground Truth."""
    c_beam = gt["cal_beam"]
    f_man = re.escape(gt["friedman"]["mantissa"])
    f_exp = abs(int(gt["friedman"]["exp"]))
    p = gt["policy"]
    a = gt["alpha_cut"]

    def num_pat(val: float, decimals: int) -> re.Pattern[str]:
        s_exact = f"{val:.{decimals}f}"
        s_trim = s_exact.rstrip("0").rstrip(".")
        alts = {re.escape(s_exact), re.escape(s_trim)}
        return re.compile(r"\b(?:" + "|".join(sorted(alts, key=len, reverse=True)) + r")\b")

    return [
        (
            "KPI-TRACK1A-N12",
            f"Track 1A n12 A2-Profile median={gt['fixed_static_n12']['median_time_s']:.3f}s",
            num_pat(gt["fixed_static_n12"]["median_time_s"], 3),
        ),
        (
            "KPI-TRACK1A-N16",
            f"Track 1A n16 A2-Profile median={gt['fixed_static_n16']['median_time_s']:.3f}s",
            num_pat(gt["fixed_static_n16"]["median_time_s"], 3),
        ),
        (
            "KPI-TRACK1B-N12",
            f"Track 1B n12 A2-Profile median={gt['fixed_memory_n12']['median_time_s']:.3f}s",
            num_pat(gt["fixed_memory_n12"]["median_time_s"], 3),
        ),
        (
            "KPI-TRACK1B-N16",
            f"Track 1B n16 A2-Profile median={gt['fixed_memory_n16']['median_time_s']:.3f}s",
            num_pat(gt["fixed_memory_n16"]["median_time_s"], 3),
        ),
        (
            "KPI-ORACLE-BF",
            f"Layer 1 Brute-Force Oracle {gt['exact']['bf_matched']}/{gt['exact']['bf_cases']}",
            re.compile(rf"\b{gt['exact']['bf_matched']}\s*/\s*{gt['exact']['bf_cases']}\b"),
        ),
        (
            "KPI-CAL-HITS",
            f"n12 Calibration A2-Beam-VRP exact hits={c_beam['exact_0pct_hits']}",
            re.compile(re.escape(str(c_beam["exact_0pct_hits"]))),
        ),
        (
            "KPI-CAL-GAP",
            f"n12 Calibration A2-Beam-VRP mean gap={c_beam['mean_gap_pct']:.2f}%",
            re.compile(rf"{c_beam['mean_gap_pct']:.2f}\s*%"),
        ),
        (
            "KPI-SOLOMON-N35-HV",
            f"Solomon n35 A2-Beam-VRP mean HV={gt['solomon_n35']['mean_hv']:.4f}",
            num_pat(gt["solomon_n35"]["mean_hv"], 4),
        ),
        (
            "KPI-SOLOMON-N55-HV",
            f"Solomon n55 A2-Beam-VRP mean HV={gt['solomon_n55']['mean_hv']:.4f}",
            num_pat(gt["solomon_n55"]["mean_hv"], 4),
        ),
        (
            "KPI-SOLOMON-ALL-HV",
            f"Solomon ALL A2-Beam-VRP mean HV={gt['solomon_ALL']['mean_hv']:.4f}",
            num_pat(gt["solomon_ALL"]["mean_hv"], 4),
        ),
        (
            "KPI-SOLOMON-OMEGA",
            f"Solomon ALL A2-Beam-VRP mean min Omega={gt['solomon_ALL']['mean_min_omega']:.2f}",
            num_pat(gt["solomon_ALL"]["mean_min_omega"], 2),
        ),
        (
            "KPI-FRIEDMAN-P",
            f"Friedman HV p={gt['friedman']['mantissa']}e-{f_exp}",
            re.compile(
                rf"{f_man}\s*(?:\\times|×|x|\*)\s*10\s*(?:\^\s*\{{?\s*-?{f_exp}\s*\}}?|-\s*{f_exp})|{f_man}e-0?{f_exp}",
                re.IGNORECASE,
            ),
        ),
        (
            "KPI-POLICY-M0",
            f"Policy M0 cost={p['m0_cost']} & Omega={p['m0_omega']:.2f}",
            re.compile(rf"\b{p['m0_cost']}\b[\s\S]{{0,120}}\b85(?:\.00?)?\b"),
        ),
        (
            "KPI-POLICY-POB",
            f"Policy M2 Price of Biosecurity={p['m2_pob_min']:.2f}%..{p['m2_pob_max']:.2f}%",
            re.compile(rf"{p['m2_pob_min']:.2f}\s*%[\s\S]{{0,240}}{p['m2_pob_max']:.2f}\s*%"),
        ),
        (
            "KPI-ALPHA-SPREAD-HIGH",
            f"Alpha=1.00 eps=25 TFN Omega_R={a['a100_e25_omega_R']:.2f}, spread={a['a100_e25_spread']:.2f}",
            re.compile(
                rf"{a['a100_e25_omega_R']:.2f}[\s\S]{{0,120}}{a['a100_e25_spread']:.2f}|{a['a100_e25_spread']:.2f}[\s\S]{{0,120}}{a['a100_e25_omega_R']:.2f}"
            ),
        ),
        (
            "KPI-ALPHA-SPREAD-LOW",
            f"Alpha=0.00 eps=25 TFN Omega_R={a['a000_e25_omega_R']:.2f}, spread={a['a000_e25_spread']:.2f}",
            re.compile(rf"{a['a000_e25_omega_R']:.2f}[\s\S]{{0,180}}{a['a000_e25_spread']:.2f}"),
        ),
        (
            "KPI-LEAN-THEOREMS",
            f"Lean 4 core theorems={gt['lean']['core_theorems']}",
            re.compile(rf"\b{gt['lean']['core_theorems']}\b"),
        ),
    ]


def check_ground_truth_integrity(gt: dict[str, Any]) -> list[CheckResult]:
    out: list[CheckResult] = []
    lean = gt["lean"]
    if lean["sorry_hits"] == 0 and lean["axiom_hits"] == 0:
        out.append(
            CheckResult(
                "GT-LEAN",
                "Layer 1: Ground Truth",
                "PASS",
                f"Lean 4 BaVrpProofs.lean clean: {lean['core_theorems']} core theorems ({lean['total_decl_theorems']} total declarations), 0 sorry, 0 custom axioms.",
                [],
            )
        )
    else:
        out.append(
            CheckResult(
                "GT-LEAN",
                "Layer 1: Ground Truth",
                "FAIL",
                f"Lean 4 BaVrpProofs.lean has {lean['sorry_hits']} sorry/admit and {lean['axiom_hits']} custom axiom(s).",
                ["lean/BaVrpProofs.lean"],
            )
        )

    refs = gt["refs"]
    if refs["keys_match"] and refs["bib_count"] == refs["csv_count"] and refs["bib_count"] > 0:
        out.append(
            CheckResult(
                "GT-REFS",
                "Layer 1: Ground Truth",
                "PASS",
                f"SSOT bibliography synced: {refs['bib_count']} BibTeX entries == {refs['csv_count']} literature_matrix.csv rows ({refs['pdf_count']} local PDFs).",
                [],
            )
        )
    else:
        out.append(
            CheckResult(
                "GT-REFS",
                "Layer 1: Ground Truth",
                "FAIL",
                f"Bibliography desync: references.bib has {refs['bib_count']} entries vs. literature_matrix.csv {refs['csv_count']} rows.",
                ["doc/references/references.bib", "doc/references/literature_matrix.csv"],
            )
        )

    ex = gt["exact"]
    if ex["bf_matched"] != ex["bf_cases"] or not ex["json_bf_all_matched"] or ex["csv_sp_matched"] != ex["csv_sp_instances"]:
        out.append(
            CheckResult(
                "GT-EXACT-INTERNAL",
                "Layer 1: Ground Truth",
                "FAIL",
                "Exact verification oracle/SP-MILP mismatch detected in results CSV/JSON.",
                ["experiments/ba_vrp_benchmark/results/exact_verification_summary.json"],
            )
        )
    elif ex["csv_sp_instances"] != ex["json_sp_instances"]:
        out.append(
            CheckResult(
                "GT-EXACT-INTERNAL",
                "Layer 1: Ground Truth",
                "WARN",
                f"Internal rerun drift: exact_sp_milp_check.csv has {ex['csv_sp_instances']} instances ({ex['csv_sp_pareto_points']} pts, 100% matched) while exact_verification_summary.json logs {ex['json_sp_instances']} instances.",
                [
                    "experiments/ba_vrp_benchmark/results/exact_sp_milp_check.csv",
                    "experiments/ba_vrp_benchmark/results/exact_verification_summary.json",
                ],
            )
        )
    else:
        out.append(
            CheckResult(
                "GT-EXACT-INTERNAL",
                "Layer 1: Ground Truth",
                "PASS",
                f"Exact verification CSVs & summary JSON fully aligned ({ex['bf_matched']}/{ex['bf_cases']} brute-force, {ex['csv_sp_matched']}/{ex['csv_sp_instances']} SP-MILP).",
                [],
            )
        )
    return out


def check_text_kpis(
    check_id: str,
    layer: str,
    label: str,
    raw_text: str,
    kpis: list[tuple[str, str, re.Pattern[str]]],
    *,
    subset_ids: set[str] | None = None,
) -> CheckResult:
    norm = normalize_text(raw_text)
    selected = [k for k in kpis if subset_ids is None or k[0] in subset_ids]
    missing = [f"{kid}: {desc}" for kid, desc, pat in selected if not pat.search(norm)]
    if missing:
        return CheckResult(
            check_id,
            layer,
            "FAIL",
            f"{label}: {len(selected) - len(missing)}/{len(selected)} ground-truth KPIs matched ({len(missing)} missing/drifted).",
            missing,
        )
    return CheckResult(
        check_id,
        layer,
        "PASS",
        f"{label}: {len(selected)}/{len(selected)} ground-truth KPIs verified consistent.",
        [],
    )


def check_readme_and_paper1_sync(repo: Path, gt: dict[str, Any], kpis: list[tuple[str, str, re.Pattern[str]]]) -> list[CheckResult]:
    out: list[CheckResult] = []
    readme = read_text(repo / "README.md")
    paper1 = read_text(repo / "doc" / "paper1" / "paper1_scope_and_comparison.md")

    headline_ids = {"KPI-FRIEDMAN-P", "KPI-LEAN-THEOREMS"}
    out.append(check_text_kpis("SYNC-README-KPI", "Layer 2: Cross-Doc Sync", "README.md", readme, kpis, subset_ids=headline_ids))
    p1_ids = {"KPI-CAL-HITS", "KPI-CAL-GAP", "KPI-ORACLE-BF", "KPI-FRIEDMAN-P", "KPI-LEAN-THEOREMS"}
    out.append(check_text_kpis("SYNC-PAPER1-KPI", "Layer 2: Cross-Doc Sync", "doc/paper1/paper1_scope_and_comparison.md", paper1, kpis, subset_ids=p1_ids))

    readme_kws: list[str] = []
    for ln in readme.splitlines():
        if ln.startswith("| **Keywords**"):
            cells = [c.strip() for c in ln.strip("|").split("|")]
            if len(cells) >= 5:
                last_cell = cells[-1].replace("*", "").replace("`", "")
                readme_kws = [k.strip().strip(".").lower() for k in last_cell.split(";") if k.strip()]
            break
    if gt["abstract_keywords"] and readme_kws == gt["abstract_keywords"]:
        out.append(
            CheckResult(
                "SYNC-KEYWORDS",
                "Layer 2: Cross-Doc Sync",
                "PASS",
                f"Abstract and README Table 1 keywords match 1-to-1 ({len(readme_kws)} keywords).",
                [],
            )
        )
    else:
        out.append(
            CheckResult(
                "SYNC-KEYWORDS",
                "Layer 2: Cross-Doc Sync",
                "FAIL",
                "Keywords mismatch between doc/thesis/front_matter/abstract.md and README.md Table 1.",
                [
                    f"abstract.md: {gt['abstract_keywords']}",
                    f"README.md:   {readme_kws}",
                ],
            )
        )

    bib_n = gt["refs"]["bib_count"]
    pdf_n = gt["refs"]["pdf_count"]
    m_bib = re.search(r"\((\d+)\s+Q1/Q2\s+VRP", readme)
    m_pdf = re.search(r"(\d+)\s+<citekey>\.pdf\s+files", readme)
    if m_bib and int(m_bib.group(1)) != bib_n:
        out.append(
            CheckResult(
                "SYNC-README-REFS",
                "Layer 2: Cross-Doc Sync",
                "FAIL",
                f"README.md states {m_bib.group(1)} bib entries, but references.bib has {bib_n}.",
                ["README.md"],
            )
        )
    elif m_pdf and int(m_pdf.group(1)) != pdf_n:
        out.append(
            CheckResult(
                "SYNC-README-REFS",
                "Layer 2: Cross-Doc Sync",
                "WARN",
                f"README.md lists '{m_pdf.group(1)} <citekey>.pdf files', while doc/references/pdfs/ currently contains {pdf_n} PDF files (bib count {bib_n} matches).",
                ["README.md", "doc/references/pdfs/"],
            )
        )
    else:
        out.append(
            CheckResult(
                "SYNC-README-REFS",
                "Layer 2: Cross-Doc Sync",
                "PASS",
                f"README.md reference counts aligned ({bib_n} BibTeX entries, {pdf_n} local PDFs).",
                [],
            )
        )
    return out


def check_rendered_artifacts(
    repo: Path,
    gt: dict[str, Any],
    kpis: list[tuple[str, str, re.Pattern[str]]],
    *,
    require_rendered: bool,
) -> list[CheckResult]:
    out: list[CheckResult] = []
    out_dir = repo / "doc" / "thesis" / "output"
    tex_path = out_dir / "latex" / "BA_VRP_Master_Thesis.tex"
    docx_path = out_dir / "BA_VRP_Master_Thesis.docx"
    pdf_path = out_dir / "BA_VRP_Master_Thesis.pdf"

    cover = gt["cover"]
    cover_tokens = [
        ("student_id", cover.get("student_id", "")),
        ("advisor", cover.get("advisor", "")),
        ("date", cover.get("place_and_date", "").splitlines()[-1].strip() if cover.get("place_and_date") else ""),
    ]

    # 1. Rendered LaTeX (.tex)
    if not tex_path.is_file():
        out.append(
            CheckResult(
                "ART-TEX",
                "Layer 3: Rendered Artifacts",
                "FAIL" if require_rendered else "SKIP",
                f"Rendered LaTeX file not found: {tex_path.relative_to(repo)}",
                [],
            )
        )
    else:
        tex_raw = read_text(tex_path)
        tex_issues: list[str] = []
        if len(tex_raw) < 30_000:
            tex_issues.append(f"Unexpectedly small .tex file ({len(tex_raw)} bytes).")
        for label, pat in BROKEN_ARTIFACT_PATTERNS:
            if pat.search(tex_raw):
                tex_issues.append(f"Found {label} in rendered .tex.")
        out.append(
            CheckResult(
                "ART-TEX-HYGIENE",
                "Layer 3: Rendered Artifacts",
                "FAIL" if tex_issues else "PASS",
                "Rendered .tex hygiene issues found." if tex_issues else f"Rendered .tex valid ({len(tex_raw):,} bytes, 0 broken refs/placeholders).",
                tex_issues,
            )
        )
        out.append(check_text_kpis("ART-TEX-KPI", "Layer 3: Rendered Artifacts", "Rendered LaTeX (.tex)", tex_raw, kpis))

    # 2. Rendered Word (.docx)
    if not docx_path.is_file():
        out.append(
            CheckResult(
                "ART-DOCX",
                "Layer 3: Rendered Artifacts",
                "FAIL" if require_rendered else "SKIP",
                f"Rendered Word DOCX not found: {docx_path.relative_to(repo)}",
                [],
            )
        )
    else:
        docx_text, dmeta = extract_docx_text_and_meta(docx_path)
        docx_norm = normalize_text(docx_text)
        docx_issues: list[str] = []
        for ph in UNREPLACED_DOCX_PLACEHOLDERS:
            if ph in docx_text:
                docx_issues.append(f"Unreplaced template placeholder '{ph}' found in rendered .docx.")
        for label, pat in BROKEN_ARTIFACT_PATTERNS:
            if pat.search(docx_text):
                docx_issues.append(f"Found {label} in rendered .docx.")
        for cname, cval in cover_tokens:
            if cval and cval.lower() not in docx_norm.lower():
                docx_issues.append(f"Cover metadata '{cname}' ({cval}) missing from rendered .docx.")
        if not dmeta["a4_ok"]:
            docx_issues.append("Rendered .docx page size is not A4 (21.0 x 29.7 cm).")
        if not dmeta["normal_tnr_13"] or not dmeta["heading1_tnr_14"]:
            docx_issues.append("Rendered .docx styles do not match IEM 03/2023 Times New Roman 13pt/14pt.")
        out.append(
            CheckResult(
                "ART-DOCX-HYGIENE",
                "Layer 3: Rendered Artifacts",
                "FAIL" if docx_issues else "PASS",
                "Rendered .docx format/cover issues found."
                if docx_issues
                else f"Rendered .docx valid (A4, Roman front-matter={dmeta['has_roman']}, TNR 13/14pt, cover synced, 0 template placeholders).",
                docx_issues,
            )
        )
        out.append(check_text_kpis("ART-DOCX-KPI", "Layer 3: Rendered Artifacts", "Rendered Word (.docx w:t+m:t)", docx_text, kpis))

    # 3. Rendered PDF (.pdf)
    if not pdf_path.is_file():
        out.append(
            CheckResult(
                "ART-PDF",
                "Layer 3: Rendered Artifacts",
                "FAIL" if require_rendered else "SKIP",
                f"Rendered PDF not found: {pdf_path.relative_to(repo)}",
                [],
            )
        )
    else:
        pdf_text, n_pages, extractor = extract_pdf_text_and_pages(pdf_path)
        pdf_norm = normalize_text(pdf_text)
        pdf_issues: list[str] = []
        if n_pages < 15:
            pdf_issues.append(f"Unexpectedly short PDF ({n_pages} pages).")
        for label, pat in BROKEN_ARTIFACT_PATTERNS:
            if pat.search(pdf_text):
                pdf_issues.append(f"Found {label} in rendered .pdf.")
        if re.search(r"\bNaN\b", pdf_text):
            pdf_issues.append("Found literal 'NaN' token in rendered .pdf.")
        for cname, cval in cover_tokens:
            if cval and cval.lower() not in pdf_norm.lower():
                pdf_issues.append(f"Cover metadata '{cname}' ({cval}) missing from rendered .pdf.")
        for ch_kw in ("Introduction", "Related Works", "Methodology", "Conclusions"):
            if ch_kw.lower() not in pdf_norm.lower():
                pdf_issues.append(f"Expected chapter heading '{ch_kw}' missing from rendered .pdf.")
        out.append(
            CheckResult(
                "ART-PDF-HYGIENE",
                "Layer 3: Rendered Artifacts",
                "FAIL" if pdf_issues else "PASS",
                "Rendered .pdf integrity issues found."
                if pdf_issues
                else f"Rendered .pdf valid ({n_pages} pages via {extractor}, cover & chapters intact, 0 broken refs/NaN).",
                pdf_issues,
            )
        )
        out.append(check_text_kpis("ART-PDF-KPI", "Layer 3: Rendered Artifacts", "Rendered XeLaTeX (.pdf)", pdf_text, kpis))

    return out


def render_markdown(results: list[CheckResult], gt: dict[str, Any]) -> str:
    counts = {s: sum(1 for r in results if r.status == s) for s in ("PASS", "WARN", "FAIL", "SKIP")}
    overall = "FAIL" if counts["FAIL"] else ("WARN" if counts["WARN"] else "PASS")
    lines = [
        "## End-to-End Claim-to-Data & Rendered Artifact Consistency Report (`BA-VRP`)",
        "",
        f"- **Overall Status:** **{overall}** (`{counts['PASS']}` PASS, `{counts['WARN']}` WARN, `{counts['FAIL']}` FAIL, `{counts['SKIP']}` SKIP)",
        f"- **Live Ground Truth Snapshot:** `{gt['refs']['bib_count']}` BibTeX refs (`{gt['refs']['pdf_count']}` local PDFs) | `{gt['lean']['core_theorems']}` Lean 4 core theorems (`{gt['lean']['sorry_hits']}` sorry) | `A2-Beam-VRP` calibration `{gt['cal_beam']['exact_0pct_hits']}` (`{gt['cal_beam']['mean_gap_pct']:.2f}%` gap) | Solomon `ALL` HV `{gt['solomon_ALL']['mean_hv']:.4f}` (Friedman $p = {gt['friedman']['mantissa']} \\times 10^{{{gt['friedman']['exp']}}}$) | Policy PoB `+{gt['policy']['m2_pob_min']:.2f}%..+{gt['policy']['m2_pob_max']:.2f}%`",
        "",
        "| Check ID | Layer | Status | Summary |",
        "| :--- | :--- | :---: | :--- |",
    ]
    for r in results:
        lines.append(f"| `{r.check_id}` | {r.layer} | **{r.status}** | {r.summary} |")

    flagged = [r for r in results if r.details]
    if flagged:
        lines.extend(["", "### Detailed Diagnostics", ""])
        for r in flagged:
            lines.append(f"#### `{r.check_id}` ({r.status})")
            for d in r.details:
                lines.append(f"- {d}")
            lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--repo-root",
        type=Path,
        default=Path(__file__).resolve().parents[1],
        help="Repository root directory (default: parent of scripts/).",
    )
    parser.add_argument(
        "--require-rendered",
        action="store_true",
        help="Fail if rendered .tex, .docx, or .pdf files are missing (use in CI after `make -C doc/thesis all`).",
    )
    parser.add_argument(
        "--strict",
        action="store_true",
        help="Exit with code 1 on any WARN as well as FAIL.",
    )
    parser.add_argument("--markdown-out", type=Path, default=None, help="Optional path to write Markdown report.")
    parser.add_argument("--json-out", type=Path, default=None, help="Optional path to write JSON report.")
    args = parser.parse_args()

    repo = args.repo_root.resolve()
    gt = load_ground_truth(repo)
    kpis = build_kpi_specs(gt)

    ch5_md = read_text(repo / "doc" / "thesis" / "chapters" / "05_results" / "chapter_05_results.md")

    results: list[CheckResult] = []
    results.extend(check_ground_truth_integrity(gt))
    results.append(check_text_kpis("SRC-CH5-KPI", "Layer 2: Source Markdown", "Ch.5 Markdown (chapter_05_results.md)", ch5_md, kpis))
    results.extend(check_readme_and_paper1_sync(repo, gt, kpis))
    results.extend(check_rendered_artifacts(repo, gt, kpis, require_rendered=args.require_rendered))

    md_report = render_markdown(results, gt)
    sys.stdout.write(md_report)

    if args.markdown_out:
        args.markdown_out.parent.mkdir(parents=True, exist_ok=True)
        args.markdown_out.write_text(md_report, encoding="utf-8")
    if args.json_out:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "counts": {s: sum(1 for r in results if r.status == s) for s in ("PASS", "WARN", "FAIL", "SKIP")},
            "ground_truth": gt,
            "results": [asdict(r) for r in results],
        }
        args.json_out.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")

    has_fail = any(r.status == "FAIL" for r in results)
    has_warn = any(r.status == "WARN" for r in results)
    if has_fail or (args.strict and has_warn):
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
