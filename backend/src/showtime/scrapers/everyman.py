import json
from datetime import datetime, timedelta
from json import JSONDecodeError
from typing import Any

import httpx

from showtime.scrapers.base import (
    Format,
    RawCinema,
    RawFilm,
    RawShowtime,
    ScraperError,
)
from showtime.scrapers.http import SHAPE_ERRORS, HttpScraper
from showtime.timeutil import LONDON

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


class EverymanClient(HttpScraper):
    name = "Everyman"
    slug = "everyman"
    website = BASE_URL

    def __init__(self, transport: httpx.BaseTransport | None = None) -> None:
        super().__init__(transport)
        self._films: dict[str, RawFilm] = {}

    def fetch_cinemas(self) -> list[RawCinema]:
        try:
            return parse_cinemas(self._get(CINEMAS_PATH))
        except SHAPE_ERRORS as e:
            raise ScraperError("Everyman: unexpected response shape") from e

    def fetch_showtimes(self, cinema_external_id: str) -> list[RawShowtime]:
        try:
            today = datetime.now(LONDON).date()
            # spaces in the JSON cause a 500
            theatre = json.dumps(
                {"id": cinema_external_id, "timeZone": "Europe/London"},
                separators=(",", ":"),
            )
            schedule: dict[str, Any] = self._get(
                SCHEDULE_PATH,
                params={
                    "theaters": theatre,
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
        except SHAPE_ERRORS as e:
            raise ScraperError("Everyman: unexpected response shape") from e

    def _get(self, path: str, params: dict[str, Any] | None = None) -> Any:
        response = self._request(path, params=params)
        self._check_status(response, path)
        try:
            return response.json()
        except JSONDecodeError as e:
            raise ScraperError(f"Everyman: expected JSON from {path}.") from e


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
