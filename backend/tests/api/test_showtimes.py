"""Tests for GET /showtimes.

Test data is placed in 2030, where the real scraped data in the dev database
doesn't reach. The one test that has to use today also filters by its own
cinema, so real showtimes (and the 2000-row cap) can't interfere.

Each showtime's `screen` is used as a label, so assertions read as a list of
names in response order.
"""

import datetime as dt
import itertools
from collections.abc import Callable
from contextlib import AbstractContextManager
from dataclasses import dataclass
from typing import Any

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from showtime.ingest import upsert_chain, upsert_cinemas, upsert_showtimes
from showtime.models import Film
from showtime.scrapers.base import Format, RawCinema, RawFilm, RawShowtime
from showtime.timeutil import LONDON

PREFIX = "API Showtime Film "
DAY = "2030-01-15"

CountQueries = Callable[[], AbstractContextManager[list[str]]]

_session_ids = itertools.count()


@dataclass
class ChainStub:
    name: str = "API Test Chain"
    slug: str = "apitest-showtimes"
    website: str = "https://example.com"


def make_cinemas(session: Session, *external_ids: str) -> dict[str, int]:
    chain_id = upsert_chain(session, ChainStub())
    return upsert_cinemas(
        session,
        chain_id,
        [RawCinema(external_id=e, name=f"API Cinema {e}") for e in external_ids],
    )


def add(
    session: Session,
    cinema_id: int,
    label: str,
    starts_at: dt.datetime,
    film: str = "Main",
    **fields: Any,
) -> None:
    """Add one showtime, identified in responses by its screen (= label)."""
    upsert_showtimes(
        session,
        cinema_id,
        [
            RawShowtime(
                film=RawFilm(title=PREFIX + film),
                external_id=f"api-{next(_session_ids)}",
                starts_at=starts_at,
                screen=label,
                **fields,
            )
        ],
    )


def film_id(session: Session, film: str) -> int:
    return session.execute(
        select(Film.id).where(Film.title == PREFIX + film)
    ).scalar_one()


def at(y: int, m: int, d: int, hour: int = 12, minute: int = 0) -> dt.datetime:
    return dt.datetime(y, m, d, hour, minute, tzinfo=LONDON)


def screens(response: Any) -> list[str]:
    """The labels of the returned showtimes, in response order."""
    assert response.status_code == 200, response.text
    return [s["screen"] for s in response.json()]


# --- which showtimes are listed ---------------------------------------------


def test_lists_only_showtimes_on_the_date(client: TestClient, session: Session) -> None:
    cinema = make_cinemas(session, "c1")["c1"]
    add(session, cinema, "yesterday", at(2030, 1, 14))
    add(session, cinema, "today", at(2030, 1, 15))
    add(session, cinema, "tomorrow", at(2030, 1, 16))

    assert screens(client.get("/showtimes", params={"date": DAY})) == ["today"]


def test_returns_empty_list_when_nothing_is_showing(client: TestClient) -> None:
    response = client.get("/showtimes", params={"date": "2031-01-01"})

    assert response.status_code == 200
    assert response.json() == []


def test_defaults_to_today_in_london(client: TestClient, session: Session) -> None:
    today = dt.datetime.now(LONDON).date()
    tomorrow = today + dt.timedelta(days=1)
    cinema = make_cinemas(session, "c1")["c1"]
    add(session, cinema, "today", at(today.year, today.month, today.day, 23, 59))
    add(session, cinema, "tomorrow", at(tomorrow.year, tomorrow.month, tomorrow.day))

    response = client.get("/showtimes", params={"cinema_id": cinema})

    assert screens(response) == ["today"]


# --- day boundaries ---------------------------------------------------------


def test_day_includes_midnight_and_excludes_next_midnight(
    client: TestClient, session: Session
) -> None:
    cinema = make_cinemas(session, "c1")["c1"]
    add(session, cinema, "prev 23:59", at(2030, 1, 14, 23, 59))
    add(session, cinema, "start 00:00", at(2030, 1, 15, 0, 0))
    add(session, cinema, "end 23:59", at(2030, 1, 15, 23, 59))
    add(session, cinema, "next 00:00", at(2030, 1, 16, 0, 0))

    assert screens(client.get("/showtimes", params={"date": DAY})) == [
        "start 00:00",
        "end 23:59",
    ]


