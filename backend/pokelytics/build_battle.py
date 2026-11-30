"""Tell a Build & Battle match from the cards that reached the log."""

from __future__ import annotations

from datetime import datetime, timezone

from pokelytics.parser import SeenCard
from pokelytics.promos import Catalog, Promo
from pokelytics.sets import CardSet

_SHARE = 0.45
_MIN_CARDS = 6
_PRIZE_CAP = 4


def detect(
    cards: list[SeenCard],
    player_prizes: int,
    opponent_prizes: int,
    catalog: Catalog,
    decks_by_set: dict[str, list[str]],
    sets: list[CardSet],
) -> dict | None:
    """Return the set and both decks, or None when the match is not Build & Battle.

    Decks are the registered names. A side stays None when the promo is missing
    and the evolution families are tied or absent.
    """
    if player_prizes > _PRIZE_CAP or opponent_prizes > _PRIZE_CAP:
        return None
    registered = {
        code: names
        for code, names in decks_by_set.items()
        if _four(names) is not None
    }
    if not registered:
        return None
    code = _set_code(cards, registered, catalog, sets)
    if code is None:
        return None
    linked = _linked(code, registered[code], catalog, sets)
    return {
        "set_code": code,
        "player_deck": _side_deck(cards, "player", linked, catalog),
        "opponent_deck": _side_deck(cards, "opponent", linked, catalog),
    }


def _four(names: list[str]) -> list[str] | None:
    cleaned = [name.strip() for name in names]
    if len(cleaned) != 4 or any(not name for name in cleaned):
        return None
    return cleaned


def _set_code(
    cards: list[SeenCard],
    registered: dict[str, list[str]],
    catalog: Catalog,
    sets: list[CardSet],
) -> str | None:
    counts: dict[str, int] = {}
    seen: set[tuple[str, str, str]] = set()
    for card in cards:
        if not _counts_toward_set(card):
            continue
        key = (card.owner, card.set_code, card.number)
        if key in seen:
            continue
        seen.add(key)
        counts[card.set_code] = counts.get(card.set_code, 0) + 1
    total = sum(counts.values())
    dominant = None
    if total:
        leader = max(counts, key=lambda item: (counts[item], item))
        leaders = [item for item, count in counts.items() if count == counts[leader]]
        if len(leaders) == 1 and counts[leader] >= _MIN_CARDS and counts[leader] / total >= _SHARE:
            dominant = leader
    if dominant in registered:
        return dominant
    promo_sets = []
    for code, names in registered.items():
        linked = _linked(code, names, catalog, sets)
        codes = {promo.code for _, promo in linked if promo is not None}
        if any(f"{card.set_code}_{card.number}" in codes for card in cards):
            promo_sets.append(code)
    if len(promo_sets) == 1:
        return promo_sets[0]
    return None


def _counts_toward_set(card: SeenCard) -> bool:
    if card.set_code in {"mee", "mebsp"}:
        return False
    if card.kind == "energy" and "Basic" in card.name and "Energy" in card.name:
        return False
    return True


def _linked(
    set_code: str,
    names: list[str],
    catalog: Catalog,
    sets: list[CardSet],
) -> list[tuple[str, Promo | None]]:
    ordered = sorted(sets, key=lambda item: _utc(item.released_at))
    current = next((item for item in ordered if item.code == set_code), None)
    if current is None:
        return [(name, None) for name in names]
    opened = _utc(current.released_at)
    nxt = next((_utc(item.released_at) for item in ordered if _utc(item.released_at) > opened), None)
    linked = []
    for name in names:
        matches = [
            promo
            for promo in catalog.promos
            if promo.name.casefold() == name.casefold()
            and _utc(promo.released_at) >= opened
            and (nxt is None or _utc(promo.released_at) < nxt)
        ]
        exact = [promo for promo in matches if _utc(promo.released_at) == opened]
        pool = exact or matches
        linked.append((name, min(pool, key=lambda promo: _utc(promo.released_at)) if pool else None))
    return linked


def _side_deck(
    cards: list[SeenCard],
    owner: str,
    linked: list[tuple[str, Promo | None]],
    catalog: Catalog,
) -> str | None:
    codes = {f"{card.set_code}_{card.number}" for card in cards if card.owner == owner}
    by_promo = [
        name
        for name, promo in linked
        if promo is not None and promo.code in codes
    ]
    if len(by_promo) == 1:
        return by_promo[0]
    if len(by_promo) > 1:
        return None
    counts: dict[str, int] = {}
    for name, promo in linked:
        if promo is None or not promo.family:
            continue
        counts[name] = sum(
            1
            for code in codes
            if catalog.families.get(code) == promo.family
        )
    if not counts:
        return None
    best = max(counts.values())
    if best <= 0:
        return None
    winners = [name for name, count in counts.items() if count == best]
    if len(winners) != 1:
        return None
    return winners[0]


def _utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)
