"""Member 1 - movement analysis.
Per device: total pings, distance between consecutive pings, time gaps, estimated speed, stores visited.
Usage: python member1_movement_analysis/01_movement_analysis.py [path/to/ping_to_store.csv]"""
import numpy as np
import pandas as pd
from common import OUT_DIR, MAX_SPEED_KMH, haversine_m, load_pings

df = load_pings()
bad_time = int(df["TIMESTAMP"].isna().sum())
df = df.dropna(subset=["TIMESTAMP", "LATITUDE", "LONGITUDE"]).drop_duplicates("PINGID").sort_values(["DEVICEID", "TIMESTAMP"]).reset_index(drop=True)

g = df.groupby("DEVICEID")
df["PREV_LAT"], df["PREV_LON"], df["PREV_TIME"], df["PREV_STORE"] = (g[c].shift() for c in ("LATITUDE", "LONGITUDE", "TIMESTAMP", "STOREID"))
df["DISTANCE_FROM_PREV_M"] = haversine_m(df.PREV_LAT, df.PREV_LON, df.LATITUDE, df.LONGITUDE).round(1)
df["GAP_SECONDS"] = (df["TIMESTAMP"] - df["PREV_TIME"]).dt.total_seconds()
hours = df["GAP_SECONDS"] / 3600
df["SPEED_KMH"] = np.where(hours > 0, df["DISTANCE_FROM_PREV_M"] / 1000 / hours, np.nan).round(2)
df["SPEED_OUTLIER"] = df["SPEED_KMH"] > MAX_SPEED_KMH
df["CHANGED_STORE"] = df["PREV_STORE"].notna() & (df["PREV_STORE"] != df["STOREID"])

detail = df[["PINGID", "DEVICEID", "TIMESTAMP", "STOREID", "PREV_STORE", "DISTANCE_FROM_PREV_M", "GAP_SECONDS", "SPEED_KMH", "SPEED_OUTLIER", "CHANGED_STORE"]]

summary = df.groupby("DEVICEID").agg(
    TOTAL_PINGS=("PINGID", "size"), FIRST_SEEN=("TIMESTAMP", "min"), LAST_SEEN=("TIMESTAMP", "max"),
    ACTIVE_DAYS=("TIMESTAMP", lambda s: s.dt.date.nunique()), STORES_VISITED=("STOREID", "nunique"),
    TOTAL_DISTANCE_M=("DISTANCE_FROM_PREV_M", "sum"), AVG_GAP_MIN=("GAP_SECONDS", lambda s: s.mean() / 60),
    MAX_GAP_MIN=("GAP_SECONDS", lambda s: s.max() / 60), AVG_SPEED_KMH=("SPEED_KMH", "mean"),
    MAX_SPEED_KMH=("SPEED_KMH", "max"), SPEED_OUTLIERS=("SPEED_OUTLIER", "sum"), STORE_CHANGES=("CHANGED_STORE", "sum")).reset_index()
summary["IS_MULTI_STORE"] = summary["STORES_VISITED"] >= 2   # at least two distinct stores in the period
num = summary.select_dtypes('number').columns
summary[num] = summary[num].round(2)

OUT_DIR.mkdir(parents=True, exist_ok=True)
summary.to_csv(OUT_DIR / "device_movement_summary.csv", index=False)
detail.to_csv(OUT_DIR / "ping_movement_detail.csv", index=False)
print(f"{len(df):,} pings, {len(summary):,} devices ({bad_time} rows dropped for an unreadable timestamp)")
print(f"Multi-store devices: {int(summary.IS_MULTI_STORE.sum()):,} ({summary.IS_MULTI_STORE.mean() * 100:.1f}%)")
print(f"Speed outliers (> {MAX_SPEED_KMH} km/h): {int(detail.SPEED_OUTLIER.sum()):,}")
print("Wrote device_movement_summary.csv and ping_movement_detail.csv to", OUT_DIR)
