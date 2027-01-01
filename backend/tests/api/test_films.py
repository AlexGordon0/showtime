"""Tests for GET /films.

Test data is placed in 2030 (or filtered by the "API Film" title prefix) so the
real scraped showtimes in the dev database can't affect the results.
"""

import datetime as dt
import itertools
from collections.abc import Callable
from contextlib import AbstractContextManager
from dataclasses import dataclass
from typing import Any

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from showtime.ingest import upsert_chain, upsert_cinemas, upsert_showtimes
from showtime.scrapers.base import RawCinema, RawFilm, RawShowtime
from showtime.timeutil import LONDON

PREFIX = "API Film "

CountQueries = Callable[[], AbstractContextManager[list[str]]]

_session_ids = itertools.count()


@dataclass
class ChainStub:
    name: str = "API Test Chain"
    slug: str = "apitest-films"
    website: str = "https://example.com"


def make_cinemas(session: Session, *external_ids: str) -> dict[str, int]:
    chain_id = upsert_chain(session, ChainStub())
    return upsert_cinemas(
        session,
        chain_id,
        [RawCinema(external_id=e, name=f"API Cinema {e}") for e in external_ids],
    )


def add_film(
    session: Session, cinema_id: int, film: RawFilm | str, *starts: dt.datetime
) -> None:
    raw = RawFilm(title=PREFIX + film) if isinstance(film, str) else film
    upsert_showtimes(
        session,
        cinema_id,
        [
            RawShowtime(film=raw, external_id=f"api-{next(_session_ids)}", starts_at=s)
            for s in starts
        ],
    )


def at(y: int, m: int, d: int, hour: int = 12, minute: int = 0) -> dt.datetime:
    return dt.datetime(y, m, d, hour, minute, tzinfo=LONDON)


def titles(response: Any) -> list[str]:
    """Titles of this test's films, in response order, without the prefix."""
    assert response.status_code == 200, response.text
    return [
        f["title"].removeprefix(PREFIX)
        for f in response.json()
        if f["title"].startswith(PREFIX)
    ]


# --- which films are listed -------------------------------------------------


def test_lists_only_films_showing_on_the_date(
    client: TestClient, session: Session
) -> None:
    cinema = make_cinemas(session, "c1")["c1"]
    add_film(session, cinema, "Today", at(2030, 1, 15))
    add_film(session, cinema, "Tomorrow", at(2030, 1, 16))
    add_film(session, cinema, "Yesterday", at(2030, 1, 14))

    assert titles(client.get("/films", params={"date": "2030-01-15"})) == ["Today"]


def test_returns_empty_list_when_nothing_is_showing(client: TestClient) -> None:
    response = client.get("/films", params={"date": "2031-01-01"})

    assert response.status_code == 200
    assert response.json() == []


def test_film_with_many_showtimes_at_many_cinemas_is_listed_once(
    client: TestClient, session: Session
) -> None:
    cinemas = make_cinemas(session, "c1", "c2")
    add_film(session, cinemas["c1"], "Busy", at(2030, 1, 15, 12), at(2030, 1, 15, 18))
    add_film(session, cinemas["c2"], "Busy", at(2030, 1, 15, 20))

    assert titles(client.get("/films", params={"date": "2030-01-15"})) == ["Busy"]


def test_defaults_to_today_in_london(client: TestClient, session: Session) -> None:
    today = dt.datetime.now(LONDON).date()
    tomorrow = today + dt.timedelta(days=1)
    cinema = make_cinemas(session, "c1")["c1"]
    add_film(session, cinema, "Today", at(today.year, today.month, today.day, 23, 59))
    add_film(
        session, cinema, "Tomorrow", at(tomorrow.year, tomorrow.month, tomorrow.day)
    )

    assert titles(client.get("/films")) == ["Today"]


# --- day boundaries ---------------------------------------------------------


def test_day_includes_midnight_and_excludes_next_midnight(
    client: TestClient, session: Session
) -> None:
    cinema = make_cinemas(session, "c1")["c1"]
    add_film(session, cinema, "A Prev 23:59", at(2030, 1, 14, 23, 59))
    add_film(session, cinema, "B Start 00:00", at(2030, 1, 15, 0, 0))
    add_film(session, cinema, "C End 23:59", at(2030, 1, 15, 23, 59))
    add_film(session, cinema, "D Next 00:00", at(2030, 1, 16, 0, 0))

    assert titles(client.get("/films", params={"date": "2030-01-15"})) == [
        "B Start 00:00",
        "C End 23:59",
    ]


def test_summer_dates_use_london_midnight_not_utc(
    client: TestClient, session: Session
) -> None:
    # 00:30 BST on 1 June is 23:30 UTC on 31 May; it belongs to 1 June.
    cinema = make_cinemas(session, "c1")["c1"]
    add_film(session, cinema, "Late May", at(2030, 5, 31, 23, 30))
    add_film(session, cinema, "Early June", at(2030, 6, 1, 0, 30))

    assert titles(client.get("/films", params={"date": "2030-05-31"})) == ["Late May"]
    assert titles(client.get("/films", params={"date": "2030-06-01"})) == ["Early June"]


