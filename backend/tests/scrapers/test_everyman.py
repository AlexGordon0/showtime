import json
from copy import deepcopy
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

import pytest

from showtime.scrapers.base import Format, RawCinema, RawFilm, RawShowtime
from showtime.scrapers.everyman import parse_cinemas, parse_films, parse_showtimes
from showtime.timeutil import LONDON

FIXTURES: Path = Path(__file__).resolve().parent.parent / "fixtures"
CINEMAS_JSON = json.loads((FIXTURES / "everyman" / "cinemas.json").read_text())
SCHEDULE_JSON = json.loads((FIXTURES / "everyman" / "schedule.json").read_text())
FILMS_JSON = json.loads((FIXTURES / "everyman" / "films.json").read_text())

CINEMAS = parse_cinemas(CINEMAS_JSON)
FILMS = parse_films(FILMS_JSON)
SHOWTIMES = parse_showtimes(SCHEDULE_JSON, FILMS)

BOOKING_URL = "https://purchase.everymancinema.com/launch/ticketing/"


def _cinema(cid: str) -> RawCinema:
    return next(c for c in CINEMAS if c.external_id == cid)


def _session(sid: str) -> RawShowtime:
    return next(s for s in SHOWTIMES if s.external_id == sid)


def _one_session(**changes: Any) -> dict[str, Any]:
    """A schedule response with a single session, for cases the fixture lacks."""
    session: dict[str, Any] = {
        "id": "1-2026-12-24 10:00:00-Format.Projection.Digital",
        "startsAt": "2026-12-24T10:00:00",
        "tags": ["Format.Projection.Digital"],
        "isExpired": False,
        "data": {
            "ticketing": [
                {
                    "urls": [BOOKING_URL + "3e622513-1ce2-597f-b1af-50b4a96d4978"],
                    "type": "DESKTOP",
                    "provider": "default",
                }
            ]
        },
        "occupancy": {"rate": 10},
        "screen": {"name": "4"},
        "nextShowtimes": [],
    }
    session.update(changes)
    day = session["startsAt"][:10]
    return {"X11DP": {"schedule": {"1": {day: [session]}}}}


ONE_FILM = {"1": RawFilm(title="Elf")}


# Cinemas


def test_parse_cinemas_returns_correct_count() -> None:
    assert len(CINEMAS) == 49


def test_cinema_ids_are_unique() -> None:
    assert len({c.external_id for c in CINEMAS}) == len(CINEMAS)


def test_cinema_parsed_correctly() -> None:
    assert _cinema("G01VT") == RawCinema(
        external_id="G01VT",
        name="Bath",
        city="Bath",
        postcode="BA1 1SS",
        latitude=51.3783,
        longitude=-2.3584,
    )


def test_cinema_name_and_city_can_differ() -> None:
    cinema = _cinema("X06ZW")
    assert cinema.name == "Hampstead"
    assert cinema.city == "London"


def test_postcode_spacing_is_normalised() -> None:
    # Everyman sends Marlow's postcode as "SL7  1BE", with two spaces.
    assert _cinema("G01RL").postcode == "SL7 1BE"


# Films


def test_parse_films_is_keyed_by_film_id() -> None:
    assert set(FILMS) == set(SCHEDULE_JSON["G01VT"]["schedule"])
    assert len(FILMS) == 47


def test_film_parsed_correctly() -> None:
    # `release` is often a re-release date, so year stays unknown.
    assert FILMS["4019"] == RawFilm(
        title="Die Hard",
        year=None,
        runtime_minutes=132,
        certificate="15",
        poster_url="https://cms-assets.webediamovies.pro/production/279/37320682659b2c990bbb4588c6377add.jpg",
    )


def test_missing_runtime_is_none() -> None:
    assert FILMS["1000056479"].runtime_minutes is None


def test_missing_certificate_is_none() -> None:
    assert FILMS["1000013229"].certificate is None


def test_film_title_whitespace_is_stripped() -> None:
    # The fixture has "Moving Pictures: Never Turn Back " with a trailing space,
    # which exact-title matching would treat as a different film.
    assert FILMS["1000056686"].title == "Moving Pictures: Never Turn Back"


# Showtimes


def test_parse_showtimes_returns_correct_count() -> None:
    assert len(SHOWTIMES) == 358


