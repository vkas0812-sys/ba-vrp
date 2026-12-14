#!/usr/bin/env python3
"""Build and clean-room verify the 5-folder IEM-IU Midterm submission bundle & ZIP.

Constructs a self-contained ``Midterm/`` directory tree and ``Midterm_<ID>_<Name>.zip``
archive strictly from the locked Midterm repository revision (Issue #59), without
modifying repository code or embedding tokens, caches, OS metadata, or XeLaTeX PDFs
in place of the Word-exported thesis PDF.

Usage:
    python3 scripts/package_midterm_zip.py --self-test
    python3 scripts/package_midterm_zip.py --repo-root . --out-dir /path/to/output
    python3 scripts/package_midterm_zip.py --verify-zip /path/to/Midterm_*.zip
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import tempfile
import unicodedata
import zipfile
from dataclasses import dataclass, field
from pathlib import Path

try:
    import yaml  # type: ignore
except ImportError:  # pragma: no cover
    yaml = None

try:
    import fitz  # type: ignore
except ImportError:  # pragma: no cover
    fitz = None


MIDTERM_SUBFOLDERS: tuple[str, ...] = (
    "1. Thesis report (word and pdf)",
    "2. PPT slides used for proposal",
    "3. Database and result file",
    "4. Code",
    "5. References list and related files",
)

FORBIDDEN_NAME_PREFIXES: tuple[str, ...] = ("._", "~$")
FORBIDDEN_EXACT_NAMES: set[str] = {
    ".DS_Store",
    "Thumbs.db",
    "desktop.ini",
    ".env",
    "gurobi.lic",
}
FORBIDDEN_PATH_PARTS: set[str] = {
    "__MACOSX",
    "__pycache__",
    ".pytest_cache",
    ".git",
    ".venv",
    "venv",
    ".lake",
    "build",
}
FORBIDDEN_SUFFIXES: tuple[str, ...] = (
    ".pyc",
    ".pyo",
    ".pyd",
    ".so",
    ".dylib",
    ".dll",
    ".o",
    ".a",
    ".olean",
    ".ilean",
    ".swp",
    ".swo",
    ".tmp",
    ".zip",
    ".tar",
    ".gz",
)

CODE_INCLUDED_ROOTS: tuple[str, ...] = (
    "CITATION.cff",
    "AI_POLICY.md",
    "README.md",
    "experiments",
    "lean",
    "scripts",
    "doc/references",
    "doc/thesis",
)

CODE_EXCLUDED_PREFIXES: tuple[str, ...] = (
    "doc/thesis/output/",
    "doc/thesis/chapters/03_methodology/supplementary_figures/",
    "doc/paper1/",
    "doc/handouts/",
    "doc/references/pdfs/",
    ".git/",
    ".github/",
    ".agents/",
    "Midterm/",
)

SECRET_CONTENT_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"(?:ghp|github_pat)_[A-Za-z0-9_]{20,}"),
    re.compile(r"AKIA[0-9A-Z]{16}"),
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    re.compile(r"(?i)wls(?:accessid|secret)\s*=\s*['\"]?[A-Za-z0-9\-_]{12,}"),
)


@dataclass
class CoverInfo:
    """Minimal thesis cover metadata loaded from ``doc/thesis/front_matter/cover.yaml``."""

    title: str = "A Fuzzy–Neutrosophic Biosecurity-Aware Vehicle Routing Model for Animal-Feed Distribution"
    student: str = "VƯƠNG KHẢ ANH SƠN"
    student_id: str = "MLSIU24033"
    advisor: str = "Dr. Ha Thi Xuan Chi"
    degree: str = "Master of Engineering in Logistics and Supply Chain Management"
    place_and_date: str = "Ho Chi Minh City, Vietnam / December 2026"


@dataclass
class ZipAuditReport:
    """Result of validating a Midterm ZIP archive in clean-room mode."""

    passed: bool
    zip_path: Path
    zip_bytes: int
    zip_sha256: str
    root_entries: list[str] = field(default_factory=list)
    folder_file_counts: dict[str, int] = field(default_factory=dict)
    folder_bytes: dict[str, int] = field(default_factory=dict)
    pdf_pages: int | None = None
    pdf_producer: str | None = None
    bookmark_errors: int | None = None
    errors: list[str] = field(default_factory=list)


def strip_accents_slug(text: str) -> str:
    """Convert Unicode Vietnamese/Latin name into CamelCase ASCII filename slug."""
    replaced = text.replace("Đ", "D").replace("đ", "d")
    norm = unicodedata.normalize("NFKD", replaced)
    ascii_only = "".join(ch for ch in norm if not unicodedata.combining(ch))
    tokens = re.findall(r"[A-Za-z0-9]+", ascii_only)
    return "".join(tok[:1].upper() + tok[1:].lower() for tok in tokens)


def load_cover_info(repo_root: Path) -> CoverInfo:
    """Read student/title metadata from ``doc/thesis/front_matter/cover.yaml``."""
    cover_path = repo_root / "doc/thesis/front_matter/cover.yaml"
    if not cover_path.is_file():
        return CoverInfo()
    raw = cover_path.read_text(encoding="utf-8")
    if yaml is not None:
        data = yaml.safe_load(raw) or {}
    else:  # simple fallback parser
        data = {}
        for line in raw.splitlines():
            m = re.match(r'^([a-z_]+):\s*"(.*)"\s*$', line.strip())
            if m:
                data[m.group(1)] = m.group(2).replace("\\n", " / ")
    return CoverInfo(
        title=str(data.get("title", CoverInfo.title)),
        student=str(data.get("student", CoverInfo.student)),
        student_id=str(data.get("student_id", CoverInfo.student_id)),
        advisor=str(data.get("advisor", CoverInfo.advisor)),
        degree=str(data.get("degree", CoverInfo.degree)),
        place_and_date=str(data.get("place_and_date", CoverInfo.place_and_date)).replace("\n", " / "),
    )


def resolve_git_commit(repo_root: Path, requested: str | None = None) -> tuple[str, str]:
    """Return ``(commit_sha, remote_url)`` from the local Git repository."""
    if requested:
        sha = requested.strip()
    else:
        sha = "UNKNOWN"
        for ref in ("origin/main", "HEAD"):
            proc = subprocess.run(
                ["git", "-C", str(repo_root), "rev-parse", ref],
                capture_output=True,
                text=True,
                check=False,
            )
            if proc.returncode == 0 and proc.stdout.strip():
                sha = proc.stdout.strip()
                break
    remote = "https://github.com/vkas0812-sys/ba-vrp"
    rem_proc = subprocess.run(
        ["git", "-C", str(repo_root), "config", "--get", "remote.origin.url"],
        capture_output=True,
        text=True,
        check=False,
    )
    if rem_proc.returncode == 0 and rem_proc.stdout.strip():
        remote = rem_proc.stdout.strip()
    return sha, remote


def is_clean_archive_relpath(rel_posix: str, *, allow_bin_names: bool = False) -> bool:
    """Return True if a relative POSIX path is free of OS junk, caches, binaries, and secrets."""
    parts = [p for p in rel_posix.split("/") if p]
    if not parts:
        return False
    for part in parts[:-1]:
        if part in FORBIDDEN_PATH_PARTS or part.startswith(FORBIDDEN_NAME_PREFIXES):
            return False
    name = parts[-1]
    if name in FORBIDDEN_EXACT_NAMES or name.startswith(FORBIDDEN_NAME_PREFIXES):
        return False
    lower_name = name.lower()
    if lower_name.startswith(".env") or "secret" in lower_name or "credential" in lower_name:
        return False
    if lower_name.endswith((".pem", ".key")):
        return False
    if lower_name.endswith(FORBIDDEN_SUFFIXES):
        return False
    if not allow_bin_names and lower_name.endswith("_bin"):
        return False
    return True


def collect_data_and_results_files(repo_root: Path) -> list[tuple[Path, str]]:
    """Collect input datasets and frozen result CSV/JSON/MD/PNG files for Folder 3."""
    mappings: tuple[tuple[str, str], ...] = (
        ("doc/thesis/data/ch1_ch2_scoping_snapshot", "inputs/ch1_ch2_scoping_snapshot"),
        ("experiments/ba_vrp_benchmark/data", "inputs/ba_vrp_benchmark_data"),
        ("experiments/full_operational_vrp_benchmark/data", "inputs/full_operational_vrp_data/data"),
        (
            "experiments/full_operational_vrp_benchmark/data_largescale",
            "inputs/full_operational_vrp_data/data_largescale",
        ),
        ("experiments/ba_vrp_benchmark/results", "results/ba_vrp_benchmark_results"),
        ("experiments/full_operational_vrp_benchmark/results", "results/full_operational_vrp_results"),
    )
    items: list[tuple[Path, str]] = []
    for src_rel, dst_rel in mappings:
        src_dir = repo_root / src_rel
        if not src_dir.is_dir():
            continue
        for root, dirs, files in os.walk(src_dir):
            dirs[:] = sorted(
                d
                for d in dirs
                if d not in FORBIDDEN_PATH_PARTS and not d.startswith(FORBIDDEN_NAME_PREFIXES)
            )
            root_path = Path(root)
            for fname in sorted(files):
                fpath = root_path / fname
                rel_sub = fpath.relative_to(src_dir).as_posix()
                if not is_clean_archive_relpath(rel_sub):
                    continue
                items.append((fpath, f"{dst_rel}/{rel_sub}"))
    return items


def collect_code_files(repo_root: Path) -> list[tuple[Path, str]]:
    """Collect tracked clean source code and configuration files for Folder 4."""
    proc = subprocess.run(
        ["git", "-C", str(repo_root), "ls-files", "-z", "--", *CODE_INCLUDED_ROOTS],
        capture_output=True,
        check=False,
    )
    rel_paths: list[str] = []
    if proc.returncode == 0 and proc.stdout:
        rel_paths = [
            p.decode("utf-8", errors="strict")
            for p in proc.stdout.split(b"\x00")
            if p
        ]
    else:  # fallback if invoked outside a .git checkout
        for root_entry in CODE_INCLUDED_ROOTS:
            target = repo_root / root_entry
            if target.is_file():
                rel_paths.append(root_entry)
            elif target.is_dir():
                for walk_root, dirs, files in os.walk(target):
                    dirs[:] = sorted(d for d in dirs if d not in FORBIDDEN_PATH_PARTS)
                    for fname in sorted(files):
                        rel_paths.append((Path(walk_root) / fname).relative_to(repo_root).as_posix())

    selected: list[tuple[Path, str]] = []
    for rel in sorted(set(rel_paths)):
        if any(rel == pref.rstrip("/") or rel.startswith(pref) for pref in CODE_EXCLUDED_PREFIXES):
            continue
        if not is_clean_archive_relpath(rel):
            continue
        fpath = repo_root / rel
        if fpath.is_file():
            selected.append((fpath, rel))
    return selected


def collect_reference_files(repo_root: Path) -> list[tuple[Path, str]]:
    """Collect shareable bibliography SSOT files and authored notes for Folder 5."""
    rel_candidates: tuple[str, ...] = (
        "doc/references/references.md",
        "doc/references/references.bib",
        "doc/references/literature_matrix.csv",
        "doc/references/literature_matrix.md",
        "doc/references/notes/citation_audit_report.md",
        "doc/references/notes/wang2023routing_vi.md",
        "doc/references/archive/BiosecurityVRP_key_literature_review_VKAS.xlsx",
        "doc/references/archive/Tong_quan_Fuzzy_Neutrosophic_VRP_LRP_2022_2026.docx",
    )
    items: list[tuple[Path, str]] = []
    for rel in rel_candidates:
        fpath = repo_root / rel
        if fpath.is_file():
            arc_rel = Path(rel).relative_to("doc/references").as_posix()
            items.append((fpath, arc_rel))
    return items


def build_database_readme(commit_sha: str) -> str:
    """Generate concise table/figure-to-dataset mapping README for Folder 3."""
    return f"""# Folder 3 — Database and Result Files (`BA-VRP` Midterm Bundle)

