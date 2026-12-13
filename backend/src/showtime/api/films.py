import datetime as dt
from collections.abc import Sequence
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query
from sqlalchemy import exists, select

from showtime.api.deps import SessionDep
from showtime.models import Film, Showtime
from showtime.schemas import FilmOut
from showtime.timeutil import london_day_range

router = APIRouter(prefix="/films", tags=["films"])


@router.get("", response_model=list[FilmOut])
def list_films(
    session: SessionDep,
    day: Annotated[dt.date | None, Query(alias="date")] = None,
    after: dt.time | None = None,
    before: dt.time | None = None,
) -> Sequence[Film]:
    if before and after and before <= after:
        raise HTTPException(status_code=422, detail="before must be later than after")
    (start, end) = london_day_range(day, after, before)

    stmt = (
        select(Film)
        .where(
            exists().where(
                Showtime.film_id == Film.id,
                Showtime.starts_at >= start,
                Showtime.starts_at < end,
            )
        )
        .order_by(Film.title, Film.id)
    )
    return session.scalars(stmt).all()
