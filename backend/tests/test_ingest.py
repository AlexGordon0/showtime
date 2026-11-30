import dataclasses
from datetime import datetime
from typing import Any
from zoneinfo import ZoneInfo

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from showtime.ingest import upsert_chain, upsert_cinemas, upsert_showtimes
from showtime.models import Cinema, Film, Showtime
from showtime.scrapers.base import RawCinema, RawFilm, RawShowtime

LONDON = ZoneInfo("Europe/London")


class FakeChain:
    name = "Test Chain"
    slug = "test"
    website = "https://example.com"


@pytest.fixture
def chain_id(session: Session) -> int:
    return upsert_chain(session, FakeChain())


@pytest.fixture
def cinema_id(session: Session, chain_id: int) -> int:
    return upsert_cinemas(session, chain_id, [make_cinema("c1")])["c1"]


def make_film(**overrides: Any) -> RawFilm:
    base = RawFilm(title="Test Film")
    return dataclasses.replace(base, **overrides)


def make_cinema(external_id: str, **overrides: Any) -> RawCinema:
    base = RawCinema(external_id=external_id, name="Test Cinema")
    return dataclasses.replace(base, **overrides)


def make_showtime(external_id: str, **overrides: Any) -> RawShowtime:
    base = RawShowtime(
        film=make_film(),
        external_id=external_id,
        starts_at=datetime(2026, 12, 1, 19, 0, tzinfo=LONDON),
        screen="Screen 1",
    )
    return dataclasses.replace(base, **overrides)


def test_upsert_chain_is_idempotent(session: Session) -> None:
    chain_id1 = upsert_chain(session, FakeChain())
    chain_id2 = upsert_chain(session, FakeChain())
    assert chain_id1 == chain_id2


def test_upsert_showtimes_is_idempotent(
    session: Session, cinema_id: int, vue_showtimes: tuple[RawShowtime, ...]
) -> None:
    showtime_count_stmt = (
        select(func.count())
        .select_from(Showtime)
        .where(Showtime.cinema_id == cinema_id)
    )

    upsert_showtimes(session, cinema_id, vue_showtimes)
    assert session.execute(showtime_count_stmt).scalar_one() == 202
    upsert_showtimes(session, cinema_id, vue_showtimes)
    assert session.execute(showtime_count_stmt).scalar_one() == 202


def test_upsert_showtimes_changes_rows_in_place(
    session: Session, cinema_id: int
) -> None:
    get_screen_stmt = select(Showtime.screen).where(
        Showtime.cinema_id == cinema_id, Showtime.external_id == "1"
    )

    upsert_showtimes(session, cinema_id, [make_showtime("1", screen="Screen 4")])
    assert session.execute(get_screen_stmt).scalar_one() == "Screen 4"

    upsert_showtimes(session, cinema_id, [make_showtime("1", screen="Screen 6")])
    assert session.execute(get_screen_stmt).scalar_one() == "Screen 6"


def test_upsert_cinemas_creates_rows(session: Session, chain_id: int) -> None:
    cinemas = [
        make_cinema("c1", name="Test Cinema 1"),
        make_cinema("c2", name="Test Cinema 2"),
    ]
    mapping = upsert_cinemas(session, chain_id, cinemas)

    assert set(mapping) == {c.external_id for c in cinemas}

    cinema1 = session.get(Cinema, mapping["c1"])
    assert cinema1 is not None
    assert cinema1.name == "Test Cinema 1"

    cinema2 = session.get(Cinema, mapping["c2"])
    assert cinema2 is not None
    assert cinema2.name == "Test Cinema 2"


def test_upsert_cinemas_changes_rows_in_place(session: Session, chain_id: int) -> None:
    get_name_stmt = select(Cinema.name).where(
        Cinema.chain_id == chain_id, Cinema.external_id == "1"
    )

    upsert_cinemas(session, chain_id, [make_cinema("1", name="Test Cinema 1")])
    assert session.execute(get_name_stmt).scalar_one() == "Test Cinema 1"

    upsert_cinemas(session, chain_id, [make_cinema("1", name="Test Cinema 2")])
    assert session.execute(get_name_stmt).scalar_one() == "Test Cinema 2"


def test_same_film_at_different_cinemas_creates_one_film(
    session: Session, chain_id: int
) -> None:
    cinemas = [
        make_cinema("c1", name="Test Cinema 1"),
        make_cinema("c2", name="Test Cinema 2"),
    ]
    mapping = upsert_cinemas(session, chain_id, cinemas)
    upsert_showtimes(session, mapping["c1"], [make_showtime("1")])
    upsert_showtimes(session, mapping["c2"], [make_showtime("2")])

    film_id1 = session.execute(
        select(Showtime.film_id).where(Showtime.external_id == "1")
    ).scalar_one()
    film_id2 = session.execute(
        select(Showtime.film_id).where(Showtime.external_id == "2")
    ).scalar_one()
    assert film_id1 == film_id2


def test_empty_cinemas_returns_empty(session: Session, chain_id: int) -> None:
    assert upsert_cinemas(session, chain_id, []) == {}


def test_empty_showtimes_returns_zero(session: Session, cinema_id: int) -> None:
    assert upsert_showtimes(session, cinema_id, []) == 0


def test_film_fills_null_fields(session: Session, cinema_id: int) -> None:
    upsert_showtimes(
        session,
        cinema_id,
        [make_showtime("1", film=make_film(certificate=None))],
    )

    select_certificate_stmt = select(Film.certificate).where(Film.title == "Test Film")

    assert session.execute(select_certificate_stmt).scalar_one() is None

    upsert_showtimes(
        session,
        cinema_id,
        [make_showtime("1", film=make_film(certificate="15"))],
    )
    assert session.execute(select_certificate_stmt).scalar_one() == "15"


def test_film_does_not_overwrite_existing_fields(
    session: Session, cinema_id: int
) -> None:
    upsert_showtimes(
        session,
        cinema_id,
        [make_showtime("1", film=make_film(certificate="12A"))],
    )

    select_certificate_stmt = select(Film.certificate).where(Film.title == "Test Film")

    assert session.execute(select_certificate_stmt).scalar_one() == "12A"

    upsert_showtimes(
        session,
        cinema_id,
        [make_showtime("1", film=make_film(certificate="15"))],
    )
    assert session.execute(select_certificate_stmt).scalar_one() == "12A"