- **Locked Midterm Revision:** `main @ {commit_sha}`
- **Scope:** Fixed-Station Biosecurity-Aware Vehicle Routing Problem (`BA-VRP`, $y_w = \\bar{{y}}$)

This folder bundles all **input datasets** (`inputs/`) and **frozen verification/benchmark outputs** (`results/`) corresponding 1-to-1 with every Table and Figure reported in the Midterm thesis (`Folder 1`).

## Directory Structure

| Subfolder | Contents |
| :--- | :--- |
| `inputs/ch1_ch2_scoping_snapshot/` | Literature screening & coding matrix (`83` primary studies, `13` feed-VRP core studies, PRISMA counts) for Chapters 1–2 |
| `inputs/ba_vrp_benchmark_data/` | Canonical GIS instance `ch4_cg_instance.json` (`n = 12`), Track 1A/1B `scaling_suite/` (`M = 55`), archived QOBLIB `xsh_n20_k4/` (`55` `.vrp` + `.sol` + `.opt`), Solomon `n = 35/55` (`vrp_large_n55_suite/`), and Full-Spec Solomon `n = 100` (`solomon_n100_fullspec_suite/`) |
| `inputs/full_operational_vrp_data/` | Full 9-constraint multi-depot benchmark datasets (`data/`, `6` Wang-inspired `#1–#6` exact instances) and ultra-large `TestLarge30` / `n = 400–600` datasets (`data_largescale/`) |
| `results/ba_vrp_benchmark_results/` | Frozen CSV/JSON/Markdown reports for Chapter 4 worked example and Chapter 5 Sections `5.2–5.8, 5.9.1, 5.9.3, 5.9.6` |
| `results/full_operational_vrp_results/` | Frozen CSV/JSON/Markdown reports for Chapter 5 Sections `5.9.2, 5.9.4, 5.9.5, 5.9.7` & Chapter 6 audit (`M1`) |

