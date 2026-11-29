"""Step 1: create four messy raw data sources (sample data).

Replace the files in data/raw/ with your real exports and skip this step. The cleaning step
expects the same column names. Every problem injected here (mixed date formats, M/F/Male/Woman,
sq ft vs sq m, rupee symbols, duplicates, GPS glitches) is a problem real exports have.
"""
from datetime import datetime, timedelta

import numpy as np
import pandas as pd

from config import *  # noqa: F401,F403

rng = np.random.default_rng(42)

ZONES = {"Zone A": (26.1445, 91.7362), "Zone B": (26.1500, 91.7450), "Zone C": (26.1380, 91.7280),
         "Zone D": (26.1580, 91.7320), "Zone E": (26.1300, 91.7500)}
ZONE_PULL = {"Zone A": 1.0, "Zone B": 0.8, "Zone C": 1.35, "Zone D": 0.6, "Zone E": 1.05}
N_PINGS_TARGET = 100_000
N_DEVICES = 1_800
N_SURVEY = 2_000
DAYS = pd.date_range(STUDY_START, STUDY_END, freq="D")

CAT_SPELLINGS = {
    "Grocery": ["Grocery", "grocery", "GROCERY", "Grocery ", "Groceries"],
    "Fashion": ["Fashion", "fashion", "Fashion wear", "FASHION", "Apparel"],
    "Electronics": ["Electronics", "electronics", "Electronic", "ELECTRONICS", "Electronics "],
    "Food & Beverage": ["Food & Beverage", "F&B", "food and beverage", "Food&Beverage", "FOOD & BEVERAGE"],
}
DATE_STYLES = ["%Y-%m-%d", "%d/%m/%Y", "%d-%b-%y", "%B %d, %Y", "%d %b %Y"]


def fmt_date(ts, style):
    return pd.Timestamp(ts).strftime(style)


# ------------------------------------------------------------------ stores
def make_stores():
    rows, k = [], 0
    cats = CATEGORIES * 5
    rng.shuffle(cats)
    for z, (lat, lon) in ZONES.items():
        for _ in range(4):
            k += 1
            cat = cats[k - 1]
            area_sqm = {"Grocery": 320, "Fashion": 180, "Electronics": 140, "Food & Beverage": 95}[cat] * rng.uniform(0.7, 1.4)
            rows.append(dict(store_id=f"ST{k:03d}", name=f"{cat.split()[0]} Hub {k}", zone=z, category=cat,
                             lat=lat + rng.normal(0, 0.0028), lon=lon + rng.normal(0, 0.0030), area_sqm=area_sqm,
                             opened=pd.Timestamp("2015-01-01") + timedelta(days=int(rng.integers(0, 3800))),
                             pull=ZONE_PULL[z] * rng.lognormal(0, 0.28), conv=rng.lognormal(0, 0.28)))
    return pd.DataFrame(rows)


def stores_raw(st):
    out = []
    for r in st.itertuples():
        if rng.random() < 0.5:
            area = f"{r.area_sqm / SQFT_TO_SQM:,.0f} sq ft"
        else:
            area = f"{r.area_sqm:.0f} sqm" if rng.random() < 0.7 else f"{r.area_sqm:.0f} m2"
        out.append(dict(StoreID=r.store_id, StoreName=r.name, Area=r.zone, Category=rng.choice(CAT_SPELLINGS[r.category]),
                        Latitude=round(r.lat, 6), Longitude=round(r.lon, 6), FloorArea=area,
                        OpenedOn=fmt_date(r.opened, rng.choice(DATE_STYLES))))
    df = pd.DataFrame(out)
    df.loc[3, "OpenedOn"] = ""                                   # missing date
    lat8, lon8 = df.loc[8, "Latitude"], df.loc[8, "Longitude"]
    df.loc[8, "Latitude"], df.loc[8, "Longitude"] = lon8, lat8    # swapped coordinates
    return pd.concat([df, df.iloc[[6]]], ignore_index=True)       # duplicate row


