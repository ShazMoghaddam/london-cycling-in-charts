"""Forecast tomorrow's hires and arrivals, hour by hour, at the 100 busiest stations.

The forecast for a day only uses what is known the evening before: past hires up to and including
the day before, the calendar, and the weather. The weather is what really happened, standing in for
a good forecast, so the model is also scored without any weather to show how much that matters.

How the test is kept fair:

- The stations are the busiest of the year *before* the test year.
- The model's settings are chosen on that earlier year too (see SETTINGS and `choose`).
- The test year is never used to train or to choose. Every method is scored on the same hours.

Training starts after TfL's September 2022 changes, because demand before them was different.
"""

from __future__ import annotations

from dataclasses import dataclass

import duckdb
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor

from .config import PROCESSED
from .journeys import quoted
from .summaries import STATION_HOURLY

STATIONS = 100
START = pd.Timestamp("2022-10-01")
TEST_MONTHS = 12
WARM_UP = 28  # days of history the features need
MORNING = slice(7, 10)
WEATHER = ("temperature", "rain", "wind", "rain_today")
TARGETS = ("hires", "arrivals")

# Tried on the year before the test year, simplest first.
SETTINGS = {
    "small": {"max_iter": 200, "learning_rate": 0.1, "max_leaf_nodes": 31},
    "medium": {"max_iter": 400, "learning_rate": 0.08, "max_leaf_nodes": 63},
    "large": {"max_iter": 800, "learning_rate": 0.05, "max_leaf_nodes": 63},
}


@dataclass
class Demand:
    """Counts as day x hour x station, with the calendar and weather for the same days."""

    stations: list[str]
    dates: pd.DatetimeIndex
    counts: dict[str, np.ndarray]
    calendar: pd.DataFrame
    weather: np.ndarray  # day x hour x (temperature, rain, wind)

    @property
    def open(self) -> np.ndarray:
        """Day x station: whether the station was in use. Closed days and outages aren't scored."""
        used = sum(c.sum(axis=1) for c in self.counts.values()) > 0
        return used & ~self.down[:, None]

    @property
    def down(self) -> np.ndarray:
        """Days when almost nobody could hire a bike anywhere (see OUTAGES in config.py)."""
        return self.calendar["scheme_down"].astype(str).eq("True").to_numpy()


def load(con: duckdb.DuckDBPyConnection, last_day: pd.Timestamp) -> tuple[Demand, pd.Timestamp]:
    """The demand to forecast, and the first day of the test year."""
    test = last_day + pd.Timedelta(days=1) - pd.DateOffset(months=TEST_MONTHS)
    before = test - pd.DateOffset(months=12)
    source = f"read_parquet({quoted(STATION_HOURLY)})"
    stations = con.execute(f"""
        select station_id from {source}
        where hour >= '{before}' and hour < '{test}'
        group by 1 having count(distinct date_trunc('month', hour)) = 12
        order by sum(hires) desc, station_id limit {STATIONS}
    """).df()["station_id"]
    rows = con.execute(
        f"""select station_id, hour, hires, arrivals from {source}
            where hour >= '{START}' and hour < date '{last_day.date()}' + 1
              and station_id in (select unnest(?))""",
        [stations.tolist()],
    ).df()
    dates = pd.date_range(START, last_day)
    hours = pd.date_range(START, last_day + pd.Timedelta(hours=23), freq="h")
    counts = {
        name: rows.pivot(index="hour", columns="station_id", values=name)
        .reindex(index=hours, columns=stations)
        .fillna(0)
        .to_numpy(np.float32)
        .reshape(len(dates), 24, len(stations))
        for name in TARGETS
    }
    calendar = pd.read_csv(PROCESSED / "calendar.csv", parse_dates=["date"], keep_default_na=False)
    weather = pd.read_csv(PROCESSED / "weather_hourly.csv").drop_duplicates("hour")
    # When the clocks go forward an hour doesn't exist, so it takes the one before.
    weather = weather.set_index("hour").reindex(hours.strftime("%Y-%m-%d %H:00")).ffill()
    columns = ["temperature_c", "rain_mm", "wind_kmh"]
    return (
        Demand(
            stations=stations.tolist(),
            dates=dates,
            counts=counts,
            calendar=calendar.set_index("date").reindex(dates),
            weather=weather[columns].to_numpy(np.float32).reshape(len(dates), 24, 3),
        ),
        test,
    )


def days_ago(counts: np.ndarray, days: int) -> np.ndarray:
    empty = np.full((days, *counts.shape[1:]), np.nan, np.float32)
    return np.concatenate([empty, counts[:-days]])


def baselines(counts: np.ndarray) -> dict[str, np.ndarray]:
    """Two forecasts anyone could make without a model."""
    weeks = np.stack([days_ago(counts, 7 * week) for week in (1, 2, 3, 4)])
    return {"last_week": weeks[0], "four_weeks": weeks.mean(axis=0)}


