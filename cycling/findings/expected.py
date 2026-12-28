"""How many hires we'd expect on a day, given the season, the weekday and the weather.

Comparing a strike with the week before isn't fair if one was sunny and the other wet. This model
learns what a normal day looks like from every day without a strike, so each strike can be compared
with a normal day that had the same weather.

It is a linear regression on the log of daily hires, so effects are percentages. It uses:

- the month of that year, which takes in seasons, COVID and the long-term trend
- the day of the week, bank holidays and the days around Christmas
- daytime temperature (with a curve, as very hot days add less), rain and wind
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from ..config import PROCESSED

DAYTIME = (7, 21)
RAIN_BANDS = [-0.01, 0.2, 1, 2.5, 5, 10, np.inf]
RAIN_LABELS = [
    "under 0.2 mm",
    "0.2 to 1 mm",
    "1 to 2.5 mm",
    "2.5 to 5 mm",
    "5 to 10 mm",
    "over 10 mm",
]
STRIKES = ["tube_strike", "rail_strike", "bus_strike"]


def days() -> pd.DataFrame:
    """One row per day: hires, calendar and daytime weather. Days the scheme was down are left
    out."""
    daily = pd.read_csv(PROCESSED / "daily.csv", parse_dates=["date"])
    calendar = pd.read_csv(PROCESSED / "calendar.csv", parse_dates=["date"], keep_default_na=False)
    weather = pd.read_csv(PROCESSED / "weather_hourly.csv")
    weather = weather[weather["hour"].str[11:13].astype(int).between(*DAYTIME)]
    by_day = weather.groupby(pd.to_datetime(weather["hour"].str[:10]))
    daytime = pd.DataFrame(
        {
            "temperature_c": by_day["temperature_c"].mean(),
            "rain_mm": by_day["rain_mm"].sum(),
            "wind_kmh": by_day["wind_kmh"].mean(),
        }
    )
    out = daily.merge(calendar, on="date").merge(daytime, left_on="date", right_index=True)
    out["scheme_down"] = out["scheme_down"].astype(str).eq("True")
    return out[~out["scheme_down"]].set_index("date").sort_index()


def features(df: pd.DataFrame) -> pd.DataFrame:
    dates = df.index
    near_christmas = ((dates.month == 12) & (dates.day >= 23)) | (
        (dates.month == 1) & (dates.day <= 2)
    )
    rain = pd.cut(df["rain_mm"], RAIN_BANDS, labels=RAIN_LABELS, right=False)
    parts = [
        pd.get_dummies(pd.Series(dates.strftime("%Y-%m"), index=dates), prefix="month"),
        pd.get_dummies(pd.Series(dates.day_name(), index=dates), prefix="day").drop(
            columns="day_Monday", errors="ignore"
        ),
        pd.get_dummies(rain, prefix="rain").drop(columns=f"rain_{RAIN_LABELS[0]}"),
        pd.DataFrame(
            {
                "bank_holiday": df["bank_holiday"].ne(""),
                "christmas": near_christmas,
                "temperature": df["temperature_c"],
                "temperature_squared": df["temperature_c"] ** 2,
                "wind": df["wind_kmh"],
            }
        ),
    ]
    return pd.concat(parts, axis=1).astype(float)


def learn(df: pd.DataFrame) -> pd.Series:
    """The weight of each feature, learned from days without a strike."""
    x, normal = features(df), df[STRIKES].eq("").all(axis=1)
    x = x.loc[:, x[normal].any()]
    weights, *_ = np.linalg.lstsq(
        x[normal].to_numpy(), np.log(df.loc[normal, "hires"]).to_numpy(), rcond=None
    )
    return pd.Series(weights, index=x.columns)


def compare(df: pd.DataFrame) -> pd.DataFrame:
    """Add `expected` hires, and `gap`: the log difference between actual and expected.

    Strike days are never used to learn what is normal, or they would make themselves look normal.
    """
    x, y = features(df), np.log(df["hires"])
    normal = df[STRIKES].eq("").all(axis=1)
    weights = learn(df).reindex(x.columns, fill_value=0)
    out = df.copy()
    fitted = x.to_numpy() @ weights.to_numpy()
    out["expected"] = np.exp(fitted)
    out["gap"] = y - fitted
    out["normal"] = normal
    out.attrs["explained"] = 1 - out.loc[normal, "gap"].var() / y[normal].var()
    return out


def percent(gap: float) -> float:
    return 100 * (np.exp(gap) - 1)


def average_gap(table: pd.DataFrame, dates: pd.DatetimeIndex) -> dict:
    """The average effect on a set of days, with a range that allows for ordinary ups and downs.

    The range comes from moving the same set of days, a whole number of weeks at a time, to every
    other place in the data and measuring how far the average strays when nothing happened. Moving
    them together keeps the weekdays and any runs of days in a row, which a simple error bar misses.
    """
    middle = table.loc[dates, "gap"].mean()
    ordinary = table.loc[table["normal"], "gap"]
    first, span = table.index[0], (table.index[-1] - table.index[0]).days // 7 * 7
    offsets = (dates - first).days.to_numpy()
    moved = []
    for weeks in range(1, span // 7):
        at = first + pd.to_timedelta((offsets + 7 * weeks) % span, unit="D")
        gaps = ordinary.reindex(at).dropna()
        if len(gaps) >= 0.8 * len(dates):
            moved.append(gaps.mean())
    low, high = np.percentile(moved, [2.5, 97.5])
    return {
        "days": len(dates),
        "effect_pct": percent(middle),
        "low_pct": percent(middle - high),
        "high_pct": percent(middle - low),
    }
