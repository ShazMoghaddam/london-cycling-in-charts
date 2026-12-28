"""Checks on the committed tables, so a bad rebuild can't be merged unnoticed."""

import pandas as pd
import pytest
import yaml

from cycling.config import MANUAL, PROCESSED, SOURCES_FILE
from cycling.stations import station_id


@pytest.fixture(scope="module")
def tables():
    return {path.stem: pd.read_csv(path) for path in PROCESSED.glob("*.csv")}


def test_every_table_has_a_source():
    listed = set(yaml.safe_load(SOURCES_FILE.read_text())["processed"])
    assert listed == {path.name for path in PROCESSED.iterdir() if path.name != ".DS_Store"}


def test_every_day_is_present_once(tables):
    days = pd.to_datetime(tables["daily"]["date"])
    assert days.is_unique
    assert len(days) == (days.max() - pd.Timestamp("2017-01-01")).days + 1


def test_hourly_and_daily_agree(tables):
    hourly = tables["hourly"]
    by_day = hourly.groupby(hourly["hour"].str[:10])["hires"].sum()
    assert by_day.to_dict() == tables["daily"].set_index("date")["hires"].to_dict()


def test_stations(tables):
    stations = tables["stations"]
    assert stations["station_id"].is_unique
    located = stations.dropna(subset=["lat"])
    assert located["lat"].between(51.4, 51.6).all()
    assert located["lon"].between(-0.3, 0.05).all()
    assert set(tables["station_monthly"]["station_id"]) <= set(stations["station_id"])


def test_ebikes_are_blank_until_they_were_recorded(tables):
    daily = tables["daily"]
    assert daily.loc[daily["date"] < "2022-09-12", "ebike_hires"].isna().all()
    assert daily.loc[daily["date"] >= "2022-09-12", "ebike_hires"].notna().all()


def test_every_station_link_leads_somewhere(tables):
    links = pd.read_csv(MANUAL / "station_links.csv", dtype=str)
    assert links["reason"].notna().all()
    assert set(links["same_as"].map(station_id)) <= set(tables["stations"]["station_id"])
