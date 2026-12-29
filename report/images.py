"""Draw the social preview and the README banner from the project's own map.

    python report/images.py

Each is a small web page turned into a PNG by Chrome or Chromium, so the fonts look the same
everywhere. Set CHROME to its path if it isn't found. Run it again if the map or the title changes.
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from cycling import site  # noqa: E402
from cycling.config import ROOT  # noqa: E402
from cycling.findings import city_map  # noqa: E402
from cycling.theme import ROUTES  # noqa: E402

PLACES = (
    os.environ.get("CHROME"),
    "google-chrome",
    "chromium",
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
)


def page(height: int, title: str, big: int) -> str:
    found = city_map.results()
    found["route_colours"] = city_map.colour_routes(city_map.read_routes(), len(ROUTES["light"]))
    font = (site.ASSETS / "fonts" / "Overpass-variable.woff2").as_uri()
    # Names near the sign or the edge would be cut off. The banner is shorter, so it loses one more.
    also = "|<text [^>]*>Hyde Park</text>" if height < 500 else ""
    cut = re.compile(r'<text class="under".*?</text>' + also)
    return f"""<!doctype html><meta charset="utf-8"><style>
@font-face {{ font-family: Overpass; src: url("{font}"); font-weight: 100 900; }}
:root {{ {site.colours("light")} }}
* {{ box-sizing: border-box; margin: 0; }}
body {{ width: 1280px; height: {height}px; overflow: hidden; position: relative;
  background: var(--tile); color: var(--fg); font-family: Overpass; }}
svg {{ position: absolute; inset: 0; width: 100%; height: 100%; }}
div {{ position: absolute; left: 56px; bottom: {48 if height < 500 else 56}px;
  padding: 32px 38px 26px;
  background: var(--tile); border: 3px solid var(--fg); border-radius: 18px; }}
h1 {{ font-size: {big}px; font-weight: 800; line-height: 0.98; letter-spacing: -0.03em; }}
p {{ margin-top: 18px; font-size: 24px; font-weight: 600; color: var(--muted); }}
</style>{cut.sub("", city_map.draw(found, "page"))}
<div><h1>{title}</h1><p>90+ million hire bike journeys since 2017</p></div>"""


def shoot(html: str, height: int, out: Path) -> None:
    chrome = next((shutil.which(p) for p in PLACES if p and shutil.which(p)), None)
    if chrome is None:
        raise SystemExit("Chrome or Chromium not found. Set CHROME to its path.")
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as folder:
        source = Path(folder) / "page.html"
        source.write_text(html, encoding="utf-8")
        flags = [
            "--headless",
            "--disable-gpu",
            "--hide-scrollbars",
            "--allow-file-access-from-files",
        ]
        if hasattr(os, "geteuid") and os.geteuid() == 0:
            flags.append("--no-sandbox")  # Chrome refuses to run as root, as in a container
        size = f"--window-size=1280,{height}"
        subprocess.run(
            [
                chrome,
                *flags,
                size,
                "--virtual-time-budget=3000",
                f"--screenshot={out}",
                source.as_uri(),
            ],
            check=True,
            capture_output=True,
        )
    print(f"wrote {out.relative_to(ROOT)}")


if __name__ == "__main__":
    shoot(page(640, "London Cycling<br>in Charts", 70), 640, site.ASSETS / "social-preview.png")
    shoot(page(420, "London Cycling<br>in Charts", 58), 420, ROOT / "assets" / "banner.png")
