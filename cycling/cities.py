"""Cycle tracks and lanes around four city centres, measured the same way from OpenStreetMap.

Cities count their networks differently: Paris includes bus lanes and pedestrian streets, and
London only its main routes. So this uses one map, one set of rules and one size of circle.

- A length is for both directions. A track you can ride both ways counts in full, and one side of a
  street counts as half, so a street with a track on each side is the same as one two-way track.
- A main road "has a track" where one runs alongside it, whether it was drawn as its own line or
  only noted on the road. Paris maps most as lines and Copenhagen most as notes.
- Tracks are "joined up" where the next one starts within 25 metres, about the width of a junction.
"""

from __future__ import annotations

import gzip
import json
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree

from .config import CITY_CENTRES, LOCAL, OVERPASS_URL
from .http import Fetcher

CITY_MAPS = LOCAL / "cities"
RADIUS_KM = 5.0
KINDS = ("track", "lane", "shared", "bus_lane")

# Motorways are left out because bikes aren't allowed on them.
MAIN_ROADS = {"trunk", "primary", "secondary", "tertiary"}
SMALL_ROADS = {"unclassified", "residential", "living_street"}
PATHS = {"path", "footway", "pedestrian", "track", "service"}
CLOSED = {"no", "private", "customers", "permit"}

# How far apart to test the roads, how far away a track may be, and how closely it must follow.
STEP_KM = 0.02
BESIDE_KM = 0.025
PARALLEL_DEGREES = 30
JOINED_KM = 0.025

# For the drawing only: how much detail to drop, and the shortest scrap of track worth showing.
SMOOTH_KM = {"street": 0.02, "main": 0.01, "lane": 0.01, "track": 0.006}
SCRAP_KM = 0.15

# A little wider than the circle we measure, so other sizes can be tried as a check.
DOWNLOAD_M = 6000
STREETS = "|".join(
    [
        *("motorway", "trunk", "primary", "secondary", "tertiary"),
        *("unclassified", "residential", "living_street", "busway"),
        *(f"{name}_link" for name in ("motorway", "trunk", "primary", "secondary", "tertiary")),
    ]
)


def query(centre: tuple[float, float]) -> str:
    near = f"way(around:{DOWNLOAD_M},{centre[0]},{centre[1]})"
    return f"""[out:json][timeout:180];
(
  {near}["highway"~"^({STREETS})$"];
  {near}["highway"="cycleway"];
  {near}["highway"~"^(path|footway|pedestrian|track|service)$"]["bicycle"="designated"];
  {near}["highway"]["cyclestreet"="yes"];
  {near}["highway"]["bicycle_road"="yes"];
);
out tags geom;"""


def download(fetcher: Fetcher, city: str, folder: Path = CITY_MAPS) -> Path:
    """Save one city's streets and cycle tracks from OpenStreetMap."""
    found = json.loads(fetcher.post_text(OVERPASS_URL, {"data": query(CITY_CENTRES[city])}))
    # The server can run out of time and still answer, with only part of the data.
    if "remark" in found or len(found["elements"]) < 1000:
        raise SystemExit(f"OpenStreetMap sent only part of {city}. Try again in an hour.")
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{city.lower()}.json.gz"
    part = path.with_name(path.name + ".part")
    part.write_bytes(gzip.compress(json.dumps(found, separators=(",", ":")).encode()))
    return part.replace(path)


def load(city: str, folder: Path = CITY_MAPS) -> dict:
    return json.loads(gzip.decompress((folder / f"{city.lower()}.json.gz").read_bytes()))


def road_type(tags: dict) -> str | None:
    name = tags["highway"].removesuffix("_link")
    if tags.get("access") in CLOSED:
        return None
    return "main" if name in MAIN_ROADS else "small" if name in SMALL_ROADS else None


def one_way(tags: dict) -> bool:
    return tags.get("oneway") in {"yes", "-1"} or tags.get("junction") in {"roundabout", "circular"}


