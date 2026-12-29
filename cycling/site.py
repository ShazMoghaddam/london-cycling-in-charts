"""Builds the report site in docs/ from the findings and the charts.

    python report/build.py

The words come from findings/*.md, so the site and the findings can never disagree. The one-line
summaries come from the table in the README, and the colours from cycling/theme.py. Everything the
site needs is in docs/: the fonts are there too, nothing is loaded from another website, and there
are no scripts.
"""

from __future__ import annotations

import re
import shutil
from dataclasses import dataclass
from functools import cache
from html import escape, unescape
from pathlib import Path

import markdown
import yaml

from .config import ROOT, SOURCES_FILE
from .findings import city_map
from .findings.pages import PAGES
from .theme import CHARTS, DESK, MODES, PAPER, ROUTES, palette

DOCS = ROOT / "docs"
ASSETS = ROOT / "report" / "assets"
FINDINGS = ROOT / "findings"

TITLE = "London Cycling in Charts"
SITE = "https://shazmoghaddam.github.io/london-cycling-in-charts/"
GITHUB = "https://github.com/ShazMoghaddam/london-cycling-in-charts"
WEBSITE = "https://shazmoghaddam.github.io/"
LINKEDIN = "https://www.linkedin.com/in/shazmoghaddam/"
BEZEL_CHARTS = "https://github.com/ShazMoghaddam/bezel-charts"
YEAR = 2026
ABOUT = (
    "90+ million Santander Cycles journeys since 2017: how weather, strikes and COVID shape "
    "London’s hire bikes, whether we can predict tomorrow, and how London compares."
)


@dataclass(frozen=True)
class Page:
    number: int
    stem: str
    title: str
    summary: str

    @property
    def file(self) -> str:
        return f"{self.stem}.html"

    @property
    def text(self) -> str:
        return (FINDINGS / f"{self.stem}.md").read_text(encoding="utf-8")

    @property
    def colour(self) -> str:
        return f"var(--r{self.number})"


@cache
def pages() -> list[Page]:
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    summaries = dict(
        re.findall(r"^\| \[[^\]]+\]\(findings/([^)]+)\.md\) \| (.+) \|$", readme, re.M)
    )
    return [
        Page(n, stem, title, summaries[stem]) for n, (stem, title, _write) in enumerate(PAGES, 1)
    ]


# ── Look ─────────────────────────────────────────────────────────────────────


def colours(mode: str) -> str:
    """The theme's colours as style sheet variables."""
    names = {k.replace("_", "-"): v for k, v in PAPER[mode].items()} | {"desk": DESK[mode]}
    names |= {f"r{n}": colour for n, colour in enumerate(palette(mode), 1)}
    # The footer's triangle: the green of the parks and Cycleways, and nobody else's footer.
    names["slope"] = ROUTES[mode][3]
    return "".join(f"--{name}:{value};" for name, value in names.items())


def style() -> str:
    text = (ASSETS / "style.css").read_text(encoding="utf-8")
    return (
        "/* Colours, written by cycling/site.py from cycling/theme.py. Follows the reader's device "
        "setting. */\n"
        f":root{{color-scheme:light dark;{colours('light')}}}\n"
        f"@media (prefers-color-scheme:dark){{:root{{{colours('dark')}}}}}\n\n" + text
    )


# A push bike in one line weight, wheels on the ground at the bottom of the box.
BIKE = """<svg class="bike" viewBox="0 0 64 42" aria-hidden="true" focusable="false">
    <g fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" \
stroke-linejoin="round">
      <circle cx="13" cy="29" r="11.5"/><circle cx="51" cy="29" r="11.5"/>
      <path d="M13 29 23 13H44L31 29H13M23 13 31 29M51 29 42.500 6H49M20.500 8H27M24.500 8 23 13"/>
    </g>
    <circle cx="31" cy="29" r="2.6" fill="currentColor"/>
  </svg>"""


# ── Page frame ───────────────────────────────────────────────────────────────


def top(current: int | None) -> str:
    here = {current: ' aria-current="page"'}
    items = "".join(
        f'<li style="--c:{p.colour}"><a href="{p.file}"{here.get(p.number, "")}>'
        f"{escape(p.title)}</a></li>"
        for p in pages()
    )
    return f"""<header class="top">
  <a class="brand" href="./">{TITLE}</a>
  <nav aria-label="Site">
    <details>
      <summary>Chapters</summary>
      <ol class="menu">{items}</ol>
    </details>
    <a href="data-and-sources.html">Data and sources</a>
    <a class="wide" href="{GITHUB}">GitHub</a>
  </nav>
</header>"""


