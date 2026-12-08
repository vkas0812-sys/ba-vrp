# Top-Journal OR / VRP Peer-Review & Referee Protocol

> **Target Venues:** *Transportation Science* (INFORMS), *Operations Research*, *European Journal of Operational Research (EJOR)*, *Computers & Operations Research (COR)*, *Transportation Research Part B/C/E*, *INFORMS Journal on Computing*, and *Expert Systems with Applications (ESWA)*.
>
> **Design Lineage:** Synthesizes the highest-signal patterns verified across four open-source skill families while eliminating biomedical/APA-7.0 friction and multi-call orchestration bloat:
> 1. Evidence-bounded prose, anti-quota discipline & citation pruning (`jam-cc/paper-review.skill`)
> 2. Adversarial Devil's Advocate, Frame-Lock detection & cross-table feasibility audits (`Imbad0202/academic-research-skills`)
> 3. Claim–Evidence alignment, reproducibility honesty & Author-vs-Editor channel separation (`K-Dense-AI/claude-scientific-skills`)
> 4. Deep OR/VRP technical gates: MILP tightness, ESPPRC/Column-Generation soundness & statistical benchmarking (`hajibabaie/combinatorial-optimization-skills`)

---

## 1. Epistemic Ground Rules (Mandatory Before Writing Any Comment)

1. **Evidence-Bounded Chain:** Every `Critical` or `Major` comment MUST follow:
   `Location (file:line / Eq. / Table) → Observation → Technical Criterion / Evidence → Why It Matters → Concrete Requested Action`.
2. **Anti-Quota Discipline:** Never invent weaknesses to hit a minimum count. Clearly distinguish a **demonstrated flaw** (e.g., infeasible instance, inconsistent formula, unfair compute budget) from a **missing explanation** (e.g., unreported solver version or omitted ablation).
3. **Verification Honesty:** Explicitly declare which artifacts (source code, benchmark CSVs, Lean 4 proofs, figures) were locally inspected vs. unavailable. Never claim independent reproduction of code/proofs not executed.
4. **No Hallucinated Citations or Scores:** Never fabricate external papers or venue numeric bands when no venue scoring rubric is supplied.
5. **Fixed-Station Scope Awareness (`BA-VRP`):** Do not penalize this manuscript for excluding endogenous facility opening ($y_w \in \{0, 1\}$, $f_w y_w$), which is intentionally bounded out as Companion Paper 2 (`BA-LRP`); instead, audit whether the Fixed-Station boundary ($y_w = \bar{y}$) is strictly upheld without silent leakage or overclaiming.

---

## 2. Three-Phase Top-Journal Referee Workflow

### Phase 0 — Deterministic OR/VRP Pre-Flight (`--referee`)

Before qualitative reading, run the deterministic 25-gate script (20 IEM gates + 5 OR/VRP Referee gates):

```bash
python3 .agents/skills/iem-thesis-rubric-audit/scripts/audit_thesis_rubric.py \
  --thesis-dir doc/thesis --referee
```

Inspect every `REF-*` flag first:
- `REF-DATA-FEASIBILITY`: Cross-checks canonical `Tables 4.1–4.3` for hard infeasibility (e.g., `V_small` farm demand exceeding small-truck capacity under non-split delivery `Eq. 4.12`).
- `REF-THEOREM-BOUNDS`: Cross-checks every cited `Theorem <N>` in the manuscript against actual theorem counts in `lean/BaVrpProofs.lean`.
- `REF-FORMULATION-TIGHTNESS`: Checks global `M_big` vs. tight per-arc bounds, unlinearized bilinear risk-arc products, missing symmetry-breaking constraints on identical vehicles/trips, missing backhaul running-load equations, and undefined equation symbols.
- `REF-BENCHMARK-FAIRNESS`: Checks hardware/solver provenance (CPU, RAM, OS, solver versions), concurrent worker timing contention (`--workers`), `> 10x` runtime budget asymmetry against baselines (`Table 5.6`), multi-seed variance reporting, and multiple-comparison corrections (`Holm` / `Bonferroni` / `Nemenyi`).
- `REF-CROSS-TABLE-SYNC`: Checks internal formula and numeric consistency across chapters (`Eq. 4.3` $g_j$ vs. static $g_i$, `Eq. 4.5` $R_{uw}=0$ vs. worked example, `Table 5.7` vs. `Table 5.9`).

