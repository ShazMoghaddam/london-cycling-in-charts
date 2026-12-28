"""Paths and project-wide settings.

No secrets are needed: every source used in this project is open and needs no API key.
"""

from __future__ import annotations

from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
RAW = DATA / "raw"
LOCAL = DATA / "local"
JOURNEYS = LOCAL / "journeys"
PROCESSED = DATA / "processed"
MANUAL = DATA / "manual"
SOURCES_FILE = DATA / "sources.yaml"

# Every request names the project, so TfL can see who is calling and why.
USER_AGENT = (
    "london-cycling-in-charts/0.1 "
    "(open research project; https://github.com/ShazMoghaddam/london-cycling-in-charts)"
)

# The first day covered. Files that start before it are trimmed, not skipped.
FIRST_DAY = date(2017, 1, 1)

# TfL changed its hire system between these two files. Column names, date formats and station
# numbers are all different from this day on.
NEW_SYSTEM_START = date(2022, 9, 12)

# In the files for these days TfL labelled stations from an out-of-date list, so some appear under
# the name of a station that had closed. The numbers are right, so names are corrected from them.
STALE_NAMES = (date(2020, 10, 28), date(2020, 12, 8))

LISTING_URL = "https://s3-eu-west-1.amazonaws.com/cycling.data.tfl.gov.uk/"
FILES_URL = "https://cycling.data.tfl.gov.uk/"
STATIONS_URL = "https://api.tfl.gov.uk/BikePoint"
ROUTES_URL = "https://cycling.data.tfl.gov.uk/CycleRoutes/CycleRoutes.json"
WEATHER_URL = "https://archive-api.open-meteo.com/v1/archive"
# Charing Cross, the usual centre of London and near the middle of the hire area.
WEATHER_PLACE = {"latitude": 51.5074, "longitude": -0.1278}

# Days when almost nobody could hire a bike (see data/COVERAGE.md). The first two are the switch to
# the new hire system.
OUTAGES = (date(2022, 9, 10), date(2022, 9, 11), date(2025, 8, 5))
