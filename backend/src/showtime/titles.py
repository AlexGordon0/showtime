import re
import unicodedata
from dataclasses import dataclass

_ANNIVERSARY = re.compile(r"\s*\([^()]*\banniversary\b[^()]*\)", re.IGNORECASE)
_YEAR = re.compile(r"\s*\((\d{4})\)$")
_SEASON = re.compile(r"\s+(\d{4})[-/](\d{2})(?=:)")

_EVENT_PREFIXES = (
    "Throwback:",
    "Toddler Club:",
    "Members' Preview:",
    "After Dark:",
    "Relaxed Screening:",
)

_SERIES = {
    "NT Live:": "National Theatre Live:",
    "RBO Cinema Season:": "Royal Ballet and Opera:",
    "RBO:": "Royal Ballet and Opera:",
}


@dataclass(frozen=True, kw_only=True)
class ParsedTitle:
    """A chain's film title, split into parts.

    `title` is for display: the original with only the event removed.
    `match_name` is for comparing: the same film gets the same one at every chain.
    """

    match_name: str
    title: str
    edition: str | None
    event: str | None


def normalise_title(raw: str) -> ParsedTitle:
    title = raw.strip()
    title = title.replace("’", "'")
    edition, event = None, None

    if title.startswith(_EVENT_PREFIXES):
        event, _, title = title.partition(":")
        title = title.strip()

    name = _ANNIVERSARY.sub("", title)

    if match := _YEAR.search(name):
        edition = match[1]
        name = _YEAR.sub("", name)

    if match := _SEASON.search(name):
        edition = f"{match[1]}-{match[2]}"
        name = _SEASON.sub("", name)

    for short, full in _SERIES.items():
        if name.startswith(short):
            name = full + name.removeprefix(short)

    return ParsedTitle(
        match_name=_fold(name), title=title, edition=edition, event=event
    )


def _fold(text: str) -> str:
    text = text.casefold()
    decomposed = unicodedata.normalize("NFKD", text)
    text = "".join(c for c in decomposed if not unicodedata.combining(c))
    text = text.replace("'", "")
    text = " ".join(re.sub(r"[^\w]+", " ", text).split())
    return text
