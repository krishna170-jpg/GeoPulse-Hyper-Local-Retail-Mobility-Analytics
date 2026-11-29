"""Step 2: clean, standardise and validate the four raw sources.

Standardisation rules
  Dates         -> ISO 8601 (YYYY-MM-DD / YYYY-MM-DD HH:MM:SS) in Asia/Kolkata local time; day-first when ambiguous
  Gender        -> Male / Female / Other / Unknown
  Area          -> square metres      Speed -> km/h      Distance -> metres      Money -> rupees (number)
  Category      -> Grocery / Fashion / Electronics / Food & Beverage
Every rule logs how many rows it touched to reports/tables/data_quality_report.csv.
Rows that fail a rule are written to data/rejected/ with the reason, never silently dropped.
"""
import re

import numpy as np
import pandas as pd

from config import *  # noqa: F401,F403

DQ = []   # data-quality log


def log(source, rule_id, rule, checked, affected, action):
    DQ.append(dict(source=source, rule_id=rule_id, rule=rule, rows_checked=int(checked), rows_affected=int(affected),
                   pct_affected=round(100 * affected / max(checked, 1), 2), action=action))


def reject(df, mask, source, reason, rejected):
    """Move rows where mask is True into the rejected pile and return the rest."""
    if mask.any():
        r = df[mask].copy()
        r["reject_reason"] = reason
        rejected.append(r)
    return df[~mask]


# ------------------------------------------------------------------ helpers
def parse_dates(s: pd.Series) -> pd.Series:
    """Parse mixed date strings and 10-digit epoch seconds into naive local (IST) timestamps."""
    s = s.astype("string").str.strip()
    s = s.mask(s == "")
    result = pd.Series(pd.NaT, index=s.index, dtype="datetime64[ns]")
    epoch = s.str.fullmatch(r"\d{10}").fillna(False).astype(bool)
    if epoch.any():
        e = pd.to_datetime(s[epoch].astype("int64"), unit="s", utc=True).dt.tz_convert(TZ).dt.tz_localize(None)
        result.loc[epoch] = e.astype("datetime64[ns]")
    for fmt in DATE_FORMATS:
        todo = result.isna() & s.notna() & ~epoch
        if not todo.any():
            break
        parsed = pd.to_datetime(s[todo], format=fmt, errors="coerce")
        ok = parsed.notna()
        result.loc[parsed.index[ok]] = parsed[ok].astype("datetime64[ns]")
    return result


def norm_key(x) -> str:
    return re.sub(r"[^a-z]", "", str(x).lower())


CATEGORY_MAP = {norm_key(k): v for k, v in {
    "grocery": "Grocery", "groceries": "Grocery", "fashion": "Fashion", "fashionwear": "Fashion", "apparel": "Fashion",
    "electronics": "Electronics", "electronic": "Electronics", "foodbeverage": "Food & Beverage", "fb": "Food & Beverage",
    "foodandbeverage": "Food & Beverage"}.items()}
GENDER_MAP = {"m": "Male", "male": "Male", "man": "Male", "f": "Female", "female": "Female", "woman": "Female",
              "other": "Other", "nonbinary": "Other", "nb": "Other", "": "Unknown", "na": "Unknown", "nan": "Unknown",
              "none": "Unknown", "prefernottosay": "Unknown"}


def std_category(s):
    return s.map(lambda x: CATEGORY_MAP.get(norm_key(x)))


def std_gender(s):
    return s.map(lambda x: GENDER_MAP.get(norm_key(x), "Unknown"))


def parse_money(s: pd.Series) -> pd.Series:
    """'₹12,450.50', 'Rs. 8,407', 'INR 900', '1.2K', '-500' -> numbers. Anything unreadable becomes NaN."""
    def one(x):
        if x is None or str(x).strip() == "":
            return np.nan
        t = str(x).strip().lower()
        m = re.search(r"\d[\d,]*\.?\d*", t)
        if not m:
            return np.nan
        v = float(m.group(0).replace(",", "")) * (1000.0 if t.endswith("k") else 1.0)
        return -v if t.startswith("-") else v
    return s.map(one)


def parse_area_sqm(s: pd.Series) -> pd.Series:
    def one(x):
        m = re.match(r"\s*([\d,\.]+)\s*(sq\.?\s*ft|sqft|ft2|sq\.?\s*m|sqm|m2|m²)", str(x).lower())
        if not m:
            return np.nan
        v = float(m.group(1).replace(",", ""))
        return v * SQFT_TO_SQM if "ft" in m.group(2) else v
    return s.map(one)


