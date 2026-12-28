"""The committed charts and findings must match the code and data, and the methods must work."""

import importlib.util
import json
import xml.etree.ElementTree as ET

import numpy as np
import pandas as pd
import pytest

from cycling import theme
from cycling.config import ROOT
from cycling.findings import city_map
from cycling.findings.city_map import METRES, colour_routes, distance, segments
from cycling.findings.expected import average_gap, compare, days
from cycling.findings.pages import PAGES, ClaimError, check


@pytest.fixture(scope="module")
def rebuilt(tmp_path_factory):
    spec = importlib.util.spec_from_file_location("build", ROOT / "findings" / "build.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    folder = tmp_path_factory.mktemp("charts")
    original, theme.CHARTS = theme.CHARTS, folder
    try:
        return module.build(), folder
    finally:
        theme.CHARTS = original


def test_pages_are_up_to_date(rebuilt):
    pages, _ = rebuilt
    for name, text in pages.items():
        assert (ROOT / "findings" / name).read_text() == text, f"run findings/build.py: {name}"


def test_charts_are_up_to_date(rebuilt):
    _, folder = rebuilt
    new = {path.name: path.read_text() for path in folder.iterdir()}
    old = {p.name: p.read_text() for p in (ROOT / "charts").iterdir() if p.name[0] != "."}
    assert sorted(new) == sorted(old)
    changed = [name for name in new if new[name] != old[name]]
    assert not changed, f"run findings/build.py: {changed}"


def test_every_chart_is_used_and_described(rebuilt):
    pages, folder = rebuilt
    text = "".join(pages.values())
    for svg in folder.glob("*-light.svg"):
        assert f"charts/{svg.name}" in text
        ET.parse(svg)
    assert 'alt=""' not in text
    for name, _title, _write in PAGES:
        assert f"findings/{name}.md" in (ROOT / "README.md").read_text()


def test_text_colours_are_readable():
    def light(colour):
        parts = [int(colour[i : i + 2], 16) / 255 for i in (1, 3, 5)]
        r, g, b = (c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in parts)
        return 0.2126 * r + 0.7152 * g + 0.0722 * b

    def contrast(a, b):
        high, low = sorted((light(a), light(b)), reverse=True)
        return (high + 0.05) / (low + 0.05)

    for mode in theme.MODES:
        paper = theme.PAPER[mode]
        assert contrast(paper["fg"], paper["tile"]) > 7
        assert contrast(paper["muted"], paper["tile"]) > 4.5
        assert contrast(paper["park_name"], paper["park"]) > 4.5
        assert all(contrast(c, paper["tile"]) > 3 for c in theme.palette(mode))


def test_a_planted_effect_is_found():
    """Add 40% to ordinary days and the method should find about 40%."""
    table = days().astype({"hires": float})
    ordinary = table.index[table[["tube_strike", "rail_strike", "bus_strike"]].eq("").all(axis=1)]
    chosen = pd.DatetimeIndex(np.random.default_rng(3).choice(ordinary, 40, replace=False))
    table.loc[chosen, "hires"] = table.loc[chosen, "hires"] * 1.4
    table.loc[chosen, "tube_strike"] = "network"
    found = average_gap(compare(table), chosen)
    assert found["low_pct"] < 40 < found["high_pct"]
    assert 30 < found["effect_pct"] < 50


def test_distance_to_a_route():
    line = segments([np.array([[-0.10, 51.50], [-0.10, 51.52]])])
    beside = np.array([-0.10 + 100 / METRES[0], 51.51]) * METRES
    past_the_end = np.array([-0.10, 51.52 + 50 / METRES[1]]) * METRES
    assert distance(beside, line) == pytest.approx(100, abs=0.5)
    assert distance(past_the_end, line) == pytest.approx(50, abs=0.5)


def test_crossing_routes_get_different_colours():
    across = [np.array([[-0.11, 51.51], [-0.10, 51.51], [-0.09, 51.51]])]
    down = [np.array([[-0.10, 51.52], [-0.10, 51.51], [-0.10, 51.50]])]
    colours = colour_routes([("C1", across), ("C2", down)], 6)
    assert colours["C1"] != colours["C2"]


def test_the_map_is_the_same_whatever_order_the_stations_come_in():
    found = city_map.results()
    found["route_colours"] = colour_routes(city_map.read_routes(), len(theme.ROUTES["light"]))
    shuffled = found | {"stations": found["stations"].sample(frac=1, random_state=1)}
    assert city_map.draw(found, "light") == city_map.draw(shuffled, "light")


def test_a_false_claim_stops_the_build():
    with pytest.raises(ClaimError, match="hires doubled"):
        check(hires_doubled=False, hires_rose=True)


def test_chart_data_is_saved_beside_each_chart():
    spec = json.loads((ROOT / "charts" / "c1-each-strike-light.spec.json").read_text())
    assert spec["type"] == "bars"
