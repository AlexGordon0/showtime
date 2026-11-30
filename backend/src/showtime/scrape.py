import argparse
import logging
import sys
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field

from sqlalchemy.orm import Session

from showtime.db import SessionLocal
from showtime.ingest import upsert_chain, upsert_cinemas, upsert_showtimes
from showtime.scrapers import SCRAPERS
from showtime.scrapers.base import ChainScraper, ScraperError

log = logging.getLogger(__name__)


@dataclass
class ScrapeSummary:
    chain: str
    cinemas_scraped: int = 0
    showtimes: int = 0
    failed: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.failed


class UnknownCinemaError(Exception):
    """Exception raised for an unknown cinema_id entered"""


def run(
    scraper: ChainScraper,
    session_factory: Callable[[], Session],
    only: Sequence[str] | None = None,
) -> ScrapeSummary:
    summary = ScrapeSummary(scraper.name)

    raw_cinemas = scraper.fetch_cinemas()
    names = {c.external_id: c.name for c in raw_cinemas}
    with session_factory() as s, s.begin():
        chain_id = upsert_chain(s, scraper)
        cinema_ids = upsert_cinemas(s, chain_id, raw_cinemas)

    if only is not None:
        unknown = set(only) - cinema_ids.keys()
        if unknown:
            raise UnknownCinemaError(
                f"unknown cinema ids: {', '.join(sorted(unknown))}"
            )
    targets = only or cinema_ids.keys()

    for ext_id in targets:
        try:
            raw = scraper.fetch_showtimes(ext_id)
        except ScraperError:
            log.exception("%s (%s) failed, skipping", names[ext_id], ext_id)
            summary.failed.append(ext_id)
            continue
        with session_factory() as s, s.begin():
            n = upsert_showtimes(s, cinema_ids[ext_id], raw)
        summary.cinemas_scraped += 1
        summary.showtimes += n
        log.info("%s (%s): %d showtimes", names[ext_id], ext_id, n)

    return summary


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="showtime.scrape",
        description="Manually scrape showtimes, films and cinemas from a cinema chain",
    )
    parser.add_argument("--chain", required=True, choices=sorted(SCRAPERS))
    parser.add_argument(
        "--cinema",
        action="append",
        dest="cinemas",
        metavar="ID",
        help="external cinema id; repeatable; default: all",
    )
    parser.add_argument("-v", "--verbose", action="store_true")
    args = parser.parse_args(argv)

    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    if not args.verbose:
        logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("httpcore").setLevel(logging.WARNING)

    try:
        with SCRAPERS[args.chain]() as scraper:
            summary = run(scraper, SessionLocal, args.cinemas)
    except UnknownCinemaError as e:
        parser.error(str(e))
    except ScraperError:
        log.exception("%s: could not fetch cinema list, aborting", args.chain)
        return 1

    log.info(
        "%s: %d cinemas, %d showtimes, %d failed",
        summary.chain,
        summary.cinemas_scraped,
        summary.showtimes,
        len(summary.failed),
    )

    if summary.failed:
        log.warning("failed cinemas: %s", ", ".join(summary.failed))
    return 0 if summary.ok else 1


if __name__ == "__main__":
    sys.exit(main())