## Report Table & Figure Provenance Map

| Thesis Section | Tables / Figures | Input Data (`inputs/...`) | Result / Report Files (`results/...`) |
| :--- | :--- | :--- | :--- |
| **§1.1, §2.1–2.4** | `Figs. 1.1–1.3`, `Tables 2.1–2.2`, `Figs. 2.1–2.5` | `inputs/ch1_ch2_scoping_snapshot/prisma_summary.json`, `wave2_primary_coded_83.csv`, `core_feed_vrp_deep_matrix.csv`, `table_geography_commodity.csv`, `table_temporal_trends.csv` | Generated deterministically via `Code/doc/thesis/scripts/generate_ch1_ch2_figures.py` |
| **§3.2–3.4** | `Tables 3.1–3.2`, `Figs. 3.1–3.2` | System I–P–O & algorithm flow specifications (`Code/doc/thesis/chapters/03_methodology/`) | `Code/doc/thesis/scripts/generate_fig_3_1_system_ipo.py`, `generate_fig_3_2_algorithm_flowcharts.py` |
| **§4.3–4.7** | `Tables 4.1–4.7`, `Figs. 4.1–4.3` | `inputs/ba_vrp_benchmark_data/ch4_cg_instance.json` | Verified via `verify_ch4_worked_example.py`; `results/ba_vrp_benchmark_results/sensitivity_alpha_cut.csv` (`Fig. 4.3`) |
| **§5.2** | `Tables 5.1–5.2`, `Fig. 5.1` | `inputs/ba_vrp_benchmark_data/ch4_cg_instance.json` | Head-to-head Static & Memory `Exp 2` (`A0` vs. `A1` vs. `A2-Profile`) via `run_exp2_clean.py` |
| **§5.3** | `Table 5.3`, `Fig. 5.2` | `inputs/ba_vrp_benchmark_data/scaling_suite/`, `inputs/ba_vrp_benchmark_data/xsh_n20_k4/` (`55` `.vrp` files) | `results/ba_vrp_benchmark_results/vrp_scaling_summary.csv`, `scaling_summary.json`, `VRP_SCALING_BENCHMARK_REPORT.md`, `QOBLIB_XSH20_ABLATION_REPORT.md`, `qoblib_xsh20_runs.csv`, `qoblib_55_gurobi_wls_vs_a2.csv`, `qoblib_rep6_gurobi_l2_60s.csv`, `qoblib55_hybrid_nodelta_results.csv` |
| **§5.4** | `Table 5.4`, `Fig. 5.2` | `inputs/ba_vrp_benchmark_data/scaling_suite/` (`n = 12, 16`) | `results/ba_vrp_benchmark_results/exact_bruteforce_oracle.csv`, `exact_arc_baseline.csv`, `layer2_arc_5solvers_cplex_gurobi.csv`, `exact_sp_milp_check.csv`, `layer3_n16_gurobi_wls_vs_a2.csv`, `layer3_sp_n12_5solvers_cplex_gurobi.csv`, `EXACT_VERIFICATION_REPORT.md`, `CPLEX_GUROBI_5SOLVER_BENCHMARK_REPORT.md` |
| **§5.5** | `Tables 5.5–5.6`, `Fig. 5.3` | `inputs/ba_vrp_benchmark_data/vrp_large_n55_suite/` (`n = 35, 55` adapted Solomon) | `results/ba_vrp_benchmark_results/vrp_large_scale_n55_runs.csv`, `vrp_large_scale_n55_equal_budget_runs.csv`, `VRP_LARGE_SCALE_N55_REPORT.md`, `VRP_LARGE_SCALE_N55_EQUAL_BUDGET_REPORT.md` |
| **§5.6–5.8** | `Tables 5.7–5.10`, `Fig. 5.4` | `inputs/ba_vrp_benchmark_data/ch4_cg_instance.json` | `results/ba_vrp_benchmark_results/sensitivity_policy_m0_m1_m2.csv`, `sensitivity_alpha_cut.csv`, `sensitivity_fleet_capacity.csv`, `VRP_SENSITIVITY_REPORT.md`, `stateful_sensitivity_*.csv` |
| **§5.9.1** | `Table 5.11`, `Fig. 5.5a` | `inputs/ba_vrp_benchmark_data/solomon_n100_fullspec_suite/` | `results/ba_vrp_benchmark_results/solomon_n100_fullspec_runs.csv`, `SOLOMON_N100_FULLSPEC_REPORT.md` |
| **§5.9.2** | `Table 5.12`, `Fig. 5.5b` | `inputs/full_operational_vrp_data/data_largescale/` (`TestLarge30`, `n = 100–400`) | `results/full_operational_vrp_results/largescale_test30_runs.csv`, `largescale_test30_instance_means.csv`, `LARGESCALE_N100_N400_BENCHMARK_REPORT.md` |
| **§5.9.3** | `Table 5.13`, `Fig. 5.6–5.7` | `inputs/ba_vrp_benchmark_data/scaling_suite/` (`n = 12`) & `ch4_full_operational_instance.json` | `results/ba_vrp_benchmark_results/fuzzy_pre_vs_post_runs.csv`, `montecarlo_deep_n12_50k.csv`, `montecarlo_deep_full_ch4_50k.csv`, `MONTECARLO_DEEP_STRESS_REPORT.md` |
| **§5.9.4** | `Table 5.14`, `Fig. 5.8` | `inputs/full_operational_vrp_data/data/` (`#1–#6`, `n = 8–13`) | `results/full_operational_vrp_results/wang2023_small_9c_summary.csv`, `WANG2023_SMALL_9C_BENCHMARK_REPORT.md` |
| **§5.9.5** | `Table 5.15`, `Fig. 5.9` | `inputs/full_operational_vrp_data/data/` (`B0–B5`) | `results/full_operational_vrp_results/biosecurity_ablation_runs.csv`, `BIOSECURITY_ABLATION_REPORT.md` |
| **§5.9.6** | `Table 5.16`, `Fig. 5.10` | `inputs/ba_vrp_benchmark_data/scaling_suite/` (`n = 20–25`) | `results/ba_vrp_benchmark_results/hybrid_exact_block1_n20_xsh20.csv`, `hybrid_exact_block2_n20_n24.csv`, `hybrid_exact_block3_memory_n20.csv`, `hybrid_exact_block4_n25_probe.csv`, `HYBRID_EXACT_N20_N24_SCALING_REPORT.md` |
| **§5.9.7** | `Table 5.17`, `Fig. 5.11` | `inputs/full_operational_vrp_data/data_largescale/` (`n = 400–600`) | `results/full_operational_vrp_results/hgs_gurobi_sp_polish_n400plus_runs.csv`, `audit_sp_polish_part1_8inst.csv`, `LARGESCALE_N400_N600_GUROBI_SP_POLISH_REPORT.md` |
| **§6.3.3, App. A–C** | `Tables A.1, B.1, C.1–C.4` | `inputs/ba_vrp_benchmark_data/ch4_cg_instance.json` & `inputs/full_operational_vrp_data/` | `results/full_operational_vrp_results/epidemiological_fp_audit.json`, `EPIDEMIOLOGICAL_FIRST_PRINCIPLES_AUDIT.md` |
"""


def build_code_run_guide(commit_sha: str, remote_url: str, exported_at: str) -> str:
    """Generate Midterm run instructions, dependencies, and provenance guide for Folder 4."""
    return f"""# Folder 4 — Source Code & Reproducibility Guide (`BA-VRP` Midterm)

