"""Check the finished data and write data/COVERAGE.md.

The run fails on anything that would make the findings wrong: missing days, repeated journeys, rows
that couldn't be read, or a year that is far from TfL's own total. Oddities we can live with, such
as days when the scheme was down, are reported instead.
"""

from __future__ import annotations

from datetime import date, timedelta

import duckdb
import pandas as pd

from .config import DATA, FIRST_DAY, MANUAL, PROCESSED
from .stations import ALL_JOURNEYS

# TfL's published totals are up to 1.4% higher than the journey files, so a small gap is normal.
MAX_DIFFERENCE = 2.0
OUTAGE_SHARE = 0.1


def journey_checks(con: duckdb.DuckDBPyConnection) -> dict[str, int]:
    row = con.execute(f"""
        select count(*), count(*) - count(distinct rental_id),
               count(*) filter (start_time is null), count(*) filter (start_number is null),
               count(*) filter (end_time is null), count(*) filter (duration_s <= 0)
        from {ALL_JOURNEYS}
    """).fetchone()
    keys = ("rows", "repeated", "no_start_time", "no_start_station", "no_end_time", "bad_duration")
    return dict(zip(keys, row, strict=True))


def compare_official(daily: pd.DataFrame, official: pd.DataFrame) -> pd.DataFrame:
    ours = daily.groupby(daily["date"].str[:4].astype(int))["hires"].sum().rename("journeys")
    table = official.merge(ours, left_on="year", right_index=True)
    table["difference_pct"] = (100 * (table["journeys"] / table["hires"] - 1)).round(2)
    return table[["year", "hires", "journeys", "difference_pct"]]


def absent_days(daily: pd.DataFrame, last_day: date) -> list[str]:
    seen = set(daily["date"])
    days = ((FIRST_DAY + timedelta(n)) for n in range((last_day - FIRST_DAY).days + 1))
    return [str(d) for d in days if str(d) not in seen]


def outages(daily: pd.DataFrame) -> pd.DataFrame:
    """Days with under a tenth of the usual hires (the median of the four weeks around them)."""
    usual = daily["hires"].rolling(29, center=True, min_periods=15).median()
    return daily[daily["hires"] < OUTAGE_SHARE * usual][["date", "hires"]]


def problems(checks: dict[str, int], official: pd.DataFrame, absent: list[str]) -> list[str]:
    found = (
        [f"{len(absent)} day(s) with no hires at all: {', '.join(absent[:5])}"] if absent else []
    )
    for key in ("repeated", "no_start_time", "no_start_station"):
        if checks[key]:
            found.append(f"{checks[key]:,} rows: {key.replace('_', ' ')}")
    for row in official.itertuples():
        if abs(row.difference_pct) > MAX_DIFFERENCE:
            found.append(f"{row.year} is {row.difference_pct}% away from TfL's total")
    return found


def run(con: duckdb.DuckDBPyConnection, files: int, last_day: date) -> list[str]:
    daily = pd.read_csv(PROCESSED / "daily.csv")
    stations = pd.read_csv(PROCESSED / "stations.csv")
    checks = journey_checks(con)
    official = compare_official(daily, pd.read_csv(MANUAL / "official_annual_hires.csv"))
    absent = absent_days(daily, last_day)
    found = problems(checks, official, absent)
    located = stations.loc[stations["lat"].notna(), "hires"].sum() / stations["hires"].sum()

    lines = [
        "# Data coverage",
        "",
        "Written by `python data/fetch.py`. Don't edit it by hand.",
        "",
        f"- **Period:** {FIRST_DAY} to {last_day}, from {files} journey files.",
        f"- **Hires:** {daily['hires'].sum():,}.",
        f"- **Days with no data:** {len(absent)}.",
        f"- **Repeated journeys:** {checks['repeated']}.",
        f"- **Journeys with no recorded end:** {checks['no_end_time']:,}. They count as hires but"
        " not as arrivals.",
        f"- **Stations:** {len(stations)}, of which {stations['in_use'].sum()} had a hire in the"
        f" last four weeks. {located:.1%} of hires started at a station with a known location.",
        "",
        "## Against TfL's published totals",
        "",
        "| Year | TfL's total | Journey files | Difference |",
        "|---|---:|---:|---:|",
        *(
            f"| {r.year} | {r.hires:,} | {r.journeys:,} | {r.difference_pct:+.2f}% |"
            for r in official.itertuples()
        ),
        "",
        "## Days when the scheme was mostly down",
        "",
        "Under a tenth of the usual hires. These are outages, not a drop in demand, so forecasts"
        " should leave them out.",
        "",
        *(f"- {r.date}: {r.hires:,} hires" for r in outages(daily).itertuples()),
        "",
    ]
    (DATA / "COVERAGE.md").write_text("\n".join(lines))
    return found
