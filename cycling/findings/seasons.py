"""Chapter 7: the shape of a year, a week and a day."""

from __future__ import annotations

import bezel_charts as bc
import pandas as pd

from ..config import PROCESSED
from ..theme import options, palette
from .expected import days

MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]


def results() -> dict:
    hires = days()["hires"]
    grid = hires.groupby([hires.index.year, hires.index.month]).mean().unstack()
    full = grid.dropna()
    index = full.div(full.mean(axis=1), axis=0).mean() * 100

    hourly = pd.read_csv(PROCESSED / "hourly.csv")
    hourly["date"] = pd.to_datetime(hourly["hour"].str[:10])
    last = hourly["date"].max()
    recent = hourly[hourly["date"] > last - pd.DateOffset(years=1)]
    keys = [recent["date"].dt.day_of_week, recent["hour"].str[11:13].astype(int)]
    counts = recent.groupby("date").size().index.day_of_week.value_counts()
    week = recent.groupby(keys)["hires"].sum().unstack(fill_value=0)
    daily = pd.read_csv(PROCESSED / "daily.csv", index_col="date")
    december = daily["hires"]
    years = [y for y in grid.index if f"{y}-12-26" in december.index]
    christmas = pd.DataFrame(
        {day: [december[f"{y}-12-{day}"] for y in years] for day in ("24", "25", "26")}, index=years
    )
    return {
        "christmas": christmas,
        "christmas_minutes": daily.loc[
            [f"{years[-1]}-12-{d}" for d in ("24", "25")], "median_minutes"
        ],
        "grid": grid,
        "index": index,
        "week": week.div(counts.sort_index().to_numpy(), axis=0),
        "period": (recent["date"].min(), last),
    }


def charts(found: dict) -> dict:
    grid, week = found["grid"], found["week"].loc[:, 5:22]

    def years(mode: str):
        return bc.matrix(
            [[None if pd.isna(v) else round(v / 1000, 1) for v in row] for row in grid.to_numpy()],
            rows=[str(y) for y in grid.index],
            labels=MONTHS,
            heading="Average hires a day, thousands",
            color=palette(mode)[3],
            decimals=0,
            show_values=True,
            min=0,
            **options(mode),
        )

    def hours(mode: str):
        return bc.matrix(
            week.round(-1).to_numpy().tolist(),
            rows=DAYS,
            labels=[f"{h:02d}" for h in week.columns],
            heading="Average hires in each hour of the week, latest 12 months",
            color=palette(mode)[1],
            compact=True,
            min=0,
            **options(mode),
        )

    def christmas(mode: str):
        colours = palette(mode)
        three = found["christmas"]
        return bc.bars(
            {
                "Christmas Eve": three["24"].tolist(),
                "Christmas Day": three["25"].tolist(),
                "Boxing Day": three["26"].tolist(),
            },
            labels=[str(y) for y in three.index],
            color=[colours[4], colours[0], colours[3]],
            heading="Hires at Christmas",
            axis=True,
            highlight="none",
            height=230,
            **options(mode),
        )

    return {"c7-years": years, "c7-week": hours, "c7-christmas": christmas}