def test_summer_dates_use_london_midnight_not_utc(
    client: TestClient, session: Session
) -> None:
    # 00:30 BST on 1 June is 23:30 UTC on 31 May; it belongs to 1 June.
    cinema = make_cinemas(session, "c1")["c1"]
    add(session, cinema, "late may", at(2030, 5, 31, 23, 30))
    add(session, cinema, "early june", at(2030, 6, 1, 0, 30))

    may = client.get("/showtimes", params={"date": "2030-05-31"})
    june = client.get("/showtimes", params={"date": "2030-06-01"})

    assert screens(may) == ["late may"]
    assert screens(june) == ["early june"]


# --- time window ------------------------------------------------------------


def test_after_excludes_earlier_showtimes(client: TestClient, session: Session) -> None:
    cinema = make_cinemas(session, "c1")["c1"]
    add(session, cinema, "matinee", at(2030, 1, 15, 14))
    add(session, cinema, "evening", at(2030, 1, 15, 20))

    response = client.get("/showtimes", params={"date": DAY, "after": "18:00"})

    assert screens(response) == ["evening"]


def test_before_excludes_later_showtimes(client: TestClient, session: Session) -> None:
    cinema = make_cinemas(session, "c1")["c1"]
    add(session, cinema, "matinee", at(2030, 1, 15, 14))
    add(session, cinema, "evening", at(2030, 1, 15, 20))

    response = client.get("/showtimes", params={"date": DAY, "before": "18:00"})

    assert screens(response) == ["matinee"]


def test_after_is_inclusive_and_before_is_exclusive(
    client: TestClient, session: Session
) -> None:
    cinema = make_cinemas(session, "c1")["c1"]
    add(session, cinema, "at six", at(2030, 1, 15, 18))
    add(session, cinema, "at nine", at(2030, 1, 15, 21))

    response = client.get(
        "/showtimes", params={"date": DAY, "after": "18:00", "before": "21:00"}
    )

    assert screens(response) == ["at six"]


# --- cinema and film filters ------------------------------------------------


def test_cinema_id_filters_to_one_cinema(client: TestClient, session: Session) -> None:
    cinemas = make_cinemas(session, "c1", "c2")
    add(session, cinemas["c1"], "at c1", at(2030, 1, 15, 12))
    add(session, cinemas["c2"], "at c2", at(2030, 1, 15, 13))

    response = client.get(
        "/showtimes", params={"date": DAY, "cinema_id": cinemas["c2"]}
    )

    assert screens(response) == ["at c2"]


def test_cinema_id_can_be_repeated(client: TestClient, session: Session) -> None:
    cinemas = make_cinemas(session, "c1", "c2", "c3")
    add(session, cinemas["c1"], "at c1", at(2030, 1, 15, 12))
    add(session, cinemas["c2"], "at c2", at(2030, 1, 15, 13))
    add(session, cinemas["c3"], "at c3", at(2030, 1, 15, 14))

    response = client.get(
        "/showtimes",
        params={"date": DAY, "cinema_id": [cinemas["c1"], cinemas["c3"]]},
    )

    assert screens(response) == ["at c1", "at c3"]


def test_unknown_cinema_id_returns_empty_list(
    client: TestClient, session: Session
) -> None:
    cinema = make_cinemas(session, "c1")["c1"]
    add(session, cinema, "real", at(2030, 1, 15))

    response = client.get("/showtimes", params={"date": DAY, "cinema_id": 999_999_999})

    assert response.status_code == 200
    assert response.json() == []


def test_film_id_filters_to_one_film(client: TestClient, session: Session) -> None:
    cinema = make_cinemas(session, "c1")["c1"]
    add(session, cinema, "dune 1", at(2030, 1, 15, 12), film="Dune")
    add(session, cinema, "elf", at(2030, 1, 15, 13), film="Elf")
    add(session, cinema, "dune 2", at(2030, 1, 15, 14), film="Dune")

    response = client.get(
        "/showtimes", params={"date": DAY, "film_id": film_id(session, "Dune")}
    )

    assert screens(response) == ["dune 1", "dune 2"]


