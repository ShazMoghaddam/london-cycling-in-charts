"""Chapter 2: the cycle routes and the busiest stations, and whether the two go together."""

from __future__ import annotations

import json
from html import escape

import numpy as np
import pandas as pd

from ..config import MANUAL, PROCESSED
from ..theme import ON_PAGE, PAPER, ROUTES, ROUTES_ON_PAGE

CENTRE = (-0.1278, 51.5074)  # Charing Cross
METRES = np.array([111_320 * np.cos(np.radians(51.51)), 111_320])  # per degree, at London
BUSIEST = 100
ZONES = [0, 2000, 3500, 5000, np.inf]
ZONE_NAMES = ["Under 2 km", "2 to 3.5 km", "3.5 to 5 km", "Over 5 km"]
NEAR = 200

# The part of London the scheme covers, and the size of the drawing.
WEST, EAST, SOUTH, NORTH = -0.243, 0.004, 51.4495, 51.5525
WIDTH, HEIGHT = 1200, 804

# Place names, each beside its busiest station: where the text goes from there, and how it aligns.
PLACES = [
    ("Hyde Park Corner", "hyde-park-corner-hyde-park", 0, 33, "middle"),
    ("Waterloo", "waterloo-station-3-waterloo", 17, 25, "start"),
    ("King’s Cross", "argyle-street-kings-cross", 16, 6, "start"),
    ("The City", "wormwood-street-liverpool-street", 14, 8, "start"),
    ("London Bridge", "duke-street-hill-london-bridge", -18, 57, "start"),
    ("Battersea", "battersea-park-road-nine-elms", 15, 20, "start"),
    ("Soho", "soho-square-soho", 0, -16, "middle"),
]

# Neighbourhoods on every side, placed among their own stations and clear of the big dots.
NEIGHBOURHOODS = [
    ("Camden Town", -0.1446, 51.5361),
    ("Angel", -0.1097, 51.5322),
    ("Hackney", -0.0596, 51.5375),
    ("Olympic Park", -0.0152, 51.5422),
    ("Mile End", -0.0360, 51.5198),
    ("Bow", -0.0253, 51.5249),
    ("Canary Wharf", -0.0169, 51.5043),
    ("Bethnal Green", -0.0576, 51.5273),
    ("Shoreditch", -0.0631, 51.5234),
    ("Whitechapel", -0.0545, 51.5130),
    ("Paddington", -0.1746, 51.5182),
    ("Notting Hill", -0.1983, 51.5065),
    ("Shepherd’s Bush", -0.2197, 51.5006),
    ("Hammersmith", -0.2154, 51.4890),
    ("Fulham", -0.2101, 51.4757),
    ("Putney", -0.2155, 51.4630),
    ("Clapham Junction", -0.1674, 51.4630),
    ("Chelsea", -0.1669, 51.4915),
    ("Victoria", -0.1421, 51.4912),
    ("Kennington", -0.1065, 51.4898),
    ("Stockwell", -0.1182, 51.4732),
    ("Brixton", -0.1154, 51.4649),
    ("Elephant & Castle", -0.0990, 51.4949),
    ("Bermondsey", -0.0725, 51.4961),
    ("St John’s Wood", -0.1725, 51.5285),
]

# On wide screens the home page puts its sign over the south-west, or crops the map here. These
# names would be cut off, so the page hides them there.
UNDER_THE_SIGN = {
    *("Hyde Park Corner", "Battersea", "Battersea Park", "Holland Park", "Shepherd’s Bush"),
    *("Hammersmith", "Fulham", "Putney", "Clapham Junction", "Chelsea", "Victoria"),
    *("Kennington", "Stockwell", "Brixton", "Camden Town", "Hackney"),
}

