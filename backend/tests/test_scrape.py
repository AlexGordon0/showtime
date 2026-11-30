from collections.abc import Callable
from datetime import datetime
from typing import Self
from zoneinfo import ZoneInfo

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from showtime import scrape
from showtime.models import Chain, Cinema, Showtime
from showtime.scrape import UnknownCinemaError, main, run
from showtime.scrapers import SCRAPERS
from showtime.scrapers.base import RawCinema, RawFilm, RawShowtime, ScraperError

LONDON = ZoneInfo("Europe/London")

CINEMAS = [
    RawCinema(external_id="c1", name="Cinema One"),
    RawCinema(external_id="c2", name="Cinema Two"),
]


class FakeScraper:
    """In-memory ChainScraper: each cinema maps to its showtimes or to an error."""

    name = "Fake"
    slug = "fake"
    website = "https://example.com"

    def __init__(
        self,
        showtimes: dict[str, list[RawShowtime] | ScraperError],
        cinemas: list[RawCinema] | ScraperError = CINEMAS,
    ) -> None:
        self.cinemas = cinemas
        self.showtimes = showtimes
        self.fetched: list[str] = []
        self.closed = False

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *exc: object) -> None:
        self.closed = True

    def fetch_cinemas(self) -> list[RawCinema]:
        if isinstance(self.cinemas, ScraperError):
            raise self.cinemas
        return self.cinemas

    def fetch_showtimes(self, cinema_external_id: str) -> list[RawShowtime]:
        self.fetched.append(cinema_external_id)
        result = self.showtimes[cinema_external_id]
        if isinstance(result, ScraperError):
            raise result
        return result


def make_showtimes(prefix: str, n: int) -> list[RawShowtime]:
    film = RawFilm(title="Test Film")
    return [
        RawShowtime(
            film=film,
            external_id=f"{prefix}-{i}",
            starts_at=datetime(2026, 12, 1, 12 + i, 0, tzinfo=LONDON),
        )
        for i in range(n)
    ]


def showtime_count(session: Session, cinema_external_id: str) -> int:
    """
    Showtimes stored for one of the fake chain's cinemas.

    Filters by chain so real scraped data in the dev database can't leak in.
    """
    stmt = (
        select(func.count())
        .select_from(Showtime)
        .join(Cinema, Cinema.id == Showtime.cinema_id)
        .join(Chain, Chain.id == Cinema.chain_id)
        .where(
            Chain.slug == FakeScraper.slug,
            Cinema.external_id == cinema_external_id,
        )
    )
    return session.execute(stmt).scalar_one()


def test_run_saves_showtimes_for_every_cinema(
    session: Session, session_factory: Callable[[], Session]
) -> None:
    scraper = FakeScraper({"c1": make_showtimes("a", 3), "c2": make_showtimes("b", 2)})

    summary = run(scraper, session_factory)

    assert summary.ok
    assert summary.chain == "Fake"
    assert summary.cinemas_scraped == 2
    assert summary.showtimes == 5
    assert sorted(scraper.fetched) == ["c1", "c2"]
    assert showtime_count(session, "c1") == 3
    assert showtime_count(session, "c2") == 2


def test_run_twice_is_idempotent(
    session: Session, session_factory: Callable[[], Session]
) -> None:
    showtimes: dict[str, list[RawShowtime] | ScraperError] = {
        "c1": make_showtimes("a", 3),
        "c2": make_showtimes("b", 2),
    }

    run(FakeScraper(showtimes), session_factory)
    run(FakeScraper(showtimes), session_factory)

    assert showtime_count(session, "c1") == 3
    assert showtime_count(session, "c2") == 2


def test_one_cinema_failing_does_not_stop_the_others(
    session: Session, session_factory: Callable[[], Session]
) -> None:
    scraper = FakeScraper({"c1": ScraperError("boom"), "c2": make_showtimes("b", 2)})

    summary = run(scraper, session_factory, only=["c1", "c2"])

    assert not summary.ok
    assert summary.failed == ["c1"]
    assert summary.cinemas_scraped == 1
    assert summary.showtimes == 2
    # c2 was still fetched after c1 failed, and its data was committed.
    assert scraper.fetched == ["c1", "c2"]
    assert showtime_count(session, "c2") == 2


def test_only_restricts_which_cinemas_are_scraped(
    session: Session, session_factory: Callable[[], Session]
) -> None:
    scraper = FakeScraper({"c1": make_showtimes("a", 3), "c2": make_showtimes("b", 2)})

    summary = run(scraper, session_factory, only=["c2"])

    assert scraper.fetched == ["c2"]
    assert summary.cinemas_scraped == 1
    assert showtime_count(session, "c1") == 0
    assert showtime_count(session, "c2") == 2


def test_unknown_cinema_raises_before_fetching_showtimes(
    session_factory: Callable[[], Session],
) -> None:
    scraper = FakeScraper({"c1": make_showtimes("a", 1)})

    with pytest.raises(UnknownCinemaError, match="nope"):
        run(scraper, session_factory, only=["c1", "nope"])

    assert scraper.fetched == []


def test_cinema_list_failure_propagates_and_writes_nothing(
    session: Session, session_factory: Callable[[], Session]
) -> None:
    scraper = FakeScraper({}, cinemas=ScraperError("vue is down"))

    with pytest.raises(ScraperError, match="vue is down"):
        run(scraper, session_factory)

    assert session.scalar(select(Chain).where(Chain.slug == "fake")) is None


@pytest.fixture
def use_fake(
    monkeypatch: pytest.MonkeyPatch, session_factory: Callable[[], Session]
) -> Callable[[FakeScraper], None]:
    """Register a FakeScraper as chain "fake" and point main() at the test DB."""
    monkeypatch.setattr(scrape, "SessionLocal", session_factory)

    def register(scraper: FakeScraper) -> None:
        monkeypatch.setitem(SCRAPERS, "fake", lambda: scraper)

    return register


def test_main_returns_0_when_everything_succeeds(
    use_fake: Callable[[FakeScraper], None],
) -> None:
    scraper = FakeScraper({"c1": make_showtimes("a", 1), "c2": make_showtimes("b", 1)})
    use_fake(scraper)

    assert main(["--chain", "fake"]) == 0
    assert scraper.closed


def test_main_returns_1_when_a_cinema_fails(
    use_fake: Callable[[FakeScraper], None],
) -> None:
    use_fake(FakeScraper({"c1": ScraperError("boom"), "c2": make_showtimes("b", 1)}))

    assert main(["--chain", "fake"]) == 1


def test_main_returns_1_when_cinema_list_fails(
    use_fake: Callable[[FakeScraper], None],
) -> None:
    scraper = FakeScraper({}, cinemas=ScraperError("vue is down"))
    use_fake(scraper)

    assert main(["--chain", "fake"]) == 1
    assert scraper.closed


def test_main_exits_2_for_unknown_cinema(
    use_fake: Callable[[FakeScraper], None], capsys: pytest.CaptureFixture[str]
) -> None:
    use_fake(FakeScraper({"c1": make_showtimes("a", 1)}))

    with pytest.raises(SystemExit) as exc_info:
        main(["--chain", "fake", "--cinema", "nope"])

    assert exc_info.value.code == 2
    assert "unknown cinema ids: nope" in capsys.readouterr().err


def test_main_exits_2_for_unknown_chain() -> None:
    with pytest.raises(SystemExit) as exc_info:
        main(["--chain", "nope"])

    assert exc_info.value.code == 2
