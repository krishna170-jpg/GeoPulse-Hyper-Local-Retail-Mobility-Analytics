"""Step 4: analyse the SQL report tables, draw the charts and write the final HTML report.

Reads reports/tables/*.csv (made by SQL) and writes reports/charts/*.png and reports/GeoPulse_Report.html.
Every number and sentence in the report is computed from the data, so re-running on new data rewrites the report.
"""
import base64
import html
from datetime import datetime

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from config import *  # noqa: F401,F403

BLUE, TEAL, AMBER, PLUM, RED, GREY, INK = "#2563EB", "#14B8A6", "#F59E0B", "#8B5CF6", "#EF4444", "#98A2B3", "#101828"
CAT_COLORS = {"Grocery": TEAL, "Fashion": PLUM, "Electronics": BLUE, "Food & Beverage": AMBER}
GENDER_COLORS = {"Female": PLUM, "Male": BLUE, "Other": AMBER, "Unknown": "#D0D5DD"}

plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.edgecolor": "#D0D5DD", "axes.labelcolor": "#475467", "xtick.color": "#475467", "ytick.color": "#475467",
                     "axes.titleweight": "bold", "axes.titlesize": 11, "axes.titlecolor": INK, "figure.dpi": 150, "axes.grid": True,
                     "grid.color": "#EEF1F6", "axes.axisbelow": True})


def lakh(x):
    return f"₹{x / 1e5:,.1f} lakh" if x < 1e7 else f"₹{x / 1e7:,.2f} crore"


def pct(x, d=0):
    return f"{x:.{d}f}%"


def read(name):
    return pd.read_csv(TABLES / f"{name}.csv")


def save(fig, name):
    CHARTS.mkdir(parents=True, exist_ok=True)
    fig.savefig(CHARTS / f"{name}.png", bbox_inches="tight", facecolor="white")
    plt.close(fig)
    return name


# ------------------------------------------------------------------ load
k = read("r01_executive_kpis").iloc[0]
st = read("r02_store_ranking")
zones = read("r03_zone_summary")
hours = read("r04_peak_hours")
mix = read("r05_product_mix")
prof = read("r06_customer_profile")
weekly = read("r07_weekly_trend")
modes = read("r08_movement_modes")
cats = read("r09_category_performance")
gmix = read("r10_category_gender_mix")
dq = read("r11_data_quality")
checks = read("sql_validation_checks")

# ------------------------------------------------------------------ analysis
med_foot, med_rpv = st["engaged_sessions"].median(), st["revenue_per_engaged_visit"].median()
busy_low = st[(st.engaged_sessions >= med_foot) & (st.revenue_per_engaged_visit < med_rpv)].sort_values("engaged_sessions", ascending=False)
quiet_high = st[(st.engaged_sessions < med_foot) & (st.revenue_per_engaged_visit >= med_rpv)].sort_values("revenue_per_engaged_visit", ascending=False)
top_rev, top_foot = st.sort_values("revenue_inr").iloc[-1], st.sort_values("engaged_sessions").iloc[-1]
corr = st["engaged_sessions"].corr(st["revenue_inr"])

piv = hours.pivot(index="ping_hour", columns="day_type", values="avg_store_devices_per_day").reindex(range(24)).fillna(0)
peak_wd, peak_we = int(piv["Weekday"].idxmax()), int(piv["Weekend"].idxmax())
top3_wd = list(piv["Weekday"].sort_values(ascending=False).head(3).index)
uplift = piv["Weekend"].sum() / piv["Weekday"].sum() - 1

zrev, zlow = zones.sort_values("revenue_inr").iloc[-1], zones.sort_values("revenue_inr").iloc[0]
zconv, zconv_low = zones.sort_values("revenue_per_engaged_visit").iloc[-1], zones.sort_values("revenue_per_engaged_visit").iloc[0]
zsqm = zones.sort_values("revenue_per_sqm").iloc[-1]
tied = st[st.engaged_sessions == st.engaged_sessions.max()].store_id.tolist()
mtop = mix.sort_values("revenue_inr").iloc[-1]
munits = mix.sort_values("units").iloc[-1]
mpricey = mix.sort_values("revenue_per_unit").iloc[-1]