# The best-known parks, and where their names sit.
PARK_NAMES = [
    ("Hyde Park", -0.1655, 51.5082),
    ("Regent’s Park", -0.1545, 51.5315),
    ("Victoria Park", -0.0375, 51.5372),
    ("Battersea Park", -0.1575, 51.4785),
    ("Holland Park", -0.2045, 51.5035),
    ("Burgess Park", -0.0835, 51.4822),
    ("Southwark Park", -0.0600, 51.4925),
]


def read_routes() -> list[tuple[str, list[np.ndarray]]]:
    features = json.loads((PROCESSED / "cycle_routes.geojson").read_text())["features"]
    return [
        (
            f["properties"]["label"] or f["properties"]["name"] or "",
            [np.array(line) for line in f["geometry"]["coordinates"]],
        )
        for f in features
    ]


def segments(lines: list[np.ndarray]) -> np.ndarray:
    """Every straight piece of the lines, in metres: start x, start y, end x, end y."""
    return np.vstack([np.hstack([(a := line * METRES)[:-1], a[1:]]) for line in lines])


def distance(point: np.ndarray, pieces: np.ndarray) -> float:
    """Metres from a point to the nearest piece of a line."""
    start, step = pieces[:, :2], pieces[:, 2:] - pieces[:, :2]
    length = (step**2).sum(axis=1)
    along = ((point - start) * step).sum(axis=1) / np.where(length == 0, 1, length)
    nearest = start + np.clip(along, 0, 1)[:, None] * step
    return float(np.sqrt(((nearest - point) ** 2).sum(axis=1)).min())


def station_use() -> pd.DataFrame:
    """Hires in the latest 12 months for stations open throughout, with two distances for each."""
    monthly = pd.read_csv(PROCESSED / "station_monthly.csv")
    recent = sorted(monthly["month"].unique())[-12:]
    used = monthly[monthly["month"].isin(recent) & monthly["hires"].gt(0)]
    year = used.groupby("station_id").agg(hires_year=("hires", "sum"), months=("month", "size"))
    stations = pd.read_csv(PROCESSED / "stations.csv").dropna(subset=["lat"])
    out = stations.merge(year[year["months"] == 12], left_on="station_id", right_index=True)
    points = out[["lon", "lat"]].to_numpy() * METRES
    pieces = segments([line for _, lines in read_routes() for line in lines])
    out["to_route_m"] = [distance(p, pieces) for p in points]
    out["to_centre_m"] = np.hypot(*(points - np.array(CENTRE) * METRES).T)
    out["busiest"] = out["hires_year"].rank(ascending=False) <= BUSIEST
    out.attrs["period"] = (recent[0], recent[-1])
    return out


def by_zone(stations: pd.DataFrame) -> pd.DataFrame:
    """Typical hires near and away from a route, at similar distances from the centre."""
    zone = pd.cut(stations["to_centre_m"], ZONES, labels=ZONE_NAMES)
    near = stations["to_route_m"] <= NEAR
    rows = []
    for name in ZONE_NAMES:
        here = stations[zone == name]
        rows.append(
            {
                "from_centre": name,
                "near_stations": int(near[here.index].sum()),
                "far_stations": int((~near[here.index]).sum()),
                "near_hires": here.loc[near[here.index], "hires_year"].median(),
                "far_hires": here.loc[~near[here.index], "hires_year"].median(),
            }
        )
    out = pd.DataFrame(rows)
    out["difference_pct"] = 100 * (out["near_hires"] / out["far_hires"] - 1)
    return out


def results() -> dict:
    stations = station_use()
    top, rest = stations[stations["busiest"]], stations[~stations["busiest"]]
    return {
        "stations": stations,
        "zones": by_zone(stations),
        "top_distance": top["to_route_m"].median(),
        "rest_distance": rest["to_route_m"].median(),
        "top_near": (top["to_route_m"] <= NEAR).mean(),
        "rest_near": (rest["to_route_m"] <= NEAR).mean(),
        "top_share": top["hires_year"].sum() / stations["hires_year"].sum(),
    }


