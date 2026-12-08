# Repository Agent Rules (`vkas0812-sys/ba-vrp`)

This repository contains the **Fixed-Station Biosecurity-Aware Vehicle Routing Problem (`BA-VRP`)** Paper 1 & Master's Thesis.

## Mandatory Git & Pull Request Workflow (Human Merge Only)

1. **PR-Only Changes:** Never push commits directly to `main` or `paper/ba-vrp`, and never update those refs directly via `git push` or GitHub API.
2. **Human Merge Only:** Agents are **strictly forbidden** from merging Pull Requests (`gh pr merge`, GitHub merge API, or local merge-and-push to `main`). Only the repository owner (`vkas0812-sys`) merges PRs.
3. **Required Workflow:**
   - Create a descriptive feature branch (e.g., `feat/...`, `fix/...`, `docs/...`, `chore/...`) from `main`.
   - Commit and push only the feature branch.
   - Open a Pull Request targeting `main`, share the PR link with the user, and wait for the user to review and merge.
4. **Scope Separation:** Keep this repository strictly focused on **Fixed-Station `BA-VRP`** ($y_w = \bar{y}$, Paper 1 & Master's Thesis). Endogenous C&D location-routing (`BA-LRP`, $y_w \in \{0,1\}$) belongs in `vkas0812-sys/ba-lrp`.
