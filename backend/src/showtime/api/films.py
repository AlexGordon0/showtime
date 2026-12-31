from collections.abc import Sequence

from fastapi import APIRouter
from sqlalchemy import exists, select

from showtime.api.deps import DayRange, SessionDep
from showtime.models import Film, Showtime
from showtime.schemas import FilmOut

router = APIRouter(prefix="/films", tags=["films"])


@router.get("", response_model=list[FilmOut])
def list_films(
    session: SessionDep,
    day_range: DayRange,
) -> Sequence[Film]:
    start, end = day_range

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