def footer() -> str:
    """The two-tone diagonal footer, with a bike climbing it.

    The words are drawn twice, once per tone. The copy over the triangle is clipped to it, so its
    links can be clicked there but are kept out of the tab order and away from screen readers.
    """

    def words(copy: bool) -> str:
        skip = ' tabindex="-1"' if copy else ""

        def link(url: str, text: str) -> str:
            return f'<a href="{url}"{skip}>{text}</a>'

        return f"""<div class="words">
      <p>{link(WEBSITE, "Website")} · {link(LINKEDIN, "LinkedIn")} · {link(GITHUB, "GitHub")}</p>
      <div>
        <p>© {YEAR} Shaz Moghaddam · London</p>
        <p>Charts: {link(BEZEL_CHARTS, "Bezel Charts")} · Code: MIT licence</p>
        <p>Data: {link("data-and-sources.html", "sources and licences")}</p>
        <p>No cookies or tracking</p>
      </div>
    </div>"""

    return f"""<footer>
  <div class="layer">{words(False)}</div>
  <div class="layer slope" aria-hidden="true">{words(True)}</div>
  {BIKE}
</footer>"""


ICON = (
    "data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'%3E"
    "%3Cpath d='M0 16h32' stroke='%230f7d57' stroke-width='9'/%3E%3Ccircle cx='16' cy='16' r='9' "
    "fill='%23fbf8ea' stroke='%231d2b4f' stroke-width='5'/%3E%3C/svg%3E"
)


def frame(title: str, about: str, body: str, file: str, current: int | None = None) -> str:
    full = title if title == TITLE else f"{title} · {TITLE}"
    about, full = escape(about), escape(full)
    return f"""<!doctype html>
<html lang="en-GB">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{full}</title>
<meta name="description" content="{about}">
<meta name="author" content="Shaz Moghaddam">
<link rel="canonical" href="{SITE}{file}">
<meta property="og:title" content="{full}">
<meta property="og:description" content="{about}">
<meta property="og:type" content="{"website" if title == TITLE else "article"}">
<meta property="og:url" content="{SITE}{file}">
<meta property="og:image" content="{SITE}social-preview.png">
<meta property="og:image:alt" content="A map of London’s cycle routes with the words {TITLE}">
<meta name="twitter:card" content="summary_large_image">
<meta name="theme-color" content="{DESK["light"]}" media="(prefers-color-scheme: light)">
<meta name="theme-color" content="{DESK["dark"]}" media="(prefers-color-scheme: dark)">
<link rel="icon" href="{ICON}">
<link rel="preload" href="assets/fonts/Overpass-variable.woff2" as="font" type="font/woff2" \
crossorigin>
<link rel="stylesheet" href="assets/style.css">
</head>
<body>
<a class="skip" href="#main">Skip to content</a>
{top(current)}
<main id="main">
{body}
</main>
{footer()}
</body>
</html>
"""


# ── Pages ────────────────────────────────────────────────────────────────────


def to_html(text: str) -> str:
    html = markdown.markdown(text, extensions=["tables"], output_format="html")
    # Links between chapters lead to the page here, not to the file on GitHub.
    return re.sub(r'href="(\d\d-[a-z0-9-]+)\.md"', r'href="\1.html"', html)


PICTURE = re.compile(
    r'<picture>\s*<source[^>]*srcset="\.\./charts/([\w-]+)-dark\.svg">\s*'
    r'<img alt="([^"]*)"[^>]*>\s*</picture>'
)


def size(name: str) -> tuple[int, int]:
    head = (CHARTS / f"{name}-light.svg").read_text(encoding="utf-8")[:400]
    width, height = re.search(r'width="(\d+)" height="(\d+)"', head).groups()
    return int(width), int(height)


def figure(name: str, alt: str, first: bool) -> str:
    """A chart in the reader's colours. Phones scroll it sideways, so its text stays legible."""
    width, height = size(name)
    wait = "" if first else ' loading="lazy"'
    kind = "chart map" if name.endswith("-map") else "chart"
    return (
        f'<figure class="{kind}" tabindex="0" role="group" aria-label="Chart, scrolls sideways on '
        f'small screens"><picture>'
        f'<source media="(prefers-color-scheme: dark)" srcset="charts/{name}-dark.svg">'
        f'<img src="charts/{name}-light.svg" alt="{alt}" width="{width}" height="{height}"{wait} '
        f'decoding="async"></picture></figure>'
    )