def colour_routes(routes: list[tuple[str, list[np.ndarray]]], colours: int) -> dict[str, int]:
    """Give routes that come close to each other different colours, like a transport map."""
    lines: dict[str, list[np.ndarray]] = {}
    for name, parts in routes:
        lines.setdefault(name, []).extend(parts)
    points = {name: np.vstack(parts)[::3] * METRES for name, parts in lines.items()}
    pieces = {name: segments(parts) for name, parts in lines.items()}
    near: dict[str, set[str]] = {name: set() for name in lines}
    for a in lines:
        for b in lines:
            if a < b and min(distance(p, pieces[b]) for p in points[a]) < 300:
                near[a].add(b)
                near[b].add(a)
    chosen: dict[str, int] = {}
    used = [0] * colours
    for name in sorted(lines, key=lambda n: (-len(near[n]), n)):
        clashes = [sum(chosen.get(other) == c for other in near[name]) for c in range(colours)]
        best = min(range(colours), key=lambda c: (clashes[c], used[c], c))
        chosen[name] = best
        used[best] += 1
    return chosen


def draw(found: dict, mode: str) -> str:
    """The map as a self-contained SVG: no scripts, tiles or outside requests.

    The mode "page" is for the site's home page. It uses the page's colours and font, fills its
    box, and leaves out the key, which the page explains in words.
    """
    on_page = mode == "page"
    ink = ON_PAGE if on_page else PAPER[mode]
    route_ink = ROUTES_ON_PAGE if on_page else ROUTES[mode]
    scale = HEIGHT / (NORTH - SOUTH)
    squash = np.cos(np.radians(51.5))

    def x(lon: float) -> float:
        return (lon - WEST) * scale * squash - ((EAST - WEST) * scale * squash - WIDTH) / 2

    def y(lat: float) -> float:
        return (NORTH - lat) * scale

    def path(line) -> str:
        return "M" + "L".join(f"{x(p[0]):.1f} {y(p[1]):.1f}" for p in line)

    def tag(name: str) -> str:
        return ' class="under"' if on_page and name in UNDER_THE_SIGN else ""

    def group(items: list[str], **attrs) -> str:
        text = " ".join(f'{k.replace("_", "-")}="{v}"' for k, v in attrs.items())
        return f"<g {text}>{''.join(items)}</g>"

    thames = json.loads((MANUAL / "thames.geojson").read_text())["features"][0]["geometry"]
    river = "".join(path(ring) + "Z" for ring in thames["coordinates"])

    parks = json.loads((MANUAL / "parks.geojson").read_text())["features"]
    green = [
        f'<path d="{"".join(path(ring) + "Z" for ring in shape)}"/>'
        for park in parks
        for shape in park["geometry"]["coordinates"]
    ]
    park_names = [
        f'<text{tag(name)} x="{x(lon):.0f}" y="{y(lat):.0f}" text-anchor="middle">'
        f"{escape(name)}</text>"
        for name, lon, lat in PARK_NAMES
    ]

    areas = [
        f'<text{tag(name)} x="{x(lon):.0f}" y="{y(lat):.0f}" text-anchor="middle">'
        f"{escape(name)}</text>"
        for name, lon, lat in NEIGHBOURHOODS
    ]

    routes = read_routes()
    colour = found["route_colours"]
    lines = [
        f'<path d="{"".join(path(part) for part in parts)}" stroke="{route_ink[colour[name]]}"/>'
        for name, parts in routes
    ]

    # Some stations have exactly the same hires. The id settles their order. Without it, Macs and
    # Linux machines draw them in different orders, and the committed map never matches.
    stations = found["stations"].sort_values(["hires_year", "station_id"], ascending=[False, True])
    top, rest = stations[stations["busiest"]], stations[~stations["busiest"]]
    most = top["hires_year"].max()
    small = [
        f'<circle cx="{x(s.lon):.1f}" cy="{y(s.lat):.1f}" r="2.4"/>' for s in rest.itertuples()
    ]
    large = [
        f'<circle cx="{x(s.lon):.1f}" cy="{y(s.lat):.1f}" '
        f'r="{12 * (s.hires_year / most) ** 0.5:.1f}"/>'
        for s in top.itertuples()
    ]
    at = stations.set_index("station_id")
    names = [
        f'<text{tag(name)} x="{x(at.lon[key]) + dx:.0f}" y="{y(at.lat[key]) + dy:.0f}" '
        f'text-anchor="{anchor}">{escape(name)}</text>'
        for name, key, dx, dy, anchor in PLACES
    ]
    columns, rows = 6, 4
    grid = [f'<path d="M{WIDTH * i / columns:.0f} 0V{HEIGHT}"/>' for i in range(1, columns)]
    grid += [f'<path d="M0 {HEIGHT * i / rows:.0f}H{WIDTH}"/>' for i in range(1, rows)]

    font = "ui-sans-serif, system-ui, -apple-system, 'Segoe UI', Roboto, sans-serif"
    key_y = HEIGHT - 92
    key = [
        f'<rect x="20" y="{key_y}" width="286" height="74" rx="4" fill="{ink["tile"]}" '
        f'stroke="{ink["grid"]}"/>',
        *(
            f'<path d="M{36 + 10 * i} {key_y + 17}h10" stroke="{c}" stroke-width="5"/>'
            for i, c in enumerate(route_ink[:3])
        ),
        f'<circle cx="51" cy="{key_y + 38}" r="7" fill="{ink["station"]}" '
        f'stroke="{ink["outline"]}" stroke-width="1.6"/>',
        f'<circle cx="51" cy="{key_y + 59}" r="2.4" fill="{ink["quiet"]}"/>',
        *(
            f'<text x="78" y="{key_y + dy}" font-size="14.5" fill="{ink["fg"]}">{text}</text>'
            for dy, text in (
                (22, "Cycle routes"),
                (43, f"{BUSIEST} busiest stations, by hires"),
                (64, "Other stations"),
            )
        ),
    ]
    if on_page:
        key, font = [], "inherit"
    size = (
        'preserveAspectRatio="xMidYMid slice"' if on_page else f'width="{WIDTH}" height="{HEIGHT}"'
    )
    alt = escape(ALT)
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {WIDTH} {HEIGHT}" '
        f'{size} role="img" aria-label="{alt}" font-family="{font}">'
        f"<title>{alt}</title>"
        f'<rect width="{WIDTH}" height="{HEIGHT}" fill="{ink["tile"]}"/>'
        + group(grid, fill="none", stroke=ink["grid"], stroke_width=1)
        + group(green, fill=ink["park"], fill_rule="evenodd")
        + f'<path d="{river}" fill="{ink["river"]}" fill-rule="evenodd"/>'
        + group(small, fill=ink["quiet"])
        + group(
            lines, fill="none", stroke_width=3.2, stroke_linecap="round", stroke_linejoin="round"
        )
        + group(large, fill=ink["station"], stroke=ink["outline"], stroke_width=1.6)
        + group(park_names, fill=ink["park_name"], font_size=13.5, font_style="italic")
        + group(
            areas,
            fill=ink["muted"],
            stroke=ink["tile"],
            stroke_width=4,
            stroke_linejoin="round",
            paint_order="stroke",
            font_size=15,
            font_weight=600,
        )
        + group(
            names,
            fill=ink["fg"],
            stroke=ink["tile"],
            stroke_width=5,
            stroke_linejoin="round",
            paint_order="stroke",
            font_size=19,
            font_weight=700,
        )
        + "".join(key)
        + "</svg>"
    )


ALT = (
    "Map of central London with the Thames, parks and TfL's cycle routes in different colours. The "
    "100 busiest hire stations cluster around Hyde Park, Waterloo, King's Cross and the City"
)
