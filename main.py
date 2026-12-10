"""GeoPulse backend: FastAPI between Snowflake (or a local CSV for demos) and the React + Kepler.gl dashboard.
Run:  uvicorn main:app --reload --port 8000"""
import os
from functools import lru_cache
from pathlib import Path

import pandas as pd
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware

load_dotenv()
SOURCE = os.getenv("DATA_SOURCE", "csv").lower()
app = FastAPI(title="GeoPulse API")
app.add_middleware(CORSMiddleware, allow_origins=os.getenv("CORS_ORIGINS", "http://localhost:5173").split(","),
                   allow_methods=["GET"], allow_headers=["*"])


def _snowflake(sql: str, params=None) -> pd.DataFrame:
    import snowflake.connector
    missing = [k for k in ("SNOWFLAKE_ACCOUNT", "SNOWFLAKE_USER", "SNOWFLAKE_PASSWORD") if not os.getenv(k)]
    if missing:
        raise HTTPException(500, f"Missing environment variables: {', '.join(missing)}")
    con = snowflake.connector.connect(account=os.environ["SNOWFLAKE_ACCOUNT"], user=os.environ["SNOWFLAKE_USER"], password=os.environ["SNOWFLAKE_PASSWORD"],
                                      role=os.getenv("SNOWFLAKE_ROLE"), warehouse=os.getenv("SNOWFLAKE_WAREHOUSE", "GEOPULSE_WH"),
                                      database=os.getenv("SNOWFLAKE_DATABASE", "GEOPULSE_DB"))
    try:
        cur = con.cursor()
        cur.execute(sql, params or {})
        out = cur.fetch_pandas_all()
    finally:
        con.close()
    out.columns = [c.lower() for c in out.columns]
    return out


@lru_cache(maxsize=1)
def _csv() -> pd.DataFrame:
    p = Path(os.getenv("CSV_PATH", "../../outputs/week3/ping_to_store/ping_to_store.csv"))
    if not p.exists():
        raise HTTPException(500, f"CSV not found: {p.resolve()}")
    df = pd.read_csv(p)
    df.columns = [c.lower() for c in df.columns]
    df["timestamp"] = pd.to_datetime(df["timestamp"])
    return df


def _df(sql: str, fallback) -> pd.DataFrame:
    return _snowflake(sql) if SOURCE == "snowflake" else fallback(_csv())


@app.get("/api/health")
def health():
    return {"status": "ok", "source": SOURCE}


@app.get("/api/stores")
def stores():
    df = _df("select * from GEOPULSE_DB.ANALYTICS.V_STORE_FOOTFALL",
             lambda d: d.groupby("storeid").agg(store_latitude=("store_latitude", "first"), store_longitude=("store_longitude", "first"),
                                                pings=("pingid", "size"), unique_devices=("deviceid", "nunique")).reset_index())
    return df.to_dict("records")


@app.get("/api/pings")
def pings(limit: int = Query(20000, ge=1, le=100000)):
    """GPS pings for the map. Sampled so the browser stays fast."""
    df = _df(f"select pingid, deviceid, latitude, longitude, timestamp, storeid from GEOPULSE_DB.RAW.PING_TO_STORE sample ({int(limit)} rows)",
             lambda d: d[["pingid", "deviceid", "latitude", "longitude", "timestamp", "storeid"]].sample(min(limit, len(d)), random_state=1))
    df["timestamp"] = df["timestamp"].astype(str)
    return df.to_dict("records")


@app.get("/api/hourly")
def hourly():
    df = _df("select * from GEOPULSE_DB.ANALYTICS.V_HOURLY_FOOTFALL",
             lambda d: d.assign(hour_of_day=d.timestamp.dt.hour).groupby(["storeid", "hour_of_day"]).agg(
                 pings=("pingid", "size"), unique_devices=("deviceid", "nunique")).reset_index())
    return df.to_dict("records")


@app.get("/api/cannibalization")
def cannibalization():
    """Share of unique devices linked to two or more stores (matches the dbt model)."""
    def local(d):
        per = d.groupby("deviceid").storeid.nunique()
        return pd.DataFrame([{"unique_devices": len(per), "multi_store_devices": int((per >= 2).sum()),
                              "multi_store_pct": round(100 * (per >= 2).mean(), 2)}])
    df = _df("select * from GEOPULSE_DB.ANALYTICS.V_MULTI_STORE_SUMMARY", local)
    return df.iloc[0].to_dict()
