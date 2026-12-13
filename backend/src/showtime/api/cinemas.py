from collections.abc import Sequence

from fastapi import APIRouter
from sqlalchemy import select
from sqlalchemy.orm import joinedload

from showtime.api.deps import SessionDep
from showtime.models import Cinema
from showtime.schemas import CinemaOut

router = APIRouter(prefix="/cinemas", tags=["cinemas"])


@router.get("", response_model=list[CinemaOut])
def list_cinemas(
    session: SessionDep,
) -> Sequence[Cinema]:
    stmt = (
        select(Cinema)
        .options(joinedload(Cinema.chain))
        .order_by(Cinema.name, Cinema.id)
    )
    return session.scalars(stmt).all()
