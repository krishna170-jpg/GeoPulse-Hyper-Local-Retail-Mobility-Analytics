import hmac
import html
import json
import re
from urllib.parse import quote

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.io as pio
import plotly.graph_objects as go
import requests
import streamlit as st
from sklearn.linear_model import Ridge
import streamlit.components.v1 as components

try:
    import mobility as mb  # GPS analytics module (upload mobility.py next to app.py)
except ImportError:
    st.error("mobility.py is missing. Upload it to the same folder as app.py.")
    st.stop()

st.set_page_config(page_title="GeoPulse | Retail Location Intelligence", page_icon="🌍", layout="wide", initial_sidebar_state="expanded")

# =====================================================================
# DESIGN TOKENS — clean light analytics theme (validated palette)
# =====================================================================
# Categorical palette (colorblind-safe, validated: adjacent CVD DeltaE >= 8)
SERIES = ["#174EA6", "#1FA6A0", "#F0B429", "#8B78D6", "#E9844A"]  # navy blue, teal, amber, violet, orange
SEQ_BLUE = ['#001556', '#08266E', '#103982', '#1E4D98', '#3766AC', '#5682BF', '#79A0D2', '#9BBBE1', '#BBD3EC', '#D4E3F4']
# Status (semantic, never reused for series)
STATUS_GOOD = "#34D399"
STATUS_WARN = "#FBBF24"
STATUS_SERIOUS = "#FB923C"
STATUS_CRIT = "#F87171"

# UI tokens (dark-first tactical slate)
INK = "#10234A"
MIST = "#F5F7FB"
PAPER = "#FFFFFF"
LINE = "#E3E9F2"
TEXT = "#17305E"
MUTED = "#657691"
RIVER = SERIES[0]
TEA = SERIES[1]
GOLD = SERIES[2]
PLUM = SERIES[3]
GAMOSA = SERIES[4]

CATS = {"Grocery": SERIES[1], "Fashion": SERIES[3], "Electronics": SERIES[0], "Food & Beverage": SERIES[2], "Health & Beauty": SERIES[4], "Home & Furniture": "#3A9B78", "Other retail": "#94A3B8"}
EXTRA_COLORS = ["#94A3B8", "#F59E0B", "#2DD4BF", "#F472B6", "#A3E635"]
DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
AREA_COLS = ["Area", "Latitude", "Longitude", "Visits", "Retail Stores", "Opportunity Score", "Rent Index"]
STORE_COLS = ["Store", "Area", "Category", "Latitude", "Longitude"]

# Streamlit 1.50+ replaced use_container_width with width="stretch".
_ver = tuple(int(p) for p in st.__version__.split(".")[:2] if p.isdigit())
STRETCH = {"width": "stretch"} if _ver >= (1, 50) else {"use_container_width": True}

pio.templates["geopulse"] = go.layout.Template(layout=dict(
    paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)", colorway=SERIES,
    font=dict(family="Inter, sans-serif", color=TEXT),
    hoverlabel=dict(bgcolor="#102A66", bordercolor="#D6E1F0", font=dict(family="Inter, sans-serif", color="#FFFFFF", size=12)),
    legend=dict(font=dict(size=12, color=MUTED)),
    xaxis=dict(gridcolor="#E7ECF3", zeroline=False, linecolor=LINE),
    yaxis=dict(gridcolor="#E7ECF3", zeroline=False, linecolor=LINE)))
pio.templates.default = "plotly_white+geopulse"

CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');
html, body, .stApp, .stApp p, .stApp label, .stApp li, .stApp button, .stApp input, .stApp textarea { font-family: 'Inter', sans-serif; }
#MainMenu, footer, .stDeployButton { visibility: hidden; }
html { scroll-behavior: smooth; }
.stApp { background: #F6F8FB; color: #101828; }
[data-testid="stHeader"] { background: rgba(255,255,255,.92) !important; backdrop-filter: blur(8px); border-bottom: 1px solid #E4E8EF; }
[data-testid="stHeader"] a, [data-testid="stHeader"] button p, [data-testid="stHeader"] span { color: #344054 !important; }
.block-container { padding-top: 1.4rem; padding-bottom: 3rem; max-width: 1500px; }
.stApp h1 { font-weight: 700; font-size: clamp(1.7rem, 2.6vw, 2.2rem); letter-spacing: -0.03em; color: #101828; }
.stApp h2, .stApp h3 { font-weight: 650; letter-spacing: -0.02em; color: #101828; }
.stApp [data-testid="stMarkdownContainer"] p, .stApp [data-testid="stMarkdownContainer"] li, .stApp [data-testid="stWidgetLabel"] p { color: #344054; }
.stApp [data-testid="stCaptionContainer"], .stApp [data-testid="stCaptionContainer"] p { color: #667085 !important; }
:focus-visible { outline: 2px solid #2563EB !important; outline-offset: 2px; border-radius: 6px; }
::-webkit-scrollbar { width: 10px; height: 10px; } ::-webkit-scrollbar-thumb { background: #D0D5DD; border-radius: 8px; } ::-webkit-scrollbar-track { background: transparent; }
/* Sidebar: white, quiet, with a clear active page */
[data-testid="stSidebar"] { background: #FFFFFF; border-right: 1px solid #E4E8EF; }
[data-testid="stSidebar"] * { color: #344054; }
[data-testid="stSidebar"] [data-testid="stSidebarContent"] { padding-top: 1.1rem; }
[data-testid="stSidebar"] hr { border-color: #E4E8EF; }
[data-testid="stSidebar"] [data-baseweb="select"] > div, [data-testid="stSidebar"] [data-baseweb="input"] > div { background: #F9FAFB; border: 1px solid #D0D5DD; }
[data-testid="stSidebarNav"] { padding: .35rem .55rem .75rem; }
[data-testid="stSidebarNav"] a { border: 1px solid transparent !important; border-radius: 10px !important; padding: .5rem .7rem !important; margin: .1rem 0 !important; transition: background .15s ease; }
[data-testid="stSidebarNav"] a:hover { background: #F2F4F7 !important; }
[data-testid="stSidebarNav"] a[aria-current="page"] { background: #EFF4FF !important; box-shadow: inset 3px 0 0 #2563EB; }
[data-testid="stSidebarNav"] a[aria-current="page"] span, [data-testid="stSidebarNav"] a[aria-current="page"] p { color: #1D4ED8 !important; }
[data-testid="stSidebarNav"] span, [data-testid="stSidebarNav"] p { font-weight: 550 !important; }
/* Cards */
[data-testid="stMetric"] { background: #FFFFFF; padding: 1rem 1.15rem; border-radius: 14px; border: 1px solid #E4E8EF; box-shadow: 0 1px 2px rgba(16,24,40,.05); min-height: 108px; }
[data-testid="stMetricLabel"] p { color: #667085 !important; font-weight: 550; }
[data-testid="stMetricValue"] { color: #101828; font-weight: 700; font-variant-numeric: tabular-nums; font-size: clamp(1.5rem, 2.2vw, 2rem); }
[data-testid="stMetricDelta"] { color: #12B76A !important; }
[class*="st-key-panel_"] { background: #FFFFFF; border: 1px solid #E4E8EF !important; border-radius: 14px !important; padding: 1.05rem 1.2rem !important; box-shadow: 0 1px 2px rgba(16,24,40,.05); }
.gp-panel-title { color: #101828; font-size: 1rem; font-weight: 650; margin: 0 0 .7rem; }
[data-testid="stAlert"] { background: #EFF4FF; border: 1px solid #C7D7FE; border-radius: 12px; }
[data-testid="stAlert"] * { color: #1D3A8A !important; }
[data-testid="stExpander"] { background: #FFFFFF; border: 1px solid #E4E8EF; border-radius: 12px; }
[data-testid="stExpander"] summary p { color: #101828 !important; font-weight: 600; }
[data-testid="stDataFrame"] { border: 1px solid #E4E8EF; border-radius: 12px; overflow: hidden; }
/* Controls */
.stMain .stButton button, .stMain .stDownloadButton button { background: #2563EB; color: #FFFFFF; border: 0; border-radius: 10px; font-weight: 600; box-shadow: 0 1px 2px rgba(16,24,40,.1); transition: background .15s ease; }
.stMain .stButton button:hover, .stMain .stDownloadButton button:hover { background: #1D4ED8; color: #FFFFFF; }
.stMain .stButton button p, .stMain .stDownloadButton button p { color: #FFFFFF !important; }
[data-testid="stSidebar"] .stButton button { background: #FFFFFF; border: 1px solid #D0D5DD; }
[data-baseweb="tab-list"] { gap: .25rem; border-bottom: 1px solid #E4E8EF; }
button[data-baseweb="tab"] { background: transparent; border-radius: 8px 8px 0 0; }
button[data-baseweb="tab"] p { color: #667085 !important; font-weight: 600; }
button[data-baseweb="tab"][aria-selected="true"] { background: #EFF4FF; }
button[data-baseweb="tab"][aria-selected="true"] p { color: #1D4ED8 !important; }
.gp-takeaway { background: #EFF4FF; border: 1px solid #C7D7FE; border-radius: 12px; padding: .7rem 1rem; margin: .4rem 0 .9rem; color: #1D3A8A; font-size: .95rem; font-weight: 500; }
.gp-guide-title { color: #101828; font-weight: 650; margin: .2rem 0 .4rem; }
[data-testid="stPageLink"] a { background: #FFFFFF; border: 1px solid #E4E8EF; border-radius: 12px; padding: .8rem 1rem; box-shadow: 0 1px 2px rgba(16,24,40,.05); transition: border-color .15s ease, background .15s ease; }
[data-testid="stPageLink"] a:hover { border-color: #2563EB; background: #EFF4FF; }
[data-testid="stPopoverBody"] [data-testid="stPageLink"] a { padding: .35rem .6rem; box-shadow: none; border-color: transparent; min-height: 0; }
[data-testid="stPopoverBody"] [data-testid="stCaptionContainer"] p { font-size: .7rem; text-transform: uppercase; letter-spacing: .04em; margin: .4rem 0 .1rem; }
.st-key-gp_nav [data-testid="stCaptionContainer"] p { font-size: .72rem; margin: 0; white-space: nowrap; }
.gp-kpi.compact { flex-direction: column; align-items: flex-start; gap: .1rem; padding: .7rem .85rem .6rem; }
.gp-kpi.compact .gp-kpi-l { white-space: nowrap; overflow: hidden; text-overflow: ellipsis; max-width: 100%; }
.gp-kpi.compact .gp-kpi-v { font-size: 1.4rem; white-space: nowrap; }
[class*="st-key-mobkpi"] [data-testid="stPageLink"] a { border: 0; background: transparent; box-shadow: none; padding: .1rem .15rem; min-height: 0; }
[class*="st-key-mobkpi"] [data-testid="stPageLink"] a p { font-size: .76rem; }
[data-testid="stPageLink"] a p { color: #1D4ED8 !important; font-weight: 600; }
/* Brand, hero, badges */
.gp-brand { text-align: left; padding: .3rem .6rem 1rem; }
.gp-logo { font-size: 1.8rem; line-height: 1; }
.gp-brand-name { color: #101828; font-size: 1.35rem; font-weight: 700; letter-spacing: -.03em; margin-top: .3rem; }
.gp-brand-sub { color: #667085; font-size: .78rem; line-height: 1.35; margin-top: .2rem; }
.gp-hero-wrap { padding: .2rem 0 1rem; }
.gp-hero { font-size: clamp(1.8rem, 3vw, 2.4rem); font-weight: 700; letter-spacing: -.035em; line-height: 1.15; color: #101828; margin: 0 0 .4rem; }
.gp-hero span { color: var(--gp-blue); }
.gp-sub { color: #667085; font-size: 1rem; margin: 0; }
.gp-badges { margin: .6rem 0 .25rem; }
.gp-badge { display: inline-block; padding: .2rem .65rem; margin: 0 .35rem .25rem 0; border: 1px solid #E4E8EF; border-radius: 999px; font-size: .75rem; color: #475467; background: #FFFFFF; }
.gp-badge.live { border-color: #A6F4C5; color: #067647; background: #ECFDF3; }
.gp-insight { color: #475467; font-size: .9rem; line-height: 1.5; margin: .4rem 0; }
.gp-insight strong { color: var(--gp-blue); }
.gp-kpi-icon { display: inline-flex; width: 2.6rem; height: 2.6rem; align-items: center; justify-content: center; border-radius: 12px; background: #EFF4FF; color: var(--gp-blue); font-size: 1.4rem; margin-right: .65rem; }
.gp-map-note { color: #667085; font-size: .75rem; margin-top: .3rem; }

/* ---- v2 polish ---- */
:root { --gp-blue:#257de0; --gp-line:#E4E8EF; --gp-shadow:0 1px 2px rgba(16,24,40,.05), 0 4px 12px rgba(16,24,40,.04); }
.stApp h1 { margin-bottom: .1rem; }
/* Brand mark */
.gp-brand { display:flex; align-items:center; gap:.7rem; padding:.2rem .6rem 1rem; }
.gp-mark { width:2.5rem; height:2.5rem; border-radius:12px; background:linear-gradient(135deg,#257de0,#00b894); display:flex; align-items:center; justify-content:center; box-shadow:0 4px 10px rgba(37,125,224,.28); flex:none; }
.gp-mark svg { width:1.35rem; height:1.35rem; }
.gp-brand-name { margin-top:0; line-height:1.1; }
.gp-brand-sub { margin-top:.15rem; }
/* Sidebar section labels */
[data-testid="stSidebar"] h3 { font-size:.72rem !important; text-transform:uppercase; letter-spacing:.08em; color:#667085 !important; font-weight:650; margin-top:.2rem; }
[data-testid="stSidebarNav"] [data-testid="stNavSectionHeader"], [data-testid="stSidebarNav"] header { text-transform:uppercase; letter-spacing:.08em; font-size:.7rem; }
/* Hero */
.gp-hero-wrap { background:linear-gradient(135deg,#EFF4FF 0%,#E6FAF7 100%); border:1px solid #C7D7FE; border-radius:16px; padding:1.25rem 1.5rem; margin:.2rem 0 1rem; }
/* Metrics: lift on hover, tidy label */
[data-testid="stMetric"] { transition: box-shadow .15s ease, border-color .15s ease; }
[data-testid="stMetric"]:hover { border-color:#C7D7FE; box-shadow:var(--gp-shadow); }
[data-testid="stMetricLabel"] p { font-size:.82rem; text-transform:none; }
[data-testid="stMetricValue"] { font-variant-numeric: proportional-nums; } /* hero numbers use proportional figures */
/* Where-to-open recommendation cards (were unstyled before) */
.gp-pick { background:#FFFFFF; border:1px solid #E4E8EF; border-radius:14px; padding:1rem 1.15rem 1.05rem; box-shadow:0 1px 2px rgba(16,24,40,.05); height:100%; position:relative; transition: box-shadow .15s ease, transform .15s ease; }
.gp-pick:hover { box-shadow:var(--gp-shadow); transform:translateY(-1px); }
.gp-pick.first { border-color:#2563EB; background:linear-gradient(180deg,#F5F8FF 0%,#FFFFFF 70%); box-shadow:0 0 0 3px rgba(37,99,235,.10); }
.gp-pick-top { display:inline-block; font-size:.7rem; font-weight:700; letter-spacing:.06em; text-transform:uppercase; color:#475467; background:#F2F4F7; border-radius:999px; padding:.15rem .6rem; }
.gp-pick.first .gp-pick-top { color:#FFFFFF; background:#2563EB; }
.gp-name { font-size:1.2rem; font-weight:700; letter-spacing:-.02em; color:#101828; margin:.55rem 0 .1rem; }
.gp-score { font-size:2.1rem; font-weight:750; letter-spacing:-.03em; color:#101828; line-height:1.1; font-variant-numeric:tabular-nums; }
.gp-score span { font-size:.9rem; font-weight:600; color:#667085; margin-left:.2rem; }
.gp-why { color:#475467; font-size:.88rem; line-height:1.5; margin-top:.5rem; }
/* Empty state */
.gp-empty { text-align:center; padding:2rem 1rem; border:1.5px dashed #D0D5DD; border-radius:14px; background:#FFFFFF; }
.gp-empty .ico { font-size:1.8rem; }
.gp-empty .t { font-weight:650; color:#101828; margin:.35rem 0 .15rem; }
.gp-empty .d { color:#667085; font-size:.92rem; }
/* Filter summary chip in sidebar */
.gp-filter-chip { background:#EFF4FF; color:#1D4ED8 !important; border:1px solid #C7D7FE; border-radius:10px; padding:.45rem .7rem; font-size:.8rem; font-weight:550; margin:.2rem 0 .5rem; }
/* Footer */
.gp-footer { margin-top:2rem; padding-top:1rem; border-top:1px solid #E4E8EF; color:#667085; font-size:.8rem; display:flex; justify-content:space-between; flex-wrap:wrap; gap:.4rem; }
/* Inputs */
[data-baseweb="select"] > div, [data-baseweb="input"] > div { border-radius:10px !important; }
[data-testid="stRadio"] [role="radiogroup"] { gap:.4rem; }
/* Download buttons: secondary look so the primary action stands out */
.stMain .stDownloadButton button { background:#FFFFFF; color:#1D4ED8; border:1px solid #C7D7FE; }
.stMain .stDownloadButton button:hover { background:#EFF4FF; color:#1D4ED8; }
.stMain .stDownloadButton button p { color:#1D4ED8 !important; }
/* Medium screens: let columns wrap instead of squeezing charts */
@media(max-width:1100px){ [data-testid="stHorizontalBlock"] { flex-wrap:wrap; } [data-testid="stColumn"] { min-width:260px; } }
@media(max-width:800px){ .block-container{ padding-top: 1.2rem; } .stApp h1{ font-size: 1.6rem; } }
@media (prefers-reduced-motion: reduce){ * { transition: none !important; scroll-behavior: auto !important; } }

/* ---- focused layout: one screen per view, minimal scrolling ---- */
.block-container { padding-top: 4rem !important; padding-bottom: .8rem !important; max-width: 1600px; }
[data-testid="stMainBlockContainer"] { padding-top: 4rem !important; padding-bottom: .8rem !important; }
.stMain [data-testid="stVerticalBlock"] { gap: .7rem; }
.gp-head { display:flex; justify-content:space-between; align-items:flex-end; gap:.6rem 1rem; flex-wrap:wrap; margin:0 0 .1rem; }
.gp-h1 { font-size:1.5rem; font-weight:700; letter-spacing:-.03em; color:#101828; line-height:1.15; }
.gp-sub2 { color:#667085; font-size:.9rem; margin-top:.15rem; }
.gp-head .gp-badges { margin:0; }
[data-testid="stMetric"] { padding:.6rem .95rem; min-height:0; }
[data-testid="stMetricValue"] { font-size: clamp(1.2rem, 1.7vw, 1.55rem); }
[class*="st-key-panel_"] { padding:.7rem .95rem !important; }
.gp-panel-title { margin:0 0 .4rem; font-size:.92rem; }
.gp-pick { padding:.75rem 1rem .85rem; }
.gp-name { font-size:1.1rem; margin:.4rem 0 .05rem; }
.gp-score { font-size:1.7rem; }
.gp-why { font-size:.82rem; margin-top:.3rem; line-height:1.4; }
.gp-takeaway { margin:.2rem 0 .2rem; padding:.55rem .85rem; font-size:.9rem; }
.gp-side-label { font-size:.72rem; text-transform:uppercase; letter-spacing:.08em; color:#667085; font-weight:650; margin:.1rem 0 .3rem; }
[data-testid="stSidebar"] [data-testid="stSidebarContent"] { padding-top:.5rem; }
[data-testid="stSidebar"] [data-baseweb="select"] > div:first-child { max-height:6.2rem; overflow-y:auto; }
[data-testid="stSidebar"] [data-testid="stExpander"] { border-radius:10px; }
/* View switcher (segmented control) in the app's blue */
button[kind="segmented_controlActive"], [data-testid="stBaseButton-segmented_controlActive"] { background:#EFF4FF !important; color:#1D4ED8 !important; border-color:#C7D7FE !important; }
button[kind="segmented_controlActive"] p, [data-testid="stBaseButton-segmented_controlActive"] p { color:#1D4ED8 !important; }
[data-testid="stBaseButton-segmented_control"] p { color:#475467 !important; }

/* KPI cards */
.gp-kpi { display:flex; align-items:center; gap:.8rem; background:#fff; border:1px solid #E4E8EF; border-radius:16px; padding:.85rem 1rem; box-shadow:0 1px 2px rgba(16,24,40,.05); position:relative; overflow:hidden; height:100%; transition: box-shadow .15s ease, transform .15s ease; }
.gp-kpi:hover { box-shadow:0 6px 16px rgba(16,24,40,.08); transform:translateY(-1px); }
.gp-kpi:before { content:""; position:absolute; left:0; top:0; bottom:0; width:4px; background:var(--c); }
.gp-kpi.blue { --c:#257de0; --bg:#EFF4FF; } .gp-kpi.teal { --c:#00b894; --bg:#E6FAF7; } .gp-kpi.amber { --c:#f2a600; --bg:#FFF6E0; } .gp-kpi.plum { --c:#ee7fac; --bg:#F3EEFF; }
.gp-kpi-ic { width:2.7rem; height:2.7rem; border-radius:13px; background:var(--bg); display:flex; align-items:center; justify-content:center; font-size:1.35rem; flex:none; }
.gp-kpi-l { font-size:.78rem; color:#667085; font-weight:600; }
.gp-kpi-v { font-size:1.6rem; font-weight:750; letter-spacing:-.03em; color:#101828; line-height:1.15; font-variant-numeric:proportional-nums; }
.gp-kpi-s { font-size:.74rem; color:#667085; margin-top:.05rem; }
.gp-kpi.hero { background:linear-gradient(135deg,#257de0 0%,#00b894 100%); border:0; box-shadow:0 8px 20px rgba(37,125,224,.28); }
.gp-kpi.hero:before { display:none; }
.gp-kpi.hero .gp-kpi-ic { background:rgba(255,255,255,.22); }
.gp-kpi.hero .gp-kpi-l, .gp-kpi.hero .gp-kpi-s { color:rgba(255,255,255,.88); }
.gp-kpi.hero .gp-kpi-v { color:#fff; font-variant-numeric:proportional-nums; }
[data-baseweb="tab-highlight"] { background-color:#257de0 !important; }

/* ================= Dark-first tactical slate (overrides) ================= */
:root { --gp-blue:#5B7CFF; --gp-line:#1F2B45; --gp-shadow:0 8px 24px rgba(0,0,0,.35); color-scheme: dark; }
.stApp { background: radial-gradient(1100px 520px at 88% -8%, rgba(79,107,255,.14), transparent 60%), radial-gradient(800px 420px at -5% 105%, rgba(34,211,238,.07), transparent 60%), #0B1220; color:#E6EAF2; }
[data-testid="stHeader"] { background: rgba(11,18,32,.88) !important; border-bottom:1px solid #1C2740; }
[data-testid="stHeader"] a, [data-testid="stHeader"] button p, [data-testid="stHeader"] span { color:#C7D0E0 !important; }
.stApp h1, .stApp h2, .stApp h3, .gp-h1, .gp-panel-title, .gp-guide-title, .gp-name, .gp-score, .gp-hero, .gp-brand-name, .gp-empty .t { color:#E6EAF2; }
.stApp [data-testid="stMarkdownContainer"] p, .stApp [data-testid="stMarkdownContainer"] li, .stApp [data-testid="stWidgetLabel"] p { color:#B8C2D6; }
.stApp [data-testid="stCaptionContainer"], .stApp [data-testid="stCaptionContainer"] p, .gp-sub, .gp-sub2, .gp-brand-sub, .gp-map-note, .gp-empty .d, .gp-kpi-l, .gp-kpi-s, .gp-side-label, .gp-why, .gp-insight { color:#8A97AD !important; }
.gp-score span { color:#8A97AD; }
::-webkit-scrollbar-thumb { background:#2A3652; }
hr { border-color:#1C2740 !important; }
[data-testid="stSidebar"] { background:#0E1626; border-right:1px solid #1C2740; }
[data-testid="stSidebar"] * { color:#B8C2D6; }
[data-testid="stSidebar"] hr { border-color:#1C2740; }
[data-testid="stSidebar"] h3 { color:#8A97AD !important; }
[data-testid="stSidebar"] [data-baseweb="select"] > div, [data-testid="stSidebar"] [data-baseweb="input"] > div, [data-baseweb="select"] > div, [data-baseweb="input"] > div, [data-baseweb="textarea"] { background:#131D33 !important; border:1px solid #243049 !important; color:#E6EAF2 !important; }
[data-baseweb="select"] *, [data-baseweb="input"] input, textarea, input { color:#E6EAF2 !important; }
[data-baseweb="popover"] > div, [data-baseweb="menu"], ul[role="listbox"] { background:#111A2D !important; border:1px solid #243049; }
[data-baseweb="menu"] li, ul[role="listbox"] li { color:#E6EAF2 !important; }
[data-baseweb="menu"] li:hover, ul[role="listbox"] li:hover, ul[role="listbox"] li[aria-selected="true"] { background:rgba(91,124,255,.16) !important; }
[data-baseweb="tag"] { background:rgba(91,124,255,.2) !important; }
[data-testid="stSidebarNav"] a:hover { background:#131D33 !important; }
[data-testid="stSidebarNav"] a[aria-current="page"] { background:rgba(91,124,255,.16) !important; box-shadow: inset 3px 0 0 #5B7CFF; }
[data-testid="stSidebarNav"] a[aria-current="page"] span, [data-testid="stSidebarNav"] a[aria-current="page"] p { color:#A9BAFF !important; }
[data-testid="stMetric"], [class*="st-key-panel_"], [data-testid="stExpander"], .gp-kpi, .gp-pick, .gp-empty, .gp-badge, [data-testid="stPageLink"] a { background:#111A2D; border:1px solid #1F2B45 !important; box-shadow:none; }
[data-testid="stMetric"]:hover { border-color:#2F4380 !important; box-shadow:var(--gp-shadow); }
[data-testid="stMetricLabel"] p { color:#8A97AD !important; }
[data-testid="stMetricValue"], [data-testid="stMetricValue"] * { color:#E6EAF2 !important; }
[data-testid="stMetricDelta"] { color:#34D399 !important; }
[data-testid="stExpander"] summary p { color:#E6EAF2 !important; }
[data-testid="stDataFrame"] { border:1px solid #1F2B45; }
[data-testid="stAlert"] { background:rgba(91,124,255,.12); border:1px solid #2B3A66; }
[data-testid="stAlert"] * { color:#C9D4FF !important; }
.stMain .stButton button, .stMain .stDownloadButton button { background:#4F6BFF; color:#FFFFFF; border:0; box-shadow:0 4px 14px rgba(79,107,255,.35); }
.stMain .stButton button:hover, .stMain .stDownloadButton button:hover { background:#3D56E0; color:#FFFFFF; }
.stMain .stButton button p, .stMain .stDownloadButton button p { color:#FFFFFF !important; }
.stMain .stDownloadButton button { background:#131D33; color:#A9BAFF; border:1px solid #2B3A66; box-shadow:none; }
.stMain .stDownloadButton button:hover { background:rgba(91,124,255,.16); color:#C9D4FF; }
.stMain .stDownloadButton button p { color:#A9BAFF !important; }
[data-testid="stSidebar"] .stButton button { background:#131D33; border:1px solid #243049; box-shadow:none; color:#B8C2D6; }
[data-testid="stSidebar"] .stButton button p { color:#B8C2D6 !important; }
[data-baseweb="tab-list"] { border-bottom:1px solid #1F2B45; }
button[data-baseweb="tab"] p { color:#8A97AD !important; }
button[data-baseweb="tab"][aria-selected="true"] { background:rgba(91,124,255,.14); }
button[data-baseweb="tab"][aria-selected="true"] p { color:#A9BAFF !important; }
[data-baseweb="tab-highlight"] { background-color:#5B7CFF !important; }
.gp-takeaway, .gp-filter-chip { background:rgba(91,124,255,.12); border:1px solid #2B3A66; color:#C9D4FF !important; }
[data-testid="stPageLink"] a:hover { border-color:#5B7CFF !important; background:rgba(91,124,255,.14); }
[data-testid="stPageLink"] a p { color:#A9BAFF !important; }
.st-key-gp_nav [data-testid="stPageLink"] a[aria-current="page"] { background:rgba(91,124,255,.2); border-color:#5B7CFF !important; }
[class*="st-key-mobkpi"] [data-testid="stPageLink"] a { background:transparent; border:0 !important; }
[data-testid="stPopoverBody"], [data-testid="stPopover"] > div > button { background:#0F1829; border-color:#243049; }
[data-testid="stPopover"] button { background:#131D33; border:1px solid #243049; }
[data-testid="stPopover"] button p { color:#E6EAF2 !important; }
.gp-badge { color:#B8C2D6; background:#131D33; border:1px solid #243049 !important; }
.gp-badge.live { color:#34D399; background:rgba(52,211,153,.12); border-color:#1F6B55 !important; }
.gp-hero-wrap { background:linear-gradient(135deg, rgba(79,107,255,.18) 0%, rgba(34,211,238,.10) 100%); border:1px solid #2B3A66; }
.gp-kpi.blue { --c:#5B7CFF; --bg:rgba(91,124,255,.16); } .gp-kpi.teal { --c:#22D3EE; --bg:rgba(34,211,238,.14); } .gp-kpi.amber { --c:#FACC15; --bg:rgba(250,204,21,.14); } .gp-kpi.plum { --c:#C084FC; --bg:rgba(192,132,252,.16); }
.gp-kpi:hover { box-shadow:var(--gp-shadow); }
.gp-kpi-v { color:#E6EAF2; }
.gp-kpi.hero { background:linear-gradient(135deg,#4F6BFF 0%,#22D3EE 100%); border:0 !important; }
.gp-kpi.hero .gp-kpi-l, .gp-kpi.hero .gp-kpi-s { color:rgba(255,255,255,.9) !important; }
.gp-kpi.hero .gp-kpi-v { color:#FFFFFF; }
.gp-kpi-icon { background:rgba(91,124,255,.16); }
.gp-mark { background:linear-gradient(135deg,#4F6BFF,#22D3EE); box-shadow:0 4px 14px rgba(79,107,255,.45); }
.gp-pick.first { border-color:#5B7CFF !important; background:linear-gradient(180deg,rgba(91,124,255,.16) 0%,#111A2D 70%); box-shadow:0 0 0 3px rgba(91,124,255,.14); }
.gp-pick-top { color:#B8C2D6; background:#1A2540; }
.gp-pick.first .gp-pick-top { color:#FFFFFF; background:#4F6BFF; }
.gp-empty { border:1.5px dashed #2A3858 !important; }
.gp-footer { border-top:1px solid #1C2740; color:#8A97AD; }
button[kind="segmented_controlActive"], [data-testid="stBaseButton-segmented_controlActive"] { background:rgba(91,124,255,.2) !important; color:#C9D4FF !important; border-color:#3A4F9C !important; }
button[kind="segmented_controlActive"] p, [data-testid="stBaseButton-segmented_controlActive"] p { color:#C9D4FF !important; }
[data-testid="stBaseButton-segmented_control"] { background:#111A2D !important; border-color:#1F2B45 !important; }
[data-testid="stBaseButton-segmented_control"] p { color:#8A97AD !important; }
.gp-dot-live { display:inline-block; width:8px; height:8px; border-radius:50%; background:#34D399; box-shadow:0 0 8px #34D399; margin-right:.4rem; }
.gp-side-title { font-size:.95rem; font-weight:700; color:#E6EAF2; margin:0 0 .1rem; }
.gp-side-sub { font-size:.74rem; color:#8A97AD; margin:0 0 .5rem; }
.gp-side-h { font-size:.74rem; font-weight:650; color:#B8C2D6; margin:.5rem 0 0; letter-spacing:.02em; }

</style>
"""
# Final navy-and-white dashboard overrides, inspired by the supplied reference.
CSS += """
<style>
:root { --gp-blue:#123B8A; --gp-line:#E3E9F2; --gp-shadow:0 6px 18px rgba(5,25,75,.10); color-scheme:light; }
.stApp { background:#F7F9FC !important; color:#17305E !important; }
[data-testid="stHeader"] { background:rgba(255,255,255,.97) !important; border-bottom:1px solid #E4EAF2 !important; }
[data-testid="stHeader"] a, [data-testid="stHeader"] button p, [data-testid="stHeader"] span { color:#17305E !important; }
.block-container { max-width:1600px; }
.stApp h1, .stApp h2, .stApp h3, .gp-h1, .gp-panel-title, .gp-guide-title, .gp-name, .gp-score, .gp-hero { color:#102652 !important; }
.stApp [data-testid="stMarkdownContainer"] p, .stApp [data-testid="stMarkdownContainer"] li, .stApp [data-testid="stWidgetLabel"] p { color:#344968; }
.stApp [data-testid="stCaptionContainer"], .stApp [data-testid="stCaptionContainer"] p,
.gp-sub, .gp-sub2, .gp-brand-sub, .gp-map-note, .gp-kpi-l, .gp-kpi-s, .gp-side-label,
.gp-why, .gp-insight { color:#687B98 !important; }
/* Ensure Streamlit metric numbers remain high-contrast and fully visible. */
.stApp [data-testid="stMetric"] [data-testid="stMetricValue"],
.stApp [data-testid="stMetric"] [data-testid="stMetricValue"] *,
.stApp [data-testid="stMetric"] [data-testid="stMetricValue"] p,
.stApp [data-testid="stMetric"] [data-testid="stMetricValue"] span {
    color:#102652 !important;
    -webkit-text-fill-color:#102652 !important;
    opacity:1 !important;
    filter:none !important;
    text-shadow:none !important;
}
.stApp [data-testid="stMetric"] [data-testid="stMetricLabel"],
.stApp [data-testid="stMetric"] [data-testid="stMetricLabel"] * {
    color:#526987 !important;
    -webkit-text-fill-color:#526987 !important;
    opacity:1 !important;
}
/* Deep navy sidebar like the reference application's left navigation rail. */
[data-testid="stSidebar"] { background:#001556 !important; border-right:1px solid #00104A !important; }
[data-testid="stSidebar"] *, [data-testid="stSidebar"] h3, [data-testid="stSidebar"] .gp-side-title,
[data-testid="stSidebar"] .gp-side-sub, [data-testid="stSidebar"] .gp-side-label { color:#F5F8FF !important; }
[data-testid="stSidebar"] hr { border-color:rgba(255,255,255,.18) !important; }
[data-testid="stSidebar"] [data-testid="stSidebarContent"] { padding-top:.8rem; }
[data-testid="stSidebar"] [data-baseweb="select"] > div,
[data-testid="stSidebar"] [data-baseweb="input"] > div,
[data-testid="stSidebar"] [data-baseweb="textarea"] { background:#09266D !important; border:1px solid #294783 !important; color:#FFFFFF !important; }
[data-testid="stSidebar"] input, [data-testid="stSidebar"] textarea { color:#FFFFFF !important; }
[data-testid="stSidebar"] [data-testid="stExpander"] { background:#08266D !important; border:1px solid #294783 !important; }
[data-testid="stSidebar"] [data-testid="stExpander"] summary p { color:#FFFFFF !important; }
[data-testid="stSidebar"] .stButton button { background:#0B2B78 !important; border:1px solid #4563A1 !important; color:#FFFFFF !important; }
[data-testid="stSidebarNav"] a { border:1px solid transparent !important; border-radius:9px !important; }
[data-testid="stSidebarNav"] a:hover { background:#0B2B78 !important; }
[data-testid="stSidebarNav"] a[aria-current="page"] { background:#173D8B !important; box-shadow:inset 3px 0 0 #69B7FF; }
[data-testid="stSidebarNav"] a[aria-current="page"] span,
[data-testid="stSidebarNav"] a[aria-current="page"] p { color:#FFFFFF !important; }
/* Crisp white content cards with blue accents. */
[data-testid="stMetric"] { background:#FFFFFF !important; border:1px solid #E2E9F3 !important; border-radius:13px !important; box-shadow:0 2px 8px rgba(18,48,98,.05); }
[data-testid="stMetricLabel"] p { color:#617391 !important; }
[data-testid="stMetricValue"] { color:#102652 !important; }
[data-testid="stMetricDelta"] { color:#159B69 !important; }
[class*="st-key-panel_"] { background:#FFFFFF !important; border:1px solid #E2E9F3 !important; border-radius:13px !important; box-shadow:0 2px 8px rgba(18,48,98,.05); }
[class*="st-key-gp_dashboard_"] { background:#FFFFFF !important; border:1px solid #E2E9F3 !important; border-radius:13px !important; }
.gp-kpi { background:#FFFFFF; border-color:#E2E9F3; }
.gp-kpi.blue { --c:#174EA6; --bg:#EAF1FF; }
.gp-kpi.teal { --c:#1FA6A0; --bg:#E8F8F6; }
.gp-kpi.amber { --c:#E5A91C; --bg:#FFF7E5; }
.gp-kpi.plum { --c:#8B78D6; --bg:#F1EEFC; }
.gp-kpi.hero { background:#001556 !important; border:0 !important; box-shadow:0 5px 16px rgba(0,21,86,.2); }
.gp-kpi.hero .gp-kpi-l, .gp-kpi.hero .gp-kpi-s, .gp-kpi.hero .gp-kpi-v { color:#FFFFFF !important; }
.gp-mark { background:#123B8A !important; box-shadow:0 4px 12px rgba(0,21,86,.22); }
.gp-hero-wrap { background:linear-gradient(135deg,#EEF3FC 0%,#FFFFFF 100%) !important; border:1px solid #DCE6F4 !important; }
.gp-takeaway, .gp-filter-chip { background:#EEF3FC !important; border:1px solid #D5E1F1 !important; color:#16366F !important; }
.gp-pick.first { border-color:#174EA6 !important; background:linear-gradient(180deg,#EEF3FC 0%,#FFFFFF 75%) !important; }
.gp-pick.first .gp-pick-top { background:#123B8A !important; }
.stMain .stButton button, .stMain .stDownloadButton button { background:#123B8A !important; color:#FFFFFF !important; border:1px solid #123B8A !important; box-shadow:0 2px 5px rgba(0,21,86,.12); }
.stMain .stButton button:hover, .stMain .stDownloadButton button:hover { background:#09266D !important; border-color:#09266D !important; }
.stMain .stButton button p, .stMain .stDownloadButton button p { color:#FFFFFF !important; }
button[data-baseweb="tab"][aria-selected="true"] { background:#EEF3FC !important; }
button[data-baseweb="tab"][aria-selected="true"] p { color:#123B8A !important; }
[data-baseweb="tab-highlight"] { background:#123B8A !important; }
[data-testid="stAlert"] { background:#EEF3FC !important; border:1px solid #D5E1F1 !important; }
[data-testid="stAlert"] * { color:#173A78 !important; }
[data-testid="stDataFrame"] { border:1px solid #E2E9F3 !important; }
[data-testid="stExpander"] { background:#FFFFFF !important; border:1px solid #E2E9F3 !important; }
[data-testid="stExpander"] summary p { color:#17305E !important; }
.gp-footer { border-color:#E2E9F3 !important; color:#687B98 !important; }
@media(max-width:800px){ .block-container{padding-top:1rem !important;} }
</style>
"""
CSS += """
<style>
:root { --gp-blue:#173B63; --gp-teal:#119C96; --gp-bg:#F3F7FC; --gp-side:#E6EFF9; --gp-highlight:#EAF3FF; }
.stApp { background:#F3F7FC !important; color:#173B63 !important; }
[data-testid="stMain"] > div { background:#F3F7FC !important; }
.block-container { max-width:1680px !important; padding-top:1.15rem !important; }
.stApp h1,.stApp h2,.stApp h3,.gp-h1,.gp-panel-title,.gp-guide-title { color:#173B63 !important; }
.stApp [data-testid="stMarkdownContainer"] p,.stApp [data-testid="stMarkdownContainer"] li { color:#425D7C !important; }
[data-testid="stSidebar"] { background:#E6EFF9 !important; border-right:1px solid #D5E2F1 !important; }
[data-testid="stSidebar"] *,[data-testid="stSidebar"] h3,[data-testid="stSidebar"] .gp-side-title,[data-testid="stSidebar"] .gp-side-sub,[data-testid="stSidebar"] .gp-side-label { color:#173B63 !important; }
[data-testid="stSidebar"] hr { border-color:#CFDDED !important; }
[data-testid="stSidebar"] [data-baseweb="select"] > div,[data-testid="stSidebar"] [data-baseweb="input"] > div,[data-testid="stSidebar"] [data-testid="stExpander"] { background:#F7FAFE !important; border:1px solid #D4E1EF !important; }
[data-testid="stSidebar"] [data-testid="stExpander"] summary p { color:#173B63 !important; }
[data-testid="stSidebar"] .stButton button { background:#FFFFFF !important; border:1px solid #CAD9EA !important; color:#173B63 !important; }
[data-testid="stSidebar"] .stButton button p { color:#173B63 !important; }
[data-testid="stSidebar"] [data-testid="stPageLink"] a { background:transparent !important; border:1px solid transparent !important; box-shadow:none !important; border-radius:12px !important; padding:.72rem .85rem !important; }
[data-testid="stSidebar"] [data-testid="stPageLink"] a p,[data-testid="stSidebar"] [data-testid="stPageLink"] a span { color:#173B63 !important; font-weight:600 !important; }
[data-testid="stSidebar"] [data-testid="stPageLink"] a:hover { background:#F7FAFE !important; }
[data-testid="stSidebar"] [data-testid="stPageLink"] a[aria-current="page"] { background:#FFFFFF !important; border-color:#D6E4F2 !important; box-shadow:inset 3px 0 0 #119C96 !important; }
[data-testid="stMetric"],[class*="st-key-panel_"],[data-testid="stExpander"],[data-testid="stDataFrame"] { background:#FFFFFF !important; border:1px solid #E0E9F3 !important; border-radius:16px !important; box-shadow:0 2px 8px rgba(23,59,99,.04) !important; }
[data-testid="stMetricValue"],[data-testid="stMetricValue"] * { color:#173B63 !important; -webkit-text-fill-color:#173B63 !important; opacity:1 !important; }
[data-testid="stMetricLabel"] * { color:#617995 !important; }
.stMain .stButton button,.stMain .stDownloadButton button { background:#119C96 !important; color:#FFFFFF !important; border:0 !important; border-radius:10px !important; box-shadow:none !important; }
.stMain .stButton button p,.stMain .stDownloadButton button p { color:#FFFFFF !important; }
.stMain .stButton button:hover,.stMain .stDownloadButton button:hover { background:#0D827D !important; }
button[data-baseweb="tab"][aria-selected="true"] { background:#EAF3FF !important; border-bottom:2px solid #119C96 !important; }
button[data-baseweb="tab"][aria-selected="true"] p { color:#173B63 !important; }
.gp-badge { background:#EAF3FF !important; color:#173B63 !important; border:1px solid #D7E6F5 !important; }
.gp-takeaway,.gp-filter-chip { background:#E4F4F1 !important; border:1px solid #C7E9E3 !important; color:#17675F !important; }
.gp-mark { background:#173B63 !important; box-shadow:none !important; }
.gp-kpi-v { color:#173B63 !important; }
.gp-kpi.hero { background:linear-gradient(135deg,#173B63,#119C96) !important; }
.gp-hero-wrap { background:#EAF3FF !important; border-color:#D7E6F5 !important; }
.gp-footer { border-color:#D7E2EF !important; color:#617995 !important; }
</style>
"""
st.markdown(CSS, unsafe_allow_html=True)


# =====================================================================
# HELPERS
# =====================================================================
def norm(s) -> pd.Series:
    s = pd.Series(s, dtype=float)
    span = s.max() - s.min()
    return (s - s.min()) / span if span > 0 else s * 0 + 0.5


def haversine_km(lat1, lon1, lat2, lon2):
    p = np.pi / 180
    a = np.sin((lat2 - lat1) * p / 2) ** 2 + np.cos(lat1 * p) * np.cos(lat2 * p) * np.sin((lon2 - lon1) * p / 2) ** 2
    return 12742 * np.arcsin(np.sqrt(a))


def cat_colors(cats) -> dict:
    out, extra = {}, iter(EXTRA_COLORS * 3)
    for c in cats:
        out[c] = CATS.get(c) or next(extra)
    return out


def style(fig, height=360):
    fig.update_layout(
        template="plotly_white+geopulse",
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="Inter, sans-serif", color=TEXT),
        margin=dict(l=10, r=10, t=48, b=12),
        height=height,
        title_font=dict(size=15),
        colorway=SERIES,
    )
    fig.update_xaxes(gridcolor="#E7ECF3", zeroline=False, color=MUTED)
    fig.update_yaxes(gridcolor="#E7ECF3", zeroline=False, color=MUTED)
    return fig


def bar_chart(df, x, y, title):
    top = df[y].max()
    fig = px.bar(df, x=x, y=y, title=title)
    fig.update_traces(marker_color=[RIVER if v == top else "#3B4F9C" for v in df[y]])
    fig.update_xaxes(title=None)
    return style(fig)


def show(fig) -> None:
    st.plotly_chart(fig, theme=None, **STRETCH)


def empty_state(icon: str, title: str, text: str) -> None:
    """Friendly placeholder instead of a bare info box."""
    st.markdown(
        f'<div class="gp-empty"><div class="ico">{icon}</div><div class="t">{html.escape(title)}</div>'
        f'<div class="d">{html.escape(text)}</div></div>', unsafe_allow_html=True)


MAP_HTML = """<!doctype html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.9.4/leaflet.css">
<style>
html,body,#map{height:100%;width:100%;margin:0;padding:0;background:#0B1220}
body{font-family:Inter,system-ui,-apple-system,sans-serif}
.gp-osm{filter:none}
.rank{width:28px;height:28px;border-radius:50%;color:#fff;font:700 12px/24px Inter,system-ui,sans-serif;text-align:center;border:2px solid #fff;box-shadow:0 1px 5px rgba(16,24,40,.35)}
.legend{background:rgba(17,26,45,.94);padding:8px 10px;border-radius:10px;font-size:11px;color:#B8C2D6;box-shadow:0 1px 5px rgba(16,24,40,.2);line-height:1.55}
.legend b{color:#E6EAF2}
.legend i{display:inline-block;width:10px;height:10px;border-radius:50%;margin-right:6px}
.legend .bar{height:8px;width:130px;border-radius:4px;margin:5px 0 2px;background:linear-gradient(90deg,#93C5FD,#2563EB,#F59E0B,#EF4444)}
.legend .ends{display:flex;justify-content:space-between;color:#667085}
.leaflet-control-layers{border-radius:10px!important;border:0!important;box-shadow:0 1px 5px rgba(16,24,40,.25)!important;font-weight:600}
.leaflet-tooltip{border-radius:8px;border:0;box-shadow:0 2px 8px rgba(0,0,0,.4);font-weight:600;color:#E6EAF2;background:#141D31}
</style></head><body><div id="map"></div>
<script src="https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.9.4/leaflet.js"></script>
<script>
var D = __DATA__;
var map = L.map('map', {preferCanvas: true}).setView(D.center, D.zoom);
var street = L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {maxZoom: 19, attribution: '&copy; OpenStreetMap contributors'});
var imagery = L.tileLayer('https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}', {maxZoom: 19, attribution: 'Imagery &copy; Esri, Maxar, Earthstar Geographics'});
var places = L.tileLayer('https://server.arcgisonline.com/ArcGIS/rest/services/Reference/World_Boundaries_and_Places/MapServer/tile/{z}/{y}/{x}', {maxZoom: 19, attribution: 'Labels &copy; Esri'});
var satellite = L.layerGroup([imagery, places]).addTo(map);
L.control.layers({'Map': street, 'Satellite': satellite}, null, {position: 'topright', collapsed: true}).addTo(map);

var STOPS = [[0, [147,197,253]], [0.4, [37,99,235]], [0.7, [245,158,11]], [1, [239,68,68]]];
function heatColor(w) {
  w = Math.max(0, Math.min(1, w));
  for (var i = 1; i < STOPS.length; i++) {
    if (w <= STOPS[i][0]) {
      var a = STOPS[i-1], b = STOPS[i], t = (w - a[0]) / ((b[0] - a[0]) || 1);
      var c = [0,1,2].map(function(k) { return Math.round(a[1][k] + (b[1][k] - a[1][k]) * t); });
      return 'rgb(' + c.join(',') + ')';
    }
  }
  return 'rgb(239,68,68)';
}
D.heat.forEach(function(p) {
  var col = heatColor(p[2]);
  [1, 0.72, 0.46, 0.24].forEach(function(k, i) {
    L.circleMarker([p[0], p[1]], {radius: p[3] * k, stroke: false, fillColor: col, fillOpacity: 0.10 + 0.07 * i, interactive: false}).addTo(map);
  });
});
D.dots.forEach(function(p) {
  var m = L.circleMarker([p.lat, p.lon], {radius: p.r || 5, color: '#fff', weight: 1, fillColor: p.color, fillOpacity: 0.9});
  if (p.tip) m.bindTooltip(p.tip);
  m.addTo(map);
});
D.pins.forEach(function(p) {
  var layer;
  if (p.label) {
    var icon = L.divIcon({className: '', html: '<div class="rank" style="background:' + p.color + '">' + p.label + '</div>', iconSize: [28, 28], iconAnchor: [14, 14]});
    layer = L.marker([p.lat, p.lon], {icon: icon});
  } else {
    layer = L.circleMarker([p.lat, p.lon], {radius: p.r || 7, color: '#fff', weight: 2, fillColor: p.color || '#2563EB', fillOpacity: 1});
  }
  if (p.tip) layer.bindTooltip(p.tip);
  if (p.popup) layer.bindPopup(p.popup);
  layer.addTo(map);
});
var pts = [].concat(D.heat, D.pins, D.dots).map(function(p) { return Array.isArray(p) ? [p[0], p[1]] : [p.lat, p.lon]; });
if (pts.length > 1) {
  var bounds = L.latLngBounds(pts);
  if (bounds.isValid() && !bounds.getSouthWest().equals(bounds.getNorthEast())) map.fitBounds(bounds, {padding: [60, 60], maxZoom: D.zoom});
}
if (D.legend) {
  var lg = L.control({position: 'bottomleft'});
  lg.onAdd = function() {
    var d = L.DomUtil.create('div', 'legend');
    var h = '<b>' + D.legend.title + '</b>';
    if (D.legend.gradient) {
      h += '<div class="bar"></div><div class="ends"><span>Low</span><span>High</span></div>';
    } else {
      D.legend.items.forEach(function(it) { h += '<div><i style="background:' + it[0] + '"></i>' + it[1] + '</div>'; });
    }
    d.innerHTML = h;
    return d;
  };
  lg.addTo(map);
}
</script></body></html>"""


def draw_map(center, height: int = 450, zoom: int = 14, heat=None, pins=None, dots=None, legend=None) -> None:
    """Plain Leaflet map in an iframe of an exact height: street/satellite switch, heat blobs, pins, dots and a legend.
    Text passed in (tip, popup, legend) must already be HTML-escaped."""
    data = {"center": [float(center[0]), float(center[1])], "zoom": zoom, "heat": heat or [], "pins": pins or [], "dots": dots or [], "legend": legend}
    payload = json.dumps(data, default=lambda o: o.item() if hasattr(o, "item") else str(o)).replace("</", "<\\/")
    components.html(MAP_HTML.replace("__DATA__", payload), height=height)


def heat_points(areas: pd.DataFrame, weights, radius: float) -> list:
    """Heat blobs for each area: colour and size grow with the weight (0 to 1)."""
    return [[float(la), float(lo), float(w), float(radius) * (0.7 + 0.5 * float(w))]
            for la, lo, w in zip(areas["Latitude"], areas["Longitude"], weights)]


def area_pins(areas: pd.DataFrame) -> list:
    return [{"lat": float(r["Latitude"]), "lon": float(r["Longitude"]), "color": RIVER, "r": 7, "tip": html.escape(str(r["Area"])),
             "popup": (f"<b>{html.escape(str(r['Area']))}</b><br>Visits: {float(r['Visits']):,.0f}<br>Stores: {int(r['Retail Stores'])}"
                       f"<br>Opportunity: {float(r['Opportunity Score']):.0f}/100")} for _, r in areas.iterrows()]


def store_dots(stores: pd.DataFrame, colors: dict, r: int = 5) -> list:
    return [{"lat": float(x.Latitude), "lon": float(x.Longitude), "color": colors[x.Category], "r": r,
             "tip": html.escape(f"{x.Store} ({x.Category})")} for x in sample_stores(stores).itertuples()]


def category_legend(colors: dict, title: str = "Store category") -> dict:
    return {"title": html.escape(title), "items": [[c, html.escape(str(k))] for k, c in list(colors.items())[:8]]}


def panel(title: str):
    """A bordered card that really wraps the widgets drawn inside it."""
    key = "panel_" + re.sub(r"\W+", "_", title.lower()).strip("_")
    try:
        box = st.container(border=True, key=key)
    except TypeError:  # older Streamlit without container keys
        box = st.container(border=True)
    box.markdown(f'<div class="gp-panel-title">{html.escape(title)}</div>', unsafe_allow_html=True)
    return box




def card(key: str):
    """Bordered card without a title (styled by the panel_ key prefix)."""
    try:
        return st.container(border=True, key="panel_" + key)
    except TypeError:
        return st.container(border=True)


def switch(options: list, key: str) -> str:
    """Compact view switcher. Only the chosen view is drawn, which keeps pages light and short."""
    if hasattr(st, "segmented_control"):
        v = st.segmented_control("View", options, selection_mode="single", default=options[0], key=key, label_visibility="collapsed")
    else:
        v = st.radio("View", options, horizontal=True, key=key, label_visibility="collapsed")
    return v if v in options else options[0]


def page_header(title: str, sub: str = "") -> None:
    """One slim row: title and one-line summary on the left, data badges on the right."""
    mode = CTX["mode"]
    live = "live" if mode == "Your data" else ""
    tip = ' title="Visits, rent and trends are simulated. Upload your own files on the Data page."' if mode == "Demo data" else ""
    badges = (f'<span class="gp-badge {live}"{tip}>{html.escape(mode)}</span>'
              f'<span class="gp-badge">Stores: {html.escape(CTX["store_src"])}</span>'
              f'<span class="gp-badge">{len(CTX["areas"])} areas</span>')
    st.markdown(f'<div class="gp-head"><div><div class="gp-h1">{html.escape(title)}</div>'
                f'<div class="gp-sub2">{html.escape(sub)}</div></div><div class="gp-badges">{badges}</div></div>',
                unsafe_allow_html=True)


def takeaway(text: str) -> None:
    """One plain-language sentence. Pass text that is already HTML-escaped."""
    st.markdown(f'<div class="gp-takeaway">💡 {text}</div>', unsafe_allow_html=True)


def sample_stores(df: pd.DataFrame, cap: int = 1500) -> pd.DataFrame:
    """Keep maps fast when a source returns thousands of shops."""
    return df if len(df) <= cap else df.sample(cap, random_state=1)

# =====================================================================
# DATA LAYER
# =====================================================================
@st.cache_data
def demo_areas() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "Area": ["Zone A", "Zone B", "Zone C", "Zone D", "Zone E"],
            "Latitude": [26.1445, 26.1500, 26.1380, 26.1580, 26.1300],
            "Longitude": [91.7362, 91.7450, 91.7280, 91.7320, 91.7500],
            "Visits": [1250, 980, 1560, 740, 1120],
            "Retail Stores": [12, 9, 15, 6, 11],
            "Opportunity Score": [78, 65, 89, 54, 73],
        }
    )


def prepare_areas(df: pd.DataFrame) -> pd.DataFrame:
    d = df.copy()
    for c in ["Latitude", "Longitude", "Visits"]:
        d[c] = pd.to_numeric(d[c], errors="coerce")
    d = d.dropna(subset=["Area", "Latitude", "Longitude", "Visits"]).drop_duplicates("Area").reset_index(drop=True)
    d["Area"] = d["Area"].astype(str)
    if "Retail Stores" not in d.columns:
        d["Retail Stores"] = (d["Visits"] / 110).round()
    d["Retail Stores"] = pd.to_numeric(d["Retail Stores"], errors="coerce").fillna(0).astype(int)
    per_store = d["Visits"] / d["Retail Stores"].clip(lower=1)
    if "Opportunity Score" not in d.columns:
        d["Opportunity Score"] = (100 * (0.6 * norm(d["Visits"]) + 0.4 * norm(per_store))).round()
    d["Opportunity Score"] = pd.to_numeric(d["Opportunity Score"], errors="coerce").fillna(50).round().astype(int)
    if "Rent Index" not in d.columns:
        d["Rent Index"] = (30 + 60 * norm(d["Visits"])).round()
    d["Rent Index"] = pd.to_numeric(d["Rent Index"], errors="coerce").fillna(50).round().astype(int)
    return d[AREA_COLS]


@st.cache_data
def make_hourly(areas: pd.DataFrame) -> pd.DataFrame:
    """Simulated visits per area, day of week and hour."""
    rng = np.random.default_rng(7)
    hours = np.arange(24)

    def profile(lunch, evening):
        p = 0.7 * np.exp(-((hours - lunch) ** 2) / 10) + np.exp(-((hours - evening) ** 2) / 6)
        p = np.where((hours >= 8) & (hours <= 22), p, p * 0.05)
        return p / p.sum()

    weekday, weekend = profile(12.5, 18), profile(14.5, 19)
    day_factor = [0.9, 0.85, 0.9, 0.95, 1.1, 1.3, 1.2]
    rows = []
    for _, a in areas.iterrows():
        for i, (day, f) in enumerate(zip(DAYS, day_factor)):
            p = weekday if i < 5 else weekend
            v = a["Visits"] * f * p * rng.normal(1, 0.06, 24)
            rows += [(a["Area"], day, int(h), float(v[h])) for h in hours]
    return pd.DataFrame(rows, columns=["Area", "Day", "Hour", "Visits"])


@st.cache_data
def make_weekly(areas: pd.DataFrame) -> pd.DataFrame:
    """Simulated weekly visits for the last 52 weeks, with trend and yearly seasonality."""
    rng = np.random.default_rng(11)
    weeks = pd.date_range(end=pd.Timestamp.today().normalize(), periods=52, freq="W-MON")
    t = np.arange(len(weeks))
    growth = {"Zone A": 0.004, "Zone B": 0.0015, "Zone C": 0.006, "Zone D": -0.001, "Zone E": 0.003}
    frames = []
    for _, a in areas.iterrows():
        g = growth.get(a["Area"], rng.uniform(-0.001, 0.006))
        phase = rng.uniform(0, 2 * np.pi)
        vals = a["Visits"] * 7 * 0.85 * (1 + g * t) * (1 + 0.10 * np.sin(2 * np.pi * t / 52 + phase))
        vals = vals * rng.normal(1, 0.035, len(t))
        frames.append(pd.DataFrame({"Area": a["Area"], "Week": weeks, "Visits": vals}))
    return pd.concat(frames, ignore_index=True)


@st.cache_data
def make_stores(areas: pd.DataFrame) -> pd.DataFrame:
    """Simulated store locations that match each area's store count."""
    rng = np.random.default_rng(21)
    cats = list(CATS)
    rows = []
    for _, a in areas.iterrows():
        for i in range(int(a["Retail Stores"])):
            rows.append(
                {
                    "Store": f'{a["Area"]} store {i + 1}',
                    "Area": a["Area"],
                    "Category": str(rng.choice(cats)),
                    "Latitude": a["Latitude"] + rng.normal(0, 0.004),
                    "Longitude": a["Longitude"] + rng.normal(0, 0.004),
                }
            )
    return pd.DataFrame(rows, columns=STORE_COLS)


def assign_area(stores: pd.DataFrame, areas: pd.DataFrame, max_km: float = 3.0) -> pd.DataFrame:
    """Give each store the nearest area; drop stores farther than max_km from every area."""
    if stores.empty:
        return stores.assign(Area=pd.Series(dtype=str))[STORE_COLS]
    d = haversine_km(
        stores["Latitude"].to_numpy()[:, None], stores["Longitude"].to_numpy()[:, None],
        areas["Latitude"].to_numpy()[None, :], areas["Longitude"].to_numpy()[None, :],
    )
    out = stores.copy()
    out["Area"] = areas["Area"].to_numpy()[d.argmin(axis=1)]
    return out[d.min(axis=1) <= max_km][STORE_COLS].reset_index(drop=True)


def osm_category(tags: dict):
    shop, amenity = tags.get("shop"), tags.get("amenity")
    if amenity in {"cafe", "restaurant", "fast_food", "ice_cream"}:
        return "Food & Beverage"
    if amenity == "pharmacy" or shop in {"chemist", "pharmacy", "medical_supply", "optician", "beauty", "hairdresser", "cosmetics", "perfumery"}:
        return "Health & Beauty"
    if shop in {"supermarket", "convenience", "greengrocer", "grocery", "bakery", "butcher", "department_store", "kiosk", "general", "wholesale", "mall", "confectionery", "dairy"}:
        return "Grocery"
    if shop in {"clothes", "shoes", "boutique", "jewelry", "fashion_accessories", "bag", "tailor", "watches", "fabric"}:
        return "Fashion"
    if shop in {"electronics", "mobile_phone", "computer", "hifi", "electrical", "appliance", "telecommunication"}:
        return "Electronics"
    if shop in {"furniture", "hardware", "doityourself", "houseware", "kitchen", "interior_decoration", "bed", "carpet", "curtain", "paint"}:
        return "Home & Furniture"
    if shop:
        return "Other retail"
    return None


@st.cache_data(ttl=86400, show_spinner=False)
def fetch_osm(south: float, west: float, north: float, east: float) -> pd.DataFrame:
    """Every shop and eatery OpenStreetMap has in the box. Raises on failure so errors are not cached."""
    bbox = f"{south},{west},{north},{east}"
    query = (
        f'[out:json][timeout:60];(nwr["shop"]({bbox});'
        f'nwr["amenity"~"^(cafe|restaurant|fast_food|ice_cream|pharmacy)$"]({bbox}););out center 8000;'
    )
    r, last = None, None
    for url in ("https://overpass-api.de/api/interpreter", "https://overpass.kumi.systems/api/interpreter"):
        try:
            r = requests.post(url, data={"data": query}, timeout=75,
                              headers={"User-Agent": "GeoPulse/1.0 (retail analytics demo)"})
            r.raise_for_status()
            break
        except Exception as exc:
            r, last = None, exc
    if r is None:
        raise last
    rows = []
    for el in r.json().get("elements", []):
        tags = el.get("tags", {})
        cat = osm_category(tags)
        lat = el.get("lat", (el.get("center") or {}).get("lat"))
        lon = el.get("lon", (el.get("center") or {}).get("lon"))
        if cat and lat is not None and lon is not None:
            rows.append({"Store": tags.get("name") or f"{cat} store", "Category": cat, "Latitude": lat, "Longitude": lon})
    if not rows:
        raise ValueError("No stores returned for this area")
    return pd.DataFrame(rows, columns=["Store", "Category", "Latitude", "Longitude"]).drop_duplicates(["Store", "Latitude", "Longitude"])


GUWAHATI_BBOX = (26.05, 91.58, 26.25, 91.92)  # south, west, north, east


def label_area(stores: pd.DataFrame, areas: pd.DataFrame, max_km: float = 3.0) -> pd.DataFrame:
    """Keep every retailer. Name its nearest study area, or 'Outside study areas' if none is within max_km."""
    if stores.empty:
        return stores.assign(Area=pd.Series(dtype=str))[STORE_COLS]
    d = haversine_km(
        stores["Latitude"].to_numpy()[:, None], stores["Longitude"].to_numpy()[:, None],
        areas["Latitude"].to_numpy()[None, :], areas["Longitude"].to_numpy()[None, :],
    )
    out = stores.copy()
    out["Area"] = np.where(d.min(axis=1) <= max_km, areas["Area"].to_numpy()[d.argmin(axis=1)], "Outside study areas")
    return out[STORE_COLS].reset_index(drop=True)


# Google Places (New) Text Search. Needs a key with billing enabled; every request is billed by Google.
GOOGLE_URL = "https://places.googleapis.com/v1/places:searchText"
GOOGLE_QUERIES = {
    "Grocery": ["supermarket", "grocery store", "convenience store"],
    "Fashion": ["clothing store", "shoe store", "jewelry store"],
    "Electronics": ["electronics store", "mobile phone shop"],
    "Food & Beverage": ["restaurant", "cafe"],
    "Health & Beauty": ["pharmacy", "beauty salon"],
    "Home & Furniture": ["furniture store", "hardware store"],
}
GOOGLE_PAGES = 3


def google_request_estimate(n_areas: int) -> int:
    return n_areas * sum(len(v) for v in GOOGLE_QUERIES.values()) * GOOGLE_PAGES


@st.cache_data(ttl=86400, show_spinner=False)
def fetch_google_places(api_key: str, centers: tuple, radius_m: int = 3000) -> pd.DataFrame:
    """Retailers around each area centre. The key is sent in a header, never in the URL."""
    headers = {
        "Content-Type": "application/json",
        "X-Goog-Api-Key": api_key,
        "X-Goog-FieldMask": "places.id,places.displayName,places.location,nextPageToken",
    }
    seen, rows = set(), []
    for cat, terms in GOOGLE_QUERIES.items():
        for term in terms:
            for lat, lon in centers:
                token = None
                for _ in range(GOOGLE_PAGES):
                    body = {"textQuery": term, "pageSize": 20,
                            "locationBias": {"circle": {"center": {"latitude": lat, "longitude": lon}, "radius": float(radius_m)}}}
                    if token:
                        body["pageToken"] = token
                    r = requests.post(GOOGLE_URL, json=body, headers=headers, timeout=20)
                    if r.status_code != 200:
                        try:
                            msg = r.json().get("error", {}).get("message", r.reason)
                        except Exception:
                            msg = r.reason
                        raise RuntimeError(f"Google returned {r.status_code}: {msg}")
                    data = r.json()
                    for pl in data.get("places", []):
                        pid = pl.get("id")
                        loc = pl.get("location") or {}
                        if pid in seen or "latitude" not in loc:
                            continue
                        seen.add(pid)
                        rows.append({"Store": (pl.get("displayName") or {}).get("text") or f"{cat} store", "Category": cat,
                                     "Latitude": loc["latitude"], "Longitude": loc["longitude"]})
                    token = data.get("nextPageToken")
                    if not token:
                        break
    if not rows:
        raise ValueError("Google returned no places for these areas")
    return pd.DataFrame(rows, columns=["Store", "Category", "Latitude", "Longitude"])


# ---- uploads ----
ALIASES = {
    "lat": "Latitude", "lng": "Longitude", "lon": "Longitude", "long": "Longitude",
    "stores": "Retail Stores", "opportunity": "Opportunity Score", "rent": "Rent Index",
}


def canon_cols(df: pd.DataFrame, wanted: list) -> pd.DataFrame:
    by_lower = {w.lower(): w for w in wanted}
    ren = {}
    for c in df.columns:
        key = str(c).strip().lower().replace("_", " ")
        target = by_lower.get(key) or ALIASES.get(key)
        if target in wanted:
            ren[c] = target
    return df.rename(columns=ren)


def read_upload(file, wanted, required):
    """Return (DataFrame or None, error message or None)."""
    try:
        df = pd.read_csv(file)
    except Exception as exc:
        return None, f"Could not read {file.name}: {exc}"
    df = canon_cols(df, wanted)
    missing = [c for c in required if c not in df.columns]
    if missing:
        return None, f'{file.name} is missing column(s): {", ".join(missing)}. Found: {", ".join(map(str, df.columns))}.'
    return df, None


def normalize_stores(df: pd.DataFrame, areas: pd.DataFrame) -> pd.DataFrame:
    d = df.copy()
    for c in ["Latitude", "Longitude"]:
        d[c] = pd.to_numeric(d[c], errors="coerce")
    d = d.dropna(subset=["Latitude", "Longitude"]).reset_index(drop=True)
    if "Store" not in d.columns:
        d["Store"] = [f"Store {i + 1}" for i in range(len(d))]
    d["Category"] = d["Category"].fillna("Other").astype(str)
    if "Area" not in d.columns:
        return assign_area(d, areas, max_km=50)
    d["Area"] = d["Area"].astype(str)
    return d[STORE_COLS]


def prepare_weekly(df: pd.DataFrame) -> pd.DataFrame:
    d = df.copy()
    d["Week"] = pd.to_datetime(d["Week"], errors="coerce")
    d["Visits"] = pd.to_numeric(d["Visits"], errors="coerce")
    d["Area"] = d["Area"].astype(str)
    return d.dropna(subset=["Week", "Visits"]).sort_values(["Area", "Week"]).reset_index(drop=True)


def prepare_hourly(df: pd.DataFrame) -> pd.DataFrame:
    d = df.copy()
    d["Hour"] = pd.to_numeric(d["Hour"], errors="coerce")
    d["Visits"] = pd.to_numeric(d["Visits"], errors="coerce")
    d["Day"] = d["Day"].astype(str).str.strip().str[:3].str.title()
    d["Area"] = d["Area"].astype(str)
    d = d.dropna(subset=["Hour", "Visits"])
    d["Hour"] = d["Hour"].astype(int)
    return d[d["Day"].isin(DAYS) & d["Hour"].between(0, 23)].reset_index(drop=True)


def load_data(source: str, api_key: str = "") -> dict:
    up = st.session_state.get("upload", {})
    notes = []
    if "areas" in up:
        areas, mode = prepare_areas(up["areas"]), "Your data"
    else:
        areas, mode = prepare_areas(demo_areas()), "Demo data"

    all_stores = None
    if "stores" in up:
        stores, store_src = normalize_stores(up["stores"], areas), "Uploaded"
    elif source.startswith("OpenStreetMap"):
        try:
            with st.spinner("Loading every Guwahati retailer from OpenStreetMap"):
                if mode == "Demo data":
                    bounds = GUWAHATI_BBOX
                else:
                    bounds = (round(areas["Latitude"].min() - 0.05, 4), round(areas["Longitude"].min() - 0.05, 4),
                              round(areas["Latitude"].max() + 0.05, 4), round(areas["Longitude"].max() + 0.05, 4))
                raw = fetch_osm(*bounds)
                stores, all_stores = assign_area(raw, areas), label_area(raw, areas)
            if all_stores.empty:
                raise ValueError("no stores returned")
            store_src = "OpenStreetMap"
        except Exception as exc:
            notes.append(f"Could not load OpenStreetMap retailers ({exc}). Showing simulated stores instead.")
            stores, store_src, all_stores = make_stores(areas), "Simulated", None
    elif source.startswith("Google"):
        if not api_key:
            notes.append("Add your Google Places API key under Data source in the sidebar to load retailers from Google. Showing simulated stores for now.")
            stores, store_src = make_stores(areas), "Simulated"
        else:
            try:
                with st.spinner("Loading retailers from Google Places (first load can take a minute)"):
                    centers = tuple((round(float(a), 5), round(float(o), 5)) for a, o in zip(areas["Latitude"], areas["Longitude"]))
                    raw = fetch_google_places(api_key, centers)
                    stores, all_stores = assign_area(raw, areas), label_area(raw, areas)
                if all_stores.empty:
                    raise ValueError("no stores returned")
                store_src = "Google Places"
            except Exception as exc:
                notes.append(f"Could not load Google Places retailers ({exc}). Showing simulated stores instead.")
                stores, store_src, all_stores = make_stores(areas), "Simulated", None
    else:
        stores, store_src = make_stores(areas), "Simulated"
    if all_stores is None:
        all_stores = stores.copy()

    counts = stores.groupby("Area").size()
    areas = areas.copy()
    areas["Retail Stores"] = areas["Area"].map(counts).fillna(0).astype(int)

    weekly = prepare_weekly(up["weekly"]) if "weekly" in up else make_weekly(areas)
    hourly = prepare_hourly(up["hourly"]) if "hourly" in up else make_hourly(areas)
    return {"areas": areas, "stores": stores, "all_stores": all_stores, "weekly": weekly, "hourly": hourly,
            "mode": mode, "store_src": store_src, "notes": notes}


# =====================================================================
# ANALYTICS
# =====================================================================
def score_areas(areas: pd.DataFrame, w_demand=40, w_gap=40, w_base=20) -> pd.DataFrame:
    """Weighted site score: demand, under-served gap (visits per store) and baseline opportunity."""
    d = areas.copy()
    d["Visits per Store"] = d["Visits"] / d["Retail Stores"].clip(lower=1)
    total = (w_demand + w_gap + w_base) or 1
    d["Site Score"] = 100 * (
        w_demand * norm(d["Visits"]) + w_gap * norm(d["Visits per Store"]) + w_base * norm(d["Opportunity Score"])
    ) / total
    d["Rank"] = d["Site Score"].rank(ascending=False, method="first").astype(int)
    return d.sort_values("Rank").reset_index(drop=True)


BUDGET_WEIGHTS = {"Low": (0.35, 0.35, 0.30), "Medium": (0.45, 0.40, 0.15), "High": (0.50, 0.50, 0.0)}


def recommend(areas: pd.DataFrame, stores: pd.DataFrame, category: str, budget: str) -> pd.DataFrame:
    """Rank areas for opening a store of one category: demand, category gap and rent."""
    d = areas.copy()
    n_cat = stores[stores["Category"] == category].groupby("Area").size()
    d["Category Stores"] = d["Area"].map(n_cat).fillna(0).astype(int)
    d["Visits per Category Store"] = d["Visits"] / (d["Category Stores"] + 1)
    w_demand, w_gap, w_rent = BUDGET_WEIGHTS[budget]
    d["Score"] = 100 * (
        w_demand * norm(d["Visits"]) + w_gap * norm(d["Visits per Category Store"]) + w_rent * (1 - norm(d["Rent Index"]))
    )
    return d.sort_values("Score", ascending=False).reset_index(drop=True)


def why_text(r: pd.Series, category: str, mean_rent: float) -> str:
    n = int(r["Category Stores"])
    existing = f"No {category} stores yet" if n == 0 else f'{n} {category} store{"s" if n != 1 else ""} today'
    if r["Rent Index"] > 1.1 * mean_rent:
        rent = "higher than average"
    elif r["Rent Index"] < 0.9 * mean_rent:
        rent = "lower than average"
    else:
        rent = "about average"
    return f'{r["Visits"]:,.0f} visits on a typical day. {existing}, or {r["Visits per Category Store"]:,.0f} visits per store. Rent is {rent}.'


def seasonal_feats(idx, seasonal: bool) -> np.ndarray:
    t = np.asarray(idx, dtype=float)
    cols = [t / 52.0]
    if seasonal:
        for k in (1, 2):
            cols += [np.sin(2 * np.pi * k * t / 52), np.cos(2 * np.pi * k * t / 52)]
    return np.column_stack(cols)


def mape(actual, pred) -> float:
    return float(np.mean(np.abs((actual - pred) / actual)) * 100)


def evaluate_models(y: np.ndarray):
    """Hold out the last weeks, fit on the rest and compare error (MAPE) across models."""
    n = len(y)
    hold = max(2, min(8, n // 4))
    train, test = y[:-hold], y[-hold:]
    future = np.arange(len(train), n)
    scores = {"Last value (baseline)": mape(test, np.repeat(train[-1], hold))}
    lin = Ridge(alpha=0.1).fit(seasonal_feats(np.arange(len(train)), False), train)
    scores["Linear trend"] = mape(test, lin.predict(seasonal_feats(future, False)))
    if n >= 40:
        sea = Ridge(alpha=0.1).fit(seasonal_feats(np.arange(len(train)), True), train)
        scores["Seasonal ridge"] = mape(test, sea.predict(seasonal_feats(future, True)))
    return scores, hold


def forecast(area: str, horizon: int, uplift: float = 0.0):
    w = CTX["weekly"]
    h = w[w["Area"] == area].sort_values("Week").reset_index(drop=True)
    y = h["Visits"].to_numpy(dtype=float)
    scores, hold = evaluate_models(y)
    candidates = {k: v for k, v in scores.items() if not k.startswith("Last")}
    chosen = min(candidates, key=candidates.get)
    seasonal = chosen == "Seasonal ridge"
    model = Ridge(alpha=0.1).fit(seasonal_feats(np.arange(len(y)), seasonal), y)
    sigma = float(np.std(y - model.predict(seasonal_feats(np.arange(len(y)), seasonal))))
    fx = np.arange(len(y), len(y) + horizon)
    fy = model.predict(seasonal_feats(fx, seasonal)) * (1 + uplift)
    dates = h["Week"].iloc[-1] + pd.to_timedelta(7 * np.arange(1, horizon + 1), unit="D")
    fc = pd.DataFrame({"Week": dates, "Forecast": fy, "Low": fy - 1.28 * sigma, "High": fy + 1.28 * sigma})
    return h, fc, scores, hold, chosen



# =====================================================================
# PAGES (focused set: five pages, each built to fit one screen)
# =====================================================================
def kpi_card(icon: str, label: str, value: str, sub: str, tone: str, hero: bool = False) -> None:
    st.markdown(f'<div class="gp-kpi {tone}{" hero" if hero else ""}"><div class="gp-kpi-ic">{icon}</div><div>'
                f'<div class="gp-kpi-l">{html.escape(label)}</div><div class="gp-kpi-v">{html.escape(value)}</div>'
                f'<div class="gp-kpi-s">{html.escape(sub)}</div></div></div>', unsafe_allow_html=True)


def page_overview():
    areas, weekly, stores = CTX["areas"], CTX["weekly"], CTX["stores"]
    scored = score_areas(areas)
    lead = scored.iloc[0]
    sub = f'{lead["Area"]} leads on site score ({lead["Site Score"]:.0f}/100).'
    if not stores.empty:
        sub += f' {stores["Category"].value_counts().idxmax()} is the most common store type.'
    page_header("Overview", sub)

    k = st.columns(4, gap="small")
    with k[0]:
        kpi_card("👣", "Daily visits", f'{areas["Visits"].sum():,.0f}', f"across {len(areas)} areas", "blue")
    with k[1]:
        kpi_card("🏪", "Retail stores", f'{int(areas["Retail Stores"].sum()):,}', f'{stores["Category"].nunique() if not stores.empty else 0} categories', "teal")
    with k[2]:
        kpi_card("🎯", "Average opportunity", f'{areas["Opportunity Score"].mean():.0f} / 100', f'best area scores {areas["Opportunity Score"].max():.0f}', "amber")
    with k[3]:
        kpi_card("🏆", "Top area", str(lead["Area"]), f'site score {lead["Site Score"]:.0f} / 100', "plum", hero=True)

    left, right = st.columns([1.45, 1], gap="medium")
    with left, panel("Where visits concentrate"):
        top_v = max(float(areas["Visits"].max()), 1.0)
        draw_map([areas["Latitude"].mean(), areas["Longitude"].mean()], height=440, zoom=14,
                 heat=heat_points(areas, areas["Visits"] / top_v, 44), pins=area_pins(areas),
                 legend={"title": "Daily visits", "gradient": True})

    with right, card("overview_side"):
        t1, t2, t3 = st.tabs(["Top areas", "Categories", "Weekly trend"])
        with t1:
            top = areas.sort_values("Visits", ascending=False).head(8).sort_values("Visits")
            fig = px.bar(top, x="Visits", y="Area", orientation="h", text="Visits")
            fig.update_traces(marker_color=[RIVER if v == top["Visits"].max() else "#4A5FB0" for v in top["Visits"]],
                              texttemplate="%{text:,.0f}", textposition="outside", cliponaxis=False)
            try:
                fig.update_traces(marker_cornerradius=8)
            except Exception:
                pass
            fig.update_layout(showlegend=False, xaxis_title=None, yaxis_title=None, bargap=.35)
            fig.update_xaxes(showgrid=False, showticklabels=False)
            show(style(fig, 395).update_layout(margin=dict(l=0, r=40, t=6, b=0)))
        with t2:
            if stores.empty:
                st.caption("No store data for the current filters.")
            else:
                cat = stores.groupby("Category").size().reset_index(name="Stores").sort_values("Stores", ascending=False)
                colors = cat_colors(list(cat["Category"]))
                fig = px.pie(cat, names="Category", values="Stores", hole=.64, color="Category", color_discrete_map=colors)
                fig.update_traces(textposition="inside", textinfo="percent", marker=dict(line=dict(color=PAPER, width=3)))
                fig.update_layout(legend=dict(orientation="h", x=.5, xanchor="center", y=-.02, font=dict(size=11)),
                                  margin=dict(l=0, r=0, t=4, b=0), height=395,
                                  annotations=[dict(text=f"<b>{len(stores):,}</b><br><sup>stores</sup>", x=.5, y=.5, showarrow=False, font=dict(size=24, color=TEXT))])
                st.plotly_chart(fig, theme=None, **STRETCH)
        with t3:
            if weekly.empty:
                st.caption("No weekly data for the current filters.")
            else:
                total = weekly.groupby("Week", as_index=False)["Visits"].sum()
                fig = px.area(total, x="Week", y="Visits")
                fig.update_traces(line=dict(color=RIVER, width=3, shape="spline"), fillcolor="rgba(37,99,235,.12)")
                fig.update_xaxes(title=None)
                fig.update_yaxes(title=None)
                show(style(fig, 395).update_layout(margin=dict(l=0, r=0, t=6, b=0)))


# ---------------------------------------------------------------- Explore
def page_explore():
    page_header("Explore", "The map, the busiest hours and the competition in the selected areas.")
    view = switch(["Heatmap", "Peak hours", "Competitors"], "explore_view")
    {"Heatmap": explore_heatmap, "Peak hours": explore_peak, "Competitors": explore_competitors}[view]()


def explore_heatmap():
    areas, stores = CTX["areas"], CTX["stores"]
    left, right = st.columns([3.2, 1], gap="medium")
    with right, card("heat_ctrl"):
        metric = st.selectbox("Heat intensity", ["Visits", "Opportunity Score"])
        radius = st.slider("Radius", 10, 60, 30)
        show_areas = st.toggle("Area pins", value=True)
        show_stores = st.toggle("Stores", value=False)
        st.caption("Blue is lighter traffic. Amber and red are heavier.")
    with left, card("heat_map"):
        weights = areas[metric] / max(float(areas[metric].max()), 1.0)
        dots, legend = [], {"title": html.escape(metric), "gradient": True}
        if show_stores and not stores.empty:
            colors = cat_colors(sorted(stores["Category"].unique()))
            dots, legend = store_dots(stores, colors, 4), category_legend(colors)
        draw_map([areas["Latitude"].mean(), areas["Longitude"].mean()], height=580, zoom=14,
                 heat=heat_points(areas, weights, radius * 1.6), pins=area_pins(areas) if show_areas else [], dots=dots, legend=legend)


def explore_peak():
    h = CTX["hourly"]
    h = h[h["Area"].isin(CTX["areas"]["Area"])]
    if h.empty:
        empty_state("🕒", "No hourly data for these areas", "Upload an hourly file on the Data page, or pick other areas in the sidebar.")
        return
    grid = h.pivot_table(index="Day", columns="Hour", values="Visits", aggfunc="sum").reindex(DAYS)
    shown = grid[[c for c in grid.columns if 7 <= c <= 23]]  # hide the empty night hours
    top = grid.stack().sort_values(ascending=False).head(3)
    daily = h.groupby("Day")["Visits"].sum().reindex(DAYS).fillna(0)
    wk = daily[DAYS[:5]].mean()
    uplift = f"{daily[DAYS[5:]].mean() / wk - 1:+.0%}" if wk > 0 else "n/a"
    weekday, weekend = shown.loc[DAYS[:5]].mean(), shown.loc[DAYS[5:]].mean()
    peak_h = int(grid.sum().idxmax())
    d0, h0 = top.index[0]

    left, right = st.columns([2.4, 1], gap="medium")
    with left:
        with panel("A typical day: weekdays vs weekends"):
            fig = go.Figure()
            fig.add_trace(go.Scatter(x=shown.columns, y=weekday.values, name="Weekday", mode="lines", line=dict(color=RIVER, width=3, shape="spline"),
                                     fill="tozeroy", fillcolor="rgba(37,99,235,.10)"))
            fig.add_trace(go.Scatter(x=shown.columns, y=weekend.values, name="Weekend", mode="lines", line=dict(color=GOLD, width=3, shape="spline")))
            fig.add_vline(x=peak_h, line_dash="dot", line_color=GAMOSA, annotation_text=f"Peak {peak_h:02d}:00", annotation_position="top")
            fig.update_xaxes(dtick=1, title=None, tickformat="d")
            fig.update_yaxes(title="Avg visits per hour")
            fig.update_layout(legend=dict(orientation="h", y=1.14, x=0))
            show(style(fig, 235).update_layout(margin=dict(l=0, r=0, t=26, b=0)))
        with panel("Every day and hour"):
            fig = px.imshow(shown, aspect="auto", color_continuous_scale=["#FFF7E6", GOLD, GAMOSA], labels=dict(x="Hour", y="", color="Visits"))
            fig.update_xaxes(dtick=1, side="bottom")
            fig.update_layout(coloraxis_showscale=False)
            show(style(fig, 190).update_layout(margin=dict(l=0, r=0, t=4, b=0)))
    with right:
        st.metric("Busiest slot", f"{d0} {h0:02d}:00", help="Highest visits in any single day and hour")
        st.metric("Busiest day", str(daily.idxmax()))
        st.metric("Weekend vs weekday", uplift, help="Average weekend day compared with the average weekday")
        with card("peak_top"):
            st.markdown('<div class="gp-panel-title">Top 3 slots</div>', unsafe_allow_html=True)
            for i, ((day, hour), v) in enumerate(top.items(), 1):
                st.markdown(f"**{i}. {day} {hour:02d}:00**  \n<span style='color:#667085'>about {v:,.0f} visits</span>", unsafe_allow_html=True)


def explore_competitors():
    stores, areas = CTX["stores"], CTX["areas"]
    view = stores[stores["Area"].isin(areas["Area"])]
    if view.empty:
        empty_state("🏪", "No stores match these filters", "Add a category or an area in the sidebar to see competitors.")
        return
    colors = cat_colors(sorted(view["Category"].unique()))
    counts = view.groupby("Area").size().rename("Stores").reset_index()
    crowded = counts.loc[counts["Stores"].idxmax()]

    left, right = st.columns([1.5, 1], gap="medium")
    with left, panel("Store locations by category"):
        draw_map([view["Latitude"].mean(), view["Longitude"].mean()], height=470, zoom=15,
                 dots=store_dots(view, colors, 6), legend=category_legend(colors))
        if len(view) > 1500:
            st.caption(f"Showing 1,500 of {len(view):,} stores to keep the map fast. Charts use all of them.")
    with right:
        k = st.columns(2)
        k[0].metric("Stores", f"{len(view):,}")
        k[1].metric("Most crowded", f'{crowded["Area"]}', help=f'{int(crowded["Stores"])} stores')
        with panel("Stores by area"):
            by_cat = view.groupby(["Area", "Category"]).size().rename("Stores").reset_index()
            fig = px.bar(by_cat, x="Area", y="Stores", color="Category", color_discrete_map=colors)
            fig.update_xaxes(title=None)
            fig.update_layout(legend=dict(orientation="h", y=-0.25, x=0, title=None, font=dict(size=11)))
            show(style(fig, 300).update_layout(margin=dict(l=0, r=0, t=6, b=0)))


# ---------------------------------------------------------------- Where to open
def page_where():
    areas, stores = CTX["areas"], CTX["stores"]
    cats = sorted(stores["Category"].unique()) or list(CATS)
    page_header("Where to open", "Rank areas for a new store, then check whether it would pay.")
    view = switch(["Best areas", "Profit check"], "where_view")
    if view == "Best areas":
        where_rank(areas, stores, cats)
    else:
        where_profit(areas, stores, cats)


def where_rank(areas, stores, cats):
    left, right = st.columns([1, 2.1], gap="medium")
    with left, card("where_ctrl"):
        category = st.selectbox("Business type", cats)
        budget = st.radio("Rent budget", ["Low", "Medium", "High"], index=1, horizontal=True,
                          help="Low budgets favor areas with lower rent. High budgets ignore rent.")
    ranked = recommend(areas, stores, category, budget)
    mean_rent = areas["Rent Index"].mean()
    with left, panel("Fit score"):
        fig = bar_chart(ranked.head(8), "Area", "Score", "").update_layout(title=None, margin=dict(l=0, r=0, t=6, b=0))
        show(style(fig, 250).update_layout(margin=dict(l=0, r=0, t=6, b=0)))
    with right:
        labels = ["Best fit", "Second choice", "Third choice"]
        for i, col in enumerate(st.columns(min(3, len(ranked)), gap="small")):
            r = ranked.iloc[i]
            col.markdown(
                f'<div class="gp-pick{" first" if i == 0 else ""}"><div class="gp-pick-top">{labels[i]}</div>'
                f'<div class="gp-name">{html.escape(r["Area"])}</div>'
                f'<div class="gp-score">{r["Score"]:.0f}<span>/100</span></div>'
                f'<div class="gp-why">{html.escape(why_text(r, category, mean_rent))}</div></div>', unsafe_allow_html=True)
        with panel("Ranked areas on the map"):
            pins = [{"lat": float(r["Latitude"]), "lon": float(r["Longitude"]), "label": str(i + 1), "color": RIVER if i < 3 else "#98A2B3",
                     "tip": f'{i + 1}. {html.escape(str(r["Area"]))} · {r["Score"]:.0f}/100'} for i, r in ranked.iterrows()]
            draw_map([ranked["Latitude"].mean(), ranked["Longitude"].mean()], height=300, zoom=14, pins=pins)


def where_profit(areas, stores, cats):
    a = areas.set_index("Area")
    left, right = st.columns([1, 1.25], gap="medium")
    with left, card("profit_in"):
        c1, c2 = st.columns(2)
        area = c1.selectbox("Area", list(a.index))
        cat = c2.selectbox("Business type", cats)
        conv = st.slider("Visitors who buy (%)", 1.0, 15.0, 4.0, 0.5)
        s1, s2 = st.columns(2)
        spend = s1.number_input("Average spend (₹)", 50, 5000, 350, 25)
        cost = s2.number_input("Monthly running cost (₹)", 10000, 1000000, 120000, 5000)
    n = int(((stores["Area"] == area) & (stores["Category"] == cat)).sum())
    customers = a.loc[area, "Visits"] / (n + 1) * conv / 100
    revenue = customers * spend * 30
    profit = revenue - cost
    breakeven = cost / (spend * 30)
    with right:
        r1 = st.columns(2)
        r1[0].metric("Customers per day", f"{customers:,.0f}")
        r1[1].metric("Break-even customers/day", f"{breakeven:,.0f}")
        r2 = st.columns(2)
        r2[0].metric("Monthly revenue", f"₹{revenue:,.0f}")
        r2[1].metric("Monthly profit", f"₹{profit:,.0f}")
        if profit >= 0:
            st.success(f"At these assumptions a {cat} store in {area} covers its costs, with {n} similar store(s) nearby today.")
        else:
            st.warning(f"At these assumptions a {cat} store in {area} needs about {breakeven:,.0f} customers a day to break even.")
        st.caption("Estimate only: the area's daily visits are shared equally between existing stores of that type and the new one.")


# ---------------------------------------------------------------- Compare & forecast
def page_compare():
    page_header("Compare & forecast", "Put areas side by side, then see where weekly visits are heading.")
    view = switch(["Compare areas", "Forecast"], "cmp_view")
    compare_view() if view == "Compare areas" else forecast_view()


def compare_view():
    a = CTX["areas"].set_index("Area")
    names = list(a.index)
    if len(names) < 2:
        st.info("Select at least two areas in the sidebar to compare them.")
        return
    pick = st.multiselect("Areas to compare (up to 3)", names, default=names[:3], max_selections=3)
    if len(pick) < 2:
        st.info("Pick at least two areas to compare.")
        return
    left, right = st.columns([1, 1.1], gap="medium")
    with left, panel("Shape of each area (100 = highest)"):
        metrics = ["Visits", "Retail Stores", "Opportunity Score", "Rent Index"]
        scaled = a[metrics].apply(lambda s: 100 * s / max(s.max(), 1))
        fig = go.Figure()
        for i, n in enumerate(pick):
            v = scaled.loc[n].tolist()
            fig.add_trace(go.Scatterpolar(r=v + v[:1], theta=metrics + metrics[:1], name=n, fill="toself", line_color=SERIES[i], opacity=0.6))
        fig.update_layout(height=340, margin=dict(l=40, r=40, t=14, b=34), legend=dict(orientation="h", y=-0.12))
        st.plotly_chart(fig, theme=None, **STRETCH)
    with right, panel("Side by side"):
        rows = {"Daily visits": ("Visits", "{:,.0f}"), "Retail stores": ("Retail Stores", "{:,.0f}"),
                "Opportunity (0-100)": ("Opportunity Score", "{:,.0f}"), "Rent index": ("Rent Index", "{:,.0f}")}
        tbl = pd.DataFrame({n: [fmt.format(a.loc[n, col]) for col, fmt in rows.values()] for n in pick}, index=list(rows))
        st.dataframe(tbl, **STRETCH)
        best = a.loc[pick, "Opportunity Score"].idxmax()
        cheap = a.loc[pick, "Rent Index"].idxmin()
        takeaway(f"{html.escape(str(best))} has the highest opportunity score"
                 + (f", and {html.escape(str(cheap))} has the lowest rent." if cheap != best else " and also the lowest rent."))


def forecast_view():
    c1, c2, c3 = st.columns([1.2, 1, 1])
    area = c1.selectbox("Area", list(CTX["areas"]["Area"]))
    horizon = c2.slider("Weeks to project", 2, 12, 4)
    uplift = c3.slider("Scenario adjustment (%)", -20, 30, 0, help="Applies a flat increase or decrease to the projection.") / 100
    w = CTX["weekly"]
    if len(w[w["Area"] == area]) < 8:
        st.info("This area has fewer than 8 weeks of history. Widen the time window in the sidebar or upload more weekly data.")
        return
    hist, fc, scores, hold, chosen = forecast(area, horizon, uplift)
    left, right = st.columns([2.4, 1], gap="medium")
    with left, panel(f"{area}: weekly visits and projection"):
        fig = go.Figure()
        fig.add_trace(go.Scatter(x=list(fc["Week"]) + list(fc["Week"])[::-1], y=list(fc["High"]) + list(fc["Low"])[::-1],
                                 fill="toself", fillcolor="rgba(20,184,166,0.16)", line=dict(width=0), hoverinfo="skip", name="80% range"))
        fig.add_trace(go.Scatter(x=hist["Week"], y=hist["Visits"], mode="lines", name="Actual", line=dict(color=RIVER, width=2.5)))
        fig.add_trace(go.Scatter(x=[hist["Week"].iloc[-1]] + list(fc["Week"]), y=[hist["Visits"].iloc[-1]] + list(fc["Forecast"]),
                                 mode="lines+markers", name="Projection", line=dict(color=TEA, dash="dash", width=2.5)))
        fig.update_layout(title=None, legend=dict(orientation="h", y=1.1, x=0))
        fig.update_yaxes(title="Visits per week")
        show(style(fig, 330).update_layout(margin=dict(l=0, r=0, t=30, b=0)))
    recent, projected = hist["Visits"].tail(horizon).sum(), fc["Forecast"].sum()
    with right:
        st.metric(f"Last {horizon} weeks", f"{recent:,.0f}")
        st.metric(f"Next {horizon} weeks", f"{projected:,.0f}")
        st.metric("Change", f"{projected / recent - 1:+.1%}", delta=f"{projected - recent:+,.0f} visits")
        st.caption(f"Model: {chosen}, the lowest error ({scores[chosen]:.1f}% MAPE) when tested on the last {hold} weeks.")


# ---------------------------------------------------------------- Data
def page_data():
    up = st.session_state.get("upload", {})
    page_header("Data", "Use your own files, grab templates, or read how the numbers are made.")
    view = switch(["Upload", "Templates", "About the numbers"], "data_view")
    if view == "Upload":
        st.caption(("Using your uploaded files: " + ", ".join(up.keys()) + ".") if up else "Using the built-in demo data. Only the areas file is required. Retailer source is under Data source in the sidebar.")
        c1, c2 = st.columns(2, gap="medium")
        f_areas = c1.file_uploader("Areas (required)", type="csv", key="u_areas", help="Area, Latitude, Longitude, Visits. Optional: Retail Stores, Opportunity Score, Rent Index")
        f_stores = c2.file_uploader("Stores", type="csv", key="u_stores", help="Store, Category, Latitude, Longitude. Optional: Area")
        f_weekly = c1.file_uploader("Weekly visits", type="csv", key="u_weekly", help="Area, Week, Visits")
        f_hourly = c2.file_uploader("Hourly visits", type="csv", key="u_hourly", help="Area, Day, Hour, Visits (Day is Mon to Sun)")
        b1, b2, _ = st.columns([1, 1, 2])
        if b1.button("Use these files", **STRETCH):
            if f_areas is None:
                st.error("Add the areas file first. It is the only required one.")
            else:
                new, errors = {}, []
                specs = [("areas", f_areas, AREA_COLS, ["Area", "Latitude", "Longitude", "Visits"]),
                         ("stores", f_stores, STORE_COLS, ["Category", "Latitude", "Longitude"]),
                         ("weekly", f_weekly, ["Area", "Week", "Visits"], ["Area", "Week", "Visits"]),
                         ("hourly", f_hourly, ["Area", "Day", "Hour", "Visits"], ["Area", "Day", "Hour", "Visits"])]
                for key, f, wanted, required in specs:
                    if f is None:
                        continue
                    df, err = read_upload(f, wanted, required)
                    if err:
                        errors.append(err)
                    else:
                        new[key] = df
                if errors:
                    for e in errors:
                        st.error(e)
                elif prepare_areas(new["areas"]).empty:
                    st.error("The areas file has no usable rows. Check that Latitude, Longitude and Visits are numbers.")
                else:
                    st.session_state["upload"] = new
                    st.rerun()
        if b2.button("Back to demo data", **STRETCH):
            st.session_state.pop("upload", None)
            st.rerun()
    elif view == "Templates":
        st.caption("Download a template, replace the rows with your own, then upload it on the Upload view.")
        demo = prepare_areas(demo_areas())
        t = st.columns(4)
        t[0].download_button("Areas template", demo.to_csv(index=False), file_name="areas_template.csv", mime="text/csv", **STRETCH)
        t[1].download_button("Stores template", make_stores(demo).to_csv(index=False), file_name="stores_template.csv", mime="text/csv", **STRETCH)
        t[2].download_button("Weekly template", make_weekly(demo).to_csv(index=False), file_name="weekly_template.csv", mime="text/csv", **STRETCH)
        t[3].download_button("Hourly template", make_hourly(demo).round(1).to_csv(index=False), file_name="hourly_template.csv", mime="text/csv", **STRETCH)
    else:
        c1, c2 = st.columns(2, gap="large")
        with c1:
            st.markdown(
                "**Where the data comes from**  \n"
                "Demo visits, rent, weekly and hourly patterns are simulated. Upload CSVs to use your own. "
                "Store locations can come from OpenStreetMap or Google Places (your API key) under Data source in the sidebar. "
                "Map data © OpenStreetMap contributors (ODbL). OpenStreetMap has no foot traffic, so visits stay simulated until you upload them.")
            st.markdown(
                "**Site score**  \n"
                "Demand (visits), under-served gap (visits per store) and baseline opportunity are each scaled 0 to 1 across the areas, then combined into a score out of 100.")
        with c2:
            st.markdown(
                "**Where to open**  \n"
                "For the chosen business type each area is scored on visits, the gap in stores of that type (visits divided by stores plus one) and rent. "
                "Budget sets the weights: Low 35/35/30, Medium 45/40/15, High 50/50/0 for demand, gap and affordability. "
                "A missing Rent Index is estimated from visits and is only a rough guide.")
            st.markdown(
                "**Forecast and limits**  \n"
                "Ridge regression on a trend term, plus yearly seasonality with 40+ weeks of history. The last weeks are held out to pick the lowest-error model. "
                "Distances are straight-line and projections assume recent patterns continue, so treat results as a starting point for site visits.")



# ---------------------------------------------------------------- Help centre
SUPPORT_EMAIL = "doleykrishna170@gmail.com"

FAQS = [
    ("Why do the numbers look the same every time?", "The built-in demo data is simulated so the app always works. Upload your own areas, weekly and hourly files on the Data page to see real numbers."),
    ("How do I load real shops?", "Open Data source in the sidebar and choose OpenStreetMap (free) or Google Places (needs your own API key). Both are cached for 24 hours."),
    ("What does the site score mean?", "It combines demand (visits), visits per store, and a baseline opportunity score, each scaled across your areas, into a number out of 100."),
    ("How does Where to open pick areas?", "For your business type it scores each area on visits, the gap in stores of that type, and rent. The rent budget changes how much rent counts."),
    ("Which file formats can I upload?", "CSV only. Only the areas file is required: Area, Latitude, Longitude, Visits. Download templates on the Data page to see the exact columns."),
    ("The map or a chart is empty. Why?", "Check the sidebar filters. If every area or category is deselected, or the time window has no data, views have nothing to draw. Use Reset filters."),
    ("How accurate is the forecast?", "It tests itself on the most recent weeks and shows the error next to the chart. It assumes recent patterns continue, so it cannot see new openings or events."),
]


def page_help():
    page_header("Help centre", "Quick answers, and how to reach us.")
    view = switch(["Quick start", "FAQ", "Contact"], "help_view")
    if view == "Quick start":
        steps = [("1", "Filter", "Pick areas, categories and a time window in the sidebar."),
                 ("2", "Explore", "Check the heat map, peak hours and competitors."),
                 ("3", "Decide", "Use Where to open to rank areas and test the profit."),
                 ("4", "Use your data", "Upload CSVs on the Data page to replace the demo numbers.")]
        for col, (n, t, d) in zip(st.columns(4, gap="small"), steps):
            col.markdown(f'<div class="gp-pick"><div class="gp-pick-top">Step {n}</div><div class="gp-name">{t}</div>'
                         f'<div class="gp-why">{html.escape(d)}</div></div>', unsafe_allow_html=True)
    elif view == "FAQ":
        c1, c2 = st.columns(2, gap="medium")
        for i, (q, a) in enumerate(FAQS):
            with (c1 if i % 2 == 0 else c2), st.expander(q):
                st.write(a)
    else:
        left, right = st.columns([1, 1.2], gap="medium")
        with left, panel("Email us"):
            if SUPPORT_EMAIL:
                link = f"mailto:{SUPPORT_EMAIL}?subject={quote('GeoPulse help')}&body={quote('What I was doing:' + chr(10) + chr(10) + 'What happened:' + chr(10) + chr(10) + 'Page:')}"
                st.markdown(f"**{html.escape(SUPPORT_EMAIL)}**")
                if hasattr(st, "link_button"):
                    st.link_button("Write an email", link, **STRETCH)
                else:
                    st.markdown(f"[Write an email]({link})")
            else:
                st.info("No contact email is set yet. Add it to SUPPORT_EMAIL in app.py.")
        with right, panel("For a faster answer, include"):
            st.markdown("- The page and view you were on\n- What you expected and what happened\n"
                        "- Whether you used demo data or your own files\n- The sidebar filters you had selected")


# =====================================================================
# MOBILITY MODULES: GPS pings, store catchments, overlap, simulator
# =====================================================================
MOB_TONES = ["blue", "teal", "amber", "plum", "blue", "teal"]
ORANGE_HI = "#FB923C"
HEAT_SCALE = [[0, "rgba(30,60,255,0)"], [.18, "rgba(40,120,255,.5)"], [.38, "rgba(0,225,230,.7)"], [.58, "rgba(110,255,90,.8)"], [.78, "rgba(255,205,0,.9)"], [1, "rgba(255,55,45,.95)"]]
MAP_CYAN = "#38BDF8"
MAP_MAGENTA = "#E879F9"
_MAPKEY = "map" if hasattr(go, "Scattermap") else "mapbox"


@st.cache_data(show_spinner="Preparing simulated GPS data…", ttl=86400)
def mob_demo():
    stores = mb.make_stores()
    return stores, mb.make_pings(stores)


@st.cache_data(show_spinner="Validating GPS pings…")
def mob_prepare(raw: pd.DataFrame):
    return mb.validate_pings(raw)


@st.cache_data(show_spinner="Calculating catchments…")
def mob_analyze(pings: pd.DataFrame, stores: pd.DataFrame, radius: float, min_pings: int) -> dict:
    return mb.analyze(pings, stores, radius, min_pings)


def mob_reset() -> None:
    for k in list(st.session_state.keys()):
        if k.startswith(("mob_dates_", "mob_cats_")) or k in ("mob_hours", "mob_radius", "mob_minp"):
            st.session_state.pop(k, None)


def _mob_load_view(name: str, src: str, d0, d1, cat_opts: list) -> None:
    v = st.session_state.get("mob_views", {}).get(name)
    if not v or v.get("src") != src:
        return
    lo, hi = v["dates"]
    st.session_state[f"mob_dates_{src}_{d0}_{d1}"] = (max(lo, d0), min(hi, d1))
    st.session_state["mob_hours"] = tuple(v["hours"])
    st.session_state[f"mob_cats_{src}"] = [c for c in v["cats"] if c in cat_opts] or cat_opts
    st.session_state["mob_radius"] = int(v["radius"])
    st.session_state["mob_minp"] = int(v["min"])


def mob_context():
    """Loads the GPS data, draws the mobility filters in the sidebar and returns the analysis (or None)."""
    up = st.session_state.get("mob_upload")
    if up:
        stores_all, raw, src = up["stores"], up["pings"], "Uploaded"
    else:
        stores_all, raw = mob_demo()
        src = "Simulated"
    clean, report = mob_prepare(raw)
    if clean.empty:
        empty_state("📡", "No valid GPS pings", "Every row failed validation. Open Data quality to see why.")
        return None
    d0, d1 = clean["Date"].min().date(), clean["Date"].max().date()
    cat_opts = sorted(stores_all["Category"].unique())
    with st.sidebar.expander("Mobility filters", expanded=True):
        dr = st.date_input("Date range", value=(d0, d1), min_value=d0, max_value=d1, key=f"mob_dates_{src}_{d0}_{d1}")
        a, b = (dr[0], dr[-1]) if isinstance(dr, (tuple, list)) and len(dr) else (dr, dr)
        h0, h1 = st.slider("Hours of day", 0, 23, (0, 23), key="mob_hours")
        cats = st.multiselect("Store categories", cat_opts, default=cat_opts, key=f"mob_cats_{src}")
        radius = st.slider("Catchment radius (m)", 100, 1000, 500, step=50, key="mob_radius",
                           help="A ping is matched to a store when it is within this distance of it.")
        min_p = st.slider("Pings to link a device to a store", 1, 15, 5, key="mob_minp",
                          help="A device counts as associated with a store only after this many pings inside its catchment. Higher values ignore people just passing by.")
        st.button("Reset mobility filters", on_click=mob_reset, key="mob_reset_btn", **STRETCH)
        views = st.session_state.setdefault("mob_views", {})
        vname = st.text_input("Save this view as", key="mob_view_name", placeholder="For example: Weekend evenings")
        if st.button("Save view", key="mob_view_save", **STRETCH) and vname.strip():
            views[vname.strip()] = {"dates": (a, b), "hours": (h0, h1), "cats": list(cats or cat_opts), "radius": radius, "min": min_p, "src": src}
        mine = [n for n, v in views.items() if v.get("src") == src]
        if mine:
            vpick = st.selectbox("Saved views", mine, key="mob_view_pick")
            st.button("Load view", key="mob_view_load", on_click=_mob_load_view, args=(vpick, src, d0, d1, cat_opts), **STRETCH)
            st.caption("Saved views last for this browser session.")
    keep = (clean["Date"] >= pd.Timestamp(a)) & (clean["Date"] <= pd.Timestamp(b)) & clean["Hour"].between(h0, h1)
    pf = clean[keep]
    sf = stores_all[stores_all["Category"].isin(cats or cat_opts)].reset_index(drop=True)
    if pf.empty or sf.empty:
        empty_state("🔍", "Nothing matches these filters", "Widen the date range, hours or store categories in the sidebar.")
        return None
    try:
        res = mob_analyze(pf, sf, float(radius), int(min_p))
    except Exception:
        st.error("The catchments could not be calculated for this selection. Try different filters or check your uploaded files on the Data quality page.")
        return None
    return {"res": res, "clean": clean, "report": report, "stores_all": stores_all, "src": src,
            "radius": float(radius), "min_pings": int(min_p), "a": a, "b": b, "d0": d0, "d1": d1}


def mob_header(title: str, sub: str, M: dict) -> None:
    badges = (f'<span class="gp-badge">{html.escape(M["src"])} GPS data</span>'
              f'<span class="gp-badge">{M["a"]:%d %b} to {M["b"]:%d %b %Y}</span>'
              f'<span class="gp-badge">{M["radius"]:.0f} m catchments</span>')
    st.markdown(f'<div class="gp-head"><div><div class="gp-h1">{html.escape(title)}</div>'
                f'<div class="gp-sub2">{html.escape(sub)}</div></div><div class="gp-badges">{badges}</div></div>', unsafe_allow_html=True)


def mob_kpi(icon, label, value, sub, tone, page, hero=False) -> None:
    with st.container(key=f"mobkpi_{re.sub(r'[^a-z0-9]+', '_', label.lower())}"):
        st.markdown(f'<div class="gp-kpi compact {tone}"><div class="gp-kpi-l">{icon} {html.escape(label)}</div>'
                    f'<div class="gp-kpi-v">{html.escape(value)}</div><div class="gp-kpi-s">{html.escape(sub)}</div></div>', unsafe_allow_html=True)
        st.page_link(page, label="Open analysis", icon=":material/arrow_forward:")


# ---------------------------------------------------------------- map helpers
def _scatter(**kw):
    return (go.Scattermap if _MAPKEY == "map" else go.Scattermapbox)(**kw)


def _density(**kw):
    return (go.Densitymap if _MAPKEY == "map" else go.Densitymapbox)(**kw)


def _zoom_for(lats, lons) -> float:
    span = max(float(np.ptp(lats)), float(np.ptp(lons)) * 0.9, 0.01)
    return float(np.clip(np.log2(560 / span) - 0.5, 9, 15.5))


def circle_layers(stores: pd.DataFrame, radius: float, color: str, opacity: float = 0.13) -> list:
    if stores.empty:
        return []
    fc = {"type": "FeatureCollection", "features": [
        {"type": "Feature", "properties": {}, "geometry": {"type": "Polygon", "coordinates": [mb.circle_polygon(r.Latitude, r.Longitude, radius)]}}
        for r in stores.itertuples()]}
    return [dict(sourcetype="geojson", source=fc, type="fill", color=color, opacity=opacity, below="traces"),
            dict(sourcetype="geojson", source=fc, type="line", color=color, opacity=0.8, line=dict(width=1.3), below="traces")]


def map_figure(traces: list, layers: list, lats, lons, height: int = 520, center=None, zoom=None):
    fig = go.Figure(traces)
    ctr = center or (float(np.mean(lats)), float(np.mean(lons)))
    satellite_layers = [
        dict(sourcetype="raster", source=[
            "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}"
        ], type="raster", below="traces"),
        dict(sourcetype="raster", source=[
            "https://server.arcgisonline.com/ArcGIS/rest/services/Reference/World_Boundaries_and_Places/MapServer/tile/{z}/{y}/{x}"
        ], type="raster", below="traces"),
    ]
    fig.update_layout(**{_MAPKEY: dict(style="white-bg", center=dict(lat=ctr[0], lon=ctr[1]),
                                       zoom=zoom or _zoom_for(lats, lons), layers=satellite_layers + (layers or []))},
                      margin=dict(l=0, r=0, t=0, b=0), height=height, paper_bgcolor="rgba(0,0,0,0)", showlegend=True,
                      legend=dict(orientation="h", y=0.01, x=0.01, bgcolor="rgba(255,255,255,.92)", font=dict(size=11, color=TEXT)))
    return fig


def store_traces(S: pd.DataFrame, colors: dict, focus=None, labels: bool = True) -> list:
    """One marker trace per category. With focus, every other store is dimmed."""
    out = []
    for cat, g in S.groupby("Category"):
        op = [1.0 if (focus is None or i in focus) else 0.28 for i in g.index]
        out.append(_scatter(
            lat=g["Latitude"], lon=g["Longitude"], mode="markers+text" if labels else "markers", name=cat,
            text=g["Store"] if labels else None, textposition="top center", textfont=dict(size=10, color=TEXT),
            marker=dict(size=14, color=colors.get(cat, RIVER), opacity=op),
            customdata=np.stack([g["Store"], g["Name"], g["Unique devices"], g["Matched pings"]], axis=1),
            hovertemplate="<b>%{customdata[0]} · %{customdata[1]}</b><br>%{customdata[2]} devices · %{customdata[3]} pings<extra></extra>"))
    return out


def ping_trace(P: pd.DataFrame, cap: int = 12000, color=None, name="GPS pings", opacity=0.5):
    d = P.sample(min(len(P), cap), random_state=1) if len(P) > cap else P
    nearest = d["Nearest"].to_numpy()
    return _scatter(
        lat=d["Latitude"], lon=d["Longitude"], mode="markers", name=name,
        marker=dict(size=4, opacity=opacity, color=color if color is not None else np.where(d["Matched"], TEA, "#98A2B3")),
        customdata=np.stack([d["DeviceID"], d["Timestamp"].dt.strftime("%d %b %H:%M"), np.round(d["NearestDist"].to_numpy(), 0)], axis=1),
        hovertemplate="Device %{customdata[0]}<br>%{customdata[1]}<br>nearest store %{customdata[2]} m away<extra></extra>")


def mob_csv(df: pd.DataFrame, name: str, key: str) -> None:
    st.download_button("Download CSV", df.to_csv(index=False).encode("utf-8"), file_name=name, mime="text/csv", key=key, **STRETCH)


def fmt_hour(h) -> str:
    return "n/a" if h is None or h < 0 else f"{int(h):02d}:00"


# ---------------------------------------------------------------- Map with floating analytics overlays

def _trend_overlay_svg(daily: pd.DataFrame) -> str:
    """Compact SVG line/area chart used inside the map overlay."""
    if daily.empty:
        return '<div class="gp-ov-empty">No activity data for these filters.</div>'
    d = daily.tail(21).copy()
    vals = [float(v) for v in d["Pings"].fillna(0).tolist()]
    width, height = 330, 104
    left, right, top, bottom = 8, 322, 10, 76
    vmax = max(max(vals), 1.0)
    vmin = min(0.0, min(vals))
    span = max(vmax - vmin, 1.0)
    pts = []
    for i, val in enumerate(vals):
        x = left + (right - left) * (i / max(len(vals) - 1, 1))
        y = bottom - ((val - vmin) / span) * (bottom - top)
        pts.append((x, y))
    line = " ".join((f"{x:.1f},{y:.1f}" if i == 0 else f"L{x:.1f},{y:.1f}") for i, (x, y) in enumerate(pts))
    area = f"M{pts[0][0]:.1f},{bottom} " + " ".join(f"L{x:.1f},{y:.1f}" for x, y in pts) + f" L{pts[-1][0]:.1f},{bottom} Z"
    first = pd.to_datetime(d["Date"].iloc[0]).strftime("%b %d")
    middle = pd.to_datetime(d["Date"].iloc[len(d)//2]).strftime("%b %d")
    last = pd.to_datetime(d["Date"].iloc[-1]).strftime("%b %d")
    return f'''<svg class="gp-ov-trend" viewBox="0 0 {width} {height}" role="img" aria-label="Retail activity trend">
      <defs><linearGradient id="gpTrendFill" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stop-color="#2563EB" stop-opacity=".22"/><stop offset="100%" stop-color="#2563EB" stop-opacity=".02"/></linearGradient></defs>
      <line x1="8" y1="28" x2="322" y2="28" stroke="#E5ECF6" stroke-width="1"/>
      <line x1="8" y1="52" x2="322" y2="52" stroke="#E5ECF6" stroke-width="1"/>
      <path d="{area}" fill="url(#gpTrendFill)"/>
      <path d="M{line}" fill="none" stroke="#2563EB" stroke-width="3.2" stroke-linecap="round" stroke-linejoin="round"/>
      <circle cx="{pts[-1][0]:.1f}" cy="{pts[-1][1]:.1f}" r="4.2" fill="#2563EB" stroke="#FFFFFF" stroke-width="2"/>
      <text x="8" y="97" font-size="10" fill="#71829D">{html.escape(first)}</text>
      <text x="165" y="97" text-anchor="middle" font-size="10" fill="#71829D">{html.escape(middle)}</text>
      <text x="322" y="97" text-anchor="end" font-size="10" fill="#71829D">{html.escape(last)}</text>
    </svg>'''


def _category_overlay_html(stores: pd.DataFrame) -> str:
    """Create a compact doughnut and category legend for the map overlay."""
    if stores.empty:
        return '<div class="gp-ov-empty">No store categories for these filters.</div>'
    counts = stores.groupby("Category").size().sort_values(ascending=False)
    colors = cat_colors(sorted(counts.index))
    total = max(int(counts.sum()), 1)
    stops, cursor, rows = [], 0.0, []
    for cat, count in counts.items():
        pct = 100.0 * float(count) / total
        color = colors.get(cat, RIVER)
        stops.append(f"{color} {cursor:.2f}% {cursor+pct:.2f}%")
        cursor += pct
        rows.append(
            f'<div class="gp-ov-cat"><span class="gp-ov-dot" style="background:{color}"></span>'
            f'<span class="gp-ov-cat-name">{html.escape(str(cat))}</span>'
            f'<strong>{pct:.0f}%</strong></div>'
        )
    gradient = ",".join(stops)
    legend = "".join(rows[:6])
    if len(rows) > 6:
        legend += f'<div class="gp-ov-more">+{len(rows)-6} more categories</div>'
    return f'''<div class="gp-ov-category-wrap">
      <div class="gp-ov-donut" style="background:conic-gradient({gradient})"><span>{total:,}<small>stores</small></span></div>
      <div class="gp-ov-legend">{legend}</div>
    </div>'''


def _map_overlay_document(stores: pd.DataFrame, daily: pd.DataFrame, radius: float) -> str:
    """Build an interactive satellite map with both charts floating over it."""
    cols = [c for c in ["Store", "Name", "Category", "Latitude", "Longitude"] if c in stores.columns]
    records = []
    if not stores.empty and {"Latitude", "Longitude", "Category"}.issubset(stores.columns):
        for row in stores[cols].to_dict(orient="records"):
            try:
                lat, lon = float(row["Latitude"]), float(row["Longitude"])
                if not np.isfinite(lat) or not np.isfinite(lon):
                    continue
                records.append({
                    "lat": lat, "lon": lon,
                    "store": str(row.get("Store", "Retail store")),
                    "name": str(row.get("Name", "")),
                    "category": str(row.get("Category", "Other retail")),
                })
            except (TypeError, ValueError):
                continue
    points_json = json.dumps(records, ensure_ascii=False).replace("</", "<\\/")
    if records:
        center_lat = float(np.mean([p["lat"] for p in records]))
        center_lon = float(np.mean([p["lon"] for p in records]))
    else:
        center_lat, center_lon = 26.1445, 91.7362  # Guwahati fallback center
    trend_svg = _trend_overlay_svg(daily)
    category_html = _category_overlay_html(stores)
    category_colors = cat_colors(sorted(stores["Category"].dropna().unique())) if not stores.empty else {}
    color_json = json.dumps(category_colors)
    trend_total = int(daily["Pings"].sum()) if not daily.empty else 0
    return f'''<!doctype html>
<html><head><meta charset="utf-8">
<link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css" crossorigin=""/>
<style>
*{{box-sizing:border-box}}html,body{{margin:0;padding:0;width:100%;height:100%;font-family:Inter,Arial,sans-serif;background:#101a2b}}
#gpMap{{position:absolute;inset:0;width:100%;height:100%;background:#17243a}}
.gp-ov-panel{{position:absolute;z-index:1000;background:rgba(255,255,255,.96);border:1px solid rgba(218,228,242,.96);border-radius:15px;box-shadow:0 10px 28px rgba(7,20,43,.22);backdrop-filter:blur(12px);padding:13px 15px;color:#17305E}}
.gp-ov-trend-panel{{top:16px;left:16px;width:350px}}
.gp-ov-cat-panel{{top:16px;right:16px;width:335px}}
.gp-ov-title{{font-size:15px;font-weight:750;letter-spacing:-.02em;color:#17305E;margin:0 0 2px}}
.gp-ov-sub{{font-size:11px;color:#74839B;margin:0 0 7px}}
.gp-ov-total{{font-size:21px;font-weight:800;color:#10234A;line-height:1.1}}
.gp-ov-total small{{font-size:10px;font-weight:600;color:#71829D;margin-left:5px}}
.gp-ov-trend{{width:100%;height:105px;display:block;overflow:visible}}
.gp-ov-category-wrap{{display:flex;gap:13px;align-items:center;margin-top:8px}}
.gp-ov-donut{{width:116px;height:116px;border-radius:50%;position:relative;flex:none;display:grid;place-items:center}}
.gp-ov-donut:after{{content:"";position:absolute;inset:23px;background:#fff;border-radius:50%;box-shadow:inset 0 0 0 1px #EDF1F7}}
.gp-ov-donut span{{position:relative;z-index:1;font-size:19px;font-weight:800;color:#17305E;text-align:center}}
.gp-ov-donut small{{display:block;font-size:9px;font-weight:600;color:#71829D;letter-spacing:.03em;text-transform:uppercase}}
.gp-ov-legend{{flex:1;min-width:0;display:flex;flex-direction:column;gap:7px}}
.gp-ov-cat{{display:flex;align-items:center;gap:7px;font-size:11px;min-width:0;color:#344766}}
.gp-ov-dot{{width:9px;height:9px;border-radius:3px;flex:none}}
.gp-ov-cat-name{{flex:1;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}}
.gp-ov-cat strong{{font-size:11px;color:#17305E}}
.gp-ov-more{{font-size:10px;color:#71829D;margin-left:16px}}
.gp-ov-empty{{font-size:12px;color:#71829D;padding:16px 0}}
.leaflet-control-attribution{{font-size:9px!important}}
.leaflet-control-zoom a{{color:#17305E!important}}
@media(max-width:900px){{.gp-ov-trend-panel{{width:310px}}.gp-ov-cat-panel{{width:290px}}}}
@media(max-width:650px){{.gp-ov-trend-panel{{top:10px;left:10px;width:calc(100% - 20px);padding:10px 12px}}.gp-ov-cat-panel{{top:auto;right:10px;bottom:10px;width:calc(100% - 20px);padding:10px 12px}}.gp-ov-trend{{height:78px}}.gp-ov-category-wrap{{margin-top:5px;gap:10px}}.gp-ov-donut{{width:76px;height:76px}}.gp-ov-donut:after{{inset:16px}}.gp-ov-donut span{{font-size:15px}}.gp-ov-legend{{display:grid;grid-template-columns:1fr 1fr;gap:5px 9px}}.gp-ov-cat{{font-size:10px}}.gp-ov-sub{{margin-bottom:3px}}}}
</style></head><body>
<div id="gpMap" aria-label="Satellite map with retail activity and category charts"></div>
<div class="gp-ov-panel gp-ov-trend-panel"><div class="gp-ov-title">Retail activity trend</div>
<div class="gp-ov-sub">Daily GPS pings · current filters</div><div class="gp-ov-total">{trend_total:,}<small>total pings</small></div>{trend_svg}</div>
<div class="gp-ov-panel gp-ov-cat-panel"><div class="gp-ov-title">Retail category share</div>
<div class="gp-ov-sub">Share of mapped retail stores</div>{category_html}</div>
<script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js" crossorigin=""></script>
<script>
(function(){{
 const data={points_json}; const colors={color_json}; const center=[{center_lat:.7f},{center_lon:.7f}];
 const map=L.map('gpMap',{{zoomControl:true,scrollWheelZoom:true,preferCanvas:true}}).setView(center,13);
 L.tileLayer('https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{{z}}/{{y}}/{{x}}',{{maxZoom:19,attribution:'Tiles © Esri'}}).addTo(map);
 L.tileLayer('https://server.arcgisonline.com/ArcGIS/rest/services/Reference/World_Boundaries_and_Places/MapServer/tile/{{z}}/{{y}}/{{x}}',{{maxZoom:19,opacity:.95,attribution:'Labels © Esri'}}).addTo(map);
 function esc(v){{return String(v??'').replace(/[&<>\"']/g,c=>({{'&':'&amp;','<':'&lt;','>':'&gt;','\"':'&quot;',"'":'&#39;'}}[c]));}}
 const bounds=[];
 data.forEach(p=>{{const color=colors[p.category]||'#2563EB';const ll=[p.lat,p.lon];bounds.push(ll);
   L.circle(ll,{{radius:{float(radius):.1f},color:color,weight:1.4,opacity:.68,fillColor:color,fillOpacity:.055}}).addTo(map);
   L.circleMarker(ll,{{radius:6,weight:1.5,color:'#FFFFFF',fillColor:color,fillOpacity:.98}})
    .bindTooltip('<b>'+esc(p.store)+'</b><br>'+esc(p.category)+(p.name?' · '+esc(p.name):''),{{direction:'top',opacity:.96}}).addTo(map);
 }});
 if(bounds.length>1) map.fitBounds(bounds,{{padding:[105,105],maxZoom:14}});
 else if(bounds.length===1) map.setView(bounds[0],14);
 setTimeout(()=>map.invalidateSize(),180);
}})();
</script></body></html>'''


# ---------------------------------------------------------------- 1. Executive overview (previous layout, kept for reference)
def _page_mob_overview_classic():
    """Clean executive dashboard using only the currently selected, validated data."""
    M = mob_context()
    if M is None:
        return
    res = M["res"]
    k, S, P = res["kpi"], res["stores"], res["pings"]
    mob_header("Dashboard", "Retail location intelligence for smarter decisions.", M)

    # Four compact KPIs, all calculated from the selected dataset and filters.
    cols = st.columns(4, gap="small")
    metrics = [
        ("Total GPS pings", f'{k["total_pings"]:,}', "Valid records after cleaning"),
        ("Unique devices", f'{k["unique_devices"]:,}', "Distinct anonymised devices"),
        ("Active stores", f'{k["active_stores"]:,}', f'of {k["stores"]:,} stores in the dataset'),
        ("Data match rate", f'{k["match_rate"]:.1f}%', "Matched pings ÷ valid pings"),
    ]
    for col, (label, value, help_text) in zip(cols, metrics):
        with col:
            st.metric(label, value, help=help_text)

    daily = P.groupby("Date", as_index=False).agg(
        Pings=("DeviceID", "size"), Matched=("Matched", "sum")
    ).sort_values("Date")

    # Both charts now float directly over the interactive satellite map.
    with card("gp_dashboard_map"):
        st.markdown("**Store distribution · interactive satellite map**")
        map_html = _map_overlay_document(S, daily, M["radius"])
        components.html(map_html, height=790, scrolling=False)

    with card("gp_dashboard_topstores"):
        st.markdown("**Popular stores**")
        if S.empty:
            st.info("No stores are available for these filters.")
        else:
            top = S.sort_values("Unique devices", ascending=False).head(6)
            view = top[["Store", "Name", "Category", "Unique devices"]].copy()
            view["Unique devices"] = view["Unique devices"].map(lambda x: f"{int(x):,}")
            st.dataframe(view, hide_index=True, height=245, **STRETCH)



# ---------------------------------------------------------------- 1. Foot Traffic Popularity Score dashboard (dark)
FT_ICONS = {
    "cart": '<circle cx="9" cy="20" r="1.4"/><circle cx="18" cy="20" r="1.4"/><path d="M2 3h3l2.6 12.4a1 1 0 0 0 1 .8h8.8a1 1 0 0 0 1-.8L20 7H6"/>',
    "cup": '<path d="M5 8h11v6a4 4 0 0 1-4 4H9a4 4 0 0 1-4-4z"/><path d="M16 9h2a2.5 2.5 0 0 1 0 5h-2"/><path d="M8 3v2M12 3v2"/>',
    "shirt": '<path d="M8 3 3 6l2 4 2-1v12h10V9l2 1 2-4-5-3a4 4 0 0 1-8 0z"/>',
    "fork": '<path d="M7 3v8M5 3v5a2 2 0 0 0 4 0V3M7 11v10M17 3c-2 2-2.5 5-2.5 8H17v10"/>',
    "bag": '<path d="M6 8h12l1 13H5z"/><path d="M9 8V6a3 3 0 0 1 6 0v2"/>',
    "chip": '<rect x="6" y="6" width="12" height="12" rx="2"/><path d="M9 2v4M15 2v4M9 18v4M15 18v4M2 9h4M2 15h4M18 9h4M18 15h4"/>',
    "home": '<path d="M3 11 12 3l9 8v10H3z"/><path d="M9 21v-7h6v7"/>',
    "dumbbell": '<path d="M3 9v6M6 6v12M18 6v12M21 9v6M6 12h12"/>',
    "film": '<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M7 4v16M17 4v16M3 12h18"/>',
    "book": '<path d="M3 5h7a2 2 0 0 1 2 2v13a2 2 0 0 0-2-2H3zM21 5h-7a2 2 0 0 0-2 2v13a2 2 0 0 1 2-2h7z"/>',
    "music": '<path d="M9 18V6l11-2v12"/><circle cx="6.5" cy="18" r="2.5"/><circle cx="17.5" cy="16" r="2.5"/>',
    "pin": '<path d="M12 21s-7-6-7-11a7 7 0 0 1 14 0c0 5-7 11-7 11z"/><circle cx="12" cy="10" r="2.5"/>',
}
FT_BAND = {"g": "#7BD83F", "y": "#E7C54B", "o": "#F29A3A", "b": "#3F8EF0"}


def _ft_icon(cat: str) -> str:
    c = str(cat).lower()
    for keys, icon in ((("grocer", "super", "retail", "mart"), "cart"), (("cafe", "café", "coffee", "tea", "beverage"), "cup"),
                       (("fashion", "apparel", "cloth", "garment"), "shirt"), (("food", "restaur", "dining", "bakery"), "fork"),
                       (("electron", "mobile", "tech"), "chip"), (("home", "furnit"), "home"), (("fitness", "gym", "sport"), "dumbbell"),
                       (("cinema", "movie", "film"), "film"), (("book", "stationer"), "book"), (("entertain", "music"), "music"),
                       (("beauty", "health", "pharm"), "bag")):
        if any(k in c for k in keys):
            return icon
    return "pin"


def _ft_scores(dev: pd.Series) -> pd.Series:
    """Popularity score 20-100: a store's visitor count scaled between the quietest and busiest store."""
    d = pd.to_numeric(dev, errors="coerce").fillna(0).astype(float)
    lo, hi = float(d.min()), float(d.max())
    if hi <= lo:
        return pd.Series(60, index=d.index)
    return (20 + 80 * (d - lo) / (hi - lo)).round().astype(int)


def _ft_band(s: float) -> str:
    return "g" if s >= 80 else "y" if s >= 60 else "o" if s >= 40 else "b"


def _ft_verdict(s: float) -> tuple:
    return ("Strong", "#7BD83F") if s >= 70 else ("Moderate", "#E7C54B") if s >= 50 else ("Low", "#3F8EF0")


def _ft_gauge(score: int) -> str:
    return (f'<svg viewBox="0 0 200 175" class="gauge"><defs><linearGradient id="gg" x1="0" y1="1" x2="1" y2="0">'
            f'<stop offset="0" stop-color="#5BC236"/><stop offset=".5" stop-color="#D9C23F"/><stop offset="1" stop-color="#F08A2E"/></linearGradient></defs>'
            f'<path d="M43.4 156.6 A80 80 0 1 1 156.6 156.6" pathLength="100" fill="none" stroke="#16253A" stroke-width="13" stroke-linecap="round"/>'
            f'<path d="M43.4 156.6 A80 80 0 1 1 156.6 156.6" pathLength="100" fill="none" stroke="url(#gg)" stroke-width="13" stroke-linecap="round" '
            f'stroke-dasharray="{max(min(score, 100), 1)} 100"/>'
            f'<text x="100" y="108" text-anchor="middle" class="g-num">{score}</text><text x="100" y="132" text-anchor="middle" class="g-of">/100</text></svg>')


def _ft_ring(score: int, color: str) -> str:
    return (f'<svg viewBox="0 0 64 64" class="ring"><circle cx="32" cy="32" r="26" fill="none" stroke="#16253A" stroke-width="5"/>'
            f'<circle cx="32" cy="32" r="26" fill="none" stroke="{color}" stroke-width="5" stroke-linecap="round" pathLength="100" '
            f'stroke-dasharray="{max(min(score, 100), 1)} 100" transform="rotate(-90 32 32)"/>'
            f'<text x="32" y="39" text-anchor="middle" class="r-num">{score}</text></svg>')


def _ft_icon_svg(key: str, size: int = 18, color: str = "currentColor") -> str:
    return (f'<svg viewBox="0 0 24 24" width="{size}" height="{size}" fill="none" stroke="{color}" stroke-width="1.8" '
            f'stroke-linecap="round" stroke-linejoin="round">{FT_ICONS.get(key, FT_ICONS["pin"])}</svg>')


FT_TEMPLATE = r'''<!doctype html><html><head><meta charset="utf-8">
<link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css" crossorigin=""/>
<link rel="preconnect" href="https://fonts.googleapis.com"><link href="https://fonts.googleapis.com/css2?family=Barlow+Condensed:wght@600;700&family=Inter:wght@400;500;600;700&display=swap" rel="stylesheet">
<style>
*{box-sizing:border-box}html,body{margin:0;height:100%;background:#050B14;color:#E8EEF7;font-family:Inter,Arial,sans-serif;overflow:hidden}
.app{display:grid;grid-template-columns:76px 1fr;grid-template-rows:auto 1fr;gap:12px 14px;height:100%;padding:8px 10px 10px 8px;background:radial-gradient(circle at 20% 0,#0A1626 0,#050B14 55%)}
.logo{width:58px;height:58px;border-radius:50%;background:#0E3B3B;display:grid;place-items:center;margin:2px auto 0;box-shadow:0 0 0 1px #14524F}
.top{display:flex;align-items:center;gap:18px;min-width:0}
.title{flex:1;min-width:0}.title h1{margin:0;font:700 clamp(26px,3.2vw,46px)/1 'Barlow Condensed','Arial Narrow',Inter,sans-serif;letter-spacing:.01em;text-transform:uppercase;color:#fff;white-space:nowrap}
.title h1 b{color:#1FD1B8;font-weight:700}.title p{margin:4px 0 0;font-size:clamp(12px,1.1vw,16px);color:#B9C6D8}
.meta{display:flex;align-items:center;gap:0;background:#08111D;border:1px solid #14233A;border-radius:12px;padding:10px 16px}
.meta .m{display:flex;align-items:center;gap:10px;padding:0 16px}.meta .m+.m{border-left:1px solid #1A2B44}
.meta small{display:block;font-size:11px;color:#9FB0C6}.meta strong{display:block;font-size:15px;color:#fff;white-space:nowrap}
.btn{border:1px solid #2B4A73;background:#0A1930;color:#E8EEF7;border-radius:10px;padding:11px 18px;font:600 14px Inter,sans-serif;cursor:pointer;display:flex;gap:8px;align-items:center;white-space:nowrap}.btn:hover{background:#10264A}
.rail{display:flex;flex-direction:column;gap:6px;padding-top:2px}
.ri{display:flex;flex-direction:column;align-items:center;gap:6px;padding:14px 0;border-radius:12px;color:#B9C6D8;font-size:12px;cursor:pointer;border:0;background:transparent;font-family:inherit}
.ri:hover{background:#0B1829}.ri.on{background:#0E3B3B;color:#fff;box-shadow:inset 0 0 0 1px #14524F}.ri.on svg{stroke:#1FD1B8}
.body{display:grid;grid-template-columns:minmax(250px,300px) minmax(0,1fr) minmax(300px,360px);gap:12px;min-height:0}
.col{display:flex;flex-direction:column;gap:10px;min-height:0}
.card{background:#09131F;border:1px solid #14233A;border-radius:12px;padding:12px 14px;min-height:0}
.card h3{margin:0 0 8px;font:700 15px 'Barlow Condensed','Arial Narrow',Inter,sans-serif;letter-spacing:.04em;text-transform:uppercase;color:#fff}.card h3 span{font:500 11px Inter;letter-spacing:0;color:#9FB0C6;text-transform:none}
.big{font:700 34px/1 Inter,sans-serif;color:#2BD6B8}.row{display:flex;justify-content:space-between;align-items:flex-end}
.up{color:#7BD83F;font-weight:600;font-size:14px}.dn{color:#F08A6E;font-weight:600;font-size:14px}.sub{font-size:12px;color:#9FB0C6}
.gauge{width:100%;max-width:230px;display:block;margin:-4px auto -22px}.g-num{font:700 50px Inter;fill:#fff}.g-of{font:500 15px Inter;fill:#B9C6D8}
.verdict{text-align:center;font-weight:700;font-size:17px;margin-top:6px}.avg{text-align:center;font-size:13px;color:#B9C6D8}
.ta{display:flex;align-items:center;gap:10px;font-size:13px;margin:7px 0;color:#DCE6F3}.ta i{width:34px;border-top:2px dashed;position:relative;display:block}.ta i:before{content:"";position:absolute;left:-2px;top:-6px;width:9px;height:9px;border:2px solid;border-radius:50%;background:#09131F}
.hm{height:20px;border-radius:3px;background:linear-gradient(90deg,#2F6FD0,#2BA6C9 12%,#2FB886 24%,#5BC236 38%,#C9D13C 52%,#F2B93B 66%,#F28E3A 80%,#E5533F)}
.hm-l{display:flex;justify-content:space-between;font-size:12px;color:#B9C6D8;margin-top:4px}
.ins{display:flex;gap:10px;align-items:flex-start;margin:8px 0;font-size:13px;line-height:1.3;color:#DCE6F3}.ins svg{flex:none;margin-top:1px}
.mapwrap{position:relative;border-radius:14px;overflow:hidden;border:1px solid #14233A;min-height:0;background:#0B1422}#map{position:absolute;inset:0;background:#0B1422}
.leaflet-tile-pane{filter:brightness(.5) saturate(.75) contrast(1.1) hue-rotate(8deg)}.leaflet-container{font-family:Inter,sans-serif}
.compass{position:absolute;top:14px;left:14px;z-index:900;width:50px;height:50px;border-radius:50%;background:rgba(8,17,29,.85);border:1px solid #2B3A52;display:grid;place-items:center;font-weight:700;font-size:15px;line-height:1}
.compass small{display:block;font-size:9px;text-align:center;margin-bottom:-2px}
.ctl{position:absolute;top:70px;right:14px;z-index:900;display:flex;flex-direction:column;background:rgba(8,17,29,.88);border:1px solid #2B3A52;border-radius:10px;overflow:hidden}
.ctl button{width:42px;height:42px;border:0;background:transparent;color:#E8EEF7;font-size:22px;cursor:pointer;display:grid;place-items:center}.ctl button+button{border-top:1px solid #2B3A52}.ctl button:hover{background:#13243C}
.legend{position:absolute;left:50%;bottom:16px;transform:translateX(-50%);z-index:900;display:flex;gap:16px;align-items:center;background:rgba(8,17,29,.9);border:1px solid #2B3A52;border-radius:10px;padding:10px 18px;font-size:14px;white-space:nowrap}
.legend i{display:inline-block;width:12px;height:12px;border-radius:50%;margin-right:6px;vertical-align:-1px}
.pin{position:relative;border-radius:50%;display:flex;flex-direction:column;align-items:center;justify-content:center;color:#fff;border:3px solid var(--c);background:radial-gradient(circle at 32% 25%,var(--c2),var(--c3));box-shadow:0 4px 14px rgba(0,0,0,.55),0 0 0 3px rgba(255,255,255,.06)}
.pin:after{content:"";position:absolute;left:50%;bottom:-9px;width:11px;height:11px;background:var(--c3);border:3px solid var(--c);border-top:0;border-left:0;transform:translateX(-50%) rotate(45deg)}
.pin b{font:700 var(--fs) Inter;line-height:1;margin-top:1px}.pin svg{stroke:#fff}
.dot{border-radius:50%;box-shadow:0 0 8px var(--c);border:1px solid rgba(255,255,255,.55);background:var(--c)}
.rlabel{background:var(--c);color:#fff;font:600 15px Inter;padding:3px 14px;border-radius:7px;border:1px solid rgba(255,255,255,.35);box-shadow:0 2px 8px rgba(0,0,0,.5);white-space:nowrap;text-align:center}
table{width:100%;border-collapse:collapse}th{font:600 10px Inter;color:#9FB0C6;text-align:left;text-transform:uppercase;padding:0 0 6px}th:last-child,td:last-child{text-align:right}
td{padding:4px 0;border-top:1px solid #14233A;font-size:14px;color:#E8EEF7}td.t{display:flex;align-items:center;gap:9px}
.rk{width:26px;height:26px;border-radius:50%;display:grid;place-items:center;font-weight:700;font-size:13px;color:#0A1320;flex:none}
.sc{display:inline-block;min-width:52px;text-align:center;font-weight:700;font-size:15px;border-radius:6px;padding:4px 8px;color:#fff}
.more{display:flex;justify-content:space-between;margin-top:8px;padding-top:8px;border-top:1px solid #14233A;font-size:14px;cursor:pointer;padding-left:30%}.more:hover{color:#1FD1B8}
.cmp{display:flex;justify-content:space-around;text-align:center;margin-top:4px}.cmp>div{font-size:12px;font-weight:600}.cmp .ring{width:78px;height:78px;display:block;margin:4px auto 2px}.r-num{font:700 21px Inter;fill:#fff}
.flash{animation:fl 1.2s}@keyframes fl{0%,100%{box-shadow:none}30%{box-shadow:0 0 0 2px #1FD1B8}}
.modal{display:none;position:fixed;inset:0;background:rgba(3,8,14,.8);z-index:5000;padding:30px}.modal.on{display:block}
.mbox{max-width:860px;max-height:100%;margin:0 auto;background:#09131F;border:1px solid #1E3352;border-radius:14px;padding:16px 20px;overflow:auto}
.mbox h2{margin:0 0 10px;font:700 24px 'Barlow Condensed',Inter;text-transform:uppercase}.x{float:right;cursor:pointer;font-size:22px;color:#9FB0C6}
.fs .body{grid-template-columns:1fr}.fs .col{display:none}
@media(max-width:1180px){html,body{overflow:auto}.app{height:auto;grid-template-columns:1fr}.rail{flex-direction:row;overflow:auto}.body{grid-template-columns:1fr}.mapwrap{height:560px}.top{flex-wrap:wrap}}
</style></head><body><div class="app" id="app">
<div class="logo">__LOGO__</div>
<div class="top"><div class="title"><h1>Foot Traffic <b>Popularity Score</b></h1><p>Rank locations by real-world visitor activity</p></div>
<div class="meta"><div class="m">__PINICON__<div><small>Study Area</small><strong>__AREA__</strong></div></div>
<div class="m">__CALICON__<div><small>Date Range</small><strong>__RANGE__</strong></div></div>
<button class="btn" id="export">__DLICON__ Export Report</button></div></div>
<div class="rail">__RAIL__</div>
<div class="body" id="body">
<div class="col">
<div class="card"><h3>Visitor Activity <span>(daily avg)</span></h3><div class="row"><div><div class="big">__DAILY__</div><div class="sub" style="margin-top:6px">Total Visitors</div></div><div style="text-align:right">__DELTA__</div></div></div>
<div class="card"><h3>Popularity Score Index</h3>__GAUGE__<div class="verdict" style="color:__VCOL__">__VERDICT__</div><div class="avg">Average Score</div></div>
<div class="card"><h3>Trade Area Layers</h3><div class="ta" style="color:#DCE6F3"><i style="border-color:#2DD4D4;color:#2DD4D4"></i>__R1__m Lens (__W1__-min walk)</div><div class="ta"><i style="border-color:#F5A340;color:#F5A340"></i>__R2__m Lens (__W2__-min walk)</div></div>
<div class="card"><h3>Visitor Activity Heatmap</h3><div class="hm"></div><div class="hm-l"><span>Low</span><span>High</span></div></div>
<div class="card" style="flex:1"><h3>Key Insights</h3>__INSIGHTS__</div>
</div>
<div class="mapwrap"><div id="map"></div><div class="compass"><div><small>▲</small>N</div></div>
<div class="ctl"><button id="layers" title="Toggle heatmap">__LAYICON__</button><button id="zin">+</button><button id="zout">−</button><button id="loc" title="Fit all">__NAVICON__</button></div>
<div class="legend"><b>Popularity Score</b><span><i style="background:#7BD83F"></i>80–100</span><span><i style="background:#E7C54B"></i>60–79</span><span><i style="background:#F29A3A"></i>40–59</span><span><i style="background:#3F8EF0"></i>20–39</span></div></div>
<div class="col">
<div class="card"><h3>Top Locations <span>(by popularity score)</span></h3><table><tr><th>Rank &nbsp;&nbsp; Business Type</th><th style="text-align:center">Popularity Score</th><th>Visitor Activity</th></tr>__TOP__</table><div class="more" id="more"><span>View full rankings</span><span>›</span></div></div>
<div class="card" id="cmpcard"><h3>Compare Areas</h3><div class="sub" style="margin:-4px 0 4px">Average Popularity Score</div><div class="cmp">__CMP__</div></div>
</div></div>
<div class="modal" id="modal"><div class="mbox"><span class="x" id="mx">×</span><h2>Full rankings</h2><table><tr><th>#</th><th>Store</th><th>Category</th><th>Score</th><th>Visitors</th></tr>__FULL__</table></div></div>
</div>
<script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js" crossorigin=""></script>
<script src="https://unpkg.com/leaflet.heat@0.2.0/dist/leaflet-heat.js" crossorigin=""></script>
<script>
(function(){
const D=__DATA__;const $=id=>document.getElementById(id);
const COL={g:['#7BD83F','#9BEA5C','#2E6B16'],y:['#E7C54B','#F3DB7A','#7A6212'],o:['#F29A3A','#F8B866','#8A4A0C'],b:['#3F8EF0','#74B0FF','#173F7D']};
let map,heat,rings=[],ringsOn=true,heatOn=true;
if(window.L){
 map=L.map('map',{zoomControl:false,attributionControl:true,preferCanvas:true}).setView(D.center,15);
 L.tileLayer('https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}',{maxZoom:19,attribution:'Tiles © Esri'}).addTo(map);
 if(L.heatLayer&&D.heat.length){heat=L.heatLayer(D.heat,{radius:34,blur:30,maxZoom:16,minOpacity:.3,gradient:{0.2:'#2F6FD0',0.4:'#2FB886',0.55:'#C9D13C',0.75:'#F2B93B',1:'#E5533F'}}).addTo(map)}
 D.stores.forEach(s=>{if(s.pin)return;const c=COL[s.band][0];L.marker([s.lat,s.lon],{icon:L.divIcon({className:'',iconSize:[11,11],html:'<div class="dot" style="--c:'+c+';width:11px;height:11px"></div>'}),interactive:true}).bindTooltip('<b>'+s.store+'</b> '+s.name+'<br>Score '+s.score+' · '+s.dev+' visitors',{direction:'top'}).addTo(map)});
 D.stores.forEach(s=>{if(!s.pin)return;const c=COL[s.band];const sz=Math.round(42+s.score*.28);
  const h='<div class="pin" style="--c:'+c[0]+';--c2:'+c[1]+'55;--c3:'+c[2]+';--fs:'+(sz>58?24:19)+'px;width:'+sz+'px;height:'+sz+'px">'+(D.icons[s.icon]||'')+'<b>'+s.score+'</b></div>';
  L.marker([s.lat,s.lon],{icon:L.divIcon({className:'',iconSize:[sz,sz],iconAnchor:[sz/2,sz+8],html:h})}).bindTooltip('<b>'+s.store+'</b> '+s.name+'<br>'+s.cat+' · '+s.dev+' visitors',{direction:'top',offset:[0,-sz]}).addTo(map)});
 [[D.r1,'#2DD4D4'],[D.r2,'#F5A340']].forEach(([r,c])=>{
  const circ=L.circle(D.site,{radius:r,color:c,weight:2,dashArray:'7 6',fill:false,opacity:.95}).addTo(map);
  const lab=L.marker([D.site[0]+r/111320,D.site[1]],{icon:L.divIcon({className:'',iconSize:[70,26],iconAnchor:[35,13],html:'<div class="rlabel" style="--c:'+c.replace('#','#')+'bb">'+r+'m</div>'}),interactive:false}).addTo(map);
  rings.push(circ,lab)});
 const fit=()=>{const b=L.latLngBounds([D.site]);D.stores.forEach(s=>{if(s.pin)b.extend([s.lat,s.lon])});const dl=D.r2/111320,dn=D.r2/(111320*Math.cos(D.site[0]*Math.PI/180));b.extend([D.site[0]+dl,D.site[1]+dn]);b.extend([D.site[0]-dl,D.site[1]-dn]);map.fitBounds(b,{padding:[30,30],maxZoom:17})};
 fit();setTimeout(()=>{map.invalidateSize();fit()},250);
 $('zin').onclick=()=>map.zoomIn();$('zout').onclick=()=>map.zoomOut();$('loc').onclick=fit;
 $('layers').onclick=()=>{if(!heat)return;heatOn=!heatOn;heatOn?heat.addTo(map):map.removeLayer(heat)};
}
function setRings(on){ringsOn=on;rings.forEach(r=>on?r.addTo(map):map.removeLayer(r))}
function csv(){const rows=[['Rank','Store','Name','Category','Popularity score','Visitors']].concat(D.ranked.map((s,i)=>[i+1,s.store,s.name,s.cat,s.score,s.dev]));
 const t=rows.map(r=>r.map(v=>'"'+String(v).replace(/"/g,'""')+'"').join(',')).join('\n');const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([t],{type:'text/csv'}));a.download='foot_traffic_popularity.csv';document.body.appendChild(a);a.click();a.remove()}
$('export').onclick=csv;
function pick(k){document.querySelectorAll('.ri').forEach(b=>b.classList.toggle('on',b.dataset.k===k));$('app').classList.remove('fs');
 if(k==='map'){$('app').classList.add('fs');setTimeout(()=>map&&map.invalidateSize(),50)}
 else{setTimeout(()=>map&&map.invalidateSize(),50)}
 if(k==='rank')$('modal').classList.add('on');
 if(k==='cmp'){const c=$('cmpcard');c.classList.remove('flash');void c.offsetWidth;c.classList.add('flash')}
 if(k==='ta'){setRings(!ringsOn)}
 if(k==='rep')csv();
}
document.querySelectorAll('.ri').forEach(b=>b.onclick=()=>pick(b.dataset.k));
$('more').onclick=()=>$('modal').classList.add('on');$('mx').onclick=()=>{$('modal').classList.remove('on');pick('ov')};
$('modal').onclick=e=>{if(e.target.id==='modal'){$('modal').classList.remove('on');pick('ov')}};
})();
</script></body></html>'''


def _foot_traffic_document(M: dict) -> str:
    res = M["res"]
    S, P, k = res["stores"].copy(), res["pings"], res["kpi"]
    S = S.reset_index(drop=True)
    S["Score"] = _ft_scores(S["Unique devices"])
    S["Band"] = S["Score"].map(_ft_band)
    S["Icon"] = S["Category"].map(_ft_icon)
    index = int(round(float(S["Score"].mean())))
    area_avg = int(round(float(S["Score"].median())))

    # City average: the same score over every store and every day, ignoring the sidebar filters.
    city = index
    try:
        full = mob_analyze(M["clean"], M["stores_all"], float(M["radius"]), int(M["min_pings"]))["stores"]
        city = int(round(float(_ft_scores(full["Unique devices"]).mean())))
    except Exception:
        pass

    # Visitors per day and change between the two halves of the period.
    daily = P.groupby("Date")["DeviceID"].nunique().sort_index()
    daily_avg = float(daily.mean()) if len(daily) else 0.0
    delta = ""
    if len(daily) >= 4:
        half = len(daily) // 2
        a, b = float(daily.iloc[:half].mean()), float(daily.iloc[half:].mean())
        if a > 0:
            ch = (b / a - 1) * 100
            delta = (f'<div class="{"up" if ch >= 0 else "dn"}">{"↑" if ch >= 0 else "↓"} {abs(ch):.1f}%</div>'
                     f'<div class="sub" style="margin-top:6px">vs first half of period</div>')

    ranked = S.sort_values(["Score", "Unique devices"], ascending=False).reset_index(drop=True)
    pin_keys = set(zip(ranked.head(11)["Store"], ranked.head(11)["Latitude"], ranked.head(11)["Longitude"]))
    site = (float(ranked.loc[0, "Latitude"]), float(ranked.loc[0, "Longitude"]))

    stores_js = []
    for r in S.itertuples():
        stores_js.append({"lat": float(r.Latitude), "lon": float(r.Longitude), "store": str(r.Store), "name": str(getattr(r, "Name", "")),
                          "cat": str(r.Category), "score": int(r.Score), "dev": 0,
                          "band": r.Band, "icon": r.Icon, "pin": (r.Store, r.Latitude, r.Longitude) in pin_keys})
    devs = S["Unique devices"].astype(int).tolist()
    for s, d in zip(stores_js, devs):
        s["dev"] = d

    # Business types: store scores averaged per category, visitors summed.
    cat = (S.groupby("Category").agg(Score=("Score", "mean"), Visitors=("Unique devices", "sum"), Icon=("Icon", "first"))
           .reset_index().sort_values(["Score", "Visitors"], ascending=False).head(10).reset_index(drop=True))
    top_rows = ""
    for i, r in enumerate(cat.itertuples(), 1):
        sc = int(round(r.Score))
        col = FT_BAND[_ft_band(sc)]
        badge = "#4FB52F" if i <= 7 else "#F29A3A"
        top_rows += (f'<tr><td class="t"><span class="rk" style="background:{badge}">{i}</span>{_ft_icon_svg(r.Icon, 18, "#DCE6F3")}'
                     f'<span>{html.escape(str(r.Category))}</span></td><td style="text-align:center"><span class="sc" style="background:{col}44;'
                     f'border:1px solid {col}77">{sc}</span></td><td>{int(r.Visitors):,}</td></tr>')

    full_rows = "".join(
        f'<tr><td>{i}</td><td>{html.escape(str(s["Store"]))} {html.escape(str(s.get("Name", "")))}</td><td>{html.escape(str(s["Category"]))}</td>'
        f'<td><span class="sc" style="background:{FT_BAND[s["Band"]]}44">{int(s["Score"])}</span></td><td>{int(s["Unique devices"]):,}</td></tr>'
        for i, (_, s) in enumerate(ranked.iterrows(), 1))
    ranked_js = [{"store": str(s["Store"]), "name": str(s.get("Name", "")), "cat": str(s["Category"]), "score": int(s["Score"]), "dev": int(s["Unique devices"])}
                 for _, s in ranked.iterrows()]

    # Key insights from the selected data.
    ins = []
    best = ranked.iloc[0]
    ins.append(("trend", f'High activity cluster around {html.escape(str(best.get("Name") or best["Store"]))} ({html.escape(str(best["Category"]))}).'))
    try:
        hrs = P["Hour"].value_counts()
        ph = int(hrs.idxmax())
        part = "Evening" if 17 <= ph <= 22 else "Morning" if 5 <= ph < 12 else "Afternoon" if 12 <= ph < 17 else "Late-night"
        ins.append(("pin", f"{part} activity peaks around {fmt_hour(ph)}."))
    except Exception:
        pass
    try:
        dp = P.groupby("Date").size()
        wk = dp[pd.to_datetime(dp.index).dayofweek >= 5]
        wd = dp[pd.to_datetime(dp.index).dayofweek < 5]
        if len(wk) and len(wd) and wd.mean() > 0:
            ch = (wk.mean() / wd.mean() - 1) * 100
            ins.append(("people", f'Weekend foot traffic is {abs(ch):.0f}% {"higher" if ch >= 0 else "lower"} than weekdays.'))
    except Exception:
        pass
    ins_icon = {
        "trend": '<svg viewBox="0 0 24 24" width="26" height="26" fill="none" stroke="#7BD83F" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M3 17l6-6 4 4 8-8"/><path d="M15 7h6v6"/></svg>',
        "pin": '<svg viewBox="0 0 24 24" width="26" height="26" fill="#F5A340"><path d="M12 22s-7-6-7-12a7 7 0 0 1 14 0c0 6-7 12-7 12zm0-9a3 3 0 1 0 0-6 3 3 0 0 0 0 6z"/></svg>',
        "people": '<svg viewBox="0 0 24 24" width="26" height="26" fill="#3F8EF0"><circle cx="12" cy="8" r="3.2"/><circle cx="5.5" cy="10" r="2.4"/><circle cx="18.5" cy="10" r="2.4"/><path d="M6 20c0-3.6 2.7-6 6-6s6 2.4 6 6zM1.5 18c0-2.6 1.8-4.4 4-4.4M22.5 18c0-2.6-1.8-4.4-4-4.4"/></svg>'}
    ins_html = "".join(f'<div class="ins">{ins_icon[i]}<div>{t}</div></div>' for i, t in ins)

    vtxt, vcol = _ft_verdict(index)
    cmp_html = "".join(
        f'<div style="color:{c}">{lab}{_ft_ring(v, c)}<span style="color:{_ft_verdict(v)[1]}">{_ft_verdict(v)[0]}</span></div>'
        for lab, v, c in (("Your Site", index, "#1FB8A6"), ("Area Average", area_avg, "#E7C54B"), ("City Average", city, "#3F8EF0")))

    heat = []
    try:
        hp = P.sample(min(len(P), 5000), random_state=1) if len(P) > 5000 else P
        heat = [[float(a), float(b), 0.5] for a, b in zip(hp["Latitude"], hp["Longitude"])]
    except Exception:
        pass

    R1, R2 = 400, 800
    stroke = 'fill="none" stroke="#E8EEF7" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"'
    rail_defs = [("ov", "Overview", '<path d="M5 21V10M12 21V4M19 21v-8"/>', True),
                 ("map", "Map", '<path d="M9 4 3 6v14l6-2 6 2 6-2V4l-6 2zM9 4v14M15 6v14"/>', False),
                 ("rank", "Rankings", '<path d="m12 3 2.7 5.6 6.1.9-4.4 4.3 1 6.1L12 17l-5.4 2.9 1-6.1L3.2 9.5l6.1-.9z"/>', False),
                 ("cmp", "Compare", '<path d="M12 3v18M6 21h12M4 7h16M7 7l-3 7a3 3 0 0 0 6 0zM17 7l-3 7a3 3 0 0 0 6 0z"/>', False),
                 ("ta", "Trade Areas", '<circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="4.5"/>', False),
                 ("rep", "Reports", '<path d="M6 3h9l4 4v14H6zM14 3v5h5M9 13h7M9 17h7"/>', False)]
    rail = "".join(f'<button class="ri{" on" if on else ""}" data-k="{k}"><svg viewBox="0 0 24 24" width="30" height="30" {stroke}>{p}</svg>{n}</button>'
                   for k, n, p, on in rail_defs)
    ic = lambda p: f'<svg viewBox="0 0 24 24" width="30" height="30" fill="none" stroke="#1FD1B8" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">{p}</svg>'
    data = {"stores": stores_js, "center": [site[0], site[1]], "site": [site[0], site[1]], "heat": heat, "r1": R1, "r2": R2,
            "icons": {k_: _ft_icon_svg(k_, 17, "#fff") for k_ in FT_ICONS}, "ranked": ranked_js}
    out = FT_TEMPLATE
    for token, val in {
        "__LOGO__": '<svg viewBox="0 0 24 24" width="34" height="34" fill="none" stroke="#fff" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><circle cx="13" cy="4.5" r="2"/><path d="M9 21l2-6-3-2 1-5 4-1 2 4 3 1M11 15l3 2 1 4M9 8 6 11"/></svg>',
        "__PINICON__": ic('<path d="M12 22s-7-6-7-12a7 7 0 0 1 14 0c0 6-7 12-7 12z"/><circle cx="12" cy="10" r="2.6"/>'),
        "__CALICON__": ic('<rect x="3" y="5" width="18" height="16" rx="2"/><path d="M3 10h18M8 3v4M16 3v4"/>'),
        "__DLICON__": '<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="#E8EEF7" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 4v11M7 11l5 5 5-5M5 20h14"/></svg>',
        "__LAYICON__": '<svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="#E8EEF7" stroke-width="1.8" stroke-linejoin="round"><path d="m12 3 9 5-9 5-9-5zM3 13l9 5 9-5"/></svg>',
        "__NAVICON__": '<svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="#E8EEF7" stroke-width="1.8" stroke-linejoin="round"><path d="M21 3 3 10l7 3 3 7z"/></svg>',
        "__AREA__": "Guwahati", "__RANGE__": f'{M["a"]:%b} {M["a"].day} – {M["b"]:%b} {M["b"].day}, {M["b"].year}',
        "__DAILY__": f"{daily_avg:,.0f}", "__DELTA__": delta, "__GAUGE__": _ft_gauge(index), "__VERDICT__": vtxt, "__VCOL__": vcol,
        "__R1__": str(R1), "__R2__": str(R2), "__W1__": "5", "__W2__": "10", "__INSIGHTS__": ins_html, "__RAIL__": rail,
        "__TOP__": top_rows, "__CMP__": cmp_html, "__FULL__": full_rows,
    }.items():
        out = out.replace(token, val)
    return out.replace("__DATA__", json.dumps(data, ensure_ascii=False).replace("</", "<\\/"))


def _ft_page_css() -> None:
    st.markdown("""<style>
.stApp{background:#050B14!important}[data-testid="stHeader"]{background:transparent!important;border:0!important;backdrop-filter:none!important}
[data-testid="stHeader"] *{color:#B9C6D8!important}.block-container{padding:.4rem .6rem 0!important;max-width:100%!important}
[data-testid="stSidebar"]{background:#08111D!important;border-right:1px solid #14233A}
[data-testid="stSidebar"] *{color:#DCE6F3}
[data-testid="stSidebar"] input,[data-testid="stSidebar"] [data-baseweb="select"]>div,[data-testid="stSidebar"] [data-baseweb="input"]{background:#0E1A2B!important;border-color:#1E3352!important;color:#E8EEF7!important}
[data-testid="stSidebar"] details{background:#09131F!important;border:1px solid #14233A!important}
[data-testid="stSidebar"] button{background:#0E1A2B!important;border:1px solid #1E3352!important}
[data-testid="stSidebar"] .gp-brand-name{color:#fff!important}
iframe{border:0!important}
</style>""", unsafe_allow_html=True)


def _page_mob_overview_dark():
    """Dark Foot Traffic Popularity Score dashboard built from the selected, validated GPS data."""
    _ft_page_css()
    M = mob_context()
    if M is None:
        return
    components.html(_foot_traffic_document(M), height=930, scrolling=False)


# ---------------------------------------------------------------- 1. GeoPulse light teal dashboard
GP_TEMPLATE = r'''<!doctype html><html><head><meta charset="utf-8">
<link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css" crossorigin=""/>
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap" rel="stylesheet">
<style>
*{box-sizing:border-box}html,body{margin:0;height:100%;font-family:Inter,Arial,sans-serif;color:#0B2545;background:transparent}
.app{height:100%;display:grid;grid-template-rows:auto auto minmax(0,1fr) auto;gap:12px;padding:4px 4px 6px}
.head{display:flex;align-items:center;gap:14px;flex-wrap:wrap}
.head .ic{width:50px;height:50px;color:#17B3A6}.head h1{margin:0;font-size:32px;line-height:1.05;font-weight:700;color:#0B3B66;letter-spacing:-.02em}.head p{margin:2px 0 0;font-size:16px;color:#1B4F7C}
.sp{flex:1}.pill{display:flex;align-items:center;gap:9px;background:#fff;border:1px solid #D5E5EE;border-radius:10px;padding:10px 14px;font-weight:500;font-size:14px;box-shadow:0 2px 6px rgba(11,59,102,.06);white-space:nowrap}
.pill svg{flex:none}.exp{background:#11A79A;color:#fff;border:0;cursor:pointer;font:600 14px Inter;border-radius:10px;padding:11px 16px;display:flex;gap:8px;align-items:center}.exp:hover{background:#0E9488}
.kpis{display:grid;grid-template-columns:repeat(4,1fr);gap:12px}
.kpi{border-radius:12px;padding:16px 20px;color:#fff;display:flex;align-items:center;gap:18px;min-height:100px;box-shadow:0 6px 16px rgba(11,59,102,.18)}
.kpi.n{background:linear-gradient(135deg,#0A3C70,#0B4C7E)}.kpi.t{background:linear-gradient(135deg,#17B3A6,#0F9C9A)}
.kpi svg{width:58px;height:58px;flex:none}.kpi b{display:block;font-size:34px;line-height:1.05;font-weight:700;letter-spacing:-.02em}.kpi span{font-size:15px;opacity:.95}
.mid{display:grid;grid-template-columns:minmax(0,2.1fr) minmax(0,1fr);gap:12px;min-height:0}
.card{background:#fff;border:1px solid #DCE9F0;border-radius:12px;padding:14px 16px;box-shadow:0 3px 10px rgba(11,59,102,.06);min-height:0;display:flex;flex-direction:column}
.card h2{margin:0;font-size:19px;font-weight:700;color:#0B3B66;display:flex;align-items:center;gap:10px}.card h2 svg{color:#0F9C9A;flex:none}
.ch{display:flex;align-items:center;justify-content:space-between;margin-bottom:10px;gap:10px}
.seg{display:flex;background:#F0F5F8;border-radius:9px;padding:2px}.seg button{border:0;background:transparent;font:600 13px Inter;padding:6px 14px;border-radius:7px;color:#31556F;cursor:pointer}.seg button.on{background:#0B2F5B;color:#fff}
.mapbox{position:relative;flex:1;min-height:480px;border-radius:10px;overflow:hidden;background:#cfe0e8}#map{position:absolute;inset:0}
.mlegend{position:absolute;right:10px;bottom:10px;z-index:800;background:rgba(10,20,30,.78);color:#fff;border-radius:8px;padding:10px 14px;font-size:12.5px;line-height:1.75}.mlegend i{display:inline-block;width:12px;height:12px;border-radius:50%;margin-right:8px;vertical-align:-2px;border:2px solid rgba(255,255,255,.7)}
.mctl{position:absolute;right:12px;top:12px;z-index:800;display:flex;flex-direction:column;gap:8px}.mctl .g{display:flex;flex-direction:column;background:rgba(14,22,34,.82);border:1px solid rgba(255,255,255,.14);border-radius:10px;overflow:hidden}.mctl button{width:42px;height:42px;border:0;background:transparent;font-size:24px;cursor:pointer;color:#E8EEF7;display:grid;place-items:center}.mctl button+button{border-top:1px solid rgba(255,255,255,.12)}.mctl .l button{background:#E3E8EF;color:#1B2A3F;border-radius:10px;height:42px}
.compass{position:absolute;left:12px;top:12px;z-index:800;width:50px;height:50px;border-radius:50%;background:rgba(10,18,30,.85);border:1.5px solid rgba(255,255,255,.55);color:#fff;display:grid;place-items:center;font:700 18px/1 Inter}.compass small{position:absolute;top:3px;font-size:8px}
.dark .leaflet-tile-pane{filter:brightness(.5) saturate(.7) contrast(1.15)}.leaflet-heatmap-layer{opacity:.5}
.pin{position:relative;border-radius:50%;display:flex;flex-direction:column;align-items:center;justify-content:center;color:#fff;border:3px solid var(--c);background:radial-gradient(circle at 35% 25%,var(--c2),var(--c3));box-shadow:0 4px 12px rgba(0,0,0,.55)}
.pin:after{content:"";position:absolute;left:50%;bottom:-10px;width:12px;height:12px;background:var(--c3);border:3px solid var(--c);border-top:0;border-left:0;transform:translateX(-50%) rotate(45deg)}
.pin b{font:700 var(--fs) Inter;line-height:1;margin-top:1px;text-shadow:0 1px 2px rgba(0,0,0,.5)}
.pdot{border-radius:50%;background:var(--c);border:2px solid rgba(255,255,255,.75);box-shadow:0 0 10px var(--c)}
.rlabel{background:var(--c);color:#fff;font:600 15px Inter;padding:3px 16px;border-radius:7px;border:1px solid rgba(255,255,255,.4);box-shadow:0 2px 8px rgba(0,0,0,.5);white-space:nowrap;text-align:center}
.pin .tip{display:none}
.right{display:grid;grid-template-rows:minmax(0,1.05fr) minmax(0,1fr);gap:12px;min-height:0}
#trend{flex:1;min-height:0;position:relative}#trend svg{position:absolute;inset:0}
.donut{display:flex;align-items:center;justify-content:space-around;gap:10px;flex:1;min-height:0}.donut svg{height:100%;max-height:170px;aspect-ratio:1}
.lg{display:flex;flex-direction:column;gap:9px;font-size:14px;min-width:200px}.lg div{display:flex;align-items:center;gap:9px}.lg i{width:11px;height:11px;border-radius:50%}.lg span{flex:1}.lg b{font-weight:600;color:#0B2545}
.bot{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1.45fr) minmax(0,.85fr);gap:12px}
table{width:100%;border-collapse:collapse;font-size:13.5px}th{background:#F1F6F9;text-align:left;font-weight:600;padding:7px 8px;color:#0B3B66}td{padding:8px;border-top:1px solid #E6EEF3}th:nth-child(n+3),td:nth-child(n+3){text-align:right}
.dot{display:inline-block;width:10px;height:10px;border-radius:50%;margin-right:10px}
.two{display:grid;grid-template-columns:1fr 1fr;gap:18px;flex:1}.two h3{margin:2px 0 6px;font-size:15px;font-weight:700;color:#0B3B66}
.bars{display:flex;align-items:flex-end;gap:3px;height:100px;border-bottom:1px solid #C9D9E3;border-left:1px solid #C9D9E3;padding-left:2px;position:relative}.bars i{flex:1;background:linear-gradient(#17B3A6,#0F9C9A);border-radius:2px 2px 0 0;min-height:2px}
.bars i.b{background:linear-gradient(#3F8EF0,#2F6FD0)}
.ax{display:flex;justify-content:space-between;font-size:11.5px;color:#4A6A82;margin-top:3px;padding-left:30px}.yl{position:absolute;left:-34px;font-size:11.5px;color:#4A6A82}
.wrap{position:relative;padding-left:34px}
.key{background:linear-gradient(135deg,#E3F6F5,#D2EFEF);border-color:#C4E6E6;position:relative;overflow:hidden}.key h2{font-size:21px}
.key ul{list-style:none;margin:10px 0 0;padding:0;display:flex;flex-direction:column;gap:11px;position:relative;z-index:1}.key li{display:flex;gap:10px;font-size:13.5px;line-height:1.35;color:#12395A;max-width:78%}
.key li svg{flex:none;width:22px;height:22px}
.keydeco{position:absolute;right:10px;bottom:8px;width:90px;opacity:.55}
.tip{fill:#fff;stroke:#DCE9F0}
@media(max-width:1100px){html,body{overflow:auto}.app{height:auto}.kpis{grid-template-columns:1fr 1fr}.mid,.bot{grid-template-columns:1fr}.mapbox{height:520px;flex:none}.right{grid-template-rows:none}#trend{height:260px;flex:none}}
</style></head><body><div class="app">
<div class="head"><svg class="ic" viewBox="0 0 48 48" fill="none" stroke="currentColor" stroke-width="3.2"><rect x="4" y="4" width="17" height="17" rx="4"/><rect x="27" y="4" width="17" height="17" rx="4"/><rect x="4" y="27" width="17" height="17" rx="4"/><rect x="27" y="27" width="17" height="17" rx="4"/></svg>
<div><h1>Dashboard</h1><p>Real-Time Retail Insights &amp; Mobility Analytics</p></div><div class="sp"></div>
<div class="pill">__I_PIN__ Guwahati</div><div class="pill">__I_CAL__ __RANGE__</div><div class="pill">__I_LAYERS__ __CATLBL__</div>
<button class="exp" id="export">__I_DL__ Export Report</button></div>
<div class="kpis">__KPIS__</div>
<div class="mid">
<div class="card"><div class="ch"><h2>__I_PIN__ Retail Store Distribution</h2><div class="seg" id="mt"><button class="on" data-m="map">Map</button><button data-m="sat">Satellite</button></div></div>
<div class="mapbox"><div id="map"></div><div class="compass"><small>▲</small>N</div><div class="mctl"><div class="g l"><button id="hl" title="Toggle heatmap">__I_LAYERS2__</button></div><div class="g"><button id="zin">+</button><button id="zout">−</button><button id="loc" title="Fit view">__I_NAV__</button></div></div></div></div>
<div class="right">
<div class="card"><div class="ch"><h2>__I_TREND__ Retail Activity Trend</h2><div class="seg" id="rg"><button data-n="7">7D</button><button data-n="30" class="on">30D</button><button data-n="90">90D</button></div></div><div id="trend"></div></div>
<div class="card"><h2>__I_PIE__ Retail Category Share</h2><div class="donut">__DONUT__<div class="lg">__DLEG__</div></div></div>
</div></div>
<div class="bot">
<div class="card"><h2>__I_SCALE__ Store Comparison</h2><table style="margin-top:8px"><tr><th>Store Name</th><th>Category</th><th>Avg. Traffic</th><th>Overlap</th></tr>__TBL__</table></div>
<div class="card"><h2>__I_PEOPLE__ Mobility Insights</h2><div class="two"><div><h3>Hourly Traffic</h3><div class="wrap"><span class="yl" style="top:-4px">__HMAX__</span><span class="yl" style="top:40px">__HMID__</span><span class="yl" style="bottom:-1px">0</span><div class="bars">__HBARS__</div></div><div class="ax"><span>6AM</span><span>12PM</span><span>6PM</span><span>12AM</span></div></div>
<div><h3>Daily Pattern</h3><div class="wrap" style="padding-left:6px"><div class="bars">__DBARS__</div></div><div class="ax" style="padding-left:6px"><span>Mon</span><span>Tue</span><span>Wed</span><span>Thu</span><span>Fri</span><span>Sat</span><span>Sun</span></div></div></div></div>
<div class="card key"><h2>__I_BULB__ Key Insights</h2><ul>__INS__</ul><svg class="keydeco" viewBox="0 0 90 80" fill="#17B3A6"><rect x="4" y="52" width="16" height="26" rx="2"/><rect x="28" y="38" width="16" height="40" rx="2"/><rect x="52" y="22" width="16" height="56" rx="2"/><path d="M8 40 40 14l16 8 28-20" fill="none" stroke="#17B3A6" stroke-width="4" stroke-linecap="round"/></svg></div>
</div></div>
<script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js" crossorigin=""></script>
<script src="https://unpkg.com/leaflet.heat@0.2.0/dist/leaflet-heat.js" crossorigin=""></script>
<script>
(function(){const D=__DATA__;const $=i=>document.getElementById(i);
const MON=['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'];
const fd=s=>{const d=new Date(s+'T00:00:00');return MON[d.getMonth()]+' '+d.getDate()};
const fk=v=>v>=1000?(v/1000).toFixed(v>=10000?1:2).replace(/\.?0+$/,'')+'K':String(Math.round(v));
let range=30;
function nice(m){const p=Math.pow(10,Math.floor(Math.log10(Math.max(m,1)))),n=m/p;return (n<=1?1:n<=2?2:n<=5?5:10)*p}
function trend(){const el=$('trend');el.innerHTML='';const all=D.daily;const pts=all.slice(-Math.min(range,all.length));if(pts.length<2){el.textContent='Not enough days for a trend.';return}
 const W=el.clientWidth,H=el.clientHeight;if(!W||!H)return;const L=44,R=14,T=26,B=24;const mx=nice(Math.max(...pts.map(p=>p[1])));
 const X=i=>L+(W-L-R)*i/(pts.length-1),Y=v=>T+(H-T-B)*(1-v/mx);
 let g='';for(let k=0;k<=3;k++){const v=mx*k/3,y=Y(v);g+='<line x1="'+L+'" x2="'+(W-R)+'" y1="'+y+'" y2="'+y+'" stroke="#E6EEF3"/><text x="'+(L-8)+'" y="'+(y+4)+'" text-anchor="end" font-size="12" fill="#31556F">'+fk(v)+'</text>'}
 let d='M'+X(0)+' '+Y(pts[0][1]);for(let i=1;i<pts.length;i++){const x0=X(i-1),y0=Y(pts[i-1][1]),x1=X(i),y1=Y(pts[i][1]),mx_=(x0+x1)/2;d+=' C'+mx_+' '+y0+' '+mx_+' '+y1+' '+x1+' '+y1}
 const area=d+' L'+X(pts.length-1)+' '+(H-B)+' L'+X(0)+' '+(H-B)+' Z';
 let xl='';for(let k=0;k<5;k++){const i=Math.round((pts.length-1)*k/4);xl+='<text x="'+X(i)+'" y="'+(H-6)+'" text-anchor="'+(k==0?'start':k==4?'end':'middle')+'" font-size="12" fill="#31556F">'+fd(pts[i][0])+'</text>'}
 const lx=X(pts.length-1),ly=Y(pts[pts.length-1][1]);
 el.innerHTML='<svg width="'+W+'" height="'+H+'"><defs><linearGradient id="ta" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#17B3A6" stop-opacity=".35"/><stop offset="1" stop-color="#17B3A6" stop-opacity=".03"/></linearGradient></defs>'+g+'<path d="'+area+'" fill="url(#ta)"/><path d="'+d+'" fill="none" stroke="#0F9C9A" stroke-width="2.6" stroke-linejoin="round"/>'+xl+'<circle cx="'+lx+'" cy="'+ly+'" r="5" fill="#0F9C9A" stroke="#fff" stroke-width="2"/><rect class="tip" x="'+(lx-58)+'" y="'+Math.max(ly-34,0)+'" width="56" height="26" rx="6"/><text x="'+(lx-30)+'" y="'+(Math.max(ly-34,0)+18)+'" text-anchor="middle" font-size="14" font-weight="700" fill="#0B2545">'+fk(pts[pts.length-1][1])+'</text></svg>'}
document.querySelectorAll('#rg button').forEach(b=>b.onclick=()=>{document.querySelectorAll('#rg button').forEach(x=>x.classList.toggle('on',x===b));range=+b.dataset.n;trend()});
trend();addEventListener('resize',trend);
let map,heat,heatOn=true,base;
const COL={g:['#7BD83F','#A8F06A','#2C5E14'],y:['#E7C54B','#F6DD85','#6E5A10'],o:['#F29A3A','#FAB96A','#7C410A'],b:['#3F8EF0','#7DB4FF','#143A74']};
if(window.L){map=L.map('map',{zoomControl:false}).setView(D.site,15);
 const osm=L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png',{maxZoom:19,attribution:'© OpenStreetMap'});
 const sat=L.tileLayer('https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}',{maxZoom:19,attribution:'Tiles © Esri'});
 const mb=$('map');mb.classList.add('dark');base=sat.addTo(map);document.querySelectorAll('#mt button').forEach(b=>b.classList.toggle('on',b.dataset.m==='sat'));
 document.querySelectorAll('#mt button').forEach(b=>b.onclick=()=>{map.removeLayer(base);base=b.dataset.m==='sat'?sat:osm;base.addTo(map).bringToBack();mb.classList.toggle('dark',b.dataset.m==='sat');document.querySelectorAll('#mt button').forEach(x=>x.classList.toggle('on',x===b))});
 if(L.heatLayer&&D.heat.length)heat=L.heatLayer(D.heat,{radius:30,blur:28,maxZoom:16,minOpacity:.25,gradient:{.2:'#2F6FD0',.4:'#2FB886',.6:'#C9D13C',.8:'#F2B93B',1:'#E5533F'}}).addTo(map);
 D.stores.forEach(s=>{if(s.pin)return;const c=COL[s.band][0];L.marker([s.lat,s.lon],{icon:L.divIcon({className:'',iconSize:[12,12],html:'<div class="pdot" style="--c:'+c+';width:12px;height:12px"></div>'})}).bindTooltip('<b>'+s.store+'</b> '+s.name+'<br>Score '+s.score+' · '+s.dev+' visitors',{direction:'top'}).addTo(map)});
 D.stores.forEach(s=>{if(!s.pin)return;const c=COL[s.band],sz=Math.round(40+s.score*.3);
  const h='<div class="pin" style="--c:'+c[0]+';--c2:'+c[1]+'44;--c3:'+c[2]+';--fs:'+(sz>60?26:20)+'px;width:'+sz+'px;height:'+sz+'px">'+(D.icons[s.icon]||'')+'<b>'+s.score+'</b></div>';
  L.marker([s.lat,s.lon],{icon:L.divIcon({className:'',iconSize:[sz,sz],iconAnchor:[sz/2,sz+9],html:h}),zIndexOffset:s.score*10}).bindTooltip('<b>'+s.store+'</b> '+s.name+'<br>'+s.cat+' · '+s.dev+' visitors',{direction:'top',offset:[0,-sz]}).addTo(map)});
 [[D.r1,'#2DD4D4'],[D.r2,'#F5A340']].forEach(([r,c])=>{L.circle(D.site,{radius:r,color:c,weight:2,dashArray:'7 6',fill:false,opacity:.95}).addTo(map);
  L.marker([D.site[0]+r/111320,D.site[1]],{icon:L.divIcon({className:'',iconSize:[70,26],iconAnchor:[35,13],html:'<div class="rlabel" style="--c:'+c+'cc">'+r+'m</div>'}),interactive:false}).addTo(map)});
 const fit=()=>{const dl=D.r2/111320*1.06,dn=D.r2/(111320*Math.cos(D.site[0]*Math.PI/180))*1.06;map.fitBounds([[D.site[0]-dl,D.site[1]-dn],[D.site[0]+dl,D.site[1]+dn]],{padding:[8,8]})};
 fit();setTimeout(()=>{map.invalidateSize();fit()},300);
 $('zin').onclick=()=>map.zoomIn();$('zout').onclick=()=>map.zoomOut();$('loc').onclick=fit;$('hl').onclick=()=>{if(!heat)return;heatOn=!heatOn;heatOn?heat.addTo(map):map.removeLayer(heat)}}
$('export').onclick=()=>{const rows=[['Store','Name','Category','Visitors','Overlap %']].concat(D.table);const t=rows.map(r=>r.map(v=>'"'+String(v).replace(/"/g,'""')+'"').join(',')).join('\n');const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([t],{type:'text/csv'}));a.download='geopulse_dashboard_stores.csv';document.body.appendChild(a);a.click();a.remove()};
})();
</script></body></html>'''


def _gp_svg(paths: str, size: int = 22, stroke: str = "currentColor", sw: float = 1.9) -> str:
    return (f'<svg viewBox="0 0 24 24" width="{size}" height="{size}" fill="none" stroke="{stroke}" stroke-width="{sw}" '
            f'stroke-linecap="round" stroke-linejoin="round">{paths}</svg>')


GP_IC = {
    "pin": '<path d="M12 22s-7-6-7-12a7 7 0 0 1 14 0c0 6-7 12-7 12z"/><circle cx="12" cy="10" r="2.6"/>',
    "cal": '<rect x="3" y="5" width="18" height="16" rx="2"/><path d="M3 10h18M8 3v4M16 3v4"/>',
    "layers": '<path d="m12 3 9 5-9 5-9-5zM3 13l9 5 9-5"/>',
    "dl": '<path d="M12 4v11M7 11l5 5 5-5M5 20h14"/>',
    "trend": '<path d="M3 17l6-6 4 4 8-8"/><path d="M15 7h6v6"/>',
    "pie": '<path d="M12 3v9h9a9 9 0 1 1-9-9z"/><path d="M15 3.5A9 9 0 0 1 20.5 9H15z"/>',
    "scale": '<path d="M12 3v18M6 21h12M4 7h16M7 7l-3 7a3 3 0 0 0 6 0zM17 7l-3 7a3 3 0 0 0 6 0z"/>',
    "people": '<circle cx="12" cy="8" r="3.2"/><circle cx="5.5" cy="10" r="2.4"/><circle cx="18.5" cy="10" r="2.4"/><path d="M6 20c0-3.6 2.7-6 6-6s6 2.4 6 6z"/>',
    "bulb": '<path d="M9 18h6M10 21h4M12 3a6 6 0 0 0-3.5 10.9c.6.5 1 1.2 1 2.1h5c0-.9.4-1.6 1-2.1A6 6 0 0 0 12 3z"/>',
    "store": '<path d="M3 9l1.5-5h15L21 9M3 9v2a3 3 0 0 0 6 0 3 3 0 0 0 6 0 3 3 0 0 0 6 0V9M5 13v8h14v-8M10 21v-5h4v5"/>',
    "check": '<circle cx="12" cy="12" r="10" fill="#17B3A6" stroke="none"/><path d="m7.5 12.5 3 3 6-6.5" stroke="#fff" stroke-width="2.4"/>',
}


def _gp_document(M: dict) -> str:
    res = M["res"]
    S, P = res["stores"].reset_index(drop=True), res["pings"]
    colors = cat_colors(sorted(S["Category"].unique()))
    S["Color"] = S["Category"].map(colors)
    name = lambda r: str(r.get("Name") or r["Store"])
    _ov = lambda r: f'{float(r["Overlap rate %"]):.0f}%' if "Overlap rate %" in S else "n/a"

    # KPIs
    n_st, n_cat = len(S), S["Category"].nunique()
    dist = "n/a"
    try:
        mp = P[P["Matched"].astype(bool)] if "Matched" in P else P
        j = mp.merge(S[["Store", "Latitude", "Longitude"]].rename(columns={"Latitude": "sLat", "Longitude": "sLon"}), left_on="Nearest", right_on="Store")
        if len(j):
            la1, lo1, la2, lo2 = (np.radians(j[c].astype(float).to_numpy()) for c in ("Latitude", "Longitude", "sLat", "sLon"))
            a = np.sin((la2 - la1) / 2) ** 2 + np.cos(la1) * np.cos(la2) * np.sin((lo2 - lo1) / 2) ** 2
            dist = f"{float(np.mean(6371000 * 2 * np.arcsin(np.sqrt(a)))):,.0f} m"
    except Exception:
        pass
    ov = f'{float(S["Overlap rate %"].mean()):.0f}%' if "Overlap rate %" in S else "n/a"
    kdefs = [("n", "store", f"{n_st:,}", "Total Stores"), ("t", "pin", f"{n_cat:,}", "Retail Categories"),
             ("n", "people", dist, "Avg. Ping Distance"), ("t", "trend", ov, "Device Overlap")]
    kpis = "".join(f'<div class="kpi {c}">{_gp_svg(GP_IC[i], 58, "#fff", 1.5)}<div><b>{v}</b><span>{l}</span></div></div>' for c, i, v, l in kdefs)

    # category share (store counts)
    share = S["Category"].value_counts()
    top = share.head(5)
    items = [(str(c), int(v), colors[c]) for c, v in top.items()]
    if len(share) > 5:
        items.append(("Others", int(share.iloc[5:].sum()), "#F5B942"))
    tot = float(sum(v for _, v, _ in items)) or 1.0
    circ, off, segs = 2 * np.pi * 52, 0.0, ""
    for _, v, col in items:
        ln = circ * v / tot
        segs += f'<circle cx="70" cy="70" r="52" fill="none" stroke="{col}" stroke-width="26" stroke-dasharray="{ln:.2f} {circ - ln:.2f}" stroke-dashoffset="{-off:.2f}" transform="rotate(-90 70 70)"/>'
        off += ln
    donut = f'<svg viewBox="0 0 140 140">{segs}<circle cx="70" cy="70" r="39" fill="#fff"/><text x="70" y="78" text-anchor="middle" font-size="22" font-weight="700" fill="#0B2545" font-family="Inter,Arial">100%</text></svg>'
    dleg = "".join(f'<div><i style="background:{c}"></i><span>{html.escape(n)}</span><b>{v / tot * 100:.1f}%</b></div>' for n, v, c in items)
    mleg = "".join(f'<div><i style="background:{colors[c]}"></i>{html.escape(str(c))}</div>' for c in list(share.index)[:6])

    # store comparison
    best = S.sort_values("Unique devices", ascending=False).head(4)
    tbl = "".join(f'<tr><td><span class="dot" style="background:{r["Color"]}"></span>{html.escape(name(r))}</td><td>{html.escape(str(r["Category"]))}</td>'
                  f'<td>{int(r["Unique devices"]):,}</td><td>{_ov(r)}</td></tr>'
                  for _, r in best.iterrows())

    # hourly and daily pattern
    try:
        hrs = np.asarray(res["hour_by_store"].sum(1), dtype=float)
        assert len(hrs) == 24
    except Exception:
        hrs = P["Hour"].value_counts().reindex(range(24), fill_value=0).to_numpy(dtype=float)
    hm = float(hrs.max()) or 1.0
    # keep 6AM to 12AM-ish ordering like the reference: 6..23 then 0
    order = list(range(6, 24)) + [0]
    hbars = "".join(f'<i class="{"b" if k < 4 else ""}" style="height:{max(hrs[k] / hm * 100, 2):.0f}%" title="{k:02d}:00"></i>' for k in order)
    daily = P.groupby("Date").size().sort_index()
    dow = daily.groupby(pd.to_datetime(daily.index).dayofweek).mean().reindex(range(7), fill_value=0)
    dm = float(dow.max()) or 1.0
    dbars = "".join(f'<i style="height:{max(v / dm * 100, 2):.0f}%"></i>' for v in dow.to_numpy())

    # key insights
    ins = []
    lead = S.sort_values("Unique devices", ascending=False).iloc[0]
    ins.append(f'Highest retail activity at {html.escape(name(lead))} ({html.escape(str(lead["Category"]))}).')
    if len(share) >= 2:
        ins.append(f'{html.escape(str(share.index[0]))} &amp; {html.escape(str(share.index[1]))} account for {(share.iloc[0] + share.iloc[1]) / share.sum() * 100:.1f}% of total stores.')
    w = [(sum(hrs[(s + k) % 24] for k in range(3)), s) for s in range(24)]
    s0 = max(w)[1]
    f12 = lambda h: f"{(h % 12) or 12}{'AM' if h % 24 < 12 else 'PM'}"
    ins.append(f'Peak customer movement is between {f12(s0)} and {f12(s0 + 3)}.')
    ins_html = "".join(f'<li>{_gp_svg(GP_IC["check"], 22)}<span>{t}</span></li>' for t in ins)

    heat = []
    try:
        hp = P.sample(min(len(P), 5000), random_state=1) if len(P) > 5000 else P
        heat = [[float(a), float(b), 0.5] for a, b in zip(hp["Latitude"], hp["Longitude"])]
    except Exception:
        pass
    # Map: popularity score per store, pins for the stores nearest the busiest one, rings sized to fit them.
    S["Score"] = _ft_scores(S["Unique devices"])
    S["Band"] = S["Score"].map(_ft_band)
    S["Icon"] = S["Category"].map(_ft_icon)
    si = int(S["Score"].to_numpy().argmax())
    site = (float(S.loc[si, "Latitude"]), float(S.loc[si, "Longitude"]))
    dm = 111320.0 * np.hypot(S["Latitude"].astype(float) - site[0], (S["Longitude"].astype(float) - site[1]) * np.cos(np.radians(site[0])))
    near = set(np.argsort(dm.to_numpy())[:11].tolist())
    reach = float(dm.to_numpy()[list(near)].max())
    r2 = int(max(800, np.ceil(reach * 1.15 / 100.0) * 100))
    r1 = r2 // 2
    stores_js = [{"lat": float(r.Latitude), "lon": float(r.Longitude), "store": str(r.Store), "name": str(getattr(r, "Name", "")), "cat": str(r.Category),
                  "score": int(r.Score), "band": r.Band, "icon": r.Icon, "pin": i in near, "dev": 0} for i, r in enumerate(S.itertuples())]
    for sj, d in zip(stores_js, S["Unique devices"].astype(int)):
        sj["dev"] = int(d)
    data = {"stores": stores_js, "site": list(site), "r1": r1, "r2": r2, "icons": {k_: _ft_icon_svg(k_, 17, "#fff") for k_ in FT_ICONS}, "heat": heat,
            "daily": [[pd.Timestamp(d).strftime("%Y-%m-%d"), int(v)] for d, v in daily.items()], "table": []}
    data["table"] = [[str(r["Store"]), str(r.get("Name", "")), str(r["Category"]), int(r["Unique devices"]),
                      round(float(r["Overlap rate %"]), 1) if "Overlap rate %" in S else ""] for _, r in S.iterrows()]
    out = GP_TEMPLATE
    rep = {"__I_PIN__": _gp_svg(GP_IC["pin"], 22, "#0F9C9A"), "__I_CAL__": _gp_svg(GP_IC["cal"], 20, "#0B3B66"), "__I_LAYERS__": _gp_svg(GP_IC["layers"], 20, "#0B3B66"),
           "__I_LAYERS2__": _gp_svg(GP_IC["layers"], 22, "#1B2A3F"), "__I_NAV__": '<svg viewBox="0 0 24 24" width="20" height="20" fill="#E8EEF7"><path d="M21 3 3 10l7 3 3 7z"/></svg>', "__I_DL__": _gp_svg(GP_IC["dl"], 18, "#fff", 2.2), "__I_TREND__": _gp_svg(GP_IC["trend"], 24),
           "__I_PIE__": _gp_svg(GP_IC["pie"], 24), "__I_SCALE__": _gp_svg(GP_IC["scale"], 24), "__I_PEOPLE__": _gp_svg(GP_IC["people"], 24), "__I_BULB__": _gp_svg(GP_IC["bulb"], 24),
           "__RANGE__": f'{M["a"]:%b} {M["a"].day} – {M["b"]:%b} {M["b"].day}, {M["b"].year}', "__CATLBL__": f"{n_cat} Categories",
           "__KPIS__": kpis, "__MLEG__": mleg, "__DONUT__": donut, "__DLEG__": dleg, "__TBL__": tbl, "__HBARS__": hbars, "__DBARS__": dbars,
           "__HMAX__": f"{hm / 1000:.0f}K" if hm >= 1000 else f"{hm:.0f}", "__HMID__": f"{hm / 2000:.0f}K" if hm >= 2000 else f"{hm / 2:.0f}", "__INS__": ins_html}
    for k_, v_ in rep.items():
        out = out.replace(k_, v_)
    return out.replace("__DATA__", json.dumps(data, ensure_ascii=False).replace("</", "<\\/"))


def _teal_theme() -> None:
    """GeoPulse teal theme for every page: sidebar, page background, cards, sliders, buttons and tabs."""
    st.markdown("""<style>
:root{--gp-teal:#17B3A6;--gp-teal-d:#0F9C9A;--gp-navy:#0B3B66}
.stApp{background:linear-gradient(180deg,#E8F4F8,#F2F8FB 60%)!important;color:#0B2545}
[data-testid="stHeader"]{background:transparent!important;border:0!important;backdrop-filter:none!important}
[data-testid="stHeader"] *{color:#0B3B66!important}
[data-testid="stSidebar"]{background:linear-gradient(180deg,#063B5E 0%,#08607A 55%,#0B7F8F 100%)!important;border:0!important}
.stApp [data-testid="stSidebar"] *,.stApp [data-testid="stSidebar"] p,.stApp [data-testid="stSidebar"] span,.stApp [data-testid="stSidebar"] a,.stApp [data-testid="stSidebar"] label,.stApp [data-testid="stSidebar"] h3,.stApp [data-testid="stSidebar"] .gp-brand-name,.stApp [data-testid="stSidebar"] .gp-brand-sub,.stApp [data-testid="stSidebar"] .gp-side-label,.stApp [data-testid="stSidebar"] [data-testid="stCaptionContainer"] *{color:#FFFFFF!important;-webkit-text-fill-color:#FFFFFF!important}
.stApp [data-testid="stSidebar"] .gp-side-label,.stApp [data-testid="stSidebar"] h3{color:#BFE9E4!important;-webkit-text-fill-color:#BFE9E4!important;opacity:1!important;font-weight:700!important}
.stApp [data-testid="stSidebar"] .gp-brand-sub{color:#CFEFEC!important;-webkit-text-fill-color:#CFEFEC!important;opacity:1!important}
.stApp [data-testid="stSidebar"] .gp-mark{background:rgba(255,255,255,.16)!important}
[data-testid="stSidebar"] a[data-testid="stPageLink-NavLink"]{border-radius:9px;background:transparent!important}
[data-testid="stSidebar"] a[data-testid="stPageLink-NavLink"]:hover{background:rgba(255,255,255,.12)!important}
[data-testid="stSidebar"] a[aria-current="page"]{background:#17B3A6!important;font-weight:600}
[data-testid="stSidebar"] details,[data-testid="stSidebar"] [data-testid="stExpander"]{background:rgba(255,255,255,.08)!important;border:1px solid rgba(255,255,255,.18)!important}
[data-testid="stSidebar"] [data-baseweb="select"]>div,[data-testid="stSidebar"] [data-baseweb="input"]>div,[data-testid="stSidebar"] input{background:rgba(255,255,255,.95)!important}
.stApp [data-testid="stSidebar"] [data-baseweb="select"] *,.stApp [data-testid="stSidebar"] [data-baseweb="input"] *,.stApp [data-testid="stSidebar"] input,.stApp [data-testid="stSidebar"] [data-baseweb="select"] input{color:#0B2545!important;-webkit-text-fill-color:#0B2545!important}
[data-testid="stSidebar"] .stButton button{background:rgba(255,255,255,.14)!important;border:1px solid rgba(255,255,255,.35)!important}
[data-testid="stSidebar"] .stButton button *{color:#fff!important}
.stApp h1,.stApp h2,.stApp h3,.gp-h1,.gp-panel-title{color:#0B3B66!important}
.stApp [data-testid="stCaptionContainer"],.stApp [data-testid="stCaptionContainer"] p,.gp-sub,.gp-sub2{color:#4A6A82!important}
[data-testid="stMetric"]{background:#fff!important;border:1px solid #DCE9F0!important;border-left:4px solid #17B3A6!important;border-radius:12px!important;box-shadow:0 3px 10px rgba(11,59,102,.06)!important}
[data-testid="stMetric"]:hover{border-color:#17B3A6!important}
[data-testid="stMetricLabel"] p{color:#4A6A82!important}[data-testid="stMetricValue"]{color:#0B3B66!important}
.gp-badge{background:#fff!important;border:1px solid #CFE3EA!important;color:#0B3B66!important}
.gp-kpi,.gp-card,.gp-panel,[data-testid="stExpander"]{border-color:#DCE9F0!important}
[data-testid="stSlider"] [role="slider"]{background:#17B3A6!important;border-color:#17B3A6!important;box-shadow:none!important}
[data-testid="stSlider"] [data-baseweb="slider"]>div>div:first-child{background:linear-gradient(90deg,#DCE9F0,#DCE9F0)!important}
[data-testid="stSlider"] [data-baseweb="slider"] [style*="linear-gradient"],[data-testid="stSlider"] [data-baseweb="slider"] div[style*="rgb(255, 75, 75)"],[data-testid="stSlider"] [data-baseweb="slider"] div[style*="255, 75, 75"]{background:#17B3A6!important}
[data-testid="stSlider"] [data-testid="stTickBarMin"],[data-testid="stSlider"] [data-testid="stTickBarMax"],[data-testid="stSliderThumbValue"]{color:#0F9C9A!important}
button[kind="primary"],[data-testid="stBaseButton-primary"]{background:#17B3A6!important;border-color:#17B3A6!important;color:#fff!important}
button[kind="primary"]:hover,[data-testid="stBaseButton-primary"]:hover{background:#0F9C9A!important}
[data-testid="stDownloadButton"] button,.stButton button{border-color:#17B3A6}
[data-baseweb="tab-highlight"]{background:#17B3A6!important}[data-baseweb="tab"][aria-selected="true"]{color:#0F9C9A!important}
[data-baseweb="tag"]{background:#DDF3F1!important}[data-baseweb="tag"] *{color:#0B3B66!important}
a{color:#0F9C9A}
/* dropdowns, text boxes and date pickers: white box, dark readable text */
.stApp [data-testid="stMain"] [data-baseweb="select"]>div,.stApp [data-testid="stMain"] [data-baseweb="input"]>div,.stApp [data-testid="stMain"] [data-baseweb="base-input"],.stApp [data-testid="stMain"] textarea{background:#FFFFFF!important;border:1px solid #9DC3CF!important;border-radius:10px!important;opacity:1!important}
.stApp [data-testid="stMain"] [data-baseweb="select"] *,.stApp [data-testid="stMain"] [data-baseweb="input"] *,.stApp [data-testid="stMain"] input,.stApp [data-testid="stMain"] textarea{color:#0B2545!important;-webkit-text-fill-color:#0B2545!important;opacity:1!important}
.stApp [data-testid="stMain"] [data-baseweb="select"] svg{fill:#0F7C86!important}
.stApp [data-testid="stMain"] [data-baseweb="select"]:focus-within>div{border-color:#17B3A6!important;box-shadow:0 0 0 2px rgba(23,179,166,.25)!important}
.stApp [data-testid="stMain"] [data-testid="stWidgetLabel"] p,.stApp [data-testid="stMain"] label p{color:#0B3B66!important;font-weight:600!important}
[data-baseweb="popover"] [data-baseweb="menu"],[data-baseweb="popover"] ul[role="listbox"]{background:#FFFFFF!important}
[data-baseweb="popover"] li,[data-baseweb="popover"] li *{color:#0B2545!important;-webkit-text-fill-color:#0B2545!important}
[data-baseweb="popover"] li:hover,[data-baseweb="popover"] li[aria-selected="true"]{background:#DDF3F1!important}
iframe{border:0!important}
</style>""", unsafe_allow_html=True)


def _gp_page_css() -> None:
    st.markdown("""<style>.block-container{padding:.5rem .8rem 0!important;max-width:100%!important}</style>""", unsafe_allow_html=True)


def page_mob_overview():
    """GeoPulse light teal dashboard built from the selected, validated GPS data."""
    _gp_page_css()
    M = mob_context()
    if M is None:
        return
    components.html(_gp_document(M), height=1180, scrolling=False)
    st.sidebar.markdown(f'<div style="color:#fff;font-size:13px;margin-top:18px">📍 Guwahati, Assam<br>🕒 Last updated: {pd.Timestamp.now():%b} {pd.Timestamp.now().day}, {pd.Timestamp.now():%Y · %I:%M %p}</div>', unsafe_allow_html=True)


# ---------------------------------------------------------------- 2. Mobility explorer
def arc_points(lat0, lon0, lat1, lon1, n: int = 22, bend: float = 0.2):
    """Curved path (quadratic Bezier) from an origin to a store."""
    t = np.linspace(0, 1, n)
    cl = (lat0 + lat1) / 2 + bend * (lon1 - lon0)
    co = (lon0 + lon1) / 2 - bend * (lat1 - lat0)
    return (1 - t) ** 2 * lat0 + 2 * (1 - t) * t * cl + t ** 2 * lat1, (1 - t) ** 2 * lon0 + 2 * (1 - t) * t * co + t ** 2 * lon1


def flow_traces(F: pd.DataFrame, S: pd.DataFrame, color: str, name: str, width: tuple = (1.2, 5.0), bend: float = 0.2) -> list:
    """Flow arcs, grouped into three line widths because one trace has one width."""
    if F.empty:
        return []
    lo, hi = float(F["devices"].min()), float(F["devices"].max())
    cut = np.quantile(F["devices"], [1 / 3, 2 / 3]) if len(F) >= 3 else [hi, hi]
    out = []
    for b in range(3):
        sel = F[(F["devices"] <= cut[0])] if b == 0 else (F[(F["devices"] > cut[0]) & (F["devices"] <= cut[1])] if b == 1 else F[F["devices"] > cut[1]])
        if sel.empty:
            continue
        la, lo_ = [], []
        for r in sel.itertuples():
            st_row = S.loc[int(r.store_idx)]
            a, o = arc_points(r.lat, r.lon, st_row["Latitude"], st_row["Longitude"], bend=bend)
            la += list(a) + [None]
            lo_ += list(o) + [None]
        w = width[0] + (width[1] - width[0]) * (b + 1) / 3
        out.append(_scatter(lat=la, lon=lo_, mode="lines", line=dict(width=w, color=color), opacity=0.75, name=name,
                            legendgroup=name, showlegend=(len(out) == 0), hoverinfo="skip"))
    return out


def page_mob_explorer():
    M = mob_context()
    if M is None:
        return
    res = M["res"]
    S, P, R, k = res["stores"], res["pings"], M["radius"], res["kpi"]
    with st.sidebar.expander("Mobility layers", expanded=True):
        L_heat = st.toggle("Heatmaps", True, key="mob_l_heat")
        L_flow = st.toggle("Flow lines", False, key="mob_l_flow", help="Where linked devices come from (home proxy) to the selected store.")
        L_comp = st.toggle("Competitor data", False, key="mob_l_comp", help="Other stores of the same category as the selected store.")
        L_area = st.toggle("Trade areas", True, key="mob_l_area")
        L_store = st.toggle("Stores", True, key="mob_l_store")
        L_ping = st.toggle("GPS pings", False, key="mob_l_ping")
        L_clus = st.toggle("Clusters", False, key="mob_l_clus")
        L_move = st.toggle("Movement path", False, key="mob_l_move")
        dev = "All devices"
        if L_move:
            dev = st.selectbox("Device", sorted(P["DeviceID"].unique().tolist()), key="mob_sel_dev")
    mob_header("Retail map", "Hyper-local retail mobility: heat, trade areas and flows around each store.", M)

    top_idx = int(S["Unique devices"].idxmax())
    labels = [f"{r.Store} · {r.Name}" for r in S.itertuples()]
    c0, c1, c2, c3 = st.columns([2.2, 1, 1, 1], gap="small")
    pick = c0.selectbox("Store", labels, index=top_idx, key="mob_sel_store")
    hi = int(S.index[S["Store"] == pick.split(" · ")[0]][0]) if pick else top_idx
    for c, (lab, val, sub) in zip((c1, c2, c3), [("Unique devices", f'{k["unique_devices"]:,}', "simulated" if M["src"] == "Simulated" else "devices"),
                                                   ("Matched pings", f'{k["matched_pings"]:,}', f'in {R:.0f} m catchments'),
                                                   ("Data match rate", f'{k["match_rate"]:.1f}%', "matched ÷ valid")]):
        c.markdown(f'<div class="gp-kpi compact blue"><div class="gp-kpi-l">{lab}</div><div class="gp-kpi-v">{val}</div><div class="gp-kpi-s">{sub}</div></div>', unsafe_allow_html=True)

    d = mb.haversine_m(S["Latitude"].to_numpy(float), S["Longitude"].to_numpy(float), S.loc[hi, "Latitude"], S.loc[hi, "Longitude"])
    near_idx = {int(i) for i in np.where((d < 2 * R) & (np.arange(len(S)) != hi))[0]}
    same_cat = {int(i) for i in S.index[(S["Category"] == S.loc[hi, "Category"]) & (S.index != hi)]}
    mcol, rcol = st.columns([3.1, 1.15], gap="medium")
    with mcol:
        h0, h1 = st.slider("Time window (hour of day)", 0, 23, (0, 23), key="mob_tl", help="Filters the heat map, pings and clusters by the hour of the day.")
        PV = P[P["Hour"].between(h0, h1)]
        if dev != "All devices":
            PV = PV[PV["DeviceID"] == dev]
        traces, layers = [], []
        if L_heat and not PV.empty:
            h = PV.sample(min(len(PV), 30000), random_state=2)
            traces.append(_density(lat=h["Latitude"], lon=h["Longitude"], z=np.ones(len(h)), radius=15, name="Foot-traffic density", showscale=False, colorscale=HEAT_SCALE))
        if L_clus and not PV.empty:
            g = (PV.assign(cy=np.floor(PV["Latitude"] / 0.004), cx=np.floor(PV["Longitude"] / 0.004))
                 .groupby(["cy", "cx"]).agg(n=("DeviceID", "size"), lat=("Latitude", "mean"), lon=("Longitude", "mean")).reset_index())
            traces.append(_scatter(lat=g["lat"], lon=g["lon"], mode="markers+text", name="Clusters", text=g["n"].astype(str),
                                   marker=dict(size=10 + 34 * np.sqrt(g["n"] / g["n"].max()), color=RIVER, opacity=.5), textfont=dict(size=10, color=TEXT),
                                   hovertemplate="%{text} pings<extra></extra>"))
        if L_ping and not PV.empty:
            samp = PV.sample(min(len(PV), 12000), random_state=1)
            ins = mb.haversine_m(samp["Latitude"].to_numpy(float), samp["Longitude"].to_numpy(float), S.loc[hi, "Latitude"], S.loc[hi, "Longitude"]) <= R
            traces.append(ping_trace(samp, 12000, color=np.where(ins, ORANGE_HI, "#3A4560"), name="GPS pings (selected catchment in orange)"))
        if L_move and dev != "All devices":
            path = PV.sort_values("Timestamp")
            traces.append(_scatter(lat=path["Latitude"], lon=path["Longitude"], mode="lines+markers", name=f"Path of {dev}", line=dict(width=2, color=MAP_MAGENTA),
                                   marker=dict(size=6, color=MAP_MAGENTA), customdata=path["Timestamp"].dt.strftime("%d %b %H:%M"), hovertemplate="%{customdata}<extra></extra>"))
        if L_flow:
            traces += flow_traces(mb.flows(res, hi, top=30), S, MAP_CYAN, "Flows to selected store", (1.4, 5.5), 0.22)
            others = mb.flows(res, None, top=60)
            traces += flow_traces(others[others["store_idx"] != hi].head(18), S, MAP_MAGENTA, "Other flows", (1.0, 3.0), -0.2)
        if L_store:
            traces += store_traces(S, cat_colors(list(S["Category"].unique())), {hi} | near_idx)
        if L_comp and same_cat:
            C = S.loc[sorted(same_cat)]
            traces.append(_scatter(lat=C["Latitude"], lon=C["Longitude"], mode="markers+text", name="Competitors (same category)", text=C["Store"], textposition="bottom center",
                                   textfont=dict(size=10, color=MAP_MAGENTA), marker=dict(size=16, color=MAP_MAGENTA, opacity=.9),
                                   hovertemplate="%{text}: same category as the selected store<extra></extra>"))
        if L_area:
            rest = S.loc[[i for i in S.index if i != hi]]
            layers += circle_layers(rest, R, MAP_CYAN, 0.05) + circle_layers(S.loc[[hi]], R, MAP_CYAN, 0.2)
        if not traces:
            traces = [_scatter(lat=[S["Latitude"].mean()], lon=[S["Longitude"].mean()], mode="markers", marker=dict(size=1, opacity=0), showlegend=False, hoverinfo="skip")]
        show(map_figure(traces, layers, S["Latitude"], S["Longitude"], height=520, center=(float(S.loc[hi, "Latitude"]), float(S.loc[hi, "Longitude"])) if L_flow else None,
                        zoom=12.2 if L_flow else None))
        st.caption("Trade area = catchment circle around each store. Flow lines run from where linked devices spend their time away from stores (home proxy) to the selected store.")
    with rcol, card("mob_explorer_side"):
        r = S.loc[hi]
        st.markdown(f'<div class="gp-side-title">{html.escape(r["Name"])}</div><div class="gp-side-sub">{html.escape(r["Store"])} · {html.escape(r["Category"])} · {int(r["Unique devices"]):,} devices</div>', unsafe_allow_html=True)
        st.markdown('<div class="gp-side-h">Hourly trend</div>', unsafe_allow_html=True)
        hrly = mb.store_hourly(res, hi)
        fig = px.area(hrly, x="Hour", y="Pings")
        fig.update_traces(line=dict(color=MAP_CYAN, width=2), fillcolor="rgba(56,189,248,.16)")
        fig.update_layout(xaxis=dict(dtick=6, title=None), yaxis=dict(title=None, showticklabels=False))
        show(style(fig, 140).update_layout(margin=dict(l=0, r=0, t=2, b=0)))
        st.markdown('<div class="gp-side-h">Visitor origin</div>', unsafe_allow_html=True)
        # Older copies of mobility.py may not expose origin_mix(). Keep the
        # explorer usable when that optional helper is missing or incompatible.
        origin_mix_fn = getattr(mb, "origin_mix", None)
        try:
            mix = origin_mix_fn(res, hi) if callable(origin_mix_fn) else None
        except (AttributeError, KeyError, TypeError, ValueError):
            mix = None

        if mix is None:
            st.caption("Visitor-origin breakdown is unavailable in the current mobility.py version.")
        elif getattr(mix, "empty", False):
            st.caption("No linked devices for this store.")
        else:
            try:
                mix = pd.Series(mix).dropna()
                mix = mix[mix > 0]
                if mix.empty:
                    st.caption("No linked devices for this store.")
                else:
                    fig = px.pie(names=mix.index.astype(str), values=mix.values, hole=.62, color_discrete_sequence=[RIVER, MAP_CYAN, PLUM, GOLD, GAMOSA])
                    fig.update_traces(textinfo="percent", marker=dict(line=dict(color=PAPER, width=2)))
                    fig.update_layout(legend=dict(font=dict(size=10), orientation="v", x=1, y=.5), margin=dict(l=0, r=0, t=0, b=0), height=140,
                                      annotations=[dict(text=f"<b>{int(mix.sum()):,}</b>", x=.3, y=.5, showarrow=False, font=dict(size=15, color=TEXT))])
                    st.plotly_chart(fig, theme=None, **STRETCH)
            except (AttributeError, TypeError, ValueError):
                st.caption("Visitor-origin breakdown is unavailable for this dataset.")
        st.markdown('<div class="gp-side-h">Top competitors</div>', unsafe_allow_html=True)
        pr = res["pairs"]
        mine = pr[(pr["Store A"] == r["Store"]) | (pr["Store B"] == r["Store"])].copy()
        if mine.empty or mine["Shared devices"].max() == 0:
            st.caption("No other store shares devices with this one.")
        else:
            mine["Other"] = np.where(mine["Store A"] == r["Store"], mine["Store B"], mine["Store A"])
            mine = mine.sort_values("Shared devices", ascending=False).head(5).sort_values("Shared devices")
            fig = px.bar(mine, x="Shared devices", y="Other", orientation="h")
            fig.update_traces(marker_color=[RIVER if v == mine["Shared devices"].max() else "#3B4F9C" for v in mine["Shared devices"]])
            fig.update_layout(xaxis=dict(showgrid=False, showticklabels=False, title=None), yaxis_title=None, bargap=.3)
            show(style(fig, 150).update_layout(margin=dict(l=0, r=0, t=2, b=0)))
            st.caption("Other stores ranked by devices shared with this one.")


# ---------------------------------------------------------------- 3. Store intelligence
def page_mob_stores():
    M = mob_context()
    if M is None:
        return
    res = M["res"]
    S = res["stores"].copy()
    mob_header("Store Intelligence", "Understand store performance, mobility and nearby competition.", M)
    view = switch(["Store profile", "Compare stores", "All stores"], "mob_stores_view")
    labels = {f"{r.Store} · {r.Name}": i for i, r in zip(S.index, S.itertuples())}
    if view == "Store profile":
        st.markdown('<div class="gp-panel-title">Store profile</div>', unsafe_allow_html=True)
        query = st.text_input("Smart store search", placeholder="Search by store ID, name or category…", key="gp_store_search")
        options = [x for x in labels if query.strip().lower() in x.lower()] if query.strip() else list(labels)
        if not options:
            st.info("No stores match that search. Try a store ID, name or category.")
            return
        pick = st.selectbox("Choose a store", options, key="mob_prof_store")
        i = labels[pick]
        r = S.loc[i]
        st.markdown(f'''<div style="background:#FFFFFF;border:1px solid #E0E9F3;border-radius:18px;padding:20px 24px;margin:.35rem 0 1rem;">
          <div style="font-size:.82rem;letter-spacing:.08em;text-transform:uppercase;color:#119C96;font-weight:700">RETAIL INTELLIGENCE / STORE PROFILE</div>
          <div style="font-size:1.65rem;font-weight:750;color:#173B63;margin:.25rem 0">{html.escape(str(r['Store']))} · {html.escape(str(r['Name']))}</div>
          <div style="color:#617995">{html.escape(str(r['Category']))} · {html.escape(str(r['Address']))}</div>
          <div style="color:#617995;font-size:.85rem;margin-top:.35rem">{float(r['Latitude']):.5f}, {float(r['Longitude']):.5f} · {M['radius']:.0f} m catchment</div>
        </div>''', unsafe_allow_html=True)
        k = st.columns(4, gap="medium")
        metrics = [("Unique devices", f"{int(r['Unique devices']):,}"), ("Matched pings", f"{int(r['Matched pings']):,}"),
                   ("Average distance", f"{float(r['Avg distance (m)']):.0f} m"), ("Device overlap", f"{float(r['Overlap rate %']):.0f}%")]
        for c, (lab, val) in zip(k, metrics):
            c.metric(lab, val)
        traffic, daily = st.tabs(["Hourly traffic", "Daily trend"])
        with traffic:
            hourly = mb.store_hourly(res, i)
            fig = px.bar(hourly, x="Hour", y="Pings", color_discrete_sequence=["#119C96"])
            fig.update_layout(xaxis=dict(dtick=2, title=None), yaxis_title="Matched pings", height=320, margin=dict(l=8,r=8,t=20,b=8),
                              paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)")
            show(fig)
        with daily:
            d = mb.store_daily(res, i)
            if d.empty:
                st.caption("No daily traffic is available for this store under the current filters.")
            else:
                fig = px.area(d, x="Date", y="Pings")
                fig.update_traces(line=dict(color="#119C96", width=3), fillcolor="rgba(17,156,150,.15)")
                fig.update_layout(xaxis_title=None, yaxis_title="Matched pings", height=320, margin=dict(l=8,r=8,t=20,b=8),
                                  paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)")
                show(fig)
        st.markdown('<div style="background:#E4F4F1;border-radius:14px;padding:16px 18px;margin:.5rem 0 1rem"><b style="color:#17675F">GeoPulse Insight</b><br><span style="color:#286B64">Review the store overlap and nearby locations to understand its competitive position. Insights are calculated from the currently selected GPS data and filters.</span></div>', unsafe_allow_html=True)
        d = mb.haversine_m(S["Latitude"].to_numpy(float), S["Longitude"].to_numpy(float), r["Latitude"], r["Longitude"])
        nb = S.assign(**{"Distance (m)": d.round(0)}).drop(index=i).sort_values("Distance (m)").head(6)
        if not nb.empty:
            st.markdown("**Nearby stores**")
            st.dataframe(nb[["Store", "Name", "Category", "Distance (m)"]], hide_index=True, **STRETCH)
        try:
            from reportlab.lib import colors
            from reportlab.lib.pagesizes import A4
            from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
            from reportlab.lib.styles import getSampleStyleSheet
            import io
            buf = io.BytesIO(); doc = SimpleDocTemplate(buf, pagesize=A4); styles = getSampleStyleSheet()
            story = [Paragraph("GeoPulse — Store Profile", styles["Title"]), Spacer(1, 14),
                     Paragraph(f"{html.escape(str(r['Store']))} · {html.escape(str(r['Name']))}", styles["Heading2"]),
                     Paragraph(f"{html.escape(str(r['Category']))} | {html.escape(str(r['Address']))}", styles["BodyText"]), Spacer(1, 12)]
            data = [["Metric", "Value"], *[[a,b] for a,b in metrics], ["Catchment overlap", f"{float(r['Catchment area overlap %']):.1f}%"], ["Analysis period", f"{M['a']:%d %b %Y} – {M['b']:%d %b %Y}"]]
            t = Table(data, colWidths=[220, 220]); t.setStyle(TableStyle([("BACKGROUND",(0,0),(-1,0),colors.HexColor("#173B63")),("TEXTCOLOR",(0,0),(-1,0),colors.white),("GRID",(0,0),(-1,-1),.4,colors.HexColor("#DCE6F0")),("PADDING",(0,0),(-1,-1),8)]))
            story.append(t); doc.build(story); pdf_bytes = buf.getvalue()
            st.download_button("Download store profile PDF", pdf_bytes, file_name=f"{r['Store']}_profile.pdf", mime="application/pdf", key="gp_store_pdf")
        except ImportError:
            st.caption("Install reportlab to enable the one-click store PDF report.")
    elif view == "Compare stores":
        sel = st.multiselect("Compare 2–4 stores", list(labels), default=list(labels)[:2], max_selections=4, key="mob_cmp_sel")
        if len(sel) < 2:
            empty_state("⚖️", "Choose at least two stores", "Select two to four stores to compare devices, matched pings, distance and overlap.")
        else:
            ids = [s.split(" · ")[0] for s in sel]
            comp = mb.compare_stores(res, ids)
            st.dataframe(comp, hide_index=True, **STRETCH)
            frames = [mb.store_hourly(res, labels[s]).assign(Store=s.split(" · ")[0]) for s in sel]
            fig = px.line(pd.concat(frames), x="Hour", y="Pings", color="Store", markers=True, color_discrete_sequence=["#173B63", "#119C96", "#D88B25", "#7B79C9"])
            fig.update_layout(xaxis=dict(dtick=2, title=None), yaxis_title="Matched pings", height=330, margin=dict(l=8,r=8,t=20,b=8), legend_title_text="")
            show(fig)
    else:
        search = st.text_input("Search stores", placeholder="Store ID, name, category or area…", key="gp_all_store_search")
        tbl = S.copy()
        if search.strip():
            mask = tbl.astype(str).apply(lambda col: col.str.contains(search, case=False, na=False)).any(axis=1)
            tbl = tbl[mask]
        show_cols = ["Store", "Name", "Category", "Area", "Unique devices", "Matched pings", "Avg distance (m)", "Peak hour", "Overlap rate %", "Overlap level"]
        tbl = tbl[show_cols].sort_values("Unique devices", ascending=False).copy()
        tbl["Peak hour"] = tbl["Peak hour"].map(fmt_hour)
        st.dataframe(tbl, hide_index=True, height=460, **STRETCH)
        mob_csv(tbl, "geopulse_stores.csv", "mob_dl_stores")


# ---------------------------------------------------------------- 4. Catchment analysis
def page_mob_catchment():
    M = mob_context()
    if M is None:
        return
    res = M["res"]
    S, P, k, R = res["stores"], res["pings"], res["kpi"], M["radius"]
    mob_header("Catchment analysis", f"{R:.0f} m buffers around each store, and where they overlap.", M)
    pairs = res["pairs"]
    n_over = int(pairs["Catchments overlap"].sum())
    left, right = st.columns([1.7, 1], gap="medium")
    with left, card("mob_catch_map"):
        show_density = st.toggle("Show ping density", value=True, key="mob_catch_density")
        colors = cat_colors(list(S["Category"].unique()))
        traces = []
        if show_density:
            h = P.sample(min(len(P), 30000), random_state=2)
            traces.append(_density(lat=h["Latitude"], lon=h["Longitude"], z=np.ones(len(h)), radius=12, showscale=False, name="Ping density",
                                   colorscale=HEAT_SCALE))
        traces += store_traces(S, colors)
        # overlapping stores in orange, others blue
        over_ids = set(pairs.loc[pairs["Catchments overlap"], "Store A"]) | set(pairs.loc[pairs["Catchments overlap"], "Store B"])
        ov = S[S["Store"].isin(over_ids)]
        alone = S[~S["Store"].isin(over_ids)]
        layers = circle_layers(alone, R, RIVER, 0.12) + circle_layers(ov, R, GAMOSA, 0.16)
        show(map_figure(traces, layers, S["Latitude"], S["Longitude"], height=500))
        st.caption("Blue circles stand alone. Orange circles overlap another store's catchment, so the shared area is darker.")
    with right:
        with panel("Coverage and overlap"):
            a, b = st.columns(2)
            a.metric("Pings in a catchment", f'{k["match_rate"]:.1f}%', help="Matched pings divided by valid pings.")
            b.metric("Pings in 2+ catchments", f'{k["pings_multi_catchment"]:,}')
            a.metric("Overlapping store pairs", f"{n_over}")
            b.metric("Stores sharing an area", f"{len(over_ids)} of {len(S)}")
        with panel("Catchment competition score"):
            st.markdown(f'**Region-wide:** {k["overlap_rate"]:.1f}%  \n'
                        f'<span style="color:{MUTED};font-size:.82rem">devices linked to 2+ stores ÷ devices linked to at least 1 store, × 100. Denominator: all linked devices in the region.</span>', unsafe_allow_html=True)
            d = S.sort_values("Overlap rate %", ascending=True).tail(8)
            fig = px.bar(d, x="Overlap rate %", y="Store", orientation="h", text="Overlap rate %")
            fig.update_traces(marker_color=[GAMOSA if v >= mb.OVERLAP_LEVELS[1] else ("#C2703A" if v >= mb.OVERLAP_LEVELS[0] else "#4A5FB0") for v in d["Overlap rate %"]],
                              texttemplate="%{text:.0f}%", textposition="outside", cliponaxis=False)
            fig.update_layout(xaxis_title=None, yaxis_title=None, bargap=.3)
            fig.update_xaxes(showgrid=False, showticklabels=False, range=[0, 120])
            show(style(fig, 250).update_layout(margin=dict(l=0, r=30, t=4, b=0)))
            st.caption("Store-specific: devices at that store also linked to another store ÷ devices at that store. Top 8 shown.")


# ---------------------------------------------------------------- 5. Cannibalization insights
def page_mob_cannibal():
    M = mob_context()
    if M is None:
        return
    res = M["res"]
    S, P, k, pairs = res["stores"], res["pings"], res["kpi"], res["pairs"]
    mob_header("Cannibalization insights", "Potential cannibalization indicators from shared devices.", M)
    st.caption("Shared devices show that two stores draw on the same people. GPS proximity alone cannot show customers switching or sales being lost, so read these as potential indicators.")
    a = st.columns(4, gap="small")
    a[0].metric("Multi-store devices", f'{k["devices_multi"]:,}')
    a[1].metric("Overlap rate (region)", f'{k["overlap_rate"]:.0f}%')
    lv = S["Overlap level"].value_counts()
    a[2].metric("High-overlap stores", int(lv.get("High", 0)), help=f"Overlap rate of {mb.OVERLAP_LEVELS[1]:.0f}% or more.")
    a[3].metric("Low-overlap stores", int(lv.get("Low", 0)), help=f"Overlap rate below {mb.OVERLAP_LEVELS[0]:.0f}%.")
    view = switch(["Overlap matrix", "Network", "Top pairs", "Distribution", "Daily trend"], "mob_can_view")
    with card("mob_can_body"):
        if view == "Overlap matrix":
            ids = list(S["Store"])
            A = res["assoc"].astype(np.int32)
            mat = A.T @ A
            fig = px.imshow(mat, x=ids, y=ids, color_continuous_scale=SEQ_BLUE, aspect="auto", labels=dict(color="Shared devices"))
            fig.update_layout(coloraxis_colorbar=dict(thickness=10, len=.8))
            show(style(fig, 460).update_layout(margin=dict(l=0, r=0, t=10, b=0)))
            st.caption("Each cell is the number of distinct devices linked to both stores. The diagonal is each store's own device count.")
        elif view == "Network":
            top_n = st.slider("Strongest links to draw", 5, 60, 25, key="mob_net_n")
            n = len(S)
            ang = np.linspace(0, 2 * np.pi, n, endpoint=False)
            xy = {sid: (np.cos(a_), np.sin(a_)) for sid, a_ in zip(S["Store"], ang)}
            tp = pairs[pairs["Shared devices"] > 0].head(top_n)
            fig = go.Figure()
            mx = max(float(tp["Shared devices"].max()), 1.0) if not tp.empty else 1.0
            for r in tp.itertuples():
                (x0, y0), (x1, y1) = xy[r[1]], xy[r[2]]
                fig.add_trace(go.Scatter(x=[x0, x1], y=[y0, y1], mode="lines", line=dict(width=0.8 + 7 * r[5] / mx, color="rgba(37,125,224,.35)"),
                                         hovertemplate=f"{r[1]} & {r[2]}: {int(r[5])} shared devices<extra></extra>", showlegend=False))
            colors = cat_colors(list(S["Category"].unique()))
            fig.add_trace(go.Scatter(x=[xy[s][0] for s in S["Store"]], y=[xy[s][1] for s in S["Store"]], mode="markers+text", text=S["Store"], textposition="top center",
                                     marker=dict(size=12 + 24 * S["Unique devices"] / max(S["Unique devices"].max(), 1), color=[colors[c] for c in S["Category"]], line=dict(color=PAPER, width=2)),
                                     customdata=S["Name"], hovertemplate="%{text} · %{customdata}<extra></extra>", showlegend=False))
            fig.update_xaxes(visible=False)
            fig.update_yaxes(visible=False, scaleanchor="x")
            show(style(fig, 460).update_layout(margin=dict(l=0, r=0, t=10, b=0)))
            st.caption("Stores sit on a circle. Line thickness is shared devices; marker size is each store's linked devices.")
        elif view == "Top pairs":
            tp = pairs.head(12)[["Store A", "Store B", "Shared devices", "Overlap % of smaller store", "Jaccard %", "Distance (m)", "Catchments overlap", "Same category"]]
            st.dataframe(tp, hide_index=True, **STRETCH)
            mob_csv(pairs, "geopulse_store_pairs.csv", "mob_dl_pairs")
            st.markdown("**Compare a pair**")
            c1, c2 = st.columns(2)
            ids = list(S["Store"])
            s1 = c1.selectbox("Store A", ids, index=0, key="mob_pair_a")
            s2 = c2.selectbox("Store B", ids, index=min(1, len(ids) - 1), key="mob_pair_b")
            if s1 == s2:
                st.caption("Choose two different stores.")
            else:
                st.dataframe(mb.compare_stores(res, [s1, s2]), hide_index=True, **STRETCH)
                row = pairs[((pairs["Store A"] == s1) & (pairs["Store B"] == s2)) | ((pairs["Store A"] == s2) & (pairs["Store B"] == s1))]
                if not row.empty:
                    r = row.iloc[0]
                    st.caption(f'Shared devices: {int(r["Shared devices"]):,} ({r["Overlap % of smaller store"]:.0f}% of the smaller store) · {r["Distance (m)"]:.0f} m apart.')
        elif view == "Distribution":
            per = res["assoc"].sum(1)
            dist = pd.Series(np.minimum(per[per > 0], 4)).value_counts().sort_index().reset_index()
            dist.columns = ["Stores", "Devices"]
            dist["Stores"] = dist["Stores"].map(lambda v: "4 or more" if v == 4 else str(v))
            fig = px.bar(dist, x="Stores", y="Devices", text="Devices", color_discrete_sequence=[RIVER])
            fig.update_traces(texttemplate="%{text:,}", textposition="outside", cliponaxis=False)
            fig.update_layout(xaxis_title="Stores a device is linked to", yaxis_title=None)
            show(style(fig, 360).update_layout(margin=dict(l=0, r=0, t=10, b=0)))
            lvl = S["Overlap level"].value_counts().reindex(["Low", "Medium", "High"], fill_value=0)
            st.caption(f"Store overlap levels: {lvl['Low']} low, {lvl['Medium']} medium, {lvl['High']} high (thresholds {mb.OVERLAP_LEVELS[0]:.0f}% and {mb.OVERLAP_LEVELS[1]:.0f}%).")
        else:
            m = P[P["Matched"]]
            d = m.groupby("Date").agg(All=("DeviceID", "size"), Overlap=("NStores", lambda s: int((s >= 2).sum()))).reset_index()
            d["Share %"] = (d["Overlap"] / d["All"] * 100).round(1)
            fig = px.line(d, x="Date", y="Share %", markers=True, color_discrete_sequence=[GAMOSA])
            fig.update_layout(xaxis_title=None, yaxis_title="% of matched pings in 2+ catchments")
            show(style(fig, 360).update_layout(margin=dict(l=0, r=0, t=10, b=0)))
    ins = [i for i in mb.build_insights(res)[1:3]]
    for t in ins:
        takeaway(html.escape(t))


# ---------------------------------------------------------------- 6. Time and traffic
def page_mob_time():
    M = mob_context()
    if M is None:
        return
    res = M["res"]
    S, P = res["stores"], res["pings"]
    mob_header("Time & traffic", "Hourly and daily mobility around your stores.", M)
    c1, c2 = st.columns([1.4, 2], gap="small")
    scope = c1.selectbox("Scope", ["All catchments"] + [f"{r.Store} · {r.Name}" for r in S.itertuples()], key="mob_time_scope")
    with c2:
        view = switch(["Hourly", "Day × hour", "Daily trend"], "mob_time_view")
    if scope == "All catchments":
        T = P[P["Matched"]]
    else:
        T = P[mb.pings_in_store(res, int(S.index[S["Store"] == scope.split(" · ")[0]][0]))]
    if T.empty:
        empty_state("🕒", "No pings in this scope", "Choose another store or widen the filters.")
        return
    hrs = T.groupby("Hour").size().reindex(range(24), fill_value=0)
    peak = int(hrs.idxmax())
    takeaway(f"Traffic peaks at <b>{peak:02d}:00</b> ({hrs.max() / hrs.sum() * 100:.0f}% of pings in this scope).")
    with card("mob_time_body"):
        if view == "Hourly":
            fig = px.bar(hrs.reset_index().rename(columns={0: "Pings"}), x="Hour", y="Pings")
            fig.update_traces(marker_color=[RIVER if h == peak else "#3B4F9C" for h in range(24)])
            fig.update_layout(xaxis=dict(dtick=2, title=None), yaxis_title=None)
            show(style(fig, 380).update_layout(margin=dict(l=0, r=0, t=10, b=0)))
        elif view == "Day × hour":
            z = T.assign(Day=T["Timestamp"].dt.dayofweek).groupby(["Day", "Hour"]).size().unstack(fill_value=0).reindex(index=range(7), columns=range(24), fill_value=0)
            fig = px.imshow(z.to_numpy(), x=list(range(24)), y=DAYS, color_continuous_scale=SEQ_BLUE, aspect="auto", labels=dict(x="Hour", y="", color="Pings"))
            fig.update_layout(coloraxis_colorbar=dict(thickness=10))
            show(style(fig, 380).update_layout(margin=dict(l=0, r=0, t=10, b=0)))
        else:
            d = T.groupby("Date").size().reset_index(name="Pings")
            fig = px.area(d, x="Date", y="Pings")
            fig.update_traces(line=dict(color=RIVER, width=3), fillcolor="rgba(37,125,224,.12)")
            fig.update_layout(xaxis_title=None, yaxis_title=None)
            show(style(fig, 380).update_layout(margin=dict(l=0, r=0, t=10, b=0)))
    mob_csv(hrs.reset_index().rename(columns={0: "Pings"}), "geopulse_hourly_traffic.csv", "mob_dl_hours")


# ---------------------------------------------------------------- 7. Scenario simulator
def _sim_set(lat: float, lon: float) -> None:
    st.session_state["mob_sim_lat"], st.session_state["mob_sim_lon"] = float(lat), float(lon)


def page_mob_simulator():
    M = mob_context()
    if M is None:
        return
    res = M["res"]
    S, R = res["stores"], M["radius"]
    mob_header("Scenario simulator", "Test a hypothetical new store location against the observed GPS data.", M)
    st.session_state.setdefault("mob_sim_lat", round(float(S["Latitude"].mean()), 5))
    st.session_state.setdefault("mob_sim_lon", round(float(S["Longitude"].mean()), 5))
    left, right = st.columns([1.7, 1], gap="medium")
    with right:
        with panel("Proposed store"):
            st.number_input("Latitude", min_value=mb.BBOX[0], max_value=mb.BBOX[2], step=0.001, format="%.5f", key="mob_sim_lat")
            st.number_input("Longitude", min_value=mb.BBOX[1], max_value=mb.BBOX[3], step=0.001, format="%.5f", key="mob_sim_lon")
            rad = st.slider("Hypothetical catchment radius (m)", 100, 1000, int(R), step=50, key="mob_sim_rad")
            cats = sorted(set(S["Category"]) | set(mb.CATEGORIES))
            cat = st.selectbox("Store category", cats, key="mob_sim_cat")
            sug = mb.suggest_spots(res, 3)
            if not sug.empty:
                st.caption("High-traffic spots that no catchment covers:")
                for j, r in enumerate(sug.itertuples()):
                    st.button(f"Spot {j + 1}: {r.Devices} devices outside catchments", key=f"mob_spot_{j}", on_click=_sim_set, args=(r.Latitude, r.Longitude), **STRETCH)
            st.button("Move to the centre of the stores", on_click=_sim_set, args=(S["Latitude"].mean(), S["Longitude"].mean()), key="mob_sim_center", **STRETCH)
    lat, lon = float(st.session_state["mob_sim_lat"]), float(st.session_state["mob_sim_lon"])
    sim = mb.simulate_site(res, lat, lon, float(rad), cat)
    with left, card("mob_sim_map"):
        colors = cat_colors(list(S["Category"].unique()))
        traces = store_traces(S, colors)
        traces.append(_scatter(lat=[lat], lon=[lon], mode="markers+text", name="Proposed store", text=["New"], textposition="top center",
                               marker=dict(size=18, color=ORANGE_HI), hovertemplate="Proposed store<extra></extra>"))
        if not sug.empty:
            traces.append(_scatter(lat=sug["Latitude"], lon=sug["Longitude"], mode="markers", name="Uncovered traffic", marker=dict(size=11, color="#98A2B3"),
                                   hovertemplate="%{customdata} devices outside catchments<extra></extra>", customdata=sug["Devices"]))
        layers = circle_layers(S, R, RIVER, 0.08) + circle_layers(pd.DataFrame({"Latitude": [lat], "Longitude": [lon]}), float(rad), ORANGE_HI, 0.2)
        show(map_figure(traces, layers, S["Latitude"], S["Longitude"], height=520))
    with right, panel("Hypothetical location evaluation"):
        st.markdown('<span class="gp-badge">Illustrative scenario</span>', unsafe_allow_html=True)
        a, b = st.columns(2)
        a.metric("Devices observed", f'{sim["devices"]:,}', help=f'Devices with at least {M["min_pings"]} pings within {rad} m of this point.')
        b.metric("Existing catchments overlapping", len(sim["overlapping"]))
        a.metric("Already linked to a store", "n/a" if np.isnan(sim["shared_pct"]) else f'{sim["shared_pct"]:.0f}%')
        b.metric("New to your network", f'{sim["devices_new"]:,}')
        pct = sim["percentile"]
        if sim["devices"] and not np.isnan(pct):
            st.caption(f'More observed devices than {pct:.0f}% of your existing stores (median store: {sim["median_existing"]:.0f}).')
        if sim["same_category_close"]:
            st.caption(f'{sim["same_category_close"]} existing {cat} store(s) have overlapping catchments.')
        if not sim["overlapping"].empty:
            st.dataframe(sim["overlapping"].head(5), hide_index=True, **STRETCH)
        st.caption("These are counts of observed devices, not predicted sales or guaranteed success. Sales, revenue or validated demand data are needed for those claims.")


# ---------------------------------------------------------------- 8. Data quality and methodology
def _mob_upload_box() -> None:
    with st.expander("Use your own GPS data"):
        st.caption("Pings need DeviceID, Latitude, Longitude and Timestamp. Stores need Latitude and Longitude (plus Store, Name and Category if you have them). Use anonymised device IDs only.")
        pf = st.file_uploader("GPS pings (CSV)", type="csv", key="mob_up_pings")
        sf = st.file_uploader("Stores (CSV)", type="csv", key="mob_up_stores")
        c1, c2 = st.columns(2)
        if c1.button("Use these files", disabled=not (pf and sf), key="mob_up_go", **STRETCH):
            try:
                pings = mb.normalize_pings(pd.read_csv(pf, nrows=500_000))
                stores = mb.normalize_stores(pd.read_csv(sf))
                if stores.empty:
                    raise ValueError("The stores file has no usable rows.")
                st.session_state["mob_upload"] = {"pings": pings, "stores": stores}
                st.session_state["mob_processed_at"] = pd.Timestamp.now()
                st.rerun()
            except Exception as e:
                st.error(f"Could not read the files. {e}")
        if "mob_upload" in st.session_state and c2.button("Back to simulated data", key="mob_up_reset", **STRETCH):
            st.session_state.pop("mob_upload", None)
            st.rerun()


def page_mob_quality():
    M = mob_context()
    if M is None:
        _mob_upload_box()
        return
    res, rep = M["res"], M["report"]
    mob_header("Data quality & methodology", "What was checked, what was removed and how every number is calculated.", M)
    k = res["kpi"]
    c = st.columns(4, gap="small")
    valid = int(rep.loc[rep["Check"] == "Valid pings used", "Rows"].iloc[0])
    total = int(rep.loc[rep["Check"] == "Records received", "Rows"].iloc[0])
    c[0].metric("Records received", f"{total:,}")
    c[1].metric("Valid pings", f"{valid:,}", f"{valid / max(total, 1) * 100:.1f}%", delta_color="off")
    c[2].metric("Data match rate", f'{k["match_rate"]:.1f}%', help="Matched pings divided by valid pings in the current filters.")
    c[3].metric("Data period", f'{M["d0"]:%d %b} to {M["d1"]:%d %b}')
    left, right = st.columns([1.3, 1], gap="medium")
    with left, panel("Validation checks"):
        st.dataframe(rep, hide_index=True, column_config={"Share %": st.column_config.NumberColumn(format="%.2f")}, **STRETCH)
        mob_csv(rep, "geopulse_validation_report.csv", "mob_dl_report")
    with right, panel("Where the rows went"):
        drop = rep[~rep["Check"].isin(["Records received", "Valid pings used"])]
        fig = px.bar(drop, x="Rows", y="Check", orientation="h", text="Rows", color_discrete_sequence=[GAMOSA])
        fig.update_traces(texttemplate="%{text:,}", textposition="outside", cliponaxis=False)
        fig.update_layout(xaxis_title=None, yaxis_title=None, bargap=.4)
        fig.update_xaxes(showgrid=False, showticklabels=False)
        show(style(fig, 230).update_layout(margin=dict(l=0, r=40, t=4, b=0)))
        st.session_state.setdefault("mob_processed_at", pd.Timestamp.now())
        st.caption(f'Data freshness: latest ping {M["clean"]["Timestamp"].max():%d %b %Y %H:%M}; processed {st.session_state["mob_processed_at"]:%d %b %Y %H:%M} this session. '
                   f'Source: {M["src"].lower()}.')
    with st.expander("Methodology and definitions", expanded=False):
        st.markdown(
            f"""
**Ping.** One GPS record: an anonymised DeviceID, a latitude and longitude, and a timestamp.

**Valid ping.** Has all four fields, coordinates in range and not exactly 0, 0, a location inside the Guwahati study area, and is not an exact duplicate.

**Catchment.** A circle of **{M["radius"]:.0f} m** around a store (straight-line distance, haversine). A ping is **matched** when it falls inside at least one catchment.

**Associated device.** A device with at least **{M["min_pings"]} pings** inside a store's catchment. This ignores people who only walk past.

**Overlap rate (region-wide).** Devices associated with 2 or more stores ÷ devices associated with at least 1 store × 100. The denominator is every linked device in the region.

**Overlap rate (per store).** Devices at that store that are also associated with another store ÷ devices at that store × 100. The denominator is that store's own devices. Levels: Low below {mb.OVERLAP_LEVELS[0]:.0f}%, Medium up to {mb.OVERLAP_LEVELS[1]:.0f}%, High above.

**Catchment area overlap.** Share of a store's circle that lies inside another store's circle (sampled on 400 points).

**Peak hour.** The hour of day with the most matched pings in that catchment.

**Limits.** GPS proximity shows shared catchments, not customers switching or sales lost. Pings are a sample of devices, not all shoppers. {"The demo pings are simulated and anonymised; they illustrate the method, not real behaviour." if M["src"] == "Simulated" else "Results are only as good as the uploaded data."}
""")
    _mob_upload_box()


# ---------------------------------------------------------------- 9. Ask GeoPulse
def _ask(q: str) -> None:
    st.session_state["mob_q"] = q


def page_mob_assistant():
    M = mob_context()
    if M is None:
        return
    res = M["res"]
    mob_header("Ask GeoPulse", "Answers come from the numbers calculated for your current filters.", M)
    st.caption("A rule-based helper, not a language model: it only reads calculated metrics, so it cannot invent figures.")
    cols = st.columns(3, gap="small")
    for i, q in enumerate(mb.SUGGESTED):
        cols[i % 3].button(q, key=f"mob_sq_{i}", on_click=_ask, args=(q,), **STRETCH)
    q = st.text_input("Or ask your own question", key="mob_q", placeholder="For example: Compare S001 and S005")
    if q.strip():
        with card("mob_answer"):
            st.markdown(mb.answer(q, res))
    notes = mb.build_insights(res)
    if notes:
        with panel("Automated insights for these filters"):
            for t in notes:
                st.markdown(f"- {t}")


# ---------------------------------------------------------------- Company and legal pages
LEGAL_UPDATED = "5 December 2026"


def legal_block(title: str, body: str) -> None:
    with card("legal_" + re.sub(r"\W+", "_", title.lower()).strip("_")):
        st.markdown(f'<div class="gp-panel-title">{html.escape(title)}</div>', unsafe_allow_html=True)
        st.markdown(body)


def page_about():
    page_header("About GeoPulse", "Retail location intelligence for Guwahati, Assam.")
    left, right = st.columns([1.3, 1], gap="medium")
    with left:
        legal_block("Our mission", (
            "Choosing where to open a shop is expensive to get wrong. GeoPulse turns footfall, competitor and rent "
            "data into a clear, ranked view of which areas of Guwahati deserve a site visit.\n\n"
            "It is built for small retailers, franchise planners and analysts who want a data-backed starting point "
            "without needing a GIS team."))
        legal_block("What it is, and what it is not", (
            "GeoPulse helps you **shortlist** areas. Demo numbers are simulated, forecasts assume recent patterns continue, "
            "and distances are straight-line. Treat every result as a starting point and confirm it with an on-the-ground visit."))
    with right:
        legal_block("At a glance", (
            "- **Coverage:** Guwahati, Assam\n"
            "- **Store data:** simulated, OpenStreetMap or Google Places\n"
            "- **Your data:** upload CSVs to replace the demo numbers\n"
            "- **Map data:** © OpenStreetMap contributors"))
        legal_block("Get in touch", "Questions or feedback? Visit the **Contact** page.")


def page_features():
    page_header("Features", "Everything GeoPulse can do, page by page.")
    feats = [
        ("Executive overview", "Six clickable KPIs, GPS activity, hourly traffic, top stores and a coverage map on one screen."),
        ("Mobility map", "Toggle GPS pings, stores, catchments, heat map, movement paths and clusters. Highlight a store to dim the rest."),
        ("Store intelligence", "A profile for every store, plus side-by-side comparison of two or three stores."),
        ("Catchment analysis", "Catchment circles from 100 to 1,000 m, overlapping zones and a catchment competition score."),
        ("Cannibalization insights", "Overlap matrix, store network, top pairs and low, medium or high overlap levels."),
        ("Time & traffic", "Hourly, day-by-hour and daily trends for all catchments or a single store."),
        ("Scenario simulator", "Place a hypothetical store and see observed devices, overlap with existing stores and uncovered hot spots."),
        ("Data quality", "Validation report, methodology, data freshness and upload of your own GPS and store files."),
        ("Ask GeoPulse", "Questions answered from the calculated metrics, plus automatic insights for your filters."),
        ("Area analysis", "Where to open, Compare & forecast, Explore and Area overview for area-level decisions."),
        ("Bring your own data", "Upload CSVs for areas, visits and stores, or GPS pings and stores. Templates show the columns."),
        ("Live store sources", "Load shops from OpenStreetMap for free, or from Google Places with your own API key."),
    ]
    for row in range(0, len(feats), 4):
        for col, (t, d) in zip(st.columns(4, gap="small"), feats[row:row + 4]):
            col.markdown(f'<div class="gp-pick"><div class="gp-name">{html.escape(t)}</div>'
                         f'<div class="gp-why">{html.escape(d)}</div></div>', unsafe_allow_html=True)
        st.write("")
    takeaway("Start on <b>Overview</b>, narrow with the sidebar filters, then use <b>Where to open</b> to decide.")


def page_contact():
    page_header("Contact", "Questions, feedback or a bug to report? We would like to hear from you.")
    left, right = st.columns([1.2, 1], gap="medium")
    with left, panel("Send a message"):
        name = st.text_input("Your name", key="ct_name")
        subject = st.text_input("Subject", value="GeoPulse enquiry", key="ct_subject")
        message = st.text_area("Message", height=160, key="ct_msg")
        if SUPPORT_EMAIL:
            body = (f"Hi,\n\n{message}\n\nRegards,\n{name}").strip()
            link = f"mailto:{SUPPORT_EMAIL}?subject={quote(subject)}&body={quote(body)}"
            if hasattr(st, "link_button"):
                st.link_button("Open in my email app", link, **STRETCH)
            else:
                st.markdown(f"[Open in my email app]({link})")
            st.caption("This opens your own email app with the message filled in. Nothing is sent or stored by GeoPulse.")
        else:
            st.info("No contact email is set yet. Add it to SUPPORT_EMAIL in app.py.")
    with right:
        with panel("Email"):
            st.markdown(f"**{html.escape(SUPPORT_EMAIL)}**" if SUPPORT_EMAIL else "Not set")
            st.caption("We aim to reply within a few working days.")
        with panel("For a faster answer, include"):
            st.markdown("- The page and view you were on\n- What you expected and what happened\n"
                        "- Whether you used demo data or your own files\n- The sidebar filters you had selected")


def page_privacy():
    page_header("Privacy Policy", f"Last updated {LEGAL_UPDATED}.")
    legal_block("Summary", (
        "GeoPulse does not ask you to create an account, does not sell data and has no advertising or analytics trackers of its own. "
        "This page explains what the app processes and which outside services it contacts."))
    legal_block("1. Information we process", (
        "- **Files you upload** (areas, weekly, hourly and store CSVs) are read into your browser session to draw charts and maps. "
        "They are not written to a database by the app and are cleared when your session ends.\n"
        "- **Filter and page choices** are held in session state so the app can remember them while you use it.\n"
        "- **Messages you email us** (via the Contact page) go through your own email app. We keep them only as long as needed to reply.\n"
        "- **Google Places API key**, if you enter one, is used only to make requests for your session. Prefer adding it to app secrets on a deployed app."))
    legal_block("2. Outside services the app contacts", (
        "To work, your browser or the app server connects to third parties, who can see your IP address and basic request details under their own policies:\n"
        "- **OpenStreetMap / Overpass API:** store lists and map tiles.\n"
        "- **Esri:** satellite imagery and place labels on the map.\n"
        "- **Google Places API:** only if you choose it as the store source.\n"
        "- **Google Fonts and cdnjs:** fonts and the map library.\n"
        "- **Your hosting provider:** may keep server logs (for example IP addresses and timestamps)."))
    legal_block("3. How we use information", (
        "Only to provide the features you ask for: analysing your selection, loading store data and answering your messages. "
        "We do not use your uploaded data to profile you, and we do not sell or rent it."))
    legal_block("4. Caching and retention", (
        "Store lists fetched from OpenStreetMap or Google Places are cached on the server for up to 24 hours to save requests. "
        "Uploaded files are not intentionally kept after your session."))
    legal_block("5. Your choices and rights", (
        "You can clear your session by closing the tab or refreshing, use the demo data without uploading anything, and ask us to delete any email "
        "correspondence. Depending on where you live, you may have rights to access, correct or delete personal data; contact us to exercise them."))
    legal_block("6. Security", (
        "Data is sent over HTTPS when the app is hosted with it. No online service is completely secure, so avoid uploading personal or confidential data you do not need."))
    legal_block("7. Children", "GeoPulse is a business analytics tool and is not directed at children.")
    legal_block("8. Changes and contact", (
        f"We may update this policy and will change the date above when we do. Questions: **{html.escape(SUPPORT_EMAIL)}**."))
    st.caption("This page is a plain-language template, not legal advice. Have it reviewed against the laws that apply to you before relying on it.")


def page_cookies():
    page_header("Cookie Policy", f"Last updated {LEGAL_UPDATED}.")
    legal_block("What are cookies?", (
        "Cookies are small files a website stores in your browser. Some are essential for a site to work; others measure use or show ads."))
    legal_block("Cookies and similar storage on GeoPulse", (
        "| Type | Purpose | Set by |\n|---|---|---|\n"
        "| Essential | Keeps your session working (for example Streamlit's security and session handling) | Streamlit framework / hosting provider |\n"
        "| Analytics | None used by the app | n/a |\n"
        "| Advertising | None used by the app | n/a |\n\n"
        "Your filters and uploads live in session state on the server, not in cookies."))
    legal_block("Third-party content", (
        "Map tiles, fonts and scripts are loaded from OpenStreetMap, Esri, Google Fonts and cdnjs. These providers may set their own cookies or log your IP address. "
        "Check their policies for details."))
    legal_block("Managing cookies", (
        "You can block or delete cookies in your browser settings. Blocking essential cookies may stop the app from working properly. "
        "Because GeoPulse uses only essential cookies, it does not show a consent banner. If analytics or advertising is added later, this page and a consent prompt will be updated first."))
    legal_block("Contact", f"Questions about this policy: **{html.escape(SUPPORT_EMAIL)}**.")
    st.caption("This page is a plain-language template, not legal advice. Check which cookies your own hosting setup adds and adjust the table to match.")


# =====================================================================
# APP SHELL
# =====================================================================
def password_gate() -> None:
    """Optional login. Set APP_PASSWORD in Streamlit secrets to turn it on."""
    try:
        password = st.secrets.get("APP_PASSWORD")
    except Exception:
        password = None
    if not password or st.session_state.get("authed"):
        return
    st.title("GeoPulse")
    st.caption("Enter the password to continue.")
    entered = st.text_input("Password", type="password")
    if st.button("Sign in"):
        if hmac.compare_digest(str(entered), str(password)):
            st.session_state["authed"] = True
            st.rerun()
        else:
            st.error("That password is not correct.")
    st.stop()


def reset_filters() -> None:
    for k in ("f_areas", "f_cats", "f_window"):
        st.session_state.pop(k, None)


def get_api_key(box) -> str:
    """Prefer Streamlit secrets (GOOGLE_PLACES_API_KEY). Fall back to a password box that lives only in this session."""
    try:
        k = st.secrets.get("GOOGLE_PLACES_API_KEY")
    except Exception:
        k = None
    if k:
        box.caption("Google Places key loaded from app secrets.")
        return str(k).strip()
    k = box.text_input("Google Places API key", type="password", key="gp_key",
                       help="Kept only for this browser session and never written to disk or shown again. For a deployed app, add GOOGLE_PLACES_API_KEY to Streamlit secrets instead.")
    n_areas = len(prepare_areas(st.session_state["upload"]["areas"])) if "areas" in st.session_state.get("upload", {}) else len(demo_areas())
    box.caption(f"One full load makes up to {google_request_estimate(n_areas):,} Google requests, billed to your key, then is cached for 24 hours.")
    return k.strip()


def build_context(compact: bool = False) -> dict:
    sb = st.sidebar
    filt = sb.expander("Area filters (for Area analysis pages)", expanded=False) if compact else sb.container()  # drawn first, filled once the data (and so the filter options) is known
    src = sb.expander("Data source", expanded=str(st.session_state.get("store_source", "Simulated")).startswith("Google"))
    up = st.session_state.get("upload", {})
    has_upload = "stores" in up
    source = src.selectbox(
        "Retailer source", ["Simulated", "OpenStreetMap (all shops)", "Google Places (API key)"], key="store_source", index=0,
        disabled=has_upload, help="Simulated is instant. OpenStreetMap is free and lists most shops. Google Places usually has the most complete list but needs your own API key.",
    )
    api_key = ""
    if source.startswith("Google") and not has_upload:
        api_key = get_api_key(src)
    data = load_data("Uploaded" if has_upload else source, api_key)

    opts_a = list(data["areas"]["Area"])
    opts_c = sorted(data["stores"]["Category"].unique()) or list(CATS)
    st.session_state["f_areas"] = [a for a in st.session_state.get("f_areas", opts_a) if a in opts_a] or opts_a
    st.session_state["f_cats"] = [c for c in st.session_state.get("f_cats", opts_c) if c in opts_c] or opts_c
    st.session_state.setdefault("f_window", 52)
    with filt:
        for note in data["notes"]:
            st.warning(note)
        st.markdown('<div class="gp-side-label">Filters</div>', unsafe_allow_html=True)
        f_areas = st.multiselect("Areas", opts_a, key="f_areas")
        f_cats = st.multiselect("Store categories", opts_c, key="f_cats")
        window = st.select_slider("Time window", options=[12, 26, 52], key="f_window", format_func=lambda w: f"Last {w} weeks")
        st.markdown(f'<div class="gp-filter-chip">{len(f_areas)} of {len(opts_a)} areas · {len(f_cats)} of {len(opts_c)} categories · last {window} weeks</div>', unsafe_allow_html=True)
        st.button("Reset filters", on_click=reset_filters, **STRETCH)

    areas = data["areas"][data["areas"]["Area"].isin(f_areas)].copy()
    stores = data["stores"][data["stores"]["Area"].isin(f_areas) & data["stores"]["Category"].isin(f_cats)].reset_index(drop=True)
    areas["Retail Stores"] = areas["Area"].map(stores.groupby("Area").size()).fillna(0).astype(int)

    all_stores = data["all_stores"][data["all_stores"]["Category"].isin(f_cats)].reset_index(drop=True)
    weekly = data["weekly"][data["weekly"]["Area"].isin(f_areas)]
    if not weekly.empty:
        cutoff = sorted(weekly["Week"].unique())[-window:][0]
        weekly = weekly[weekly["Week"] >= cutoff]
    hourly = data["hourly"][data["hourly"]["Area"].isin(f_areas)]

    sb.caption("Guwahati, Assam · Map data © OpenStreetMap contributors")
    return {"areas": areas.reset_index(drop=True), "stores": stores, "all_stores": all_stores, "weekly": weekly, "hourly": hourly,
            "mode": data["mode"], "store_src": data["store_src"]}


password_gate()

st.sidebar.markdown(
    '<div class="gp-brand"><div class="gp-mark"><svg viewBox="0 0 24 24" fill="none" stroke="#fff" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
    '<path d="M12 21s-7-6.2-7-11a7 7 0 0 1 14 0c0 4.8-7 11-7 11z"/><circle cx="12" cy="10" r="2.6"/></svg></div>'
    '<div><div class="gp-brand-name">GeoPulse</div><div class="gp-brand-sub">Retail mobility analytics</div></div></div>',
    unsafe_allow_html=True)

# ---------------------------------------------------------------- Combined menu pages
def page_area_analysis():
    view = switch(["Overview", "Explore", "Where to open"], "area_analysis_view")
    {"Overview": page_overview, "Explore": page_explore, "Where to open": page_where}[view]()


def page_customer_mobility():
    view = switch(["Catchments", "Traffic", "Overlap"], "cust_mobility_view")
    {"Catchments": page_mob_catchment, "Traffic": page_mob_time, "Overlap": page_mob_cannibal}[view]()


def page_mob_competitors():
    M = mob_context()
    if M is None:
        return
    res = M["res"]
    S, pairs, R = res["stores"], res["pairs"], M["radius"]
    mob_header("Competitor analysis", "Stores of the same category that compete for the same catchment.", M)
    same = pairs[pairs["Same category"] & pairs["Catchments overlap"]].sort_values("Distance (m)")
    near = float(pairs.loc[pairs["Same category"], "Distance (m)"].min()) if pairs["Same category"].any() else float("nan")
    a = st.columns(4, gap="small")
    a[0].metric("Stores", len(S))
    a[1].metric("Categories", S["Category"].nunique())
    a[2].metric("Same-category overlapping pairs", len(same), help=f"Two stores of one category whose {R:.0f} m catchments overlap.")
    a[3].metric("Closest same-category pair", "n/a" if np.isnan(near) else f"{near:,.0f} m")
    view = switch(["Same-category overlap", "Category mix"], "mob_comp_view")
    with card("mob_comp_body"):
        if view == "Same-category overlap":
            if same.empty:
                empty_state("🏪", "No same-category overlap", "No two stores of the same category have overlapping catchments at this radius. Try a larger radius.")
            else:
                st.dataframe(same[["Store A", "Name A", "Store B", "Name B", "Distance (m)", "Shared devices", "Overlap % of smaller store"]], hide_index=True, **STRETCH)
                mob_csv(same, "geopulse_competitor_pairs.csv", "mob_dl_comp")
        else:
            g = (S.groupby("Category").agg(Stores=("Store", "size"), Devices=("Unique devices", "sum"), AvgDevices=("Unique devices", "mean"),
                                           AvgOverlap=("Overlap rate %", "mean")).reset_index().sort_values("Devices", ascending=False))
            fig = px.bar(g, x="Category", y="Devices", text="Stores", color="Category", color_discrete_map=cat_colors(list(g["Category"])))
            fig.update_traces(texttemplate="%{text} stores", textposition="outside", cliponaxis=False)
            fig.update_layout(showlegend=False, xaxis_title=None, yaxis_title="Devices linked to stores")
            show(style(fig, 330).update_layout(margin=dict(l=0, r=0, t=10, b=0)))
            st.dataframe(g.rename(columns={"AvgDevices": "Avg devices per store", "AvgOverlap": "Avg overlap rate %"}).round(1), hide_index=True, **STRETCH)
    st.caption("Competitors here are other stores of the same category in your store file. Add competitor locations to the stores file to analyse real competition.")


def page_mob_reports():
    M = mob_context()
    if M is None:
        return
    res = M["res"]
    mob_header("Reports", "Download what you see, for the current filters.", M)
    notes = mb.build_insights(res)
    l, r = st.columns([1.3, 1], gap="medium")
    with l, panel("Insights for these filters"):
        if notes:
            for t in notes:
                st.markdown(f"- {t}")
        else:
            st.caption("No insights for this selection.")
    with r, panel("Downloads"):
        try:
            pdf = mb.build_report_pdf(res, {"source": M["src"], "period": f'{M["a"]:%d %b} to {M["b"]:%d %b %Y}', "radius": M["radius"], "min_pings": M["min_pings"]}, M["report"])
            st.download_button("PDF report", pdf, file_name="geopulse_report.pdf", mime="application/pdf", key="mob_rep_pdf", **STRETCH)
        except ImportError:
            st.caption("PDF export needs reportlab in requirements.txt.")
        except Exception:
            st.caption("The PDF could not be built for this selection.")
        S = res["stores"].copy()
        S["Peak hour"] = S["Peak hour"].map(fmt_hour)
        mob_csv(S, "geopulse_stores.csv", "mob_rep_stores")
        mob_csv(res["pairs"], "geopulse_store_pairs.csv", "mob_rep_pairs")
        mob_csv(M["report"], "geopulse_validation_report.csv", "mob_rep_valid")
        hrs = pd.DataFrame({"Hour": range(24), "Pings": res["hour_by_store"].sum(1)})
        mob_csv(hrs, "geopulse_hourly_traffic.csv", "mob_rep_hours")
        st.caption("Stores, store pairs, validation report and hourly traffic as CSV.")


P_MENU = {  # the eight sections in the menu
    "overview": st.Page(page_mob_overview, title="Dashboard", icon=":material/dashboard:", default=True),
    "explorer": st.Page(page_mob_explorer, title="Mobility Explorer", icon=":material/map:", url_path="retail-map"),
    "stores": st.Page(page_mob_stores, title="Store Intelligence", icon=":material/storefront:", url_path="stores"),
    "mobility": st.Page(page_customer_mobility, title="Customer Mobility", icon=":material/groups:", url_path="customer-mobility"),
    "competitors": st.Page(page_mob_competitors, title="Competitor Analysis", icon=":material/monitoring:", url_path="competitor-analysis"),
    "predictive": st.Page(page_compare, title="Predictive Analytics", icon=":material/psychology:", url_path="predictive-analytics"),
    "catchment": st.Page(page_mob_catchment, title="Catchment Analysis", icon=":material/radar:", url_path="catchments"),
    "cannibal": st.Page(page_mob_cannibal, title="Cannibalization", icon=":material/hub:", url_path="cannibalization"),
    "traffic": st.Page(page_mob_time, title="Time & Traffic", icon=":material/schedule:", url_path="time-traffic"),
    "simulator": st.Page(page_mob_simulator, title="Scenario Simulator", icon=":material/tune:", url_path="simulator"),
    "quality": st.Page(page_mob_quality, title="Data Quality", icon=":material/verified_user:", url_path="data-quality"),
    "assistant": st.Page(page_mob_assistant, title="GeoPulse AI Insights", icon=":material/auto_awesome:", url_path="ask"),
    "reports": st.Page(page_mob_reports, title="Reports", icon=":material/description:", url_path="reports"),
}
P_MOB = {  # retained hidden routes for backwards-compatible links
}

P_AREA = [
    st.Page(page_overview, title="Areas", icon=":material/dashboard:", url_path="area-overview"),
    st.Page(page_explore, title="Explore", icon=":material/map:", url_path="explore"),
    st.Page(page_where, title="Where to open", icon=":material/pin_drop:", url_path="where-to-open"),
    st.Page(page_data, title="Data", icon=":material/upload_file:", url_path="data"),
    st.Page(page_help, title="Help", icon=":material/help:", url_path="help"),
]
P_ABOUT = st.Page(page_about, title="About", icon=":material/info:", url_path="about")
P_FEATURES = st.Page(page_features, title="Features", icon=":material/auto_awesome:", url_path="features")
P_CONTACT = st.Page(page_contact, title="Contact", icon=":material/mail:", url_path="contact")
P_PRIVACY = st.Page(page_privacy, title="Privacy Policy", icon=":material/lock:", url_path="privacy-policy")
P_COOKIES = st.Page(page_cookies, title="Cookie Policy", icon=":material/cookie:", url_path="cookie-policy")
ALL_PAGES = list(P_MENU.values()) + [v for k, v in P_MOB.items() if k not in P_MENU] + P_AREA + [P_ABOUT, P_FEATURES, P_CONTACT, P_PRIVACY, P_COOKIES]
_hidden_nav = True
try:
    pg = st.navigation(ALL_PAGES, position="hidden")  # the menu is drawn below, so About / Legal pages stay out of it
except TypeError:  # older Streamlit: fall back to the default sidebar menu
    pg = st.navigation(ALL_PAGES)
    _hidden_nav = False

if _hidden_nav:
    with st.sidebar:
        st.markdown("<div class='gp-side-label'>DASHBOARD</div>", unsafe_allow_html=True)
        st.page_link(P_MENU["overview"])
        st.markdown("<div class='gp-side-label'>GEOSPATIAL ANALYTICS</div>", unsafe_allow_html=True)
        for _key in ("explorer", "catchment", "traffic"):
            st.page_link(P_MENU[_key])
        st.markdown("<div class='gp-side-label'>RETAIL INTELLIGENCE</div>", unsafe_allow_html=True)
        for _key in ("stores", "mobility", "competitors", "cannibal"):
            st.page_link(P_MENU[_key])
        st.markdown("<div class='gp-side-label'>PLANNING & INTELLIGENCE</div>", unsafe_allow_html=True)
        for _key in ("simulator", "predictive", "assistant"):
            st.page_link(P_MENU[_key])
        st.markdown("<div class='gp-side-label'>GOVERNANCE</div>", unsafe_allow_html=True)
        for _key in ("quality", "reports"):
            st.page_link(P_MENU[_key])

MOB_TITLES = {"Dashboard", "Executive Overview", "Mobility Heatmaps", "Mobility Explorer", "Retail Intelligence", "Store Intelligence", "Customer Mobility", "Competitor Analysis", "Reports", "Catchments", "Overlap", "Traffic", "Simulator", "Data quality", "Ask GeoPulse"}
CTX = build_context(compact=pg.title in MOB_TITLES)
if CTX["areas"].empty:
    st.warning("No areas are selected. Choose at least one area in the sidebar.")
    st.stop()

_teal_theme()
pg.run()