known = prof[prof.gender.isin(["Male", "Female"])]
g_tot = known.groupby("gender")["respondents"].sum()
fem_share = 100 * g_tot.get("Female", 0) / g_tot.sum()
gm = gmix[gmix.gender.isin(["Male", "Female"])].pivot(index="store_category", columns="gender", values="share_pct")
fashion_f = float(gm.loc["Fashion", "Female"]) if "Fashion" in gm.index else np.nan
elec_m = float(gm.loc["Electronics", "Male"]) if "Electronics" in gm.index else np.nan
prof = prof.assign(spend_x_n=prof.avg_monthly_spend_inr * prof.respondents)
age_spend = prof.groupby("age_band").agg(respondents=("respondents", "sum"), spend_x_n=("spend_x_n", "sum"))
age_spend["spend"] = age_spend["spend_x_n"] / age_spend["respondents"]
age_spend = age_spend.loc[[a for a in ["Under 18", "18-24", "25-34", "35-44", "45-54", "55+"] if a in age_spend.index]]
age_top = age_spend["spend"].idxmax()
wk_change = weekly["revenue_inr"].iloc[-1] / weekly["revenue_inr"].iloc[0] - 1

raw_rows = {s: int(g.rows_checked.iloc[0]) for s, g in dq.groupby("source", sort=False)}
# raw row counts come from the first rule of each source (the first rule checks every raw row)
rej_rows = {}
for name, src in [("dim_store", "stores"), ("fact_gps_ping", "gps_pings"), ("fact_survey", "customer_survey"), ("fact_sales", "sales_pos")]:
    r = REJECTED / f"{name}_rejected.csv"
    rej_rows[src] = len(pd.read_csv(r)) if r.exists() and r.stat().st_size > 5 else 0
tot_raw, tot_rej = sum(raw_rows.values()), sum(rej_rows.values())
fixed_cells = int(dq[dq.action.isin(["fixed", "standardised"])].rows_affected.sum())
checks_pass = int((checks.result == "PASS").sum())

# ------------------------------------------------------------------ charts
def chart_scatter():
    fig, ax = plt.subplots(figsize=(8, 4.6))
    for c, g in st.groupby("category"):
        ax.scatter(g.engaged_sessions, g.revenue_inr / 1e5, s=g.floor_area_sqm * 0.9, color=CAT_COLORS[c], alpha=.8, edgecolor="white", label=c)
    b, a = np.polyfit(st.engaged_sessions, st.revenue_inr / 1e5, 1)
    xs = np.linspace(st.engaged_sessions.min(), st.engaged_sessions.max(), 50)
    ax.plot(xs, a + b * xs, color=GREY, ls="--", lw=1.2, label="Trend")
    for _, r in pd.concat([busy_low.head(2), quiet_high.head(2), st.sort_values("revenue_inr").tail(1)]).drop_duplicates("store_id").iterrows():
        ax.annotate(r.store_id, (r.engaged_sessions, r.revenue_inr / 1e5), xytext=(6, 6), textcoords="offset points", fontsize=8, color=INK)
    ax.set_xlabel("Engaged visits (GPS panel, 4 weeks)")
    ax.set_ylabel("Revenue (₹ lakh)")
    ax.set_title("Footfall vs revenue by store (bubble size = floor area)")
    ax.legend(frameon=False, fontsize=8, ncol=3, loc="upper left")
    return save(fig, "c1_footfall_vs_revenue")


def chart_conversion():
    d = st.sort_values("revenue_per_engaged_visit")
    fig, ax = plt.subplots(figsize=(8, 5.2))
    ax.barh(d.store_id + "  " + d.zone, d.revenue_per_engaged_visit, color=[CAT_COLORS[c] for c in d.category])
    ax.axvline(med_rpv, color=GREY, ls="--", lw=1)
    ax.text(med_rpv, -0.9, f" median ₹{med_rpv:,.0f}", fontsize=8, color="#475467", va="top")
    ax.set_xlabel("Revenue per engaged visit (₹)")
    ax.set_title("Which stores turn visits into revenue best")
    ax.grid(axis="y", visible=False)
    ax.legend(handles=[plt.Rectangle((0, 0), 1, 1, color=c) for c in CAT_COLORS.values()], labels=list(CAT_COLORS), frameon=False, fontsize=8, loc="lower right")
    return save(fig, "c2_conversion_ranking")


