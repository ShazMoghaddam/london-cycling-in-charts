"""Chapter 9: London beside Amsterdam, Copenhagen and Paris.

The tracks are measured by cycling/cities.py from OpenStreetMap. This chapter only reads the result
tables, so it can be rebuilt without the map downloads.
"""

from __future__ import annotations

import json
import warnings
from html import escape

import bezel_charts as bc
import pandas as pd

from ..config import MANUAL, PROCESSED
from ..theme import PAPER, options, palette
from .seasons import MONTHS

# Each city keeps one colour through the whole chapter: its place in the palette.
COLOURS = {"London": 0, "Paris": 4, "Amsterdam": 1, "Copenhagen": 3}
# Two wheels, a frame, a saddle and handlebars, kept bold so it reads when it's tiny.
BIKE = (
    "M5.5 10.5a5 5 0 1 0 0 10a5 5 0 1 0 0-10zm0 2.4a2.6 2.6 0 1 1 0 5.2a2.6 2.6 0 1 1 0-5.2z"
    "M18.5 10.5a5 5 0 1 0 0 10a5 5 0 1 0 0-10zm0 2.4a2.6 2.6 0 1 1 0 5.2a2.6 2.6 0 1 1 0-5.2z"
    "M7 5h5v2H7zM4.6 15L8.6 6.4l1.9.8-3.7 8.3zM14 3.5h4.2v2H16l3.6 9.6-1.9.8z"
    "M9.4 8h6.4v2H9.4zM15.6 8.4l1.2 1.6-5.3 6.4H5.4v-2h5.2z"
)
WIDTH, HEIGHT, RADIUS = 1200, 1268, 262


def results() -> dict:
    lanes = pd.read_csv(PROCESSED / "city_lanes.csv", index_col="city")
    share = pd.read_csv(MANUAL / "cycling_share.csv")
    velib = pd.read_csv(MANUAL / "velib_trips.csv")
    hires = pd.read_csv(PROCESSED / "daily.csv", parse_dates=["date"]).set_index("date")["hires"]

    paris = velib[velib["month"].isna()].set_index("year")["trips"]
    london = hires.groupby(hires.index.year).sum()
    yearly = pd.DataFrame({"Santander Cycles": london, "Vélib’": paris}).dropna().astype(int)

    # Trips a day in each month, so February isn't low just for being short.
    monthly = velib.dropna(subset=["month"]).astype(int)
    first = pd.to_datetime(monthly[["year", "month"]].assign(day=1))
    a_day = (monthly["trips"] / first.dt.days_in_month).set_axis(
        pd.MultiIndex.from_frame(monthly[["year", "month"]])
    )
    ours = hires[hires.index.year.isin(monthly["year"].unique())]
    ours = ours.groupby([ours.index.year, ours.index.month]).mean()
    seasons = pd.DataFrame(
        {
            name: (values.unstack(0) / values.unstack(0).mean()).mean(axis=1) * 100
            for name, values in (("Santander Cycles", ours), ("Vélib’", a_day))
        }
    )
    by_track = lanes["main_with_track_pct"]
    gap = (by_track["Paris"] - by_track["London"]) / 100 * lanes.loc["London", "main_road_km"]
    latest = share.sort_values("year").groupby("city").last().sort_values("share_pct")[::-1]
    return {
        "lanes": lanes,
        "catch_up_km": gap,
        "share": latest,
        "london_share": share[share["city"] == "London"].set_index("year")["share_pct"],
        "yearly": yearly,
        "seasons": seasons,
        "maps": json.loads((PROCESSED / "city_maps.json").read_text()),
    }


