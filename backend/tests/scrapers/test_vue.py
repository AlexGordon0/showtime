import json
from collections import Counter
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

import pytest

from showtime.scrapers.base import Format, RawCinema, RawFilm, RawShowtime
from showtime.scrapers.vue import (
    _certificate,
    _parse_film,
    parse_cinemas,
    parse_showtimes,
)
from showtime.timeutil import LONDON

FIXTURES: Path = Path(__file__).resolve().parent.parent / "fixtures"
CINEMAS_JSON = json.loads((FIXTURES / "vue" / "cinemas.json").read_text())
SHOWINGS_JSON = json.loads((FIXTURES / "vue" / "showing_groups.json").read_text())

CINEMAS = parse_cinemas(CINEMAS_JSON)
SHOWTIMES = parse_showtimes(SHOWINGS_JSON)


def _cinema(cid: str) -> RawCinema:
    return next(c for c in CINEMAS if c.external_id == cid)


def _film(title: str) -> RawFilm:
    return next(s.film for s in SHOWTIMES if s.film.title == title)


def _session(sid: str) -> RawShowtime:
    return next(s for s in SHOWTIMES if s.external_id == sid)


def test_parse_cinemas_returns_correct_count() -> None:
    assert len(CINEMAS) == 91


def test_parse_showtimes_returns_correct_count() -> None:
    assert len(SHOWTIMES) == 202


def test_cinema_ids_are_unique() -> None:
    assert len({c.external_id for c in CINEMAS}) == len(CINEMAS)


def test_session_ids_are_unique() -> None:
    assert len({s.external_id for s in SHOWTIMES}) == len(SHOWTIMES)


def test_cinema_has_correct_names() -> None:
    cinema_0 = _cinema("10051")
    assert cinema_0.name == "Accrington - The Viaduct"
    assert cinema_0.city == "Accrington"
    cinema_1 = _cinema("10091")
    assert cinema_1.name == "Manchester Printworks"
    assert cinema_1.city == "Manchester (The Printworks)"
    cinema_2 = _cinema("10058")
    assert cinema_2.name == "Swansea - York Street"
    assert cinema_2.city == "Swansea"


def test_random_session_parsed_correctly() -> None:
    showtime = _session("141272")
    assert showtime.external_id == "141272"
    assert showtime.starts_at == datetime(2026, 12, 21, 19, 15, tzinfo=LONDON)
    assert showtime.formats == ()
    assert showtime.screen == "Screen 3"
    assert (
        showtime.booking_url
        == "https://www.myvue.com/book-tickets/summary/10051/HO00020262/141272"
    )


def test_random_film_parsed_correctly() -> None:
    rocky = _film("I Play Rocky")
    assert rocky.title == "I Play Rocky"
    assert rocky.year is None
    assert rocky.runtime_minutes == 128
    assert rocky.certificate == "12A"
    assert (
        rocky.poster_url
        == "https://www.myvue.com/-/media/vuecinemas/img/import/e8ae03e7-805f-4633-86dd-507d68433149_i-play-rocky_posters_iplayrocky_screenres_712px.jpg?rev=7689e6000d084c7c92994efa4af6c5bf"
    )


def test_timezone_is_applied_to_every_start_time() -> None:
    assert all(showtime.starts_at.tzinfo is not None for showtime in SHOWTIMES)


def test_tbc_certificate_is_none() -> None:
    focker = _film("Focker-in-Law")
    assert focker.certificate is None


def test_unknown_runtime_is_none() -> None:
    doomsday = _film("Avengers: Doomsday")
    assert doomsday.runtime_minutes is None