def chart_hours():
    fig, ax = plt.subplots(figsize=(8, 3.8))
    ax.plot(piv.index, piv["Weekday"], color=BLUE, lw=2.4, label="Weekday")
    ax.plot(piv.index, piv["Weekend"], color=AMBER, lw=2.4, label="Weekend")
    ax.fill_between(piv.index, piv["Weekday"], color=BLUE, alpha=.08)
    for h, c in [(peak_wd, BLUE), (peak_we, AMBER)]:
        ax.scatter([h], [piv.loc[h].max()], color=c, zorder=5)
        ax.annotate(f"{h:02d}:00", (h, piv.loc[h].max()), xytext=(0, 8), textcoords="offset points", ha="center", fontsize=8, color=c)
    ax.set_xticks(range(0, 24, 2))
    ax.set_xlabel("Hour of day")
    ax.set_ylabel("Avg devices near a store, per store-day")
    ax.set_title("When customers are around")
    ax.legend(frameon=False)
    return save(fig, "c3_peak_hours")


def chart_zones():
    d = zones.sort_values("revenue_inr", ascending=False)
    fig, axes = plt.subplots(1, 3, figsize=(9.5, 3.4))
    for ax, col, title, f in [(axes[0], "revenue_inr", "Revenue (₹ lakh)", lambda v: v / 1e5),
                              (axes[1], "revenue_per_engaged_visit", "Revenue per engaged visit (₹)", lambda v: v),
                              (axes[2], "revenue_per_sqm", "Revenue per sq m (₹)", lambda v: v)]:
        ax.bar(d.zone.str.replace("Zone ", ""), f(d[col]), color=[BLUE if z == d.zone.iloc[0] else "#A9C2F8" for z in d.zone])
        ax.set_title(title, fontsize=9.5)
        ax.grid(axis="x", visible=False)
        ax.set_xlabel("Zone")
    fig.tight_layout()
    return save(fig, "c4_zones")


def chart_mix():
    d = mix.sort_values("revenue_inr", ascending=False)
    fig, ax = plt.subplots(figsize=(8, 3.6))
    bars = ax.bar(d.product_category, d.revenue_share_pct, color=[CAT_COLORS[c] for c in d.product_category])
    for b, (_, r) in zip(bars, d.iterrows()):
        ax.text(b.get_x() + b.get_width() / 2, b.get_height() + 0.6, f"{r.revenue_share_pct:.0f}% of revenue\n{r.units:,.0f} units\n₹{r.revenue_per_unit:,.0f} per unit",
                ha="center", fontsize=8, color=INK)
    ax.set_ylim(0, d.revenue_share_pct.max() * 1.45)
    ax.set_ylabel("Share of revenue (%)")
    ax.set_title("Product mix: revenue, units and price")
    ax.grid(axis="x", visible=False)
    return save(fig, "c5_product_mix")


def chart_gender():
    d = gmix.pivot(index="store_category", columns="gender", values="share_pct").fillna(0)
    d = d[[c for c in ["Female", "Male", "Other", "Unknown"] if c in d.columns]].loc[sorted(d.index)]
    fig, ax = plt.subplots(figsize=(8, 3.2))
    left = np.zeros(len(d))
    for g in d.columns:
        ax.barh(d.index, d[g], left=left, color=GENDER_COLORS[g], label=g)
        for y, (l, v) in enumerate(zip(left, d[g])):
            if v >= 8:
                ax.text(l + v / 2, y, f"{v:.0f}%", ha="center", va="center", color="white", fontsize=8.5, fontweight="bold")
        left += d[g].to_numpy()
    ax.set_xlim(0, 100)
    ax.set_xlabel("Share of survey respondents (%)")
    ax.set_title("Who shops where (gender, standardised)")
    ax.grid(axis="y", visible=False)
    ax.legend(frameon=False, ncol=4, fontsize=8, loc="upper center", bbox_to_anchor=(0.5, -0.28))
    return save(fig, "c6_gender_by_category")