def features(demand: Demand, target: str) -> dict[str, np.ndarray]:
    """What the model sees, each as day x hour x station."""
    counts, dates, calendar = demand.counts[target], demand.dates, demand.calendar
    shape = counts.shape

    def per_day(values) -> np.ndarray:
        return np.broadcast_to(np.asarray(values, np.float32)[:, None, None], shape)

    def recent(days: int) -> np.ndarray:
        """Average hires a day over the last few days, for each station."""
        totals = pd.DataFrame(counts.sum(axis=1)).shift(1).rolling(days).mean()
        return np.broadcast_to(totals.to_numpy(np.float32)[:, None, :], shape)

    near_christmas = ((dates.month == 12) & (dates.day >= 23)) | (
        (dates.month == 1) & (dates.day <= 2)
    )
    out = {
        **baselines(counts),
        "yesterday": days_ago(counts, 1),
        "recent_week": recent(7),
        "recent_month": recent(28),
        "hour": np.broadcast_to(np.arange(24, dtype=np.float32)[None, :, None], shape),
        "station": np.broadcast_to(np.arange(shape[2], dtype=np.float32)[None, None, :], shape),
        "day_of_week": per_day(dates.day_of_week),
        "day_of_year": per_day(dates.day_of_year),
        "bank_holiday": per_day(calendar["bank_holiday"].ne("")),
        "christmas": per_day(near_christmas),
        "tube_strike": per_day(calendar["tube_strike"].map({"": 0, "part": 1, "network": 2})),
        "rain_today": per_day(demand.weather[:, 7:22, 1].sum(axis=1)),
    }
    for position, name in enumerate(("temperature", "rain", "wind")):
        out[name] = np.broadcast_to(demand.weather[:, :, position : position + 1], shape)
    return out


def predict(
    demand: Demand,
    target: str,
    train: np.ndarray,
    test: np.ndarray,
    settings: dict,
    leave_out: tuple[str, ...] = (),
) -> np.ndarray:
    """Train on the days in `train` and forecast the days in `test` (both true/false by day)."""
    seen = {k: v for k, v in features(demand, target).items() if k not in leave_out}
    is_open = np.broadcast_to(demand.open[:, None, :], demand.counts[target].shape)
    names = list(seen)

    def table(days: np.ndarray) -> np.ndarray:
        return np.column_stack([seen[name][days].ravel() for name in names])

    usable = is_open[train].ravel()
    # Poisson loss suits counts: it never predicts below zero and expects busy hours to vary more.
    model = HistGradientBoostingRegressor(
        loss="poisson",
        min_samples_leaf=200,
        l2_regularization=1.0,
        categorical_features=[names.index("station")],
        early_stopping=False,
        random_state=0,
        **settings,
    )
    model.fit(table(train)[usable], demand.counts[target][train].ravel()[usable])
    return model.predict(table(test)).reshape(-1, *demand.counts[target].shape[1:])


def error(actual: np.ndarray, forecast: np.ndarray, scored: np.ndarray) -> float:
    """Mean absolute error: how many bikes the forecast misses by, on average."""
    return float(np.abs(actual - forecast)[scored].mean())


def chance_error(rate: np.ndarray) -> float:
    """The average miss of a perfect forecast, if people turn up independently.

    Even knowing the true average rate for an hour, the count still varies by chance. This is the
    mean absolute deviation of a Poisson count, using the model's forecast as the true rate.
    """
    rate = np.clip(rate, 1e-9, None).astype(float)
    whole = np.floor(rate)
    log_factorial = np.concatenate([[0], np.cumsum(np.log(np.arange(1, whole.max() + 1)))])
    chance = np.exp(whole * np.log(rate) - rate - log_factorial[whole.astype(int)])
    return float((2 * rate * chance).mean())


def choose(demand: Demand, test: pd.Timestamp, log=print) -> tuple[str, pd.DataFrame]:
    """Pick the settings on the year before the test year. The test year isn't touched."""
    start = test - pd.DateOffset(months=12)
    train = (demand.dates < start) & (np.arange(len(demand.dates)) >= WARM_UP)
    check = (demand.dates >= start) & (demand.dates < test)
    actual = demand.counts["hires"][check]
    scored = np.broadcast_to(demand.open[check][:, None, :], actual.shape)
    rows = []
    for name, settings in SETTINGS.items():
        forecast = predict(demand, "hires", train, check, settings)
        rows.append({"settings": name, "error": error(actual, forecast, scored)})
        log(f"settings {name}: {rows[-1]['error']:.4f} bikes")
    tried = pd.DataFrame(rows)
    return tried.loc[tried["error"].idxmin(), "settings"], tried


def situations(demand: Demand, test: np.ndarray) -> dict[str, np.ndarray]:
    """Kinds of day to score separately."""
    calendar, dates = demand.calendar[test], demand.dates[test]
    rain = demand.weather[test][:, 7:22, 1].sum(axis=1)
    holiday = calendar["bank_holiday"].ne("").to_numpy()
    kinds = {
        "All days": np.ones(len(dates), bool),
        "Weekdays": np.asarray(dates.day_of_week < 5) & ~holiday,
        "Weekends": np.asarray(dates.day_of_week > 4) & ~holiday,
        "Dry days": rain < 0.2,
        "Very wet days": rain >= 5,
        "Bank holidays": holiday,
        "Whole-Tube strikes": calendar["tube_strike"].eq("network").to_numpy(),
    }
    return {name: days & ~demand.down[test] for name, days in kinds.items()}


