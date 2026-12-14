# Evolutionary Heuristic Design Report (`15 Train / 10 Val`, Zero Test Leakage)

- **Selected Champion:** `Evo-G3-Cross` $\to$ frozen as `ALNS-Evolved-9C`
- **Validation Split (`10` unseen instances):** Baseline HV `0.23843` $\to$ Evolved HV `0.24584` (`+3.11%`)
- **Validation Best Cost:** `1190.4` $\to$ `1192.0` | **Min $\Omega_{\text{late}}$:** `26.79` $\to$ `23.08`
- **Total evolution wall time:** `102.3 s`

## Validation Leaderboard (`M = 10`, 100% Validator Verified)

| Candidate | Val Mean Norm HV | Val Best Cost | Val Min Omega_late | Mean Time (s) |
|:---|---:|---:|---:|---:|
| `Evo-G3-Cross` | 0.24584 | 1192.0 | 23.08 | 0.756 |
| `Evo-G3-Mut1` | 0.24305 | 1191.0 | 25.52 | 0.813 |
| `ALNS-Base-9C` | 0.23843 | 1190.4 | 26.79 | 0.847 |
| `Evo-G2-Mut2` | 0.23806 | 1217.9 | 24.07 | 0.799 |
