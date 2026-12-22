"""Match the cards a player showed to a Limitless archetype name."""

from __future__ import annotations

import re

from pokelytics.limitless import Archetype
from pokelytics.names import card_key

_TOKEN = re.compile(r"[a-z0-9']+")
_SKIP = {"ex", "box", "the", "and", "with"}
_ENGINE = {"dunsparce", "dudunsparce"}


def classify(card_names: list[str], archetypes: list[Archetype]) -> Archetype | None:
    names = _decision_names(card_names)
    best: Archetype | None = None
    best_key = (0, 0)
    for archetype in archetypes:
        score = _score(archetype.name, names)
        key = (score, archetype.count or 0)
        if key > best_key:
            best = archetype
            best_key = key
    if best is None or best_key[0] < 4:
        return None
    return best


def classify_with_usage(
    pokemon_names: list[str],
    card_names: list[str],
    archetypes: list[Archetype],
    usage: dict[str, dict[str, float]],
) -> Archetype | None:
    """Pokémon decide the deck. Trainers help only when no Pokémon named it.

    A support card that shows up in most archetypes adds nothing.
    """
    chosen = classify(pokemon_names, archetypes)
    if chosen is not None:
        return chosen
    return _from_usage(card_names, archetypes, usage)


def _from_usage(
    card_names: list[str],
    archetypes: list[Archetype],
    usage: dict[str, dict[str, float]],
) -> Archetype | None:
    if not usage:
        return None
    keys = []
    for name in card_names:
        key = card_key(name)
        if key.startswith("basic ") and key.endswith(" energy"):
            continue
        if _engine(key):
            continue
        if key:
            keys.append(key)
    presence: dict[str, int] = {}
    for cards in usage.values():
        for key in cards:
            presence[key] = presence.get(key, 0) + 1
    total = max(len(usage), 1)
    best: Archetype | None = None
    best_score = 0.0
    second = 0.0
    for archetype in archetypes:
        cards = usage.get(archetype.slug)
        if not cards:
            continue
        score = 0.0
        for key in keys:
            copies = cards.get(key)
            if not copies or _common(key, presence, total):
                continue
            rare = 1 - (presence.get(key, 1) - 1) / total
            score += copies * rare
        if score > best_score:
            second = best_score
            best = archetype
            best_score = score
        elif score > second:
            second = score
    if best is None or best_score <= 0 or best_score <= second:
        return None
    return best


def _score(name: str, card_names: list[str]) -> int:
    tokens = [
        token
        for token in _TOKEN.findall(name.lower())
        if token not in _SKIP and token not in _ENGINE and len(token) >= 4
    ]
    if not tokens:
        return 0
    if not all(any(token in card for card in card_names) for token in tokens):
        return 0
    hits = sum(1 for card in card_names if any(token in card for token in tokens))
    return hits * sum(len(token) for token in tokens)


def _decision_names(card_names: list[str]) -> list[str]:
    """Dunsparce and Dudunsparce sit in many decks, so they do not pick the name."""
    return [name.lower() for name in card_names if not _engine(name)]


def _engine(name: str) -> bool:
    return "dunsparce" in name.lower()


def _common(key: str, presence: dict[str, int], total: int) -> bool:
    """Ultra Ball, Poké Pad, and the other staples sit in most lists."""
    seen = presence.get(key, 0)
    return seen > 1 and seen / total > 0.25
