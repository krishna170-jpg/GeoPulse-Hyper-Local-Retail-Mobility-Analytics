# 1. Client needs

## The problem in one sentence
A Guwahati retail operator does not know **where customers go, when they come, which stores turn visits into revenue, which products carry the business, and who the customers are**. Decisions about staffing, stock and new sites are made on instinct.

## Who needs what

| Stakeholder | What they need | How they will use it |
|---|---|---|
| Expansion / strategy manager | Which zones and sites are worth more investment | Chooses where to open next |
| Store managers | Peak hours, how their store compares, which products sell | Plans staff and stock each week |
| Marketing lead | Who shops where (gender, age, spend, distance) | Targets offers |
| Mentor / project sponsor | Evidence that the data is trustworthy and the work is on track | Reviews progress and signs off |

## What the client asked for, and what we deliver

| Client need | Deliverable | Answers | Audience | Refresh | Success looks like |
|---|---|---|---|---|---|
| **Dashboard** | GeoPulse Streamlit app (maps, peak hours, compare, forecast) | "Where and when? How do areas compare?" | Managers exploring | Live on new data | A manager finds an answer in under a minute with no help |
| **Report** | `reports/GeoPulse_Report.html` (also printable to PDF) | "What happened, why, what should we do?" | Executives | Weekly, automatic | Readable in 10 minutes; every recommendation is backed by a number |
| **Product analysis** | Sections 3 and 4 of the report, and SQL view `v_product_mix` | "Which categories earn, which stores sell them well, to whom?" | Merchandising and marketing | Weekly | Clear ranking of categories and stores with a reason |

## Questions to ask the client at kickoff
1. Which decision will this support first: a new store, staffing, stock, or marketing?
2. What does "a visit" mean to you? (We use: at least 3 slow GPS pings inside 500 m of the store.)
3. Which time period matters (last 4 weeks, a season, a year)?
4. Which data can you share, and who owns it? Any privacy or contract limits on GPS or survey data?
5. Which numbers do you already trust, so we can reconcile against them?
6. Who reads the report, how often, and in what format (HTML, PDF, slides, dashboard)?
7. What would make you say "this was worth it"?

## Key measures and exact definitions

| Measure | Definition |
|---|---|
| Unique devices | Distinct devices with at least one ping within 500 m of the store |
| Engaged visit | A session with 3 or more pings slower than 7 km/h inside the 500 m catchment |
| Revenue per engaged visit | Store revenue divided by engaged visits (a relative index, because GPS devices are a sample) |
| Revenue per sq m | Store revenue divided by floor area in square metres |
| Peak hour | Hour with the highest average devices near a store per day, split weekday and weekend |
| Product mix | Share of revenue and units by product category |

## Scope
- **In scope:** four sources (GPS pings, store list, customer survey, till sales); cleaning, validation, a SQL database with views, automated SQL reports, charts, a written report, a weekly refresh, Snowflake scripts.
- **Out of scope for now:** live (real-time) data, individual-customer tracking, price or promotion testing, forecasting beyond the dashboard's weekly model.

## Assumptions and constraints
- GPS data is anonymised (device IDs only) and is a **sample** of all visitors.
- Presence in a 500 m catchment is an **estimate** of a visit, never proof.
- All times are India Standard Time. Dates written 05/10/2026 are read day-first.
- Money is in rupees. Areas are in square metres, speeds in km/h, distances in metres.
- The sample data is simulated. Findings become business facts only after real data replaces it.

## Acceptance criteria
- Every report number can be traced to a SQL view and a clean table.
- All SQL validation checks pass (0 failed rows).
- Rejected rows are saved with a reason, never dropped silently.
- The whole pipeline re-runs from one command and rebuilds the report.
- The client confirms the three deliverables answer their kickoff questions.