## 1. Repository & Commit Provenance
- **Repository:** `{remote_url}`
- **Locked Midterm Commit SHA:** `{commit_sha}`
- **Bundled At:** `{exported_at}`
- **Clean-Bundle Hygiene:** Excludes `.git/`, `.github/`, `.env*`, API/license tokens, virtual environments (`venv/`, `.venv/`), caches (`__pycache__/`, `.pytest_cache/`), compiled binaries (`*.so`, `*_bin`), `doc/paper1/`, and `doc/references/pdfs/`.

## 2. Dependencies & Environment
- **Core Solver / Validation Stack (open-source, zero license tokens required):**
  - `g++` or `clang++` supporting **C++17** (`-O3 -std=c++17`)
  - **Python 3.11+** with packages from `experiments/ba_vrp_benchmark/requirements.txt` (`scipy>=1.13` with bundled `HiGHS`, `numpy`, plus `matplotlib` for figures)
  - Thesis build & audit extras (`doc/thesis/scripts/requirements.txt`): `python-docx`, `pyyaml`, `pymupdf` (`fitz`), `Pandoc`, and `XeLaTeX` (optional PDF check)
- **Optional Verification Tools:**
  - **Lean 4 (`v4.36.0`):** Checks `lean/BaVrpProofs.lean` (`27` core VRP theorems / `31` declarations, `0 sorry`)
  - **Commercial MILP Solvers (optional Layer 2/3 & Hybrid checks):** `Gurobi 14.0+` (`gurobipy`) and `IBM ILOG CPLEX 22.2+` (`docplex` / `cplex`) — **no license keys or WLS tokens are stored in this bundle**; all scripts run in open-source `HiGHS` or `--skip-commercial` fallback mode when absent.

## 3. Clean-Room Verification & Build Commands (Run from `4. Code/`)

```bash
# 1. Compile all C++17 engines & run core/worked-example/Full-Spec validator suites (zero tokens needed)
make -C experiments/ba_vrp_benchmark test
make -C experiments/ba_vrp_benchmark test-worked-example

# 2. Run Full Ch.4 (G1-G9) & Multi-Depot TestLarge30 validator suites
make -C experiments/ba_vrp_benchmark test-full-ch4
make -C experiments/full_operational_vrp_benchmark test test-large

# 3. Verify Bibliography SSOT (40 entries) and Thesis Markdown + Template inputs
python3 scripts/audit_references/build_ref_views.py --check doc/references
make -C doc/thesis check
```

