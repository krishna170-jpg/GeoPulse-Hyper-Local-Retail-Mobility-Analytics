-- Automated reports. build_database.py runs every block below and writes one CSV per "-- name:" line into reports/tables/.
-- Re-running the pipeline on new data refreshes every report with no manual steps.

-- name: r01_executive_kpis
SELECT
    (SELECT MIN(ping_date) FROM fact_gps_ping)                          AS period_start,
    (SELECT MAX(ping_date) FROM fact_gps_ping)                          AS period_end,
    (SELECT COUNT(*) FROM fact_gps_ping)                                AS gps_pings,
    (SELECT COUNT(DISTINCT device_id) FROM fact_gps_ping)               AS devices,
    (SELECT COUNT(DISTINCT session_id) FROM fact_gps_ping)              AS sessions,
    (SELECT COUNT(*) FROM dim_store)                                    AS stores,
    (SELECT COUNT(*) FROM v_store_engaged_session)                      AS engaged_store_sessions,
    (SELECT ROUND(SUM(revenue_inr), 0) FROM fact_sales)                 AS revenue_inr,
    (SELECT SUM(units) FROM fact_sales)                                 AS units,
    (SELECT COUNT(*) FROM fact_survey)                                  AS survey_respondents;

-- name: r02_store_ranking
SELECT store_id, store_name, zone, category, floor_area_sqm, unique_devices, sessions, engaged_sessions,
       revenue_inr, units, revenue_per_engaged_visit, revenue_per_sqm,
       RANK() OVER (ORDER BY engaged_sessions DESC)         AS footfall_rank,
       RANK() OVER (ORDER BY revenue_inr DESC)              AS revenue_rank,
       RANK() OVER (ORDER BY revenue_per_engaged_visit DESC) AS conversion_rank
FROM v_store_summary
ORDER BY revenue_inr DESC;

-- name: r03_zone_summary
SELECT * FROM v_zone_summary ORDER BY revenue_inr DESC;

-- name: r04_peak_hours
SELECT ping_hour,
       CASE WHEN strftime('%w', ping_date) IN ('0', '6') THEN 'Weekend' ELSE 'Weekday' END AS day_type,
       ROUND(1.0 * SUM(unique_devices) / COUNT(DISTINCT ping_date), 1) AS avg_store_devices_per_day
FROM v_store_hourly_footfall
GROUP BY 1, 2
ORDER BY day_type, ping_hour;

-- name: r05_product_mix
SELECT * FROM v_product_mix ORDER BY revenue_inr DESC;

-- name: r06_customer_profile
SELECT gender, age_band, SUM(respondents) AS respondents,
       ROUND(SUM(avg_monthly_spend_inr * respondents) / SUM(respondents), 0) AS avg_monthly_spend_inr
FROM v_customer_profile
GROUP BY gender, age_band
ORDER BY age_band, gender;

-- name: r07_weekly_trend
SELECT w.week_start, w.revenue_inr, w.units, f.engaged_sessions
FROM (SELECT week_start, SUM(revenue_inr) AS revenue_inr, SUM(units) AS units FROM v_sales_weekly GROUP BY week_start) w
LEFT JOIN (SELECT date(ping_date, '-6 days', 'weekday 1') AS week_start, COUNT(*) AS engaged_sessions
           FROM v_store_engaged_session GROUP BY 1) f
       ON f.week_start = w.week_start
ORDER BY w.week_start;

-- name: r08_movement_modes
SELECT movement_mode, COUNT(*) AS pings,
       ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 1) AS share_pct,
       ROUND(AVG(speed_kmh), 1) AS avg_speed_kmh
FROM v_ping_enriched
GROUP BY movement_mode
ORDER BY pings DESC;

-- name: r09_category_performance
SELECT category, COUNT(*) AS stores, SUM(engaged_sessions) AS engaged_sessions, SUM(revenue_inr) AS revenue_inr,
       ROUND(1.0 * SUM(revenue_inr) / NULLIF(SUM(engaged_sessions), 0), 0) AS revenue_per_engaged_visit,
       ROUND(1.0 * SUM(revenue_inr) / SUM(floor_area_sqm), 0) AS revenue_per_sqm
FROM v_store_summary
GROUP BY category
ORDER BY revenue_inr DESC;

-- name: r10_category_gender_mix
SELECT store_category, gender, SUM(respondents) AS respondents,
       ROUND(100.0 * SUM(respondents) / SUM(SUM(respondents)) OVER (PARTITION BY store_category), 1) AS share_pct
FROM v_customer_profile
GROUP BY store_category, gender
ORDER BY store_category, gender;