def chapter(page: Page) -> str:
    text = page.text
    names = [name for name, _alt in PICTURE.findall(text)]
    text = PICTURE.sub(lambda m: figure(m[1], m[2], m[1] == names[0]), text)
    title, _, rest = text.partition("\n")
    intro, _, body = rest.strip().partition("\n\n")
    html = to_html(body)
    html = html.replace(
        "<table>", '<div class="table" tabindex="0" role="group" aria-label="Table"><table>'
    )
    html = html.replace("</table>", "</table></div>")

    def heading(match: re.Match) -> str:
        label = match[1]
        number = re.match(r"(\d+\.\d+) (.*)", label)
        if number:
            anchor = "s" + number[1].replace(".", "-")
            return f'<h2 id="{anchor}"><span>{number[1]}</span> {number[2]}</h2>'
        anchor = re.sub(r"[^a-z]+", "-", unescape(label).lower()).strip("-")
        return f'<h2 id="{anchor}">{label}</h2>'

    html = re.sub(r"<h2>(.*?)</h2>", heading, html)
    everyone = pages()
    before = everyone[page.number - 2] if page.number > 1 else None
    after = everyone[page.number] if page.number < len(everyone) else None

    def stop(target: Page | None, label: str) -> str:
        if target is None:
            return f'<a href="./#chapters"><small>{label}</small>All nine chapters</a>'
        return (
            f'<a href="{target.file}" style="--c:{target.colour}"><small>{label}</small>'
            f"{escape(target.title)}</a>"
        )

    inside = f"""<article style="--c:{page.colour}">
<header class="opening">
  <p>Chapter {page.number} of {len(everyone)}</p>
  <h1>{escape(re.sub(r"^# [0-9]+[.] ", "", title))}</h1>
  <div class="intro">{to_html(intro)}</div>
</header>
<div class="body">
{html}
</div>
</article>
<nav class="onward" aria-label="Next and previous chapters">
  {stop(before, "Previous" if before else "Back to")}
  {stop(after, "Next" if after else "Back to")}
</nav>"""
    about = re.sub(r"<[^>]+>", "", to_html(intro)).strip()
    return frame(page.title, unescape(about), inside, page.file, page.number)


def home() -> str:
    found = city_map.results()
    found["route_colours"] = city_map.colour_routes(city_map.read_routes(), len(ROUTES["light"]))
    stops = "".join(
        f'<li style="--c:{p.colour}"><a href="{p.file}">{escape(p.title)}</a>'
        f"<p>{escape(p.summary)}</p></li>"
        for p in pages()
    )
    first = pages()[0]
    body = f"""<section class="hero" aria-labelledby="title">
  {city_map.draw(found, "page")}
  <div class="sign">
    <h1 id="title">London on hire bikes</h1>
    <p>90+ million journeys since 2017, and what weather, strikes and COVID did to them.</p>
    <a class="go" href="{first.file}">Start with the Tube strikes</a>
  </div>
</section>
<div class="wrap">
  <p class="lead">Every Santander Cycles journey since 2017, checked and charted. Each chapter \
also says what the data can’t tell us.</p>
  <p class="key">On the map: yellow dots are the {city_map.BUSIEST} busiest hire stations, grey \
dots are the rest, and the coloured lines are TfL’s cycle routes.</p>
  <h2 id="chapters">Nine stops</h2>
  <ol class="line">{stops}</ol>
</div>"""
    return frame(TITLE, ABOUT, body, "")


