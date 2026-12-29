"""A polite HTTP client for open data.

- One request at a time, with a short pause between requests, so we never overload a server.
- Big files are streamed to disk, and only get their final name once the download is complete, so a
  dropped connection can't leave half a file that looks finished.
- Requests carry a User-Agent that names this project and links to the repo.
"""

from __future__ import annotations

import time
from pathlib import Path

import requests

from .config import USER_AGENT

RETRY_STATUSES = {429, 500, 502, 503, 504}


class IncompleteDownload(requests.RequestException):
    """The connection closed before the whole file arrived."""


class Fetcher:
    def __init__(
        self,
        min_interval: float = 0.5,
        max_retries: int = 4,
        timeout: float = 120.0,
        first_wait: float = 1.0,
    ):
        self.session = requests.Session()
        self.session.headers["User-Agent"] = USER_AGENT
        self.min_interval = min_interval
        self.max_retries = max_retries
        self.timeout = timeout
        self.first_wait = first_wait  # seconds before the first retry, doubling each time
        self._last_request = 0.0

    def get_text(self, url: str, params: dict | None = None) -> str:
        return self._request(url, self._read, params=params)

    def post_text(self, url: str, data: dict) -> str:
        return self._request(url, self._read, method="POST", data=data)

    @staticmethod
    def _read(resp: requests.Response) -> str:
        resp.encoding = "utf-8"
        return resp.text

    def download(self, url: str, path: Path, expected_size: int) -> Path:
        """Stream a file to disk and check that every byte arrived."""
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_name(path.name + ".part")

        def save(resp: requests.Response) -> Path:
            with tmp.open("wb") as out:
                for chunk in resp.iter_content(1 << 20):
                    out.write(chunk)
            size = tmp.stat().st_size
            if size != expected_size:
                raise IncompleteDownload(f"{url}: got {size:,} of {expected_size:,} bytes")
            return tmp.replace(path)

        try:
            return self._request(url, save, stream=True)
        finally:
            tmp.unlink(missing_ok=True)

    def _request(self, url: str, handle, method: str = "GET", **kwargs):
        for attempt in range(self.max_retries + 1):
            wait = self.min_interval - (time.monotonic() - self._last_request)
            if wait > 0:
                time.sleep(wait)
            self._last_request = time.monotonic()
            last_try = attempt == self.max_retries
            try:
                with self.session.request(method, url, timeout=self.timeout, **kwargs) as resp:
                    if resp.status_code not in RETRY_STATUSES or last_try:
                        resp.raise_for_status()
                        return handle(resp)
            except requests.HTTPError:
                raise
            except requests.RequestException:
                if last_try:
                    raise
            time.sleep(self.first_wait * 2**attempt)
        raise AssertionError("unreachable")
