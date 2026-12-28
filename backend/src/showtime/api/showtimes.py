import datetime as dt
from collections.abc import Sequence
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import joinedload

from showtime.api.deps import SessionDep
from showtime.models import Cinema, Showtime
from showtime.schemas import ShowtimeOut
from showtime.timeutil import london_day_range

router = APIRouter(prefix="/showtimes", tags=["showtimes"])


@router.get("", response_model=list[ShowtimeOut])
def list_showtimes(
    session: SessionDep,
    day: Annotated[dt.date | None, Query(alias="date")] = None,
    cinema_id: Annotated[list[int] | None, Query()] = None,
    film_id: int | None = None,
    after: dt.time | None = None,
    before: dt.time | None = None,
) -> Sequence[Showtime]:
    if before and after and before <= after:
        raise HTTPException(status_code=422, detail="before must be later than after")
    (start, end) = london_day_range(day, after, before)

    stmt = (
        select(Showtime)
        .options(
            joinedload(Showtime.film),
            joinedload(Showtime.cinema).joinedload(Cinema.chain),
        )
        .where(Showtime.starts_at >= start, Showtime.starts_at < end)
        .order_by(Showtime.starts_at, Showtime.id)
    )
    if cinema_id:
        stmt = stmt.where(Showtime.cinema_id.in_(cinema_id))
    if film_id is not None:
        stmt = stmt.where(Showtime.film_id == film_id)
    stmt = stmt.limit(2000)
    return session.scalars(stmt).all()
