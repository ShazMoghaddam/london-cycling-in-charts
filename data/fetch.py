"""Download, tidy and check every Santander Cycles journey since 2017.

Usage (from the repo root):

    python data/fetch.py                       # everything
    python data/fetch.py --only summaries      # rebuild the summary tables from local files
    python data/fetch.py --only weather        # the weather alone, without downloading journeys

The first run downloads about 13 GB from TfL, one file at a time. Each file is converted to Parquet
and then deleted, so the finished data takes about 1.5 GB. If it stops part way, run it again and it
carries on from the next file. No API keys are needed.

The full journey table stays in data/local/ (git-ignored). Summary tables go to data/processed/ and
are described in data/README.md. The forecasts take several minutes, as they train the model several
times. The city maps come from OpenStreetMap once and are kept in data/local/cities/. Delete them to
get newer ones. The audit writes data/COVERAGE.md, and the run fails if it finds a problem.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import date
from pathlib import Path

import duckdb
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from cycling import audit, cities, context, forecast, stations, summaries  # noqa: E402
from cycling.config import CITY_CENTRES, JOURNEYS, LOCAL, PROCESSED, RAW  # noqa: E402
from cycling.http import Fetcher  # noqa: E402
from cycling.journeys import convert  # noqa: E402
from cycling.listing import journey_files, missing_days  # noqa: E402

STEPS = ("journeys", "summaries", "routes", "calendar", "weather", "forecasts", "cities", "audit")


def log(msg: str) -> None:
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)


def write(df: pd.DataFrame, name: str) -> None:
    PROCESSED.mkdir(parents=True, exist_ok=True)
    df.to_csv(PROCESSED / name, index=False, lineterminator="\n")
    log(f"wrote data/processed/{name} ({len(df):,} rows)")


def converted_files() -> list[Path]:
    files = sorted(JOURNEYS.glob("*.parquet"))
    if not files:
        raise SystemExit("No local journeys yet. Run python data/fetch.py first.")
    return files


def last_day() -> date:
    """The last day covered, read from the name of the newest converted file."""
    return max(date.fromisoformat(path.stem.split("_")[1]) for path in converted_files())


def last_summary_day() -> date:
    """The last day in the committed summaries, so context can be rebuilt without the journeys."""
    return date.fromisoformat(pd.read_csv(PROCESSED / "daily.csv")["date"].max())


def step_journeys(con: duckdb.DuckDBPyConnection, fetcher: Fetcher) -> None:
    files = journey_files(fetcher)
    if gaps := missing_days(files):
        raise SystemExit(f"TfL's files don't cover {len(gaps)} day(s), starting {gaps[0]}.")
    waiting = [f for f in files if not (JOURNEYS / f"{f.stem}.parquet").exists()]
    log(f"{len(files)} journey files, {len(waiting)} to download")
    for n, file in enumerate(waiting, 1):
        raw = fetcher.download(file.url, RAW / file.name, file.size)
        counts = convert(raw, JOURNEYS / f"{file.stem}.parquet", con)
        raw.unlink()
        log(f"{n}/{len(waiting)} {file.name}: {counts['rows']:,} journeys")


def step_summaries(con: duckdb.DuckDBPyConnection, fetcher: Fetcher) -> None:
    end = last_day()
    lookup = stations.build_lookup(con)
    summaries.prepare(con, lookup, end)
    write(summaries.daily(con), "daily.csv")
    write(summaries.hourly(con), "hourly.csv")
    write(summaries.bikes_monthly(con), "bikes_monthly.csv")
    log(f"wrote data/local/station_hourly.parquet ({summaries.station_hourly(con):,} rows)")
    write(summaries.station_monthly(con, end), "station_monthly.csv")
    live = stations.live_stations(fetcher)
    if (PROCESSED / "stations.csv").exists():
        previous = pd.read_csv(
            PROCESSED / "stations.csv", dtype={"old_number": str, "new_number": str}
        )
        live = stations.remember_stations(live, previous)
    else:
        live["location_source"] = "TfL live feed"
    activity = summaries.station_activity(con)
    write(stations.station_table(lookup, live, activity, str(end)), "stations.csv")


def step_routes(_con: duckdb.DuckDBPyConnection, fetcher: Fetcher) -> None:
    routes = context.cycle_routes(fetcher)
    text = json.dumps(routes, separators=(",", ":"), ensure_ascii=False)
    (PROCESSED / "cycle_routes.geojson").write_text(text + "\n")
    log(f"wrote data/processed/cycle_routes.geojson ({len(routes['features'])} routes)")


def step_calendar(_con: duckdb.DuckDBPyConnection, _fetcher: Fetcher) -> None:
    write(context.calendar(context.read_strikes(), last_summary_day()), "calendar.csv")


def step_weather(_con: duckdb.DuckDBPyConnection, fetcher: Fetcher) -> None:
    write(context.fetch_weather(fetcher, last_summary_day()), "weather_hourly.csv")


def step_forecasts(con: duckdb.DuckDBPyConnection, _fetcher: Fetcher) -> None:
    if not summaries.STATION_HOURLY.exists():
        raise SystemExit("The forecasts need the full journeys. Run python data/fetch.py first.")
    for name, table in forecast.backtest(con, pd.Timestamp(last_summary_day()), log).items():
        write(table.round(4), f"{name}.csv")


def step_cities(_con: duckdb.DuckDBPyConnection, _fetcher: Fetcher) -> None:
    # The map server is free and often busy, so ask slowly and wait longer before trying again.
    fetcher = Fetcher(min_interval=10, max_retries=3, timeout=240, first_wait=30)
    for city in CITY_CENTRES:
        if not (cities.CITY_MAPS / f"{city.lower()}.json.gz").exists():
            log(f"downloading the map of {city}")
            cities.download(fetcher, city)
    write(cities.city_lanes(), "city_lanes.csv")
    text = json.dumps(cities.city_maps(), separators=(",", ":"))
    (PROCESSED / "city_maps.json").write_text(text + "\n")
    log(f"wrote data/processed/city_maps.json ({len(text) / 1e6:.1f} MB)")


def step_audit(con: duckdb.DuckDBPyConnection, _fetcher: Fetcher) -> None:
    found = audit.run(con, len(converted_files()), last_day())
    log("wrote data/COVERAGE.md")
    if found:
        raise SystemExit("The audit found problems:\n- " + "\n- ".join(found))
    log("the data passes every check")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--only", nargs="+", choices=STEPS, help="run only these steps")
    args = parser.parse_args()
    LOCAL.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect()
    # Leaves room for everything else on an 8 GB laptop; DuckDB uses the disk when it needs more.
    con.execute("set memory_limit = '4GB'")
    con.execute(f"set temp_directory = '{LOCAL / 'tmp'}'")
    fetcher = Fetcher()
    for step in args.only or STEPS:
        log(f"step: {step}")
        globals()[f"step_{step}"](con, fetcher)


if __name__ == "__main__":
    main()
