# 4. Data dictionary

## Raw sources (data/raw/)

| File | Rows (sample) | Owner | Key columns | Known problems |
|---|---|---|---|---|
| `gps_pings.csv` | 100,400 | GPS vendors (3 formats) | DeviceID, SessionID, Latitude, Longitude, Timestamp, Speed, SpeedUnit | Three timestamp styles (ISO, dd/mm/yyyy, epoch); speed in km/h, mph or m/s; swapped or zero coordinates; duplicates; blanks; speed spikes |
| `stores.csv` | 21 | Store master list | StoreID, StoreName, Area, Category, Latitude, Longitude, FloorArea, OpenedOn | Category spellings; area in sq ft or sq m; five date styles; duplicate store; swapped coordinates; missing date |
| `customer_survey.csv` | 2,015 | Survey tool | RespondentID, StoreID, VisitDate, Gender, DateOfBirth, MonthlySpend, DistanceToStore | Gender written many ways (M, male, Man, f, Woman, NB, blank); rupee text; distance in m, km or miles; impossible birth dates; unknown stores; duplicates |
| `sales_pos.csv` | 1,695 | Till systems | StoreID, SaleDate, ProductCategory, Units, Revenue | Each till has its own date and money format; negatives; blanks; duplicates; unknown stores |

## Standardisation rules

| Field | Rule |
|---|---|
| Dates | ISO 8601 `YYYY-MM-DD`, timestamps `YYYY-MM-DD HH:MM:SS` in Asia/Kolkata. Epoch seconds are UTC and are converted. Ambiguous `dd/mm/yyyy` is read day-first |
| Gender | `M, male, Man` to Male; `F, female, Woman` to Female; `Other, Non-binary, NB` to Other; blank, `NA`, `Prefer not to say` to Unknown |
| Floor area | Square metres (1 sq ft = 0.09290304 sq m) |
| Speed | km/h (1 mph = 1.609344 km/h; 1 m/s = 3.6 km/h) |
| Distance | Metres (1 km = 1,000 m; 1 mile = 1,609.344 m) |
| Money | Plain number in rupees; `₹`, `Rs.`, `INR`, commas removed; `K` means thousand |
| Category | Grocery, Fashion, Electronics, Food & Beverage |

## Clean tables (SQL: `sql/01_schema.sql`)

| Table | Grain (one row is) | Key | Main columns |
|---|---|---|---|
| `dim_store` | one store | `store_id` | zone, category, latitude, longitude, floor_area_sqm, opened_on |
| `fact_gps_ping` | one GPS ping | `ping_id` (unique: device, session, time) | device_id, session_id, ts_local, ping_date, ping_hour, latitude, longitude, speed_kmh |
| `fact_sales` | one store, day and category | `sale_id` (unique: store, date, category) | units, revenue_inr |
| `fact_survey` | one respondent | `respondent_id` | store_id, gender, age, age_band, monthly_spend_inr, distance_to_store_m |
| `dq_report` | one cleaning rule | rule_id | rows_checked, rows_affected, action |

## Views (SQL: `sql/02_views.sql`)

| View | Purpose |
|---|---|
| `v_ping_enriched` | Pings with day type, movement mode and time gap to the previous ping |
| `v_store_catchment_ping` | Pings within 500 m of each store |
| `v_store_engaged_session` | Sessions with at least 3 slow pings in a catchment |
| `v_store_daily_footfall` | Devices, sessions and engaged visits per store per day |
| `v_store_hourly_footfall` | Devices per store, day and hour (peak hours) |
| `v_store_summary` | One row per store: footfall, sales, revenue per visit and per sq m |
| `v_zone_summary` | The same by zone |
| `v_product_mix` | Revenue, units and price by category |
| `v_sales_weekly` | Weekly sales by category |
| `v_customer_profile` | Respondents and spend by zone, store category, gender and age band |

## Validation (Python rules are listed in `reports/tables/data_quality_report.csv`; SQL checks in `sql/04_validation.sql`)
Coordinates inside Guwahati; speed at most 150 km/h; no blank keys; no duplicate pings, sales rows or respondents; every sales and survey row links to a real store; no negative sales; price per unit between ₹20 and ₹50,000; age 13 to 100; gender and category use only standard values; every store has pings and sales.