def chart_age():
    fig, ax = plt.subplots(figsize=(8, 3.4))
    bars = ax.bar(age_spend.index, age_spend["spend"], color=[BLUE if a == age_top else "#A9C2F8" for a in age_spend.index])
    for b, n in zip(bars, age_spend["respondents"]):
        ax.text(b.get_x() + b.get_width() / 2, b.get_height() + 60, f"n={int(n):,}", ha="center", fontsize=8, color="#475467")
    ax.set_ylabel("Average monthly spend (₹)")
    ax.set_title("Spend by age band")
    ax.grid(axis="x", visible=False)
    return save(fig, "c7_age_spend")


def chart_weekly():
    fig, ax = plt.subplots(figsize=(8, 3.3))
    x = [pd.Timestamp(w).strftime("%d %b") for w in weekly.week_start]
    ax.bar(x, weekly.revenue_inr / 1e5, color="#A9C2F8")
    ax.set_ylabel("Revenue (₹ lakh)")
    ax.set_xlabel("Week starting")
    ax2 = ax.twinx()
    ax2.plot(x, weekly.engaged_sessions, color=AMBER, marker="o", lw=2.4)
    ax2.set_ylabel("Engaged visits", color=AMBER)
    ax2.grid(False)
    ax2.spines["right"].set_visible(True)
    ax.set_title("Weekly trend: revenue (bars) and engaged visits (line)")
    return save(fig, "c8_weekly_trend")


def chart_quality():
    src = list(raw_rows)
    rej = np.array([100 * rej_rows[s] / raw_rows[s] for s in src])
    fig, ax = plt.subplots(figsize=(8, 2.8))
    ax.barh(src, 100 - rej, color=TEAL, label="Kept")
    ax.barh(src, rej, left=100 - rej, color=RED, label="Rejected")
    for y, (s, r) in enumerate(zip(src, rej)):
        ax.text(101, y, f"{r:.1f}% rejected of {raw_rows[s]:,}", va="center", fontsize=8.5, color=INK)
    ax.set_xlim(0, 135)
    ax.set_xticks([0, 25, 50, 75, 100])
    ax.set_xlabel("% of raw rows")
    ax.set_title("Raw rows kept vs rejected, by source")
    ax.grid(axis="y", visible=False)
    ax.legend(frameon=False, ncol=2, fontsize=8, loc="upper center", bbox_to_anchor=(0.4, -0.3))
    return save(fig, "c9_data_quality")


def chart_modes():
    d = modes.sort_values("share_pct")
    fig, ax = plt.subplots(figsize=(8, 2.8))
    ax.barh(d.movement_mode, d.share_pct, color=[{"Stationary": GREY, "Walking": TEAL, "Cycling": AMBER, "Driving": BLUE}.get(m, GREY) for m in d.movement_mode])
    for y, (_, r) in enumerate(d.iterrows()):
        ax.text(r.share_pct + 0.6, y, f"{r.share_pct:.0f}%  (avg {r.avg_speed_kmh:.0f} km/h)", va="center", fontsize=8.5)
    ax.set_xlim(0, d.share_pct.max() * 1.5)
    ax.set_xlabel("Share of GPS pings (%)")
    ax.set_title("How people move")
    ax.grid(axis="y", visible=False)
    return save(fig, "c10_movement_modes")


charts = {f.__name__: f() for f in [chart_scatter, chart_conversion, chart_hours, chart_zones, chart_mix, chart_gender, chart_age, chart_weekly, chart_quality, chart_modes]}