# ------------------------------------------------------------------ GPS
def make_gps(st):
    hour_w = np.array([.2, .1, .1, .1, .2, .6, 1.5, 2.8, 3.5, 3.2, 3.8, 5.0, 6.0, 5.8, 4.4, 4.2, 5.0, 6.8, 7.4, 6.2, 4.0, 2.2, 1.0, .5])
    hour_p = hour_w / hour_w.sum()
    day_w = np.array([1.35 if d.dayofweek == 5 else 1.25 if d.dayofweek == 6 else 1.0 for d in DAYS])
    day_p = day_w / day_w.sum()
    s_xy = st[["lat", "lon"]].to_numpy()
    pull = st["pull"].to_numpy()
    homes = np.column_stack([26.145 + rng.normal(0, 0.018, N_DEVICES), 91.738 + rng.normal(0, 0.022, N_DEVICES)])
    parts, total, sid = [], 0, 0
    dt = 45.0
    while total < N_PINGS_TARGET:
        sid += 1
        dev = int(rng.integers(0, N_DEVICES))
        start = DAYS[rng.choice(len(DAYS), p=day_p)] + timedelta(hours=int(rng.choice(24, p=hour_p)), minutes=int(rng.integers(0, 60)), seconds=int(rng.integers(0, 60)))
        origin = homes[dev] + rng.normal(0, 0.004, 2)
        to_store = rng.random() < 0.9
        dist_home = np.sqrt(((s_xy[:, 0] - origin[0]) * M_PER_DEG_LAT) ** 2 + ((s_xy[:, 1] - origin[1]) * M_PER_DEG_LON) ** 2) / 1000
        if to_store:
            w = pull * np.exp(-dist_home / 1.5)
            j = int(rng.choice(len(st), p=w / w.sum()))
            dest = s_xy[j] + rng.normal(0, 0.00012, 2)
        else:
            dest = origin + rng.normal(0, 0.01, 2)
        d_m = float(np.sqrt(((dest[0] - origin[0]) * M_PER_DEG_LAT) ** 2 + ((dest[1] - origin[1]) * M_PER_DEG_LON) ** 2))
        dk = d_m / 1000
        probs = [.7, .2, .1] if dk < 1 else [.25, .25, .5] if dk < 2.5 else [.05, .1, .85]
        mode = rng.choice(["walk", "cycle", "drive"], p=probs)
        mu, sd = {"walk": (4.8, .8), "cycle": (14, 3), "drive": (30, 8)}[mode]
        spd = max(2.0, rng.normal(mu, sd))
        n_move = max(2, int(d_m / (spd / 3.6) / dt))
        t = np.linspace(0, 1, n_move, endpoint=False)
        mv = origin[None, :] + (dest - origin)[None, :] * t[:, None]
        mv_speed = np.clip(rng.normal(spd, spd * 0.12, n_move), 1, None)
        n_dwell = int(np.clip(rng.lognormal(np.log(10), 0.5), 2, 45) * 60 / dt) if to_store else 0
        dw = dest[None, :] + rng.normal(0, 0.00013, (n_dwell, 2))
        dw_speed = np.abs(rng.normal(0.4, 0.5, n_dwell))
        xy = np.vstack([mv, dw]) + rng.normal(0, 0.00005, (n_move + n_dwell, 2))
        sp = np.concatenate([mv_speed, dw_speed])
        secs = np.cumsum(np.full(len(xy), dt) + rng.normal(0, 4, len(xy)))
        ts = [start + timedelta(seconds=float(x)) for x in secs]
        parts.append(pd.DataFrame(dict(dev=dev, sess=sid, ts=ts, lat=xy[:, 0], lon=xy[:, 1], speed=sp)))
        total += len(xy)
    g = pd.concat(parts, ignore_index=True).iloc[:N_PINGS_TARGET].copy()
    # Three device vendors export time and speed differently
    vendor = g["dev"] % 3
    ts_out = np.where(vendor == 0, g["ts"].dt.strftime("%Y-%m-%d %H:%M:%S"),
             np.where(vendor == 1, g["ts"].dt.strftime("%d/%m/%Y %H:%M:%S"),
                      ((g["ts"] - pd.Timestamp("1970-01-01") - pd.Timedelta(hours=5, minutes=30)).dt.total_seconds().astype("int64")).astype(str)))
    unit = np.array(["kmh", "mph", "m/s"])[vendor]
    speed = np.where(vendor == 0, g["speed"], np.where(vendor == 1, g["speed"] / MPH_TO_KMH, g["speed"] / MS_TO_KMH))
    out = pd.DataFrame(dict(DeviceID=g["dev"].map(lambda x: f"D{x + 1:04d}"), SessionID=g["sess"].map(lambda x: f"S{x:06d}"),
                            Latitude=g["lat"].round(6).astype(str), Longitude=g["lon"].round(6).astype(str),
                            Timestamp=ts_out, Speed=np.round(speed, 2).astype(str), SpeedUnit=unit))
    n = len(out)
    idx = rng.permutation(n)
    cut = lambda a, b: idx[int(n * a):int(n * b)]
    sw = cut(0.00, 0.006)
    lat_keep = out.loc[sw, "Latitude"].to_numpy().copy()
    out.loc[sw, "Latitude"] = out.loc[sw, "Longitude"].to_numpy()
    out.loc[sw, "Longitude"] = lat_keep                                                           # swapped
    out.loc[cut(0.006, 0.010), ["Latitude", "Longitude"]] = "0.0"                                 # null island
    spk = cut(0.010, 0.015)
    out.loc[spk, "Speed"] = (out.loc[spk, "Speed"].astype(float) * rng.uniform(6, 9, len(spk))).round(2).astype(str)  # speed spikes
    out.loc[cut(0.015, 0.018), "Timestamp"] = ""                                                  # missing time
    out.loc[cut(0.018, 0.020), "DeviceID"] = ""                                                   # missing device
    dups = out.iloc[cut(0.020, 0.024)]
    return pd.concat([out, dups], ignore_index=True).sample(frac=1, random_state=1).reset_index(drop=True)