def morning_picks(flows: dict[str, np.ndarray], most: int = 10) -> pd.DataFrame:
    """How many of the stations that lost the most bikes each morning a forecast named."""

    def worst(flow: np.ndarray) -> list[set]:
        return [set(np.argsort(day, kind="stable")[:most]) for day in flow]

    truth = worst(flows["actual"])
    return pd.DataFrame(
        {
            name: [len(t & g) for t, g in zip(truth, worst(flow), strict=True)]
            for name, flow in flows.items()
            if name != "actual"
        }
    )


def backtest(con: duckdb.DuckDBPyConnection, last_day: pd.Timestamp, log=print) -> dict:
    """Run the whole test and return the tables the findings use."""
    demand, first = load(con, last_day)
    best, tried = choose(demand, first, log)
    log(f"chose {best}")
    test = np.asarray(demand.dates >= first)
    train = ~test & (np.arange(len(test)) >= WARM_UP)
    dates = demand.dates[test]
    is_open = demand.open[test]

    forecasts = {}
    for target in TARGETS:
        simple = {k: v[test] for k, v in baselines(demand.counts[target]).items()}
        model = predict(demand, target, train, test, SETTINGS[best])
        forecasts[target] = {"actual": demand.counts[target][test], **simple, "model": model}
        log(f"forecast {target}")
    hires = forecasts["hires"]
    hires["model_without_weather"] = predict(demand, "hires", train, test, SETTINGS[best], WEATHER)

    methods = [name for name in hires if name != "actual"]
    scored = np.broadcast_to(is_open[:, None, :], hires["actual"].shape)
    rows = []
    for name, days in situations(demand, test).items():
        here = scored & days[:, None, None]
        rows.append(
            {"days_like": name, "days": int(days.sum())}
            | {m: error(hires["actual"], hires[m], here) for m in methods}
        )
    scores = pd.DataFrame(rows)

    def totals(values: np.ndarray) -> np.ndarray:
        """Station totals for each day, with closed days as zero."""
        return np.where(is_open, values.sum(axis=1), 0)

    daily = {name: totals(hires[name]) for name in ("actual", *methods)}
    share = {
        "station_day_pct": {
            m: 100 * np.abs(daily["actual"] - daily[m]).sum() / daily["actual"].sum()
            for m in methods
        },
        "all_stations_day_pct": {
            m: 100 * np.abs(daily["actual"].sum(1) - daily[m].sum(1)).sum() / daily["actual"].sum()
            for m in methods
        },
    }
    summary = pd.DataFrame({"hour_error": scores.iloc[0][methods].astype(float), **share})
    summary.index.name = "method"
    summary["arrivals_hour_error"] = pd.Series(
        {
            m: error(forecasts["arrivals"]["actual"], forecasts["arrivals"][m], scored)
            for m in methods
            if m in forecasts["arrivals"]
        }
    )
    summary["chance_hour_error"] = chance_error(hires["model"][scored])
    summary["average_hires_an_hour"] = float(hires["actual"][scored].mean())

    by_station = pd.DataFrame(
        {
            "station_id": demand.stations,
            **{
                m: [
                    error(hires["actual"][..., i], hires[m][..., i], scored[..., i])
                    for i in range(len(demand.stations))
                ]
                for m in methods
            },
        }
    )

    running = ~demand.down[test]
    weekday = np.asarray(dates.day_of_week < 5) & running
    flows = {
        name: (forecasts["arrivals"][name] - hires[name])[:, MORNING].sum(axis=1)[weekday]
        for name in ("actual", "last_week", "four_weeks", "model")
    }
    morning = morning_picks(flows)
    morning.insert(0, "date", dates[weekday].strftime("%Y-%m-%d"))

    by_day = pd.DataFrame({name: daily[name].sum(axis=1) for name in ("actual", *methods)})
    by_day.insert(0, "date", dates.strftime("%Y-%m-%d"))
    by_day = by_day[running]

    # One ordinary week at the busiest station, chosen by rule and not by how well it went: the
    # first Monday to Sunday of March.
    march = next(d for d in dates if d.month == 3 and d.day_of_week == 0)
    week = (dates >= march) & (dates < march + pd.Timedelta(days=7))
    hours = pd.date_range(march, periods=168, freq="h")
    example = pd.DataFrame(
        {
            "station_id": demand.stations[0],
            "hour": hours.strftime("%Y-%m-%d %H:00"),
            "actual": hires["actual"][week][..., 0].ravel(),
            "model": hires["model"][week][..., 0].ravel(),
        }
    )
    return {
        "forecast_summary": summary.reset_index(),
        "forecast_situations": scores,
        "forecast_stations": by_station,
        "forecast_days": by_day,
        "forecast_morning": morning,
        "forecast_example": example,
        "forecast_settings": tried.assign(chosen=tried["settings"].eq(best)),
    }