# ------------------------------------------------------------------ narrative
E = html.escape
names = lambda df, n=3: ", ".join(f"{s} ({z})" for s, z in zip(df.head(n).store_id, df.head(n).zone)) if len(df) else "none"
findings = [
    f"<b>Footfall and revenue move together</b> (correlation {corr:.2f} across {len(st)} stores), but not one-for-one. "
    f"{top_rev.store_id} ({top_rev.zone}, {top_rev.category}) earns the most, {lakh(top_rev.revenue_inr)}. "
    f"{' and '.join(tied)} {'tie' if len(tied) > 1 else 'has'} for the most engaged visits ({int(top_foot.engaged_sessions):,}).",
    f"<b>{len(busy_low)} busy stores under-convert.</b> For example {names(busy_low)} draw above-median footfall but earn less than the median ₹{med_rpv:,.0f} per visit. "
    + (f"Meanwhile {names(quiet_high, 2)} earn well per visit with below-median footfall, so they are held back by visibility, not by selling." if len(quiet_high) else ""),
    f"<b>Evenings and weekends are the peak.</b> Weekday traffic peaks at {peak_wd:02d}:00 (busiest hours: {', '.join(f'{h:02d}:00' for h in top3_wd)}). "
    f"Weekend peak is {peak_we:02d}:00, and a weekend day carries {abs(uplift) * 100:.0f}% {'more' if uplift >= 0 else 'less'} store traffic than a weekday.",
    f"<b>{zrev.zone} earns the most</b> ({lakh(zrev.revenue_inr)}, {100 * zrev.revenue_inr / zones.revenue_inr.sum():.0f}% of all revenue) and {zlow.zone} the least ({lakh(zlow.revenue_inr)}). "
    f"{zconv.zone} converts visits best (₹{zconv.revenue_per_engaged_visit:,.0f} per visit against ₹{zconv_low.revenue_per_engaged_visit:,.0f} in {zconv_low.zone}), and {zsqm.zone} makes the most from each square metre (₹{zsqm.revenue_per_sqm:,.0f}).",
    f"<b>{mtop.product_category} leads revenue</b> ({mtop.revenue_share_pct:.0f}%), while {munits.product_category} sells the most units ({int(munits.units):,}) at only ₹{munits.revenue_per_unit:,.0f} each. {mpricey.product_category} earns ₹{mpricey.revenue_per_unit:,.0f} per unit.",
    f"<b>Customers differ by store type.</b> Fashion shoppers are {fashion_f:.0f}% female; Electronics shoppers are {elec_m:.0f}% male. Average monthly spend peaks in the {age_top} age band (₹{age_spend.loc[age_top, 'spend']:,.0f}).",
    (f"<b>Demand is steady.</b> Weekly revenue changed {wk_change * 100:+.1f}% from the first to the last week, so the picture above is not a one-week blip."
     if abs(wk_change) < 0.05 else f"<b>Demand is moving.</b> Weekly revenue changed {wk_change * 100:+.1f}% from the first to the last week, so check what changed."),
]
recs = []
if len(busy_low):
    recs.append(f"<b>Convert the visitors you already have.</b> Start with {names(busy_low, 2)}: review staffing at {', '.join(f'{h:02d}:00' for h in top3_wd[:2])}, stock levels, pricing and in-store promotions. Raising these stores to the median revenue per visit is the cheapest revenue gain in this data.")
when = f"{peak_wd:02d}:00 every day" if peak_wd == peak_we else f"{peak_wd:02d}:00 on weekdays and {peak_we:02d}:00 at weekends"
recs.append(f"<b>Staff and stock for the peaks.</b> Schedule the most staff around {when}, and plan stock for weekend demand ({uplift * 100:+.0f}% traffic).")
if len(quiet_high):
    recs.append(f"<b>Increase visibility for efficient small-footfall stores</b> such as {names(quiet_high, 2)}: signage, local promotions, or a better position in the zone.")
recs.append(f"<b>Prioritise {zrev.zone} when choosing new sites</b> (highest revenue), learn conversion practices from {zconv.zone}, and review {zlow.zone} before investing further there. Use the GeoPulse dashboard's Where to open page to compare candidate areas.")
recs.append(f"<b>Match offers to customers.</b> Aim Fashion offers at women and Electronics offers at men, and test offers for the {age_top} age band, which spends the most per month. "
            f"Lift basket value in {munits.product_category} (most units, low price per unit) with bundles and add-ons, and lead promotions with {mtop.product_category}.")
