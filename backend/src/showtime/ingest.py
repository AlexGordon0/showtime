import logging
from collections.abc import Sequence

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from showtime.models import Chain, Cinema, Film, FilmAlias, Showtime
from showtime.scrapers.base import ChainInfo, RawCinema, RawFilm, RawShowtime
from showtime.titles import ParsedTitle, normalise_title

log = logging.getLogger(__name__)


def upsert_chain(session: Session, chain: ChainInfo) -> int:
    stmt = insert(Chain).values(slug=chain.slug, name=chain.name, website=chain.website)
    stmt_conflict = stmt.on_conflict_do_update(
        index_elements=[Chain.slug],
        set_={
            "name": stmt.excluded.name,
            "website": stmt.excluded.website,
        },
    ).returning(Chain.id)

    return session.execute(stmt_conflict).scalar_one()


def upsert_cinemas(
    session: Session, chain_id: int, cinemas: Sequence[RawCinema]
) -> dict[str, int]:
    """external_ids must be unique within batch, otherwise insert fails"""
    if not cinemas:
        return {}

    rows = [
        {
            "chain_id": chain_id,
            "external_id": cinema.external_id,
            "name": cinema.name,
            "city": cinema.city,
            "postcode": cinema.postcode,
            "latitude": cinema.latitude,
            "longitude": cinema.longitude,
        }
        for cinema in cinemas
    ]

    stmt = insert(Cinema).values(rows)
    stmt_conflict = stmt.on_conflict_do_update(
        index_elements=[Cinema.chain_id, Cinema.external_id],
        set_={
            "name": stmt.excluded.name,
            "city": stmt.excluded.city,
            "postcode": stmt.excluded.postcode,
            "latitude": stmt.excluded.latitude,
            "longitude": stmt.excluded.longitude,
        },
    ).returning(Cinema.external_id, Cinema.id)

    result = session.execute(stmt_conflict)
    return {row.external_id: row.id for row in result}


def get_or_create_film(session: Session, chain_id: int, raw: RawFilm) -> int:
    """
    Find the film by alias, then by normalised title, else create it.

    Only fills NULL fields, never overwrites existing data.
    """
    parsed = normalise_title(raw.title)
    film = session.scalar(
        select(Film)
        .join(FilmAlias, FilmAlias.film_id == Film.id)
        .where(FilmAlias.chain_id == chain_id, FilmAlias.raw_title == raw.title)
    )
    if film is None:
        film = _match_film(session, parsed)
        if film is None:
            film = Film(
                title=parsed.title,
                match_name=parsed.match_name,
            )
            session.add(film)
            session.flush()

        alias = FilmAlias(
            film_id=film.id,
            chain_id=chain_id,
            raw_title=raw.title,
        )
        session.add(alias)

    if film.year is None:
        film.year = raw.year
    if film.runtime_minutes is None:
        film.runtime_minutes = raw.runtime_minutes
    if film.certificate is None:
        film.certificate = raw.certificate
    if film.poster_url is None:
        film.poster_url = raw.poster_url
    if film.edition is None:
        film.edition = parsed.edition

    session.flush()
    return film.id


def _match_film(session: Session, parsed: ParsedTitle) -> Film | None:
    films = session.scalars(
        select(Film).where(Film.match_name == parsed.match_name)
    ).all()
    exact = [f for f in films if f.edition == parsed.edition]
    compatible = [f for f in films if f.edition is None or parsed.edition is None]
    matches = exact or compatible
    if len(matches) == 1:
        return matches[0]
    if len(matches) > 1:
        log.warning("%r matches several films, creating a new one", parsed.title)
    return None


def upsert_showtimes(
    session: Session, cinema_id: int, showtimes: Sequence[RawShowtime]
) -> int:
    """external_ids must be unique within batch, otherwise insert fails"""
    if not showtimes:
        return 0

    chain_id = session.execute(
        select(Cinema.chain_id).where(Cinema.id == cinema_id)
    ).scalar_one()

    films = dict.fromkeys(s.film for s in showtimes)
    film_to_id = {film: get_or_create_film(session, chain_id, film) for film in films}

    rows = [
        {
            "cinema_id": cinema_id,
            "film_id": film_to_id[s.film],
            "external_id": s.external_id,
            "starts_at": s.starts_at,
            "formats": list(s.formats),
            "screen": s.screen,
            "booking_url": s.booking_url,
            "event": normalise_title(s.film.title).event,
        }
        for s in showtimes
    ]

    stmt = insert(Showtime).values(rows)
    stmt_conflict = stmt.on_conflict_do_update(
        index_elements=[Showtime.cinema_id, Showtime.external_id],
        set_={
            "film_id": stmt.excluded.film_id,
            "starts_at": stmt.excluded.starts_at,
            "formats": stmt.excluded.formats,
            "screen": stmt.excluded.screen,
            "booking_url": stmt.excluded.booking_url,
            "scraped_at": func.now(),
            "event": stmt.excluded.event,
        },
    )

    session.execute(stmt_conflict)
    return len(rows)