def test_session_ids_are_unique() -> None:
    assert len({s.external_id for s in SHOWTIMES}) == len(SHOWTIMES)


def test_session_parsed_correctly() -> None:
    sid = "8e18c69f-cba0-53df-9e96-35b7e1b67d82"
    assert _session(sid) == RawShowtime(
        film=FILMS["1000013229"],
        external_id=sid,
        starts_at=datetime(2027, 3, 30, 12, 30, tzinfo=LONDON),
        formats=(),
        screen="Screen 3",
        booking_url=BOOKING_URL + sid,
    )


def test_every_film_with_showings_is_used() -> None:
    assert {s.film.title for s in SHOWTIMES} == {f.title for f in FILMS.values()}


def test_sold_out_marker_is_dropped_from_id_and_booking_url() -> None:
    # Sold-out sessions have "?x-wwm-soldout=1" on the end of their booking URL.
    sid = "fbf61e27-f346-5e7f-a95f-844dd529daca"
    assert _session(sid).booking_url == BOOKING_URL + sid
    assert not any("?" in s.external_id for s in SHOWTIMES)
    assert not any("?" in (s.booking_url or "") for s in SHOWTIMES)


def test_external_id_is_stable_as_a_session_sells_out() -> None:
    # Everyman's own `id` contains the tags, so it changes as seats sell. If the
    # external_id changed too, the upsert would insert a duplicate showtime.
    before = _one_session()
    after = deepcopy(before)
    session = after["X11DP"]["schedule"]["1"]["2026-12-24"][0]
    session["id"] += ",Internal.Data.AlmostSoldOut"
    session["tags"].append("Internal.Data.AlmostSoldOut")
    session["data"]["ticketing"][0]["urls"][0] += "?x-wwm-soldout=1"

    assert parse_showtimes(before, ONE_FILM) == parse_showtimes(after, ONE_FILM)


def test_missing_screen_is_none() -> None:
    # The "screen" key is absent, rather than null, when the screen is unknown.
    assert _session("fbf61e27-f346-5e7f-a95f-844dd529daca").screen is None
    assert sum(s.screen is None for s in SHOWTIMES) == 140


def test_timezone_is_applied_to_every_start_time() -> None:
    assert all(s.starts_at.tzinfo is LONDON for s in SHOWTIMES)


def test_start_times_follow_the_clock_change() -> None:
    winter = _session("75c9edbd-edc7-58fe-a0b3-e2f2b9f2bdb5")
    summer = _session("8e18c69f-cba0-53df-9e96-35b7e1b67d82")
    assert winter.starts_at.utcoffset() == timedelta(0)
    assert summer.starts_at.utcoffset() == timedelta(hours=1)


@pytest.mark.parametrize(
    ("tags", "expected"),
    [
        (["Format.Projection.3d"], (Format.THREE_D,)),
        (["Showtime.Accessibility.ClosedCaption"], (Format.SUBTITLED,)),
        (["Showtime.Accessibility.Subtitled"], (Format.SUBTITLED,)),
        (["Showtime.Accessibility.AutismFriendly"], (Format.AUTISM_FRIENDLY,)),
        (["Showtime.Accessibility.SensoryFriendly"], (Format.AUTISM_FRIENDLY,)),
        # A discount for guests aged 55+, not an age restriction.
        (["Showtime.Restriction.SilverScreen"], ()),
        (["Some.Tag.AddedLater"], ()),
        ([], ()),
    ],
)
def test_tags_are_mapped_to_formats(
    tags: list[str], expected: tuple[Format, ...]
) -> None:
    [showtime] = parse_showtimes(_one_session(tags=tags), ONE_FILM)
    assert showtime.formats == expected


def test_tags_meaning_the_same_format_are_not_repeated() -> None:
    tags = [
        "Showtime.Accessibility.ClosedCaption",
        "Showtime.Accessibility.Subtitled",
    ]
    [showtime] = parse_showtimes(_one_session(tags=tags), ONE_FILM)
    assert showtime.formats == (Format.SUBTITLED,)


def test_captioned_sessions_in_real_data() -> None:
    assert sum(Format.SUBTITLED in s.formats for s in SHOWTIMES) == 7


def test_cinema_with_no_showings_gives_no_showtimes() -> None:
    assert parse_showtimes({"X11DP": {"schedule": {}}}, {}) == []
