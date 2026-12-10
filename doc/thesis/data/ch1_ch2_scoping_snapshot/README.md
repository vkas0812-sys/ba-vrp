# Chapter 1–2 PRISMA Scoping Data Snapshot (`ch1_ch2_scoping_snapshot/`)

Self-contained snapshot extracted from the companion systematic review repository `vkas0812-sys/ba-routing-review` (PRISMA 2020 Wave-2 corpus, `n = 87` included / `n = 83` primary studies) so that [`doc/thesis/scripts/generate_ch1_ch2_figures.py`](../../scripts/generate_ch1_ch2_figures.py) regenerates all Chapter 1 and Chapter 2 figures deterministically with zero external repository dependency:

- `table_temporal_trends.csv` (`Figure 1.1`): Annual publication counts (`2005–2026`, `n = 87`) across streams.
- `table_geography_commodity.csv` (`Figure 1.3`): Regional distribution (`n = 87`) across streams.
- `prisma_summary.json` (`Figure 2.1`): Audited PRISMA 2020 screening counts (`225 → 207 → 87`).
- `core_feed_vrp_deep_matrix.csv` (`Figure 2.3`): 13 core animal- and fish-feed VRP studies (`2017–2026`).
- `wave2_primary_coded_83.csv` (`Figure 2.4`): Harmonized 4-axis `(D, N, O, U)` and solver-paradigm coding across all `83` primary studies (`65` OR optimization + `18` veterinary epidemiology/C&D).

Regenerate all 7 figures from repository root with:

```bash
python3 doc/thesis/scripts/generate_ch1_ch2_figures.py
```
