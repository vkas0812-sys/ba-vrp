# 3-Layer Citation & Bibliography Audit Report

- **Audit Date:** 2026-12-01 (SSOT standardization updated 2026-12-02)  
- **Audited Scope:** `doc/references/` (`references.bib` + `literature_matrix.csv` SSOT → auto-generated `references.md` & `literature_matrix.md`, `notes/`, 33 unique `<citekey>.pdf` files in `pdfs/`, and 5 `@online`/URL sources)  
- **Skill Used:** `citation-verification` (patched LaTeX diacritics + Crossref subtitle/co-author verification + Retraction Watch + local PDF PyMuPDF text & SHA-256 check + ARIS 3-layer context protocol)

---

## 1. Executive Summary

| Audit Layer | Scope Checked | Initial Status | Post-Fix & SSOT Status |
|---|---|---|---|
| **Layer 0 — SSOT Generated Views** | `references.bib` + `literature_matrix.csv` → `references.md` & `literature_matrix.md` | 4 manual drifting Markdown lists + 2 split PDF folders + duplicate `[19]` PDF | **Single Source of Truth**: deterministic `build_ref_views.py --check` enforced in CI; **33 unique `<citekey>.pdf` files** (`0` SHA-256 duplicates) |
| **Layer 1 — Existence & Retraction** | 50 DOI works (`[1]`–`[47]` + Fuzzy Key Pack `[48]`–`[55]`) + 5 URL/OA works | 41/42 initial DOIs matched; **1 Chimera DOI (`[39]`)**; **0 retractions** | **55/55 verified real & non-retracted** (50/50 DOIs + 5/5 URLs/PDFs) |
| **Layer 2 — Metadata, PDFs & Cross-File Sync** | `.bib` ↔ `.csv` ↔ `.md` ↔ 33 unique `<citekey>.pdf` files | **7 metadata/sync issues** in initial 47-entry import | **0 errors, 0 sync mismatches, 0 duplicate PDFs across all 55 entries**; enforced automatically by `.github/workflows/audit-references.yml` |
| **Layer 3 — Claim-Context Appropriateness** | 37 active/key citations + 18 supporting entries | Claims scoped; added 8 Fuzzy/Neutrosophic LRP & $\alpha$-cut foundations (`[48]`–`[55]`) | **All active & core fuzzy citations `SUPPORTS`** |

---

## 2. Issues Identified & Fixed in This PR

### Critical Fix (Layer 1 & 2)
1. **`[39] nagy2007location` — Chimera DOI Fixed (`references.bib`, `references.md`)**
   - **Before:** `10.1016/j.ejor.2006.04.013` — resolved to an unrelated article (*Zhou & Wang, 2007, "Optimal production and shipment models for a single-vendor–single-buyer integrated system", EJOR 180(1), 309–328*).
   - **After:** `10.1016/j.ejor.2006.04.004` — verified against Crossref as *Nagy, G., & Salhi, S. (2007), "Location-routing: Issues, models and methods", European Journal of Operational Research, 177(2), 649–672*.

### Author, Co-Author & Metadata Fixes (Layer 2)
2. **`[7] martinez2025truck` — First-Author Name Unified to Published Version of Record (`references.bib`, `working_bibliography.md`, `bio_vrp_references.md`)**
   - Verified on page 1 of `01_VRP_paper/07_Truck cleaning and disinfection...pdf` and Crossref (`10.1016/j.prevetmed.2025.106539`): the published author list is **Natalia Martinez, Cesar A. Corzo, Gustavo Machado, Abel B. Ekiri, Inaki Deza-Cruz, Joaquin M. Prada** (`Martinez et al., 2025`), matching `references.md` (`[7]`). Updated `Martínez Muñoz` occurrences in `references.bib`, `working_bibliography.md`, and `bio_vrp_references.md` for consistency.
   - *Action note for manuscript chapters:* When syncing `chapters/` from Drive, ensure in-text citations of `[7]` also read `Martinez et al. (2025)`.
3. **`[2] galvis2025mitigating` — Co-Author Order Fixed (`working_bibliography.md`)**
   - Verified on page 1 of `01_VRP_paper/02_Mitigating between-farm disease transmission...pdf` and Crossref (`10.1016/j.prevetmed.2025.106650`): the published order is **Galvis, J. A., Corzo, C. A., & Machado, G. (2025)** (already correct in `references.bib` and `references.md`). Fixed `Galvis, Machado, & Corzo (2025)` → `Galvis, Corzo, & Machado (2025)` in `working_bibliography.md`.
