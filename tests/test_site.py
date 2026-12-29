"""The committed site must match the findings, stand on its own, and work for everyone."""

import re
from html.parser import HTMLParser

import pytest

from cycling import site
from cycling.config import ROOT
from cycling.theme import DESK, MODES, PAPER, palette


class Reader(HTMLParser):
    def __init__(self, text):
        super().__init__()
        self.tags = []
        self.feed(text)

    def handle_starttag(self, tag, attrs):
        self.tags.append((tag, dict(attrs)))

    def all(self, name):
        return [attrs for tag, attrs in self.tags if tag == name]


@pytest.fixture(scope="module")
def html():
    return {p.name: p.read_text(encoding="utf-8") for p in site.DOCS.glob("*.html")}


def test_site_is_up_to_date():
    for path, text in site.outputs().items():
        name = path.relative_to(ROOT)
        assert path.exists() and path.read_text(encoding="utf-8") == text, (
            f"run report/build.py: {name}"
        )
    for target, source in site.copies().items():
        assert target.read_bytes() == source.read_bytes(), f"run report/build.py: {target.name}"


def test_nothing_is_left_over_in_docs():
    expected = {*site.outputs(), *site.copies()}
    found = {p for p in site.DOCS.rglob("*") if p.is_file() and p.name != ".DS_Store"}
    assert found == expected


def test_every_chapter_and_chart_made_it(html):
    assert len(site.pages()) == 9
    for page in site.pages():
        charts = [name for name, _alt in site.PICTURE.findall(page.text)]
        assert charts, page.title
        for name in charts:
            assert f"charts/{name}-light.svg" in html[page.file]
        assert "../" not in html[page.file]
        assert ".md" not in html[page.file]


def test_links_lead_somewhere(html):
    for name, text in html.items():
        page = Reader(text)
        for link in page.all("a"):
            href = link["href"].removeprefix("/london-cycling-in-charts/")
            if href.startswith("https://"):
                continue
            file, _, anchor = href.partition("#")
            target = (
                (file.removeprefix("./") or "index.html") if file or name == "404.html" else name
            )
            assert target in html, f"{name}: {href}"
            if anchor:
                assert f'id="{anchor}"' in html[target], f"{name}: {href}"


def test_nothing_is_loaded_from_another_website(html):
    for name, text in html.items():
        page = Reader(text)
        assert not page.all("script") and not page.all("iframe"), name
        loaded = [t.get("src") for t in page.all("img")]
        loaded += [t.get("srcset") for t in page.all("source")]
        loaded += [t["href"] for t in page.all("link") if t["rel"] not in ("canonical", "icon")]
        assert not [url for url in loaded if url.startswith(("http", "//"))], name
    assert "http" not in site.style()


def test_pages_work_with_a_keyboard_and_a_screen_reader(html):
    for name, text in html.items():
        page = Reader(text)
        assert page.all("html")[0]["lang"] == "en-GB"
        assert len(page.all("h1")) == 1, name
        assert all(image["alt"].strip() for image in page.all("img")), name
        ids = [attrs["id"] for _tag, attrs in page.tags if "id" in attrs]
        assert len(ids) == len(set(ids)), name
        assert page.all("a")[0]["class"] == "skip"


def test_credits_the_licences_ask_for_are_shown(html):
    text = html["data-and-sources.html"]
    for credit in (
        "Powered by TfL Open Data",
        "Contains OS data © Crown copyright and database rights 2016",
        "Weather data by Open-Meteo.com",
        "OpenStreetMap contributors",
        "Contains Ordnance Survey data © Crown copyright and database right 2026",
    ):
        assert credit in text


def test_summaries_only_quote_numbers_from_their_chapter():
    """The README's one-line summaries are also on the home page, and are written by hand."""
    for page in site.pages():
        for number in re.findall(r"\d+(?=%| mm)", page.summary):
            assert re.search(rf"\b{number}(\.\d+)?(%| mm)", page.text), (page.title, number)


def test_text_is_readable_on_the_page_behind_the_charts():
    def light(colour):
        parts = [int(colour[i : i + 2], 16) / 255 for i in (1, 3, 5)]
        r, g, b = (c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in parts)
        return 0.2126 * r + 0.7152 * g + 0.0722 * b

    def contrast(a, b):
        high, low = sorted((light(a), light(b)), reverse=True)
        return (high + 0.05) / (low + 0.05)

    for mode in MODES:
        assert contrast(PAPER[mode]["fg"], DESK[mode]) > 7
        assert contrast(PAPER[mode]["muted"], DESK[mode]) > 4.5
        # Chapter numbers are large text, which needs 3.
        assert all(contrast(colour, DESK[mode]) > 3 for colour in palette(mode))
        # Footer words over the slope.
        assert contrast(PAPER[mode]["tile"], palette(mode)[3]) > 4.5
