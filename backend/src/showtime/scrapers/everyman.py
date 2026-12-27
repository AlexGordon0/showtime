import json
import time
from datetime import datetime, timedelta
from json import JSONDecodeError
from typing import Any, Self

import httpx

from showtime.scrapers.base import (
    USER_AGENT,
    Format,
    RawCinema,
    RawFilm,
    RawShowtime,
    ScraperError,
)
from showtime.timeutil import LONDON

MIN_REQUEST_INTERVAL = 1.0  # seconds

BASE_URL = "https://www.everymancinema.com"
CINEMAS_PATH = "/page-data/sq/d/2379724323.json"
FILMS_PATH = "/api/gatsby-source-boxofficeapi/movies"
SCHEDULE_PATH = "/api/gatsby-source-boxofficeapi/schedule"

_TAG_FORMATS: dict[str, Format] = {
    "Format.Projection.3d": Format.THREE_D,
    "Showtime.Accessibility.ClosedCaption": Format.SUBTITLED,
    "Showtime.Accessibility.Subtitled": Format.SUBTITLED,
    "Showtime.Accessibility.AutismFriendly": Format.AUTISM_FRIENDLY,
    "Showtime.Accessibility.SensoryFriendly": Format.AUTISM_FRIENDLY,
}


class EverymanClient:
    name = "Everyman"
    slug = "everyman"
    website = BASE_URL

    def __init__(self, transport: httpx.BaseTransport | None = None) -> None:
        self._http = httpx.Client(
            base_url=BASE_URL,
            headers={
                "User-Agent": USER_AGENT,
                "Accept": "application/json",
            },
            timeout=20,
            follow_redirects=True,
            transport=transport,
        )
        self._last_request_at: float | None = None
        self._films: dict[str, RawFilm] = {}

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *exc: object) -> None:
        self._http.close()

    def fetch_cinemas(self) -> list[RawCinema]:
        try:
            return parse_cinemas(self._get(CINEMAS_PATH))
        except (ValueError, TypeError, LookupError, AttributeError) as e:
            raise ScraperError("Everyman: unexpected response shape") from e

    def fetch_showtimes(self, cinema_external_id: str) -> list[RawShowtime]:
        try:
            today = datetime.now(LONDON).date()
            theatre = {"id": cinema_external_id, "timeZone": "Europe/London"}
            schedule: dict[str, Any] = self._get(
                SCHEDULE_PATH,
                params={
                    "theaters": json.dumps(theatre, separators=(",", ":")),
                    "from": f"{today}T00:00:00",
                    "to": f"{today + timedelta(days=365)}T00:00:00",
                },
            )
            film_ids = schedule[cinema_external_id]["schedule"]
            new_ids = [film_id for film_id in film_ids if film_id not in self._films]
            if new_ids:
                films = parse_films(
                    self._get(
                        FILMS_PATH,
                        params={"ids": new_ids},
                    )
                )
                missing = set(new_ids) - films.keys()
                if missing:
                    raise ScraperError(
                        f"Everyman: no details for films {', '.join(sorted(missing))}"
                    )
                self._films.update(films)

            return parse_showtimes(schedule, self._films)
        except (ValueError, TypeError, LookupError, AttributeError) as e:
            raise ScraperError("Everyman: unexpected response shape") from e

    def _get(self, path: str, params: dict[str, Any] | None = None) -> Any:
        response = self._request(path, params=params)
        self._check_status(response, path)
        try:
            return response.json()
        except JSONDecodeError as e:
            raise ScraperError(f"Everyman: expected JSON from {path}.") from e

    def _request(self, path: str, **kwargs: Any) -> httpx.Response:
        try:
            self._throttle()
            return self._http.get(path, **kwargs)
        except httpx.HTTPError as e:
            raise ScraperError(f"Everyman: request to {path} failed: {e}") from e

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
            raise ScraperError(f"Everyman: request to {path} failed: {e}") from e


def parse_cinemas(data: dict[str, Any]) -> list[RawCinema]:
    return [
        RawCinema(
            external_id=cinema["id"],
            name=cinema["name"],
            city=cinema["practicalInfo"]["location"]["city"],
            postcode=" ".join(cinema["practicalInfo"]["location"]["zip"].split()),
            latitude=cinema["practicalInfo"]["coordinates"]["latitude"],
            longitude=cinema["practicalInfo"]["coordinates"]["longitude"],
        )
        for cinema in data["data"]["allTheater"]["nodes"]
    ]


def parse_films(data: list[dict[str, Any]]) -> dict[str, RawFilm]:
    return {
        film["id"]: RawFilm(
            title=film["title"].strip(),
            runtime_minutes=_runtime(film),
            certificate=film["certificate"],
            poster_url=film["poster"],
        )
        for film in data
    }


def parse_showtimes(
    data: dict[str, Any], films: dict[str, RawFilm]
) -> list[RawShowtime]:
    return [
        RawShowtime(
            film=films[film_id],
            external_id=_uuid(showtime),
            starts_at=datetime.fromisoformat(showtime["startsAt"]).replace(
                tzinfo=LONDON
            ),
            formats=_formats(showtime),
            screen=_screen(showtime),
            booking_url=_booking_url(showtime),
        )
        for theatre in data.values()
        for film_id, dates in theatre["schedule"].items()
        for showtimes in dates.values()
        for showtime in showtimes
    ]


def _runtime(film: dict[str, Any]) -> int | None:
    return film["runtime"] // 60 if film["runtime"] else None


def _uuid(showtime: dict[str, Any]) -> str:
    booking_url = _booking_url(showtime)
    return booking_url.split("/")[-1]


def _formats(showtime: dict[str, Any]) -> tuple[Format, ...]:
    formats = (_TAG_FORMATS.get(tag) for tag in showtime.get("tags", []))
    return tuple(dict.fromkeys(f for f in formats if f is not None))


def _screen(showtime: dict[str, Any]) -> str | None:
    return showtime["screen"]["name"] if "screen" in showtime else None


def _booking_url(showtime: dict[str, Any]) -> str:
    url: str = showtime["data"]["ticketing"][0]["urls"][0].split("?", 1)[0]
    return url
