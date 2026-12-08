## BA-VRP Pull Request

### Change type
- [ ] Thesis manuscript / Paper 1 documentation (`doc/thesis/`, `doc/paper1/`, `README.md`)
- [ ] Bibliography / SSOT reference update (`doc/references/`, `scripts/audit_references/`)
- [ ] Formal proofs (`lean/BaVrpProofs.lean`)
- [ ] Solver / benchmark / validator (`experiments/ba_vrp_benchmark/`)
- [ ] CI / governance / tooling (`.github/`, `AI_POLICY.md`, `AGENTS.md`)

### Scope
- **Summary of changes:**
- **Changed path(s):**

### AI disclosure (do not remove)
See [`AI_POLICY.md`](../AI_POLICY.md). Tick exactly one:
- [ ] `none` — no AI-generated content in this PR.
- [ ] `assisted` — parts were AI-drafted, then reviewed, verified, and edited by the author. Tool/model and parts affected:
- [ ] `generated` — code or text was predominantly AI-generated, then independently verified. Tool/model and parts affected:

### Verification checklist (do not remove)
- [ ] **Formal proofs:** `lean -DwarningAsError=true lean/BaVrpProofs.lean` passes (`0 sorry`) *(if `lean/` touched)*.
- [ ] **Solvers & validator:** `make -C experiments/ba_vrp_benchmark test` passes (`6/6` fault injection + oracle) *(if `experiments/` touched)*.
- [ ] **Bibliography:** `build_ref_views.py --check` & DOI/SSOT checks pass *(if `doc/references/` touched)*.
- [ ] **Thesis build:** `.docx` & `.pdf` render cleanly *(if `doc/thesis/` touched)*.
- [ ] **Scope guard:** Changes remain strictly within Fixed-Station `BA-VRP` ($y_w = \bar{y}$); no `BA-LRP` ($y_w \in \{0,1\}$) leakage.
- [ ] **Human responsibility & merge:** Named author (`vkas0812-sys`) reviews, vouches for correctness, and performs the merge (automated agents must not merge).
