"""The printed-map look: cream paper by day, navy by night, and bold route colours.

Every chart and the map take their colours from here, so they always match.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from .config import ROOT

CHARTS = ROOT / "charts"
WIDE = 760

ROUTES = {
    "light": ["#d1246b", "#c95f00", "#6b3fa8", "#0f7d57", "#1769c2", "#b3261e"],
    "dark": ["#ff6fa5", "#ffa04d", "#b99aff", "#4fd6a0", "#6db7ff", "#ff8a7a"],
}
MORE = {
    "light": ["#8a5c00", "#00758a", "#8e3b8a", "#4f7a1c"],
    "dark": ["#e0b84a", "#45c4d6", "#e08be0", "#a5d06a"],
}
PAPER = {
    "light": {
        "tile": "#fbf8ea",
        "fg": "#1d2b4f",
        "muted": "#59617a",
        "grid": "#e0ddc6",
        "river": "#a9d6e8",
        "park": "#d3e4bb",
        "park_name": "#47692f",
        "station": "#ffd23f",
        "outline": "#1d2b4f",
        "quiet": "#a7a68f",
    },
    "dark": {
        "tile": "#182745",
        "fg": "#f5efd2",
        "muted": "#aab3c8",
        "grid": "#2c3c5e",
        "river": "#2a5d7c",
        "park": "#214a45",
        "park_name": "#9fd0a8",
        "station": "#ffd23f",
        "outline": "#182745",
        "quiet": "#5f7096",
    },
}
MODES = ("light", "dark")
DESK = {"light": "#f7f3df", "dark": "#14203a"}  # the page the charts sit on

# The map on the site's home page takes its colours from the page's own style sheet.
ON_PAGE = {name: f"var(--{name.replace('_', '-')})" for name in PAPER["light"]}
ROUTES_ON_PAGE = [f"var(--r{n})" for n in range(1, len(ROUTES["light"]) + 1)]


def bezel_theme(mode: str) -> dict:
    """The look as a Bezel Charts custom theme."""
    colours = PAPER[mode]
    return {
        "base": mode,
        "tile": colours["tile"],
        "bezel": colours["grid"],
        "fg": colours["fg"],
        "muted": colours["muted"],
        "grid": colours["grid"],
        "palette": palette(mode),
    }


def palette(mode: str) -> list[str]:
    return ROUTES[mode] + MORE[mode]


def options(mode: str, **extra) -> dict:
    """What every chart shares."""
    return {"theme": bezel_theme(mode), "frame": "bezel", "width": WIDE} | extra


def save(name: str, draw: Callable[[str], object]) -> None:
    """Draw a chart for light and dark mode. Bezel charts also save the data they show."""
    CHARTS.mkdir(exist_ok=True)
    for mode in MODES:
        chart = draw(mode)
        path = CHARTS / f"{name}-{mode}.svg"
        if isinstance(chart, str):
            path.write_text(chart + "\n")
        else:
            chart.save(path, spec=True)


def picture(name: str, alt: str, folder: str | Path = "../charts") -> str:
    """Markdown for a chart that follows the reader's light or dark mode."""
    return (
        "<picture>\n"
        f'  <source media="(prefers-color-scheme: dark)" srcset="{folder}/{name}-dark.svg">\n'
        f'  <img alt="{alt}" src="{folder}/{name}-light.svg">\n'
        "</picture>"
    )