# ------------------------------------------------------------------ survey
def make_survey(st):
    w = st["pull"].to_numpy()
    probs = w / w.sum()
    female_p = {"Fashion": .64, "Grocery": .56, "Food & Beverage": .50, "Electronics": .38}
    age_mu = {"Fashion": 27, "Electronics": 31, "Food & Beverage": 29, "Grocery": 41}
    spend_mu = {"Grocery": 2400, "Fashion": 3800, "Electronics": 9500, "Food & Beverage": 1500}
    G = {"Male": ["M", "Male", "male", "MALE", "Man", "m"], "Female": ["F", "Female", "female", "FEMALE", "Woman", "f"],
         "Other": ["Other", "Non-binary", "NB"], "Unknown": ["", "NA", "Prefer not to say"]}
    rows = []
    for i in range(N_SURVEY):
        s = st.iloc[int(rng.choice(len(st), p=probs))]
        r = rng.random()
        g = "Other" if r < .02 else "Unknown" if r < .05 else ("Female" if rng.random() < female_p[s.category] else "Male")
        visit = DAYS[int(rng.integers(0, len(DAYS)))]
        age = int(np.clip(rng.normal(age_mu[s.category], 9), 16, 72))
        dob = visit - pd.Timedelta(days=age * 365 + int(rng.integers(0, 365)))
        spend = rng.lognormal(np.log(spend_mu[s.category]), 0.45)
        sp_fmt = rng.choice(["₹{:,.0f}", "{:.0f}", "Rs {:,.0f}", "INR {:.0f}", "{:.1f}K"])
        spend_s = sp_fmt.format(spend / 1000 if sp_fmt.endswith("K") else spend)
        dist = rng.lognormal(np.log(900), 0.6)
        dist_s = rng.choice([f"{dist:.0f} m", f"{dist / 1000:.2f} km", f"{dist / MI_TO_M:.2f} mi", f"{dist:,.0f} m"])
        rows.append(dict(RespondentID=f"R{i + 1:05d}", StoreID=s.store_id, VisitDate=fmt_date(visit, rng.choice(DATE_STYLES)),
                         Gender=rng.choice(G[g]), DateOfBirth=fmt_date(dob, rng.choice(DATE_STYLES)),
                         MonthlySpend=spend_s, DistanceToStore=dist_s))
    df = pd.DataFrame(rows)
    bad = rng.choice(len(df), 12, replace=False)
    df.loc[bad[:6], "DateOfBirth"] = "2031-04-02"        # born in the future
    df.loc[bad[6:], "DateOfBirth"] = "1890-01-15"        # age 130+
    df.loc[rng.choice(len(df), 8, replace=False), "StoreID"] = "ST999"   # unknown store
    return pd.concat([df, df.iloc[:15]], ignore_index=True)               # duplicate respondents


# ------------------------------------------------------------------ sales (POS)
def make_sales(st):
    price = {"Grocery": 180, "Fashion": 1400, "Electronics": 9500, "Food & Beverage": 260}
    rows = []
    for s in st.itertuples():
        others = [c for c in CATEGORIES if c != s.category]
        cats = [s.category] + list(rng.choice(others, 2, replace=False))
        shares = [0.60, 0.25, 0.15]
        style = rng.choice(DATE_STYLES)                       # each store's till software has its own date style
        rev_style = rng.choice(["₹{:,.2f}", "{:.2f}", "Rs. {:,.0f}", "INR {:,.0f}"])
        for d in DAYS:
            base = s.pull * s.conv * 12_000 * (1.3 if d.dayofweek >= 5 else 1.0) * rng.lognormal(0, 0.15)
            for c, sh in zip(cats, shares):
                rev = base * sh * rng.lognormal(0, 0.1)
                units = max(1, int(round(rev / price[c] * rng.normal(1, 0.1))))
                rows.append(dict(StoreID=s.store_id, SaleDate=fmt_date(d, style), ProductCategory=rng.choice(CAT_SPELLINGS[c]),
                                 Units=str(units), Revenue=rev_style.format(rev)))
    df = pd.DataFrame(rows)
    n = len(df)
    idx = rng.permutation(n)
    df.loc[idx[:6], "Revenue"] = "-" + df.loc[idx[:6], "Revenue"]       # negative (refund) rows
    df.loc[idx[6:12], "Revenue"] = ""                                    # missing revenue
    df.loc[idx[12:15], "StoreID"] = "ST999"                              # unknown store
    return pd.concat([df, df.iloc[idx[15:30]]], ignore_index=True)       # duplicates


def main():
    RAW.mkdir(parents=True, exist_ok=True)
    st = make_stores()
    stores_raw(st).to_csv(RAW / "stores.csv", index=False)
    make_gps(st).to_csv(RAW / "gps_pings.csv", index=False)
    make_survey(st).to_csv(RAW / "customer_survey.csv", index=False)
    make_sales(st).to_csv(RAW / "sales_pos.csv", index=False)
    for f in sorted(RAW.glob("*.csv")):
        print(f"  {f.name:<22} {sum(1 for _ in open(f, encoding='utf-8')) - 1:>8,} rows")


if __name__ == "__main__":
    main()
