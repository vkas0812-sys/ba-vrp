# AI Policy

This repository (`vkas0812-sys/ba-vrp`) permits the use of AI tools during research, coding, formalization, and manuscript preparation, provided their use is transparently disclosed, verified against objective checks, and governed by named human ownership. Adapted from the [QOBLIB AI Policy](https://github.com/ZIB-AOPT/QOBLIB/blob/main/AI_POLICY.md).

1. **Responsibility & Human-Only Merge.**
   Every commit, Pull Request, experimental result, theorem, and thesis section is ultimately vouched for by the named human author (**Vương Khả Anh Sơn**, `MLSIU24033`), who takes full academic and technical responsibility for correctness regardless of how artifacts were drafted.
   - AI tools are **never** listed as authors, co-authors, or thesis contributors.
   - Automated AI agents may open Pull Requests on descriptive feature branches for review, but **may never push directly to `main` or `paper/ba-vrp` and may never merge Pull Requests**. Only the repository owner (`vkas0812-sys`) reviews and merges PRs.
   - Any contribution whose claims, citations, proofs, or numerical outputs cannot be independently verified must be corrected or reverted.

2. **Disclosure (Three-Tier Taxonomy).**
   Every Pull Request and release artifact declares exactly one level of AI involvement:
   - `none`: no AI-generated content in the change.
   - `assisted`: parts of the code, proofs, scripts, or text were drafted with AI assistance, then reviewed, verified, and edited by the author.
   - `generated`: the code, script, or write-up was predominantly AI-generated, then independently audited and verified by the author.

   For `assisted` and `generated`, name the tool and model/version and specify which files or components it produced. Record the declaration in the Pull Request description (using `.github/PULL_REQUEST_TEMPLATE.md`) and summarize repository-level usage in `README.md`.

3. **AI as a Methodological Component (Stage 1 vs. Authoring Tools).**
   Distinguish clearly between **AI authoring/coding assistants** (governed by Disclosure above) and **AI/ML/NLP models used inside the research pipeline itself** (for example, NLI/transformer classifiers such as `deberta_ft`, `bart_mnli`, `laya`, or `ensemble` generating Stage-1 SVNS $(T,I,F)$ farm-risk inputs). Any model that forms part of the scientific method or benchmark pipeline must be documented in the thesis/paper methodology just like any other algorithmic component—including model name, version, parameters, and reproducibility details.

4. **Not Covered.**
   Using AI for literature discovery, debugging, syntax/grammar checking, or sanity-checking your own work does not require disclosure as long as its unedited output is not incorporated into the repository or thesis artifacts.

5. **Same Verification Bar for Everyone.**
   AI disclosure neither lowers nor raises the scientific and engineering acceptance bar. Every contribution—whether `none`, `assisted`, or `generated`—must pass the exact same objective verification gates:
   - **Formal Proofs:** `lean -DwarningAsError=true lean/BaVrpProofs.lean` (`0 sorry`, `0` external axioms).
   - **Solver & Independent Validation:** `make -C experiments/ba_vrp_benchmark test` (`-Wall -Wextra -Werror`, `6/6` fault-injection tests, differential & brute-force oracle checks).
   - **Bibliography & Citation Integrity:** 3-layer SSOT & DOI/Crossref audit (`scripts/audit_references/`, 100% Q1/Q2 verified entries, zero fabricated citations).
   - **Thesis Rendering:** clean build of Word (`.docx`) and XeLaTeX (`.pdf`) via `doc/thesis/`.