def facilities(tags: dict) -> dict[str, float]:
    """What a line on the map offers bikes, as {kind: share of both directions}."""
    if tags.get("access") in CLOSED or tags.get("bicycle") in {"no", "private", "dismount"}:
        return {}
    highway = tags["highway"]
    if highway == "cycleway" or (highway in PATHS and tags.get("bicycle") == "designated"):
        return _own_line(tags)
    return _on_road(tags)


def _own_line(tags: dict) -> dict[str, float]:
    if tags["highway"] == "service":
        # Mostly bus roads and car park lanes that bikes may use.
        return {}
    apart = tags.get("segregated") == "yes"
    walkers = tags.get("segregated") == "no" or tags.get("foot") == "designated"
    if tags["highway"] != "cycleway":
        walkers = True
    both_ways = tags.get("oneway:bicycle") == "no" or not (
        one_way(tags) or tags.get("oneway:bicycle") == "yes"
    )
    return {"shared" if walkers and not apart else "track": 1.0 if both_ways else 0.5}


def _on_road(tags: dict) -> dict[str, float]:
    whole = tags.get("cycleway:both", tags.get("cycleway", ""))
    out: dict[str, float] = {}
    sides = {side: tags.get(f"cycleway:{side}", whole) for side in ("left", "right")}
    if not any(f"cycleway:{side}" in tags for side in (*sides, "both")) and one_way(tags):
        # On a one-way street a plain `cycleway=lane` means one lane, not one on each side.
        sides.pop("left")
    elif whole.startswith("opposite_"):
        sides = {"left": whole}
    for side, value in sides.items():
        kind = {"track": "track", "lane": "lane", "share_busway": "bus_lane"}.get(
            value.removeprefix("opposite_")
        )
        painted = tags.get(f"cycleway:{side}:lane", tags.get("cycleway:both:lane"))
        if kind is None or (kind == "lane" and painted == "pictogram"):
            continue  # a bike symbol on the road is not a lane
        two_way = tags.get(f"cycleway:{side}:oneway") == "no"
        out[kind] = out.get(kind, 0) + (1.0 if two_way else 0.5)
    return out


def segments(way: dict, centre: tuple[float, float], radius_km: float) -> np.ndarray:
    """The straight pieces of a line inside the circle, as x1, y1, x2, y2 in km from the centre."""
    lat0, lon0 = centre
    lat = np.array([p["lat"] for p in way["geometry"]])
    lon = np.array([p["lon"] for p in way["geometry"]])
    # Flat is fine over a few km: the error is under 0.1%.
    x = (lon - lon0) * 111.32 * np.cos(np.radians(lat0))
    y = (lat - lat0) * 111.2
    return clip(np.column_stack([x[:-1], y[:-1], x[1:], y[1:]]), radius_km)


def clip(pieces: np.ndarray, radius_km: float) -> np.ndarray:
    """Cut straight pieces where they cross the edge of the circle."""
    start, step = pieces[:, :2], pieces[:, 2:] - pieces[:, :2]
    a = (step**2).sum(axis=1)
    b = 2 * (start * step).sum(axis=1)
    c = (start**2).sum(axis=1) - radius_km**2
    inside = b**2 - 4 * a * c
    keep = (a > 0) & (inside > 0)
    start, step, a, b, root = start[keep], step[keep], a[keep], b[keep], np.sqrt(inside[keep])
    low = np.clip((-b - root) / (2 * a), 0, 1)[:, None]
    high = np.clip((-b + root) / (2 * a), 0, 1)[:, None]
    out = np.hstack([start + low * step, start + high * step])
    return out[(high > low)[:, 0]]


def length(pieces: np.ndarray) -> float:
    return float(np.hypot(pieces[:, 2] - pieces[:, 0], pieces[:, 3] - pieces[:, 1]).sum())