def test_filters_combine(client: TestClient, session: Session) -> None:
    cinemas = make_cinemas(session, "c1", "c2")
    add(session, cinemas["c1"], "match", at(2030, 1, 15, 20), film="Dune")
    add(session, cinemas["c1"], "too early", at(2030, 1, 15, 12), film="Dune")
    add(session, cinemas["c1"], "wrong film", at(2030, 1, 15, 20), film="Elf")
    add(session, cinemas["c2"], "wrong cinema", at(2030, 1, 15, 20), film="Dune")

    response = client.get(
        "/showtimes",
        params={
            "date": DAY,
            "cinema_id": cinemas["c1"],
            "film_id": film_id(session, "Dune"),
            "after": "18:00",
        },
    )

    assert screens(response) == ["match"]


# --- ordering and limits ----------------------------------------------------


def test_ordered_by_start_time(client: TestClient, session: Session) -> None:
    cinema = make_cinemas(session, "c1")["c1"]
    add(session, cinema, "20:00", at(2030, 1, 15, 20))
    add(session, cinema, "10:00", at(2030, 1, 15, 10))
    add(session, cinema, "15:00", at(2030, 1, 15, 15))

    response = client.get("/showtimes", params={"date": DAY})

    assert screens(response) == ["10:00", "15:00", "20:00"]


def test_simultaneous_showtimes_are_ordered_by_id(
    client: TestClient, session: Session
) -> None:
    cinemas = make_cinemas(session, "c1", "c2")
    add(session, cinemas["c2"], "first inserted", at(2030, 1, 15, 19))
    add(session, cinemas["c1"], "second inserted", at(2030, 1, 15, 19))

    response = client.get("/showtimes", params={"date": DAY})

    ids = [s["id"] for s in response.json()]
    assert ids == sorted(ids)
    assert screens(response) == ["first inserted", "second inserted"]


def test_results_are_capped_at_2000(client: TestClient, session: Session) -> None:
    cinema = make_cinemas(session, "c1")["c1"]
    film = RawFilm(title=PREFIX + "Popular")
    upsert_showtimes(
        session,
        cinema,
        [
            RawShowtime(
                film=film,
                external_id=f"bulk-{i}",
                starts_at=at(2030, 1, 15, 10) + dt.timedelta(seconds=i),
            )
            for i in range(2001)
        ],
    )

    response = client.get("/showtimes", params={"date": DAY})

    assert response.status_code == 200
    assert len(response.json()) == 2000


# --- validation -------------------------------------------------------------


def test_invalid_date_is_422(client: TestClient) -> None:
    assert client.get("/showtimes", params={"date": "banana"}).status_code == 422


def test_invalid_time_is_422(client: TestClient) -> None:
    assert client.get("/showtimes", params={"after": "25:00"}).status_code == 422


def test_non_integer_cinema_id_is_422(client: TestClient) -> None:
    assert client.get("/showtimes", params={"cinema_id": "abc"}).status_code == 422


def test_before_not_later_than_after_is_422(client: TestClient) -> None:
    for before in ("18:00", "20:00"):  # earlier than, and equal to, `after`
        response = client.get(
            "/showtimes", params={"date": DAY, "after": "20:00", "before": before}
        )
        assert response.status_code == 422


def test_time_with_timezone_is_422(client: TestClient) -> None:
    # Mixed with a plain time, this used to crash when the two were compared.
    for params in ({"after": "18:00Z"}, {"after": "18:00Z", "before": "20:00"}):
        response = client.get("/showtimes", params={"date": DAY, **params})
        assert response.status_code == 422


def test_date_without_a_next_day_is_422(client: TestClient) -> None:
    # The end of the range is the next midnight, which Python can't represent.
    assert client.get("/showtimes", params={"date": "9999-12-31"}).status_code == 422


def test_id_too_large_for_the_database_is_422(client: TestClient) -> None:
    for name in ("cinema_id", "film_id"):
        response = client.get("/showtimes", params={"date": DAY, name: 2**31})
        assert response.status_code == 422


# --- response ---------------------------------------------------------------


