"""Read a deck exported from Pokémon TCG Live and attach it to matches."""

from __future__ import annotations

import re
import sqlite3
from datetime import datetime, timezone

from pokelytics.limitless import Archetype
from pokelytics.names import card_key

_SET = r"(?=[A-Za-z0-9-]*[A-Za-z])[A-Za-z0-9]+(?:-[A-Za-z0-9]+)*"
_LINE = re.compile(rf"^(\d+)\s+(.*)\s+({_SET})\s+(\d+)(?:\s+\S+)*\s*$")
_TOTAL = re.compile(r"^total cards\s*[:\-]\s*(\d+)\s*$", re.IGNORECASE)
_TOKEN = re.compile(r"[a-z0-9']+")
_SKIP = {"ex", "box", "the", "and", "with", "mega", "lead", "control", "spread", "basic"}


class DeckExport:
    def __init__(self, cards: list[dict], total: int, stated: int | None) -> None:
        self.cards = cards
        self.total = total
        self.stated = stated

    @property
    def warning(self) -> str | None:
        expected = self.stated if self.stated is not None else 60
        if self.total == expected:
            return None
        return "total"


def parse_deck_export(text: str) -> DeckExport:
    """Read the game's deck export. The count is the sum of the lines.

    The heading next to Pokémon, Trainer, or Energy is how many lines are in
    that section, so it is not the card count. Total Cards is.
    """
    text = "".join(ch for ch in text.split("\0", 1)[0] if ch in "\n\r\t" or ch.isprintable())
    section = ""
    stated: int | None = None
    cards: list[dict] = []
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line == "-":
            continue
        total = _TOTAL.match(line)
        if total:
            stated = int(total.group(1))
            continue
        heading = _heading(line)
        if heading:
            section = heading
            continue
        if not section:
            continue
        match = _LINE.match(line)
        if not match:
            continue
        cards.append(
            {
                "section": section,
                "count": int(match.group(1)),
                "name": match.group(2).strip(),
                "set_code": match.group(3),
                "number": str(int(match.group(4))),
            }
        )
    return DeckExport(cards, sum(card["count"] for card in cards), stated)


def _heading(line: str) -> str:
    head = line.split(":", 1)[0].casefold()
    head = head.replace("é", "e")
    if head == "pokemon":
        return "pokemon"
    if head == "trainer":
        return "trainer"
    if head == "energy":
        return "energy"
    return ""


def name_from_cards(cards: list[dict], archetypes: list[Archetype]) -> Archetype | None:
    """Use the Limitless play-site name that fits the cards in the list.

    A longer name wins, so Seaking Festival Lead beats Festival Lead when the
    list actually has Seaking. Words like Lead never appear on a card.
    """
    names = [
        card["name"].lower()
        for card in cards
        if not _basic(card_key(card["name"]))
    ]
    best: Archetype | None = None
    best_key = (-1, -1, -1)
    for item in archetypes:
        tokens = [token for token in _TOKEN.findall(item.name.lower()) if token not in _SKIP and len(token) >= 4]
        if not tokens:
            continue
        if not all(any(token in name for name in names) for token in tokens):
            continue
        copies = sum(card["count"] for card in cards if any(token in card["name"].lower() for token in tokens))
        key = (len(tokens), item.count or 0, copies)
        if key > best_key:
            best_key = key
            best = item
    if best is not None and best.slug == "seaking-pre" and _applin_line(names):
        festival = next((item for item in archetypes if item.slug == "festival-lead"), None)
        if festival is not None:
            return festival
    return best


def _applin_line(names: list[str]) -> bool:
    """Festival Lead plays Applin and Dipplin. Seaking Festival Lead does not."""
    return any("applin" in name for name in names) and any("dipplin" in name for name in names)


def _load_archetypes(conn: sqlite3.Connection) -> list[Archetype]:
    rows = conn.execute(
        """
        SELECT slug, name, share, win_rate, count
        FROM archetypes
        WHERE slug != 'other'
        ORDER BY fetched_at DESC
        """
    ).fetchall()
    found: list[Archetype] = []
    seen: set[str] = set()
    for row in rows:
        if row["slug"] in seen:
            continue
        seen.add(row["slug"])
        found.append(Archetype(row["slug"], row["name"], row["share"], row["win_rate"], row["count"]))
    return found


