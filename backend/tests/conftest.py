import json
from collections.abc import Callable, Iterator
from contextlib import AbstractContextManager, contextmanager
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import event
from sqlalchemy.engine import Connection
from sqlalchemy.orm import Session

from showtime.api.deps import get_session
from showtime.db import engine
from showtime.main import app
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


@pytest.fixture
def client(session: Session) -> Iterator[TestClient]:
    """HTTP client whose requests use the test's rollback session."""
    app.dependency_overrides[get_session] = lambda: session
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.clear()


@pytest.fixture
def count_queries(
    connection: Connection,
) -> Callable[[], AbstractContextManager[list[str]]]:
    """Record the SELECTs run on the test connection inside a `with` block.

    Used to prove endpoints don't hit the N+1 problem. Only SELECTs are kept, so
    SAVEPOINT bookkeeping from the rollback session doesn't count.
    """

    @contextmanager
    def recorder() -> Iterator[list[str]]:
        statements: list[str] = []

        def record(
            conn: Any, cursor: Any, statement: str, *args: Any, **kwargs: Any
        ) -> None:
            if statement.lstrip().upper().startswith("SELECT"):
                statements.append(statement)

        event.listen(connection, "before_cursor_execute", record)
        try:
            yield statements
        finally:
            event.remove(connection, "before_cursor_execute", record)

    return recorder


@pytest.fixture(scope="session")
def vue_showtimes() -> tuple[RawShowtime, ...]:
    data = json.loads((FIXTURES / "vue" / "showing_groups.json").read_text())
    return tuple(parse_showtimes(data))
