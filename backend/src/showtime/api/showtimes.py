from collections.abc import Sequence
from typing import Annotated

from fastapi import APIRouter, Query
from sqlalchemy import select
from sqlalchemy.orm import joinedload

from showtime.api.deps import DayRange, Id, SessionDep
from showtime.models import Cinema, Showtime
from showtime.schemas import ShowtimeOut

router = APIRouter(prefix="/showtimes", tags=["showtimes"])


@router.get("", response_model=list[ShowtimeOut])
def list_showtimes(
    session: SessionDep,
    day_range: DayRange,
    cinema_id: Annotated[list[Id] | None, Query()] = None,
    film_id: Id | None = None,
) -> Sequence[Showtime]:
    start, end = day_range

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