def save_my_deck(
    conn: sqlite3.Connection,
    name: str,
    text: str,
    archetype: str | None = None,
    deck_id: int | None = None,
) -> dict:
    parsed = parse_deck_export(text)
    if not parsed.cards:
        raise ValueError("deck export has no cards")
    chosen = name_from_cards(parsed.cards, _load_archetypes(conn))
    automatic = not name.strip()
    title = name.strip() or (chosen.name if chosen else parsed.cards[0]["name"])
    if automatic:
        title = _fresh_name(conn, title, deck_id)
    tagged = (archetype or "").strip() or (chosen.slug if chosen else None)
    now = datetime.now(timezone.utc).isoformat()
    if deck_id is None:
        cursor = conn.execute(
            """
            INSERT INTO my_decks (name, archetype, created_at, archived)
            VALUES (?, ?, ?, 0)
            """,
            (title, tagged, now),
        )
        deck_id = int(cursor.lastrowid)
    else:
        row = conn.execute("SELECT id FROM my_decks WHERE id = ?", (deck_id,)).fetchone()
        if row is None:
            raise ValueError("deck not found")
        conn.execute(
            "UPDATE my_decks SET name = ?, archetype = ? WHERE id = ?",
            (title, tagged, deck_id),
        )
        conn.execute("DELETE FROM my_deck_cards WHERE deck_id = ?", (deck_id,))
    conn.executemany(
        """
        INSERT INTO my_deck_cards (deck_id, position, section, count, name, set_code, number)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        [
            (deck_id, position, card["section"], card["count"], card["name"], card["set_code"], card["number"])
            for position, card in enumerate(parsed.cards)
        ],
    )
    conn.commit()
    link_my_decks(conn)
    found = my_deck_detail(conn, deck_id)
    assert found is not None
    found["warning"] = parsed.warning
    found["stated"] = parsed.stated if parsed.stated is not None else 60
    return found


def list_my_decks(
    conn: sqlite3.Connection,
    set_code: str | None = None,
    mode: str | None = None,
) -> list[dict]:
    rows = conn.execute(
        """
        SELECT my_decks.*, COALESCE(SUM(my_deck_cards.count), 0) AS cards
        FROM my_decks
        LEFT JOIN my_deck_cards ON my_deck_cards.deck_id = my_decks.id
        WHERE my_decks.archived = 0
        GROUP BY my_decks.id
        ORDER BY my_decks.created_at DESC, my_decks.id DESC
        """
    ).fetchall()
    records = _records(conn, set_code, mode)
    listed = []
    for row in rows:
        item = dict(row)
        item.update(records.get(int(row["id"]), {"games": 0, "wins": 0, "losses": 0, "win_rate": None}))
        listed.append(item)
    return listed


def set_my_deck_archived(conn: sqlite3.Connection, deck_id: int, archived: bool) -> dict | None:
    row = conn.execute("SELECT id FROM my_decks WHERE id = ?", (deck_id,)).fetchone()
    if row is None:
        return None
    conn.execute("UPDATE my_decks SET archived = ? WHERE id = ?", (int(archived), deck_id))
    conn.commit()
    link_my_decks(conn)
    return my_deck_detail(conn, deck_id)


def link_my_decks(conn: sqlite3.Connection) -> None:
    """Point each non-Build & Battle match at the saved deck it played.

    A newer list of the same archetype is a variation. It stays empty until a
    match is chosen by hand, so it does not take the games of the older list.

    A list that contains every Pokémon the player showed explains the match
    on its own, even when only one of those Pokémon appeared. A ranked match
    then takes that list's archetype, unless the name was chosen by hand.
    """
    decks = _eligible_decks(conn)
    rows = conn.execute(
        """
        SELECT id, mode, mode_override, player_deck, player_deck_override,
               opponent, set_code, battle_log
        FROM matches
        WHERE my_deck_override IS NULL
          AND COALESCE(mode_override, mode) != 'prerelease'
        """
    ).fetchall()
    for row in rows:
        seen = {
            card_key(card["name"])
            for card in conn.execute(
                "SELECT name FROM cards_seen WHERE match_id = ? AND owner = 'player'",
                (row["id"],),
            )
            if not _basic(card_key(card["name"]))
        }
        pokemon_used = _pokemon_used(row, seen, decks)
        chosen = _deck_for_cards(seen, decks, pokemon_used)
        ranked = (row["mode_override"] or row["mode"]) == "ranked"
        archetype = (chosen or {}).get("archetype") or ""
        if ranked and not (row["player_deck_override"] or "").strip():
            label = archetype.strip() or _guess_player_deck(conn, row)
            conn.execute(
                "UPDATE matches SET my_deck_id = ?, player_deck = ? WHERE id = ?",
                (chosen["id"] if chosen else None, label, row["id"]),
            )
        else:
            conn.execute(
                "UPDATE matches SET my_deck_id = ? WHERE id = ?",
                (chosen["id"] if chosen else None, row["id"]),
            )
    conn.commit()


def _eligible_decks(conn: sqlite3.Connection) -> list[dict]:
    decks = []
    for deck in conn.execute(
        "SELECT id, created_at, archetype FROM my_decks WHERE archived = 0 ORDER BY created_at, id"
    ):
        keys: set[str] = set()
        pokemon: set[str] = set()
        for card in conn.execute(
            "SELECT name, section FROM my_deck_cards WHERE deck_id = ?",
            (deck["id"],),
        ):
            key = card_key(card["name"])
            if _basic(key):
                continue
            keys.add(key)
            if card["section"] == "pokemon":
                pokemon.add(key)
        decks.append(
            {
                "id": deck["id"],
                "created_at": deck["created_at"],
                "archetype": deck["archetype"],
                "keys": keys,
                "pokemon": pokemon,
            }
        )
    oldest: dict[str, int] = {}
    for deck in decks:
        slug = deck["archetype"]
        if slug and slug not in oldest:
            oldest[slug] = deck["id"]
    return [deck for deck in decks if not deck["archetype"] or oldest[deck["archetype"]] == deck["id"]]


def _pokemon_used(row: sqlite3.Row, seen: set[str], decks: list[dict]) -> set[str]:
    """Pokémon that actually hit the field. Without a log, use the saved lists."""
    from pokelytics.stats import side_stats

    log = (row["battle_log"] or "").strip()
    opponent = row["opponent"] or ""
    player = _player_from_log(log, opponent)
    if log and player and opponent:
        names = side_stats(log, player, opponent)["player"]["pokemon"]
        if names:
            return {card_key(name) for name in names if card_key(name)}
    known = set().union(*(deck["pokemon"] for deck in decks)) if decks else set()
    return seen & known


def _player_from_log(battle_log: str, opponent: str) -> str:
    for raw in (battle_log or "").replace("\u2019", "'").splitlines():
        line = raw.strip()
        if line.endswith("'s Turn") and not line.startswith(opponent):
            return line[: -len("'s Turn")]
    return ""


def _guess_player_deck(conn: sqlite3.Connection, row: sqlite3.Row) -> str | None:
    """Limitless name from the battle log. Keep the stored name when the log is empty."""
    from pokelytics.classify import classify_with_usage
    from pokelytics.db import _usage_tables, archetypes_for
    from pokelytics.parser import parse_battle_text

    log = (row["battle_log"] or "").strip()
    opponent = row["opponent"] or ""
    player = _player_from_log(log, opponent)
    if not log or not player:
        return row["player_deck"]
    parsed = parse_battle_text(log, player)
    player_names = [name for owner, name in parsed.pokemon_plays if owner == "player"]
    player_cards = [card.name for card in parsed.cards if card.owner == "player"]
    if not player_names:
        player_names = player_cards
    if not player_names:
        return row["player_deck"]
    limitless = None
    if row["set_code"]:
        found = conn.execute(
            "SELECT limitless_code FROM sets WHERE code = ?",
            (row["set_code"],),
        ).fetchone()
        limitless = found["limitless_code"] if found else None
    decks = archetypes_for(conn, limitless)
    table = _usage_tables(conn).get(limitless or "", {})
    chosen = classify_with_usage(player_names, player_cards, decks, table)
    return chosen.slug if chosen else None


def _deck_for_cards(seen: set[str], decks: list[dict], pokemon_used: set[str] | None = None) -> dict | None:
    """Prefer the one list that contains every Pokémon the player showed.

    Two lists that both contain those Pokémon stay unmatched, because the
    support cards sit in most decks. A Pokémon that is missing from the saved
    lists still belongs to the match, so it blocks a list that does not run it.
    """
    seen_pokemon = pokemon_used if pokemon_used is not None else seen
    explaining = [deck for deck in decks if seen_pokemon and seen_pokemon <= deck["pokemon"]]
    if len(explaining) == 1:
        return explaining[0]
    return None


def my_deck_detail(conn: sqlite3.Connection, deck_id: int) -> dict | None:
    deck = conn.execute("SELECT * FROM my_decks WHERE id = ?", (deck_id,)).fetchone()
    if deck is None:
        return None
    cards = conn.execute(
        """
        SELECT section, count, name, set_code, number
        FROM my_deck_cards WHERE deck_id = ? ORDER BY position
        """,
        (deck_id,),
    ).fetchall()
    matches = conn.execute(
        """
        SELECT matches.id, matches.result, matches.opponent_deck
        FROM matches
        WHERE COALESCE(matches.my_deck_override, matches.my_deck_id) = ?
          AND COALESCE(matches.mode_override, matches.mode) != 'prerelease'
        """,
        (deck_id,),
    ).fetchall()
    seen_by_match: dict[int, set[str]] = {}
    prints_by_match: dict[int, dict[str, set[tuple[str, str]]]] = {}
    for match in matches:
        rows = conn.execute(
            """
            SELECT name, set_code, number FROM cards_seen
            WHERE match_id = ? AND owner = 'player'
            """,
            (match["id"],),
        ).fetchall()
        seen_by_match[match["id"]] = {card_key(row["name"]) for row in rows}
        grouped: dict[str, set[tuple[str, str]]] = {}
        for row in rows:
            grouped.setdefault(card_key(row["name"]), set()).add((row["set_code"], row["number"]))
        prints_by_match[match["id"]] = grouped
    wins = sum(1 for match in matches if match["result"] == "win")
    by_opponent: dict[str, dict[str, int]] = {}
    for match in matches:
        bucket = by_opponent.setdefault(match["opponent_deck"] or "", {"wins": 0, "losses": 0})
        bucket["wins" if match["result"] == "win" else "losses"] += 1
    card_stats = []
    grouped_cards: dict[str, dict] = {}
    for card in cards:
        key = card_key(card["name"])
        item = grouped_cards.setdefault(
            key,
            {"name": card["name"], "count": 0, "section": card["section"]},
        )
        item["count"] += card["count"]
    for key, item in grouped_cards.items():
        if _basic(key):
            continue
        appeared = [match for match in matches if key in seen_by_match[match["id"]]]
        hidden = [match for match in matches if key not in seen_by_match[match["id"]]]
        copies = [
            len(prints_by_match[match["id"]].get(key, set()))
            for match in appeared
        ]
        card_stats.append(
            {
                "name": item["name"],
                "section": item["section"],
                "count": item["count"],
                "matches": len(appeared),
                "win_rate_seen": _rate(appeared),
                "win_rate_hidden": _rate(hidden),
                "average_copies": (sum(copies) / len(copies)) if copies else None,
            }
        )
    return {
        "id": deck["id"],
        "name": deck["name"],
        "archetype": deck["archetype"],
        "created_at": deck["created_at"],
        "archived": bool(deck["archived"]),
        "total": sum(card["count"] for card in cards),
        "cards": [dict(card) for card in cards],
        "games": len(matches),
        "wins": wins,
        "losses": len(matches) - wins,
        "win_rate": _rate(matches),
        "opponents": [
            {"deck": name, "wins": bucket["wins"], "losses": bucket["losses"]}
            for name, bucket in sorted(by_opponent.items(), key=lambda item: -(item[1]["wins"] + item[1]["losses"]))
        ],
        "card_stats": card_stats,
    }


def _fresh_name(conn: sqlite3.Connection, title: str, deck_id: int | None) -> str:
    taken = {
        row["name"]
        for row in conn.execute("SELECT id, name FROM my_decks WHERE archived = 0")
        if deck_id is None or row["id"] != deck_id
    }
    if title not in taken:
        return title
    number = 2
    while f"{title} {number}" in taken:
        number += 1
    return f"{title} {number}"


def _records(conn: sqlite3.Connection, set_code: str | None, mode: str | None) -> dict[int, dict]:
    from pokelytics.db import _filters

    where, params = _filters(set_code, mode)
    linked = "COALESCE(matches.my_deck_override, matches.my_deck_id) IS NOT NULL"
    where = f"{where} AND {linked}" if where else f" WHERE {linked}"
    found: dict[int, dict] = {}
    for row in conn.execute(
        f"""
        SELECT COALESCE(matches.my_deck_override, matches.my_deck_id) AS deck_id,
               COUNT(*) AS games,
               SUM(CASE WHEN matches.result = 'win' THEN 1 ELSE 0 END) AS wins
        FROM matches
        {where}
        GROUP BY deck_id
        """,
        params,
    ):
        games = int(row["games"])
        wins = int(row["wins"] or 0)
        found[int(row["deck_id"])] = {
            "games": games,
            "wins": wins,
            "losses": games - wins,
            "win_rate": round(wins / games, 4) if games else None,
        }
    return found


def _basic(key: str) -> bool:
    return key.startswith("basic ") and key.endswith(" energy")


def _rate(matches: list) -> float | None:
    if not matches:
        return None
    wins = sum(1 for match in matches if match["result"] == "win")
    return round(100 * wins / len(matches), 1)
