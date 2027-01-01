from datetime import datetime

from pydantic import BaseModel, ConfigDict

from showtime.scrapers.base import Format


class OrmModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class ChainOut(OrmModel):
    id: int
    slug: str
    name: str
    website: str


class CinemaOut(OrmModel):
    id: int
    name: str
    city: str | None
    postcode: str | None
    latitude: float | None
    longitude: float | None
    chain: ChainOut


class CinemaRef(OrmModel):
    id: int
    name: str
    chain: ChainOut


class FilmOut(OrmModel):
    id: int
    title: str
    year: int | None
    runtime_minutes: int | None
    certificate: str | None
    poster_url: str | None
    tmdb_id: int | None


class FilmRef(OrmModel):
    id: int
    title: str
    runtime_minutes: int | None
    certificate: str | None


class ShowtimeOut(OrmModel):
    id: int
    starts_at: datetime
    formats: list[Format]
    event: str | None
    screen: str | None
    booking_url: str | None
    cinema: CinemaRef
    film: FilmRef