## 4. Reproducing Specific Midterm Tables & Figures
- **Ch. 4 Worked Example (`§4.7`, `Tables 4.6–4.7`):** `python3 experiments/ba_vrp_benchmark/verify_ch4_worked_example.py --full-frontier`
- **Ch. 5 `Exp 2` & `Exp 4` (`Tables 5.1–5.2, 5.8`):** `make -C experiments/ba_vrp_benchmark exp2 exp4`
- **Three-Layer Oracle & Arc/SP MILP (`§5.4`, `Table 5.4`):** `make -C experiments/ba_vrp_benchmark exact-verify`
- **QOBLIB `55/55` SplitMix64Hash + Δ-Slack Ablation (`§5.3`):** `make -C experiments/ba_vrp_benchmark qoblib-xsh20`
- **Solomon `n = 100` (`§5.9.1`) & Multi-Depot `TestLarge30` (`§5.9.2`):** `make -C experiments/ba_vrp_benchmark fullspec-n100` and `python3 experiments/full_operational_vrp_benchmark/run_largescale_test30_benchmark.py`
- **Formal Proofs (`§5.4`):** `lean lean/BaVrpProofs.lean`
"""


def build_references_readme(commit_sha: str, files: list[tuple[Path, str]]) -> str:
    """Generate Folder 5 README clarifying shareable files vs. publisher-copyright DOIs."""
    listed = "\n".join(f"- `{arc_rel}`" for _, arc_rel in files)
    return f"""# Folder 5 — References List and Related Files (`BA-VRP` Midterm Bundle)

- **Locked Midterm Revision:** `main @ {commit_sha}`
- **Bibliography Size:** `40` verified references (`[1]`–`[40]`), `100%` synced 1-to-1 with the Midterm Thesis Report (`Folder 1`) via Single Source of Truth (`references.bib` → `references.md` & `literature_matrix.csv` → `literature_matrix.md`), with zero BibTeX/in-text citation mismatches.

## Included Shareable Files
{listed}

## Publisher Copyright & DOI Access Policy
Full-text copyrighted publisher PDFs (Elsevier, INFORMS, Springer, Taylor & Francis, Wiley, IEEE, etc.) are **intentionally excluded** from redistribution in this submission bundle in accordance with publisher copyright rules. Every one of the `40` references—including the three core VRP key studies (Sessomboon et al., 2025; Wang et al., 2023; Ghosh & Roy, 2023)—includes its verified official **DOI (`https://doi.org/...`)** or official institutional URL (e.g., FAO, VOV) inside `references.md`, `references.bib`, and `literature_matrix.md`.
"""


def scan_bytes_for_secrets(arcname: str, data: bytes) -> list[str]:
    """Check small text files for accidental credential/token leaks."""
    if len(data) > 2_000_000:
        return []
    if b"\x00" in data[:4096]:
        return []
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        return []
    hits: list[str] = []
    for pat in SECRET_CONTENT_PATTERNS:
        if pat.search(text):
            hits.append(f"Potential secret pattern `{pat.pattern}` found in `{arcname}`")
    return hits


def verify_midterm_zip(
    zip_path: Path,
    *,
    expected_student_id: str | None = "MLSIU24033",
    check_pdf_content: bool = True,
) -> ZipAuditReport:
    """Unpack ``zip_path`` into a clean temporary directory and enforce all Issue #59 gates."""
    errors: list[str] = []
    if not zip_path.is_file():
        return ZipAuditReport(
            passed=False,
            zip_path=zip_path,
            zip_bytes=0,
            zip_sha256="",
            errors=[f"ZIP file not found: {zip_path}"],
        )

    raw_bytes = zip_path.read_bytes()
    sha256 = hashlib.sha256(raw_bytes).hexdigest()
    folder_counts: dict[str, int] = {d: 0 for d in MIDTERM_SUBFOLDERS}
    folder_bytes: dict[str, int] = {d: 0 for d in MIDTERM_SUBFOLDERS}
    root_entries: set[str] = set()
    docx_arcnames: list[str] = []
    pdf_arcnames: list[str] = []

    with tempfile.TemporaryDirectory(prefix="midterm_verify_") as tmp:
        tmp_dir = Path(tmp)
        with zipfile.ZipFile(io.BytesIO(raw_bytes), "r") as zf:
            bad = zf.testzip()
            if bad is not None:
                errors.append(f"Corrupt ZIP member detected by CRC check: {bad}")

            for info in zf.infolist():
                arc = info.filename
                parts = [p for p in arc.split("/") if p]
                if not parts:
                    continue
                root_entries.add(parts[0])
                if parts[0] != "Midterm":
                    errors.append(f"Unexpected root entry outside Midterm/: {arc}")
                for seg in parts:
                    if seg in FORBIDDEN_EXACT_NAMES or seg in FORBIDDEN_PATH_PARTS or seg.startswith(FORBIDDEN_NAME_PREFIXES):
                        errors.append(f"Forbidden OS/cache/hidden entry inside ZIP: {arc}")
                if not info.is_dir():
                    if not is_clean_archive_relpath(arc):
                        errors.append(f"Forbidden build/cache/secret artifact inside ZIP: {arc}")
                    if len(parts) >= 2 and parts[1] in folder_counts:
                        folder_counts[parts[1]] += 1
                        folder_bytes[parts[1]] += info.file_size
                        if parts[1] == MIDTERM_SUBFOLDERS[0]:
                            if arc.lower().endswith(".docx"):
                                docx_arcnames.append(arc)
                            elif arc.lower().endswith(".pdf"):
                                pdf_arcnames.append(arc)
                    else:
                        errors.append(f"File placed outside the 5 allowed Midterm subfolders: {arc}")
                    member_bytes = zf.read(arc)
                    errors.extend(scan_bytes_for_secrets(arc, member_bytes))

            zf.extractall(tmp_dir)

        midterm_root = tmp_dir / "Midterm"
        if not midterm_root.is_dir():
            errors.append("Extracted archive missing top-level Midterm/ directory.")
        else:
            top_items = sorted(p.name for p in tmp_dir.iterdir())
            if top_items != ["Midterm"]:
                errors.append(f"Expected strictly ['Midterm'] at archive root, got {top_items}")
            for sub in MIDTERM_SUBFOLDERS:
                if not (midterm_root / sub).is_dir():
                    errors.append(f"Missing required folder after extraction: Midterm/{sub}/")
            extra_subdirs = sorted(p.name for p in midterm_root.iterdir() if p.name not in MIDTERM_SUBFOLDERS)
            if extra_subdirs:
                errors.append(f"Unexpected items directly under Midterm/: {extra_subdirs}")

        if len(docx_arcnames) != 1 or len(pdf_arcnames) != 1:
            errors.append(
                f"Folder 1 must contain exactly 1 DOCX and 1 PDF, found DOCX={docx_arcnames}, PDF={pdf_arcnames}"
            )
        else:
            docx_file = tmp_dir / docx_arcnames[0]
            pdf_file = tmp_dir / pdf_arcnames[0]
            try:
                with zipfile.ZipFile(docx_file, "r") as dzip:
                    if "word/document.xml" not in dzip.namelist():
                        errors.append(f"DOCX missing word/document.xml: {docx_arcnames[0]}")
                    elif expected_student_id:
                        xml_text = dzip.read("word/document.xml").decode("utf-8", errors="ignore")
                        if expected_student_id not in xml_text:
                            errors.append(f"DOCX missing expected student ID `{expected_student_id}`")
            except zipfile.BadZipFile:
                errors.append(f"Invalid DOCX archive: {docx_arcnames[0]}")

            pdf_pages: int | None = None
            pdf_producer: str | None = None
            bookmark_errors: int | None = None
            if check_pdf_content and fitz is not None:
                try:
                    doc = fitz.open(pdf_file)
                    pdf_pages = len(doc)
                    pdf_producer = str((doc.metadata or {}).get("producer", ""))
                    if "xelatex" in pdf_producer.lower():
                        errors.append(
                            f"Folder 1 PDF must be exported from Word (.docx), but producer is XeLaTeX ({pdf_producer})."
                        )
                    if pdf_pages <= 0:
                        errors.append("Folder 1 PDF has 0 pages.")
                    bookmark_errors = sum("Bookmark not defined" in p.get_text("text") for p in doc)
                    if bookmark_errors > 0:
                        errors.append(f"Folder 1 PDF has {bookmark_errors} 'Bookmark not defined' error(s).")
                    if expected_student_id:
                        head_text = "\n".join(doc[i].get_text("text") for i in range(min(3, pdf_pages)))
                        if expected_student_id not in head_text:
                            errors.append(f"Folder 1 PDF front cover missing student ID `{expected_student_id}`")
                except Exception as exc:  # pragma: no cover
                    errors.append(f"Failed opening PDF {pdf_arcnames[0]}: {exc}")
            elif check_pdf_content:
                header = pdf_file.read_bytes()[:8]
                if not header.startswith(b"%PDF-"):
                    errors.append(f"Folder 1 PDF has invalid PDF header: {header!r}")
            return ZipAuditReport(
                passed=not errors,
                zip_path=zip_path,
                zip_bytes=len(raw_bytes),
                zip_sha256=sha256,
                root_entries=sorted(root_entries),
                folder_file_counts=folder_counts,
                folder_bytes=folder_bytes,
                pdf_pages=pdf_pages if check_pdf_content else None,
                pdf_producer=pdf_producer if check_pdf_content else None,
                bookmark_errors=bookmark_errors if check_pdf_content else None,
                errors=errors,
            )

    return ZipAuditReport(
        passed=not errors,
        zip_path=zip_path,
        zip_bytes=len(raw_bytes),
        zip_sha256=sha256,
        root_entries=sorted(root_entries),
        folder_file_counts=folder_counts,
        folder_bytes=folder_bytes,
        errors=errors,
    )


