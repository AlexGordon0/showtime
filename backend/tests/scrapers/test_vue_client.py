import json
from pathlib import Path

import httpx
import pytest

from showtime.scrapers import http
from showtime.scrapers.base import USER_AGENT, ScraperError
from showtime.scrapers.vue import (
    CINEMAS_PATH,
    VueClient,
    parse_cinemas,
    parse_showtimes,
)

FIXTURES: Path = Path(__file__).resolve().parent.parent / "fixtures"
CINEMAS_JSON = json.loads((FIXTURES / "vue" / "cinemas.json").read_text())
SHOWINGS_JSON = json.loads((FIXTURES / "vue" / "showing_groups.json").read_text())

CINEMAS = parse_cinemas(CINEMAS_JSON)
SHOWTIMES = parse_showtimes(SHOWINGS_JSON)


@pytest.fixture(autouse=True)
def no_throttle(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(http, "MIN_REQUEST_INTERVAL", 0)


def homepage(token: str = "fresh") -> httpx.Response:
    return httpx.Response(
        200,
        headers={"set-cookie": f"microservicesToken={token}; Path=/"},
    )


def test_fetch_cinemas() -> None:
    seen: list[tuple[str, str | None]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.headers["user-agent"] == USER_AGENT
        seen.append((request.url.path, request.headers.get("authorization")))
        if request.url.path == "/":
            return homepage()
        return httpx.Response(200, json=CINEMAS_JSON)

    with VueClient(transport=httpx.MockTransport(handler)) as client:
        cinemas = client.fetch_cinemas()
    assert len(cinemas) == 91
    assert cinemas == CINEMAS

    assert seen == [
        ("/", None),
        (CINEMAS_PATH, "Bearer fresh"),
    ]


def test_fetch_showtimes() -> None:
    seen: list[tuple[str, str | None]] = []
    showtimes_path = f"{CINEMAS_PATH}/10051/films"

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append((request.url.path, request.url.params.get("includesSession")))
        if request.url.path == "/":
            return homepage()
        return httpx.Response(200, json=SHOWINGS_JSON)

    with VueClient(transport=httpx.MockTransport(handler)) as client:
        showtimes = client.fetch_showtimes("10051")
    assert len(showtimes) == 202
    assert showtimes == SHOWTIMES

    assert seen == [
        ("/", None),
        (showtimes_path, "true"),
    ]


def test_token_is_reused_across_calls() -> None:
    seen: list[tuple[str, str | None]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append((request.url.path, request.headers.get("authorization")))
        if request.url.path == "/":
            return homepage()
        return httpx.Response(200, json={"responseCode": 0, "result": []})

    with VueClient(transport=httpx.MockTransport(handler)) as client:
        client.fetch_cinemas()
        client.fetch_cinemas()

    assert seen == [
        ("/", None),
        (CINEMAS_PATH, "Bearer fresh"),
        (CINEMAS_PATH, "Bearer fresh"),
    ]


def test_401_refetches_token_and_retries_once() -> None:
    tokens = iter(["expired", "fresh"])
    seen: list[tuple[str, str | None]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append((request.url.path, request.headers.get("authorization")))
        if request.url.path == "/":
            return homepage(next(tokens))
        if request.headers["authorization"] == "Bearer expired":
            return httpx.Response(401)
        return httpx.Response(200, json={"responseCode": 0, "result": []})

    with VueClient(transport=httpx.MockTransport(handler)) as client:
        assert client.fetch_cinemas() == []

    assert seen == [
        ("/", None),
        (CINEMAS_PATH, "Bearer expired"),
        ("/", None),
        (CINEMAS_PATH, "Bearer fresh"),
    ]


def test_always_401_raises_scraper_error() -> None:
    seen: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request.url.path)
        if request.url.path == "/":
            return homepage()
        return httpx.Response(401)

    with (
        VueClient(transport=httpx.MockTransport(handler)) as client,
        pytest.raises(ScraperError),
    ):
        client.fetch_cinemas()

    assert seen == ["/", CINEMAS_PATH, "/", CINEMAS_PATH]


def test_500_raises_scraper_error() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/":
            return homepage()
        return httpx.Response(500)

    with (
        VueClient(transport=httpx.MockTransport(handler)) as client,
        pytest.raises(ScraperError, match="500"),
    ):
        client.fetch_cinemas()


def test_network_error_raises_scraper_error() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/":
            return homepage()
        raise httpx.ConnectTimeout("boom", request=request)

    with (
        VueClient(transport=httpx.MockTransport(handler)) as client,
        pytest.raises(ScraperError) as e_info,
    ):
        client.fetch_cinemas()

    assert isinstance(e_info.value.__cause__, httpx.ConnectTimeout)


def test_no_cookie_raises_scraper_error() -> None:
    seen: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request.url.path)
        if request.url.path == "/":
            return httpx.Response(200)
        return httpx.Response(401)

    with (
        VueClient(transport=httpx.MockTransport(handler)) as client,
        pytest.raises(ScraperError, match="microservicesToken"),
    ):
        client.fetch_cinemas()

    assert seen == ["/"]


def test_not_json_response_raises_scraper_error() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/":
            return homepage()
        return httpx.Response(200, text="<html>")

    with (
        VueClient(transport=httpx.MockTransport(handler)) as client,
        pytest.raises(ScraperError, match="JSON"),
    ):
        client.fetch_cinemas()


def test_response_code_not_zero_raises_scraper_error() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/":
            return homepage()
        return httpx.Response(
            200, json={"responseCode": 1, "errorMessage": "Cinema not found"}
        )

    with (
        VueClient(transport=httpx.MockTransport(handler)) as client,
        pytest.raises(ScraperError, match="Cinema not found"),
    ):
        client.fetch_cinemas()


def test_malformed_response_raises_scraper_error() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/":
            return homepage()
        return httpx.Response(200, json={"responseCode": 0})

    with (
        VueClient(transport=httpx.MockTransport(handler)) as client,
        pytest.raises(ScraperError, match="unexpected response shape"),
    ):
        client.fetch_cinemas()
