"""Turn TfL's journey files into one tidy format.

TfL has used seven header layouts since 2017. Columns are matched by name, never by position,
because some layouts differ only in column order. A header we don't recognise stops the run, so a
new layout can't slip through as wrong or empty columns.
"""

from __future__ import annotations

from pathlib import Path

import duckdb
import pandas as pd

# Our column: the names TfL has used for it.
COLUMNS = {
    "rental_id": ("Rental Id", "Number"),
    "start_time": ("Start Date", "Start date"),
    "end_time": ("End Date", "End date"),
    "start_number": ("StartStation Id", "Start Station Id", "Start station number"),
    "start_name": ("StartStation Name", "Start Station Name", "Start station"),
    "end_number": ("EndStation Id", "End Station Id", "End station number"),
    "end_name": ("EndStation Name", "End Station Name", "End station"),
    "bike_id": ("Bike Id", "Bike number"),
    "bike_model": ("Bike model",),
    "duration_s": ("Duration", "Duration_Seconds"),
    "duration_ms": ("Total duration (ms)",),
}
# Not in every layout. "Total duration" repeats the milliseconds as text, so it isn't used.
OPTIONAL = {"end_number", "bike_model", "duration_s", "duration_ms"}
IGNORED = {"Total duration"}

DATE_FORMATS = [
    "%d/%m/%Y %H:%M",
    "%d/%m/%Y %H:%M:%S",
    "%Y-%m-%d %H:%M",
    "%Y-%m-%d %H:%M:%S",
]


class UnknownLayout(ValueError):
    """A journey file has columns this code hasn't seen before."""


def match_columns(header: list[str]) -> dict[str, str]:
    """Map our column names to the ones in this file."""
    matched = {ours: name for ours, names in COLUMNS.items() for name in names if name in header}
    missing = set(COLUMNS) - OPTIONAL - set(matched)
    unknown = set(header) - set(matched.values()) - IGNORED
    if missing or unknown or not {"duration_s", "duration_ms"} & set(matched):
        raise UnknownLayout(f"missing {sorted(missing)}, not recognised {sorted(unknown)}")
    return matched


def station_number(column: str, system: str) -> str:
    """SQL for a station number.

    New-system numbers are six digits with leading zeros ("001023"). Some 2024 files lost the zeros,
    so they are put back.
    """
    text = f"nullif(trim({column}), '')"
    return f"lpad({text}, greatest(6, length({text}))::int, '0')" if system == "new" else text


def quoted(path: Path | str) -> str:
    """A path as a SQL string."""
    return "'" + str(path).replace("'", "''") + "'"


def excel_to_csv(source: Path) -> Path:
    sheet = pd.read_excel(source, sheet_name=0)
    for col in ("Start Date", "End Date"):
        sheet[col] = pd.to_datetime(sheet[col]).dt.strftime("%Y-%m-%d %H:%M")
    for col in sheet.select_dtypes("number"):
        sheet[col] = sheet[col].astype("Int64")
    target = source.with_suffix(".csv")
    sheet.to_csv(target, index=False)
    return target


def convert(source: Path, target: Path, con: duckdb.DuckDBPyConnection) -> dict:
    """Write one journey file as tidy Parquet and return the row counts for the audit."""
    if source.suffix == ".xlsx":
        csv = excel_to_csv(source)
        try:
            return convert(csv, target, con)
        finally:
            csv.unlink()

    con.execute(
        f"create or replace temp view raw as select * from read_csv({quoted(source)},"
        " all_varchar = true, header = true, delim = ',', quote = '\"', escape = '\"')"
    )
    names = match_columns([row[0] for row in con.execute("describe raw").fetchall()])
    system = "new" if "duration_ms" in names else "old"

    def col(ours: str) -> str:
        return f'"{names[ours]}"' if ours in names else "null::varchar"

    if system == "new":
        duration = f"round(try_cast({col('duration_ms')} as double) / 1000)"
    else:
        duration = f"try_cast({col('duration_s')} as double)"
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp = target.with_suffix(".part")
    con.execute(f"""
        copy (
            select
                try_cast({col("rental_id")} as bigint) as rental_id,
                try_strptime({col("start_time")}, {DATE_FORMATS}) as start_time,
                try_strptime({col("end_time")}, {DATE_FORMATS}) as end_time,
                {duration}::bigint as duration_s,
                '{system}' as system,
                {station_number(col("start_number"), system)} as start_number,
                trim({col("start_name")}) as start_name,
                {station_number(col("end_number"), system)} as end_number,
                trim({col("end_name")}) as end_name,
                try_cast({col("bike_id")} as bigint) as bike_id,
                case {col("bike_model")}
                    when 'CLASSIC' then 'classic' when 'PBSC_EBIKE' then 'ebike'
                    else lower({col("bike_model")}) end as bike_type
            from raw
            order by start_time
        ) to {quoted(tmp)} (format parquet, compression zstd)
    """)
    row = con.execute(f"""
        select count(*), count(*) filter (rental_id is null), count(*) filter (start_time is null),
               count(*) filter (start_number is null), count(*) filter (end_time is null)
        from read_parquet({quoted(tmp)})
    """).fetchone()
    tmp.replace(target)
    keys = ("rows", "no_rental_id", "no_start_time", "no_start_station", "no_end_time")
    return dict(zip(keys, row, strict=True)) | {"system": system}