def sources() -> str:
    register = yaml.safe_load(SOURCES_FILE.read_text(encoding="utf-8"))
    rows = "".join(
        f'<tr><td><a href="{GITHUB}/blob/main/data/{folder}/{name}">{name}</a></td>'
        f"<td>{escape(entry['title'])}</td><td>{escape(entry['provider'])}</td>"
        f"<td>{escape(entry['licence'])}</td></tr>"
        for folder in ("processed", "manual")
        for name, entry in register[folder].items()
    )
    body = f"""<article>
<header class="opening">
  <h1>Data and sources</h1>
  <div class="intro"><p>Everything here is built from open data, and the code is public. You can \
check any number, or build on it.</p></div>
</header>
<div class="body">
<h2 id="credits">Credits</h2>
<ul>
  <li><strong>Journeys, stations and cycle routes:</strong> Powered by TfL Open Data. Contains OS \
data © Crown copyright and database rights 2016 and Geomni UK Map data © and database rights \
[2019]. Used under TfL’s <a href="https://tfl.gov.uk/corporate/terms-and-conditions/\
transport-data-service">transport data terms</a>.</li>
  <li><strong>Weather:</strong> <a href="https://open-meteo.com/">Weather data by \
Open-Meteo.com</a>, <a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a>, based on \
ERA5 from the Copernicus Climate Change Service. Times and rain hours were adjusted.</li>
  <li><strong>City maps:</strong> © <a href="https://www.openstreetmap.org/copyright">\
OpenStreetMap contributors</a>, under the <a href="https://opendatacommons.org/licenses/odbl/">\
Open Database Licence</a>.</li>
  <li><strong>Parks:</strong> Contains Ordnance Survey data © Crown copyright and database right \
2026, under the <a href="https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/">\
Open Government Licence v3.0</a>.</li>
  <li><strong>Thames and some closed stations:</strong> the \
<a href="https://github.com/Nowosad/spData">spData</a> package.</li>
  <li><strong>Vélib’ trips:</strong> Ville de Paris, Bilan des déplacements 2025.</li>
  <li><strong>Charts:</strong> <a href="{BEZEL_CHARTS}">Bezel Charts</a>. <strong>Fonts:</strong> \
Overpass and Overpass Mono, under the SIL Open Font License.</li>
</ul>
<p>This is an independent project. It isn’t affiliated with or endorsed by TfL or Santander.</p>
<h2 id="tables">Every table</h2>
<p>The code is under the MIT licence. The data keeps its own terms, shown here. The \
<a href="{GITHUB}/blob/main/data/sources.yaml">source register</a> has the caveats too, and the \
<a href="{GITHUB}/blob/main/data/COVERAGE.md">data audit</a> lists the checks and outages.</p>
<div class="table" tabindex="0" role="group" aria-label="Table"><table>
<thead><tr><th scope="col">Table</th><th scope="col">What’s in it</th><th scope="col">From</th>\
<th scope="col">Licence</th></tr></thead>
<tbody>{rows}</tbody></table></div>
<h2 id="privacy">Privacy</h2>
<p>This site has no cookies, analytics, forms or adverts, and loads nothing from other websites. \
It’s hosted on GitHub Pages, and <a href="https://docs.github.com/en/pages/\
getting-started-with-github-pages/what-is-github-pages">GitHub logs visitors’ IP addresses</a> for \
security. The journey data has no names or rider details.</p>
<h2 id="corrections">Found a mistake?</h2>
<p>Please <a href="{GITHUB}/issues">open an issue on GitHub</a>. Corrections to station names and \
strikes are especially welcome.</p>
</div>
</article>"""
    about = (
        "Where the data comes from, the licence of every table, and how this site treats privacy."
    )
    return frame("Data and sources", about, body, "data-and-sources.html")


def lost() -> str:
    body = """<article><header class="opening">
  <h1>This stop doesn’t exist</h1>
  <div class="intro"><p>The page may have moved. <a href="/london-cycling-in-charts/">Go back to \
the map</a>.</p></div>
</header></article>"""
    # GitHub shows this page at any address, so its links must not depend on where it is.
    page = frame("Page not found", "This page doesn’t exist.", body, "404.html")
    page = re.sub(
        r'<link rel="canonical"[^>]*>\n', '<meta name="robots" content="noindex">\n', page
    )
    return re.sub(r'(href)="(?!https?:|data:|#|/)(?:\./)?', r'\1="/london-cycling-in-charts/', page)


# ── Output ───────────────────────────────────────────────────────────────────


def outputs() -> dict[Path, str]:
    """Every text file in docs/, as {path: text}."""
    files = {
        DOCS / "index.html": home(),
        DOCS / "data-and-sources.html": sources(),
        DOCS / "404.html": lost(),
        DOCS / "assets" / "style.css": style(),
        DOCS / ".nojekyll": "",
    }
    files |= {DOCS / page.file: chapter(page) for page in pages()}
    addresses = "".join(
        f"<url><loc>{SITE}{file}</loc></url>\n"
        for file in ("", *(p.file for p in pages()), "data-and-sources.html")
    )
    files[DOCS / "sitemap.xml"] = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        f'<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n{addresses}</urlset>\n'
    )
    used = {name for page in pages() for name, _alt in PICTURE.findall(page.text)}
    for name in sorted(used):
        for mode in MODES:
            chart = f"{name}-{mode}.svg"
            files[DOCS / "charts" / chart] = (CHARTS / chart).read_text(encoding="utf-8")
    for path in (ASSETS / "fonts").glob("*.txt"):
        files[DOCS / "assets" / "fonts" / path.name] = path.read_text(encoding="utf-8")
    return files


def copies() -> dict[Path, Path]:
    """Files copied as they are, as {to: from}."""
    fonts = {DOCS / "assets" / "fonts" / p.name: p for p in (ASSETS / "fonts").glob("*.woff2")}
    return fonts | {DOCS / "social-preview.png": ASSETS / "social-preview.png"}


def write() -> int:
    files, copied = outputs(), copies()
    if DOCS.exists():
        shutil.rmtree(DOCS)
    for path, text in files.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    for target, source in copied.items():
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)
    return len(files) + len(copied)
