import json
from collections.abc import Iterator
from pathlib import Path

import pytest
from sqlalchemy.orm import Session

from showtime.db import engine
from showtime.scrapers.base import RawShowtime
from showtime.scrapers.vue import parse_showtimes

FIXTURES = Path(__file__).resolve().parent / "fixtures"


@pytest.fixture(scope="session")
def vue_showtimes() -> tuple[RawShowtime, ...]:
    data = json.loads((FIXTURES / "vue" / "showing_groups.json").read_text())
    return tuple(parse_showtimes(data))


@pytest.fixture
def session() -> Iterator[Session]:
    with engine.connect() as connection:
        outer = connection.begin()
        session = Session(bind=connection, join_transaction_mode="create_savepoint")
        try:
            yield session
        finally:
            session.close()
            outer.rollback()