def build_midterm_bundle(
    repo_root: Path,
    out_dir: Path,
    *,
    docx_path: Path,
    word_pdf_path: Path,
    proposal_ppt_path: Path | None = None,
    source_commit: str | None = None,
    zip_name: str | None = None,
    zip_out_path: Path | None = None,
    overwrite: bool = True,
) -> ZipAuditReport:
    """Assemble ``<out_dir>/Midterm/`` and the verified Midterm ZIP archive."""
    if not docx_path.is_file():
        raise FileNotFoundError(f"Missing Word DOCX file: {docx_path}")
    if not word_pdf_path.is_file():
        raise FileNotFoundError(f"Missing Word-exported PDF file: {word_pdf_path}")
    if proposal_ppt_path is not None and not proposal_ppt_path.is_file():
        raise FileNotFoundError(f"Missing Proposal PPT file: {proposal_ppt_path}")

    cover = load_cover_info(repo_root)
    commit_sha, remote_url = resolve_git_commit(repo_root, source_commit)
    slug = strip_accents_slug(cover.student) or "Student"
    final_zip_name = zip_name or f"Midterm_{cover.student_id}_{slug}.zip"
    if not final_zip_name.endswith(".zip"):
        final_zip_name += ".zip"

    from datetime import datetime, timezone

    exported_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    out_dir.mkdir(parents=True, exist_ok=True)
    midterm_dir = out_dir / "Midterm"
    zip_path = zip_out_path.resolve() if zip_out_path is not None else (out_dir / final_zip_name)
    zip_path.parent.mkdir(parents=True, exist_ok=True)

    if midterm_dir.exists():
        if not overwrite:
            raise FileExistsError(f"Target directory already exists: {midterm_dir}")
        shutil.rmtree(midterm_dir)
    if zip_path.exists() and not overwrite:
        raise FileExistsError(f"Target ZIP already exists: {zip_path}")

    for sub in MIDTERM_SUBFOLDERS:
        (midterm_dir / sub).mkdir(parents=True, exist_ok=True)

    # Curated file entries: list of (arcname_under_Midterm, source_path | bytes)
    curated: list[tuple[str, Path | bytes]] = []

    # 1. Thesis report (word and pdf)
    base_doc_name = f"BA_VRP_Master_Thesis_{cover.student_id}_{slug}"
    curated.append((f"{MIDTERM_SUBFOLDERS[0]}/{base_doc_name}.docx", docx_path))
    curated.append((f"{MIDTERM_SUBFOLDERS[0]}/{base_doc_name}.pdf", word_pdf_path))

    # 2. PPT slides used for proposal (empty if no repo PPT was supplied)
    if proposal_ppt_path is not None:
        curated.append((f"{MIDTERM_SUBFOLDERS[1]}/{proposal_ppt_path.name}", proposal_ppt_path))

    # 3. Database and result file
    data_items = collect_data_and_results_files(repo_root)
    db_readme = build_database_readme(commit_sha).encode("utf-8")
    curated.append((f"{MIDTERM_SUBFOLDERS[2]}/README.md", db_readme))
    for src, rel in data_items:
        curated.append((f"{MIDTERM_SUBFOLDERS[2]}/{rel}", src))

    # 4. Code
    code_items = collect_code_files(repo_root)
    code_guide = build_code_run_guide(commit_sha, remote_url, exported_at).encode("utf-8")
    provenance_json = json.dumps(
        {
            "issue": 59,
            "repository": remote_url,
            "locked_commit_sha": commit_sha,
            "bundled_at_utc": exported_at,
            "student": cover.student,
            "student_id": cover.student_id,
            "advisor": cover.advisor,
            "tracked_source_files": len(code_items),
        },
        indent=2,
        ensure_ascii=False,
    ).encode("utf-8")
    curated.append((f"{MIDTERM_SUBFOLDERS[3]}/MIDTERM_RUN_GUIDE.md", code_guide))
    curated.append((f"{MIDTERM_SUBFOLDERS[3]}/COMMIT_PROVENANCE.json", provenance_json))
    for src, rel in code_items:
        curated.append((f"{MIDTERM_SUBFOLDERS[3]}/{rel}", src))

    # 5. References list and related files
    ref_items = collect_reference_files(repo_root)
    ref_readme = build_references_readme(commit_sha, ref_items).encode("utf-8")
    curated.append((f"{MIDTERM_SUBFOLDERS[4]}/README.md", ref_readme))
    for src, rel in ref_items:
        curated.append((f"{MIDTERM_SUBFOLDERS[4]}/{rel}", src))

    # Materialize uncompressed Midterm/ directory cleanly on disk
    for rel_arc, payload in curated:
        dst = midterm_dir / rel_arc
        dst.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(payload, Path):
            shutil.copy2(payload, dst)
        else:
            dst.write_bytes(payload)
    # Keep Folder 2 visible in Git even when no repo PPTX is committed yet (excluded from ZIP)
    if proposal_ppt_path is None:
        (midterm_dir / MIDTERM_SUBFOLDERS[1] / ".gitkeep").write_bytes(b"")

    # Write ZIP directly from curated source bytes/paths so exFAT AppleDouble (`._*`) cannot leak in
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        zf.mkdir("Midterm/")
        for sub in MIDTERM_SUBFOLDERS:
            zf.mkdir(f"Midterm/{sub}/")
        for rel_arc, payload in curated:
            arcname = f"Midterm/{rel_arc}"
            if isinstance(payload, Path):
                zf.write(payload, arcname=arcname)
            else:
                zf.writestr(arcname, payload)

    return verify_midterm_zip(zip_path, expected_student_id=cover.student_id, check_pdf_content=True)


