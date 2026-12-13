"""Unit tests for london_day_range: no database or HTTP needed.

Durations are compared in UTC on purpose: subtracting two datetimes that share
the same tzinfo object ignores their UTC offsets, so a 23-hour day would
wrongly come out as 24 hours.
"""

import datetime as dt

from showtime.timeutil import LONDON, london_day_range

UTC = dt.UTC


def utc_span(start: dt.datetime, end: dt.datetime) -> dt.timedelta:
    return end.astimezone(UTC) - start.astimezone(UTC)


def test_winter_day_is_midnight_to_midnight() -> None:
    start, end = london_day_range(dt.date(2030, 1, 15), None, None)

    assert start == dt.datetime(2030, 1, 15, 0, 0, tzinfo=UTC)
    assert end == dt.datetime(2030, 1, 16, 0, 0, tzinfo=UTC)


def test_summer_day_starts_at_2300_utc_the_day_before() -> None:
    start, end = london_day_range(dt.date(2030, 6, 1), None, None)

    assert start == dt.datetime(2030, 5, 31, 23, 0, tzinfo=UTC)
    assert end == dt.datetime(2030, 6, 1, 23, 0, tzinfo=UTC)


def test_spring_clock_change_day_is_23_hours() -> None:
    start, end = london_day_range(dt.date(2030, 3, 31), None, None)

    assert utc_span(start, end) == dt.timedelta(hours=23)


def test_autumn_clock_change_day_is_25_hours() -> None:
    start, end = london_day_range(dt.date(2030, 10, 27), None, None)

    assert utc_span(start, end) == dt.timedelta(hours=25)


def test_after_moves_the_start() -> None:
    start, end = london_day_range(dt.date(2030, 1, 15), dt.time(18, 0), None)

    assert start == dt.datetime(2030, 1, 15, 18, 0, tzinfo=LONDON)
    assert end == dt.datetime(2030, 1, 16, 0, 0, tzinfo=LONDON)


def test_before_moves_the_end() -> None:
    start, end = london_day_range(dt.date(2030, 1, 15), None, dt.time(12, 0))

    assert start == dt.datetime(2030, 1, 15, 0, 0, tzinfo=LONDON)
    assert end == dt.datetime(2030, 1, 15, 12, 0, tzinfo=LONDON)


def test_after_and_before_together() -> None:
    start, end = london_day_range(dt.date(2030, 6, 1), dt.time(12), dt.time(18))

    assert utc_span(start, end) == dt.timedelta(hours=6)
    assert start.astimezone(UTC) == dt.datetime(2030, 6, 1, 11, 0, tzinfo=UTC)


def test_no_day_means_today_in_london() -> None:
    start, _ = london_day_range(None, None, None)

    assert start.date() == dt.datetime.now(LONDON).date()
    assert start.timetz() == dt.time(0, 0, tzinfo=LONDON)
