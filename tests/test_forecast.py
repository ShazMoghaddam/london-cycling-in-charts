"""Offline checks on the forecasting method, using small made-up demand."""

import numpy as np
import pandas as pd
import pytest

from cycling.config import PROCESSED
from cycling.forecast import (
    Demand,
    baselines,
    chance_error,
    error,
    features,
    morning_picks,
    predict,
)


@pytest.fixture
def demand():
    rng = np.random.default_rng(0)
    dates = pd.date_range("2024-01-01", periods=120)
    shape_of_day = 2 + 6 * np.exp(-((np.arange(24) - 8) ** 2) / 8)
    rate = shape_of_day[None, :, None] * np.array([0.5, 1.0, 2.0])[None, None, :]
    rate = rate * np.where(dates.day_of_week < 5, 1.0, 0.4)[:, None, None]
    calendar = pd.DataFrame(
        {"bank_holiday": "", "tube_strike": "", "scheme_down": False}, index=dates
    )
    return Demand(
        stations=["a", "b", "c"],
        dates=dates,
        counts={
            "hires": rng.poisson(rate).astype(np.float32),
            "arrivals": rng.poisson(rate).astype(np.float32),
        },
        calendar=calendar,
        weather=np.zeros((120, 24, 3), np.float32),
    )


def test_a_forecast_never_sees_its_own_day_or_later(demand):
    """Scramble day 60 onwards: nothing the model sees for day 60 or before may change."""
    before = {k: v[:61].copy() for k, v in features(demand, "hires").items()}
    demand.counts["hires"][60:] = 999
    after = features(demand, "hires")
    for name, values in before.items():
        np.testing.assert_array_equal(values, after[name][:61], err_msg=name)


def test_baselines(demand):
    counts, simple = demand.counts["hires"], baselines(demand.counts["hires"])
    np.testing.assert_array_equal(simple["last_week"][30], counts[23])
    expected = (counts[23] + counts[16] + counts[9] + counts[2]) / 4
    np.testing.assert_allclose(simple["four_weeks"][30], expected, rtol=1e-6)


def test_the_model_learns_and_stays_above_the_limit(demand):
    day = np.arange(120)
    forecast = predict(
        demand,
        "hires",
        (day >= 28) & (day < 90),
        day >= 90,
        {"max_iter": 60, "learning_rate": 0.1, "max_leaf_nodes": 8},
    )
    actual = demand.counts["hires"][90:]
    everything = np.ones(actual.shape, bool)
    missed = error(actual, forecast, everything)
    assert (forecast >= 0).all()
    assert missed < error(actual, baselines(demand.counts["hires"])["last_week"][90:], everything)
    assert missed > 0.95 * chance_error(forecast)


@pytest.mark.parametrize("rate", [0.3, 1.0, 2.7, 12.5])
def test_chance_error_matches_a_simulation(rate):
    draws = np.random.default_rng(1).poisson(rate, 400_000)
    assert chance_error(np.array([rate])) == pytest.approx(np.abs(draws - rate).mean(), rel=0.01)


def test_morning_picks():
    actual = np.array([[-9, -8, 5, 1]])
    guess = np.array([[-9, 3, -2, 1]])
    picks = morning_picks({"actual": actual, "model": guess}, most=2)
    assert picks["model"].tolist() == [1]


def test_forecast_tables_agree():
    days = pd.read_csv(PROCESSED / "forecast_days.csv")
    summary = pd.read_csv(PROCESSED / "forecast_summary.csv").set_index("method")
    missed = (days["actual"] - days["model"]).abs().sum() / days["actual"].sum()
    assert 100 * missed == pytest.approx(summary["all_stations_day_pct"]["model"], abs=0.01)
    assert len(days) == 364
    assert "2025-08-05" not in set(days["date"])  # the scheme was down
    assert len(pd.read_csv(PROCESSED / "forecast_stations.csv")) == 100
    settings = pd.read_csv(PROCESSED / "forecast_settings.csv")
    assert settings.loc[settings["chosen"], "error"].item() == settings["error"].min()
