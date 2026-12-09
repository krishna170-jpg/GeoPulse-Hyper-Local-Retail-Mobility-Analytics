"""Member 1 - spatial audit of the GPS-to-store mapping.
Writes spatial_audit_report.csv (one row per check: PASS / WARN / FAIL).
Usage: python member1_movement_analysis/02_spatial_audit.py [path/to/ping_to_store.csv]"""
import pandas as pd
from common import OUT_DIR, haversine_m, load_pings

raw = load_pings()
df = raw.dropna(subset=["TIMESTAMP", "LATITUDE", "LONGITUDE"])
checks = []


def add(name, value, status, note=""):
    checks.append({"CHECK": name, "VALUE": value, "STATUS": status, "NOTE": note})


n = len(raw)
add("Total ping rows", n, "PASS" if n else "FAIL")
add("Rows with missing or unreadable timestamp/coordinates", n - len(df), "PASS" if n == len(df) else "WARN")
add("Duplicate PINGID rows", int(raw.PINGID.duplicated().sum()), "PASS" if not raw.PINGID.duplicated().any() else "FAIL", "PINGID should be unique")
unmapped = int(raw.STOREID.isna().sum() + (raw.STOREID.astype(str).str.strip() == "").sum())
add("Pings without a STOREID", unmapped, "PASS" if unmapped == 0 else "WARN", f"{unmapped / n * 100:.2f}% of rows")
oob = int(((df.LATITUDE.abs() > 90) | (df.LONGITUDE.abs() > 180)).sum())
add("Coordinates outside valid range", oob, "PASS" if oob == 0 else "FAIL")

if {"STORE_LATITUDE", "STORE_LONGITUDE"} <= set(df.columns):
    d = haversine_m(df.LATITUDE, df.LONGITUDE, df.STORE_LATITUDE, df.STORE_LONGITUDE)
    add("Median ping-to-store distance (m)", round(float(d.median()), 1), "PASS")
    add("Pings more than 1,000 m from their store", int((d > 1000).sum()), "PASS" if (d > 1000).sum() == 0 else "WARN", "Check the catchment radius")
elif "DISTANCE_M" in df.columns:
    add("Median ping-to-store distance (m)", round(float(df.DISTANCE_M.median()), 1), "PASS")
    add("Pings more than 1,000 m from their store", int((df.DISTANCE_M > 1000).sum()), "PASS" if (df.DISTANCE_M > 1000).sum() == 0 else "WARN", "Check the catchment radius")

per = df.groupby("DEVICEID").STOREID.nunique()
multi = int((per >= 2).sum())
add("Unique devices", len(per), "PASS")
add("Devices linked to 2 or more stores", multi, "PASS", f"{multi / len(per) * 100:.1f}% of devices")
add("Devices linked to 5 or more stores", int((per >= 5).sum()), "PASS" if (per >= 5).sum() == 0 else "WARN", "Very high counts can mean a catchment radius that is too wide")

OUT_DIR.mkdir(parents=True, exist_ok=True)
rep = pd.DataFrame(checks)
rep.to_csv(OUT_DIR / "spatial_audit_report.csv", index=False)
print(rep.to_string(index=False))
