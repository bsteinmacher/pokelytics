"""Tell a Build & Battle match from the cards that reached the log."""

from __future__ import annotations

import re
from datetime import datetime, timezone

from pokelytics.build_battle_lists import DeckList, ListCard
from pokelytics.names import card_key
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
    deck_lists: dict[str, list[DeckList]] | None = None,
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
    code = _set_code(cards, registered, catalog, sets, deck_lists)
    if code is None:
        return None
    linked = _linked(code, registered[code], catalog, sets)
    known = _known_lists(code, registered[code], deck_lists)
    return {
        "set_code": code,
        "player_deck": _side_deck(cards, "player", linked, catalog, known),
        "opponent_deck": _side_deck(cards, "opponent", linked, catalog, known),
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
    deck_lists: dict[str, list[DeckList]] | None,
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
        named = _list_beats_count(cards, registered, deck_lists, dominant, counts)
        return named or dominant
    promo_sets = []
    for code, names in registered.items():
        linked = _linked(code, names, catalog, sets)
        codes = {promo.code for _, promo in linked if promo is not None}
        if any(f"{card.set_code}_{card.number}" in codes for card in cards):
            promo_sets.append(code)
    if len(promo_sets) == 1:
        return promo_sets[0]
    listed = _set_from_lists(cards, registered, deck_lists)
    if total < _MIN_CARDS:
        return listed
    if listed is not None and counts.get(listed, 0) / total >= _SHARE:
        return listed
    return None


def _counts_toward_set(card: SeenCard) -> bool:
    if card.set_code in {"mee", "sve"} or card.set_code.endswith("bsp"):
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
    known: list[DeckList] | None,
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
    if known:
        named = _winner(_exclusive_hits(cards, owner, known))
        if named:
            return named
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


def _known_lists(
    set_code: str,
    names: list[str],
    deck_lists: dict[str, list[DeckList]] | None,
) -> list[DeckList] | None:
    if not deck_lists:
        return None
    by_name = {deck.name: deck for deck in deck_lists.get(set_code, [])}
    if any(name not in by_name for name in names):
        return None
    return [by_name[name] for name in names]


def _set_scores(
    cards: list[SeenCard],
    registered: dict[str, list[str]],
    deck_lists: dict[str, list[DeckList]] | None,
) -> dict[str, int]:
    if not deck_lists:
        return {}
    scores: dict[str, int] = {}
    for code, names in registered.items():
        known = _known_lists(code, names, deck_lists)
        if not known:
            continue
        narrowed = [_only_set_cards(deck, code) for deck in known]
        scores[code] = sum(_exclusive_hits(cards, None, narrowed).values())
    return scores


def _set_from_lists(
    cards: list[SeenCard],
    registered: dict[str, list[str]],
    deck_lists: dict[str, list[DeckList]] | None,
) -> str | None:
    """A few cards from one Build & Battle list are enough to name the set."""
    scores = _set_scores(cards, registered, deck_lists)
    best = max(scores.values(), default=0)
    if best <= 0:
        return None
    winners = [code for code, score in scores.items() if score == best]
    if len(winners) != 1:
        return None
    return winners[0]


def _list_beats_count(
    cards: list[SeenCard],
    registered: dict[str, list[str]],
    deck_lists: dict[str, list[DeckList]] | None,
    dominant: str,
    counts: dict[str, int],
) -> str | None:
    """Staples from an older set can outnumber the cards of the deck that was played."""
    scores = _set_scores(cards, registered, deck_lists)
    best = max(scores.values(), default=0)
    if best <= 0 or scores.get(dominant, 0) >= best:
        return None
    winners = [code for code, score in scores.items() if score == best]
    if len(winners) != 1:
        return None
    listed = winners[0]
    if counts.get(listed, 0) + 1 < counts.get(dominant, 0):
        return None
    return listed


def _only_set_cards(deck: DeckList, set_code: str) -> DeckList:
    era = re.match(r"[a-z]+", set_code)
    promo_set = f"{era.group()}bsp" if era else ""
    kept = tuple(card for card in deck.cards if card.set_code in {set_code, promo_set})
    return DeckList(set_code=deck.set_code, name=deck.name, cards=kept)


def _exclusive_hits(cards: list[SeenCard], owner: str | None, decks: list[DeckList]) -> dict[str, int]:
    """Count cards that appear in exactly one of these decks."""
    scores = {deck.name: 0 for deck in decks}
    twins = _code_names(decks)
    seen: set[tuple[str, str, str, str]] = set()
    for card in cards:
        if owner is not None and card.owner != owner:
            continue
        ident = (card.owner, card.set_code, card.number, card_key(card.name))
        if ident in seen:
            continue
        seen.add(ident)
        hits = [
            deck.name
            for deck in decks
            if any(_same_list_card(card, item, twins) for item in deck.cards)
        ]
        if len(hits) == 1:
            scores[hits[0]] += 1
    return scores


def _winner(scores: dict[str, int]) -> str | None:
    best = max(scores.values(), default=0)
    if best <= 0:
        return None
    winners = [name for name, score in scores.items() if score == best]
    if len(winners) != 1:
        return None
    return winners[0]


def _code_names(decks: list[DeckList]) -> dict[tuple[str, str], set[str]]:
    found: dict[tuple[str, str], set[str]] = {}
    for deck in decks:
        for card in deck.cards:
            if not card.set_code or not card.number:
                continue
            found.setdefault((card.set_code, str(int(card.number))), set()).add(card_key(card.name))
    return found


def _same_list_card(seen: SeenCard, card: ListCard, twins: dict[tuple[str, str], set[str]]) -> bool:
    if card_key(seen.name) == card_key(card.name):
        return True
    if not card.set_code or not card.number:
        return False
    if seen.set_code != card.set_code or str(int(seen.number)) != str(int(card.number)):
        return False
    return len(twins.get((card.set_code, str(int(card.number))), set())) == 1


def _utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)
