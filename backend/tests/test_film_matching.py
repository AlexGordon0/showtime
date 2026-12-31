"""How ingest decides which film a chain's title belongs to.

Titles are invented on purpose: the tests share the dev database, where a real
title could match a film that has actually been scraped.
"""

import logging
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime

import pytest
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from showtime.ingest import upsert_chain, upsert_cinemas, upsert_showtimes
from showtime.models import Film, FilmAlias, Showtime
from showtime.scrapers.base import RawCinema, RawFilm, RawShowtime
from showtime.timeutil import LONDON


@dataclass
class ChainStub:
    name: str
    slug: str
    website: str = "https://example.com"


# (chain, title, session id) -> the stored showtime
Scrape = Callable[..., Showtime]


@pytest.fixture
def scrape(session: Session) -> Scrape:
    """Ingest one showing of `title` at a cinema belonging to `chain`."""

    def _scrape(chain: str, title: str, external_id: str | None = None) -> Showtime:
        chain_id = upsert_chain(session, ChainStub(chain, f"matching-{chain}"))
        cinemas = [RawCinema(external_id="c1", name="Test Cinema")]
        cinema_id = upsert_cinemas(session, chain_id, cinemas)["c1"]
        external_id = external_id or title
        showtime = RawShowtime(
            film=RawFilm(title=title),
            external_id=external_id,
            starts_at=datetime(2030, 1, 15, 19, 0, tzinfo=LONDON),
        )
        upsert_showtimes(session, cinema_id, [showtime])
        return session.scalars(
            select(Showtime)
            .where(Showtime.cinema_id == cinema_id, Showtime.external_id == external_id)
            .execution_options(populate_existing=True)
        ).one()

    return _scrape


def get_film(session: Session, film_id: int) -> Film:
    return session.get_one(Film, film_id, populate_existing=True)


# --- matching by name and edition -------------------------------------------


@pytest.mark.parametrize(
    ("a", "b"),
    [
        ("Quibble-in-Law", "Quibble In-Law"),
        ("NT Live: Quibble", "National Theatre Live: Quibble"),
        ("Quibble", "Members' Preview: Quibble"),
        # Only one of them gives an edition, in either order.
        ("RBO Cinema Season 2026-27: Quibble", "Royal Ballet and Opera: Quibble"),
        ("Royal Ballet and Opera: Quibble", "RBO Cinema Season 2026-27: Quibble"),
    ],
)
def test_chains_share_a_film(scrape: Scrape, a: str, b: str) -> None:
    assert scrape("one", a).film_id == scrape("two", b).film_id


def test_conflicting_editions_are_different_films(scrape: Scrape) -> None:
    old = scrape("one", "RBO Cinema Season 2025-26: Quibble")
    new = scrape("one", "RBO Cinema Season 2026-27: Quibble")
    assert old.film_id != new.film_id


def test_edition_is_filled_in_once_known(session: Session, scrape: Scrape) -> None:
    film_id = scrape("one", "Quibble").film_id
    assert scrape("two", "Quibble (2003)").film_id == film_id
    assert get_film(session, film_id).edition == "2003"

    # Otherwise this remake would join the 2003 film.
    assert scrape("two", "Quibble (2025)").film_id != film_id


def test_ambiguous_title_gets_its_own_film_and_a_warning(
    scrape: Scrape, caplog: pytest.LogCaptureFixture
) -> None:
    known = {
        scrape("one", "Quibble (1984)").film_id,
        scrape("one", "Quibble (2021)").film_id,
    }
    with caplog.at_level(logging.WARNING):
        ambiguous = scrape("two", "Quibble")

    assert ambiguous.film_id not in known
    [record] = [r for r in caplog.records if r.name == "showtime.ingest"]
    assert record.levelno == logging.WARNING
    assert "Quibble" in record.getMessage()


def test_exact_edition_beats_a_missing_one(scrape: Scrape) -> None:
    scrape("one", "Quibble (1984)")
    expected = scrape("one", "Quibble (2021)").film_id
    scrape("one", "Quibble")  # ambiguous, so stored as a film with no edition

    assert scrape("two", "Quibble (2021)").film_id == expected


# --- aliases ----------------------------------------------------------------


def test_each_chain_title_is_saved_as_an_alias(
    session: Session, scrape: Scrape
) -> None:
    film_id = scrape("one", "Quibble-in-Law").film_id
    scrape("two", "Members' Preview: Quibble In-Law")
    scrape("two", "Members' Preview: Quibble In-Law")  # must not add it twice

    titles = session.scalars(
        select(FilmAlias.raw_title).where(FilmAlias.film_id == film_id)
    ).all()
    assert sorted(titles) == ["Members' Preview: Quibble In-Law", "Quibble-in-Law"]


def test_ambiguous_title_is_not_split_again_on_the_next_scrape(scrape: Scrape) -> None:
    scrape("one", "Quibble (1984)")
    scrape("one", "Quibble (2021)")
    first = scrape("two", "Quibble").film_id
    # A later film makes the name match differently, but the alias still wins.
    scrape("one", "Quibble (2030)")
    assert scrape("two", "Quibble").film_id == first


def test_corrected_alias_is_respected_for_that_chain_only(
    session: Session, scrape: Scrape
) -> None:
    wrong = scrape("one", "Quibble").film_id
    right = scrape("one", "Something Else").film_id
    session.execute(
        update(FilmAlias)
        .where(FilmAlias.film_id == wrong, FilmAlias.raw_title == "Quibble")
        .values(film_id=right)
    )

    # The showing that is already stored moves to the corrected film too.
    assert scrape("one", "Quibble").film_id == right
    assert scrape("two", "Quibble").film_id == wrong


# --- events -----------------------------------------------------------------


def test_event_is_stored_on_the_showtime_not_the_film(
    session: Session, scrape: Scrape
) -> None:
    preview = scrape("one", "Members' Preview: Quibble (2026)")
    normal = scrape("one", "Quibble (2026)")

    assert preview.event == "Members' Preview"
    assert normal.event is None

    film = get_film(session, preview.film_id)
    assert film.title == "Quibble (2026)"
    assert (film.match_name, film.edition) == ("quibble", "2026")


def test_event_is_updated_when_the_showing_changes(scrape: Scrape) -> None:
    assert scrape("one", "Members' Preview: Quibble", "s1").event is not None
    assert scrape("one", "Quibble", "s1").event is None
