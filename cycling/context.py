"""What was going on around the hires: weather, bank holidays, strikes and cycle routes."""

from __future__ import annotations

import json
from datetime import date

import holidays
import pandas as pd
import requests

from .config import FIRST_DAY, MANUAL, OUTAGES, ROUTES_URL, WEATHER_PLACE, WEATHER_URL
from .http import Fetcher

# Open-Meteo's names, and ours. Rain and snow are totals for the hour before the time given.
WEATHER = {
    "temperature_2m": "temperature_c",
    "precipitation": "rain_mm",
    "snowfall": "snow_cm",
    "wind_speed_10m": "wind_kmh",
}


def fetch_weather(fetcher: Fetcher, last_day: date) -> pd.DataFrame:
    """Hourly weather for central London from the ERA5 reanalysis.

    ERA5 uses one weather model for the whole period, so a change over the years is the weather and
    not a better model. Times are requested in UTC because Open-Meteo ignores clock changes inside a
    long request, which would put summer an hour out.
    """
    params = WEATHER_PLACE | {
        "start_date": str(FIRST_DAY),
        "end_date": str(last_day),
        "hourly": ",".join(WEATHER),
        "models": "era5",
        "timezone": "GMT",
    }
    try:
        return tidy_weather(json.loads(fetcher.get_text(WEATHER_URL, params))["hourly"], last_day)
    except requests.HTTPError as error:
        if error.response is not None and error.response.status_code == 429:
            raise SystemExit("Open-Meteo's free limit is used up. Try again tomorrow.") from error
        raise


def tidy_weather(hourly: dict, last_day: date) -> pd.DataFrame:
    df = pd.DataFrame(hourly).rename(columns=WEATHER)
    utc = pd.to_datetime(df.pop("time"), utc=True)
    local = utc.dt.tz_convert("Europe/London")
    # Rain measured over the hour up to 09:00 fell while the clock said 08, so it belongs to 08.
    for column in ("rain_mm", "snow_cm"):
        df[column] = df[column].shift(-1)
    df.insert(0, "hour", local.dt.strftime("%Y-%m-%d %H:00"))
    df.insert(1, "hour_utc", utc.dt.strftime("%Y-%m-%d %H:00"))
    df = df[local.dt.date <= last_day]
    check_weather(df)
    return df.reset_index(drop=True)


def check_weather(df: pd.DataFrame) -> None:
    """Stop if hours are missing or a value couldn't happen in London."""
    if df.isna().any().any():
        raise ValueError(f"weather has gaps: {df.isna().sum().to_dict()}")
    if not (pd.to_datetime(df["hour_utc"]).diff().dropna() == pd.Timedelta(hours=1)).all():
        raise ValueError("weather hours are not continuous")
    limits = {"temperature_c": (-20, 45), "rain_mm": (0, 100), "wind_kmh": (0, 150)}
    for column, (low, high) in limits.items():
        if not df[column].between(low, high).all():
            raise ValueError(f"{column} is outside {low} to {high}")


def cycle_routes(fetcher: Fetcher) -> dict:
    """TfL's open cycle routes as GeoJSON, with only the fields a map needs."""
    source = json.loads(fetcher.get_text(ROUTES_URL))
    features = []
    for route in source["features"]:
        details = route["properties"]
        if details["Status"] != "Open" or not route["geometry"]:
            continue
        shape = route["geometry"]
        lines = shape["coordinates"]
        if shape["type"] == "LineString":
            lines = [lines]
        # Five decimal places is about a metre.
        lines = [[[round(p[0], 5), round(p[1], 5)] for p in line] for line in lines]
        features.append(
            {
                "type": "Feature",
                "properties": {
                    "label": details["Label"],
                    "name": details["Route_Name"],
                    "programme": details["Programme"],
                },
                "geometry": {"type": "MultiLineString", "coordinates": lines},
            }
        )
    features.sort(key=lambda f: (f["properties"]["label"] or "", str(f["geometry"])))
    return {"type": "FeatureCollection", "features": features}


def read_strikes() -> pd.DataFrame:
    return pd.read_csv(MANUAL / "strikes.csv", keep_default_na=False)


def calendar(strikes: pd.DataFrame, last_day: date) -> pd.DataFrame:
    """One row per day: bank holiday, strikes that went ahead, and days the hire scheme was down.

    A strike is "network" if it hit the whole Tube or the national railway, and "part" if it hit
    some lines or companies. Strikes we only know were announced are left out here, because many are
    called off.
    """
    days = pd.date_range(FIRST_DAY, last_day)
    england = holidays.country_holidays(
        "GB", subdiv="ENG", years=range(days[0].year, days[-1].year + 1)
    )
    out = pd.DataFrame({"date": days.strftime("%Y-%m-%d")})
    out["bank_holiday"] = [england.get(day.date(), "") for day in days]
    happened = strikes[strikes["outcome"] == "confirmed"]
    for mode in ("tube", "rail", "bus"):
        of_mode = happened[happened["mode"] == mode]
        # "network" sorts before "part", so the wider strike wins when a day has both.
        scope = of_mode.groupby("date")["scope"].min()
        out[f"{mode}_strike"] = out["date"].map(scope).astype(object).fillna("")
    out["scheme_down"] = out["date"].isin([str(day) for day in OUTAGES])
    return out
