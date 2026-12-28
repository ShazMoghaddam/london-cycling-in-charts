"""Offline checks on the weather, strikes, bank holidays, routes and closed station locations."""

import json
from datetime import date

import pandas as pd
import pytest

from cycling.config import MANUAL, PROCESSED
from cycling.context import calendar, cycle_routes, read_strikes, tidy_weather
from cycling.stations import add_closed_locations, remember_stations


def hours(start, count, **changes):
    times = pd.date_range(start, periods=count, freq="h").strftime("%Y-%m-%dT%H:%M")
    data = {
        "time": list(times),
        "temperature_2m": [10.0] * count,
        "precipitation": [0.0] * count,
        "snowfall": [0.0] * count,
        "wind_speed_10m": [12.0] * count,
    }
    return data | changes


def test_summer_weather_is_in_london_time():
    df = tidy_weather(hours("2022-07-19T00:00", 24), date(2022, 7, 19))
    assert df["hour"].iloc[0] == "2022-07-19 01:00"
    assert df["hour_utc"].iloc[0] == "2022-07-19 00:00"
    assert df["hour"].iloc[-1] == "2022-07-19 23:00"  # the first hour of 20 July is dropped


def test_rain_belongs_to_the_hour_it_fell_in():
    rain = [0.0] * 25
    rain[9] = 4.0  # measured over the hour up to 09:00
    df = tidy_weather(hours("2022-01-05T00:00", 25, precipitation=rain), date(2022, 1, 5))
    assert df.loc[df["rain_mm"] == 4, "hour"].tolist() == ["2022-01-05 08:00"]


def test_weather_gaps_stop_the_run():
    temps = [10.0] * 24
    temps[5] = None
    with pytest.raises(ValueError, match="gaps"):
        tidy_weather(hours("2022-07-19T00:00", 24, temperature_2m=temps), date(2022, 7, 19))


def test_only_strikes_that_happened_reach_the_calendar():
    strikes = pd.DataFrame(
        [
            ["2022-06-21", "tube", "part", "confirmed"],
            ["2022-06-21", "tube", "network", "confirmed"],
            ["2022-06-22", "tube", "network", "announced"],
        ],
        columns=["date", "mode", "scope", "outcome"],
    )
    days = calendar(strikes, date(2022, 9, 20)).set_index("date")
    assert days.loc["2022-06-21", "tube_strike"] == "network"
    assert days.loc["2022-06-22", "tube_strike"] == ""
    assert days.loc["2022-09-19", "bank_holiday"].startswith("State Funeral")
    assert days.loc["2022-09-10", "scheme_down"]


def test_strike_table_is_complete_and_sourced():
    strikes = read_strikes()
    assert not strikes.duplicated(["date", "mode", "who"]).any()
    assert set(strikes["mode"]) == {"tube", "rail", "bus"}
    assert set(strikes["scope"]) == {"network", "part"}
    assert set(strikes["outcome"]) == {"confirmed", "announced"}
    assert strikes["source"].str.startswith("https://").all()
    pd.to_datetime(strikes["date"], format="%Y-%m-%d")


def test_routes_keep_only_open_ones():
    line = {"type": "LineString", "coordinates": [[-0.1234567, 51.5, 0], [-0.12, 51.51, 0]]}

    class Fake:
        def get_text(self, _url):
            details = {"Label": "C1", "Route_Name": "Cycleway 1", "Programme": "Cycleways"}
            return json.dumps(
                {
                    "features": [
                        {"properties": details | {"Status": "Open"}, "geometry": line},
                        {"properties": details | {"Status": "Planned"}, "geometry": line},
                    ]
                }
            )

    features = cycle_routes(Fake())["features"]
    assert len(features) == 1
    assert features[0]["geometry"]["coordinates"] == [[[-0.12346, 51.5], [-0.12, 51.51]]]


def test_live_locations_are_never_overwritten():
    stations = pd.DataFrame(
        {"station_id": ["a-x", "b-x", "c-x"], "lat": [51.5, None, None], "lon": [-0.1, None, None]}
    ).assign(location_source=["TfL live feed", None, None])
    manual = pd.DataFrame(
        {"name": ["A, X", "B, X"], "lat": ["1", "51.6"], "lon": ["1", "-0.2"], "source": "FOI"}
    )
    out = add_closed_locations(stations, manual)
    assert out["lat"].iloc[0] == 51.5
    assert (out["lat"].iloc[1], out["location_source"].iloc[1]) == (51.6, "FOI")
    assert pd.isna(out["lat"].iloc[2])


def test_a_station_that_leaves_the_feed_keeps_its_location():
    live = pd.DataFrame({"station_id": ["a"], "lat": [51.5], "lon": [-0.1]})
    previous = pd.DataFrame(
        {
            "station_id": ["a", "b", "c"],
            "lat": [51.4, 51.6, 51.7],
            "lon": [-0.1, -0.2, -0.3],
            "location_source": ["TfL live feed", "TfL live feed", "FOI"],
        }
    )
    out = remember_stations(live, previous).set_index("station_id")
    assert out.loc["a", "lat"] == 51.5
    assert out.loc["b", "location_source"] == "TfL live feed, earlier"
    assert "c" not in out.index  # hand-made locations come from their own table


def test_every_located_closed_station_exists():
    names = set(pd.read_csv(PROCESSED / "stations.csv")["name"])
    assert set(pd.read_csv(MANUAL / "station_locations.csv")["name"]) <= names


def test_context_covers_the_same_days_as_the_hires():
    daily = pd.read_csv(PROCESSED / "daily.csv")["date"]
    assert pd.read_csv(PROCESSED / "calendar.csv")["date"].tolist() == daily.tolist()
    weather = pd.read_csv(PROCESSED / "weather_hourly.csv")
    assert weather["hour"].str[:10].drop_duplicates().tolist() == daily.tolist()
    # Parts of London passed 40C on 19 July 2022, by far the hottest day in this period.
    assert weather.loc[weather["temperature_c"].idxmax(), "hour"].startswith("2022-07-19")