def sample(pieces: np.ndarray, step_km: float) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Points along the pieces, with the direction there and the km each one stands for."""
    dx, dy = pieces[:, 2] - pieces[:, 0], pieces[:, 3] - pieces[:, 1]
    size = np.hypot(dx, dy)
    count = np.maximum(1, np.ceil(size / step_km)).astype(int)
    which = np.repeat(np.arange(len(pieces)), count)
    order = np.arange(count.sum()) - np.repeat(np.cumsum(count) - count, count)
    along = ((order + 0.5) / count[which])[:, None]
    points = pieces[which, :2] + along * np.column_stack([dx, dy])[which]
    return points, np.arctan2(dy, dx)[which], (size / count)[which]


def beside(roads: np.ndarray, tracks: np.ndarray) -> np.ndarray:
    """For each point along the roads: is there a track next to it, running the same way?"""
    points, heading, _ = sample(roads, STEP_KM)
    if not len(tracks):
        return np.zeros(len(points), dtype=bool)
    near_points, near_heading, _ = sample(tracks, STEP_KM / 4)
    lists = cKDTree(near_points).query_ball_point(points, BESIDE_KM)
    limit = np.cos(np.radians(PARALLEL_DEGREES))
    return np.array(
        [
            bool(n) and (abs(np.cos(near_heading[n] - h)) >= limit).any()
            for n, h in zip(lists, heading, strict=True)
        ]
    )


def pieces_of_network(tracks: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Which connected piece each straight bit belongs to, and the km of every piece.

    Returns one label per straight bit, the labels in use, and their lengths. A bit takes the label
    of its first point, as all its points are joined to each other.
    """
    points, _, km = sample(tracks, JOINED_KM / 2.5)
    pairs = cKDTree(points).query_pairs(JOINED_KM, output_type="ndarray")
    links = coo_matrix((np.ones(len(pairs)), pairs.T), shape=(len(points),) * 2)
    count, label = connected_components(links, directed=False)
    size = np.hypot(tracks[:, 2] - tracks[:, 0], tracks[:, 3] - tracks[:, 1])
    steps = np.maximum(1, np.ceil(size / (JOINED_KM / 2.5))).astype(int)
    return label[np.cumsum(steps) - steps], np.arange(count), np.bincount(label, weights=km)


def measure(ways: list[dict], centre: tuple[float, float], radius_km: float = RADIUS_KM) -> dict:
    km = dict.fromkeys(KINDS, 0.0)
    own: dict[str, list[np.ndarray]] = {"track": [], "shared": [], "lane": [], "bus_lane": []}
    tracks: list[np.ndarray] = []
    main: list[np.ndarray] = []
    noted: list[np.ndarray] = []
    for way in ways:
        pieces = segments(way, centre, radius_km)
        if not len(pieces):
            continue
        offers, road = facilities(way["tags"]), road_type(way["tags"])
        for kind, share in offers.items():
            km[kind] += share * length(pieces)
        if "track" in offers:
            tracks.append(pieces)
        if road == "main":
            main.append(pieces)
            noted.append(np.tile(["track" in offers, "lane" in offers], (len(pieces), 1)))
        elif road is None:
            for kind in offers:
                own[kind].append(pieces)
    roads = np.vstack(main)
    _, which, weight = _along(roads)
    on_road = np.vstack(noted)[which]
    track = on_road[:, 0] | beside(roads, np.vstack([np.empty((0, 4)), *own["track"]]))
    lane = on_road[:, 1]
    _, _, sizes = pieces_of_network(np.vstack(tracks))
    return {
        **{f"{kind}_km": value for kind, value in km.items()},
        "main_road_km": length(roads),
        "main_with_track_pct": 100 * weight[track].sum() / weight.sum(),
        "main_with_track_or_lane_pct": 100 * weight[track | lane].sum() / weight.sum(),
        "largest_piece_pct": 100 * sizes.max() / sizes.sum(),
    }


