"""Count hires by day, hour, station and month from the full journey table."""

from __future__ import annotations

from datetime import date

import duckdb
import pandas as pd

from .config import FIRST_DAY, LOCAL, NEW_SYSTEM_START, STALE_NAMES
from .journeys import quoted
from .stations import ALL_JOURNEYS

STATION_HOURLY = LOCAL / "station_hourly.parquet"


def prepare(con: duckdb.DuckDBPyConnection, lookup: pd.DataFrame, last_day: date) -> None:
    """Create the view every summary reads: public station ids added, and only the days covered."""
    con.register("lookup_frame", lookup)
    con.execute("create or replace temp table lookup as select * from lookup_frame")
    first, last = STALE_NAMES

    def match(end: str) -> str:
        return f"""
            left join lookup {end}s on {end}s.system = j.system
                and {end}s.number is not distinct from j.{end}_number
                and {end}s.name = j.{end}_name
                and {end}s.stale_weeks = (j.start_time::date between '{first}' and '{last}')"""

    con.execute(f"""
        create or replace temp view hires as
        select j.rental_id, j.start_time, j.end_time, j.duration_s, j.bike_type,
               j.bike_id, starts.station_id as start_station, ends.station_id as end_station
        from {ALL_JOURNEYS} j {match("start")} {match("end")}
        where j.start_time >= '{FIRST_DAY}' and j.start_time < date '{last_day}' + 1
    """)


def daily(con: duckdb.DuckDBPyConnection) -> pd.DataFrame:
    """Hires each day. E-bike hires are blank before TfL started recording the bike type."""
    return con.execute(f"""
        select start_time::date::varchar as date, count(*) as hires,
               case when start_time::date >= '{NEW_SYSTEM_START}'
                   then count(*) filter (bike_type = 'ebike') end as ebike_hires,
               round(median(duration_s) filter (duration_s > 0) / 60, 1) as median_minutes
        from hires group by start_time::date order by 1
    """).df()


def hourly(con: duckdb.DuckDBPyConnection) -> pd.DataFrame:
    """Hires in every hour across London. Hours with no hires are left out."""
    return con.execute("""
        select strftime(date_trunc('hour', start_time), '%Y-%m-%d %H:00') as hour,
               count(*) as hires
        from hires group by 1 order by 1
    """).df()


def station_hourly(con: duckdb.DuckDBPyConnection) -> int:
    """Hires and arrivals by station and hour, kept locally for the forecasts (too big for Git)."""
    con.execute(f"""
        copy (
            select station_id, hour, sum(out)::int as hires, sum(back)::int as arrivals from (
                select start_station as station_id, date_trunc('hour', start_time) as hour,
                       count(*) as out, 0 as back
                from hires where start_station is not null group by 1, 2
                union all
                select end_station, date_trunc('hour', end_time), 0, count(*)
                from hires where end_station is not null and end_time is not null group by 1, 2
            ) group by 1, 2 order by 1, 2
        ) to {quoted(STATION_HOURLY)} (format parquet, compression zstd)
    """)
    source = f"read_parquet({quoted(STATION_HOURLY)})"
    return con.execute(f"select count(*) from {source}").fetchone()[0]


def station_monthly(con: duckdb.DuckDBPyConnection, last_day: date) -> pd.DataFrame:
    return con.execute(f"""
        select station_id, strftime(hour, '%Y-%m') as month,
               sum(hires)::int as hires, sum(arrivals)::int as arrivals
        from read_parquet({quoted(STATION_HOURLY)})
        where hour < date '{last_day}' + 1
        group by 1, 2 order by 1, 2
    """).df()


def bikes_monthly(con: duckdb.DuckDBPyConnection) -> pd.DataFrame:
    """Hires, bikes used and typical trip by bike type, from the first full month recorded."""
    return con.execute(f"""
        select strftime(start_time, '%Y-%m') as month, bike_type, count(*) as hires,
               count(distinct bike_id) as bikes_used,
               round(median(duration_s) filter (duration_s >= 60) / 60, 1) as median_minutes
        from hires
        where start_time >= date_trunc('month', date '{NEW_SYSTEM_START}') + interval 1 month
        group by 1, 2 order by 1, 2
    """).df()


def station_activity(con: duckdb.DuckDBPyConnection) -> pd.DataFrame:
    return con.execute(f"""
        select station_id, min(hour) filter (hires > 0)::date::varchar as first_hire,
               max(hour) filter (hires > 0)::date::varchar as last_hire,
               sum(hires)::int as hires, sum(arrivals)::int as arrivals
        from read_parquet({quoted(STATION_HOURLY)}) group by 1
    """).df()