def draw_maps(found: dict, mode: str) -> str:
    """Four circles of the same size and scale, as one self-contained SVG."""
    ink = PAPER[mode]
    # The drawing uses steps of 10 metres, which keeps the file small.
    scale = RADIUS / 500

    def path(lines: list) -> str:
        out = []
        for line in lines:
            points = [(round(x / 10), -round(y / 10)) for x, y in line]
            moves = [
                f"{b[0] - a[0]} {b[1] - a[1]}" for a, b in zip(points, points[1:], strict=False)
            ]
            out.append(f"M{points[0][0]} {points[0][1]}l{' '.join(moves)}")
        return "".join(out).replace(" -", "-")

    circles = []
    for n, (city, maps) in enumerate(found["maps"].items()):
        colour = palette(mode)[COLOURS[city]]
        pct = found["lanes"].loc[city, "main_with_track_pct"]
        x, y = (306, 894)[n % 2], (332, 936)[n // 2]
        layers = (
            ("street", ink["grid"], 1.6, ""),
            ("main", ink["quiet"], 3.4, ' stroke-opacity=".62"'),
            ("lane", colour, 2.8, ' stroke-dasharray="7 5"'),
            ("track", colour, 5, ""),
        )
        circles.append(
            f'<g transform="translate({x} {y})">'
            f'<circle r="{RADIUS + 5}" fill="none" stroke="{ink["grid"]}" stroke-width="2"/>'
            f'<g transform="scale({scale})" fill="none" stroke-linecap="round" '
            f'stroke-linejoin="round">'
            + "".join(
                f'<path d="{path(maps[kind])}" stroke="{stroke}" stroke-width="{width}"{extra}/>'
                for kind, stroke, width, extra in layers
            )
            + f'</g><text y="{-RADIUS - 20}" text-anchor="middle" font-size="27" '
            f'font-weight="700" fill="{ink["fg"]}">{city} '
            f'<tspan fill="{colour}">{pct:.0f}%</tspan></text></g>'
        )
    key_y, ink_line = HEIGHT - 24, ink["fg"]
    key = (
        f'<g font-size="16" fill="{ink["fg"]}">'
        f'<path d="M150 {key_y - 5}h34" stroke="{ink_line}" stroke-width="3.4"/>'
        f'<text x="194" y="{key_y}">Cycle track</text>'
        f'<path d="M330 {key_y - 5}h34" stroke="{ink_line}" stroke-width="2" '
        f'stroke-dasharray="5 4"/>'
        f'<text x="374" y="{key_y}">Painted lane</text>'
        f'<path d="M520 {key_y - 5}h34" stroke="{ink["quiet"]}" stroke-width="2.4"/>'
        f'<text x="564" y="{key_y}">Main road</text>'
        f'<text x="{WIDTH - 150}" y="{key_y}" text-anchor="end" fill="{ink["muted"]}">'
        f"© OpenStreetMap contributors</text></g>"
    )
    font = "ui-sans-serif, system-ui, -apple-system, 'Segoe UI', Roboto, sans-serif"
    alt = escape(map_alt(found["lanes"]))
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {WIDTH} {HEIGHT}" '
        f'width="{WIDTH}" height="{HEIGHT}" role="img" aria-label="{alt}" font-family="{font}">'
        f'<title>{alt}</title><rect width="{WIDTH}" height="{HEIGHT}" fill="{ink["tile"]}"/>'
        + "".join(circles)
        + key
        + "</svg>"
    )


def map_alt(lanes: pd.DataFrame) -> str:
    pct = lanes["main_with_track_pct"].round().astype(int)
    return (
        "Maps of the cycle tracks within 5 km of four city centres. London’s are short and "
        f"scattered. {pct['London']}% of its main roads have a track, against {pct['Paris']}% in "
        f"Paris, {pct['Amsterdam']}% in Amsterdam and {pct['Copenhagen']}% in Copenhagen"
    )


def charts(found: dict) -> dict:
    lanes, share, yearly = found["lanes"], found["share"], found["yearly"]

    def of(mode: str, cities) -> list[str]:
        return [palette(mode)[COLOURS[city]] for city in cities]

    def joined(mode: str):
        largest = lanes["largest_piece_pct"].sort_values(ascending=False)
        return bc.ring(
            largest.round().to_dict(),
            color=of(mode, largest.index),
            heading="Share of each city’s cycle track in its largest joined-up piece",
            suffix="%",
            height=260,
            **options(mode),
        )

    def trips(mode: str):
        with warnings.catch_warnings():
            # It suggests fewer icons, but one bike for each trip in 100 is the point here.
            warnings.filterwarnings("ignore", message=".*longest row needs")
            return bc.pictogram(
                share["share_pct"].round().to_dict(),
                icon_path=BIKE,
                color=of(mode, share.index),
                heading="Out of every 100 trips, how many are by bike?",
                key_label="trip in 100",
                show_values=True,
                **options(mode),
            )

    def london(mode: str):
        recent = found["london_share"].loc[2014:]
        return bc.area(
            recent.tolist(),
            labels=[str(y) for y in recent.index],
            color=palette(mode)[COLOURS["London"]],
            heading="Share of London trips made by bike",
            suffix="%",
            decimals=1,
            zero=True,
            points=True,
            height=220,
            **options(mode),
        )

    def hire_bikes(mode: str):
        return bc.bars(
            {name: (yearly[name] / 1e6).round(1).tolist() for name in yearly},
            labels=[str(y) for y in yearly.index],
            color=of(mode, ("London", "Paris")),
            heading="Hire bike trips a year, millions",
            decimals=1,
            show_values=True,
            highlight="none",
            height=250,
            **options(mode),
        )

    def seasons(mode: str):
        return bc.line(
            {name: found["seasons"][name].round().tolist() for name in found["seasons"]},
            labels=MONTHS,
            color=of(mode, ("London", "Paris")),
            dash="solid,dashed",
            fill="none",
            heading="Trips a day in each month, where 100 is the average, 2024 and 2025",
            decimals=0,
            height=230,
            **options(mode),
        )

    return {
        "c9-map": lambda mode: draw_maps(found, mode),
        "c9-joined-up": joined,
        "c9-share-of-trips": trips,
        "c9-london-share": london,
        "c9-hire-bikes": hire_bikes,
        "c9-seasons": seasons,
    }
