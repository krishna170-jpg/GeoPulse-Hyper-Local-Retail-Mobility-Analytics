"""GeoPulse mobility analytics.

Pure numpy / pandas (no Streamlit), so every calculation can be tested on its own.
Covers: simulated GPS pings, validation, store catchments, device-to-store association,
overlap (cannibalization indicators), traffic by time, the what-if site simulator,
automatic insights and a rule-based question helper.

All outputs are calculated from the data passed in. Simulated data is clearly simulated.
"""
from __future__ import annotations

import re

import numpy as np
import pandas as pd

BBOX = (26.05, 91.58, 26.25, 91.92)  # south, west, north, east (Guwahati)
ZONES = {  # spread over roughly 8 km so catchments overlap in places, not everywhere
    "Zone A": (26.1445, 91.7362), "Zone B": (26.1700, 91.7650), "Zone C": (26.1150, 91.7000),
    "Zone D": (26.1900, 91.7150), "Zone E": (26.0950, 91.7700),
}
CATEGORIES = ["Grocery", "Fashion", "Electronics", "Food & Beverage", "Health & Beauty", "Home & Furniture"]
PING_COLS = ["DeviceID", "Latitude", "Longitude", "Timestamp"]
STORE_COLS = ["Store", "Name", "Category", "Area", "Address", "Latitude", "Longitude"]
OVERLAP_LEVELS = (50.0, 75.0)  # store overlap rate (%): below 50 Low, 50 to 75 Medium, 75 and above High


# --------------------------------------------------------------------------- geometry
def haversine_m(lat1, lon1, lat2, lon2):
    p = np.pi / 180
    a = np.sin((lat2 - lat1) * p / 2) ** 2 + np.cos(lat1 * p) * np.cos(lat2 * p) * np.sin((lon2 - lon1) * p / 2) ** 2
    return 12742000.0 * np.arcsin(np.sqrt(a))


def circle_polygon(lat: float, lon: float, radius_m: float, n: int = 48) -> list:
    """[lon, lat] ring approximating a circle of radius_m metres."""
    ang = np.linspace(0, 2 * np.pi, n, endpoint=True)
    dlat = radius_m / 111320.0
    dlon = radius_m / (111320.0 * np.cos(np.radians(lat)))
    return [[float(lon + dlon * np.cos(a)), float(lat + dlat * np.sin(a))] for a in ang]


# --------------------------------------------------------------------------- simulated data
def make_stores(n_per_zone: int = 4, seed: int = 5) -> pd.DataFrame:
    """20 simulated stores (4 per zone) so catchments overlap realistically."""
    rng = np.random.default_rng(seed)
    rows, seen = [], {}
    for zone, (la, lo) in ZONES.items():
        for _ in range(n_per_zone):
            cat = str(rng.choice(CATEGORIES))
            key = f"{zone} {cat}"
            seen[key] = seen.get(key, 0) + 1
            name = key if seen[key] == 1 else f"{key} {seen[key]}"
            rows.append({"Name": name, "Category": cat, "Area": zone,
                         "Address": f"{zone}, Guwahati, Assam (simulated)",
                         "Latitude": round(la + rng.normal(0, 0.011), 6), "Longitude": round(lo + rng.normal(0, 0.011), 6)})
    df = pd.DataFrame(rows)
    df.insert(0, "Store", [f"S{i + 1:03d}" for i in range(len(df))])
    return df[STORE_COLS]


def _hour_profile(lunch: float, evening: float, roaming: bool = False) -> np.ndarray:
    h = np.arange(24)
    p = 0.7 * np.exp(-((h - lunch) ** 2) / 10) + np.exp(-((h - evening) ** 2) / 6)
    p = np.where((h >= 8) & (h <= 22), p, p * 0.05)
    p = p / p.sum()
    if roaming:
        flat = np.where((h >= 6) & (h <= 23), 1.0, 0.03)
        p = 0.6 * p + 0.4 * flat / flat.sum()
    return p / p.sum()


