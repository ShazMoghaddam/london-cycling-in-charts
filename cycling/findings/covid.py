"""Chapter 4: how COVID changed when London cycled."""

from __future__ import annotations

import bezel_charts as bc
import pandas as pd

from ..config import PROCESSED
from ..theme import options, palette

YEARS = [2019, 2020, 2021, 2022, 2023, 2024, 2025]
LOCKDOWN = "2020-03-23"
# The first lockdown's first full weeks, against the same weeks a year earlier.
FIRST_WEEKS = ("03-24", "04-20")


def results() -> dict:
    daily = pd.read_csv(PROCESSED / "daily.csv", parse_dates=["date"]).set_index("date")
    hourly = pd.read_csv(PROCESSED / "hourly.csv")
    hourly["date"] = pd.to_datetime(hourly["hour"].str[:10])
    hourly["clock"] = hourly["hour"].str[11:13].astype(int)
    # For 2020, only the days after lockdown began.
    keep = hourly["date"].dt.year.isin(YEARS) & ~hourly["date"].between("2020-01-01", LOCKDOWN)
    hourly = hourly[keep].assign(year=hourly["date"].dt.year)
    weekday = hourly["date"].dt.day_of_week < 5
    clock = hourly[weekday].pivot_table(
        index="year", columns="clock", values="hires", aggfunc="sum"
    )
    total = hourly.groupby("year")["hires"].sum()
    weekend = hourly[~weekday].groupby("year")["hires"].sum() / total
    minutes = daily.groupby(daily.index.year)["median_minutes"].median()
    first = {
        year: daily.loc[f"{year}-{FIRST_WEEKS[0]}" : f"{year}-{FIRST_WEEKS[1]}", "hires"].mean()
        for year in (2019, 2020)
    }
    return {
        "clock_share": clock.div(clock.sum(axis=1), axis=0) * 100,
        "weekend_share": 100 * weekend,
        "minutes": minutes.loc[YEARS],
        "weekly": daily["hires"].resample("W").mean(),
        "record_day": daily["hires"].idxmax(),
        "record": daily["hires"].max(),
        "first_weeks_pct": 100 * (first[2020] / first[2019] - 1),
        "summer_pct": 100
        * (
            daily.loc["2020-05-01":"2020-08-31", "hires"].mean()
            / daily.loc["2019-05-01":"2019-08-31", "hires"].mean()
            - 1
        ),
        "top_ten_2020": int((daily["hires"].nlargest(10).index.year == 2020).sum()),
    }


def charts(found: dict) -> dict:
    share, weekly = found["clock_share"], found["weekly"]
    shown = share.loc[:, 5:22]

    def clock(mode: str):
        return bc.matrix(
            shown.round(1).to_numpy().tolist(),
            rows=[str(y) for y in shown.index],
            labels=[f"{h:02d}" for h in shown.columns],
            heading="Share of weekday hires in each hour, %",
            color=palette(mode)[2],
            decimals=1,
            show_values=True,
            min=0,
            **options(mode),
        )

    def weeks(mode: str):
        by_year = {
            str(year): [
                None if pd.isna(v) else round(v, -1)
                for v in weekly[weekly.index.year == year].iloc[:52]
            ]
            for year in (2020, 2019)
        }
        colours = palette(mode)
        return bc.line(
            by_year,
            labels=[f"{d.day} {d:%b}" for d in weekly[weekly.index.year == 2020].index[:52]],
            heading="Average hires a day in each week, 2020 against 2019",
            notes="29 Mar:First lockdown",
            color=[colours[2], colours[1]],
            dash="solid,dashed",
            zero=True,
            height=250,
            **options(mode),
        )

    return {"c4-weeks": weeks, "c4-clock": clock}