def _along(roads: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Test points along the roads, which straight bit each is on, and the km it stands for."""
    size = np.hypot(roads[:, 2] - roads[:, 0], roads[:, 3] - roads[:, 1])
    count = np.maximum(1, np.ceil(size / STEP_KM)).astype(int)
    points, _, weight = sample(roads, STEP_KM)
    return points, np.repeat(np.arange(len(roads)), count), weight


def city_lanes(folder: Path = CITY_MAPS) -> pd.DataFrame:
    rows = []
    for city, centre in CITY_CENTRES.items():
        found = load(city, folder)
        row = {"city": city, "map_date": found["osm3s"]["timestamp_osm_base"][:10]}
        rows.append(row | measure(found["elements"], centre))
    return pd.DataFrame(rows).round(2)


def smooth(line: np.ndarray, tolerance: float) -> np.ndarray:
    """Drop points that sit almost on the line between their neighbours (Douglas-Peucker)."""
    if len(line) < 3:
        return line
    start, step = line[0], line[-1] - line[0]
    size = np.hypot(*step)
    away = line - start
    off = (
        np.hypot(*away.T) if size == 0 else abs(step[0] * away[:, 1] - step[1] * away[:, 0]) / size
    )
    far = int(off.argmax())
    if off[far] <= tolerance:
        return line[[0, -1]]
    return np.vstack([smooth(line[: far + 1], tolerance)[:-1], smooth(line[far:], tolerance)])


def runs(pieces: np.ndarray) -> list[np.ndarray]:
    """Straight bits back into the lines they came from, as points in km."""
    breaks = np.flatnonzero(abs(pieces[1:, :2] - pieces[:-1, 2:]).sum(axis=1) > 1e-9) + 1
    return [np.vstack([run[:1, :2], run[:, 2:]]) for run in np.split(pieces, breaks)]


def chain(runs: list[np.ndarray]) -> list[np.ndarray]:
    """Join runs of a street that meet end to end, so the picture needs fewer, longer lines."""
    ends: dict[tuple, list[int]] = {}
    keys = [tuple(tuple(np.round(run[at], 6)) for at in (0, -1)) for run in runs]
    for n, pair in enumerate(keys):
        for key in pair:
            ends.setdefault(key, []).append(n)
    used = [False] * len(runs)

    def grow(line: list[np.ndarray], key: tuple) -> None:
        while True:
            following = next((n for n in ends[key] if not used[n]), None)
            if following is None:
                return
            used[following] = True
            start, end = keys[following]
            run = runs[following] if start == key else runs[following][::-1]
            line.append(run[1:])
            key = end if start == key else start

    out = []
    for n, run in enumerate(runs):
        if used[n]:
            continue
        used[n] = True
        forward, back = [run], [run[::-1]]
        grow(forward, keys[n][1])
        grow(back, keys[n][0])
        out.append(np.vstack([*[part[::-1] for part in back[:0:-1]], *forward]))
    return out


def drawing(ways: list[dict], centre: tuple[float, float]) -> dict[str, list]:
    """What the map needs: small streets, main roads, tracks and painted lanes.

    Lines are smoothed and given in whole metres east and north of the centre. Tracks in scraps too
    short to see are left out of the picture, but not out of the numbers.
    """
    found: dict[str, list[np.ndarray]] = {kind: [] for kind in SMOOTH_KM}
    tracks: list[np.ndarray] = []
    for way in ways:
        pieces = segments(way, centre, RADIUS_KM)
        if not len(pieces):
            continue
        offers, road = facilities(way["tags"]), road_type(way["tags"])
        if "track" in offers:
            tracks.append(pieces)
        elif "lane" in offers:
            found["lane"] += runs(pieces)
        if road:
            found["main" if road == "main" else "street"] += runs(pieces)
    label, _, sizes = pieces_of_network(np.vstack(tracks))
    first = np.cumsum([0, *(len(t) for t in tracks[:-1])])
    for pieces, at in zip(tracks, first, strict=True):
        if sizes[label[at]] >= SCRAP_KM:
            found["track"] += runs(pieces)
    return {
        kind: [
            np.round(smooth(line, SMOOTH_KM[kind]) * 1000).astype(int).tolist()
            for line in chain(found[kind])
        ]
        for kind in found
    }


def city_maps(folder: Path = CITY_MAPS) -> dict[str, dict]:
    return {
        city: drawing(load(city, folder)["elements"], centre)
        for city, centre in CITY_CENTRES.items()
    }
