"""Official Build & Battle deck lists, loaded from the bundled file."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

_PATH = Path(__file__).with_name("data") / "build_battle_decks.json"


@dataclass(frozen=True)
class ListCard:
    name: str
    printed: str
    count: int
    section: str
    set_code: str | None
    number: str | None


@dataclass(frozen=True)
class DeckList:
    set_code: str
    name: str
    cards: tuple[ListCard, ...]


def load_deck_lists() -> list[DeckList]:
    raw = json.loads(_PATH.read_text(encoding="utf-8"))
    found = []
    for deck in raw:
        cards = tuple(
            ListCard(
                name=card["name"],
                printed=card["printed"],
                count=card["count"],
                section=card["section"],
                set_code=card["set_code"],
                number=card["number"],
            )
            for card in deck["cards"]
        )
        found.append(DeckList(set_code=deck["set_code"], name=deck["name"], cards=cards))
    return found


def lists_by_set(decks: list[DeckList] | None = None) -> dict[str, list[DeckList]]:
    grouped: dict[str, list[DeckList]] = {}
    for deck in decks if decks is not None else load_deck_lists():
        grouped.setdefault(deck.set_code, []).append(deck)
    return grouped