# --- time window ------------------------------------------------------------


def test_after_excludes_earlier_films(client: TestClient, session: Session) -> None:
    cinema = make_cinemas(session, "c1")["c1"]
    add_film(session, cinema, "Matinee", at(2030, 1, 15, 14))
    add_film(session, cinema, "Evening", at(2030, 1, 15, 20))

    response = client.get("/films", params={"date": "2030-01-15", "after": "18:00"})

    assert titles(response) == ["Evening"]


def test_before_excludes_later_films(client: TestClient, session: Session) -> None:
    cinema = make_cinemas(session, "c1")["c1"]
    add_film(session, cinema, "Matinee", at(2030, 1, 15, 14))
    add_film(session, cinema, "Evening", at(2030, 1, 15, 20))

    response = client.get("/films", params={"date": "2030-01-15", "before": "18:00"})

    assert titles(response) == ["Matinee"]


def test_after_and_before_form_a_window(client: TestClient, session: Session) -> None:
    cinema = make_cinemas(session, "c1")["c1"]
    add_film(session, cinema, "Morning", at(2030, 1, 15, 10))
    add_film(session, cinema, "Afternoon", at(2030, 1, 15, 15))
    add_film(session, cinema, "Night", at(2030, 1, 15, 22))

    response = client.get(
        "/films", params={"date": "2030-01-15", "after": "12:00", "before": "18:00"}
    )

    assert titles(response) == ["Afternoon"]


def test_after_is_inclusive_and_before_is_exclusive(
    client: TestClient, session: Session
) -> None:
    cinema = make_cinemas(session, "c1")["c1"]
    add_film(session, cinema, "At Six", at(2030, 1, 15, 18))
    add_film(session, cinema, "At Nine", at(2030, 1, 15, 21))

    response = client.get(
        "/films", params={"date": "2030-01-15", "after": "18:00", "before": "21:00"}
    )

    assert titles(response) == ["At Six"]


def test_film_matches_if_any_showtime_is_in_the_window(
    client: TestClient, session: Session
) -> None:
    cinema = make_cinemas(session, "c1")["c1"]
    add_film(session, cinema, "Twice", at(2030, 1, 15, 10), at(2030, 1, 15, 20))

    response = client.get("/films", params={"date": "2030-01-15", "after": "18:00"})

    assert titles(response) == ["Twice"]


# --- validation -------------------------------------------------------------


def test_invalid_date_is_422(client: TestClient) -> None:
    assert client.get("/films", params={"date": "banana"}).status_code == 422


def test_invalid_time_is_422(client: TestClient) -> None:
    assert client.get("/films", params={"after": "25:00"}).status_code == 422


def test_before_not_later_than_after_is_422(client: TestClient) -> None:
    response = client.get(
        "/films", params={"date": "2030-01-15", "after": "20:00", "before": "18:00"}
    )

    assert response.status_code == 422


def test_time_with_timezone_is_422(client: TestClient) -> None:
    # Mixed with a plain time, this used to crash when the two were compared.
    for params in ({"after": "18:00Z"}, {"after": "18:00Z", "before": "20:00"}):
        response = client.get("/films", params={"date": "2030-01-15", **params})
        assert response.status_code == 422


def test_date_without_a_next_day_is_422(client: TestClient) -> None:
    # The end of the range is the next midnight, which Python can't represent.
    assert client.get("/films", params={"date": "9999-12-31"}).status_code == 422


# --- response ---------------------------------------------------------------


def test_films_are_ordered_by_title(client: TestClient, session: Session) -> None:
    cinema = make_cinemas(session, "c1")["c1"]
    for title in ("Charlie", "Alpha", "Bravo"):
        add_film(session, cinema, title, at(2030, 1, 15))

    response = client.get("/films", params={"date": "2030-01-15"})

    assert titles(response) == ["Alpha", "Bravo", "Charlie"]


def test_response_has_every_film_field(client: TestClient, session: Session) -> None:
    cinema = make_cinemas(session, "c1")["c1"]
    film = RawFilm(
        title=PREFIX + "Full",
        year=2030,
        runtime_minutes=125,
        certificate="12A",
        poster_url="https://example.com/poster.jpg",
    )
    add_film(session, cinema, film, at(2030, 1, 15))

    response = client.get("/films", params={"date": "2030-01-15"})

    [body] = [f for f in response.json() if f["title"] == PREFIX + "Full"]
    assert body == {
        "id": body["id"],
        "title": PREFIX + "Full",
        "year": 2030,
        "runtime_minutes": 125,
        "certificate": "12A",
        "poster_url": "https://example.com/poster.jpg",
        "tmdb_id": None,
    }


def test_runs_a_single_query(
    client: TestClient, session: Session, count_queries: CountQueries
) -> None:
    cinema = make_cinemas(session, "c1")["c1"]
    for title in ("One", "Two", "Three"):
        add_film(session, cinema, title, at(2030, 1, 15))

    with count_queries() as statements:
        response = client.get("/films", params={"date": "2030-01-15"})

    assert len(titles(response)) == 3
    assert len(statements) == 1
