"""Match the cards a player showed to a Limitless archetype name."""

from __future__ import annotations

import re

from pokelytics.limitless import Archetype
from pokelytics.names import card_key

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


def classify_with_usage(
    pokemon_names: list[str],
    card_names: list[str],
    archetypes: list[Archetype],
    usage: dict[str, dict[str, float]],
) -> Archetype | None:
    """Prefer a clear Pokémon match. Otherwise weigh every card that was seen.

    A card that shows up in almost every archetype adds almost nothing.
    """
    chosen = classify(pokemon_names, archetypes)
    if chosen is not None and _clear(pokemon_names, archetypes):
        return chosen
    picked = _from_usage(card_names, archetypes, usage)
    return picked or chosen


def _clear(card_names: list[str], archetypes: list[Archetype]) -> bool:
    scores = sorted((_score(item.name, [name.lower() for name in card_names]) for item in archetypes), reverse=True)
    best = scores[0] if scores else 0
    second = scores[1] if len(scores) > 1 else 0
    return best >= 4 and best >= second * 2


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
            if not copies:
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
    tokens = [token for token in _TOKEN.findall(name.lower()) if token not in _SKIP and len(token) >= 4]
    if not tokens:
        return 0
    if not all(any(token in card for card in card_names) for token in tokens):
        return 0
    hits = sum(1 for card in card_names if any(token in card for token in tokens))
    return hits * sum(len(token) for token in tokens)
