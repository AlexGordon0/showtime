import json
import re
import time
from collections.abc import Callable
from copy import deepcopy
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

import httpx
import pytest

from showtime.scrapers import SCRAPERS, everyman
from showtime.scrapers.base import USER_AGENT, ScraperError
from showtime.scrapers.everyman import (
    CINEMAS_PATH,
    FILMS_PATH,
    SCHEDULE_PATH,
    EverymanClient,
    parse_cinemas,
    parse_films,
    parse_showtimes,
)
from showtime.timeutil import LONDON

FIXTURES: Path = Path(__file__).resolve().parent.parent / "fixtures"
CINEMAS_JSON = json.loads((FIXTURES / "everyman" / "cinemas.json").read_text())
SCHEDULE_JSON = json.loads((FIXTURES / "everyman" / "schedule.json").read_text())
FILMS_JSON = json.loads((FIXTURES / "everyman" / "films.json").read_text())

CINEMAS = parse_cinemas(CINEMAS_JSON)
SHOWTIMES = parse_showtimes(SCHEDULE_JSON, parse_films(FILMS_JSON))
FILM_IDS = set(SCHEDULE_JSON["G01VT"]["schedule"])

Handler = Callable[[httpx.Request], httpx.Response]


@pytest.fixture(autouse=True)
def no_throttle(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(everyman, "MIN_REQUEST_INTERVAL", 0)


def make_client(handler: Handler) -> EverymanClient:
    return EverymanClient(transport=httpx.MockTransport(handler))


def movies_response(request: httpx.Request) -> httpx.Response:
    """Answer like the real endpoint: unknown film ids are silently left out."""
    wanted = request.url.params.get_list("ids")
    return httpx.Response(200, json=[m for m in FILMS_JSON if m["id"] in wanted])


def schedule_of(cinema_id: str, *film_ids: str) -> dict[str, Any]:
    """A schedule response for any cinema, using some of Bath's films."""
    schedule = SCHEDULE_JSON["G01VT"]["schedule"]
    return {cinema_id: {"schedule": {fid: schedule[fid] for fid in film_ids}}}


def test_everyman_is_registered() -> None:
    assert SCRAPERS["everyman"] is EverymanClient
    assert EverymanClient.slug == "everyman"
    assert EverymanClient.name == "Everyman"
    assert EverymanClient.website == "https://www.everymancinema.com"


def test_fetch_cinemas() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json=CINEMAS_JSON)

    with make_client(handler) as client:
        assert client.fetch_cinemas() == CINEMAS

    [request] = seen
    assert request.url.host == "www.everymancinema.com"
    assert request.url.path == CINEMAS_PATH
    assert request.headers["user-agent"] == USER_AGENT


def test_fetch_showtimes() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        if request.url.path == SCHEDULE_PATH:
            return httpx.Response(200, json=SCHEDULE_JSON)
        return movies_response(request)

    with make_client(handler) as client:
        showtimes = client.fetch_showtimes("G01VT")

    assert len(showtimes) == 358
    assert showtimes == SHOWTIMES

    # All 47 films are looked up in one request, not one request each.
    assert [r.url.path for r in seen] == [SCHEDULE_PATH, FILMS_PATH]
    ids = seen[1].url.params.get_list("ids")
    assert len(ids) == 47
    assert set(ids) == FILM_IDS


