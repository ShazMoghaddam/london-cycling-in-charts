"""Draw every chart and write the findings. Run from the repo root: python findings/build.py"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from cycling.findings import city_map  # noqa: E402
from cycling.findings.pages import CHART_MODULES, PAGES  # noqa: E402
from cycling.theme import ROUTES, save  # noqa: E402

HERE = Path(__file__).resolve().parent


def build() -> dict[str, str]:
    """Draw the charts and return each page's text by file name."""
    text = {}
    for number, (name, _title, write) in enumerate(PAGES, 1):
        if number in CHART_MODULES:
            found = CHART_MODULES[number].results()
            for chart, draw in CHART_MODULES[number].charts(found).items():
                save(chart, draw)
        else:
            found = city_map.results()
            found["route_colours"] = city_map.colour_routes(
                city_map.read_routes(), len(ROUTES["light"])
            )
            save("c2-map", lambda mode, found=found: city_map.draw(found, mode))
        text[f"{name}.md"] = write(found)
    return text


def main() -> None:
    for name, page in build().items():
        (HERE / name).write_text(page)
        print(f"wrote findings/{name}")


if __name__ == "__main__":
    main()