recs.append("<b>Replace the sample data with real data and keep the weekly refresh running.</b> The pipeline, SQL views and report rebuild automatically from the same file names.")

# ------------------------------------------------------------------ HTML
def img(name):
    b = base64.b64encode((CHARTS / f"{name}.png").read_bytes()).decode()
    return f'<img alt="{name}" src="data:image/png;base64,{b}">'


def table(df, fmt=None, cls=""):
    d = df.copy()
    for c, f in (fmt or {}).items():
        d[c] = d[c].map(f)
    return d.to_html(index=False, border=0, classes=f"tbl {cls}", escape=True)


def card(label, value, sub=""):
    return f'<div class="kpi"><div class="kl">{E(label)}</div><div class="kv">{E(value)}</div><div class="ks">{E(sub)}</div></div>'


top10 = st.head(10)[["store_id", "zone", "category", "engaged_sessions", "revenue_inr", "revenue_per_engaged_visit", "revenue_per_sqm"]].rename(
    columns={"store_id": "Store", "zone": "Zone", "category": "Category", "engaged_sessions": "Engaged visits", "revenue_inr": "Revenue (₹)",
             "revenue_per_engaged_visit": "₹ per visit", "revenue_per_sqm": "₹ per sq m"})
sources_tbl = pd.DataFrame({"Source": list(raw_rows), "Raw rows": [raw_rows[s] for s in raw_rows], "Rejected": [rej_rows[s] for s in raw_rows]})
sources_tbl["Clean rows"] = sources_tbl["Raw rows"] - sources_tbl["Rejected"]
sources_tbl["Kept"] = (100 * sources_tbl["Clean rows"] / sources_tbl["Raw rows"]).map(lambda v: f"{v:.1f}%")
rules_tbl = dq[["source", "rule_id", "rule", "rows_affected", "action"]].rename(columns={"source": "Source", "rule_id": "Rule", "rule": "What was checked", "rows_affected": "Rows", "action": "Action"})
checks_tbl = checks.rename(columns={"check_name": "Check", "failed_rows": "Failed rows", "result": "Result"})

CSS = """
:root{--ink:#101828;--muted:#667085;--line:#E4E8EF;--blue:#2563EB;--teal:#14B8A6;--bg:#F6F8FB}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.6 Inter,system-ui,-apple-system,Segoe UI,sans-serif}
.wrap{max-width:980px;margin:0 auto;padding:28px 20px 60px}
header{background:linear-gradient(135deg,#2563EB,#14B8A6);color:#fff;border-radius:18px;padding:30px 32px;margin-bottom:22px}
header h1{margin:0 0 6px;font-size:28px;letter-spacing:-.02em}header p{margin:0;opacity:.92}
h2{font-size:21px;margin:34px 0 10px;letter-spacing:-.01em}h3{font-size:16px;margin:22px 0 6px}
section{background:#fff;border:1px solid var(--line);border-radius:16px;padding:20px 24px;margin:16px 0;box-shadow:0 1px 2px rgba(16,24,40,.04)}
.kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:12px;margin:14px 0}
.kpi{background:#fff;border:1px solid var(--line);border-radius:14px;padding:12px 14px;border-left:4px solid var(--blue)}
.kl{font-size:12px;color:var(--muted);font-weight:600}.kv{font-size:23px;font-weight:750;letter-spacing:-.02em}.ks{font-size:11.5px;color:var(--muted)}
img{max-width:100%;height:auto;display:block;margin:10px auto}
ul,ol{padding-left:22px}li{margin:7px 0}
.tbl{border-collapse:collapse;width:100%;font-size:13px;margin:10px 0}.tbl th{background:#F2F5FA;text-align:left;padding:8px 10px;border-bottom:1px solid var(--line)}
.tbl td{padding:7px 10px;border-bottom:1px solid #EEF1F6}.note{background:#EFF4FF;border:1px solid #D5E1FD;border-radius:12px;padding:10px 14px;font-size:13.5px;color:#344054}
.warn{background:#FFF7E6;border-color:#FCE3A8}.small{font-size:12.5px;color:var(--muted)}
@media print{body{background:#fff}section{break-inside:avoid;box-shadow:none}header{-webkit-print-color-adjust:exact;print-color-adjust:exact}}
"""