def test_schedule_request_parameters() -> None:
    seen: list[httpx.QueryParams] = []

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == SCHEDULE_PATH:
            seen.append(request.url.params)
            return httpx.Response(200, json=SCHEDULE_JSON)
        return movies_response(request)

    with make_client(handler) as client:
        client.fetch_showtimes("G01VT")

    [params] = seen
    assert json.loads(params["theaters"]) == {
        "id": "G01VT",
        "timeZone": "Europe/London",
    }

    # The API returns a 500 if the JSON has spaces, which json.dumps adds by default.
    assert " " not in params["theaters"]

    # The API takes local times without a UTC offset.
    local_time = re.compile(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d")
    assert local_time.fullmatch(params["from"])
    assert local_time.fullmatch(params["to"])

    # Events go on sale about six months ahead, so the range must reach past that.
    now = datetime.now(LONDON).replace(tzinfo=None)
    assert datetime.fromisoformat(params["from"]) <= now
    assert datetime.fromisoformat(params["to"]) >= now + timedelta(days=180)


def test_known_films_are_not_requested_again() -> None:
    schedules = iter(
        [
            schedule_of("G01VT", "4019", "269068"),
            schedule_of("X11DP", "269068", "1000056686"),
            schedule_of("X0712", "4019"),
        ]
    )
    requested: list[set[str]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == SCHEDULE_PATH:
            return httpx.Response(200, json=next(schedules))
        requested.append(set(request.url.params.get_list("ids")))
        return movies_response(request)

    with make_client(handler) as client:
        client.fetch_showtimes("G01VT")
        client.fetch_showtimes("X11DP")
        third = client.fetch_showtimes("X0712")

    # Only new ids are requested, and a cinema with none makes no movies request.
    assert requested == [{"4019", "269068"}, {"1000056686"}]
    assert {s.film.title for s in third} == {"Die Hard"}


def test_cinema_with_no_showings_makes_no_movies_request() -> None:
    # The movies endpoint returns a 500 when it is sent no ids.
    seen: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request.url.path)
        if request.url.path == SCHEDULE_PATH:
            return httpx.Response(200, json=schedule_of("G01VT"))
        return httpx.Response(500, json=None)

    with make_client(handler) as client:
        assert client.fetch_showtimes("G01VT") == []

    assert seen == [SCHEDULE_PATH]


def test_film_missing_from_movies_raises_scraper_error() -> None:
    # Unknown ids are left out of a 200 response, so the scraper has to notice.
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == SCHEDULE_PATH:
            return httpx.Response(200, json=schedule_of("G01VT", "4019", "269068"))
        return httpx.Response(200, json=[m for m in FILMS_JSON if m["id"] == "4019"])

    with make_client(handler) as client, pytest.raises(ScraperError, match="269068"):
        client.fetch_showtimes("G01VT")


def test_cinemas_404_raises_scraper_error() -> None:
    # What a changed Gatsby hash in CINEMAS_PATH would look like.
    with (
        make_client(lambda request: httpx.Response(404)) as client,
        pytest.raises(ScraperError, match="404"),
    ):
        client.fetch_cinemas()


def test_schedule_500_raises_scraper_error() -> None:
    # What the API returns for an unknown cinema id.
    with (
        make_client(lambda request: httpx.Response(500, json=None)) as client,
        pytest.raises(ScraperError, match="500"),
    ):
        client.fetch_showtimes("ZZZZZ")


def test_movies_500_raises_scraper_error() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == SCHEDULE_PATH:
            return httpx.Response(200, json=SCHEDULE_JSON)
        return httpx.Response(500, json=None)

    with make_client(handler) as client, pytest.raises(ScraperError, match="500"):
        client.fetch_showtimes("G01VT")


def test_network_error_raises_scraper_error() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectTimeout("boom", request=request)

    with make_client(handler) as client, pytest.raises(ScraperError) as e_info:
        client.fetch_cinemas()

    assert isinstance(e_info.value.__cause__, httpx.ConnectTimeout)


def test_not_json_response_raises_scraper_error() -> None:
    with (
        make_client(lambda request: httpx.Response(200, text="<html>")) as client,
        pytest.raises(ScraperError, match="JSON"),
    ):
        client.fetch_cinemas()


@pytest.mark.parametrize("body", [None, [], {}, {"data": {}}])
def test_malformed_cinemas_raise_scraper_error(body: Any) -> None:
    with (
        make_client(lambda request: httpx.Response(200, json=body)) as client,
        pytest.raises(ScraperError),
    ):
        client.fetch_cinemas()


@pytest.mark.parametrize("body", [None, [], {"G01VT": {}}, {"G01VT": {"schedule": []}}])
def test_malformed_schedule_raises_scraper_error(body: Any) -> None:
    with (
        make_client(lambda request: httpx.Response(200, json=body)) as client,
        pytest.raises(ScraperError),
    ):
        client.fetch_showtimes("G01VT")


@pytest.mark.parametrize("ticketing", [[], [{"urls": []}]])
def test_session_without_booking_url_raises_scraper_error(ticketing: Any) -> None:
    # Only a ScraperError lets the run skip this cinema and carry on.
    schedule = deepcopy(schedule_of("G01VT", "4019"))
    [sessions, *_] = schedule["G01VT"]["schedule"]["4019"].values()
    sessions[0]["data"]["ticketing"] = ticketing

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == SCHEDULE_PATH:
            return httpx.Response(200, json=schedule)
        return movies_response(request)

    with make_client(handler) as client, pytest.raises(ScraperError):
        client.fetch_showtimes("G01VT")


def test_film_with_null_title_raises_scraper_error() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == SCHEDULE_PATH:
            return httpx.Response(200, json=schedule_of("G01VT", "4019"))
        [film] = movies_response(request).json()
        return httpx.Response(200, json=[film | {"title": None}])

    with make_client(handler) as client, pytest.raises(ScraperError):
        client.fetch_showtimes("G01VT")


def test_requests_are_spaced_out(monkeypatch: pytest.MonkeyPatch) -> None:
    # A fake clock, so the test doesn't really wait.
    now = 100.0
    started: list[float] = []

    def sleep(seconds: float) -> None:
        nonlocal now
        now += seconds

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal now
        started.append(now)
        now += 0.25  # each response takes a quarter of a second
        if request.url.path == CINEMAS_PATH:
            return httpx.Response(200, json=CINEMAS_JSON)
        if request.url.path == SCHEDULE_PATH:
            return httpx.Response(200, json=SCHEDULE_JSON)
        return movies_response(request)

    monkeypatch.setattr(everyman, "MIN_REQUEST_INTERVAL", 1.0)
    monkeypatch.setattr(time, "monotonic", lambda: now)
    monkeypatch.setattr(time, "sleep", sleep)

    with make_client(handler) as client:
        client.fetch_cinemas()
        client.fetch_showtimes("G01VT")

    assert started == [100.0, 101.0, 102.0]
