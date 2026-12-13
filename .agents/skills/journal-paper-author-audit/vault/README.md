# Journal Standards & Editorial Identity Vault

This directory stores structured, verified editorial rules (`.json` for automated gates in `verify_manuscript.py` and `audit_manuscript.py`) alongside qualitative "tầm riêng" (editorial positioning, desk-reject traps, and reviewer expectations) rubrics (`.md`) for target Q1/Q2 journals.

## Contents

- `caie_elsevier.{json,md}` — *Computers & Industrial Engineering* (**CAIE**, Elsevier, IF `7.3`, CiteScore `13.2`, Q1)
- `eswa_elsevier.{json,md}` — *Expert Systems with Applications* (**ESWA**, Elsevier, IF `9.4`, Q1)
- `jipe_taylor_francis.{json,md}` — *Journal of Industrial and Production Engineering* (**JIPE**, Taylor & Francis, IF `3.4`, Q1/Q2)
- `generic_journal_template.json` — Starter JSON schema for profiling any new target journal after live web verification (`last_verified_date` required).

## Vault Maintenance Rule

Before drafting or auditing a manuscript for any journal, the agent **must** check `last_verified_date` in the matching `.json` profile and run a targeted web search against the publisher's current **Guide for Authors / Instructions for Authors** plus 2–3 recent articles (2025–2026) to confirm whether anonymization rules, word limits, reference styles, or required declarations changed.
