"""SQLite storage and stat queries."""

from __future__ import annotations

import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from pokelytics.classify import classify
from pokelytics.limitless import Archetype, fetch_archetypes
from pokelytics.parser import ParsedMatch, parse_battle_file
from pokelytics.sets import CardSet, load_sets, set_for_match

SCHEMA = """
CREATE TABLE IF NOT EXISTS sets (
    code TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    released_at TEXT NOT NULL,
    limitless_code TEXT
);
CREATE TABLE IF NOT EXISTS archetypes (
    limitless_code TEXT NOT NULL,
    slug TEXT NOT NULL,
    name TEXT NOT NULL,
    share REAL,
    win_rate REAL,
    count INTEGER,
    fetched_at TEXT NOT NULL,
    PRIMARY KEY (limitless_code, slug)
);
CREATE TABLE IF NOT EXISTS matches (
    id INTEGER PRIMARY KEY,
    source_file TEXT NOT NULL UNIQUE,
    played_at TEXT NOT NULL,
    opponent TEXT NOT NULL,
    result TEXT NOT NULL,
    reason TEXT NOT NULL,
    won_coin INTEGER NOT NULL,
    went_first INTEGER NOT NULL,
    player_mulligans INTEGER NOT NULL,
    opponent_mulligans INTEGER NOT NULL,
    turns INTEGER NOT NULL,
    player_prizes INTEGER NOT NULL,
    opponent_prizes INTEGER NOT NULL,
    mode TEXT NOT NULL DEFAULT 'ranked',
    set_code TEXT,
    detected_set TEXT,
    prerelease_set TEXT,
    prerelease_deck TEXT,
    player_deck TEXT,
    opponent_deck TEXT,
    player_deck_override TEXT,
    opponent_deck_override TEXT,
    mode_override TEXT,
    battle_log TEXT NOT NULL,
    client_errors INTEGER NOT NULL DEFAULT 0,
    client_log TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS prerelease_decks (
    set_code TEXT NOT NULL,
    slot INTEGER NOT NULL,
    name TEXT NOT NULL,
    PRIMARY KEY (set_code, slot)
);
CREATE TABLE IF NOT EXISTS cards_seen (
    match_id INTEGER NOT NULL REFERENCES matches(id) ON DELETE CASCADE,
    owner TEXT NOT NULL,
    set_code TEXT NOT NULL,
    number TEXT NOT NULL,
    name TEXT NOT NULL,
    kind TEXT NOT NULL
);
"""


def connect(database: Path) -> sqlite3.Connection:
    database.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(database)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.executescript(SCHEMA)
    _migrate(conn)
    return conn


def _migrate(conn: sqlite3.Connection) -> None:
    columns = {row["name"] for row in conn.execute("PRAGMA table_info(matches)")}
    for column in ("detected_set", "prerelease_set", "prerelease_deck"):
        if column not in columns:
            conn.execute(f"ALTER TABLE matches ADD COLUMN {column} TEXT")
    conn.commit()


def sync_sets(conn: sqlite3.Connection, sets: list[CardSet]) -> None:
    for item in sets:
        conn.execute(
            """
            INSERT INTO sets (code, name, released_at, limitless_code)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(code) DO UPDATE SET
                name = excluded.name,
                released_at = excluded.released_at,
                limitless_code = excluded.limitless_code
            """,
            (item.code, item.name, item.released_at.isoformat(), item.limitless_code),
        )
    codes = [item.code for item in sets]
    if codes:
        marks = ",".join("?" for _ in codes)
        conn.execute(f"DELETE FROM sets WHERE code NOT IN ({marks})", codes)
    else:
        conn.execute("DELETE FROM sets")
    for row in conn.execute("SELECT id, played_at FROM matches"):
        played = datetime.fromisoformat(row["played_at"])
        if played.tzinfo is None:
            played = played.replace(tzinfo=timezone.utc)
        chosen = set_for_match(sets, played)
        conn.execute(
            "UPDATE matches SET set_code = ? WHERE id = ?",
            (chosen.code if chosen else None, row["id"]),
        )
    conn.commit()


def archetypes_for(conn: sqlite3.Connection, limitless_code: str | None) -> list[Archetype]:
    if not limitless_code:
        return []
    rows = conn.execute(
        """
        SELECT slug, name, share, win_rate, count
        FROM archetypes WHERE limitless_code = ?
        """,
        (limitless_code,),
    ).fetchall()
    return [
        Archetype(row["slug"], row["name"], row["share"], row["win_rate"], row["count"])
        for row in rows
    ]


