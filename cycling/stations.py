"""Give every station one identity across both of TfL's hire systems.

Station numbers can't do this alone. The numbering changed in September 2022, and TfL also reuses a
number when a station closes: number 371 was King Edward Walk in Waterloo and is now Brockwell Lido
in Brixton. So a station is identified by its name, with three corrections:

1. For six weeks in late 2020 some names are out of date (see STALE_NAMES in config.py). They are
   replaced with the name the same number had just afterwards.
2. Suffixes TfL adds to replaced equipment ("_OLD") are removed.
3. Renames are joined using data/manual/station_links.csv, where every link has a reason.
"""

from __future__ import annotations

import json
import re

import duckdb
import pandas as pd

from .config import JOURNEYS, MANUAL, STALE_NAMES, STATIONS_URL
from .http import Fetcher

ALL_JOURNEYS = f"read_parquet('{JOURNEYS}/*.parquet')"


def tidy_name(name: str) -> str:
    """The name as shown to readers: no "_OLD" suffix, no stray spaces."""
    name = re.sub(r"_old\d*$", "", name.strip(), flags=re.IGNORECASE)
    return re.sub(r"\s+", " ", re.sub(r"\s+,", ",", name)).strip()


def station_id(name: str) -> str:
    """A readable, stable key: "Bath Street, St. Luke's" becomes "bath-street-st-lukes"."""
    return re.sub(r"[^a-z0-9]+", "-", re.sub(r"['’.]", "", tidy_name(name).lower())).strip("-")


def live_stations(fetcher: Fetcher) -> pd.DataFrame:
    """TfL's live list of open stations, with both of their numbers and their location."""
    rows = []
    for point in json.loads(fetcher.get_text(STATIONS_URL)):
        extra = {p["key"]: p["value"] for p in point["additionalProperties"]}
        rows.append(
            {
                "station_id": station_id(point["commonName"]),
                "name": tidy_name(point["commonName"]),
                "old_number": point["id"].removeprefix("BikePoints_"),
                "new_number": extra["TerminalName"],
                "lat": round(point["lat"], 6),
                "lon": round(point["lon"], 6),
                "docks": int(extra["NbDocks"]),
            }
        )
    return pd.DataFrame(rows)


def labels(con: duckdb.DuckDBPyConnection) -> pd.DataFrame:
    """Every distinct system, number and name in the journeys, corrected for the stale weeks."""
    first, last = STALE_NAMES
    return con.execute(f"""
        with ends as (
            select system, start_number as number, start_name as name, start_time::date as day
            from {ALL_JOURNEYS}
            union all
            select system, end_number, end_name, start_time::date from {ALL_JOURNEYS}
            where end_name is not null
        ),
        after as (  -- each number's usual name in the eight weeks after the stale names
            select number, mode(name) as name from ends
            where day > '{last}' and day <= date '{last}' + 56 group by number
        )
        select ends.system, ends.number, ends.name,
               ends.day between '{first}' and '{last}' as stale_weeks,
               coalesce(case when ends.day between '{first}' and '{last}' then after.name end,
                        ends.name) as corrected
        from ends left join after using (number)
        group by all
    """).df()


def resolve(found: pd.DataFrame, links: pd.DataFrame, not_public: pd.DataFrame) -> pd.DataFrame:
    """Add station_id and name to every label. Labels that aren't public stations get no id."""
    by_name: dict[str, str] = {}
    by_number: dict[tuple[str, str], str] = {}
    for link in links.itertuples():
        if link.number:
            by_number[(link.number, station_id(link.name))] = link.same_as
        else:
            by_name[station_id(link.name)] = link.same_as
    hidden = set(not_public["name"].map(station_id))

    def look_up(row) -> tuple[str | None, str]:
        key = station_id(row.corrected)
        name = by_number.get((row.number, key)) or by_name.get(key) or tidy_name(row.corrected)
        return (None if key in hidden else station_id(name)), name

    out = found.copy()
    out[["station_id", "station"]] = [look_up(row) for row in out.itertuples()]
    return out


def read_manual(name: str) -> pd.DataFrame:
    return pd.read_csv(MANUAL / name, dtype=str, keep_default_na=False)


def build_lookup(con: duckdb.DuckDBPyConnection) -> pd.DataFrame:
    return resolve(labels(con), read_manual("station_links.csv"), read_manual("not_public.csv"))


def remember_stations(live: pd.DataFrame, previous: pd.DataFrame) -> pd.DataFrame:
    """Add stations the live feed used to list, from the last stations.csv.

    A station leaves the feed as soon as it closes, even for a few days. Without this, a rebuild on
    the wrong day would lose its location.
    """
    live = live.assign(location_source="TfL live feed")
    # Tables made before location_source existed only had locations from the feed.
    source = previous.get("location_source", pd.Series("TfL live feed", index=previous.index))
    from_feed = previous["lat"].notna() & source.fillna("").str.startswith("TfL live feed")
    gone = previous[from_feed & ~previous["station_id"].isin(live["station_id"])]
    gone = gone.assign(location_source="TfL live feed, earlier")
    return pd.concat([live, gone[live.columns]], ignore_index=True)


def add_closed_locations(stations: pd.DataFrame, manual: pd.DataFrame) -> pd.DataFrame:
    """Fill in locations for stations the feed never listed, and say where each came from."""
    out = stations.copy()
    out["location_source"] = out["location_source"].astype(object)
    known = manual.assign(station_id=manual["name"].map(station_id)).set_index("station_id")
    gaps = out["lat"].isna() & out["station_id"].isin(known.index)
    ids = out.loc[gaps, "station_id"]
    for column in ("lat", "lon"):
        out.loc[gaps, column] = ids.map(known[column].astype(float))
    out.loc[gaps, "location_source"] = ids.map(known["source"])
    return out


def station_table(
    lookup: pd.DataFrame, live: pd.DataFrame, activity: pd.DataFrame, last_day: str
) -> pd.DataFrame:
    """One row per public station: its name, numbers, location, dates and total use."""
    names = lookup.dropna(subset=["station_id"]).groupby("station_id")["station"].first()
    out = activity.merge(names.rename("name"), on="station_id")
    out = out.merge(live.drop(columns="name"), on="station_id", how="left")
    out = add_closed_locations(out, read_manual("station_locations.csv"))
    out["area"] = out["name"].str.rsplit(", ", n=1).str[-1]
    recent = pd.Timestamp(last_day) - pd.Timedelta(days=28)
    out["in_use"] = pd.to_datetime(out["last_hire"]) >= recent
    out["docks"] = out["docks"].astype("Int64")
    columns = ["station_id", "name", "area", "in_use", "old_number", "new_number"]
    columns += [
        "lat",
        "lon",
        "location_source",
        "docks",
        "first_hire",
        "last_hire",
        "hires",
        "arrivals",
    ]
    return out[columns].sort_values("station_id", ignore_index=True)
