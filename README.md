# Treasury & Receivables Dashboard (work in progress)

Power BI dashboard for a fictitious LATAM payments company: cash position, cash flow, receivables aging and DSO.

**Stack:** Python (synthetic data) · SQLite / SQL (cleaning and business logic) · Power BI (data model, DAX, report).

> All data is synthetic. No real company or client data is used.

Status: step 1 of 5 done (synthetic data). See `data/DATA_DICTIONARY.md`.

## Reproduce the data
```bash
pip install -r requirements.txt
python scripts/generate_data.py
```