def refresh_archetypes(conn: sqlite3.Connection, limitless_code: str, html: str | None = None) -> int:
    found = fetch_archetypes(limitless_code, html=html)
    now = datetime.now(timezone.utc).isoformat()
    for item in found:
        conn.execute(
            """
            INSERT INTO archetypes (limitless_code, slug, name, share, win_rate, count, fetched_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(limitless_code, slug) DO UPDATE SET
                name = excluded.name,
                share = excluded.share,
                win_rate = excluded.win_rate,
                count = excluded.count,
                fetched_at = excluded.fetched_at
            """,
            (limitless_code, item.slug, item.name, item.share, item.win_rate, item.count, now),
        )
    conn.commit()
    return len(found)


def import_logs(conn: sqlite3.Connection, logs_dir: Path, player_name: str, sets: list[CardSet]) -> int:
    folder = logs_dir / "matches"
    if not folder.is_dir():
        return 0
    added = 0
    for path in sorted(folder.glob("*_win.txt")) + sorted(folder.glob("*_loss.txt")):
        parsed = parse_battle_file(path, player_name)
        if _upsert(conn, parsed, sets):
            added += 1
    conn.commit()
    return added


def _upsert(conn: sqlite3.Connection, parsed: ParsedMatch, sets: list[CardSet]) -> bool:
    played = datetime.fromisoformat(parsed.played_at).replace(tzinfo=timezone.utc)
    chosen = set_for_match(sets, played)
    set_code = chosen.code if chosen else None
    limitless = chosen.limitless_code if chosen else None
    decks = archetypes_for(conn, limitless)
    player_names = [name for owner, name in parsed.pokemon_plays if owner == "player"]
    opp_names = [name for owner, name in parsed.pokemon_plays if owner == "opponent"]
    if not player_names:
        player_names = [card.name for card in parsed.cards if card.owner == "player"]
    if not opp_names:
        opp_names = [card.name for card in parsed.cards if card.owner == "opponent"]
    player_deck = classify(player_names, decks)
    opponent_deck = classify(opp_names, decks)
    client_path_text = ""
    existing = conn.execute(
        "SELECT id, player_deck_override, opponent_deck_override, mode_override FROM matches WHERE source_file = ?",
        (parsed.source_file,),
    ).fetchone()
    values = (
        parsed.played_at,
        parsed.opponent,
        parsed.result,
        parsed.reason,
        int(parsed.won_coin),
        int(parsed.went_first),
        parsed.player_mulligans,
        parsed.opponent_mulligans,
        parsed.turns,
        parsed.player_prizes,
        parsed.opponent_prizes,
        set_code,
        parsed.detected_set,
        player_deck.slug if player_deck else None,
        opponent_deck.slug if opponent_deck else None,
        parsed.battle_text,
        parsed.client_errors,
        client_path_text,
        parsed.source_file,
    )
    if existing:
        conn.execute(
            """
            UPDATE matches SET
                played_at=?, opponent=?, result=?, reason=?, won_coin=?, went_first=?,
                player_mulligans=?, opponent_mulligans=?, turns=?, player_prizes=?,
                opponent_prizes=?, set_code=?, detected_set=?, player_deck=?, opponent_deck=?,
                battle_log=?, client_errors=?, client_log=?
            WHERE source_file=?
            """,
            values,
        )
        match_id = existing["id"]
        conn.execute("DELETE FROM cards_seen WHERE match_id = ?", (match_id,))
        created = False
    else:
        cursor = conn.execute(
            """
            INSERT INTO matches (
                played_at, opponent, result, reason, won_coin, went_first,
                player_mulligans, opponent_mulligans, turns, player_prizes,
                opponent_prizes, set_code, detected_set, player_deck, opponent_deck,
                battle_log, client_errors, client_log, source_file
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            values,
        )
        match_id = cursor.lastrowid
        created = True
    conn.executemany(
        """
        INSERT INTO cards_seen (match_id, owner, set_code, number, name, kind)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        [
            (match_id, card.owner, card.set_code, card.number, card.name, card.kind)
            for card in parsed.cards
        ],
    )
    return created


def effective_deck(row: sqlite3.Row, side: str) -> str | None:
    if side == "player" and effective_mode(row) == "prerelease":
        named = (row["prerelease_deck"] or "").strip()
        if named:
            return named
    override = row[f"{side}_deck_override"]
    return override if override else row[f"{side}_deck"]


def effective_mode(row: sqlite3.Row) -> str:
    return row["mode_override"] or row["mode"]


