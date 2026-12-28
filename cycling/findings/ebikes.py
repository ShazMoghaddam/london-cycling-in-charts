"""Chapter 6: the rise of the e-bike."""

from __future__ import annotations

import bezel_charts as bc
import pandas as pd

from ..config import PROCESSED
from ..theme import options, palette


def results() -> dict:
    monthly = pd.read_csv(PROCESSED / "bikes_monthly.csv")
    wide = monthly.pivot(index="month", columns="bike_type")
    length = pd.PeriodIndex(wide.index, freq="M").days_in_month
    hires, bikes = wide["hires"], wide["bikes_used"]
    last_year = wide.iloc[-12:]
    return {
        "months": wide.index.tolist(),
        "hires": hires,
        "bikes": bikes["ebike"],
        "share": 100 * hires["ebike"] / hires.sum(axis=1),
        "per_bike": hires.div(bikes).div(length, axis=0),
        "per_bike_year": {
            kind: float(
                last_year["hires"][kind].sum()
                / (last_year["bikes_used"][kind] * length[-12:]).sum()
            )
            for kind in ("ebike", "classic")
        },
        "minutes": last_year["median_minutes"].median(),
        "classic_change_pct": 100
        * (hires["classic"].iloc[-12:].sum() / hires["classic"].iloc[-24:-12].sum() - 1),
        "ebike_change_pct": 100
        * (hires["ebike"].iloc[-12:].sum() / hires["ebike"].iloc[-24:-12].sum() - 1),
    }


def charts(found: dict) -> dict:
    labels = [f"{pd.Period(m, 'M'):%b %Y}" for m in found["months"]]

    def fleet_and_share(mode: str):
        colours = palette(mode)
        return bc.combo(
            bars=found["bikes"].tolist(),
            line=found["share"].round(1).tolist(),
            series=["E-bikes used"],
            line_series=["Share of all hires"],
            labels=labels,
            line_suffix="%",
            line_zero=True,
            color=[colours[3], colours[0]],
            heading="E-bikes in use, and their share of hires",
            height=250,
            **options(mode),
        )

    def by_type(mode: str):
        colours = palette(mode)
        return bc.area(
            {
                "Classic bikes": found["hires"]["classic"].tolist(),
                "E-bikes": found["hires"]["ebike"].tolist(),
            },
            labels=labels,
            dates=[f"{m}-01" for m in found["months"]],
            stacked=True,
            color=[colours[4], colours[3]],
            heading="Hires each month by type of bike",
            height=240,
            **options(mode),
        )

    return {"c6-fleet-and-share": fleet_and_share, "c6-by-type": by_type}
