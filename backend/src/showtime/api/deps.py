import datetime as dt
from collections.abc import Iterator
from typing import Annotated

from fastapi import Depends, HTTPException, Query
from sqlalchemy.orm import Session

from showtime.db import SessionLocal
from showtime.timeutil import london_day_range


def get_session() -> Iterator[Session]:
    with SessionLocal() as session:
        yield session


def get_day_range(
    day: Annotated[dt.date | None, Query(alias="date")] = None,
    after: dt.time | None = None,
    before: dt.time | None = None,
) -> tuple[dt.datetime, dt.datetime]:
    """Turn the date and time filters into a start (inclusive) and end (exclusive)."""
    if any(t is not None and t.tzinfo is not None for t in (after, before)):
        raise HTTPException(
            status_code=422, detail="after and before must not include a timezone"
        )
    if before and after and before <= after:
        raise HTTPException(status_code=422, detail="before must be later than after")
    try:
        return london_day_range(day, after, before)
    except OverflowError:
        raise HTTPException(status_code=422, detail="date is out of range") from None


SessionDep = Annotated[Session, Depends(get_session)]
DayRange = Annotated[tuple[dt.datetime, dt.datetime], Depends(get_day_range)]

# Ids are 32-bit integers in Postgres, which rejects larger values with an error.
Id = Annotated[int, Query(ge=1, le=2**31 - 1)]
