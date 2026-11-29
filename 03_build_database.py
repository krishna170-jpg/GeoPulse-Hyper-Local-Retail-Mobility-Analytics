"""Step 3: load the clean files into SQLite, create the views, run the SQL reports and the SQL validation checks.

Reports are plain SQL (sql/03_reports.sql). Every "-- name: xyz" block becomes reports/tables/xyz.csv, so a new
report is one new SQL block. Python only loads data and saves results.
"""
import math
import re
import sqlite3

import pandas as pd

from config import *  # noqa: F401,F403


def connect() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    if DB_PATH.exists():
        DB_PATH.unlink()
    conn = sqlite3.connect(DB_PATH)
    try:
        conn.execute("SELECT SQRT(4)")
    except sqlite3.OperationalError:          # some SQLite builds ship without math functions
        conn.create_function("SQRT", 1, lambda x: None if x is None else math.sqrt(x))
    return conn


def run_blocks(conn, path):
    """Run each '-- name:' block in a SQL file and return {name: DataFrame}."""
    text = path.read_text(encoding="utf-8")
    parts = re.split(r"^-- name:\s*(\w+)\s*$", text, flags=re.M)
    out = {}
    for name, body in zip(parts[1::2], parts[2::2]):
        out[name] = pd.read_sql_query(body.strip().rstrip(";"), conn)
    return out


def main():
    conn = connect()
    conn.executescript((SQL_DIR / "01_schema.sql").read_text(encoding="utf-8"))
    for table in ["dim_store", "fact_gps_ping", "fact_sales", "fact_survey"]:
        df = pd.read_csv(CLEAN / f"{table}.csv")
        df.to_sql(table, conn, if_exists="append", index=False)
        n = conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
        assert n == len(df), f"{table}: loaded {n} rows but the file has {len(df)}"
        print(f"  loaded {table:<15} {n:>9,} rows")
    pd.read_csv(TABLES / "data_quality_report.csv").to_sql("dq_report", conn, if_exists="append", index=False)
    conn.executescript((SQL_DIR / "02_views.sql").read_text(encoding="utf-8"))

    TABLES.mkdir(parents=True, exist_ok=True)
    checks = run_blocks(conn, SQL_DIR / "04_validation.sql")["sql_validation_checks"]
    checks["result"] = checks["failed_rows"].map(lambda x: "PASS" if x == 0 else "FAIL")
    checks.to_csv(TABLES / "sql_validation_checks.csv", index=False)
    print(f"  SQL validation: {(checks.result == 'PASS').sum()} of {len(checks)} checks pass")
    for _, r in checks[checks.result == "FAIL"].iterrows():
        print(f"    FAIL {r.check_name}: {r.failed_rows} rows")

    for name, df in run_blocks(conn, SQL_DIR / "03_reports.sql").items():
        df.to_csv(TABLES / f"{name}.csv", index=False)
        print(f"  report {name:<26} {len(df):>3} rows")
    pd.read_sql_query("SELECT * FROM dq_report", conn).to_csv(TABLES / "r11_data_quality.csv", index=False)
    conn.commit()
    conn.close()
    print(f"  database: {DB_PATH.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
