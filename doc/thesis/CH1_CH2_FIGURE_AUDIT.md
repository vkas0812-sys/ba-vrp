# AI Agent Figure-Pruning & Audit Record — Chapters 1 & 2 (`F01`–`F20` $\to$ `8` Final Figures)

> **Status:** **AUDITED & PRUNED (`20 → 8` figures)** — Completed under the 7-criterion (`P1`–`P7`) and 4-overlap-cluster (`A`–`D`) protocol below, with subjective radar `F12` replaced by an objective binary `Table 2.2` capability matrix (`Figure 2.5`).  
> **Final Active Density:** **3 figures in Chapter 1** (`Figure 1.1`–`1.3`) + **5 figures in Chapter 2** (`Figure 2.1`–`2.5`) = **8 figures total**, regenerated standalone from [`data/ch1_ch2_scoping_snapshot/`](data/ch1_ch2_scoping_snapshot/README.md) via [`scripts/generate_ch1_ch2_figures.py`](scripts/generate_ch1_ch2_figures.py).

---

## 1. Seven-Criterion Pruning Rubric (`P1`–`P7`)

| Criterion | Audit Question | Finalized Gate Requirement |
| :---: | :--- | :--- |
| **`P1` Non-Redundancy** | Does the figure add visual insight not already duplicated by prose, `Table 2.1`, `Table 2.2`, or a sibling figure? | Max 1–2 per Overlap Cluster (`A`–`D`); `F11` dropped; subjective `F12` radar replaced by objective `Fig. 2.5` capability matrix. |
| **`P2` IEM-IU Proportion** | Does it preserve Master's thesis balance without turning Ch. 1–2 into a bibliometric review paper? | Pure bibliometric slices (`F13`, `F14`, `F15`, `F16`) dropped. |
| **`P3` Fixed-Station Scope (`R4.6` / `G1`)** | Is Fixed-Station `BA-VRP` ($y_w = \bar{y}_w$, `N3`) strictly centered without `LRP` leakage? | `N4–N5` hatched out-of-scope in `Fig. 2.4`; `LRP`-labeled `F16` dropped. |
| **`P4` SSOT Cohesion & Reproducibility (`G2` / `G7`)** | Do `n = 87/83` scoping figures bridge cleanly to `40` `references.bib` entries, and run standalone? | `Fig. 2.1` bridges `87 → 40 → 14 → 3`; CSV/JSON snapshot stored locally (`83/83` sums verified). |
| **`P5` Defense Preemption (`G1`–`G7`)** | Does each retained figure directly neutralize likely committee critiques? | Kept figures answer ASF urgency (`1.1`, `1.2`), VN context (`1.3`), corpus provenance (`2.1`), math soundness (`2.2`), feed-VRP void (`2.3`), and 4-axis gap (`2.4`). |
| **`P6` Chapter Placement Fit** | Is Ch. 1 or Ch. 2 the optimal chapter, or should formulation/scale diagrams belong in Ch. 3–4? | `F05` (`ρ` trajectory) & `F07` (scale spine) deferred from Ch. 1 (`P6`). |
| **`P7` A4 Print Legibility (`14.5 cm` / `0.92\linewidth`)** | Are all labels crisp and non-overlapping inside `BA_VRP_Master_Thesis.{docx,pdf}`? | All 8 PNGs verified at `300 dpi` with zero clipping or text collisions. |

---

## 2. Completed 20-Row Candidate Audit Scorecard (`F01`–`F20`)