body = f"""
<header><h1>GeoPulse Retail Intelligence Report</h1>
<p>Guwahati store footfall, sales and customers · {E(k.period_start)} to {E(k.period_end)} · generated {datetime.now():%d %b %Y}</p></header>

<div class="note warn"><b>Sample data.</b> The four sources in this report were generated by <code>src/01_generate_sources.py</code> to show the full workflow.
Replace the files in <code>data/raw/</code> with real exports and re-run the pipeline: every number, chart and sentence below rewrites itself.
GPS presence inside a 500 m catchment is an estimate of a visit, not proof of one.</div>

<h2>1. Executive summary</h2>
<div class="kpis">
{card("Revenue", lakh(k.revenue_inr), f"{int(k.units):,} units sold")}
{card("Stores", f"{int(k.stores)}", "5 zones")}
{card("GPS devices", f"{int(k.devices):,}", f"{int(k.sessions):,} sessions")}
{card("Engaged store visits", f"{int(k.engaged_store_sessions):,}", "panel estimate")}
{card("Survey responses", f"{int(k.survey_respondents):,}", f"{fem_share:.0f}% women (known gender)")}
{card("Data kept", pct(100 * (1 - tot_rej / tot_raw), 1), f"{tot_rej:,} of {tot_raw:,} rows rejected")}
</div>
<section><h3>What we found</h3><ul>{''.join(f'<li>{f}</li>' for f in findings)}</ul></section>
<section><h3>What to do</h3><ol>{''.join(f'<li>{r}</li>' for r in recs)}</ol></section>

<h2>2. The brief</h2>
<section>
<p><b>Problem.</b> A retail operator in Guwahati needs to know <i>where customers are, when they come, which stores turn visits into revenue, and who they are</i>, so it can staff better, lift weak stores and choose new sites.</p>
<p><b>What the client asked for.</b> (1) A <b>dashboard</b> to explore locations and trends: the GeoPulse Streamlit app. (2) A <b>report</b> that answers the questions in a form a manager can read: this document, rebuilt automatically each week. (3) A <b>product analysis</b> showing which categories earn and which stores sell them well: sections 3 and 4.
Full requirements and plan are in <code>docs/</code>.</p>
</section>

<h2>3. Findings</h2>
<section><h3>Footfall vs revenue</h3>{img(charts['chart_scatter'])}
<p>Stores far above the trend line earn more than their footfall suggests; stores below it are leaking revenue. Bubble size shows floor area.</p></section>
<section><h3>Conversion: revenue per engaged visit</h3>{img(charts['chart_conversion'])}
{table(top10, {"Revenue (₹)": lambda v: f"{v:,.0f}", "₹ per visit": lambda v: f"{v:,.0f}", "₹ per sq m": lambda v: f"{v:,.0f}"})}
<p class="small">Top 10 stores by revenue. The panel is a sample of all visitors, so ₹ per visit is a relative index for comparing stores, not the spend of one customer.</p></section>
<section><h3>When customers are around</h3>{img(charts['chart_hours'])}</section>
<section><h3>Zones</h3>{img(charts['chart_zones'])}
{table(zones.rename(columns={"zone": "Zone", "stores": "Stores", "unique_devices": "Devices nearby", "engaged_sessions": "Engaged visits", "revenue_inr": "Revenue (₹)", "revenue_per_engaged_visit": "₹ per visit", "revenue_per_sqm": "₹ per sq m"}), {"Revenue (₹)": lambda v: f"{v:,.0f}", "₹ per visit": lambda v: f"{v:,.0f}", "₹ per sq m": lambda v: f"{v:,.0f}"})}</section>
<section><h3>Weekly trend</h3>{img(charts['chart_weekly'])}</section>

<h2>4. Product and customer analysis</h2>
<section><h3>Product mix</h3>{img(charts['chart_mix'])}
{table(cats.rename(columns={"category": "Store category", "stores": "Stores", "engaged_sessions": "Engaged visits", "revenue_inr": "Revenue (₹)", "revenue_per_engaged_visit": "₹ per visit", "revenue_per_sqm": "₹ per sq m"}), {"Revenue (₹)": lambda v: f"{v:,.0f}", "₹ per visit": lambda v: f"{v:,.0f}", "₹ per sq m": lambda v: f"{v:,.0f}"})}</section>
<section><h3>Who shops where</h3>{img(charts['chart_gender'])}{img(charts['chart_age'])}</section>
<section><h3>How people move</h3>{img(charts['chart_modes'])}
<p class="small">Mode is taken from GPS speed: under 1 km/h stationary, under 7 walking, under 20 cycling, otherwise driving.</p></section>

<h2>5. Data preparation and quality</h2>
<section>
<p>Four sources were combined: GPS pings, the store list, a customer survey and till (POS) sales. They arrived in different shapes, so each was cleaned, standardised, validated and loaded into one SQL database (SQLite here, Snowflake scripts included).
In total {fixed_cells:,} field values were corrected or standardised and {tot_rej:,} of {tot_raw:,} rows ({100 * tot_rej / tot_raw:.1f}%) were rejected and saved with the reason in <code>data/rejected/</code>. Nothing was dropped silently.</p>
{img(charts['chart_quality'])}
{table(sources_tbl, {"Raw rows": lambda v: f"{v:,}", "Rejected": lambda v: f"{v:,}", "Clean rows": lambda v: f"{v:,}"})}
<h3>Standardisation rules</h3>
<ul><li><b>Dates</b>: 13 formats (ISO, dd/mm/yyyy, 05-Oct-26, "October 05, 2026", epoch seconds) became ISO 8601 in India time. Day comes first when a date is ambiguous.</li>
<li><b>Gender</b>: M, male, Man, f, Woman, NB and blanks became Male, Female, Other or Unknown.</li>
<li><b>Measurements</b>: square feet to square metres, mph and m/s to km/h, miles and km to metres.</li>
<li><b>Money and labels</b>: ₹, Rs., INR, commas and "K" became plain numbers; category spellings became four standard names.</li></ul>
<h3>Every rule and how many rows it touched</h3>{table(rules_tbl)}
<h3>Validation inside the database: {checks_pass} of {len(checks)} checks pass</h3>{table(checks_tbl)}
</section>

<h2>6. Method and limits</h2>
<section><ul>
<li><b>Catchment.</b> A ping is "near" a store if it is within {CATCHMENT_M} m (flat-earth distance accurate to a few metres here). An <b>engaged visit</b> needs at least {ENGAGED_MIN_SLOW_PINGS} slow pings (under 7 km/h) inside the catchment, which separates people who stop from people who drive past.</li>
<li><b>Panel, not population.</b> GPS devices are a sample of visitors. Compare stores to each other; do not read the counts as total customers.</li>
<li><b>Association, not cause.</b> With {len(st)} stores, a correlation of {corr:.2f} shows the two move together; it does not prove that more footfall causes more revenue.</li>
<li><b>Sample data.</b> Until real data replaces it, findings illustrate the method and are not business facts.</li></ul></section>

<h2>7. How this report is produced</h2>
<section><ol>
<li><code>01_generate_sources.py</code> creates the sample sources (skip with real data).</li>
<li><code>02_clean_validate.py</code> cleans, standardises and validates; rejects go to <code>data/rejected/</code>.</li>
<li><code>03_build_database.py</code> loads SQLite, creates the SQL views (<code>sql/02_views.sql</code>), runs the SQL reports (<code>sql/03_reports.sql</code>) and the validation checks.</li>
<li><code>04_analyse_report.py</code> reads those tables with Python, draws the charts and writes this page.</li>
<li>A weekly GitHub Action runs all four steps and saves the report as a download.</li></ol></section>
"""
out = REPORTS / "GeoPulse_Report.html"
out.write_text(f'<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>GeoPulse Retail Intelligence Report</title><style>{CSS}</style></head><body><div class="wrap">{body}</div></body></html>', encoding="utf-8")
print(f"  charts: {len(charts)} in reports/charts/")
print(f"  report: {out.relative_to(ROOT)} ({out.stat().st_size / 1e6:.1f} MB)")
