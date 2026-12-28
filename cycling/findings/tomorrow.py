"""Chapter 8: can we predict tomorrow?

The forecasts are made by cycling/forecast.py, which needs every journey. This chapter only reads
the result tables, so it can be rebuilt without them.
"""

from __future__ import annotations

import bezel_charts as bc
import pandas as pd

from ..config import PROCESSED
from ..theme import PAPER, options, palette

NAMES = {
    "last_week": "Same hour last week",
    "four_weeks": "Average of the last four weeks",
    "model": "Our model",
}


def read(name: str) -> pd.DataFrame:
    return pd.read_csv(PROCESSED / f"forecast_{name}.csv")


def results() -> dict:
    summary = read("summary").set_index("method")
    situations = read("situations").set_index("days_like")
    stations, days, morning = read("stations"), read("days"), read("morning")
    chance = summary["chance_hour_error"].iloc[0]
    errors = summary["hour_error"]
    gap = errors["last_week"] - chance
    days["date"] = pd.to_datetime(days["date"])
    names = pd.read_csv(PROCESSED / "stations.csv").set_index("station_id")["name"]
    example = read("example")
    return {
        "summary": summary,
        "situations": situations,
        "gain_pct": 100 * (1 - situations["model"] / situations["four_weeks"]),
        "chance": chance,
        "gap_closed_pct": 100 * (errors["last_week"] - errors["model"]) / gap,
        "stations_beaten": int(
            (stations["model"] < stations[["last_week", "four_weeks"]].min(axis=1)).sum()
        ),
        "stations": len(stations),
        "days": days.set_index("date"),
        "morning": morning.drop(columns="date").mean(),
        "example": example,
        "example_name": names[example["station_id"].iloc[0]].rsplit(", ", 1)[0],
    }


def charts(found: dict) -> dict:
    summary, situations = found["summary"], found["situations"].iloc[1:]
    days, example = found["days"], found["example"]

    def accuracy(mode: str):
        colours = palette(mode)
        errors = [*(summary["hour_error"][m] for m in NAMES), found["chance"]]
        return bc.bars(
            [round(e, 2) for e in errors],
            labels=[*NAMES.values(), "Limit set by chance"],
            color=[colours[1], colours[4], colours[0], PAPER[mode]["quiet"]],
            heading="Average miss for one station in one hour, in bikes",
            decimals=2,
            horizontal=True,
            show_values=True,
            highlight="none",
            **options(mode),
        )

    def whole_days(mode: str):
        colours = palette(mode)
        winter = days.loc["2025-11-24":"2026-02-01"]
        return bc.line(
            {
                "Real hires": winter["actual"].round(-1).tolist(),
                "Our model": winter["model"].round(-1).tolist(),
                "Same day last week": winter["last_week"].round(-1).tolist(),
            },
            labels=[f"{d.day} {d:%b}" for d in winter.index],
            dates=[f"{d:%Y-%m-%d}" for d in winter.index],
            heading="Hires a day at the 100 stations, winter 2025 to 2026",
            color=[PAPER[mode]["fg"], colours[0], colours[1]],
            dash="solid,dashed,dotted",
            fill="none",
            zero=True,
            height=270,
            **options(mode),
        )

    def kinds_of_day(mode: str):
        colours = palette(mode)
        return bc.bars(
            {
                "Average of the last four weeks": situations["four_weeks"].round(2).tolist(),
                "Our model": situations["model"].round(2).tolist(),
            },
            labels=situations.index.tolist(),
            color=[colours[4], colours[0]],
            heading="Average miss by kind of day, in bikes",
            decimals=2,
            show_values=True,
            highlight="none",
            height=230,
            **options(mode),
        )

    def one_station(mode: str):
        colours = palette(mode)
        start = pd.Timestamp(example["hour"].iloc[0])
        return bc.line(
            {
                "Real hires": example["actual"].tolist(),
                "Our model": example["model"].round(1).tolist(),
            },
            labels=[f"{pd.Timestamp(h):%a %H:%M}" for h in example["hour"]],
            dates=[f"{pd.Timestamp(h):%Y-%m-%dT%H:%M}" for h in example["hour"]],
            straight=True,
            heading=f"{found['example_name']}, hour by hour, week of {start.day} {start:%B %Y}",
            color=[colours[4], colours[0]],
            dash="solid,dashed",
            zero=True,
            height=250,
            **options(mode),
        )

    return {
        "c8-accuracy": accuracy,
        "c8-winter": whole_days,
        "c8-kinds-of-day": kinds_of_day,
        "c8-one-station": one_station,
    }
