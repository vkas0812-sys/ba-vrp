# Lean 4 Formal Proofs — BA-VRP (`lean/BaVrpProofs.lean`)

Machine-checked formal verification of the **Biosecurity-Aware Vehicle Routing Problem (BA-VRP)** formulation, fuzzy–neutrosophic risk algebra, continuous contamination memory, exact `A2-Profile` bi-objective $\varepsilon$-constraint algorithm, and `SplitMix64Hash` + global fleet-slack $\Delta$ pruning in **Lean 4 (`v4.36.0`)** with **0 `sorry`**, **0 `admit`**, and **0 custom axioms** (27 core VRP theorems; 31 formal declarations).

## Verified Theorem Groups

1. **Part I — Logical Audit & Repairs of VRP Formulations (Theorems 1–8, 25):**
   - Bottleneck epigraph tightening vs. sum-risk loophole (`Theorems 1–2`)
   - Stateful dirty-flag induction defeating "low-risk farm laundering" (`Theorems 3–4`)
   - Multi-trip depot-return & virtual wash-station copy soundness (`Theorems 5–7`)
   - Idle outsourced-trip gating & tight compartment load-accumulation (`Theorems 8, 25`)
2. **Part II — Fuzzy–Neutrosophic Risk & Contamination-Memory Algebra (Theorems 9–15):**
   - Right $\alpha$-cut mitigation duality & anti-conservatism sign-inversion trap (`Theorems 9–10`)
   - Exact TFN componentwise product gap identity (`Theorem 11`)
   - Disagreement-sensitive Max-Indeterminacy SVNS aggregation (`Theorem 12`)
   - Continuous contamination memory $\rho \oplus s = s + (1-s)\rho$: `[0,1]` closure, non-commutativity (wash-after strictly beats wash-before), and ESPPRC dominance monotonicity (`Theorems 13–15`)
3. **Part III — Exact Bi-Objective $\varepsilon$-Constraint, `A2-Profile`, `SplitMix64Hash` & $\Delta$-Pruning (Theorems 16–19, 24, 26–31):**
   - Weak-dominance failure of `A0` & scaling/mis-scaling theorem for Wang et al. (2023) `A1` (`Theorems 16–17`)
   - Route skyline sufficiency & 3-component fuzzy $\varepsilon$-cut scalar reduction for `A2-Profile` (`Theorems 18–19`)
   - Non-negativity of Price of Biosecurity, exact strict Pareto optimality of two-stage lexicographic $\varepsilon$-constraint, & strict bi-objective cost–risk conflict (`Theorems 24, 26–27`)
   - `SplitMix64Hash` zero-`wcode` bucket-collapse repair & 64-bit bijection, exact global fleet-slack lower bound $L \ge Q - \Delta$, bitmask-verified prefix pruning soundness (`availFitting`), and multiplicative join reduction (`Theorems 28–31`)

## Local Verification

```bash
lean -DwarningAsError=true lean/BaVrpProofs.lean
```

> The 4 Location-Routing / Column-Generation Subset-Row theorems (`Theorems 20–23`) live in the companion Paper 2 repository [`vkas0812-sys/ba-lrp`](https://github.com/vkas0812-sys/ba-lrp).
