"""Offline checks on how cycle tracks are read from the map and measured."""

import gzip
import json

import numpy as np
import pandas as pd
import pytest

from cycling import cities, http
from cycling.config import CITY_CENTRES, MANUAL, PROCESSED

CENTRE = (51.5, -0.1)


def way(points, **tags):
    """A line on the map from points in km east and north of the centre."""
    east = 111.32 * np.cos(np.radians(CENTRE[0]))
    shape = [{"lat": CENTRE[0] + y / 111.2, "lon": CENTRE[1] + x / east} for x, y in points]
    return {"tags": {k.replace("__", ":"): v for k, v in tags.items()}, "geometry": shape}


def test_both_sides_of_a_street_equal_one_two_way_track():
    street = {"highway": "primary"}
    assert cities.facilities({"highway": "cycleway"}) == {"track": 1.0}
    assert cities.facilities({"highway": "cycleway", "oneway": "yes"}) == {"track": 0.5}
    assert cities.facilities(street | {"cycleway:both": "track"}) == {"track": 1.0}
    assert cities.facilities(street | {"cycleway:right": "track"}) == {"track": 0.5}
    assert cities.facilities(
        street | {"cycleway:right": "track", "cycleway:right:oneway": "no"}
    ) == {"track": 1.0}


def test_different_sides_are_counted_apart():
    tags = {"highway": "secondary", "cycleway:left": "lane", "cycleway:right": "track"}
    assert cities.facilities(tags) == {"lane": 0.5, "track": 0.5}
    one_way = {"highway": "secondary", "oneway": "yes", "cycleway": "lane"}
    assert cities.facilities(one_way) == {"lane": 0.5}


def test_what_is_not_a_track():
    assert cities.facilities({"highway": "primary", "cycleway:both": "separate"}) == {}
    symbols = {"highway": "primary", "cycleway:right": "lane", "cycleway:right:lane": "pictogram"}
    assert cities.facilities(symbols) == {}
    assert cities.facilities({"highway": "cycleway", "access": "private"}) == {}
    walkers = {"highway": "cycleway", "foot": "designated", "segregated": "no"}
    assert cities.facilities(walkers) == {"shared": 1.0}
    assert cities.facilities(walkers | {"segregated": "yes"}) == {"track": 1.0}


def test_lines_are_cut_at_the_edge_of_the_circle():
    across = cities.segments(way([(-9, 0), (9, 0)], highway="primary"), CENTRE, 5)
    assert cities.length(across) == pytest.approx(10, abs=1e-6)
    outside = cities.segments(way([(-9, 6), (9, 6)], highway="primary"), CENTRE, 5)
    assert len(outside) == 0


def test_a_known_city():
    """Two 2 km roads. Half of one has a track beside it. A track that crosses it must not count."""
    found = cities.measure(
        [
            way([(-1, 0), (1, 0)], highway="primary"),
            way([(-1, 1), (1, 1)], highway="secondary", cycleway__both="lane"),
            way([(0, 0.01), (1, 0.01)], highway="cycleway"),
            way([(-0.5, -0.5), (-0.5, 0.5)], highway="cycleway"),
            way([(-1, 2), (1, 2)], highway="motorway"),
        ],
        CENTRE,
    )
    assert found["main_road_km"] == pytest.approx(4, abs=0.01)
    assert found["track_km"] == pytest.approx(2, abs=0.01)
    assert found["main_with_track_pct"] == pytest.approx(25, abs=1)
    assert found["main_with_track_or_lane_pct"] == pytest.approx(75, abs=1)
    assert found["largest_piece_pct"] == pytest.approx(50, abs=1)


def test_tracks_join_across_a_junction_but_not_a_long_gap():
    def largest(gap_km):
        ways = [[(0, 0), (1, 0)], [(1 + gap_km, 0), (2 + gap_km, 0)]]
        tracks = [cities.segments(way(w, highway="cycleway"), CENTRE, 5) for w in ways]
        sizes = cities.pieces_of_network(np.vstack(tracks))[2]
        return sizes.max() / sizes.sum()

    assert largest(0.012) == pytest.approx(1)
    assert largest(0.06) == pytest.approx(0.5)


def test_scraps_are_left_out_of_the_drawing_only():
    ways = [
        way([(0, 0), (1, 0)], highway="cycleway"),
        way([(2, 2), (2.05, 2)], highway="cycleway"),
        way([(0, 1), (1, 1)], highway="primary"),
    ]
    assert len(cities.drawing(ways, CENTRE)["track"]) == 1
    assert cities.measure(ways, CENTRE)["track_km"] == pytest.approx(1.05, abs=0.01)


def test_half_an_answer_from_the_map_server_is_refused(tmp_path, monkeypatch):
    fetcher = http.Fetcher(min_interval=0)
    monkeypatch.setattr(
        fetcher, "post_text", lambda *_a: json.dumps({"remark": "timed out", "elements": []})
    )
    with pytest.raises(SystemExit, match="only part of Paris"):
        cities.download(fetcher, "Paris", tmp_path)
    assert not list(tmp_path.iterdir())

    whole = {"elements": [{"id": n} for n in range(1500)]}
    monkeypatch.setattr(fetcher, "post_text", lambda *_a: json.dumps(whole))
    path = cities.download(fetcher, "Paris", tmp_path)
    assert json.loads(gzip.decompress(path.read_bytes())) == whole


def test_city_tables_are_complete():
    lanes = pd.read_csv(PROCESSED / "city_lanes.csv")
    assert lanes["city"].tolist() == list(CITY_CENTRES)
    shares = lanes.filter(like="_pct")
    assert shares.ge(0).all().all() and shares.le(100).all().all()
    assert (lanes["main_with_track_pct"] <= lanes["main_with_track_or_lane_pct"]).all()
    maps = json.loads((PROCESSED / "city_maps.json").read_text())
    assert list(maps) == list(CITY_CENTRES)


def test_velib_months_add_up_to_their_years():
    """This caught the two years being read the wrong way round from the report's chart."""
    velib = pd.read_csv(MANUAL / "velib_trips.csv")
    yearly = velib[velib["month"].isna()].set_index("year")["trips"]
    months = velib.dropna(subset=["month"]).groupby("year")["trips"]
    assert (months.size() == 12).all()
    for year, total in months.sum().items():
        assert total == pytest.approx(yearly[year], rel=0.001)


def test_every_share_has_a_source():
    share = pd.read_csv(MANUAL / "cycling_share.csv")
    assert set(share["city"]) == set(CITY_CENTRES)
    assert share["source"].str.startswith("https://").all()
    assert not share.duplicated(["city", "year"]).any()
