"""Example: connect Python to Snowflake and read the report views into pandas (untested on a live account).

    pip install snowflake-connector-python pandas
    set SNOWFLAKE_ACCOUNT, SNOWFLAKE_USER, SNOWFLAKE_PASSWORD as environment variables, then:  python 05_connect_snowflake_example.py

Never write passwords in code or commit them to GitHub.
"""
import os

import pandas as pd
import snowflake.connector

conn = snowflake.connector.connect(
    account=os.environ["SNOWFLAKE_ACCOUNT"], user=os.environ["SNOWFLAKE_USER"], password=os.environ["SNOWFLAKE_PASSWORD"],
    warehouse="GEOPULSE_WH", database="GEOPULSE_DB", schema="ANALYTICS",
)
ranking = pd.read_sql("SELECT * FROM RPT_STORE_RANKING ORDER BY REVENUE_INR DESC", conn)
print(ranking.head(10).to_string(index=False))
conn.close()
