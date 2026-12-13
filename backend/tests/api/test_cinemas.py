"""Tests for GET /cinemas.

The dev database may already hold real scraped cinemas, so every assertion only
looks at the cinemas the test created (matched by id), never at the whole list.
"""

from collections.abc import Callable, Iterable
from contextlib import AbstractContextManager
from dataclasses import dataclass
from typing import Any

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from showtime.ingest import upsert_chain, upsert_cinemas
from showtime.scrapers.base import RawCinema

CountQueries = Callable[[], AbstractContextManager[list[str]]]


@dataclass
class ChainStub:
    name: str
    slug: str
    website: str = "https://example.com"


ALPHA = ChainStub(name="API Test Alpha", slug="apitest-alpha")
BETA = ChainStub(name="API Test Beta", slug="apitest-beta")


def seed(
    session: Session, chain: ChainStub, *cinemas: RawCinema
) -> tuple[int, dict[str, int]]:
    chain_id = upsert_chain(session, chain)
    return chain_id, upsert_cinemas(session, chain_id, list(cinemas))


def ours(body: list[dict[str, Any]], ids: Iterable[int]) -> list[dict[str, Any]]:
    """The response items for the given cinema ids, in response order."""
    wanted = set(ids)
    return [item for item in body if item["id"] in wanted]


def test_returns_cinema_with_all_fields_and_nested_chain(
    client: TestClient, session: Session
) -> None:
    chain_id, ids = seed(
        session,
        ALPHA,
        RawCinema(
            external_id="a1",
            name="API Cinema Leeds",
            city="Leeds",
            postcode="LS1 1AA",
            latitude=53.8,
            longitude=-1.55,
        ),
    )

    response = client.get("/cinemas")

    assert response.status_code == 200
    # Exact equality also proves nothing internal (external_id, chain_id) leaks out.
    assert ours(response.json(), ids.values()) == [
        {
            "id": ids["a1"],
            "name": "API Cinema Leeds",
            "city": "Leeds",
            "postcode": "LS1 1AA",
            "latitude": 53.8,
            "longitude": -1.55,
            "chain": {
                "id": chain_id,
                "slug": "apitest-alpha",
                "name": "API Test Alpha",
                "website": "https://example.com",
            },
        }
    ]


def test_unknown_fields_are_null(client: TestClient, session: Session) -> None:
    _, ids = seed(session, ALPHA, RawCinema(external_id="a1", name="API Bare"))

    [cinema] = ours(client.get("/cinemas").json(), ids.values())

    assert cinema["city"] is None
    assert cinema["postcode"] is None
    assert cinema["latitude"] is None
    assert cinema["longitude"] is None


def test_each_cinema_has_its_own_chain(client: TestClient, session: Session) -> None:
    _, alpha_ids = seed(session, ALPHA, RawCinema(external_id="x", name="API A"))
    _, beta_ids = seed(session, BETA, RawCinema(external_id="x", name="API B"))

    body = client.get("/cinemas").json()

    [alpha_cinema] = ours(body, alpha_ids.values())
    [beta_cinema] = ours(body, beta_ids.values())
    assert alpha_cinema["chain"]["slug"] == "apitest-alpha"
    assert beta_cinema["chain"]["slug"] == "apitest-beta"


def test_cinemas_are_ordered_by_name(client: TestClient, session: Session) -> None:
    _, ids = seed(
        session,
        ALPHA,
        RawCinema(external_id="z", name="API Zeta"),
        RawCinema(external_id="a", name="API Alpha"),
        RawCinema(external_id="m", name="API Mid"),
    )

    names = [c["name"] for c in ours(client.get("/cinemas").json(), ids.values())]

    assert names == ["API Alpha", "API Mid", "API Zeta"]


def test_cinemas_with_the_same_name_are_ordered_by_id(
    client: TestClient, session: Session
) -> None:
    _, alpha_ids = seed(session, ALPHA, RawCinema(external_id="t", name="API Twin"))
    _, beta_ids = seed(session, BETA, RawCinema(external_id="t", name="API Twin"))
    expected = sorted([alpha_ids["t"], beta_ids["t"]])

    body = client.get("/cinemas").json()

    assert [c["id"] for c in ours(body, expected)] == expected


def test_runs_a_single_query(
    client: TestClient, session: Session, count_queries: CountQueries
) -> None:
    seed(
        session,
        ALPHA,
        RawCinema(external_id="1", name="API One"),
        RawCinema(external_id="2", name="API Two"),
    )
    seed(session, BETA, RawCinema(external_id="1", name="API Three"))

    with count_queries() as statements:
        response = client.get("/cinemas")

    assert response.status_code == 200
    # Cinemas and their chains come back in one joined SELECT, not 1 + N.
    assert len(statements) == 1