def parse_distance_m(s: pd.Series) -> pd.Series:
    def one(x):
        m = re.match(r"\s*([\d,\.]+)\s*(km|mi|m)\b", str(x).lower())
        if not m:
            return np.nan
        v = float(m.group(1).replace(",", ""))
        return v * KM_TO_M if m.group(2) == "km" else v * MI_TO_M if m.group(2) == "mi" else v
    return s.map(one)


def in_bounds(lat, lon):
    return lat.between(LAT_MIN, LAT_MAX) & lon.between(LON_MIN, LON_MAX)


def fix_swapped(df, src, rule_id):
    """If latitude/longitude are swapped and swapping puts the point back in Guwahati, fix it."""
    bad = ~in_bounds(df["latitude"], df["longitude"])
    swapped = bad & in_bounds(df["longitude"], df["latitude"])
    df.loc[swapped, ["latitude", "longitude"]] = df.loc[swapped, ["longitude", "latitude"]].values
    log(src, rule_id, "Latitude and longitude swapped, fixed by swapping back", len(df), swapped.sum(), "fixed")


# ------------------------------------------------------------------ stores
def clean_stores():
    raw = pd.read_csv(RAW / "stores.csv", dtype=str, keep_default_na=False)
    rejected, n0 = [], len(raw)
    d = raw.rename(columns={"StoreID": "store_id", "StoreName": "store_name", "Area": "zone", "Category": "category",
                            "Latitude": "latitude", "Longitude": "longitude"}).copy()
    for c in ["store_id", "store_name", "zone"]:
        d[c] = d[c].str.strip()
    dup = d.duplicated("store_id", keep="first")
    log("stores", "ST01", "Duplicate StoreID, keep first", n0, dup.sum(), "removed")
    d = reject(d, dup, "stores", "duplicate store_id", rejected)
    d["latitude"], d["longitude"] = pd.to_numeric(d["latitude"], errors="coerce"), pd.to_numeric(d["longitude"], errors="coerce")
    fix_swapped(d, "stores", "ST02")
    d["category_raw"] = d["category"]
    d["category"] = std_category(d["category"])
    log("stores", "ST03", "Category spelling standardised to 4 categories", len(d), (d["category_raw"] != d["category"]).sum(), "fixed")
    d = reject(d, d["category"].isna(), "stores", "unknown category", rejected)
    d["floor_area_sqm"] = parse_area_sqm(d["FloorArea"]).round(1)
    log("stores", "ST04", "Floor area converted from sq ft / m2 to sq m", len(d), d["FloorArea"].str.contains("ft", case=False).sum(), "fixed")
    d = reject(d, ~(d["floor_area_sqm"] > 0), "stores", "floor area missing or not positive", rejected)
    d["opened_on"] = parse_dates(d["OpenedOn"])
    log("stores", "ST05", "Opened date missing, kept and left blank", len(d), d["opened_on"].isna().sum(), "flagged")
    future = d["opened_on"] > pd.Timestamp(STUDY_END)
    d = reject(d, future, "stores", "opened after study period", rejected)
    d = reject(d, ~in_bounds(d["latitude"], d["longitude"]), "stores", "coordinates outside Guwahati", rejected)
    d["opened_on"] = d["opened_on"].dt.strftime("%Y-%m-%d")
    out = d[["store_id", "store_name", "zone", "category", "latitude", "longitude", "floor_area_sqm", "opened_on"]]
    save("dim_store", out, rejected, n0)
    return out