---

### Phase 1 — Two-Seat Peer-Blind Critique

Run two sharply separated perspectives (no cross-contamination until Phase 2):

#### Seat A — OR / VRP Mathematical & Computational Referee

Audit five technical axes expected by *EJOR / Transportation Science / COR* referees:

1. **Formulation Validity & Polyhedral Tightness:**
   - Are all sets, indices, parameters, and variables defined before use (no orphan symbols like $\Omega_{\max}$ or $C_{\max}^{\text{cross}}$)?
   - Are Big-$M$ constants tightened per arc/vehicle (e.g., $M_{ij} = \max(0, b_i + \tau_i + t_{ij} - a_j)$) rather than a loose global `M_big`?
   - Are bilinear products (e.g., $R_{ij}(\rho_i^m)\cdot x_{ij}^m$) explicitly linearized or relegated strictly to path-based pricing?
   - Are identical trucks/trip slots protected by **symmetry-breaking constraints** before claiming compact arc-flow MIPs suffer poor LP gaps?
   - Do canonical instance tables (`Tables 4.1–4.3`) admit a feasible non-split solution under all stated constraints (including `Backhaul` running loads $[0, Q]$)?
2. **Exact Pricing, Decomposition & Matheuristic Integrity:**
   - **ESPPRC Dominance:** Does continuous nonlinear state $\rho \in [0, 1]$ and completion-slack time clamping ($t_{\text{eff}} = 0$) provably preserve exact label dominance under time windows and wash capacities?
   - **Non-Robust Cuts (Subset-Row / Rank-1):** If 3-farm Subset-Row cuts are claimed, how are their non-robust dual multipliers tracked in pricing? Flag any claim of *"zero-state SR cuts"* inside beam/ESPPRC pricing unless clarified as post-hoc pool/RMP cuts or proven valid.
   - **Price-and-Branch Transparency:** For heuristic integerization (`A2-Beam-VRP`), verify reporting of LP/Lagrangian lower bounds, dual stabilization (for degenerate equality partitioning `== 1`), master-vs-pricing runtime split, beam-width hyperparameters, and **component ablations** (split seeding vs. beam pricing vs. SR cuts).
3. **Bi-Objective Optimization Rigor:**
   - Are weakly dominated $\varepsilon$-constraint points provably eliminated?
   - Is Hypervolume normalization (reference/ideal/nadir points) explicitly defined so rankings are invariant to arbitrary bounding boxes?
   - Are exactness claims bounded accurately by tested sizes (never claim $n \le 18$ if $n=18$ is untested and $n=20$ fails `0/20`)?
4. **Computational Good Laboratory Practice (INFORMS / Kendall / Bartz-Beielstein):**
   - **Equal Compute & Tuning Budgets:** Flag any quality comparison where the proposed method runs `> 10x` longer than competing heuristics (`NSGA2-VRP`, `Wang2023-A3`) without equal-time controls or modern VRP baselines (e.g., ALNS / HGS-PyVRP).
   - **Timing Isolation & Reproducibility:** Require CPU model, RAM, OS, compiler/solver versions (HiGHS/SciPy), single-thread zero-contention execution (flag concurrent `--workers` timings), and documented distance/rounding rules (Euclidean/GIS vs. CVRPLIB/Solomon).
   - **Statistical Discipline:** Require `>= 10` seeds + std/IQR for stochastic heuristics, exact test statistics ($W, \chi^2_F$, df, tail) alongside $p$-values, family-wise error control (Friedman + Iman–Davenport + Holm/Nemenyi), effect sizes (rank-biserial $r$ or Vargha–Delaney $A_{12}$), and Dolan–Moré performance profiles.