throwaway_showings_json = {
    "result": [
        {
            "showingGroups": [
                {
                    "sessions": [
                        {
                            "sessionId": "100000",
                            "startTime": "2026-07-15T19:30:00",
                            "bookingUrl": "/book-tickets/x",
                            "screenName": "Screen 10",
                            "attributes": [],
                        }
                    ]
                }
            ],
            "filmId": "HO00020283",
            "filmTitle": "The Hunger Games: Sunrise On The Reaping",
            "releaseDate": "2026-11-18T00:00:00",
            "certificate": {"name": "15"},
            "posterImageSrc": "https://www.myvue.com/-/media/vuecinemas/img/import/4e807691-17ef-406a-8ef8-a5bdff8b4e3c_the-hunger-games-sunrise-on-the-reaping_posters_gb_english_sols.jpg?rev=531c4e48f6bb4f7087b26f94435591ac",
            "isDurationUnknown": False,
            "runningTime": 158,
        }
    ]
}


def test_time_works_with_bst() -> None:
    showing = parse_showtimes(throwaway_showings_json)[0]
    assert showing.starts_at.utcoffset() == timedelta(hours=1)


def test_certificate_parsing() -> None:
    assert _certificate("tbc") is None
    assert _certificate("u") == "U"
    assert _certificate("U") == "U"
    assert _certificate("12a") == "12A"
    assert _certificate("12A") == "12A"
    assert _certificate("18") == "18"


def test_film_title_whitespace_is_stripped() -> None:
    # Real Vue data (2026-12-12) had "Jumanji: Open World " with a trailing space,
    # which exact-title matching would treat as a different film.
    data = {
        "filmTitle": "  Jumanji: Open World ",
        "runningTime": 120,
        "isDurationUnknown": False,
        "certificate": {"name": "12a"},
        "posterImageSrc": "https://example.com/poster.jpg",
    }
    assert _parse_film(data).title == "Jumanji: Open World"


def _one_session(*values: str, screen: str = "Screen 1") -> dict[str, Any]:
    session = {
        "sessionId": "100000",
        "startTime": "2027-01-15T19:30:00",
        "bookingUrl": "/book-tickets/x",
        "screenName": screen,
        "attributes": [{"value": value} for value in values],
    }
    film = {
        "filmTitle": "Quibble",
        "runningTime": 120,
        "isDurationUnknown": False,
        "certificate": {"name": "15"},
        "posterImageSrc": "https://example.com/poster.jpg",
        "showingGroups": [{"sessions": [session]}],
    }
    return {"result": [film]}


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("3d", (Format.THREE_D,)),
        ("open-captioned", (Format.SUBTITLED,)),
        ("subtitled", (Format.SUBTITLED,)),
        ("audio", (Format.AUDIO_DESCRIBED,)),
        ("atf", (Format.AUTISM_FRIENDLY,)),
        ("eighteen", (Format.OVER_18,)),
        ("epic", (Format.EPIC,)),
        ("imax", (Format.IMAX,)),
        ("imax1431", (Format.IMAX,)),
        # Sounds like a premium screen, but costs the same as a standard one.
        ("infinity-vision", ()),
        ("some-attribute-added-later", ()),
    ],
)
def test_attributes_are_mapped_to_formats(
    value: str, expected: tuple[Format, ...]
) -> None:
    [showtime] = parse_showtimes(_one_session(value))
    assert showtime.formats == expected


def test_attributes_meaning_the_same_format_are_not_repeated() -> None:
    # Every 1.43:1 session at Manchester Printworks has both.
    [showtime] = parse_showtimes(_one_session("imax", "imax1431"))
    assert showtime.formats == (Format.IMAX,)


def test_epic_comes_from_the_attribute_not_the_screen_name() -> None:
    # Vue shows some live broadcasts on an EPIC screen without selling them as EPIC.
    [showtime] = parse_showtimes(_one_session("event", screen="EPIC"))
    assert showtime.formats == ()


def test_formats_in_real_data() -> None:
    assert Counter(f for s in SHOWTIMES for f in s.formats) == {
        Format.AUDIO_DESCRIBED: 34,
        Format.THREE_D: 9,
        Format.SUBTITLED: 4,
        Format.OVER_18: 4,
        Format.AUTISM_FRIENDLY: 1,
    }


def test_session_can_have_several_formats() -> None:
    assert set(_session("141347").formats) == {Format.AUDIO_DESCRIBED, Format.OVER_18}
