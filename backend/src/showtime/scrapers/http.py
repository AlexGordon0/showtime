import time
from json import JSONDecodeError
from typing import Any, Self

import httpx

from showtime.scrapers.base import USER_AGENT, ScraperError

MIN_REQUEST_INTERVAL = 1.0  # seconds

SHAPE_ERRORS = (ValueError, TypeError, LookupError, AttributeError)


class HttpScraper:
    name: str
    website: str

    def __init__(self, transport: httpx.BaseTransport | None = None) -> None:
        self._http = httpx.Client(
            base_url=self.website,
            headers={
                "User-Agent": USER_AGENT,
                "Accept": "application/json",
            },
            timeout=20,
            follow_redirects=True,
            transport=transport,
        )
        self._last_request_at: float | None = None

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *exc: object) -> None:
        self._http.close()

    def _request(self, path: str, **kwargs: Any) -> httpx.Response:
        try:
            self._throttle()
            return self._http.get(path, **kwargs)
        except httpx.HTTPError as e:
            raise ScraperError(f"{self.name}: request to {path} failed: {e}") from e

    def _throttle(self) -> None:
        if self._last_request_at is not None:
            time_elapsed = time.monotonic() - self._last_request_at
            if time_elapsed < MIN_REQUEST_INTERVAL:
                time.sleep(MIN_REQUEST_INTERVAL - time_elapsed)
        self._last_request_at = time.monotonic()

    def _check_status(self, response: httpx.Response, path: str) -> None:
        try:
            response.raise_for_status()
        except httpx.HTTPStatusError as e:
            raise ScraperError(f"{self.name}: request to {path} failed: {e}") from e

    def _decode_json(self, response: httpx.Response, path: str) -> Any:
        try:
            return response.json()
        except JSONDecodeError as e:
            raise ScraperError(f"{self.name}: expected JSON from {path}") from e
