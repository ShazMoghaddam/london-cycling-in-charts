"""Offline checks on the pipeline code, using small made-up files in each of TfL's layouts."""

from datetime import date, datetime

import duckdb
import pandas as pd
import pytest

from cycling import http
from cycling.audit import compare_official, problems
from cycling.journeys import UnknownLayout, convert, match_columns
from cycling.listing import missing_days, parse_listing, parse_name
from cycling.stations import resolve, station_id, tidy_name

OLD = (
    "Rental Id,Duration,Bike Id,End Date,EndStation Id,EndStation Name,"
    "Start Date,StartStation Id,StartStation Name\n"
)
NEW = (
    '"Number","Start date","Start station number","Start station","End date",'
    '"End station number","End station","Bike number","Bike model","Total duration",'
    '"Total duration (ms)"\n'
)


def converted(tmp_path, text):
    source = tmp_path / "file.csv"
    source.write_text(text)
    target = tmp_path / "file.parquet"
    con = duckdb.connect()
    counts = convert(source, target, con)
    rows = con.execute(f"select * from read_parquet('{target}')").df()
    return counts, rows.astype(object).where(rows.notna(), None).to_dict("records")


@pytest.mark.parametrize(
    ("name", "first", "last"),
    [
        ("60JourneyDataExtract31May2017-06Jun2017.csv", (2017, 5, 31), (2017, 6, 6)),
        ("116JourneyDataExtract27June2018-03July2018.csv", (2018, 6, 27), (2018, 7, 3)),
        ("50 Journey Data Extract 22Mar2017-28Mar2017.csv", (2017, 3, 22), (2017, 3, 28)),
        ("49JourneyDataExtract15Mar2017-21Mar2017.xlsx", (2017, 3, 15), (2017, 3, 21)),
    ],
)
def test_file_names(name, first, last):
    file = parse_name(name)
    assert (file.first_day, file.last_day) == (date(*first), date(*last))


def test_other_files_are_ignored():
    assert parse_name("cyclehireusagestats-2014.zip") is None


def test_listing_pages():
    xml = (
        '<ListBucketResult xmlns="http://s3.amazonaws.com/doc/2006-03-01/">'
        "<NextContinuationToken>abc</NextContinuationToken>"
        "<Contents><Key>usage-stats/a.csv</Key><Size>12</Size></Contents></ListBucketResult>"
    )
    assert parse_listing(xml) == ([("a.csv", 12)], "abc")


def test_missing_days_are_found():
    files = [
        parse_name("1JourneyDataExtract01Jan2017-03Jan2017.csv"),
        parse_name("2JourneyDataExtract05Jan2017-06Jan2017.csv"),
    ]
    assert missing_days(files) == [date(2017, 1, 4)]


def test_old_layout(tmp_path):
    counts, rows = converted(
        tmp_path, OLD + '1,840,9,01/02/2018 08:14,18,"B, Area",01/02/2018 08:00,39,"A , Area"\n'
    )
    assert counts["system"] == "old"
    assert rows[0]["start_time"] == datetime(2018, 2, 1, 8, 0)  # 1 February, not 2 January
    assert (rows[0]["start_number"], rows[0]["duration_s"], rows[0]["bike_type"]) == (
        "39",
        840,
        None,
    )


def test_old_layout_without_end_station_number(tmp_path):
    header = OLD.replace("EndStation Id,", "")
    _, rows = converted(
        tmp_path, header + '1,840,9,01/02/2018 08:14,"B, Area",01/02/2018 08:00,39,"A, Area"\n'
    )
    assert rows[0]["end_number"] is None
    assert rows[0]["end_name"] == "B, Area"


def test_new_layout_restores_leading_zeros(tmp_path):
    _, rows = converted(
        tmp_path,
        NEW + "1,2024-08-14 23:59,1207,A,15/08/2024 00:40,200233,B,5,PBSC_EBIKE,1m,60400\n",
    )
    assert (rows[0]["start_number"], rows[0]["end_number"]) == ("001207", "200233")
    assert (rows[0]["duration_s"], rows[0]["bike_type"]) == (60, "ebike")
    assert rows[0]["end_time"] == datetime(2024, 8, 15, 0, 40)


def test_unknown_layout_stops_the_run():
    with pytest.raises(UnknownLayout, match="Weather"):
        match_columns([*OLD.strip().split(","), "Weather"])


def test_station_names():
    assert tidy_name("Leonard Circus , Shoreditch_OLD") == "Leonard Circus, Shoreditch"
    assert station_id("Hardwick Street, Clerkenwell_old2") == "hardwick-street-clerkenwell"
    assert station_id("St. Luke's, Angel") == station_id("St Lukes , Angel")


def test_a_reused_number_stays_two_stations():
    found = pd.DataFrame(
        {
            "number": ["371", "371", "14", "9"],
            "corrected": ["King Edward Walk, Waterloo", "Brockwell Lido, Brixton", "Old, X", "Lab"],
        }
    )
    links = pd.DataFrame({"number": [""], "name": ["Old, X"], "same_as": ["New, X"]})
    ids = resolve(found, links, pd.DataFrame({"name": ["Lab"]}))["station_id"]
    assert ids[0] == "king-edward-walk-waterloo"
    assert ids[1] == "brockwell-lido-brixton"
    assert ids[2] == "new-x"  # a reviewed rename
    assert pd.isna(ids[3])  # not a public station


def test_audit_catches_a_short_year():
    daily = pd.DataFrame({"date": ["2019-01-01", "2019-01-02"], "hires": [50, 45]})
    table = compare_official(daily, pd.DataFrame({"year": [2019], "hires": [100]}))
    checks = {"repeated": 3, "no_start_time": 0, "no_start_station": 0}
    found = problems(checks, table, [])
    assert found == ["3 rows: repeated", "2019 is -5.0% away from TfL's total"]


def test_half_a_download_is_never_kept(tmp_path, monkeypatch):
    class Response:
        status_code = 200

        def __enter__(self):
            return self

        def __exit__(self, *_):
            pass

        def raise_for_status(self):
            pass

        def iter_content(self, _size):
            yield b"half"

    fetcher = http.Fetcher(min_interval=0, max_retries=1)
    monkeypatch.setattr(http.time, "sleep", lambda _s: None)
    monkeypatch.setattr(fetcher.session, "request", lambda *_a, **_k: Response())
    with pytest.raises(http.IncompleteDownload):
        fetcher.download("https://example.com/a.csv", tmp_path / "a.csv", expected_size=8)
    assert list(tmp_path.iterdir()) == []
