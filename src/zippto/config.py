"""Paths, business definitions and constants shared by every part of the project."""
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
RAW_DIR = ROOT / "data" / "raw"
PROCESSED_DIR = ROOT / "data" / "processed"
REPORTS_DIR = ROOT / "reports"
TABLES_DIR = REPORTS_DIR / "tables"
FIGURES_DIR = REPORTS_DIR / "figures"

DATA_START = pd.Timestamp("2026-08-03")   # Monday, first day of week 1
LAUNCH = pd.Timestamp("2026-09-28")       # Monday, first day of week 9 (IST)
DATA_END = pd.Timestamp("2026-11-22")     # last order date, end of week 16

NIGHT_START_HOUR, NIGHT_END_HOUR = 0, 4   # night is 00:00 <= time < 04:00 IST
IST_OFFSET_MINUTES = 330                  # IST = UTC + 5:30

HOUR_BANDS = ["00-04", "04-08", "08-12", "12-16", "16-20", "20-24"]

CITY_NAMES = {
    "bengaluru": "Bengaluru", "bangalore": "Bengaluru", "blr": "Bengaluru",
    "mumbai": "Mumbai", "bombay": "Mumbai",
    "gurugram": "Gurugram", "gurgaon": "Gurugram",
    "hyderabad": "Hyderabad", "hyd": "Hyderabad",
}

REQUIRED_FILES = [
    "orders.csv", "customers.csv", "stores.csv", "riders.csv",
    "experiment_assignment.csv", "cost_sheet.json", "cost_rider_by_hour.csv",
]
