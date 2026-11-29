# GeoPulse Analytics: data pipeline, SQL reports and findings

An end-to-end analytics project for the GeoPulse retail dashboard: collect data from four sources, clean and standardise it, validate it, load it into a SQL database, build views and automated SQL reports, then draw the charts and write the report.

**Start here:** open `reports/GeoPulse_Report.html` in a browser (print to PDF if you need a PDF).

> The data in this repository is **simulated sample data** made by `src/01_generate_sources.py`. Put your real exports in `data/raw/` (same file and column names) and run the pipeline again: the cleaning, SQL, charts and report all rebuild from the new data.

## Run it

```bash
pip install -r requirements.txt
python run_pipeline.py                 # uses data/raw if present, otherwise creates sample data
python run_pipeline.py --regenerate    # force new sample data
```

The whole run takes about 20 seconds.

## What happens, step by step

| Step | File | What it does |
|---|---|---|
| 1 | `src/01_generate_sources.py` | Creates four messy sample sources: GPS pings, stores, customer survey, till sales |
| 2 | `src/02_clean_validate.py` | Standardises dates, gender, measurements, money and categories; validates; saves rejected rows with the reason |
| 3 | `src/03_build_database.py` | Loads SQLite, creates views, runs the SQL reports and 16 SQL validation checks |
| 4 | `src/04_analyse_report.py` | Reads the SQL results, draws 10 charts and writes the HTML report |

## Folder guide

```
docs/        client needs, plan of action, stakeholder update, data dictionary
data/raw/        sample sources exactly as "received"
data/clean/      cleaned tables ready to load
data/rejected/   rows that failed a rule, each with a reason
sql/             schema, views, automated reports, validation checks
sql/snowflake/   the same views and reports for Snowflake, plus a weekly task
src/             pipeline scripts
reports/         HTML report, charts/, and tables/ (one CSV per SQL report)
.github/workflows/weekly_report.yml   re-runs everything every Monday
```

## Use the data in other tools

**Python (pandas):**
```python
import sqlite3, pandas as pd
conn = sqlite3.connect("data/geopulse.db")          # created by step 3
df = pd.read_sql_query("SELECT * FROM v_store_summary", conn)
```
**Power BI, Tableau or Looker Studio:** load the Snowflake scripts in `sql/snowflake/` and connect to the `ANALYTICS` schema views (`RPT_STORE_RANKING`, `RPT_PEAK_HOURS`, `RPT_CATEGORY_PERFORMANCE`). `src/05_connect_snowflake_example.py` shows the Python connection.

## Add a new report
Add a block to `sql/03_reports.sql`:
```sql
-- name: r12_my_new_report
SELECT ... FROM v_store_summary WHERE zone = 'Zone C';
```
Run `python run_pipeline.py`; it appears as `reports/tables/r12_my_new_report.csv`.

## Limits to know
- GPS devices are a sample of visitors. Compare stores with each other; do not read counts as total customers.
- Presence within 500 m of a store is an estimate of a visit, not proof.
- The Snowflake scripts mirror the tested SQLite versions but have not been run on a live Snowflake account.
