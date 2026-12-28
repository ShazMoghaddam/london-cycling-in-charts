"""Chapter 5: rain and heat."""

from __future__ import annotations

import bezel_charts as bc
import numpy as np
import pandas as pd

from ..theme import options, palette
from .expected import RAIN_LABELS, days, learn, percent

TEMPERATURES = range(0, 33, 2)
REFERENCE = 10


def temperature_effect(weights: pd.Series, degrees: float) -> float:
    def level(t: float) -> float:
        return weights["temperature"] * t + weights["temperature_squared"] * t**2

    return percent(level(degrees) - level(REFERENCE))


def results() -> dict:
    table = days()
    weekend = table.index.day_of_week > 4
    all_days, weekdays, weekends = learn(table), learn(table[~weekend]), learn(table[weekend])
    rain = pd.DataFrame(
        {
            name: [percent(w[f"rain_{band}"]) for band in RAIN_LABELS[1:]]
            for name, w in (("all", all_days), ("weekday", weekdays), ("weekend", weekends))
        },
        index=RAIN_LABELS[1:],
    )
    bands = np.digitize(table["rain_mm"], [0.2, 1, 2.5, 5, 10])
    return {
        "rain": rain,
        "days_per_band": np.bincount(bands, minlength=6).tolist(),
        "temperature": pd.Series({t: temperature_effect(all_days, t) for t in TEMPERATURES}),
        "ten_degrees": {
            "weekday": temperature_effect(weekdays, 20),
            "weekend": temperature_effect(weekends, 20),
        },
        "wind_pct": percent(10 * all_days["wind"]),
        "hottest": table["temperature_c"].max(),
        "very_hot_days": int((table["temperature_c"] >= 28).sum()),
    }


def charts(found: dict) -> dict:
    rain, warmth = found["rain"], found["temperature"]

    def wet_days(mode: str):
        colours = palette(mode)
        return bc.bars(
            {
                "Weekdays": rain["weekday"].round().astype(int).tolist(),
                "Weekends": rain["weekend"].round().astype(int).tolist(),
            },
            labels=rain.index.tolist(),
            heading="Change in hires by daytime rain, against a dry day",
            suffix="%",
            color=[colours[4], colours[1]],
            show_values=True,
            height=230,
            **options(mode),
        )

    def warm_days(mode: str):
        return bc.line(
            warmth.round(1).tolist(),
            labels=[f"{t}°C" for t in warmth.index],
            heading=f"Change in hires by daytime temperature, against {REFERENCE}°C",
            suffix="%",
            decimals=0,
            color=palette(mode)[0],
            fill="none",
            goal=0,
            goal_label="Same as 10°C",
            height=240,
            **options(mode),
        )

    return {"c5-rain": wet_days, "c5-temperature": warm_days}
