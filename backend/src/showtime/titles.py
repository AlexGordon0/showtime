import re
import unicodedata
from dataclasses import dataclass

_ANNIVERSARY = re.compile(r"\s*\([^()]*\banniversary\b[^()]*\)", re.IGNORECASE)
_YEAR = re.compile(r"\s*\((\d{4})\)$")
_SEASON = re.compile(r"\s+(\d{4})[-/](\d{2})(?=:)")

_EVENT_PREFIXES = ("Throwback:", "Toddler Club:", "Members' Preview:")

_SERIES = {
    "NT Live:": "National Theatre Live:",
    "RBO Cinema Season:": "Royal Ballet and Opera:",
    "RBO:": "Royal Ballet and Opera:",
}


@dataclass(frozen=True, kw_only=True)
class ParsedTitle:
    name: str
    edition: str | None
    event: str | None


def normalise_title(raw: str) -> ParsedTitle:
    title = raw.strip()
    title = title.replace("’", "'")
    edition, event = None, None

    if title.startswith(_EVENT_PREFIXES):
        event, _, title = title.partition(":")
        title = title.strip()

    title = _ANNIVERSARY.sub("", title)

    if match := _YEAR.search(title):
        edition = match[1]
        title = _YEAR.sub("", title)

    if match := _SEASON.search(title):
        edition = f"{match[1]}-{match[2]}"
        title = _SEASON.sub("", title)

    for short, full in _SERIES.items():
        if title.startswith(short):
            title = full + title.removeprefix(short)

    title = _fold(title)
    return ParsedTitle(name=title, edition=edition, event=event)


def _fold(text: str) -> str:
    text = text.casefold()
    decomposed = unicodedata.normalize("NFKD", text)
    text = "".join(c for c in decomposed if not unicodedata.combining(c))
    text = text.replace("'", "")
    text = " ".join(re.sub(r"[^\w]+", " ", text).split())
    return text