def make_pings(stores: pd.DataFrame, n_devices: int = 1000, n_pings: int = 100_000, days: int = 30,
               seed: int = 11, end=None) -> pd.DataFrame:
    """Anonymised simulated pings. Devices live near a zone and visit 1 to 3 nearby stores.
    A small share of rows is deliberately damaged so the validation page has something to find."""
    rng = np.random.default_rng(seed)
    end = pd.Timestamp(end if end is not None else pd.Timestamp.today()).normalize()
    start = end - pd.Timedelta(days=days - 1)
    ns = len(stores)
    slat, slon = stores["Latitude"].to_numpy(float), stores["Longitude"].to_numpy(float)

    zc = np.array(list(ZONES.values()))
    home = zc[rng.integers(0, len(zc), n_devices)] + rng.normal(0, 0.008, (n_devices, 2))
    d_km = haversine_m(home[:, :1], home[:, 1:], slat[None, :], slon[None, :]) / 1000
    pop = rng.lognormal(0, 0.55, ns)
    w = pop[None, :] * np.exp(-d_km / 0.8)
    w /= w.sum(1, keepdims=True)
    kmax = min(3, ns)
    kp = np.array([0.68, 0.22, 0.10])[:kmax]
    k = rng.choice(np.arange(1, kmax + 1), size=n_devices, p=kp / kp.sum())
    visited = -np.ones((n_devices, 3), dtype=int)
    for d in range(n_devices):
        visited[d, :k[d]] = rng.choice(ns, size=k[d], replace=False, p=w[d])

    activity = rng.gamma(2.0, 1.0, n_devices)
    counts = rng.multinomial(n_pings, activity / activity.sum())
    dev = np.repeat(np.arange(n_devices), counts)
    n = len(dev)
    at_store = rng.random(n) < 0.65
    sidx = visited[dev, (rng.random(n) * k[dev]).astype(int)]
    lat = np.where(at_store, slat[sidx] + rng.normal(0, 0.0016, n), home[dev, 0] + rng.normal(0, 0.013, n))
    lon = np.where(at_store, slon[sidx] + rng.normal(0, 0.0016, n), home[dev, 1] + rng.normal(0, 0.013, n))

    dates = start + pd.to_timedelta(np.arange(days), unit="D")
    dayw = np.where(dates.dayofweek >= 4, 1.25, 1.0) * (1 + 0.004 * np.arange(days))
    day = rng.choice(days, size=n, p=dayw / dayw.sum())
    weekend = dates.dayofweek.to_numpy()[day] >= 5
    hour = np.zeros(n, dtype=int)
    for we in (False, True):
        for st_ in (False, True):
            mask = (weekend == we) & (at_store == st_)
            if mask.any():
                prof = _hour_profile(14.5 if we else 12.5, 19 if we else 18, roaming=not st_)
                hour[mask] = rng.choice(24, size=int(mask.sum()), p=prof)
    secs = rng.integers(0, 3600, n)
    ts = start + pd.to_timedelta(day * 86400 + hour * 3600 + secs, unit="s")

    df = pd.DataFrame({"DeviceID": pd.Series(dev + 1).map("D{:04d}".format), "Latitude": lat, "Longitude": lon, "Timestamp": ts})
    df = df.sort_values("Timestamp").reset_index(drop=True)

    # Deliberate damage (about 3% of rows)
    pick = rng.permutation(len(df))
    a, b, c = int(0.010 * len(df)), int(0.006 * len(df)), int(0.005 * len(df))
    miss, bad, away = pick[:a], pick[a:a + b], pick[a + b:a + b + c]
    df.loc[miss[: a // 2], "Latitude"] = np.nan
    df.loc[miss[a // 2:], "Longitude"] = np.nan
    df.loc[bad, ["Latitude", "Longitude"]] = 0.0
    df.loc[away, "Latitude"] = df.loc[away, "Latitude"] + 1.5
    dup = df.iloc[rng.choice(len(df), int(0.005 * len(df)), replace=False)]
    return pd.concat([df, dup], ignore_index=True).sort_values("Timestamp").reset_index(drop=True)


# --------------------------------------------------------------------------- uploads
_ALIASES = {
    "DeviceID": ["deviceid", "device_id", "device", "id", "maid", "ad_id", "user_id"],
    "Latitude": ["latitude", "lat", "y"], "Longitude": ["longitude", "lon", "lng", "long", "x"],
    "Timestamp": ["timestamp", "time", "datetime", "date_time", "ts", "event_time"],
    "Store": ["store", "storeid", "store_id", "id", "code"], "Name": ["name", "store_name", "storename"],
    "Category": ["category", "type", "store_category"], "Area": ["area", "zone", "locality", "neighbourhood"],
    "Address": ["address", "location"],
}


def _canon(df: pd.DataFrame, wanted: list) -> pd.DataFrame:
    low = {re.sub(r"[^a-z0-9_]", "", str(c).lower().replace(" ", "_")): c for c in df.columns}
    rename = {}
    for w in wanted:
        for alias in _ALIASES.get(w, [w.lower()]) + [w.lower()]:
            if alias in low and low[alias] not in rename:
                rename[low[alias]] = w
                break
    return df.rename(columns=rename)


def normalize_pings(df: pd.DataFrame) -> pd.DataFrame:
    d = _canon(df, PING_COLS)
    missing = [c for c in PING_COLS if c not in d.columns]
    if missing:
        raise ValueError("The pings file needs these columns: " + ", ".join(PING_COLS) + ". Missing: " + ", ".join(missing))
    return d[PING_COLS]


def normalize_stores(df: pd.DataFrame) -> pd.DataFrame:
    d = _canon(df, STORE_COLS)
    need = ["Latitude", "Longitude"]
    missing = [c for c in need if c not in d.columns]
    if missing:
        raise ValueError("The stores file needs Latitude and Longitude columns (plus Store, Category and Name if you have them).")
    d["Latitude"] = pd.to_numeric(d["Latitude"], errors="coerce")
    d["Longitude"] = pd.to_numeric(d["Longitude"], errors="coerce")
    d = d.dropna(subset=need).reset_index(drop=True)
    if "Store" not in d.columns:
        d["Store"] = [f"S{i + 1:03d}" for i in range(len(d))]
    d["Store"] = d["Store"].astype(str)
    d = d.drop_duplicates("Store").reset_index(drop=True)
    d["Name"] = d["Name"].astype(str) if "Name" in d.columns else d["Store"]
    d["Category"] = d["Category"].astype(str) if "Category" in d.columns else "Other retail"
    d["Area"] = d["Area"].astype(str) if "Area" in d.columns else "Guwahati"
    d["Address"] = d["Address"].astype(str) if "Address" in d.columns else "Not provided"
    return d[STORE_COLS]


# --------------------------------------------------------------------------- validation
def validate_pings(df: pd.DataFrame, bbox=BBOX):
    """Returns (clean pings, report table). Clean pings gain Date and Hour columns."""
    d = df.copy()
    d["DeviceID"] = d["DeviceID"].astype("string").str.strip()
    d["Latitude"] = pd.to_numeric(d["Latitude"], errors="coerce")
    d["Longitude"] = pd.to_numeric(d["Longitude"], errors="coerce")
    d["Timestamp"] = pd.to_datetime(d["Timestamp"], errors="coerce")
    lat, lon = d["Latitude"], d["Longitude"]
    missing = d[PING_COLS].isna().any(axis=1) | (d["DeviceID"] == "")
    bad = ~missing & ((lat < -90) | (lat > 90) | (lon < -180) | (lon > 180) | ((lat == 0) & (lon == 0)))
    s, w, n, e = bbox
    outside = ~missing & ~bad & ~((lat >= s) & (lat <= n) & (lon >= w) & (lon <= e))
    ok = ~(missing | bad | outside)
    dup = ok & d.duplicated(PING_COLS, keep="first")
    keep = ok & ~dup
    total = len(d)
    rows = [("Records received", total, "Everything in the file."),
            ("Missing values", int(missing.sum()), "A device, coordinate or timestamp is empty or unreadable."),
            ("Invalid coordinates", int(bad.sum()), "Outside the valid range, or exactly 0, 0."),
            ("Outside Guwahati", int(outside.sum()), "Valid coordinates but outside the study area."),
            ("Duplicate pings", int(dup.sum()), "Same device, place and time as an earlier row."),
            ("Valid pings used", int(keep.sum()), "Rows that pass every check.")]
    rep = pd.DataFrame(rows, columns=["Check", "Rows", "What it means"])
    rep["Share %"] = (rep["Rows"] / max(total, 1) * 100).round(2)
    clean = d[keep].copy()
    clean["Date"] = clean["Timestamp"].dt.normalize()
    clean["Hour"] = clean["Timestamp"].dt.hour
    return clean.reset_index(drop=True), rep[["Check", "Rows", "Share %", "What it means"]]


# --------------------------------------------------------------------------- catchment analysis
def level_for(rate: float) -> str:
    if pd.isna(rate):
        return "n/a"
    return "Low" if rate < OVERLAP_LEVELS[0] else ("Medium" if rate < OVERLAP_LEVELS[1] else "High")


def _area_overlap_pct(stores: pd.DataFrame, radius_m: float, n_pts: int = 400) -> np.ndarray:
    """Share of each store's circle that is also inside another store's circle (area based)."""
    m = len(stores)
    out = np.zeros(m)
    if m < 2:
        return out
    i = np.arange(n_pts)
    r = radius_m * np.sqrt((i + 0.5) / n_pts)
    th = i * 2.399963229728653
    dx, dy = r * np.cos(th), r * np.sin(th)
    lat0, lon0 = stores["Latitude"].to_numpy(float), stores["Longitude"].to_numpy(float)
    for s in range(m):
        plat = lat0[s] + dy / 111320.0
        plon = lon0[s] + dx / (111320.0 * np.cos(np.radians(lat0[s])))
        d = haversine_m(plat[:, None], plon[:, None], lat0[None, :], lon0[None, :])
        d[:, s] = np.inf
        out[s] = (d.min(1) <= radius_m).mean() * 100
    return out


def analyze(pings: pd.DataFrame, stores: pd.DataFrame, radius_m: float = 500, min_pings: int = 3) -> dict:
    """Everything the pages need, calculated from the pings and stores passed in."""
    p = pings.reset_index(drop=True)
    st_ = stores.reset_index(drop=True)
    n, m = len(p), len(st_)
    if n == 0 or m == 0:
        return {"empty": True, "pings": p, "stores": st_}
    slat, slon = st_["Latitude"].to_numpy(float), st_["Longitude"].to_numpy(float)
    D = haversine_m(p["Latitude"].to_numpy(float)[:, None], p["Longitude"].to_numpy(float)[:, None],
                    slat[None, :], slon[None, :]).astype(np.float32)
    M = D <= radius_m
    nearest = D.argmin(1)
    near_d = D[np.arange(n), nearest]
    matched = M.any(1)
    codes, uniq = pd.factorize(p["DeviceID"])
    n_dev = len(uniq)

    Mi = pd.DataFrame(M.astype(np.int16))
    cnt = Mi.groupby(codes).sum().reindex(range(n_dev), fill_value=0).to_numpy()
    assoc = cnt >= max(1, int(min_pings))
    per_dev = assoc.sum(1)

    dev_s = assoc.sum(0)
    pings_s = M.sum(0)
    avg_d = np.array([float(D[M[:, s], s].mean()) if pings_s[s] else np.nan for s in range(m)])
    hour_by_store = Mi.groupby(p["Hour"].to_numpy()).sum().reindex(range(24), fill_value=0).to_numpy()
    day_matched = pd.Series(matched.astype(int)).groupby(p["Date"].to_numpy()).sum()
    peak = np.where(pings_s > 0, hour_by_store.argmax(0), -1)

    SD = haversine_m(slat[:, None], slon[:, None], slat[None, :], slon[None, :])
    np.fill_diagonal(SD, np.inf)
    near_stores = (SD < 2 * radius_m).sum(1)
    area_ov = _area_overlap_pct(st_, radius_m)

    multi_dev_s = (assoc & (per_dev >= 2)[:, None]).sum(0)
    rate_s = np.where(dev_s > 0, multi_dev_s / np.maximum(dev_s, 1) * 100, np.nan)

    A = assoc.astype(np.int32)
    shared = A.T @ A
    ii, jj = np.triu_indices(m, k=1)
    pairs = pd.DataFrame({
        "Store A": st_["Store"].to_numpy()[ii], "Store B": st_["Store"].to_numpy()[jj],
        "Name A": st_["Name"].to_numpy()[ii], "Name B": st_["Name"].to_numpy()[jj],
        "Shared devices": shared[ii, jj], "Devices A": dev_s[ii], "Devices B": dev_s[jj],
        "Distance (m)": SD[ii, jj].round(0), "Catchments overlap": SD[ii, jj] < 2 * radius_m,
        "Same category": st_["Category"].to_numpy()[ii] == st_["Category"].to_numpy()[jj],
    })
    smaller = np.minimum(pairs["Devices A"], pairs["Devices B"]).replace(0, np.nan)
    pairs["Overlap % of smaller store"] = (pairs["Shared devices"] / smaller * 100).round(1)
    union = (pairs["Devices A"] + pairs["Devices B"] - pairs["Shared devices"]).replace(0, np.nan)
    pairs["Jaccard %"] = (pairs["Shared devices"] / union * 100).round(1)
    pairs = pairs.sort_values(["Shared devices", "Overlap % of smaller store"], ascending=False).reset_index(drop=True)

    out_st = st_.copy()
    out_st["Unique devices"] = dev_s
    out_st["Matched pings"] = pings_s
    out_st["Avg distance (m)"] = np.round(avg_d, 0)
    out_st["Peak hour"] = peak
    out_st["Overlap rate %"] = np.round(rate_s, 1)
    out_st["Overlap level"] = [level_for(x) for x in rate_s]
    out_st["Nearby stores"] = near_stores
    out_st["Catchment area overlap %"] = np.round(area_ov, 1)

    n_one = int((per_dev >= 1).sum())
    n_multi = int((per_dev >= 2).sum())
    p_out = p.copy()
    p_out["Matched"] = matched
    p_out["NStores"] = M.sum(1).astype(np.int16)
    p_out["Nearest"] = nearest
    p_out["NearestDist"] = near_d
    p_out["DevCode"] = codes
    return {
        "empty": False, "pings": p_out, "stores": out_st, "pairs": pairs, "assoc": assoc, "device_ids": np.asarray(uniq),
        "hour_by_store": hour_by_store, "day_matched": day_matched, "radius": float(radius_m), "min_pings": int(min_pings),
        "kpi": {
            "total_pings": n, "unique_devices": n_dev, "active_stores": int((dev_s > 0).sum()), "stores": m,
            "matched_pings": int(matched.sum()), "match_rate": float(matched.mean() * 100),
            "devices_one": n_one, "devices_multi": n_multi,
            "overlap_rate": float(n_multi / n_one * 100) if n_one else float("nan"),
            "pings_multi_catchment": int((M.sum(1) >= 2).sum()),
        },
    }


def store_hourly(res: dict, store_idx: int) -> pd.DataFrame:
    return pd.DataFrame({"Hour": range(24), "Pings": res["hour_by_store"][:, store_idx]})


def pings_in_store(res: dict, store_idx: int) -> np.ndarray:
    """Boolean mask of pings inside one store's catchment."""
    p = res["pings"]
    s = res["stores"].iloc[store_idx]
    d = haversine_m(p["Latitude"].to_numpy(float), p["Longitude"].to_numpy(float), s["Latitude"], s["Longitude"])
    return d <= res["radius"]


def store_daily(res: dict, store_idx: int) -> pd.DataFrame:
    """Daily matched pings for one store catchment."""
    p = res["pings"]
    inside = pings_in_store(res, store_idx)
    return pd.DataFrame({"Date": p["Date"][inside], "Pings": 1}).groupby("Date", as_index=False).sum()


def compare_stores(res: dict, ids: list) -> pd.DataFrame:
    s = res["stores"].set_index("Store")
    rows = {
        "Category": s["Category"], "Unique devices": s["Unique devices"], "Matched pings": s["Matched pings"],
        "Average distance (m)": s["Avg distance (m)"], "Peak hour": s["Peak hour"].map(lambda h: "n/a" if h < 0 else f"{int(h):02d}:00"),
        "Overlap rate %": s["Overlap rate %"], "Overlap level": s["Overlap level"], "Nearby stores": s["Nearby stores"],
        "Catchment area overlap %": s["Catchment area overlap %"],
    }
    return pd.DataFrame({k: v.reindex(ids) for k, v in rows.items()}).T.astype(str).rename_axis("Metric").reset_index()


# --------------------------------------------------------------------------- scenario simulator
def simulate_site(res: dict, lat: float, lon: float, radius_m: float, category: str) -> dict:
    p, st_, assoc = res["pings"], res["stores"], res["assoc"]
    d = haversine_m(p["Latitude"].to_numpy(float), p["Longitude"].to_numpy(float), lat, lon)
    inside = d <= radius_m
    codes = p["DevCode"].to_numpy()
    n_dev = assoc.shape[0]
    cnt = np.bincount(codes[inside], minlength=n_dev)
    obs = cnt >= max(1, res["min_pings"])
    already = obs & assoc.any(1)
    sd = haversine_m(st_["Latitude"].to_numpy(float), st_["Longitude"].to_numpy(float), lat, lon)
    overlapping = sd < radius_m + res["radius"]
    same_cat = st_["Category"].to_numpy() == category
    devs_existing = st_["Unique devices"].to_numpy()
    n_obs = int(obs.sum())
    return {
        "devices": n_obs, "pings": int(inside.sum()), "devices_already_served": int(already.sum()),
        "devices_new": n_obs - int(already.sum()),
        "shared_pct": float(already.sum() / n_obs * 100) if n_obs else float("nan"),
        "overlapping": st_.loc[overlapping, ["Store", "Name", "Category", "Unique devices"]].assign(**{"Distance (m)": sd[overlapping].round(0)}).sort_values("Distance (m)"),
        "same_category_close": int((overlapping & same_cat).sum()),
        "nearest_same_m": float(sd[same_cat].min()) if same_cat.any() else float("nan"),
        "percentile": float((devs_existing < n_obs).mean() * 100) if len(devs_existing) else float("nan"),
        "median_existing": float(np.median(devs_existing)) if len(devs_existing) else float("nan"),
    }


def suggest_spots(res: dict, k: int = 3, cell_m: float = 300.0) -> pd.DataFrame:
    """High-traffic cells that no existing catchment covers (candidate places to examine, not predictions)."""
    p = res["pings"]
    u = p[~p["Matched"]]
    if u.empty:
        return pd.DataFrame(columns=["Latitude", "Longitude", "Pings outside catchments", "Devices"])
    lat0 = float(p["Latitude"].mean())
    dlat = cell_m / 111320.0
    dlon = cell_m / (111320.0 * np.cos(np.radians(lat0)))
    cy = np.floor(u["Latitude"].to_numpy() / dlat).astype(int)
    cx = np.floor(u["Longitude"].to_numpy() / dlon).astype(int)
    g = (pd.DataFrame({"cy": cy, "cx": cx, "dev": u["DeviceID"].to_numpy()})
         .groupby(["cy", "cx"]).agg(pings=("dev", "size"), devices=("dev", "nunique")).reset_index()
         .sort_values(["devices", "pings"], ascending=False))
    chosen = []
    for _, r in g.iterrows():
        if all(max(abs(r.cy - c.cy), abs(r.cx - c.cx)) >= 2 for c in chosen):
            chosen.append(r)
        if len(chosen) == k:
            break
    return pd.DataFrame({
        "Latitude": [round((c.cy + 0.5) * dlat, 5) for c in chosen], "Longitude": [round((c.cx + 0.5) * dlon, 5) for c in chosen],
        "Pings outside catchments": [int(c.pings) for c in chosen], "Devices": [int(c.devices) for c in chosen]})


# --------------------------------------------------------------------------- insights and questions
def build_insights(res: dict) -> list:
    """Plain statements, written only when the numbers support them."""
    if res.get("empty"):
        return []
    s, pr, k = res["stores"], res["pairs"], res["kpi"]
    out = []
    ranked = s.sort_values("Unique devices", ascending=False)
    if len(ranked) >= 2 and ranked.iloc[0]["Unique devices"] > 0:
        a, b = ranked.iloc[0], ranked.iloc[1]
        gap = int(a["Unique devices"] - b["Unique devices"])
        tail = f"{gap:,} more than {b['Store']}" if gap > 0 else f"level with {b['Store']}"
        out.append(f'{a["Store"]} ({a["Name"]}) has the most matched devices with {int(a["Unique devices"]):,}, {tail}.')
    if not pr.empty and pr.iloc[0]["Shared devices"] > 0:
        t = pr.iloc[0]
        extra = " and their catchments overlap" if t["Catchments overlap"] else ""
        out.append(f'{t["Store A"]} and {t["Store B"]} share {int(t["Shared devices"]):,} devices '
                   f'({t["Overlap % of smaller store"]:.0f}% of the smaller store){extra}. Consider reviewing their shared mobility patterns.')
    hrs = res["hour_by_store"].sum(1)
    if hrs.sum() > 0:
        h = int(hrs.argmax())
        out.append(f"Catchment traffic peaks at {h:02d}:00, with {hrs[h] / hrs.sum() * 100:.0f}% of matched pings in that hour.")
    low = s[s["Unique devices"] < s["Unique devices"].quantile(0.25)] if len(s) >= 4 else s.iloc[0:0]
    if not low.empty:
        out.append(f"{len(low)} stores ({', '.join(low['Store'].head(4))}{'…' if len(low) > 4 else ''}) have low observed traffic compared with the rest.")
    if not np.isnan(k["overlap_rate"]):
        out.append(f'{k["overlap_rate"]:.0f}% of devices seen near a store were associated with two or more stores.')
    return out


def _find_ids(q: str, stores: pd.DataFrame) -> list:
    ids = [s.upper() for s in re.findall(r"\bS\d{3}\b", q, flags=re.I)]
    return [i for i in dict.fromkeys(ids) if i in set(stores["Store"])]


SUGGESTED = ["Which store has the highest number of unique devices?", "Which stores have the most overlapping device associations?",
             "What is the busiest hour?", "Which stores have low observed traffic?", "Explain the catchment overlap results.",
             "What is the data match rate?"]


def answer(question: str, res: dict) -> str:
    """Rule-based helper. It only reads numbers already calculated from the data, so it cannot invent facts."""
    if res.get("empty"):
        return "There is no data for the current filters, so I have nothing to answer from."
    q = question.lower()
    s, pr, k = res["stores"], res["pairs"], res["kpi"]
    ids = _find_ids(question, s)
    if len(ids) >= 2 and ("compare" in q or "vs" in q or "versus" in q or "and" in q):
        t = compare_stores(res, ids[:3])
        return "Side by side:\n\n" + t.to_markdown(index=False) if hasattr(t, "to_markdown") else t.to_string(index=False)
    if len(ids) == 1:
        r = s[s["Store"] == ids[0]].iloc[0]
        pk = "n/a" if r["Peak hour"] < 0 else f'{int(r["Peak hour"]):02d}:00'
        return (f'**{r["Store"]} · {r["Name"]}** ({r["Category"]}): {int(r["Unique devices"]):,} unique devices, '
                f'{int(r["Matched pings"]):,} matched pings, peak hour {pk}, overlap rate {r["Overlap rate %"]}% ({r["Overlap level"]}), '
                f'{int(r["Nearby stores"])} stores with overlapping catchments.')
    if any(w in q for w in ["highest", "most devices", "top store", "busiest store", "best store"]) and "overlap" not in q and "hour" not in q:
        t = s.sort_values("Unique devices", ascending=False).head(3)
        return "Most unique devices: " + "; ".join(f'{r.Store} ({r.Name}) with {int(r["Unique devices"]):,}' for _, r in t.iterrows()) + "."
    if "overlap" in q and ("explain" in q or "mean" in q or "result" in q):
        return (f'A device counts as associated with a store when it has at least {res["min_pings"]} pings within {res["radius"]:.0f} m of it. '
                f'{k["devices_multi"]:,} of {k["devices_one"]:,} associated devices ({k["overlap_rate"]:.0f}%) were linked to two or more stores. '
                'This is a potential cannibalization indicator only: shared devices show shared catchments, not lost sales.')
    if "overlap" in q or "cannibal" in q or "share" in q:
        if pr.empty or pr.iloc[0]["Shared devices"] == 0:
            return "No store pairs share devices with the current filters."
        return "Most shared devices: " + "; ".join(f'{r["Store A"]} & {r["Store B"]} ({int(r["Shared devices"]):,})' for _, r in pr.head(3).iterrows()) + "."
    if "hour" in q or "busiest" in q or "peak" in q:
        hrs = res["hour_by_store"].sum(1)
        return f"The busiest hour is {int(hrs.argmax()):02d}:00." if hrs.sum() else "There are no matched pings to find a peak hour."
    if "low" in q or "quiet" in q or "least" in q:
        t = s.sort_values("Unique devices").head(3)
        return "Lowest observed traffic: " + "; ".join(f'{r.Store} ({int(r["Unique devices"]):,} devices)' for _, r in t.iterrows()) + "."
    if "match" in q or "quality" in q:
        return f'{k["match_rate"]:.1f}% of valid pings ({k["matched_pings"]:,} of {k["total_pings"]:,}) fall inside at least one {res["radius"]:.0f} m catchment.'
    if "device" in q and ("multi" in q or "more than one" in q):
        return f'{k["devices_multi"]:,} devices are associated with more than one store.'
    return "I can answer questions about: " + "; ".join(SUGGESTED) + " You can also name stores, for example 'Compare S001 and S005'."


# --------------------------------------------------------------------------- PDF report
def build_report_pdf(res: dict, info: dict, validation: pd.DataFrame | None = None) -> bytes:
    """One-click PDF summary of the current filters. Needs reportlab (raises ImportError if missing)."""
    import io
    from reportlab.graphics.charts.barcharts import VerticalBarChart
    from reportlab.graphics.shapes import Drawing
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import mm
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

    ss = getSampleStyleSheet()
    h1 = ParagraphStyle("h1", parent=ss["Title"], fontSize=20, alignment=0, spaceAfter=2)
    h2 = ParagraphStyle("h2", parent=ss["Heading2"], fontSize=12.5, spaceBefore=10, spaceAfter=4)
    body = ParagraphStyle("b", parent=ss["BodyText"], fontSize=9, leading=12)
    small = ParagraphStyle("s", parent=body, fontSize=7.5, textColor=colors.HexColor("#667085"))
    blue = colors.HexColor("#257de0")

    def table(rows, widths=None):
        t = Table(rows, colWidths=widths, repeatRows=1)
        t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#EEF3FB")), ("FONTSIZE", (0, 0), (-1, -1), 8),
                               ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"), ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#D0D5DD")),
                               ("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3)]))
        return t

    k, s, pr = res["kpi"], res["stores"], res["pairs"]
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=16 * mm, rightMargin=16 * mm, topMargin=14 * mm, bottomMargin=14 * mm,
                            title="GeoPulse report", author="GeoPulse")
    el = [Paragraph("GeoPulse mobility report", h1),
          Paragraph(f'{info.get("source", "")} GPS data · {info.get("period", "")} · {info.get("radius", 500):.0f} m catchments · '
                    f'a device is linked after {info.get("min_pings", 5)} pings · generated {pd.Timestamp.now():%d %b %Y %H:%M}', small)]
    if info.get("source") == "Simulated":
        el.append(Paragraph("<b>Simulated data.</b> Device counts are simulated devices, not real customers or verified visits.", body))
    el += [Paragraph("Key figures", h2), table([
        ["Total GPS pings", "Unique devices", "Active stores", "Matched pings", "Multi-store devices", "Data match rate"],
        [f'{k["total_pings"]:,}', f'{k["unique_devices"]:,}', f'{k["active_stores"]} of {k["stores"]}', f'{k["matched_pings"]:,}',
         f'{k["devices_multi"]:,}', f'{k["match_rate"]:.1f}%']])]
    notes = build_insights(res)
    if notes:
        el.append(Paragraph("Insights for these filters", h2))
        el += [Paragraph("• " + n, body) for n in notes]
    hrs = res["hour_by_store"].sum(1)
    if hrs.sum() > 0:
        el.append(Paragraph("Matched pings by hour of day", h2))
        d = Drawing(170 * mm, 52 * mm)
        ch = VerticalBarChart()
        ch.x, ch.y, ch.width, ch.height = 10, 12, 160 * mm, 38 * mm
        ch.data = [list(map(float, hrs))]
        ch.categoryAxis.categoryNames = [str(h) for h in range(24)]
        ch.categoryAxis.labels.fontSize = 6
        ch.valueAxis.labels.fontSize = 6
        ch.bars[0].fillColor = blue
        d.add(ch)
        el.append(d)
    top = s.sort_values("Unique devices", ascending=False).head(10)
    el.append(Paragraph("Top stores by unique devices", h2))
    el.append(table([["Store", "Name", "Category", "Devices", "Pings", "Peak", "Overlap"]] +
        [[row["Store"], row["Name"], row["Category"], f'{int(row["Unique devices"]):,}', f'{int(row["Matched pings"]):,}',
          "n/a" if row["Peak hour"] < 0 else f'{int(row["Peak hour"]):02d}:00', f'{row["Overlap rate %"]:.0f}% {row["Overlap level"]}']
         for _, row in top.iterrows()]))
    if not pr.empty:
        el.append(Paragraph("Store pairs sharing the most devices (potential cannibalization indicators)", h2))
        el.append(table([["Store A", "Store B", "Shared devices", "% of smaller store", "Distance (m)", "Catchments overlap"]] +
                        [[r["Store A"], r["Store B"], f'{int(r["Shared devices"]):,}', f'{r["Overlap % of smaller store"]:.0f}%',
                          f'{r["Distance (m)"]:.0f}', "Yes" if r["Catchments overlap"] else "No"] for _, r in pr.head(8).iterrows()]))
        el.append(Paragraph("Shared devices show shared catchments only. GPS proximity cannot show customers switching or sales lost.", small))
    if validation is not None and len(validation):
        el.append(Paragraph("Data validation", h2))
        el.append(table([["Check", "Rows", "Share %"]] + [[r["Check"], f'{int(r["Rows"]):,}', f'{r["Share %"]:.2f}'] for _, r in validation.iterrows()]))
    el.append(Paragraph("Definitions", h2))
    el.append(Paragraph(
        f'A ping is matched when it lies within {info.get("radius", 500):.0f} m of a store (straight-line). A device is associated with a store after '
        f'{info.get("min_pings", 5)} matched pings there. Region-wide overlap rate = devices linked to 2+ stores ÷ devices linked to 1+ stores. '
        'Store overlap rate = devices at the store also linked to another store ÷ devices at the store.', body))
    doc.build(el)
    return buf.getvalue()