5. **Model-vs-Experiment Fidelity:**
   - Verify whether experiments actually exercise every feature claimed in the Abstract and Formulation (multi-depot, heterogeneous compartments, backhauls, outsourced fee $F_{\text{out}}$, multi-trip reload), or clearly scope reduced benchmarks as canonical subcases.

#### Seat B — Devil's Advocate & Claim–Evidence Auditor

Construct the strongest plausible **rejection / major-revision case** without strawmanning:

1. **Desk-Reject & Novelty Gate (Anti-"Metaphor-Exposed"):**
   - Does the paper advance OR/VRP methodology or structural theory (e.g., exact zero-MILP skyline-join decomposition, formal dominance theorems), or is it an incremental constraint addition?
2. **Frame-Lock & Unexamined Premise Challenge:**
   - Challenge the bottleneck objective $\Omega = \max_r \omega_r x_r$ (treats 10 arcs at risk `24` identically to 1 arc at `24`, ignoring cumulative multi-arc transmission probability).
   - Challenge **Stage-1 Pre-MIP Defuzzification**: Verify whether the SVNS-to-TFN mapping equations and NLI corpora (`deberta_ft`, `bart_mnli`, `laya`) are fully reproducible, and check whether ex-post $[\Omega_L, \Omega_M, \Omega_R]$ auditing truly answers robust/stochastic objections.
3. **Synthetic-to-Policy Overgeneralization:**
   - Flag concrete national/industry policy numbers (e.g., Vietnamese ASF dispatch regimes, culling-loss avoidance percentages) extrapolated from uncalibrated synthetic risk scores without empirical transmission mapping.
4. **Proof vs. Implementation Boundary:**
   - Separate abstract algebraic lemmas certified in Lean 4 (`22` theorems) from end-to-end verification of C++17 solver binaries at large scales ($n \ge 20$).

---

### Phase 2 — Associate Editor Synthesis, Verdict & Rebuttal Matrix

Synthesize Seat A and Seat B cleanly using three separate blocks:

#### Block 1 — Author-Facing Referee Report

```markdown
## Top-Journal OR/VRP Peer-Review Report (`<Target Venue>`)

- **Manuscript:** <Title / Scope>
- **Deterministic Pre-Flight (`--referee`):** `X` PASS, `Y` WARN, `Z` FAIL across 25 gates (`REF-*`: ...)
- **Verification Scope:** Locally verified: [...] | Unavailable / Not Executed: [...]
- **Editorial Recommendation:** **[Accept / Minor Revision / Major Revision / Reject]**

### 1. Summary of Contribution (3–5 sentences)
...

### 2. Core Strengths (Evidence-Backed)
- ...

### 3. Critical & Major Comments (Blocking Publication)
- **[C1 / M1 — <Category>]**
  - **Location:** `file:line` / `Eq. (...)` / `Table ...`
  - **Observation & Evidence:** ...
  - **Why It Matters (OR/VRP Standard):** ...
  - **Requested Action:** ...

### 4. Minor & Editorial Comments
- **[m1]** `file:line` — ...
```

#### Block 2 — Confidential Comments to the Editor

- **Scope & Companion Paper Overlap:** Confirm clean boundary between Paper 1 (`BA-VRP`, fixed stations $y_w = \bar{y}$) and Companion Paper 2 (`BA-LRP`, endogenous $y_w \in \{0, 1\}$).
- **Reviewer Expertise Needed:** Flag any specialized areas requiring verification (e.g., exact Branch-and-Price / ESPPRC specialist, veterinary epidemiologist, Lean 4 formalizer).
- **Ethics & AI Policy Check:** Verify funding, conflict-of-interest, data/code availability, and transparent AI disclosure (`AI_POLICY.md`).

#### Block 3 — Point-by-Point Rebuttal Matrix (For Author R&R)

```markdown
| ID | Severity | Core Referee Critique | Author Action / Defense Strategy | Exact Target (`File / Eq. / Table / Experiment`) | Status |
| :---: | :---: | :--- | :--- | :--- | :---: |
| `C1` | Critical | ... | ... | ... | Open |
| `M1` | Major | ... | ... | ... | Open |
```
