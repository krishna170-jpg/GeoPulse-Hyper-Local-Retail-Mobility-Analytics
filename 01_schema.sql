-- GeoPulse analytics database (SQLite dialect; Snowflake versions are in sql/snowflake/).
-- One dimension table (stores) and three fact tables. Types and keys are enforced here so bad data cannot get in.

CREATE TABLE dim_store (
    store_id        TEXT PRIMARY KEY,
    store_name      TEXT NOT NULL,
    zone            TEXT NOT NULL,
    category        TEXT NOT NULL CHECK (category IN ('Grocery', 'Fashion', 'Electronics', 'Food & Beverage')),
    latitude        REAL NOT NULL CHECK (latitude  BETWEEN 26.00 AND 26.30),
    longitude       REAL NOT NULL CHECK (longitude BETWEEN 91.55 AND 91.95),
    floor_area_sqm  REAL NOT NULL CHECK (floor_area_sqm > 0),
    opened_on       TEXT                                   -- ISO date, may be blank
);

CREATE TABLE fact_gps_ping (
    ping_id     INTEGER PRIMARY KEY,
    device_id   TEXT    NOT NULL,
    session_id  TEXT    NOT NULL,
    ts_local    TEXT    NOT NULL,                          -- 'YYYY-MM-DD HH:MM:SS' in Asia/Kolkata
    ping_date   TEXT    NOT NULL,
    ping_hour   INTEGER NOT NULL CHECK (ping_hour BETWEEN 0 AND 23),
    latitude    REAL    NOT NULL,
    longitude   REAL    NOT NULL,
    speed_kmh   REAL    CHECK (speed_kmh >= 0 AND speed_kmh <= 150),
    UNIQUE (device_id, session_id, ts_local)
);

CREATE TABLE fact_sales (
    sale_id           INTEGER PRIMARY KEY,
    store_id          TEXT    NOT NULL REFERENCES dim_store (store_id),
    sale_date         TEXT    NOT NULL,
    product_category  TEXT    NOT NULL,
    units             INTEGER NOT NULL CHECK (units >= 0),
    revenue_inr       REAL    NOT NULL CHECK (revenue_inr >= 0),
    UNIQUE (store_id, sale_date, product_category)
);

CREATE TABLE fact_survey (
    respondent_id        TEXT PRIMARY KEY,
    store_id             TEXT NOT NULL REFERENCES dim_store (store_id),
    visit_date           TEXT NOT NULL,
    gender               TEXT NOT NULL CHECK (gender IN ('Male', 'Female', 'Other', 'Unknown')),
    birth_date           TEXT,
    age                  INTEGER CHECK (age BETWEEN 13 AND 100),
    age_band             TEXT,
    monthly_spend_inr    REAL CHECK (monthly_spend_inr >= 0),
    distance_to_store_m  REAL
);

CREATE TABLE dq_report (
    source         TEXT,
    rule_id        TEXT,
    rule           TEXT,
    rows_checked   INTEGER,
    rows_affected  INTEGER,
    pct_affected   REAL,
    action         TEXT
);

CREATE INDEX ix_ping_device_session ON fact_gps_ping (device_id, session_id, ts_local);
CREATE INDEX ix_ping_date           ON fact_gps_ping (ping_date);
CREATE INDEX ix_sales_store_date    ON fact_sales (store_id, sale_date);
CREATE INDEX ix_survey_store        ON fact_survey (store_id);