def render_markdown_report(report: ZipAuditReport, commit_sha: str) -> str:
    """Format a concise human-readable Markdown audit summary."""
    status = "PASS" if report.passed else "FAIL"
    lines = [
        "# Midterm Submission Package Verification Report (Issue #59)",
        "",
        f"- **Status:** **{status}**",
        f"- **Locked Source Revision:** `{commit_sha}`",
        f"- **ZIP Archive:** `{report.zip_path}` (`{report.zip_bytes / (1024 * 1024):.2f} MiB`, `{report.zip_bytes:,}` bytes)",
        f"- **SHA-256:** `{report.zip_sha256}`",
        f"- **Root Entries:** `{report.root_entries}`",
    ]
    if report.pdf_pages is not None:
        lines.append(
            f"- **Word-Exported PDF Check:** `{report.pdf_pages}` pages | producer: `{report.pdf_producer}` | `Bookmark not defined`: `{report.bookmark_errors}`"
        )
    lines.extend(["", "## 5-Folder Breakdown", "", "| Folder | Files | Uncompressed Size (MiB) |", "| :--- | ---: | ---: |"])
    for folder in MIDTERM_SUBFOLDERS:
        cnt = report.folder_file_counts.get(folder, 0)
        mb = report.folder_bytes.get(folder, 0) / (1024 * 1024)
        lines.append(f"| `Midterm/{folder}/` | {cnt} | {mb:.2f} |")
    if report.errors:
        lines.extend(["", "## Errors", *[f"- {err}" for err in report.errors]])
    return "\n".join(lines) + "\n"


