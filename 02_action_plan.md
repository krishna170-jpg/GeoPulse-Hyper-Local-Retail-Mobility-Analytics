# 2. Plan of action

Eight steps, each with an output and a "done" test. Durations are for a four-person team working about eleven working days; scale them to your timeline.

| # | Step | What happens | Output | Done when | Days |
|---|---|---|---|---|---|
| 1 | **Define** | Agree the problem, questions, measures and format with the client | `docs/01_client_needs.md`, signed off | Client confirms the questions and definitions | 1 |
| 2 | **Collect** | Gather GPS, store list, survey and till sales; note owner, format and refresh of each | `data/raw/` (four files, never edited) | Row counts recorded; sources listed in the data dictionary | 1 |
| 3 | **Clean and standardise** | Fix dates, gender, units, money, categories, duplicates, swapped coordinates | `data/clean/`, `data/rejected/` | Every rule logged with rows touched | 2 |
| 4 | **Validate** | Range, key, duplicate and link checks in Python and again in SQL | `data_quality_report.csv`, `sql_validation_checks.csv` | 0 failed rows in SQL checks | 1 |
| 5 | **Model in SQL** | Load tables; build views for each purpose; filter to the subset each report needs | `sql/01_schema.sql`, `02_views.sql` | Views return the expected rows; totals reconcile with clean files | 2 |
| 6 | **Report in SQL** | One SQL block per report; run all blocks automatically | `sql/03_reports.sql`, `reports/tables/*.csv` | Re-running refreshes every table with no manual step | 1 |
| 7 | **Analyse and visualise** | Connect Python to the database; draw charts; write findings and recommendations | `reports/charts/`, `GeoPulse_Report.html` | Each chart answers a kickoff question; each recommendation cites a number | 2 |
| 8 | **Communicate and automate** | Share the plan and results; schedule the weekly run | `docs/03_stakeholder_update.md`, GitHub Action, Snowflake task | Client has reviewed the report; the weekly run succeeds | 1 |

## How each requirement in the brief is met

| Requirement | Where it is done |
|---|---|
| Analyse the data and visualise it | `src/04_analyse_report.py` (10 charts) |
| Meaningful insights and report | `reports/GeoPulse_Report.html` (findings, recommendations, limits) |
| Determine the client's needs (dashboard, report, product analysis) | `docs/01_client_needs.md` |
| Create and communicate the plan | This file and `docs/03_stakeholder_update.md` |
| Collect data from multiple sources and aggregate | Four sources joined through `store_id` in `sql/02_views.sql` |
| Clean data | `src/02_clean_validate.py` |
| Normalise and standardise dates, male/female, measurements | Same file; rules listed in `docs/04_data_dictionary.md` |
| Data validation | 28 logged rules in Python plus 16 SQL checks (`sql/04_validation.sql`) |
| Create views, format data for its purpose, filter to the subset | `sql/02_views.sql` (10 views) |
| Automate reports in SQL | `sql/03_reports.sql` run by `src/03_build_database.py`; Snowflake task in `sql/snowflake/` |
| Connect data to a visualisation tool or Python | Python reads the database directly; Snowflake connector example in `src/05_connect_snowflake_example.py`; BI tools connect to the `ANALYTICS` views |
| Make sure reports solve the defined problem | Report section 1 answers each kickoff question; see the check below |

## Does the report answer the problem?

| Kickoff question | Where it is answered |
|---|---|
| Where do customers go? | Footfall chart, zone table |
| When do they come? | Peak-hours chart (weekday vs weekend) |
| Which stores turn visits into revenue? | Conversion ranking, "busy but under-converting" list |
| Which products carry the business? | Product mix chart and table |
| Who are the customers? | Gender by store type, spend by age band |
| What should we do? | "What to do" list in the executive summary |

## Risks and how we handle them

| Risk | Effect | Response |
|---|---|---|
| Real data is messier than the sample | Rules reject too many rows | Review `data/rejected/` with the data owner; add rules, never loosen silently |
| GPS sample is biased | Footfall misleads | State the limit in the report; compare stores to each other, not to totals |
| Definitions disputed ("what is a visit?") | Distrust of results | Definitions agreed in step 1 and printed in the report |
| Data owner changes a file format | Pipeline breaks | Validation fails loudly with the rule name |
| Privacy concern about GPS | Project blocked | Anonymised device IDs only; no personal data in the repository |

## Roles (four-person team)
- **Member 1:** movement analysis and data quality (steps 3, 4)
- **Member 2:** store spatial analysis and catchments (step 5, catchment views)
- **Member 3:** Snowflake and SQL reports (steps 5, 6, 8)
- **Member 4:** analysis, charts and report (steps 7, 8)

## Tools
Python (pandas, matplotlib), SQLite for local runs, Snowflake for the shared warehouse, GitHub Actions for the weekly refresh, Streamlit for the dashboard.