def _filters(set_code: str | None, mode: str | None) -> tuple[str, list[str]]:
    clauses = []
    params: list[str] = []
    if set_code:
        clauses.append(
            """
            CASE
                WHEN COALESCE(mode_override, mode) = 'prerelease'
                THEN COALESCE(NULLIF(prerelease_set, ''), NULLIF(detected_set, ''), set_code)
                ELSE set_code
            END = ?
            """
        )
        params.append(set_code)
    if mode and mode != "all":
        clauses.append("COALESCE(mode_override, mode) = ?")
        params.append(mode)
    where = (" WHERE " + " AND ".join(clauses)) if clauses else ""
    return where, params


def list_matches(conn: sqlite3.Connection, set_code: str | None, mode: str | None) -> list[dict]:
    where, params = _filters(set_code, mode)
    rows = conn.execute(
        f"SELECT * FROM matches{where} ORDER BY played_at DESC, id DESC",
        params,
    ).fetchall()
    return [_public_match(row) for row in rows]


def get_match(conn: sqlite3.Connection, match_id: int) -> dict | None:
    row = conn.execute("SELECT * FROM matches WHERE id = ?", (match_id,)).fetchone()
    if row is None:
        return None
    cards = conn.execute(
        "SELECT owner, set_code, number, name, kind FROM cards_seen WHERE match_id = ? ORDER BY rowid",
        (match_id,),
    ).fetchall()
    payload = _public_match(row, include_log=True)
    payload["cards"] = [dict(card) for card in cards]
    return payload


_MATCH_COLUMNS = {
    "player_deck": "player_deck_override",
    "opponent_deck": "opponent_deck_override",
    "mode": "mode_override",
    "prerelease_set": "prerelease_set",
    "prerelease_deck": "prerelease_deck",
}


def update_match(conn: sqlite3.Connection, match_id: int, **changes: str | None) -> dict | None:
    current = conn.execute("SELECT id FROM matches WHERE id = ?", (match_id,)).fetchone()
    if current is None:
        return None
    for key, value in changes.items():
        column = _MATCH_COLUMNS.get(key)
        if column is None:
            continue
        stored = value.strip() if isinstance(value, str) else value
        conn.execute(
            f"UPDATE matches SET {column} = ? WHERE id = ?",
            (stored or None, match_id),
        )
    conn.commit()
    return get_match(conn, match_id)


def prerelease_decks(conn: sqlite3.Connection, set_code: str) -> list[dict]:
    rows = {
        row["slot"]: row["name"]
        for row in conn.execute(
            "SELECT slot, name FROM prerelease_decks WHERE set_code = ? ORDER BY slot",
            (set_code,),
        )
    }
    return [{"slot": slot, "name": rows.get(slot, "")} for slot in range(1, 5)]


def save_prerelease_decks(conn: sqlite3.Connection, set_code: str, names: list[str]) -> list[dict]:
    if len(names) != 4:
        raise ValueError("a prerelease has exactly 4 decks")
    for slot, name in enumerate(names, start=1):
        conn.execute(
            """
            INSERT INTO prerelease_decks (set_code, slot, name)
            VALUES (?, ?, ?)
            ON CONFLICT(set_code, slot) DO UPDATE SET name = excluded.name
            """,
            (set_code, slot, name.strip()),
        )
    conn.commit()
    return prerelease_decks(conn, set_code)


def summary(
    conn: sqlite3.Connection,
    set_code: str | None,
    mode: str | None,
    limit: int | None = None,
) -> dict:
    rows = _rows(conn, set_code, mode)
    if limit is not None and limit > 0:
        rows = rows[:limit]
    wins = sum(1 for row in rows if row["result"] == "win")
    losses = sum(1 for row in rows if row["result"] == "loss")
    first = [row for row in rows if row["went_first"]]
    second = [row for row in rows if not row["went_first"]]
    first_wins = sum(1 for row in first if row["result"] == "win")
    second_wins = sum(1 for row in second if row["result"] == "win")
    return {
        "games": len(rows),
        "wins": wins,
        "losses": losses,
        "win_rate": _rate(wins, len(rows)),
        "went_first_games": len(first),
        "went_first_wins": first_wins,
        "went_first_losses": len(first) - first_wins,
        "went_first_win_rate": _rate(first_wins, len(first)),
        "went_second_games": len(second),
        "went_second_wins": second_wins,
        "went_second_losses": len(second) - second_wins,
        "went_second_win_rate": _rate(second_wins, len(second)),
        "streak": _streak(rows),
        "top_decks": _group(rows, lambda row: effective_deck(row, "player") or "unknown")[:3],
    }


