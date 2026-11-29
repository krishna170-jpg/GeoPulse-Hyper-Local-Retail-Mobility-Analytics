"""Shared settings for the GeoPulse analytics pipeline."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
CLEAN = ROOT / "data" / "clean"
REJECTED = ROOT / "data" / "rejected"
DB_PATH = ROOT / "data" / "geopulse.db"
SQL_DIR = ROOT / "sql"
REPORTS = ROOT / "reports"
TABLES = REPORTS / "tables"
CHARTS = REPORTS / "charts"

# Study window: 4 full Monday-to-Sunday weeks, and the local time zone
STUDY_START = "2026-10-05"   # Monday
STUDY_END = "2026-11-01"     # Sunday
TZ = "Asia/Kolkata"

# Valid area for Guwahati. Anything outside is treated as a GPS error.
LAT_MIN, LAT_MAX = 26.00, 26.30
LON_MIN, LON_MAX = 91.55, 91.95

# Business rules
CATCHMENT_M = 500           # store catchment radius in metres
MAX_SPEED_KMH = 150         # faster than this is a GPS glitch
ENGAGED_MIN_SLOW_PINGS = 3  # slow pings (< 7 km/h) inside a catchment to call a session "engaged"
MIN_AGE, MAX_AGE = 13, 100

# Local planar approximation at Guwahati's latitude (about 26.14 N). Good to a few metres at 500 m scale.
M_PER_DEG_LAT = 110_574.0
M_PER_DEG_LON = 99_913.0    # 111,320 * cos(26.14 degrees)

# Unit conversions to the standard units used everywhere downstream
SQFT_TO_SQM = 0.09290304
MPH_TO_KMH = 1.609344
MS_TO_KMH = 3.6
MI_TO_M = 1609.344
KM_TO_M = 1000.0

CATEGORIES = ["Grocery", "Fashion", "Electronics", "Food & Beverage"]

# Dates are tried in this order. Day-first comes before month-first because the data is Indian.
DATE_FORMATS = [
    "%Y-%m-%d %H:%M:%S", "%d/%m/%Y %H:%M:%S", "%d/%m/%Y %H:%M", "%Y-%m-%d",
    "%d/%m/%Y", "%d-%m-%Y", "%d-%b-%y", "%d-%b-%Y", "%d %b %Y", "%d %B %Y",
    "%B %d, %Y", "%b %d, %Y", "%d.%m.%Y",
]
