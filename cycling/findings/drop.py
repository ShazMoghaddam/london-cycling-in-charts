"""Chapter 3: the sudden drop in September 2022."""

from __future__ import annotations

import bezel_charts as bc
import numpy as np
import pandas as pd

from ..config import PROCESSED
from ..theme import PAPER, options, palette
from .expected import days, features, learn

BEFORE = ("2022-07-01", "2022-09-08")
AFTER = ("2023-07-01", "2023-09-08")
WEATHER = ("rain_", "temperature", "wind")


def by_clock(period: tuple[str, str]) -> pd.DataFrame:
    """Average hires in each hour, for weekdays and weekends."""
    hourly = pd.read_csv(PROCESSED / "hourly.csv")
    date = pd.to_datetime(hourly["hour"].str[:10])
    hourly = hourly.assign(
        clock=hourly["hour"].str[11:13].astype(int),
        kind=np.where(date.dt.day_of_week > 4, "weekend", "weekday"),
        date=date,
    )
    chosen = hourly[date.between(*period)]
    totals = chosen.groupby(["clock", "kind"])["hires"].sum().unstack(fill_value=0)
    return totals / chosen.groupby("kind")["date"].nunique()


def weather_part(table: pd.DataFrame) -> dict:
    """Split the fall from January to July 2022 to the same months of 2023 into weather and rest.

    TfL compared these months at the time and pointed to bad weather. For each month, this
    asks what 2023 would have been with 2022's weather.
    """
    x, weights = features(table), learn(table)
    columns = [c for c in x.columns if c.startswith(WEATHER)]
    effect = x[columns] @ weights[columns]
    keep = table.index.month <= 7
    month = [table.index[keep].year, table.index[keep].month]
    effect = effect[keep].groupby(month).mean().unstack(0)
    hires = table.loc[keep, "hires"].groupby(month).sum().unstack(0)
    same_weather = (hires[2023] * np.exp(effect[2022] - effect[2023])).sum()
    before, after = hires[2022].sum(), hires[2023].sum()
    return {
        "before": before,
        "weather": after - same_weather,
        "rest": same_weather - before,
        "after": after,
    }


def results() -> dict:
    table = days()
    monthly = table["hires"].resample("MS").mean()
    before, after = by_clock(BEFORE), by_clock(AFTER)
    totals = 100 * (after.sum() / before.sum() - 1)
    weekly = table["hires"].resample("W").mean()
    return {
        "monthly": monthly,
        "clock_pct": 100 * (after / before - 1),
        "weekday_pct": totals["weekday"],
        "weekend_pct": totals["weekend"],
        "split": weather_part(table),
        "week_before": weekly["2022-09-04"],
        "week_after": weekly["2022-09-18"],
        "aug_oct": {
            year: monthly[f"{year}-10-01"] / monthly[f"{year}-08-01"] - 1
            for year in range(2017, 2026)
        },
    }


def charts(found: dict) -> dict:
    monthly, clock, split = found["monthly"], found["clock_pct"], found["split"]

    def by_month(mode: str):
        return bc.line(
            monthly.round(-1).tolist(),
            labels=[f"{d:%b %Y}" for d in monthly.index],
            dates=[f"{d:%Y-%m-%d}" for d in monthly.index],
            heading="Average hires a day, by month",
            notes="Sep 2022:New prices and system",
            color=palette(mode)[4],
            zero=True,
            height=260,
            **options(mode),
        )

    def by_hour(mode: str):
        colours = palette(mode)
        return bc.line(
            {
                "Weekdays": clock["weekday"].round().tolist(),
                "Weekends": clock["weekend"].round().tolist(),
            },
            labels=[f"{h:02d}:00" for h in clock.index],
            heading="Change in hires by hour, summer 2022 to summer 2023",
            suffix="%",
            color=[colours[4], colours[1]],
            dash="solid,dashed",
            fill="none",
            max=0,
            min=-60,
            height=240,
            **options(mode),
        )

    def explained(mode: str):
        colours = palette(mode)
        thousand = {k: round(v / 1000) for k, v in split.items()}
        return bc.waterfall(
            {
                "Jan to Jul 2022": thousand["before"],
                "Worse weather": thousand["weather"],
                "Everything else": thousand["after"] - thousand["before"] - thousand["weather"],
                "Jan to Jul 2023": 0,
            },
            totals=["Jan to Jul 2022", "Jan to Jul 2023"],
            series=["Rise", "Fall", "Total"],
            heading="How much of the fall was the weather? Thousand hires",
            color=[colours[3], colours[0], PAPER[mode]["quiet"]],
            height=230,
            **options(mode),
        )

    return {"c3-by-month": by_month, "c3-by-hour": by_hour, "c3-weather": explained}