def deck_stats(conn: sqlite3.Connection, set_code: str | None, mode: str | None) -> list[dict]:
    rows = _rows(conn, set_code, mode)
    return _group(rows, lambda row: effective_deck(row, "player") or "unknown")


def matchup_stats(conn: sqlite3.Connection, set_code: str | None, mode: str | None) -> list[dict]:
    rows = _rows(conn, set_code, mode)
    buckets: dict[tuple[str, str], list[sqlite3.Row]] = {}
    for row in rows:
        key = (
            effective_deck(row, "player") or "unknown",
            effective_deck(row, "opponent") or "unknown",
        )
        buckets.setdefault(key, []).append(row)
    stats = []
    for (player_deck, opponent_deck), group in buckets.items():
        wins = sum(1 for row in group if row["result"] == "win")
        stats.append(
            {
                "player_deck": player_deck,
                "opponent_deck": opponent_deck,
                "games": len(group),
                "wins": wins,
                "losses": len(group) - wins,
                "win_rate": _rate(wins, len(group)),
            }
        )
    stats.sort(key=lambda item: (-item["games"], item["player_deck"], item["opponent_deck"]))
    return stats


def opponent_stats(conn: sqlite3.Connection, set_code: str | None, mode: str | None) -> list[dict]:
    rows = _rows(conn, set_code, mode)
    grouped = _group(rows, lambda row: effective_deck(row, "opponent") or "unknown")
    shares = {
        row["slug"]: row["share"]
        for row in conn.execute("SELECT slug, share FROM archetypes").fetchall()
    }
    for item in grouped:
        item["meta_share"] = shares.get(item["deck"])
    return grouped


def _rows(conn: sqlite3.Connection, set_code: str | None, mode: str | None) -> list[sqlite3.Row]:
    where, params = _filters(set_code, mode)
    return conn.execute(
        f"SELECT * FROM matches{where} ORDER BY played_at DESC, id DESC",
        params,
    ).fetchall()


def _group(rows: list[sqlite3.Row], key) -> list[dict]:
    buckets: dict[str, list[sqlite3.Row]] = {}
    for row in rows:
        buckets.setdefault(key(row), []).append(row)
    stats = []
    for deck, group in buckets.items():
        wins = sum(1 for row in group if row["result"] == "win")
        stats.append(
            {
                "deck": deck,
                "games": len(group),
                "wins": wins,
                "losses": len(group) - wins,
                "win_rate": _rate(wins, len(group)),
            }
        )
    stats.sort(key=lambda item: (-item["games"], item["deck"]))
    return stats


def _rate(wins: int, games: int) -> float | None:
    if games == 0:
        return None
    return round(wins / games, 4)


def _streak(rows: list[sqlite3.Row]) -> dict:
    if not rows:
        return {"result": None, "count": 0}
    current = rows[0]["result"]
    count = 0
    for row in rows:
        if row["result"] != current:
            break
        count += 1
    return {"result": current, "count": count}


def _public_match(row: sqlite3.Row, include_log: bool = False) -> dict:
    payload = {
        "id": row["id"],
        "played_at": row["played_at"],
        "opponent": row["opponent"],
        "result": row["result"],
        "reason": row["reason"],
        "won_coin": bool(row["won_coin"]),
        "went_first": bool(row["went_first"]),
        "player_mulligans": row["player_mulligans"],
        "opponent_mulligans": row["opponent_mulligans"],
        "turns": row["turns"],
        "player_prizes": row["player_prizes"],
        "opponent_prizes": row["opponent_prizes"],
        "mode": effective_mode(row),
        "set_code": row["set_code"],
        "detected_set": row["detected_set"],
        "prerelease_set": row["prerelease_set"],
        "prerelease_deck": row["prerelease_deck"],
        "player_deck": effective_deck(row, "player"),
        "opponent_deck": effective_deck(row, "opponent"),
        "player_deck_override": row["player_deck_override"],
        "opponent_deck_override": row["opponent_deck_override"],
        "player_deck_guess": row["player_deck"],
        "opponent_deck_guess": row["opponent_deck"],
        "client_errors": row["client_errors"],
        "source_file": row["source_file"],
    }
    if include_log:
        payload["battle_log"] = row["battle_log"]
    return payload


def load_client_log(logs_dir: Path, source_file: str) -> str:
    path = logs_dir / "matches" / source_file.replace(".txt", "_client.log")
    if not path.is_file():
        return ""
    return path.read_text(encoding="utf-8", errors="replace")
