"""Match the Pokémon a player showed to a Limitless archetype name."""

from __future__ import annotations

import re

from pokelytics.limitless import Archetype

_TOKEN = re.compile(r"[a-z0-9']+")
_SKIP = {"ex", "box", "the", "and", "with"}


def classify(card_names: list[str], archetypes: list[Archetype]) -> Archetype | None:
    names = [name.lower() for name in card_names]
    best: Archetype | None = None
    best_score = 0
    for archetype in archetypes:
        score = _score(archetype.name, names)
        if score > best_score:
            best = archetype
            best_score = score
    if best is None or best_score < 4:
        return None
    return best


def _score(name: str, card_names: list[str]) -> int:
    tokens = [token for token in _TOKEN.findall(name.lower()) if token not in _SKIP and len(token) >= 4]
    if not tokens:
        return 0
    if not all(any(token in card for card in card_names) for token in tokens):
        return 0
    hits = sum(1 for card in card_names if any(token in card for token in tokens))
    return hits * sum(len(token) for token in tokens)