# ------------------------------------------------------------------ GPS pings
def clean_gps():
    raw = pd.read_csv(RAW / "gps_pings.csv", dtype=str, keep_default_na=False)
    rejected, n0 = [], len(raw)
    d = raw.rename(columns={"DeviceID": "device_id", "SessionID": "session_id", "Latitude": "latitude",
                            "Longitude": "longitude", "Timestamp": "ts_raw", "Speed": "speed", "SpeedUnit": "unit"}).copy()
    d["device_id"], d["session_id"] = d["device_id"].str.strip(), d["session_id"].str.strip()
    miss = (d["device_id"] == "") | (d["session_id"] == "")
    log("gps_pings", "GP01", "DeviceID or SessionID missing", len(d), miss.sum(), "removed")
    d = reject(d, miss, "gps_pings", "missing device or session id", rejected)
    d["ts"] = parse_dates(d["ts_raw"])
    log("gps_pings", "GP02", "Timestamp missing or unreadable", len(d), d["ts"].isna().sum(), "removed")
    d = reject(d, d["ts"].isna(), "gps_pings", "timestamp missing or unreadable", rejected)
    log("gps_pings", "GP03", "Timestamps in 3 formats (ISO, dd/mm/yyyy, epoch) converted to IST ISO", len(d), len(d), "standardised")
    outside = ~d["ts"].between(pd.Timestamp(STUDY_START), pd.Timestamp(STUDY_END) + pd.Timedelta(days=1))
    log("gps_pings", "GP04", "Timestamp outside the study window", len(d), outside.sum(), "removed")
    d = reject(d, outside, "gps_pings", "timestamp outside study window", rejected)
    d["latitude"], d["longitude"] = pd.to_numeric(d["latitude"], errors="coerce"), pd.to_numeric(d["longitude"], errors="coerce")
    fix_swapped(d, "gps_pings", "GP05")
    bad = ~in_bounds(d["latitude"], d["longitude"])
    log("gps_pings", "GP06", "Coordinates outside Guwahati (for example 0,0)", len(d), bad.sum(), "removed")
    d = reject(d, bad, "gps_pings", "coordinates outside Guwahati", rejected)
    factor = d["unit"].str.lower().map({"kmh": 1.0, "mph": MPH_TO_KMH, "m/s": MS_TO_KMH})
    d["speed_kmh"] = (pd.to_numeric(d["speed"], errors="coerce") * factor).round(2)
    log("gps_pings", "GP07", "Speed converted from mph and m/s to km/h", len(d), (d["unit"].str.lower() != "kmh").sum(), "standardised")
    fast = d["speed_kmh"] > MAX_SPEED_KMH
    log("gps_pings", "GP08", f"Speed above {MAX_SPEED_KMH} km/h (GPS spike)", len(d), fast.sum(), "removed")
    d = reject(d, fast, "gps_pings", "speed spike", rejected)
    dup = d.duplicated(["device_id", "session_id", "ts"], keep="first")
    log("gps_pings", "GP09", "Duplicate ping (same device, session and time)", len(d), dup.sum(), "removed")
    d = reject(d, dup, "gps_pings", "duplicate ping", rejected)
    d = d.sort_values(["device_id", "session_id", "ts"]).reset_index(drop=True)
    d["ping_id"] = np.arange(1, len(d) + 1)
    d["ts_local"] = d["ts"].dt.strftime("%Y-%m-%d %H:%M:%S")
    d["ping_date"] = d["ts"].dt.strftime("%Y-%m-%d")
    d["ping_hour"] = d["ts"].dt.hour
    out = d[["ping_id", "device_id", "session_id", "ts_local", "ping_date", "ping_hour", "latitude", "longitude", "speed_kmh"]]
    save("fact_gps_ping", out, rejected, n0)
    return out


# ------------------------------------------------------------------ survey
def age_band(a):
    return pd.cut(a, [0, 17, 24, 34, 44, 54, 120], labels=["Under 18", "18-24", "25-34", "35-44", "45-54", "55+"]).astype("string")


def clean_survey(stores):
    raw = pd.read_csv(RAW / "customer_survey.csv", dtype=str, keep_default_na=False)
    rejected, n0 = [], len(raw)
    d = raw.rename(columns={"RespondentID": "respondent_id", "StoreID": "store_id"}).copy()
    dup = d.duplicated("respondent_id", keep="first")
    log("customer_survey", "SV01", "Duplicate respondent", n0, dup.sum(), "removed")
    d = reject(d, dup, "customer_survey", "duplicate respondent", rejected)
    orphan = ~d["store_id"].isin(stores["store_id"])
    log("customer_survey", "SV02", "StoreID not found in store list (broken link)", len(d), orphan.sum(), "removed")
    d = reject(d, orphan, "customer_survey", "unknown store_id", rejected)
    d["gender_raw"] = d["Gender"]
    d["gender"] = std_gender(d["Gender"])
    log("customer_survey", "SV03", "Gender standardised (M, male, Man, f, Woman ... to Male/Female/Other/Unknown)", len(d), (d["gender_raw"] != d["gender"]).sum(), "standardised")
    d["visit_date"] = parse_dates(d["VisitDate"])
    log("customer_survey", "SV04", "Visit date missing or unreadable", len(d), d["visit_date"].isna().sum(), "removed")
    d = reject(d, d["visit_date"].isna(), "customer_survey", "visit date unreadable", rejected)
    d["birth_date"] = parse_dates(d["DateOfBirth"])
    d["age"] = ((d["visit_date"] - d["birth_date"]).dt.days / 365.25).round().astype("Int64")
    bad_age = d["age"].isna() | (d["age"] < MIN_AGE) | (d["age"] > MAX_AGE)
    log("customer_survey", "SV05", f"Age outside {MIN_AGE}-{MAX_AGE} or birth date unreadable", len(d), bad_age.sum(), "removed")
    d = reject(d, bad_age, "customer_survey", "impossible age", rejected)
    d["monthly_spend_inr"] = parse_money(d["MonthlySpend"])
    d = reject(d, ~(d["monthly_spend_inr"] >= 0), "customer_survey", "spend missing or negative", rejected)
    log("customer_survey", "SV06", "Spend text (rupee sign, Rs, INR, K) converted to numbers", len(d), len(d), "standardised")
    d["distance_to_store_m"] = parse_distance_m(d["DistanceToStore"]).round(0)
    log("customer_survey", "SV07", "Distance converted from km and miles to metres", len(d), d["DistanceToStore"].str.contains("km|mi", case=False).sum(), "standardised")
    d["age_band"] = age_band(d["age"])
    for c in ["visit_date", "birth_date"]:
        d[c] = d[c].dt.strftime("%Y-%m-%d")
    out = d[["respondent_id", "store_id", "visit_date", "gender", "birth_date", "age", "age_band", "monthly_spend_inr", "distance_to_store_m"]]
    save("fact_survey", out, rejected, n0)
    return out


