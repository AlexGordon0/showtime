from typing import Any

import httpx

from showtime.scrapers.base import (
    Format,
    RawCinema,
    RawFilm,
    RawShowtime,
    ScraperError,
    map_formats,
)
from showtime.scrapers.http import SHAPE_ERRORS, HttpScraper
from showtime.timeutil import parse_london_time

BASE_URL = "https://www.myvue.com"
CINEMAS_PATH = "/api/microservice/showings/cinemas"

_FORMATS: dict[str, Format] = {
    "3d": Format.THREE_D,
    "open-captioned": Format.SUBTITLED,
    "subtitled": Format.SUBTITLED,
    "audio": Format.AUDIO_DESCRIBED,
    "atf": Format.AUTISM_FRIENDLY,
    "eighteen": Format.OVER_18,
    "epic": Format.EPIC,
    "imax": Format.IMAX,
    "imax1431": Format.IMAX,
}


class VueClient(HttpScraper):
    name = "Vue"
    slug = "vue"
    website = BASE_URL

    def __init__(self, transport: httpx.BaseTransport | None = None) -> None:
        super().__init__(transport)
        self._token: str | None = None

    def fetch_cinemas(self) -> list[RawCinema]:
        try:
            return parse_cinemas(self._get(CINEMAS_PATH))
        except SHAPE_ERRORS as e:
            raise ScraperError(f"{self.name}: unexpected response shape") from e

    def fetch_showtimes(self, cinema_external_id: str) -> list[RawShowtime]:
        try:
            path = f"{CINEMAS_PATH}/{cinema_external_id}/films"
            return parse_showtimes(self._get(path, params={"includesSession": "true"}))
        except SHAPE_ERRORS as e:
            raise ScraperError(f"{self.name}: unexpected response shape") from e

    def _get(self, path: str, params: dict[str, str] | None = None) -> dict[str, Any]:
        if self._token is None:
            self._token = self._fetch_token()
        response = self._send(path, params)
        if response.status_code == 401:
            self._token = self._fetch_token()
            response = self._send(path, params)
        self._check_status(response, path)

        body = self._decode_json(response, path)
        if not isinstance(body, dict):
            raise ScraperError(f"{self.name}: JSON from {path} is not a dict")

        if body.get("responseCode") != 0:
            raise ScraperError(
                f"{self.name}: {body.get('responseCode')}: {body.get('errorMessage')}"
            )
        return body

    def _fetch_token(self) -> str:
        response = self._request("/")
        self._check_status(response, "/")
        token = self._http.cookies.get("microservicesToken")
        if token is None:
            raise ScraperError(
                f"{self.name}: homepage response had no microservicesToken cookie"
            )
        return token

    def _send(self, path: str, params: dict[str, str] | None = None) -> httpx.Response:
        headers = {"Authorization": f"Bearer {self._token}"}
        return self._request(path, headers=headers, params=params)


def parse_cinemas(data: dict[str, Any]) -> list[RawCinema]:
    return [
        RawCinema(
            external_id=cinema["cinemaId"],
            name=cinema["fullName"],
            city=cinema["cinemaName"],
        )
        for group in data["result"]
        for cinema in group["cinemas"]
    ]


def parse_showtimes(data: dict[str, Any]) -> list[RawShowtime]:
    return [
        RawShowtime(
            film=_parse_film(film_data),
            external_id=showing["sessionId"],
            starts_at=parse_london_time(showing["startTime"]),
            formats=map_formats((a["value"] for a in showing["attributes"]), _FORMATS),
            screen=showing["screenName"],
            booking_url=BASE_URL + showing["bookingUrl"],
        )
        for film_data in data["result"]
        for showing_group in film_data["showingGroups"]
        for showing in showing_group["sessions"]
    ]


def _parse_film(data: dict[str, Any]) -> RawFilm:
    return RawFilm(
        title=data["filmTitle"].strip(),
        runtime_minutes=_runtime(data),
        certificate=_certificate(data["certificate"]["name"]),
        poster_url=data["posterImageSrc"],
    )


def _runtime(film: dict[str, Any]) -> int | None:
    return None if film["isDurationUnknown"] else film["runningTime"] or None


def _certificate(name: str | None) -> str | None:
    if name is None or name.lower() == "tbc":
        return None
    return name.upper()