def test_response_shape(client: TestClient, session: Session) -> None:
    cinema = make_cinemas(session, "c1")["c1"]
    upsert_showtimes(
        session,
        cinema,
        [
            RawShowtime(
                film=RawFilm(
                    title=PREFIX + "Full",
                    year=2030,
                    runtime_minutes=125,
                    certificate="12A",
                    poster_url="https://example.com/poster.jpg",
                ),
                external_id="shape-1",
                starts_at=at(2030, 1, 15, 19, 30),
                formats=(Format.THREE_D,),
                screen="Screen 7",
                booking_url="https://example.com/book/1",
            )
        ],
    )

    [body] = client.get("/showtimes", params={"date": DAY}).json()

    # Exact equality: proves internal fields (external_id, scraped_at, the
    # foreign keys) aren't exposed, and that the nested objects are the slim refs.
    assert body == {
        "id": body["id"],
        "starts_at": body["starts_at"],
        "formats": ["3d"],
        "event": None,
        "screen": "Screen 7",
        "booking_url": "https://example.com/book/1",
        "cinema": {
            "id": cinema,
            "name": "API Cinema c1",
            "chain": {
                "id": body["cinema"]["chain"]["id"],
                "slug": "apitest-showtimes",
                "name": "API Test Chain",
                "website": "https://example.com",
            },
        },
        "film": {
            "id": film_id(session, "Full"),
            "title": PREFIX + "Full",
            "runtime_minutes": 125,
            "certificate": "12A",
        },
    }


def test_event_belongs_to_the_showtime_not_the_film(
    client: TestClient, session: Session
) -> None:
    cinema = make_cinemas(session, "c1")["c1"]
    titles = (PREFIX + "Main", f"After Dark: {PREFIX}Main")
    upsert_showtimes(
        session,
        cinema,
        [
            RawShowtime(
                film=RawFilm(title=title),
                external_id=f"event-{hour}",
                starts_at=at(2030, 1, 15, hour),
            )
            for hour, title in zip((18, 23), titles, strict=True)
        ],
    )

    normal, late = client.get("/showtimes", params={"date": DAY}).json()

    assert normal["event"] is None
    assert late["event"] == "After Dark"
    assert late["film"] == normal["film"]


def test_starts_at_is_an_unambiguous_instant(
    client: TestClient, session: Session
) -> None:
    # 19:30 BST on 1 June is 18:30 UTC.
    cinema = make_cinemas(session, "c1")["c1"]
    add(session, cinema, "summer", at(2030, 6, 1, 19, 30))

    [body] = client.get("/showtimes", params={"date": "2030-06-01"}).json()
    starts_at = dt.datetime.fromisoformat(body["starts_at"])

    assert starts_at.tzinfo is not None  # carries an offset, never naive
    assert starts_at == dt.datetime(2030, 6, 1, 18, 30, tzinfo=dt.UTC)


def test_unknown_fields_are_null_and_formats_empty(
    client: TestClient, session: Session
) -> None:
    cinema = make_cinemas(session, "c1")["c1"]
    upsert_showtimes(
        session,
        cinema,
        [
            RawShowtime(
                film=RawFilm(title=PREFIX + "Bare"),
                external_id="bare-1",
                starts_at=at(2030, 1, 15),
            )
        ],
    )

    [body] = client.get("/showtimes", params={"date": DAY}).json()

    assert body["formats"] == []
    assert body["screen"] is None
    assert body["booking_url"] is None
    assert body["film"]["runtime_minutes"] is None
    assert body["film"]["certificate"] is None


def test_runs_a_single_query(
    client: TestClient, session: Session, count_queries: CountQueries
) -> None:
    cinemas = make_cinemas(session, "c1", "c2")
    add(session, cinemas["c1"], "a", at(2030, 1, 15, 12), film="One")
    add(session, cinemas["c2"], "b", at(2030, 1, 15, 13), film="Two")
    add(session, cinemas["c1"], "c", at(2030, 1, 15, 14), film="Three")

    with count_queries() as statements:
        response = client.get("/showtimes", params={"date": DAY})

    assert len(screens(response)) == 3
    # Showtimes, films and cinemas in one joined SELECT, not 1 + 2N.
    assert len(statements) == 1