def run_self_test() -> int:
    """Run synthetic self-tests validating packager & clean-room verifier invariants."""
    with tempfile.TemporaryDirectory(prefix="midterm_selftest_") as tmp:
        root = Path(tmp)
        fake_docx = root / "doc.docx"
        with zipfile.ZipFile(fake_docx, "w") as dz:
            dz.writestr("word/document.xml", "<w:t>Test MLSIU24033</w:t>")
        fake_pdf = root / "doc.pdf"
        fake_pdf.write_bytes(b"%PDF-1.4\n% synthetic test\n")

        valid_zip = root / "Midterm_MLSIU24033_Test.zip"
        with zipfile.ZipFile(valid_zip, "w", zipfile.ZIP_DEFLATED) as zf:
            zf.mkdir("Midterm/")
            for sub in MIDTERM_SUBFOLDERS:
                zf.mkdir(f"Midterm/{sub}/")
            zf.write(fake_docx, "Midterm/1. Thesis report (word and pdf)/thesis.docx")
            zf.write(fake_pdf, "Midterm/1. Thesis report (word and pdf)/thesis.pdf")
            zf.writestr("Midterm/3. Database and result file/README.md", "# ok\n")
            zf.writestr("Midterm/4. Code/main.py", "print('ok')\n")
            zf.writestr("Midterm/5. References list and related files/references.md", "# refs\n")

        rep_ok = verify_midterm_zip(valid_zip, expected_student_id="MLSIU24033", check_pdf_content=False)
        assert rep_ok.passed, f"Expected valid ZIP to pass, got {rep_ok.errors}"

        # Assertion 2: missing Folder 2 fails
        missing_dir_zip = root / "missing_dir.zip"
        with zipfile.ZipFile(missing_dir_zip, "w", zipfile.ZIP_DEFLATED) as zf:
            zf.mkdir("Midterm/")
            for sub in (MIDTERM_SUBFOLDERS[0], MIDTERM_SUBFOLDERS[2], MIDTERM_SUBFOLDERS[3], MIDTERM_SUBFOLDERS[4]):
                zf.mkdir(f"Midterm/{sub}/")
            zf.write(fake_docx, "Midterm/1. Thesis report (word and pdf)/thesis.docx")
            zf.write(fake_pdf, "Midterm/1. Thesis report (word and pdf)/thesis.pdf")
        assert not verify_midterm_zip(missing_dir_zip, check_pdf_content=False).passed

        # Assertion 3: OS junk (.DS_Store, __MACOSX, ._*) fails
        for junk_name in ("Midterm/.DS_Store", "__MACOSX/foo", "Midterm/4. Code/._main.py"):
            bad_zip = root / "bad_junk.zip"
            with zipfile.ZipFile(bad_zip, "w", zipfile.ZIP_DEFLATED) as zf:
                zf.mkdir("Midterm/")
                for sub in MIDTERM_SUBFOLDERS:
                    zf.mkdir(f"Midterm/{sub}/")
                zf.write(fake_docx, "Midterm/1. Thesis report (word and pdf)/thesis.docx")
                zf.write(fake_pdf, "Midterm/1. Thesis report (word and pdf)/thesis.pdf")
                zf.writestr(junk_name, "junk")
            assert not verify_midterm_zip(bad_zip, check_pdf_content=False).passed, f"Should fail on {junk_name}"

        # Assertion 4: binary / env / token leak fails
        for bad_path, content in (
            ("Midterm/4. Code/.env", b"KEY=123"),
            ("Midterm/4. Code/libtest.so", b"ELF"),
            ("Midterm/4. Code/token.py", b"tok = 'ghp_" + b"A" * 24 + b"'"),
        ):
            bad_zip = root / "bad_sec.zip"
            with zipfile.ZipFile(bad_zip, "w", zipfile.ZIP_DEFLATED) as zf:
                zf.mkdir("Midterm/")
                for sub in MIDTERM_SUBFOLDERS:
                    zf.mkdir(f"Midterm/{sub}/")
                zf.write(fake_docx, "Midterm/1. Thesis report (word and pdf)/thesis.docx")
                zf.write(fake_pdf, "Midterm/1. Thesis report (word and pdf)/thesis.pdf")
                zf.writestr(bad_path, content)
            assert not verify_midterm_zip(bad_zip, check_pdf_content=False).passed, f"Should fail on {bad_path}"

        # Assertion 5: is_clean_archive_relpath filters AppleDouble / compiled / .env
        assert is_clean_archive_relpath("experiments/run.py")
        assert not is_clean_archive_relpath("experiments/__pycache__/run.cpython-314.pyc")
        assert not is_clean_archive_relpath("experiments/._run.py")
        assert not is_clean_archive_relpath("experiments/bavrp_profile_bin")
        assert not is_clean_archive_relpath("experiments/.env.local")

    print("SELF-TEST PASSED: 9/9 Midterm ZIP packaging and clean-room assertions succeeded.")
    return 0


def parse_args() -> argparse.Namespace:
    default_root = Path(__file__).resolve().parents[1]
    parser = argparse.ArgumentParser(description="Package and verify the 5-folder IEM-IU Midterm ZIP archive (Issue #59).")
    parser.add_argument("--repo-root", type=Path, default=default_root, help="Path to ba-vrp repository root")
    parser.add_argument("--out-dir", type=Path, default=None, help="Output directory where Midterm/ and *.zip are created")
    parser.add_argument("--docx", type=Path, default=None, help="Word .docx path (default doc/thesis/output/BA_VRP_Master_Thesis.docx)")
    parser.add_argument(
        "--word-pdf",
        type=Path,
        default=None,
        help="Word-exported .pdf path (default doc/thesis/output/BA_VRP_Master_Thesis_IU_Word.pdf)",
    )
    parser.add_argument("--proposal-ppt", type=Path, default=None, help="Optional proposal PPT/PPTX slide file for Folder 2")
    parser.add_argument("--source-commit", type=str, default=None, help="Override recorded Git commit SHA")
    parser.add_argument("--zip-name", type=str, default=None, help="Override ZIP filename (default Midterm_<ID>_<Slug>.zip)")
    parser.add_argument("--zip-out", type=Path, default=None, help="Explicit output path for the .zip archive (outside repo)")
    parser.add_argument("--report-out", type=Path, default=None, help="Optional Markdown verification report output path")
    parser.add_argument("--verify-zip", type=Path, default=None, help="Verify an existing Midterm ZIP archive and exit")
    parser.add_argument("--self-test", action="store_true", help="Run synthetic unit tests and exit")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    if args.self_test:
        return run_self_test()

    if args.verify_zip is not None:
        report = verify_midterm_zip(args.verify_zip)
        md = render_markdown_report(report, args.source_commit or "N/A")
        print(md)
        return 0 if report.passed else 1

    repo_root = args.repo_root.resolve()
    out_dir = (args.out_dir or repo_root).resolve()
    docx_path = (args.docx or (repo_root / "doc/thesis/output/BA_VRP_Master_Thesis.docx")).resolve()
    word_pdf_path = (args.word_pdf or (repo_root / "doc/thesis/output/BA_VRP_Master_Thesis_IU_Word.pdf")).resolve()
    proposal_ppt = args.proposal_ppt.resolve() if args.proposal_ppt else None
    commit_sha, _ = resolve_git_commit(repo_root, args.source_commit)

    report = build_midterm_bundle(
        repo_root,
        out_dir,
        docx_path=docx_path,
        word_pdf_path=word_pdf_path,
        proposal_ppt_path=proposal_ppt,
        source_commit=commit_sha,
        zip_name=args.zip_name,
        zip_out_path=args.zip_out,
    )
    md = render_markdown_report(report, commit_sha)
    if args.report_out is not None:
        args.report_out.parent.mkdir(parents=True, exist_ok=True)
        args.report_out.write_text(md, encoding="utf-8")
    print(md)
    return 0 if report.passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
