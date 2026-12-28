"""Chapter 1: what strikes do to hires."""

from __future__ import annotations

import bezel_charts as bc
import pandas as pd

from ..config import PROCESSED
from ..theme import PAPER, options, palette
from .expected import average_gap, compare, days, percent

# The first evening of the January 2017 strike began at 18:00, so it isn't a strike day. In April
# 2026 only drivers struck, from noon to noon, and many trains ran, so those days are separate.
EVENING_ONLY = pd.Timestamp("2017-01-08")
PARTIAL_FROM = pd.Timestamp("2026-01-01")
# South Western Railway's strike covers nearly all of this month, which leaves no normal days to
# compare it with.
NO_COMPARISON = pd.period_range("2019-12", "2020-01", freq="M")


def label(day: pd.Timestamp) -> str:
    return f"{day.day} {day:%b %Y}"


def groups(table: pd.DataFrame) -> dict[str, pd.DatetimeIndex]:
    """The kinds of strike day to compare. Rail and bus leave out days with a Tube strike too."""
    index = table.index
    whole = table["tube_strike"].eq("network") & (index != EVENING_ONLY)
    no_tube = table["tube_strike"].eq("")
    comparable = ~index.to_period("M").isin(NO_COMPARISON)
    return {
        "Whole Tube": index[whole & (index < PARTIAL_FROM)],
        "Tube drivers, part of the day": index[whole & (index >= PARTIAL_FROM)],
        "Some Tube lines": index[table["tube_strike"].eq("part")],
        "National rail": index[no_tube & table["rail_strike"].eq("network")],
        "Some rail companies": index[no_tube & table["rail_strike"].eq("part") & comparable],
        "Some bus companies": index[
            no_tube & table["rail_strike"].eq("") & table["bus_strike"].eq("part")
        ],
    }


def by_kind(table: pd.DataFrame) -> pd.DataFrame:
    rows = [{"strike": name} | average_gap(table, days_) for name, days_ in groups(table).items()]
    out = pd.DataFrame(rows)
    # An effect is only called clear if zero is well outside its range.
    out["clear"] = (out["low_pct"] > 1) | (out["high_pct"] < -1)
    return out


def each_day(table: pd.DataFrame) -> pd.DataFrame:
    kinds = groups(table)
    chosen = kinds["Whole Tube"].union(kinds["Tube drivers, part of the day"])
    out = table.loc[chosen, ["hires", "expected", "gap", "rain_mm"]].copy()
    out["extra_pct"] = percent(out.pop("gap"))
    return out


def comparable_days(table: pd.DataFrame, day: pd.Timestamp) -> list[pd.Timestamp]:
    """The same weekday up to three weeks either side, leaving out strikes and bank holidays."""
    nearby = [day + pd.Timedelta(weeks=w) for w in (-3, -2, -1, 1, 2, 3)]
    ordinary = table["normal"] & table["bank_holiday"].eq("")
    return [d for d in nearby if ordinary.get(d, False)]


def by_hour(table: pd.DataFrame) -> pd.DataFrame:
    """Average hires in each hour on whole-Tube strike days, and on comparable days."""
    hourly = pd.read_csv(PROCESSED / "hourly.csv")
    hourly["date"] = pd.to_datetime(hourly["hour"].str[:10])
    hourly["clock"] = hourly["hour"].str[11:13].astype(int)
    grid = hourly.pivot_table(index="date", columns="clock", values="hires", fill_value=0)
    strikes = groups(table)["Whole Tube"]
    usual = pd.concat([grid.loc[comparable_days(table, day)].mean() for day in strikes], axis=1)
    out = pd.DataFrame({"strike": grid.loc[strikes].mean(), "usual": usual.mean(axis=1)})
    out["extra_pct"] = 100 * (out["strike"] / out["usual"] - 1)
    return out


def afterwards(table: pd.DataFrame, last: int = 14) -> pd.DataFrame:
    """The average gap on each of the days after a whole-Tube strike ended."""
    strikes = groups(table)["Whole Tube"]
    ends = [d for d in strikes if d + pd.Timedelta(days=1) not in strikes]
    rows = []
    for ahead in range(1, last + 1):
        gaps = [
            table["gap"][d + pd.Timedelta(days=ahead)]
            for d in ends
            if table["normal"].get(d + pd.Timedelta(days=ahead), False)
        ]
        rows.append({"days_after": ahead, "strikes": len(gaps), "gap": sum(gaps) / len(gaps)})
    return pd.DataFrame(rows)


def results() -> dict:
    table = compare(days())
    after = afterwards(table)
    return {
        "table": table,
        "kinds": by_kind(table),
        "each": each_day(table),
        "hours": by_hour(table),
        "after": after,
        "after_pct": percent(after["gap"].mean()),
    }


def charts(found: dict) -> dict:
    each, hours, kinds = found["each"], found["hours"], found["kinds"]
    colours = palette("light"), palette("dark")

    def each_strike(mode: str):
        chosen = colours[mode == "dark"]
        years = sorted(set(each.index.year))
        return bc.bars(
            each["extra_pct"].round().astype(int).tolist(),
            labels=[label(d) for d in each.index],
            color=[chosen[years.index(d.year)] for d in each.index],
            heading="Extra hires on Tube strike days, after allowing for weather",
            suffix="%",
            horizontal=True,
            show_values=True,
            highlight="none",
            **options(mode),
        )

    def through_the_day(mode: str):
        chosen = colours[mode == "dark"]
        return bc.line(
            {
                "Tube strike": hours["strike"].round().tolist(),
                "Same weekdays, no strike": hours["usual"].round().tolist(),
            },
            labels=[f"{h:02d}:00" for h in hours.index],
            color=[chosen[0], chosen[4]],
            heading="Average hires in each hour, whole-Tube strike days",
            dash="solid,dashed",
            zero=True,
            height=260,
            **options(mode),
        )

    def kinds_of_strike(mode: str):
        chosen = colours[mode == "dark"]
        return bc.bars(
            kinds["effect_pct"].round().astype(int).tolist(),
            labels=[
                name if sure else f"{name} (unclear)"
                for name, sure in zip(kinds["strike"], kinds["clear"], strict=True)
            ],
            color=[
                colour if sure else PAPER[mode]["quiet"]
                for colour, sure in zip(chosen, kinds["clear"], strict=False)
            ],
            heading="Average change in hires by kind of strike",
            suffix="%",
            horizontal=True,
            show_values=True,
            highlight="none",
            **options(mode),
        )

    return {
        "c1-each-strike": each_strike,
        "c1-through-the-day": through_the_day,
        "c1-kinds-of-strike": kinds_of_strike,
    }
