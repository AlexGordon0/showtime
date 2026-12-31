import pytest

from showtime.titles import normalise_title


@pytest.mark.parametrize(
    ("raw", "name", "edition", "event"),
    [
        ("Avengers: Doomsday", "avengers doomsday", None, None),
        # Editions
        ("Elf (2003)", "elf", "2003", None),
        (
            "Met Opera 2026-27: Manon",
            "met opera manon",
            "2026-27",
            None,
        ),
        (
            "RBO 2026/27: Tosca",
            "royal ballet and opera tosca",
            "2026-27",
            None,
        ),
        (
            "National Theatre Live: The Motive and the Cue (2024)",
            "national theatre live the motive and the cue",
            "2024",
            None,
        ),
        # Events
        ("Members' Preview: Ink", "ink", None, "Members' Preview"),
        ("Members’ Preview: Ink", "ink", None, "Members' Preview"),
        (
            "Toddler Club: Tad and the Magic Lamp",
            "tad and the magic lamp",
            None,
            "Toddler Club",
        ),
        ("After Dark: Fargo", "fargo", None, "After Dark"),
        # Only the first colon ends the event.
        (
            "Relaxed Screening: Avengers: Doomsday",
            "avengers doomsday",
            None,
            "Relaxed Screening",
        ),
        # Series that look like events, but are part of the title
        ("Exhibition On Screen: Monet", "exhibition on screen monet", None, None),
        (
            "Moving Pictures: Never Turn Back",
            "moving pictures never turn back",
            None,
            None,
        ),
        # An event and an anniversary together
        (
            "Throwback: Hairspray (20th Anniversary)",
            "hairspray",
            None,
            "Throwback",
        ),
    ],
)
def test_title_is_split_into_parts(
    raw: str, name: str, edition: str | None, event: str | None
) -> None:
    parsed = normalise_title(raw)
    assert (parsed.match_name, parsed.edition, parsed.event) == (name, edition, event)


@pytest.mark.parametrize(
    ("raw", "title"),
    [
        ("Members’ Preview: Artificial", "Artificial"),
        ("Jumanji: Open World ", "Jumanji: Open World"),
        # Only the event is removed: the season tells two broadcasts apart.
        (
            "RBO Cinema Season 2026-27: The Nutcracker",
            "RBO Cinema Season 2026-27: The Nutcracker",
        ),
    ],
)
def test_display_title_is_the_original_without_its_event(raw: str, title: str) -> None:
    assert normalise_title(raw).title == title


@pytest.mark.parametrize(
    ("a", "b"),
    [
        ("Focker-in-Law", "Focker In-Law"),
        ("Jumanji: Open World ", "Jumanji: Open World"),
        ("Mārama", "Marama"),
        ("Schindler's List", "Schindlers List"),
        ("NT Live: Hay Fever", "National Theatre Live: Hay Fever"),
        (
            "NT Live: Who's Afraid of Virginia Woolf?",
            "National Theatre Live: Who’s Afraid of Virginia Woolf?",
        ),
        (
            "RBO Cinema Season 2026-27: Alice's Adventures in Wonderland",
            "Royal Ballet and Opera: Alice’s Adventures in Wonderland",
        ),
        (
            "RBO Cinema Season 2026-27: Così Fan Tutte",
            "Royal Ballet and Opera: Così fan tutte",
        ),
        # Anniversaries that haven't been scraped yet should work too.
        ("Jaws (50th Anniversary)", "Jaws"),
        ("Alien (71st Anniversary Edition)", "Alien"),
    ],
)
def test_same_film_gets_the_same_name(a: str, b: str) -> None:
    assert normalise_title(a).match_name == normalise_title(b).match_name


@pytest.mark.parametrize(
    ("a", "b"),
    [
        ("Dune: Part Two (2024)", "Dune: Part Three"),
        ("Dune (2021)", "Dune: Part Two (2024)"),
        ("Hail Mary (Malayalam)", "Project Hail Mary"),
        # A language may mean a separate version, so it stays in the name.
        ("King (Hindi)", "King"),
        ("Royal Ballet and Opera: Swan Lake", "Royal Ballet and Opera: Tosca"),
        # The same work staged by different companies.
        ("RBO 2026/27: Tosca", "Met Opera 2026-27: Tosca"),
    ],
)
def test_different_films_get_different_names(a: str, b: str) -> None:
    assert normalise_title(a).match_name != normalise_title(b).match_name


def test_seasons_of_the_same_production_differ_only_by_edition() -> None:
    old = normalise_title("RBO Cinema Season 2025-26: The Nutcracker")
    new = normalise_title("RBO Cinema Season 2026-27: The Nutcracker")
    assert old.match_name == new.match_name
    assert (old.edition, new.edition) == ("2025-26", "2026-27")


@pytest.mark.parametrize(
    ("raw", "name"),
    [
        ("Blade Runner 2049", "blade runner 2049"),
        ("CBeebies Panto 2026: Treasure Island", "cbeebies panto 2026 treasure island"),
        (
            "2026-2027 &TEAM CONCERT TOUR 'Mark on You'",
            "2026 2027 team concert tour mark on you",
        ),
    ],
)
def test_numbers_that_belong_to_the_title_are_kept(raw: str, name: str) -> None:
    parsed = normalise_title(raw)
    assert (parsed.match_name, parsed.edition, parsed.event) == (name, None, None)
