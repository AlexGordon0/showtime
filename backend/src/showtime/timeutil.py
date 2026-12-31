import datetime as dt
from zoneinfo import ZoneInfo

LONDON = ZoneInfo("Europe/London")


def parse_london_time(value: str) -> dt.datetime:
    """Parse an ISO time that has no UTC offset as UK local time."""
    return dt.datetime.fromisoformat(value).replace(tzinfo=LONDON)


def london_day_range(
    day: dt.date | None, after: dt.time | None, before: dt.time | None
) -> tuple[dt.datetime, dt.datetime]:
    day = day or dt.datetime.now(LONDON).date()
    start = dt.datetime.combine(day, after or dt.time.min, tzinfo=LONDON)
    end = (
        (dt.datetime.combine(day, before, tzinfo=LONDON))
        if before
        else dt.datetime.combine(day + dt.timedelta(days=1), dt.time.min, tzinfo=LONDON)
    )
    return (start, end)
