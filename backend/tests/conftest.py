import json
from collections.abc import Callable, Iterator
from pathlib import Path

import pytest
from sqlalchemy.engine import Connection
from sqlalchemy.orm import Session

from showtime.db import engine
from showtime.scrapers.base import RawShowtime
from showtime.scrapers.vue import parse_showtimes

FIXTURES = Path(__file__).resolve().parent / "fixtures"


@pytest.fixture
def connection() -> Iterator[Connection]:
    with engine.connect() as connection:
        outer = connection.begin()
        try:
            yield connection
        finally:
            outer.rollback()


@pytest.fixture
def session(connection: Connection) -> Iterator[Session]:
    with Session(bind=connection, join_transaction_mode="create_savepoint") as session:
        yield session


@pytest.fixture
def session_factory(connection: Connection) -> Callable[[], Session]:
    return lambda: Session(bind=connection, join_transaction_mode="create_savepoint")


@pytest.fixture(scope="session")
def vue_showtimes() -> tuple[RawShowtime, ...]:
    data = json.loads((FIXTURES / "vue" / "showing_groups.json").read_text())
    return tuple(parse_showtimes(data))