# ------------------------------------------------------------------ sales
def clean_sales(stores):
    raw = pd.read_csv(RAW / "sales_pos.csv", dtype=str, keep_default_na=False)
    rejected, n0 = [], len(raw)
    d = raw.rename(columns={"StoreID": "store_id"}).copy()
    d["sale_date_parsed"] = parse_dates(d["SaleDate"])
    log("sales_pos", "SA01", "Sale date missing or unreadable", n0, d["sale_date_parsed"].isna().sum(), "removed")
    d = reject(d, d["sale_date_parsed"].isna(), "sales_pos", "sale date unreadable", rejected)
    d["product_category"] = std_category(d["ProductCategory"])
    log("sales_pos", "SA02", "Product category spelling standardised", len(d), (d["ProductCategory"] != d["product_category"]).sum(), "fixed")
    d = reject(d, d["product_category"].isna(), "sales_pos", "unknown product category", rejected)
    orphan = ~d["store_id"].isin(stores["store_id"])
    log("sales_pos", "SA03", "StoreID not found in store list (broken link)", len(d), orphan.sum(), "removed")
    d = reject(d, orphan, "sales_pos", "unknown store_id", rejected)
    d["revenue_inr"] = parse_money(d["Revenue"])
    d["units"] = pd.to_numeric(d["Units"], errors="coerce")
    log("sales_pos", "SA04", "Revenue text (rupee sign, Rs., INR, commas) converted to numbers", len(d), len(d), "standardised")
    bad = ~(d["revenue_inr"] >= 0) | ~(d["units"] >= 0)
    log("sales_pos", "SA05", "Revenue or units missing or negative", len(d), bad.sum(), "removed")
    d = reject(d, bad, "sales_pos", "revenue or units missing or negative", rejected)
    price = d["revenue_inr"] / d["units"].where(d["units"] > 0)
    odd = price.notna() & ~price.between(20, 50_000)
    log("sales_pos", "SA05b", "Revenue per unit outside 20 to 50,000 rupees (probable parsing or entry error)", len(d), odd.sum(), "removed")
    d = reject(d, odd, "sales_pos", "implausible price per unit", rejected)
    d["sale_date"] = d["sale_date_parsed"].dt.strftime("%Y-%m-%d")
    dup = d.duplicated(["store_id", "sale_date", "product_category"], keep="first")
    log("sales_pos", "SA06", "Duplicate row (same store, day and category)", len(d), dup.sum(), "removed")
    d = reject(d, dup, "sales_pos", "duplicate sales row", rejected)
    d = d.sort_values(["sale_date", "store_id", "product_category"]).reset_index(drop=True)
    d["sale_id"] = np.arange(1, len(d) + 1)
    d["units"] = d["units"].astype(int)
    out = d[["sale_id", "store_id", "sale_date", "product_category", "units", "revenue_inr"]]
    save("fact_sales", out, rejected, n0)
    return out


def save(name, df, rejected, n_raw):
    CLEAN.mkdir(parents=True, exist_ok=True)
    REJECTED.mkdir(parents=True, exist_ok=True)
    df.to_csv(CLEAN / f"{name}.csv", index=False)
    rej = pd.concat(rejected, ignore_index=True) if rejected else pd.DataFrame()
    rej.to_csv(REJECTED / f"{name}_rejected.csv", index=False)
    print(f"  {name:<16} raw {n_raw:>9,}  clean {len(df):>9,}  rejected {len(rej):>6,}")


def main():
    stores = clean_stores()
    clean_gps()
    clean_survey(stores)
    clean_sales(stores)
    TABLES.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(DQ).to_csv(TABLES / "data_quality_report.csv", index=False)
    print(f"  data_quality_report.csv ({len(DQ)} rules logged)")


if __name__ == "__main__":
    main()