| ID | Original Slot | Cluster | Final Verdict | Final Thesis Slot & Path | Audit Rationale (`P1`–`P7`) & Applied Fixes |
| :---: | :---: | :---: | :---: | :--- | :--- |
| **`F01`** | `Fig. 1.1` | A | **`KEEP`** | **`Fig. 1.1`** (`01_introduction/figures/fig_1_1_asf_publication_surge.png`) | Strong *Fact & Figure* ASF `6.93×` inflection (`P5`, `P7`). Fixed legend order (`Stream 1 → 2 → 3 → 4`), removed staging ID/internal path, wired to local snapshot (`[C2, C3, m2]`). |
| **`F02`** | `Fig. 1.2` | C | **`KEEP`** | **`Fig. 1.2`** (`01_introduction/figures/fig_1_2_asf_catastrophe_chain_and_conflict.png`) | Visualizes `100%` culling chain + `FAO/VOV 2026` + cost–risk Pareto conflict (`P5`). Fixed `(VOV, 2026a)` box overflow and upgraded ASCII symbols to mathtext (`[C3, M3]`). |
| **`F03`** | `Fig. 1.3` | D | **`KEEP`** | **`Fig. 1.3`** (`01_introduction/figures/fig_1_3_vietnam_3f_smallholder_vs_western.png`) | High local Viet Nam `3F`–smallholder justification for IEM-IU (`P5`); replaces `F14`. Upgraded mathtext and header padding (`[C2, C3, M3]`). |
| **`F04`** | `Fig. 1.4` | A | **`DROP`** | — | Redundant with `Fig. 2.4` (`P1`) and risked visual confusion between the `1` `D4` OR bar slice and `0/65 OR D3`. |
| **`F05`** | `Fig. 1.5` | C | **`MOVE-DEFERRED`** | — | Mathematically clear $\rho(t)$ plot, but premature for Ch. 1 (`P6`) and used illustrative `g·Sus = 0.85` rather than `Table 4.4` (`F1` `0.150`). Deferred from Ch. 1–2. |
| **`F06`** | `Fig. 1.6` | D | **`DROP`** | — | Overlapped Ch. 3 `Fig. 3.1` (`P1`), contained internal `R4.1/R4.6` labels (`[C3]`), and conflicted with `n <= 55` Ch. 1 scope (`[M1]`). |
| **`F07`** | `Fig. 1.7` | C | **`MOVE-DEFERRED`** | — | Solver scale roadmap fits Ch. 3.2.4 better than Ch. 1 (`P6`) and conflicted with `n <= 55` scope on `main` (`[M1]`). |
| **`F08`** | `Fig. 2.1` | D | **`KEEP`** | **`Fig. 2.1`** (`02_related_works/figures/fig_2_1_prisma_2020_funnel.png`) | Essential bridge (`P4`) reconciling `225 → 207 → 87` PRISMA corpus with `40` SSOT refs, `14` `Table 2.1` rows, and `3` `Table 2.2` key papers. |
| **`F13`** | `Fig. 2.2` | D | **`DROP`** | — | Secondary diagnostic chart (`P2`); `65.0%` recency is already verified by `FMT-BIB-RECENCY` and prose (`P7` text collision). |
| **`F19`** | `Fig. 2.3` | C | **`KEEP`** | **`Fig. 2.2`** (`02_related_works/figures/fig_2_2_formal_pitfalls_counterexamples.png`) | Sharp counterexamples for `Min-Sum`, green-farm washing, and $\alpha$-cut reversal (`P5`, `P7`). Removed `(ba-routing-review)` from suptitle and upgraded mathtext (`[C3]`). |
| **`F10`** | `Fig. 2.4` | B | **`KEEP`** | **`Fig. 2.3`** (`02_related_works/figures/fig_2_3_core_feed_vrp_feature_matrix.png`) | Proves `0/13` prior feed VRPs model C&D, `D3`, `O2`, or `U2` (`P5`). Reconciled `MC / MP` (`Sessomboon 2025` with `Table 2.1`) and set `BA-VRP` `Static D1 Order` to `–` (`[C2, C3, M2]`). |
| **`F14`** | `Fig. 2.5` | A | **`DROP`** | — | Redundant with `Fig. 1.3(b)` (`P1`, `P2`). |
| **`F15`** | `Fig. 2.6` | A | **`DROP`** | — | Pure journal bibliometrics (`P2`); low incremental defense value for an OR routing thesis. |
| **`F16`** | `Fig. 2.7` | A | **`DROP`** | — | Dense A4 scatter (`P7`), review-paper bloat (`P2`), and prominent `LRP` annotation (`P3`). |
| **`F17`** | `Fig. 2.8` | C | **`DROP`** | — | Redundant with `Fig. 2.4(b)` (`P1`). |
| **`F18`** | `Fig. 2.9` | C | **`DROP`** | — | Redundant with `Fig. 2.4(c)` (`P1`), `Fig. 2.2(c)`, and Ch. 4 `Fig. 4.3`. |
| **`F09`** | `Fig. 2.10` | B | **`KEEP`** | **`Fig. 2.4`** (`02_related_works/figures/fig_2_4_four_axis_gap_heatmap_bavrp.png`) | Flagship 4-axis gap proof for Fixed-Station `BA-VRP` (`N3`, `N4–N5` hatched out-of-scope). Fixed `79 → 83` bug in Panel `(b)` (`assert tot.sum() == 83`) and repositioned `Wang '23` badge (`[C1, C2, C3, M3]`). |
| **`F11`** | `Fig. 2.11` | B | **`DROP`** | — | Duplicated `Table 2.1` directly above it (`P1`) and misclassified `Raba`/`Foroutan` on combined `Biosec. & C&D Mem.` (`[M2]`). |
| **`F12`** | `Fig. 2.12` | B | **`REPLACED`** | **`Fig. 2.5`** (`02_related_works/figures/fig_2_5_key_papers_feature_matrix.png`) | Dropped subjective `0–3` (`24.0/24`) radar (`P5`, `P7`) and replaced with an objective `Figure 2.3`-style binary capability matrix directly from `Table 2.2`, separating isolated single-pillar capabilities (`1/3`–`2/3`) from the `0/3` emergent `BA-VRP` mathematical/solver core. |
| **`F20`** | `Fig. 2.13` | B | **`DROP`** | — | Duplicated `Fig. 2.4` (`P1`) with narrow alluvial columns causing A4 label overflow (`P7`). |

---

## 3. Re-Verification Checklist (Whenever Editing Any Ch. 1–2 Figure)

```bash
python3 doc/thesis/scripts/generate_ch1_ch2_figures.py
python3 doc/thesis/scripts/build_thesis.py --check
make -C doc/thesis all   # or build_thesis.py --no-pdf when XeLaTeX is absent
python3 .agents/skills/iem-thesis-rubric-audit/scripts/audit_thesis_rubric.py --thesis-dir doc/thesis --referee --strict
python3 scripts/verify_consistency.py --strict
```
