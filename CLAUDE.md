# CLAUDE.md — Treasury & Receivables Dashboard

Context file for any new work session. Read first, update at the end of each task.

## Goal
Portfolio project (public GitHub, github.com/rbelmes) to show BI + finance operations skills for remote contractor roles. Fictitious company: NorteSur Payments (LATAM payments, bills merchants monthly).

## Architecture
1. `scripts/generate_data.py` → synthetic data (numpy + pandas, seed 42) → `data/raw/*.csv` + `data/nortesur.db` (SQLite).
2. `sql/` → views written by the owner (cleaning, invoice status, aging, DSO, daily cash flow). Exported as CSV for Power BI.
3. Power BI (`report/`) → star schema, DAX measures, 3 pages: Treasury overview, Receivables & aging, Customer detail.
4. `README.md` in English with business questions, insights, screenshots.

## Conventions
- Dates ISO `YYYY-MM-DD` as TEXT in SQLite. Snapshot date `2026-11-27`.
- SQL: one file per view, `sql/NN_view_name.sql`, prefix `v_`, snake_case, uppercase keywords.
- Amounts in original currency; USD conversion via `fx_rates`.
- Never use real employer data or processes.

## Key decisions
- 2026-11-27: SQLite (zero setup, DB Browser for SQLite as GUI). ARS + USD with daily FX to show multi-currency treasury.
- Data quality issues injected on purpose (see `data/DATA_DICTIONARY.md`) so the SQL step includes real cleaning.
- The owner writes the SQL (learning goal); the assistant reviews.

## Status
- [x] Step 1: synthetic data + dictionary (2026-11-27)
- [ ] Step 2: SQL views
- [ ] Step 3: Power BI model + DAX
- [ ] Step 4: report pages
- [ ] Step 5: README, screenshots, publish
