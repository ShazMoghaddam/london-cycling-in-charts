"""TfL's list of journey files: which exist, the dates each covers, and any missing days."""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from urllib.parse import quote

from .config import FILES_URL, FIRST_DAY, LISTING_URL
from .http import Fetcher

# Most names look like "60JourneyDataExtract31May2017-06Jun2017.csv", but some have spaces in them
# and the summer 2018 ones spell out "June" and "July".
DAY = r"\d{1,2}[A-Za-z]{3,9}\d{4}"
NAME = re.compile(
    rf"^\d+\s*Journey\s*Data\s*Extract\s*(?P<first>{DAY})\s*-\s*(?P<last>{DAY})\.(csv|xlsx)$"
)
XML_NAMESPACE = {"s3": "http://s3.amazonaws.com/doc/2006-03-01/"}


@dataclass(frozen=True, order=True)
class JourneyFile:
    first_day: date
    last_day: date
    name: str
    size: int

    @property
    def url(self) -> str:
        return f"{FILES_URL}usage-stats/{quote(self.name)}"

    @property
    def stem(self) -> str:
        """A name for the converted file. TfL used number 378 twice, so dates are safer."""
        return f"{self.first_day:%Y-%m-%d}_{self.last_day:%Y-%m-%d}"


def parse_name(name: str, size: int = 0) -> JourneyFile | None:
    match = NAME.match(name)
    if not match:
        return None
    return JourneyFile(parse_day(match["first"]), parse_day(match["last"]), name, size)


def parse_day(text: str) -> date:
    """Read "05June2018" or "05Jun2018" as a date."""
    day, month, year = re.match(r"(\d+)([A-Za-z]{3})[A-Za-z]*(\d{4})", text).groups()
    return datetime.strptime(f"{day}{month}{year}", "%d%b%Y").date()


def parse_listing(xml: str) -> tuple[list[tuple[str, int]], str | None]:
    """File names and sizes from one page of the listing, and the token for the next page."""
    root = ET.fromstring(xml)
    files = [
        (
            item.findtext("s3:Key", "", XML_NAMESPACE).removeprefix("usage-stats/"),
            int(item.findtext("s3:Size", "0", XML_NAMESPACE)),
        )
        for item in root.findall("s3:Contents", XML_NAMESPACE)
    ]
    return files, root.findtext("s3:NextContinuationToken", None, XML_NAMESPACE)


def journey_files(fetcher: Fetcher, first_day: date = FIRST_DAY) -> list[JourneyFile]:
    """Every journey file that reaches first_day or later, oldest first."""
    params = {"list-type": "2", "prefix": "usage-stats/"}
    found: list[tuple[str, int]] = []
    while True:
        files, token = parse_listing(fetcher.get_text(LISTING_URL, params))
        found += files
        if not token:
            break
        params["continuation-token"] = token
    parsed = (parse_name(name, size) for name, size in found)
    return sorted(f for f in parsed if f and f.last_day >= first_day)


def missing_days(files: list[JourneyFile], first_day: date = FIRST_DAY) -> list[date]:
    """Days between first_day and the newest file that no file covers."""
    covered = {
        f.first_day + timedelta(days=n)
        for f in files
        for n in range((f.last_day - f.first_day).days + 1)
    }
    span = (max(covered) - first_day).days + 1
    return [d for n in range(span) if (d := first_day + timedelta(days=n)) not in covered]
