-- Data validation inside the database. Every check counts rows that break a rule, so the expected result is 0.
-- build_database.py marks each check PASS or FAIL in reports/tables/sql_validation_checks.csv.

-- name: sql_validation_checks
SELECT 'ping_coordinates_in_guwahati' AS check_name, COUNT(*) AS failed_rows
  FROM fact_gps_ping WHERE latitude NOT BETWEEN 26.00 AND 26.30 OR longitude NOT BETWEEN 91.55 AND 91.95
UNION ALL SELECT 'ping_speed_not_above_150_kmh', COUNT(*) FROM fact_gps_ping WHERE speed_kmh > 150
UNION ALL SELECT 'ping_key_columns_not_empty', COUNT(*) FROM fact_gps_ping
  WHERE device_id = '' OR session_id = '' OR ts_local = ''
UNION ALL SELECT 'ping_no_duplicates', COUNT(*) FROM (
  SELECT 1 FROM fact_gps_ping GROUP BY device_id, session_id, ts_local HAVING COUNT(*) > 1)
UNION ALL SELECT 'ping_inside_study_window', COUNT(*) FROM fact_gps_ping
  WHERE ping_date < '2026-10-05' OR ping_date > '2026-11-02'
UNION ALL SELECT 'sales_store_exists', COUNT(*) FROM fact_sales
  WHERE store_id NOT IN (SELECT store_id FROM dim_store)
UNION ALL SELECT 'sales_no_negative_values', COUNT(*) FROM fact_sales WHERE revenue_inr < 0 OR units < 0
UNION ALL SELECT 'sales_price_per_unit_plausible', COUNT(*) FROM fact_sales
  WHERE units > 0 AND revenue_inr / units NOT BETWEEN 20 AND 50000
UNION ALL SELECT 'sales_no_duplicates', COUNT(*) FROM (
  SELECT 1 FROM fact_sales GROUP BY store_id, sale_date, product_category HAVING COUNT(*) > 1)
UNION ALL SELECT 'survey_store_exists', COUNT(*) FROM fact_survey
  WHERE store_id NOT IN (SELECT store_id FROM dim_store)
UNION ALL SELECT 'survey_age_13_to_100', COUNT(*) FROM fact_survey WHERE age NOT BETWEEN 13 AND 100
UNION ALL SELECT 'survey_gender_standard_values', COUNT(*) FROM fact_survey
  WHERE gender NOT IN ('Male', 'Female', 'Other', 'Unknown')
UNION ALL SELECT 'store_category_standard_values', COUNT(*) FROM dim_store
  WHERE category NOT IN ('Grocery', 'Fashion', 'Electronics', 'Food & Beverage')
UNION ALL SELECT 'store_area_positive', COUNT(*) FROM dim_store WHERE floor_area_sqm <= 0
UNION ALL SELECT 'every_store_has_pings_in_catchment', COUNT(*) FROM dim_store
  WHERE store_id NOT IN (SELECT store_id FROM v_store_catchment_ping)
UNION ALL SELECT 'every_store_has_sales', COUNT(*) FROM dim_store
  WHERE store_id NOT IN (SELECT store_id FROM fact_sales);