4. **`[28] govindan2024biobjective` — Compound Surname Restored & Algorithm Verified (`references.bib`, `references.md`, `bio_vrp_references.md`, `benchmark_key_papers_LRP_fuzzy_2026-11-09.md`)**
   - Verified from `01_VRP_paper/28_Healthcare_waste_LRP_logistics4.0.pdf` and Crossref (`10.1016/j.ijpe.2024.109342`): 2nd author is **Fereshteh Sadeghi Naieni Fard** (`Naieni Fard, F. S.`, previously truncated to `Fard, F. S. N.`).
   - Verified the solution method directly from the local PDF abstract & Section 4 (previously marked *"Not verified"* in `benchmark_key_papers_LRP_fuzzy_2026-11-09.md` row `a2`): **integrated lexicographic + Torabi–Hassini (TH) multi-objective method**, validated on 7 hospitals in Karaj, Iran.
5. **`[31] dee2018survival` — Restored 2 Omitted Co-Authors in BibTeX (`references.bib`)**
   - Crossref (`10.1371/journal.pone.0194509`) lists 22 authors. While `references.md` rightly applies APA 7th's 21+-author ellipsis (`19 authors, … Diel, D. G.`), `references.bib` had omitted authors #20 and #21 (**Eric Nelson** and **Paul Sundberg**). Restored `Nelson, E. and Sundberg, P.` in `references.bib`.
6. **`[41] toth2014vehicle` — Added Missing `isbn` (`references.bib`)**
   - Added `isbn = {978-1-61197-358-7}` for SIAM's *Vehicle Routing: Problems, Methods, and Applications (2nd ed.)*.

### Cross-File Key & Link Portability Fixes (Layer 2)
7. **`working_bibliography.md` & `bio_vrp_references.md` — Fixed 5 Stale BibTeX Keys and 5 Non-Portable `file:///` Links**
   - Replaced local macOS paths (`file:///Volumes/VKAS_SSD/...`) with portable relative Markdown links.
   - Aligned 5 `Matched Document Key` entries in `working_bibliography.md` with `references.bib`:
     - `abdelbasset2019topsis` → `abdelbasset2019approach`
     - `duan2025cvar` → `duan2025understanding`
     - `gu2024survey` → `gu2024vehicle`
     - `pourmohammadi2023hub` → `pourmohammadi2023solving`
     - `wang2010svns` → `wang2010single`

---

## 3. Verified Non-Issues & Special Verification Notes

- **`[23] bharambe2026efficient` (`Shingade, S., & Shingade, S.`)**: Confirmed genuine on page 1 of `01_VRP_paper/23_Cluster_route_optimization_agriculture.pdf` and Crossref — the 4th and 5th authors are **Sandip Shingade** and **Sushila Shingade** (distinct authors sharing surname and first initial).
- **`[30] sessomboon2025multi` (`30_Multi_depot_VRP_backhaul_animal_feed.pdf`)**: PDF has rasterized pages without an embedded OCR text stream; visually inspected pages 1–20 and confirmed exact match (*Journal of Industrial and Production Engineering*, 2025, 42(4), 349–368, `10.1080/21681015.2024.2405113`).
- **5 DOI-less Online / Repository Entries (`[32]`, `[33]`, `[36]`, `[37]`, `[47]`)**:
  - `[32] fao2026asf` & `[33] fao2026empres`: Live HTTP 200 on `fao.org`, matching titles.
  - `[36] vov2026vaccination` (Feb 27, 2026, `post1271650.vov`) & `[37] vov2026culling` (Apr 14, 2026, `post1283801.vov`): Verified against `english.vov.vn` (225 ASF outbreaks in 23 provinces, nearly 38,000 animals dead/culled, border vehicle disinfection; 113 pigs culled in Can Tho).
  - `[47] wang2010single`: Live HTTP 200 at `https://fs.unm.edu/SingleValuedNeutrosophicSets.pdf` and verified against `pdfs/47_Wang_Smarandache_2010_SVNS.pdf`.
- **Uncited Reserve Entries (Advisory Only)**: `[43] zandieh2023comprehensive` and `[45] simic2023sustainable` (plus supporting pool items among `[1]`–`[37]` not directly cited in Chapters 1–2) are valid, verified works; prune or cite before final thesis defense per IEM guidelines.
