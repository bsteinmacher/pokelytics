"""SQLite storage and stat queries."""

from __future__ import annotations

import hashlib
import sqlite3
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

from pokelytics.build_battle import detect
from pokelytics.build_battle_lists import lists_by_set, load_deck_lists
from pokelytics.classify import classify_with_usage
from pokelytics.limitless import (
    USAGE_FORMAT,
    Archetype,
    fetch_archetypes,
    fetch_deck_index,
    fetch_usage_cards,
    match_deck_id,
)
from pokelytics.names import card_key
from pokelytics.parser import ParsedMatch, UnfinishedLog, battle_identity, parse_battle_file
from pokelytics.promos import Catalog
from pokelytics.ranklog import clean_rank_readings, read_modes_csv, read_rank_csv
from pokelytics.stats import opening_coin, prize_total, side_stats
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
    icon TEXT,
    icons TEXT,
    PRIMARY KEY (limitless_code, slug)
);
CREATE TABLE IF NOT EXISTS archetype_cards (
    limitless_code TEXT NOT NULL,
    slug TEXT NOT NULL,
    position INTEGER NOT NULL,
    name TEXT NOT NULL,
    copies REAL NOT NULL,
    PRIMARY KEY (limitless_code, slug, position)
);
CREATE TABLE IF NOT EXISTS deck_art (
    key TEXT PRIMARY KEY,
    set_code TEXT NOT NULL,
    number TEXT NOT NULL,
    name TEXT NOT NULL,
    rarity TEXT NOT NULL,
    file TEXT NOT NULL,
    chosen_by TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS rank_entries (
    id INTEGER PRIMARY KEY,
    recorded_at TEXT NOT NULL,
    league TEXT NOT NULL,
    tier TEXT NOT NULL,
    points INTEGER
);
CREATE TABLE IF NOT EXISTS matches (
    id INTEGER PRIMARY KEY,
    source_file TEXT NOT NULL UNIQUE,
    played_at TEXT NOT NULL,
    opponent TEXT NOT NULL,
    result TEXT NOT NULL,
    reason TEXT NOT NULL,
    won_coin INTEGER,
    went_first INTEGER,
    coin_call TEXT,
    coin_caller TEXT,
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
    run_id INTEGER,
    manual INTEGER NOT NULL DEFAULT 0,
    player_deck TEXT,
    opponent_deck TEXT,
    player_deck_override TEXT,
    opponent_deck_override TEXT,
    mode_override TEXT,
    screen_mode TEXT,
    rank_delta INTEGER,
    rank_shared INTEGER,
    my_deck_id INTEGER,
    my_deck_override INTEGER,
    battle_log TEXT NOT NULL,
    client_errors INTEGER NOT NULL DEFAULT 0,
    client_log TEXT NOT NULL DEFAULT '',
    log_identity TEXT
);
CREATE TABLE IF NOT EXISTS prerelease_runs (
    id INTEGER PRIMARY KEY,
    set_code TEXT NOT NULL,
    deck_name TEXT NOT NULL,
    started_at TEXT NOT NULL,
    custom INTEGER NOT NULL DEFAULT 0,
    deck_chosen_by TEXT NOT NULL DEFAULT 'auto'
);
CREATE TABLE IF NOT EXISTS prerelease_settings (
    set_code TEXT PRIMARY KEY,
    available INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS prerelease_decks (
    set_code TEXT NOT NULL,
    slot INTEGER NOT NULL,
    name TEXT NOT NULL,
    PRIMARY KEY (set_code, slot)
);
CREATE TABLE IF NOT EXISTS prerelease_deck_cards (
    set_code TEXT NOT NULL,
    deck_name TEXT NOT NULL,
    position INTEGER NOT NULL,
    name TEXT NOT NULL,
    printed TEXT NOT NULL,
    count INTEGER NOT NULL,
    section TEXT NOT NULL,
    card_set TEXT,
    number TEXT,
    PRIMARY KEY (set_code, deck_name, position)
);
CREATE TABLE IF NOT EXISTS my_decks (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    archetype TEXT,
    created_at TEXT NOT NULL,
    archived INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS my_deck_cards (
    deck_id INTEGER NOT NULL REFERENCES my_decks(id) ON DELETE CASCADE,
    position INTEGER NOT NULL,
    section TEXT NOT NULL,
    count INTEGER NOT NULL,
    name TEXT NOT NULL,
    set_code TEXT NOT NULL,
    number TEXT NOT NULL,
    PRIMARY KEY (deck_id, position)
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
    added_run = "run_id" not in columns
    if added_run:
        conn.execute("ALTER TABLE matches ADD COLUMN run_id INTEGER")
    if "manual" not in columns:
        conn.execute("ALTER TABLE matches ADD COLUMN manual INTEGER NOT NULL DEFAULT 0")
    if "coin_caller" not in columns:
        conn.execute("ALTER TABLE matches ADD COLUMN coin_caller TEXT")
    if "screen_mode" not in columns:
        conn.execute("ALTER TABLE matches ADD COLUMN screen_mode TEXT")
    if "rank_delta" not in columns:
        conn.execute("ALTER TABLE matches ADD COLUMN rank_delta INTEGER")
    if "rank_shared" not in columns:
        conn.execute("ALTER TABLE matches ADD COLUMN rank_shared INTEGER")
    if "my_deck_id" not in columns:
        conn.execute("ALTER TABLE matches ADD COLUMN my_deck_id INTEGER")
    if "my_deck_override" not in columns:
        conn.execute("ALTER TABLE matches ADD COLUMN my_deck_override INTEGER")
    archetype_columns = {row["name"] for row in conn.execute("PRAGMA table_info(archetypes)")}
    if "icon" not in archetype_columns:
        conn.execute("ALTER TABLE archetypes ADD COLUMN icon TEXT")
    if "icons" not in archetype_columns:
        conn.execute("ALTER TABLE archetypes ADD COLUMN icons TEXT")
    run_columns = {row["name"] for row in conn.execute("PRAGMA table_info(prerelease_runs)")}
    if "custom" not in run_columns:
        conn.execute("ALTER TABLE prerelease_runs ADD COLUMN custom INTEGER NOT NULL DEFAULT 0")
    if "deck_chosen_by" not in run_columns:
        conn.execute(
            "ALTER TABLE prerelease_runs ADD COLUMN deck_chosen_by TEXT NOT NULL DEFAULT 'auto'"
        )
    if added_run:
        pending = conn.execute(
            """
            SELECT id FROM matches
            WHERE COALESCE(mode_override, mode) = 'prerelease' AND run_id IS NULL
            ORDER BY played_at, id
            """
        ).fetchall()
        for row in pending:
            _place_prerelease(conn, row["id"])
    _relax_match_flags(conn)
    _retarget_cards(conn)
    _ensure_log_identity(conn)
    conn.execute("UPDATE rank_entries SET league = 'master', tier = 'master' WHERE league = 'arceus'")
    _seed_prerelease_lists(conn)
    _drop_empty_auto_runs(conn)
    conn.commit()


def _ensure_log_identity(conn: sqlite3.Connection) -> None:
    columns = {row["name"] for row in conn.execute("PRAGMA table_info(matches)")}
    if "log_identity" not in columns:
        conn.execute("ALTER TABLE matches ADD COLUMN log_identity TEXT")
    conn.execute("CREATE INDEX IF NOT EXISTS matches_log_identity ON matches(log_identity)")
    pending = conn.execute(
        "SELECT id, battle_log FROM matches WHERE log_identity IS NULL"
    ).fetchall()
    for row in pending:
        conn.execute(
            "UPDATE matches SET log_identity = ? WHERE id = ?",
            (battle_identity(row["battle_log"] or ""), row["id"]),
        )


def _relax_match_flags(conn: sqlite3.Connection) -> None:
    info = list(conn.execute("PRAGMA table_info(matches)"))
    names = [row["name"] for row in info]
    won = next(row for row in info if row["name"] == "won_coin")
    if "coin_call" in names and not won["notnull"]:
        return
    target = [
        "id", "source_file", "played_at", "opponent", "result", "reason",
        "won_coin", "went_first", "coin_call", "coin_caller", "player_mulligans", "opponent_mulligans",
        "turns", "player_prizes", "opponent_prizes", "mode", "set_code", "detected_set",
        "prerelease_set", "prerelease_deck", "run_id", "manual", "player_deck",
        "opponent_deck", "player_deck_override", "opponent_deck_override", "mode_override",
        "screen_mode", "battle_log", "client_errors", "client_log", "log_identity",
    ]
    previous = set(names)
    select = []
    for name in target:
        if name not in previous:
            select.append("NULL")
        elif name in {"won_coin", "went_first"}:
            select.append(f"CASE WHEN manual = 1 THEN NULL ELSE {name} END")
        else:
            select.append(name)
    create = SCHEMA.split("CREATE TABLE IF NOT EXISTS prerelease_runs", 1)[0].replace(
        "CREATE TABLE IF NOT EXISTS matches", "CREATE TABLE matches", 1
    )
    conn.execute("PRAGMA foreign_keys = OFF")
    conn.executescript(
        f"""
        ALTER TABLE matches RENAME TO matches_previous;
        {create}
        INSERT INTO matches ({", ".join(target)})
        SELECT {", ".join(select)} FROM matches_previous;
        DROP TABLE matches_previous;
        """
    )
    conn.execute("PRAGMA foreign_keys = ON")


def _retarget_cards(conn: sqlite3.Connection) -> None:
    row = conn.execute("SELECT sql FROM sqlite_master WHERE name = 'cards_seen'").fetchone()
    if row is None or "matches_previous" not in row["sql"]:
        return
    conn.execute("PRAGMA foreign_keys = OFF")
    conn.executescript(
        """
        CREATE TABLE cards_seen_new (
            match_id INTEGER NOT NULL REFERENCES matches(id) ON DELETE CASCADE,
            owner TEXT NOT NULL,
            set_code TEXT NOT NULL,
            number TEXT NOT NULL,
            name TEXT NOT NULL,
            kind TEXT NOT NULL
        );
        INSERT INTO cards_seen_new SELECT match_id, owner, set_code, number, name, kind FROM cards_seen;
        DROP TABLE cards_seen;
        ALTER TABLE cards_seen_new RENAME TO cards_seen;
        """
    )
    conn.execute("PRAGMA foreign_keys = ON")


_ENDINGS = {"concede", "no_bench", "timeout", "deck_out", "prize_out", "unknown"}


def _ending_reason(value: str | None) -> str:
    cleaned = (value or "").strip() or "unknown"
    if cleaned not in _ENDINGS:
        raise ValueError("reason is not a match ending")
    return cleaned


def _coin_call(value: str | None) -> str | None:
    if value is None:
        return None
    cleaned = value.strip().lower()
    if not cleaned:
        return None
    if cleaned not in {"heads", "tails"}:
        raise ValueError("coin call must be heads or tails")
    return cleaned


def _blank(value: str | None) -> str | None:
    if value is None:
        return None
    cleaned = value.strip()
    return cleaned or None


def _coin_caller(value: str | None) -> str | None:
    if value is None:
        return None
    cleaned = value.strip().lower()
    if not cleaned:
        return None
    if cleaned not in {"player", "opponent"}:
        raise ValueError("coin caller must be player or opponent")
    return cleaned


def _set_manual_flag(conn: sqlite3.Connection, match_id: int, key: str, value: str | bool | None) -> None:
    if key == "coin_call":
        stored: str | int | None = _coin_call(value if isinstance(value, str) else None)
    elif key == "coin_caller":
        stored = _coin_caller(value if isinstance(value, str) else None)
    else:
        stored = None if value is None else int(bool(value))
    conn.execute(f"UPDATE matches SET {key} = ? WHERE id = ?", (stored, match_id))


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
            INSERT INTO archetypes (limitless_code, slug, name, share, win_rate, count, fetched_at, icon, icons)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(limitless_code, slug) DO UPDATE SET
                name = excluded.name,
                share = excluded.share,
                win_rate = excluded.win_rate,
                count = excluded.count,
                fetched_at = excluded.fetched_at,
                icon = excluded.icon,
                icons = excluded.icons
            """,
            (
                limitless_code,
                item.slug,
                item.name,
                item.share,
                item.win_rate,
                item.count,
                now,
                item.icon,
                ",".join(item.icons),
            ),
        )
    conn.commit()
    if html is None:
        _refresh_usage(conn, limitless_code, found)
    return len(found)


def _refresh_usage(conn: sqlite3.Connection, limitless_code: str, archetypes: list[Archetype]) -> None:
    format_code = USAGE_FORMAT.get(limitless_code)
    if not format_code:
        return
    try:
        index = fetch_deck_index(format_code)
    except OSError:
        return
    conn.execute("DELETE FROM archetype_cards WHERE limitless_code = ?", (limitless_code,))
    for item in archetypes:
        if item.slug == "other":
            continue
        deck_id = match_deck_id(item.name, index)
        if not deck_id:
            continue
        try:
            cards = fetch_usage_cards(deck_id, format_code)
        except OSError:
            continue
        conn.executemany(
            """
            INSERT INTO archetype_cards (limitless_code, slug, position, name, copies)
            VALUES (?, ?, ?, ?, ?)
            """,
            [
                (limitless_code, item.slug, position, card.name, card.copies)
                for position, card in enumerate(cards)
            ],
        )
    conn.commit()


def _usage_tables(conn: sqlite3.Connection) -> dict[str, dict[str, dict[str, float]]]:
    tables: dict[str, dict[str, dict[str, float]]] = {}
    rows = conn.execute(
        "SELECT limitless_code, slug, name, copies FROM archetype_cards"
    ).fetchall()
    for row in rows:
        deck = tables.setdefault(row["limitless_code"], {}).setdefault(row["slug"], {})
        deck[card_key(row["name"])] = row["copies"]
    return tables


def _opponent_list(conn: sqlite3.Connection, row: sqlite3.Row, cards: list[sqlite3.Row]) -> dict | None:
    deck = effective_deck(row, "opponent")
    if not deck or not row["set_code"]:
        return None
    limitless = conn.execute(
        "SELECT limitless_code FROM sets WHERE code = ?",
        (row["set_code"],),
    ).fetchone()
    if limitless is None or not limitless["limitless_code"]:
        return None
    listed = conn.execute(
        """
        SELECT name, copies FROM archetype_cards
        WHERE limitless_code = ? AND slug = ?
        ORDER BY position
        """,
        (limitless["limitless_code"], deck),
    ).fetchall()
    if not listed:
        return None
    seen_keys = {
        card_key(card["name"])
        for card in cards
        if card["owner"] == "opponent"
    }
    seen_names = {
        card_key(card["name"]): card["name"]
        for card in cards
        if card["owner"] == "opponent"
    }
    known = {card_key(item["name"]) for item in listed}
    return {
        "cards": [
            {"name": item["name"], "copies": item["copies"], "seen": card_key(item["name"]) in seen_keys}
            for item in listed
        ],
        "extra": [
            seen_names[key]
            for key in seen_names
            if key not in known and not _basic_energy(key) and _cardish(seen_names[key])
        ],
    }


def _basic_energy(key: str) -> bool:
    return key.startswith("basic ") and key.endswith(" energy")


def _cardish(name: str) -> bool:
    text = name.casefold()
    if "(" in name or " to " in text:
        return False
    return " used " not in text and " took " not in text and " damage" not in text


def import_logs(
    conn: sqlite3.Connection,
    logs_dir: Path,
    player_name: str,
    sets: list[CardSet],
    catalog: Catalog | None = None,
) -> int:
    added = 0
    folder = logs_dir / "matches"
    modes = read_modes_csv(logs_dir / "modes.csv")
    import_rank_log(conn, logs_dir / "rank.csv")
    if folder.is_dir():
        _ensure_log_identity(conn)
        catalog = catalog or Catalog(families={}, promos=[])
        decks_by_set = _registered_decks(conn)
        deck_lists = lists_by_set()
        usage = _usage_tables(conn)
        paths = sorted(
            [*folder.glob("*_win.txt"), *folder.glob("*_loss.txt"), *folder.glob("*_unknown.txt")]
        )
        for path in paths:
            try:
                parsed = parse_battle_file(path, player_name)
            except UnfinishedLog:
                continue
            skip, dropped = _same_log_already_kept(conn, parsed)
            if skip:
                continue
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            if _upsert(
                conn, parsed, sets, catalog, decks_by_set, deck_lists, usage, modes.get(digest)
            ) and dropped == 0:
                added += 1
        conn.commit()
    apply_rank_changes(conn)
    from pokelytics.mydecks import link_my_decks

    link_my_decks(conn)
    return added


def import_rank_log(conn: sqlite3.Connection, path: Path) -> int:
    known = {row["recorded_at"] for row in conn.execute("SELECT recorded_at FROM rank_entries")}
    added = 0
    for item in read_rank_csv(path):
        if item["recorded_at"] in known:
            continue
        conn.execute(
            "INSERT INTO rank_entries (recorded_at, league, tier, points) VALUES (?, ?, ?, ?)",
            (item["recorded_at"], item["league"], item["tier"], item["points"]),
        )
        known.add(item["recorded_at"])
        added += 1
    if added:
        conn.commit()
    return added


def _in_rank_window(row: sqlite3.Row) -> bool:
    override = row["mode_override"] or ""
    if override == "casual":
        return False
    if (override or row["mode"]) == "prerelease":
        return False
    if (row["screen_mode"] or "") in {"prerelease", "casual"} and override != "ranked":
        return False
    if row["manual"] and (override or row["mode"]) != "ranked":
        return False
    return True


def apply_rank_changes(conn: sqlite3.Connection, now: datetime | None = None) -> None:
    """Attach each rank change to the match that ended just before it.

    A match with no change becomes casual once its window has closed.
    A hand-set mode stays as the user left it. A manual ranked match owns
    the change after it, so the previous logged match does not absorb both
    results. A manual match in the same minute as a logged one stays out.
    Build & Battle stays out.
    """
    moment = now.astimezone() if now is not None else datetime.now().astimezone()
    readings = clean_rank_readings(
        [
            dict(row)
            for row in conn.execute(
                "SELECT id, recorded_at, league, tier, points FROM rank_entries ORDER BY recorded_at, id"
            )
        ]
    )
    conn.execute("UPDATE matches SET rank_delta = NULL, rank_shared = NULL")
    if not readings:
        conn.commit()
        return
    coverage = _local_time(readings[0]["recorded_at"])
    changes = [
        {"at": _local_time(item["recorded_at"]), "delta": item["delta"]}
        for item in readings[1:]
    ]
    rows = conn.execute(
        """
        SELECT id, played_at, mode, mode_override, manual, screen_mode
        FROM matches
        ORDER BY played_at, id
        """
    ).fetchall()
    groups: list[dict] = []
    logged_minutes: set[datetime] = set()
    manuals: list[tuple[datetime, sqlite3.Row]] = []
    for row in rows:
        if not _in_rank_window(row):
            continue
        played = _local_time(row["played_at"])
        if played < coverage:
            continue
        minute = played.replace(second=0, microsecond=0)
        if row["manual"]:
            manuals.append((minute, row))
            continue
        logged_minutes.add(minute)
        if groups and groups[-1]["minute"] == minute:
            groups[-1]["rows"].append(row)
        else:
            groups.append({"minute": minute, "rows": [row]})
    for minute, row in manuals:
        if minute in logged_minutes:
            continue
        same = next((group for group in groups if group["minute"] == minute), None)
        if same is None:
            groups.append({"minute": minute, "rows": [row]})
        else:
            same["rows"].append(row)
    groups.sort(key=lambda group: group["minute"])
    for index, group in enumerate(groups):
        start = group["minute"]
        end = groups[index + 1]["minute"] if index + 1 < len(groups) else None
        owned = [
            change
            for change in changes
            if change["at"] > start and (end is None or change["at"] <= end)
        ]
        if owned:
            numbered = [change["delta"] for change in owned if change["delta"] is not None]
            delta = None if len(numbered) != len(owned) else sum(numbered)
            shared = len(group["rows"]) if delta is not None else None
            for row in group["rows"]:
                if delta is not None:
                    conn.execute(
                        "UPDATE matches SET rank_delta = ?, rank_shared = ? WHERE id = ?",
                        (delta, shared, row["id"]),
                    )
                if row["manual"] or row["mode_override"] is not None:
                    continue
                conn.execute("UPDATE matches SET mode = 'ranked' WHERE id = ?", (row["id"],))
            continue
        if end is None and moment - start < timedelta(minutes=10):
            continue
        for row in group["rows"]:
            if row["manual"] or row["mode_override"] is not None:
                continue
            if (row["screen_mode"] or "") == "ranked":
                continue
            conn.execute("UPDATE matches SET mode = 'casual' WHERE id = ?", (row["id"],))
    conn.commit()


_RANK_AFTER_MATCH = timedelta(minutes=10)


def _rank_moved_after(conn: sqlite3.Connection, played_at: str) -> bool:
    start = _local_time(played_at).replace(second=0, microsecond=0)
    readings = clean_rank_readings(
        [
            dict(row)
            for row in conn.execute(
                "SELECT id, recorded_at, league, tier, points FROM rank_entries ORDER BY recorded_at, id"
            )
        ]
    )
    return any(
        start <= _local_time(item["recorded_at"]) <= start + _RANK_AFTER_MATCH
        for item in readings[1:]
    )


def _local_time(value: str) -> datetime:
    parsed = datetime.fromisoformat(value)
    if parsed.tzinfo is None:
        return parsed.astimezone()
    return parsed.astimezone()


def _same_log_already_kept(conn: sqlite3.Connection, parsed: ParsedMatch) -> tuple[bool, int]:
    """A second export of the same battle stays out, even if one copy is garbled.

    The finished win or loss file wins over the unknown copy. Otherwise the
    earlier file name stays.
    """
    text = parsed.battle_text.strip()
    identity = battle_identity(text)
    if not text or not identity:
        return False, 0
    others = conn.execute(
        """
        SELECT id, source_file, battle_log FROM matches
        WHERE log_identity = ? AND manual = 0 AND source_file != ?
        """,
        (identity, parsed.source_file),
    ).fetchall()
    incoming = _export_rank(parsed.source_file, text)
    if any(_export_rank(row["source_file"], row["battle_log"] or "") <= incoming for row in others):
        own = conn.execute(
            "SELECT id FROM matches WHERE source_file = ?",
            (parsed.source_file,),
        ).fetchone()
        if own is not None:
            _delete_match_row(conn, own["id"])
        return True, 0
    for row in others:
        _delete_match_row(conn, row["id"])
    return False, len(others)


def _export_rank(source_file: str, text: str) -> tuple[int, int, str]:
    unfinished = source_file.endswith("_unknown.txt")
    return (int(unfinished), text.count("\ufffd"), source_file)


def _delete_match_row(conn: sqlite3.Connection, match_id: int) -> None:
    row = conn.execute("SELECT run_id FROM matches WHERE id = ?", (match_id,)).fetchone()
    conn.execute("DELETE FROM cards_seen WHERE match_id = ?", (match_id,))
    conn.execute("DELETE FROM matches WHERE id = ?", (match_id,))
    if row is not None:
        _drop_empty_auto_run(conn, row["run_id"])


def _registered_decks(conn: sqlite3.Connection) -> dict[str, list[str]]:
    found: dict[str, list[str]] = {}
    rows = conn.execute(
        "SELECT set_code, name FROM prerelease_decks ORDER BY set_code, slot"
    ).fetchall()
    for row in rows:
        found.setdefault(row["set_code"], []).append(row["name"])
    return found


def _upsert(
    conn: sqlite3.Connection,
    parsed: ParsedMatch,
    sets: list[CardSet],
    catalog: Catalog,
    decks_by_set: dict[str, list[str]],
    deck_lists: dict | None = None,
    usage: dict[str, dict[str, dict[str, float]]] | None = None,
    screen_mode: str | None = None,
) -> bool:
    played = datetime.fromisoformat(parsed.played_at).replace(tzinfo=timezone.utc)
    chosen = set_for_match(sets, played)
    set_code = chosen.code if chosen else None
    limitless = chosen.limitless_code if chosen else None
    decks = archetypes_for(conn, limitless)
    player_names = [name for owner, name in parsed.pokemon_plays if owner == "player"]
    opp_names = [name for owner, name in parsed.pokemon_plays if owner == "opponent"]
    player_cards = [card.name for card in parsed.cards if card.owner == "player"]
    opp_cards = [card.name for card in parsed.cards if card.owner == "opponent"]
    if not player_names:
        player_names = player_cards
    if not opp_names:
        opp_names = opp_cards
    table = (usage or {}).get(limitless or "", {})
    player_deck = classify_with_usage(player_names, player_cards, decks, table)
    opponent_deck = classify_with_usage(opp_names, opp_cards, decks, table)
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
        battle_identity(parsed.battle_text),
        parsed.source_file,
    )
    if existing:
        conn.execute(
            """
            UPDATE matches SET
                played_at=?, opponent=?, result=?, reason=?, won_coin=?, went_first=?,
                player_mulligans=?, opponent_mulligans=?, turns=?, player_prizes=?,
                opponent_prizes=?, set_code=?, detected_set=?, player_deck=?, opponent_deck=?,
                battle_log=?, client_errors=?, client_log=?, log_identity=?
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
                battle_log, client_errors, client_log, log_identity, source_file
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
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
    found = detect(
        parsed.cards,
        parsed.player_prizes,
        parsed.opponent_prizes,
        catalog,
        decks_by_set,
        sets,
        deck_lists,
    )
    if screen_mode in {"prerelease", "casual", "ranked"}:
        _apply_screen_mode(conn, match_id, screen_mode, found)
        override = ""
        if existing is not None:
            override = (existing["mode_override"] or "").strip()
        if not override:
            placed = conn.execute("SELECT run_id FROM matches WHERE id = ?", (match_id,)).fetchone()
            if placed and placed["run_id"]:
                _settle_run_deck(conn, int(placed["run_id"]))
            return created
    if found and prerelease_available(conn, found["set_code"]):
        _apply_build_battle(conn, match_id, found)
    elif parsed.reason == "concede" and parsed.turns == 0:
        _attach_cardless_log(conn, match_id, parsed.played_at)
    elif not parsed.cards:
        _attach_cardless_log(conn, match_id, parsed.played_at)
    else:
        conn.execute(
            """
            UPDATE matches
            SET mode = 'ranked', prerelease_set = NULL, prerelease_deck = NULL, run_id = NULL
            WHERE id = ? AND manual = 0 AND mode = 'prerelease'
              AND (mode_override IS NULL OR mode_override = 'ranked')
            """,
            (match_id,),
        )
    placed = conn.execute("SELECT run_id FROM matches WHERE id = ?", (match_id,)).fetchone()
    if placed and placed["run_id"]:
        _settle_run_deck(conn, int(placed["run_id"]))
    return created


def _apply_screen_mode(
    conn: sqlite3.Connection,
    match_id: int,
    screen_mode: str,
    found: dict | None,
) -> None:
    """The screen after the match outranks the card guess and the open run.

    A hand-set mode stays as the user left it. The screen is still recorded.
    The Ranked screen can misread a score, so against recognized Build & Battle
    cards it only counts when the rank log also moved right after the match.
    A Build & Battle promo in a Ranked deck then stays out of the run.
    """
    conn.execute("UPDATE matches SET screen_mode = ? WHERE id = ?", (screen_mode, match_id))
    row = conn.execute("SELECT * FROM matches WHERE id = ?", (match_id,)).fetchone()
    if (row["mode_override"] or "").strip():
        return
    if (
        screen_mode == "ranked"
        and found
        and prerelease_available(conn, found["set_code"])
        and not _rank_moved_after(conn, row["played_at"])
    ):
        screen_mode = "prerelease"
    if screen_mode == "prerelease":
        conn.execute("UPDATE matches SET mode = 'prerelease' WHERE id = ?", (match_id,))
        if found and prerelease_available(conn, found["set_code"]):
            _write_detected_set(conn, match_id, found["set_code"], row["prerelease_set"])
            if found["player_deck"] and not (row["prerelease_deck"] or "").strip():
                conn.execute(
                    "UPDATE matches SET prerelease_deck = ? WHERE id = ?",
                    (found["player_deck"], match_id),
                )
            if found["opponent_deck"]:
                conn.execute(
                    "UPDATE matches SET opponent_deck = ? WHERE id = ?",
                    (found["opponent_deck"], match_id),
                )
            _place_prerelease(conn, match_id)
            return
        if _join_unfinished_run(conn, match_id):
            return
        _place_prerelease(conn, match_id)
        return
    conn.execute(
        """
        UPDATE matches
        SET mode = ?, prerelease_set = NULL, prerelease_deck = NULL, run_id = NULL
        WHERE id = ?
        """,
        (screen_mode, match_id),
    )
    _drop_empty_auto_run(conn, row["run_id"])


def _write_detected_set(
    conn: sqlite3.Connection,
    match_id: int,
    set_code: str,
    current: str | None,
) -> None:
    """Replace an automatic set when the game was played before that block existed."""
    if (current or "").strip() and not _stale_auto_set(conn, match_id, set_code):
        return
    conn.execute(
        "UPDATE matches SET prerelease_set = ? WHERE id = ?",
        (set_code, match_id),
    )


def _stale_auto_set(conn: sqlite3.Connection, match_id: int, set_code: str) -> bool:
    match = conn.execute(
        "SELECT played_at, run_id FROM matches WHERE id = ?",
        (match_id,),
    ).fetchone()
    if match is None or not match["run_id"]:
        return False
    run = conn.execute(
        """
        SELECT prerelease_runs.set_code, prerelease_runs.deck_chosen_by,
               MIN(matches.played_at) AS first_at
        FROM prerelease_runs
        LEFT JOIN matches
            ON matches.run_id = prerelease_runs.id AND matches.id != ?
        WHERE prerelease_runs.id = ?
        GROUP BY prerelease_runs.id
        """,
        (match_id, match["run_id"]),
    ).fetchone()
    if run is None or run["deck_chosen_by"] == "user" or run["set_code"] == set_code:
        return False
    if run["first_at"] is None:
        return True
    return match["played_at"] < run["first_at"]


def _join_unfinished_run(conn: sqlite3.Connection, match_id: int) -> bool:
    """A cardless prerelease game continues the block already open when it was played.

    The log has no cards, so the date only knows the legal set. That set is
    often not the Build & Battle set of the block already in progress.
    A block that started later does not take a game from before it.
    """
    match = conn.execute("SELECT played_at FROM matches WHERE id = ?", (match_id,)).fetchone()
    if match is None:
        return False
    runs = conn.execute(
        """
        SELECT prerelease_runs.id, prerelease_runs.set_code, prerelease_runs.deck_name,
               MIN(matches.played_at) AS first_at,
               COUNT(matches.id) AS games
        FROM prerelease_runs
        JOIN matches ON matches.run_id = prerelease_runs.id AND matches.id != ?
        GROUP BY prerelease_runs.id
        ORDER BY MIN(matches.played_at) DESC, prerelease_runs.id DESC
        """,
        (match_id,),
    ).fetchall()
    run = next((item for item in runs if item["first_at"] <= match["played_at"]), None)
    if run is None or run["games"] >= 5:
        return False
    conn.execute(
        """
        UPDATE matches
        SET prerelease_set = ?,
            prerelease_deck = COALESCE(NULLIF(prerelease_deck, ''), NULLIF(?, '')),
            run_id = ?
        WHERE id = ? AND mode_override IS NULL
        """,
        (run["set_code"], run["deck_name"], run["id"], match_id),
    )
    return True


def _attach_cardless_log(conn: sqlite3.Connection, match_id: int, played_at: str) -> None:
    """A concede before the first turn still belongs to the Build & Battle run around it.

    The opening hand and a mulligan can already be in the log. That is not
    enough to recognize the set, but the match is still part of the open run.
    """
    played = datetime.fromisoformat(played_at)
    runs = conn.execute(
        """
        SELECT prerelease_runs.id, prerelease_runs.set_code, prerelease_runs.deck_name,
               MIN(matches.played_at) AS first_at,
               MAX(matches.played_at) AS last_at
        FROM prerelease_runs
        JOIN matches ON matches.run_id = prerelease_runs.id
        GROUP BY prerelease_runs.id, prerelease_runs.set_code, prerelease_runs.deck_name
        HAVING COUNT(matches.id) < 5
        ORDER BY MAX(matches.played_at) DESC
        """
    ).fetchall()
    chosen = None
    for run in runs:
        if run["first_at"] < played_at < run["last_at"]:
            chosen = run
            break
        gap = played - datetime.fromisoformat(run["last_at"])
        if timedelta(0) <= gap <= timedelta(minutes=30):
            chosen = run
            break
    if chosen is None:
        return
    conn.execute(
        """
        UPDATE matches
        SET mode = 'prerelease', prerelease_set = ?,
            prerelease_deck = COALESCE(NULLIF(prerelease_deck, ''), ?),
            run_id = ?
        WHERE id = ? AND mode_override IS NULL
        """,
        (chosen["set_code"], chosen["deck_name"], chosen["id"], match_id),
    )


def _apply_build_battle(conn: sqlite3.Connection, match_id: int, found: dict) -> None:
    row = conn.execute(
        "SELECT prerelease_set, prerelease_deck, mode_override FROM matches WHERE id = ?",
        (match_id,),
    ).fetchone()
    conn.execute("UPDATE matches SET mode = 'prerelease' WHERE id = ?", (match_id,))
    _write_detected_set(conn, match_id, found["set_code"], row["prerelease_set"])
    if found["player_deck"] and not (row["prerelease_deck"] or "").strip():
        conn.execute(
            "UPDATE matches SET prerelease_deck = ? WHERE id = ?",
            (found["player_deck"], match_id),
        )
    conn.execute(
        "UPDATE matches SET opponent_deck = ? WHERE id = ?",
        (found["opponent_deck"], match_id),
    )
    override = (row["mode_override"] or "").strip()
    if override in ("", "prerelease"):
        _place_prerelease(conn, match_id)


def effective_deck(row: sqlite3.Row, side: str) -> str | None:
    if side == "player" and effective_mode(row) == "prerelease" and "run_deck" in row.keys():
        named = (row["run_deck"] or "").strip()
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
                WHEN COALESCE(matches.mode_override, matches.mode) = 'prerelease'
                THEN COALESCE(NULLIF(matches.prerelease_set, ''), NULLIF(matches.detected_set, ''), matches.set_code)
                ELSE matches.set_code
            END = ?
            """
        )
        params.append(set_code)
    if mode and mode != "all":
        clauses.append("COALESCE(matches.mode_override, matches.mode) = ?")
        params.append(mode)
    where = (" WHERE " + " AND ".join(clauses)) if clauses else ""
    return where, params


_MATCH_FROM = """
SELECT matches.*, prerelease_runs.deck_name AS run_deck, saved_decks.name AS my_deck_name
FROM matches
LEFT JOIN prerelease_runs ON prerelease_runs.id = matches.run_id
LEFT JOIN my_decks AS saved_decks
    ON saved_decks.id = COALESCE(matches.my_deck_override, matches.my_deck_id)
"""


def list_matches(
    conn: sqlite3.Connection, set_code: str | None, mode: str | None, player_name: str = ""
) -> list[dict]:
    where, params = _filters(set_code, mode)
    rows = conn.execute(
        f"{_MATCH_FROM}{where} ORDER BY matches.played_at DESC, matches.id DESC",
        params,
    ).fetchall()
    return [_public_match(row, player_name=player_name) for row in rows]


def get_match(conn: sqlite3.Connection, match_id: int, player_name: str = "") -> dict | None:
    row = conn.execute(f"{_MATCH_FROM} WHERE matches.id = ?", (match_id,)).fetchone()
    if row is None:
        return None
    cards = conn.execute(
        "SELECT owner, set_code, number, name, kind FROM cards_seen WHERE match_id = ? ORDER BY rowid",
        (match_id,),
    ).fetchall()
    payload = _public_match(row, include_log=True, player_name=player_name)
    payload["cards"] = [dict(card) for card in cards]
    payload["sides"] = _sides(row, player_name)
    payload["opponent_list"] = _opponent_list(conn, row, cards)
    return payload


_MATCH_COLUMNS = {
    "player_deck": "player_deck_override",
    "opponent_deck": "opponent_deck_override",
    "mode": "mode_override",
    "prerelease_set": "prerelease_set",
    "my_deck": "my_deck_override",
}


_FLAG_COLUMNS = {
    "won_coin": "won_coin",
    "went_first": "went_first",
    "coin_call": "coin_call",
    "coin_caller": "coin_caller",
}


def update_match(conn: sqlite3.Connection, match_id: int, **changes: str | int | bool | None) -> dict | None:
    player_name = str(changes.pop("player_name", "") or "")
    current = conn.execute("SELECT id, manual FROM matches WHERE id = ?", (match_id,)).fetchone()
    if current is None:
        return None
    for key, value in changes.items():
        if key in _FLAG_COLUMNS:
            if not current["manual"]:
                continue
            _set_manual_flag(conn, match_id, key, value)
            continue
        if key == "reason":
            if not current["manual"]:
                continue
            stored_reason = _ending_reason(value if isinstance(value, str) else None)
            conn.execute("UPDATE matches SET reason = ? WHERE id = ?", (stored_reason, match_id))
            continue
        column = _MATCH_COLUMNS.get(key)
        if column is None:
            continue
        stored = value.strip() if isinstance(value, str) else value
        conn.execute(
            f"UPDATE matches SET {column} = ? WHERE id = ?",
            (stored or None, match_id),
        )
    previous = conn.execute("SELECT run_id FROM matches WHERE id = ?", (match_id,)).fetchone()
    previous_run = int(previous["run_id"]) if previous and previous["run_id"] else None
    if "run_id" in changes and changes["run_id"]:
        _assign_run(conn, match_id, int(changes["run_id"]))
    elif "run_id" in changes:
        conn.execute("UPDATE matches SET run_id = NULL WHERE id = ?", (match_id,))
        _drop_empty_auto_run(conn, previous_run)
    else:
        _place_prerelease(conn, match_id)
    conn.commit()
    return get_match(conn, match_id, player_name)


def create_manual_match(
    conn: sqlite3.Connection,
    *,
    played_at: str,
    result: str,
    opponent: str,
    mode: str,
    set_code: str | None,
    prerelease_set: str | None,
    run_id: int | None,
    won_coin: bool | None = None,
    went_first: bool | None = None,
    coin_call: str | None = None,
    coin_caller: str | None = None,
    player_deck: str | None = None,
    opponent_deck: str | None = None,
    reason: str | None = None,
) -> dict:
    cursor = conn.execute(
        """
        INSERT INTO matches (
            source_file, played_at, opponent, result, reason, won_coin, went_first, coin_call,
            coin_caller, player_mulligans, opponent_mulligans, turns, player_prizes, opponent_prizes,
            mode, set_code, prerelease_set, player_deck_override, opponent_deck_override,
            battle_log, manual
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 0, 0, 0, 0, 0, ?, ?, ?, ?, ?, '', 1)
        """,
        (
            f"manual-{uuid.uuid4()}",
            played_at,
            opponent.strip() or "unknown",
            result,
            _ending_reason(reason),
            None if won_coin is None else int(won_coin),
            None if went_first is None else int(went_first),
            _coin_call(coin_call),
            _coin_caller(coin_caller),
            mode,
            set_code,
            prerelease_set,
            _blank(player_deck),
            _blank(opponent_deck),
        ),
    )
    match_id = cursor.lastrowid
    if run_id:
        _assign_run(conn, match_id, run_id)
    else:
        _place_prerelease(conn, match_id)
    conn.commit()
    match = get_match(conn, match_id)
    assert match is not None
    return match


def delete_match(conn: sqlite3.Connection, match_id: int) -> bool | None:
    row = conn.execute("SELECT manual, run_id FROM matches WHERE id = ?", (match_id,)).fetchone()
    if row is None:
        return None
    if not row["manual"]:
        return False
    conn.execute("DELETE FROM cards_seen WHERE match_id = ?", (match_id,))
    conn.execute("DELETE FROM matches WHERE id = ?", (match_id,))
    _drop_empty_auto_run(conn, row["run_id"])
    conn.commit()
    return True


def prerelease_available(conn: sqlite3.Connection, set_code: str) -> bool:
    row = conn.execute(
        "SELECT available FROM prerelease_settings WHERE set_code = ?",
        (set_code,),
    ).fetchone()
    if row is None:
        return True
    return bool(row["available"])


def prerelease_info(conn: sqlite3.Connection, set_code: str) -> dict:
    return {
        "available": prerelease_available(conn, set_code),
        "decks": prerelease_decks(conn, set_code),
        "lists": prerelease_list_cards(conn, set_code),
    }


def save_prerelease(
    conn: sqlite3.Connection, set_code: str, names: list[str], available: bool
) -> dict:
    save_prerelease_decks(conn, set_code, names)
    conn.execute(
        """
        INSERT INTO prerelease_settings (set_code, available)
        VALUES (?, ?)
        ON CONFLICT(set_code) DO UPDATE SET available = excluded.available
        """,
        (set_code, int(available)),
    )
    conn.commit()
    return prerelease_info(conn, set_code)


def create_run(conn: sqlite3.Connection, set_code: str, deck_name: str) -> dict:
    if not prerelease_available(conn, set_code):
        raise ValueError("this set has no prerelease")
    _require_deck_name(conn, set_code, deck_name)
    run_id = _insert_run(conn, set_code, deck_name.strip(), "user")
    conn.commit()
    found = next(item for item in list_runs(conn, set_code) if item["id"] == run_id)
    return found


def update_run(
    conn: sqlite3.Connection,
    run_id: int,
    deck_name: str,
    custom: bool = False,
) -> dict | None:
    run = conn.execute("SELECT set_code FROM prerelease_runs WHERE id = ?", (run_id,)).fetchone()
    if run is None:
        return None
    title = deck_name.strip()
    if custom:
        if not title:
            raise ValueError("the main Pokémon needs a name")
    else:
        _require_deck_name(conn, run["set_code"], title)
    conn.execute(
        """
        UPDATE prerelease_runs
        SET deck_name = ?, custom = ?, deck_chosen_by = 'user'
        WHERE id = ?
        """,
        (title, int(custom), run_id),
    )
    conn.commit()
    return next(item for item in list_runs(conn, run["set_code"]) if item["id"] == run_id)


def list_runs(conn: sqlite3.Connection, set_code: str | None, player_name: str = "") -> list[dict]:
    params: list[str] = []
    where = ""
    if set_code:
        where = "WHERE set_code = ?"
        params.append(set_code)
    runs = conn.execute(
        f"SELECT * FROM prerelease_runs {where} ORDER BY started_at DESC, id DESC",
        params,
    ).fetchall()
    listed = []
    for run in runs:
        rows = conn.execute(
            f"{_MATCH_FROM} WHERE matches.run_id = ? ORDER BY matches.played_at, matches.id",
            (run["id"],),
        ).fetchall()
        wins = sum(1 for row in rows if row["result"] == "win")
        listed.append(
            {
                "id": run["id"],
                "set_code": run["set_code"],
                "deck_name": run["deck_name"],
                "custom": bool(run["custom"]),
                "deck_chosen_by": run["deck_chosen_by"],
                "started_at": run["started_at"],
                "games": len(rows),
                "wins": wins,
                "losses": len(rows) - wins,
                "matches": [_public_match(row, player_name=player_name) for row in rows],
            }
        )
    return listed


def _insert_run(
    conn: sqlite3.Connection,
    set_code: str,
    deck_name: str,
    chosen_by: str = "auto",
) -> int:
    cursor = conn.execute(
        """
        INSERT INTO prerelease_runs (set_code, deck_name, started_at, deck_chosen_by)
        VALUES (?, ?, ?, ?)
        """,
        (set_code, deck_name, datetime.now(timezone.utc).isoformat(), chosen_by),
    )
    return int(cursor.lastrowid)


def _open_run(conn: sqlite3.Connection, set_code: str) -> int | None:
    row = conn.execute(
        """
        SELECT prerelease_runs.id
        FROM prerelease_runs
        LEFT JOIN matches ON matches.run_id = prerelease_runs.id
        WHERE prerelease_runs.set_code = ?
        GROUP BY prerelease_runs.id
        HAVING COUNT(matches.id) < 5
        ORDER BY prerelease_runs.started_at DESC, prerelease_runs.id DESC
        LIMIT 1
        """,
        (set_code,),
    ).fetchone()
    return int(row["id"]) if row else None


def _require_deck_name(conn: sqlite3.Connection, set_code: str, deck_name: str) -> None:
    names = {item["name"] for item in prerelease_decks(conn, set_code) if item["name"]}
    if deck_name.strip() not in names:
        raise ValueError("deck is not one of the four prerelease decks")


def _assign_run(conn: sqlite3.Connection, match_id: int, run_id: int) -> None:
    run = conn.execute("SELECT set_code FROM prerelease_runs WHERE id = ?", (run_id,)).fetchone()
    if run is None:
        raise ValueError("run not found")
    if not prerelease_available(conn, run["set_code"]):
        raise ValueError("this set has no prerelease")
    previous = conn.execute("SELECT run_id FROM matches WHERE id = ?", (match_id,)).fetchone()
    conn.execute(
        "UPDATE matches SET run_id = ?, prerelease_set = ? WHERE id = ?",
        (run_id, run["set_code"], match_id),
    )
    if previous and previous["run_id"] and int(previous["run_id"]) != run_id:
        _drop_empty_auto_run(conn, int(previous["run_id"]))


def _drop_empty_auto_run(conn: sqlite3.Connection, run_id: int | None) -> None:
    """An automatic block with no matches left is not a block."""
    if not run_id:
        return
    conn.execute(
        """
        DELETE FROM prerelease_runs
        WHERE id = ?
          AND deck_chosen_by != 'user'
          AND NOT EXISTS (SELECT 1 FROM matches WHERE run_id = ?)
        """,
        (run_id, run_id),
    )


def _drop_empty_auto_runs(conn: sqlite3.Connection) -> None:
    conn.execute(
        """
        DELETE FROM prerelease_runs
        WHERE deck_chosen_by != 'user'
          AND NOT EXISTS (SELECT 1 FROM matches WHERE run_id = prerelease_runs.id)
        """
    )


def _place_prerelease(conn: sqlite3.Connection, match_id: int) -> None:
    row = conn.execute("SELECT * FROM matches WHERE id = ?", (match_id,)).fetchone()
    if effective_mode(row) != "prerelease":
        conn.execute("UPDATE matches SET run_id = NULL WHERE id = ?", (match_id,))
        return
    set_code = row["prerelease_set"] or row["detected_set"] or row["set_code"]
    if not set_code:
        return
    if not prerelease_available(conn, set_code):
        raise ValueError("this set has no prerelease")
    if not row["prerelease_set"]:
        conn.execute("UPDATE matches SET prerelease_set = ? WHERE id = ?", (set_code, match_id))
    if row["run_id"]:
        run = conn.execute(
            "SELECT set_code FROM prerelease_runs WHERE id = ?",
            (row["run_id"],),
        ).fetchone()
        if run and run["set_code"] == set_code:
            return
    deck = _known_deck(conn, set_code, row["prerelease_deck"])
    previous = row["run_id"]
    run_id = _open_run(conn, set_code)
    if run_id is None:
        run_id = _insert_run(conn, set_code, deck)
    elif deck:
        conn.execute(
            "UPDATE prerelease_runs SET deck_name = ? WHERE id = ? AND deck_name = ''",
            (deck, run_id),
        )
    conn.execute("UPDATE matches SET run_id = ? WHERE id = ?", (run_id, match_id))
    if previous and int(previous) != int(run_id):
        _drop_empty_auto_run(conn, int(previous))


def _settle_run_deck(conn: sqlite3.Connection, run_id: int) -> None:
    """Name an automatic run from the Limitless deck when the starter decks disagree.

    A run the user named stays as they left it. One starter deck, or no
    Limitless classification, also leaves the run alone.
    """
    run = conn.execute(
        "SELECT deck_chosen_by FROM prerelease_runs WHERE id = ?",
        (run_id,),
    ).fetchone()
    if run is None or run["deck_chosen_by"] == "user":
        return
    rows = conn.execute(
        "SELECT prerelease_deck, player_deck FROM matches WHERE run_id = ?",
        (run_id,),
    ).fetchall()
    starters = {(row["prerelease_deck"] or "").strip() for row in rows}
    starters.discard("")
    if len(starters) < 2:
        return
    counts: dict[str, int] = {}
    for row in rows:
        slug = (row["player_deck"] or "").strip()
        if slug and slug != "unknown":
            counts[slug] = counts.get(slug, 0) + 1
    if not counts:
        return
    slug = max(counts, key=lambda item: (counts[item], item))
    name = _archetype_name(conn, slug)
    if not name:
        return
    conn.execute(
        """
        UPDATE prerelease_runs
        SET deck_name = ?, custom = 1
        WHERE id = ? AND deck_chosen_by = 'auto'
        """,
        (name, run_id),
    )


def _archetype_name(conn: sqlite3.Connection, slug: str) -> str:
    row = conn.execute(
        """
        SELECT name FROM archetypes
        WHERE slug = ? AND name != ''
        ORDER BY fetched_at DESC
        LIMIT 1
        """,
        (slug,),
    ).fetchone()
    return row["name"] if row else ""


def _known_deck(conn: sqlite3.Connection, set_code: str, deck_name: str | None) -> str:
    name = (deck_name or "").strip()
    names = {item["name"] for item in prerelease_decks(conn, set_code) if item["name"]}
    return name if name in names else ""


def prerelease_decks(conn: sqlite3.Connection, set_code: str) -> list[dict]:
    rows = {
        row["slot"]: row["name"]
        for row in conn.execute(
            "SELECT slot, name FROM prerelease_decks WHERE set_code = ? ORDER BY slot",
            (set_code,),
        )
    }
    return [{"slot": slot, "name": rows.get(slot, "")} for slot in range(1, 5)]


def prerelease_list_cards(conn: sqlite3.Connection, set_code: str) -> list[dict]:
    rows = conn.execute(
        """
        SELECT deck_name, name, printed, count, section
        FROM prerelease_deck_cards
        WHERE set_code = ?
        ORDER BY position
        """,
        (set_code,),
    ).fetchall()
    grouped: dict[str, list[dict]] = {}
    for row in rows:
        grouped.setdefault(row["deck_name"], []).append(
            {
                "name": row["name"],
                "printed": row["printed"],
                "count": row["count"],
                "section": row["section"],
            }
        )
    order = [item["name"] for item in prerelease_decks(conn, set_code) if item["name"] in grouped]
    for name in grouped:
        if name not in order:
            order.append(name)
    return [{"name": name, "cards": grouped[name]} for name in order]


def _seed_prerelease_lists(conn: sqlite3.Connection) -> None:
    """Refresh the bundled lists. Fill deck names only while the four slots are blank."""
    decks = load_deck_lists()
    conn.execute("DELETE FROM prerelease_deck_cards")
    conn.executemany(
        """
        INSERT INTO prerelease_deck_cards (
            set_code, deck_name, position, name, printed, count, section, card_set, number
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        [
            (
                deck.set_code,
                deck.name,
                position,
                card.name,
                card.printed,
                card.count,
                card.section,
                card.set_code,
                card.number,
            )
            for deck in decks
            for position, card in enumerate(deck.cards)
        ],
    )
    conn.execute("UPDATE prerelease_decks SET name = 'Enamorus' WHERE name = 'Enamorous'")
    conn.execute("UPDATE prerelease_runs SET deck_name = 'Enamorus' WHERE deck_name = 'Enamorous'")
    by_set: dict[str, list[str]] = {}
    for deck in decks:
        by_set.setdefault(deck.set_code, []).append(deck.name)
    for set_code, names in by_set.items():
        current = prerelease_decks(conn, set_code)
        if any(item["name"].strip() for item in current):
            continue
        for slot, name in enumerate(names, start=1):
            conn.execute(
                """
                INSERT INTO prerelease_decks (set_code, slot, name)
                VALUES (?, ?, ?)
                ON CONFLICT(set_code, slot) DO UPDATE SET name = excluded.name
                """,
                (set_code, slot, name),
            )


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
    highlights = _deck_highlights(rows)
    if limit is not None and limit > 0:
        rows = rows[:limit]
    wins = sum(1 for row in rows if row["result"] == "win")
    losses = sum(1 for row in rows if row["result"] == "loss")
    first = [row for row in rows if row["went_first"] == 1]
    second = [row for row in rows if row["went_first"] == 0]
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
        **highlights,
        "avg_prizes_taken": _average(row["player_prizes"] for row in rows if not row["manual"]),
        "avg_prizes_given": _average(row["opponent_prizes"] for row in rows if not row["manual"]),
        "results": [row["result"] for row in rows],
        "recent": [
            {
                "id": row["id"],
                "result": row["result"],
                "opponent_deck": effective_deck(row, "opponent"),
            }
            for row in rows[:10]
        ],
    }


LADDER = (
    ("nest", "togepi"),
    ("nest", "chingling"),
    ("nest", "riolu"),
    ("quick", "pikachu"),
    ("quick", "diglett"),
    ("quick", "cutiefly"),
    ("quick", "snom"),
    ("poke", "gyarados"),
    ("poke", "gholdengo"),
    ("poke", "houndoom"),
    ("poke", "galvantula"),
    ("great", "gardevoir"),
    ("great", "greninja"),
    ("great", "corviknight"),
    ("great", "tyranitar"),
    ("ultra", "mewtwo"),
    ("ultra", "giratina"),
    ("ultra", "ogerpon"),
    ("ultra", "eternatus"),
    ("master", "master"),
)


def add_rank(conn: sqlite3.Connection, league: str, tier: str, points: int | None) -> dict:
    pair = (league, tier)
    if pair not in LADDER:
        raise ValueError("unknown rank")
    stored = None
    if league == "master":
        stored = 1500 if points is None else points
        if stored < 0:
            raise ValueError("rank points cannot be negative")
    conn.execute(
        "INSERT INTO rank_entries (recorded_at, league, tier, points) VALUES (?, ?, ?, ?)",
        (datetime.now(timezone.utc).isoformat(), league, tier, stored),
    )
    conn.commit()
    return rank_history(conn)[-1]


def rank_history(conn: sqlite3.Connection) -> list[dict]:
    rows = [
        dict(row)
        for row in conn.execute(
            "SELECT id, recorded_at, league, tier, points FROM rank_entries ORDER BY recorded_at, id"
        )
    ]
    kept: list[dict] = []
    for row in clean_rank_readings(rows):
        previous = kept[-1] if kept else None
        if (
            previous is not None
            and previous["league"] == row["league"]
            and previous["tier"] == row["tier"]
            and previous["points"] == row["points"]
        ):
            kept[-1] = row
            continue
        kept.append(row)
    return [
        {
            "id": row["id"],
            "recorded_at": row["recorded_at"],
            "league": row["league"],
            "tier": row["tier"],
            "points": row["points"],
        }
        for row in kept
    ]


def _activity(rows: list[sqlite3.Row]) -> list[dict]:
    days: dict[str, dict] = {}
    for row in rows:
        day = str(row["played_at"])[:10]
        bucket = days.get(day)
        if bucket is None:
            bucket = {"day": day, "games": 0, "wins": 0, "losses": 0}
            days[day] = bucket
        bucket["games"] += 1
        if row["result"] == "win":
            bucket["wins"] += 1
        else:
            bucket["losses"] += 1
    return [days[day] for day in sorted(days)]


def home_view(conn: sqlite3.Connection, set_code: str | None, mode: str | None) -> dict:
    current = summary(conn, set_code, mode)
    rows = _rows(conn, set_code, mode)
    matchups = [
        item
        for item in matchup_stats(conn, set_code, mode)
        if item["games"] >= 5 and item["player_deck"] != "unknown" and item["opponent_deck"] != "unknown"
    ]
    best = max(matchups, key=lambda item: (item["win_rate"], item["games"]), default=None)
    worst = min(matchups, key=lambda item: (item["win_rate"], -item["games"]), default=None)
    if best is not None and worst is not None and best["player_deck"] == worst["player_deck"] and best["opponent_deck"] == worst["opponent_deck"]:
        worst = None
    history = rank_history(conn)
    return {
        "games": current["games"],
        "wins": current["wins"],
        "losses": current["losses"],
        "win_rate": current["win_rate"],
        "modes": [
            {
                "mode": name,
                "games": part["games"],
                "wins": part["wins"],
                "losses": part["losses"],
                "win_rate": part["win_rate"],
            }
            for name in ("ranked", "prerelease", "casual")
            if (part := summary(conn, set_code, name))
        ],
        "activity": _activity(rows),
        "top_decks": current["top_decks"],
        "streak": current["streak"],
        "best_matchup": best,
        "worst_matchup": worst,
        "rank": history[-1] if history else None,
        "rank_history": history,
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
        f"{_MATCH_FROM}{where} ORDER BY matches.played_at DESC, matches.id DESC",
        params,
    ).fetchall()


def _deck_highlights(rows: list[sqlite3.Row]) -> dict:
    player_rank = _first_seen(rows, "player")
    opponent_rank = _first_seen(rows, "opponent")
    yours = [item for item in _group(rows, lambda row: effective_deck(row, "player") or "unknown") if item["deck"] != "unknown"]
    faced = [item for item in _group(rows, lambda row: effective_deck(row, "opponent") or "unknown") if item["deck"] != "unknown"]
    rated = [item for item in yours if item["games"] >= 2]
    best = max(rated, key=lambda item: (item["win_rate"], item["games"], item["wins"]), default=None)
    worst = min(
        (item for item in rated if best is None or item["deck"] != best["deck"]),
        key=lambda item: (item["win_rate"], -item["games"]),
        default=None,
    )
    return {
        "most_played": _leading(yours, player_rank),
        "best_deck": best,
        "worst_deck": worst,
        "most_faced": _leading(faced, opponent_rank),
    }


def _first_seen(rows: list[sqlite3.Row], side: str) -> dict[str, int]:
    rank: dict[str, int] = {}
    for index, row in enumerate(rows):
        rank.setdefault(effective_deck(row, side) or "unknown", index)
    return rank


def _leading(stats: list[dict], recent: dict[str, int]) -> dict | None:
    if not stats:
        return None
    return max(stats, key=lambda item: (item["games"], -recent.get(item["deck"], 0)))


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


def _average(values) -> float | None:
    numbers = [value for value in values if value is not None]
    if not numbers:
        return None
    return round(sum(numbers) / len(numbers), 1)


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


def _player_from_log(battle_log: str, opponent: str) -> str:
    for raw in (battle_log or "").replace("\u2019", "'").splitlines():
        line = raw.strip()
        if line.endswith("'s Turn") and not line.startswith(opponent):
            return line[: -len("'s Turn")]
    return ""


def _blank_side(name: str, deck: str | None = None) -> dict:
    return {
        "name": name,
        "deck": deck,
        "prizes": None,
        "knockouts": None,
        "damage": None,
        "biggest_hit": None,
        "attacks": None,
        "trainers": None,
        "energies": None,
        "mulligans": None,
        "turns": None,
        "pokemon": [],
    }


def _named(row: sqlite3.Row, player_name: str) -> tuple[str, str]:
    opponent = row["opponent"] or ""
    player = player_name or _player_from_log(row["battle_log"] or "", opponent)
    return player, opponent


def _brief(row: sqlite3.Row, player_name: str) -> dict:
    player, opponent = _named(row, player_name)
    brief = {
        "player": {"name": player, "prizes": None, "knockouts": None, "damage": None},
        "opponent": {"name": opponent, "prizes": None, "knockouts": None, "damage": None},
    }
    log = (row["battle_log"] or "").strip()
    if not log or row["manual"] or not player:
        return brief
    stats = side_stats(log, player, opponent)
    for side in ("player", "opponent"):
        brief[side]["prizes"] = stats[side]["prizes"]
        brief[side]["knockouts"] = stats[side]["knockouts"]
        brief[side]["damage"] = stats[side]["damage"]
    return brief


def _sides(row: sqlite3.Row, player_name: str) -> dict:
    player, opponent = _named(row, player_name)
    empty = {
        "player": _blank_side(player, effective_deck(row, "player")),
        "opponent": _blank_side(opponent, effective_deck(row, "opponent")),
        "first_knockout": None,
        "coin_call": row["coin_call"],
    }
    log = (row["battle_log"] or "").strip()
    if not log or row["manual"] or not player:
        return empty
    stats = side_stats(log, player, opponent)
    stats["player"]["deck"] = effective_deck(row, "player")
    stats["opponent"]["deck"] = effective_deck(row, "opponent")
    if stats["coin_call"] is None:
        stats["coin_call"] = row["coin_call"]
    return stats


def _coin_choice(row: sqlite3.Row, player_name: str) -> dict | None:
    if row["manual"]:
        call = row["coin_call"]
        if call not in {"heads", "tails"}:
            return None
        caller = row["coin_caller"]
        return {"side": caller if caller in {"player", "opponent"} else "player", "call": call}
    return opening_coin(row["battle_log"] or "", player_name)


def _public_match(row: sqlite3.Row, include_log: bool = False, player_name: str = "") -> dict:
    payload = {
        "id": row["id"],
        "played_at": row["played_at"],
        "opponent": row["opponent"],
        "result": row["result"],
        "reason": row["reason"],
        "won_coin": None if row["won_coin"] is None else bool(row["won_coin"]),
        "went_first": None if row["went_first"] is None else bool(row["went_first"]),
        "coin_call": row["coin_call"],
        "coin_choice": _coin_choice(row, player_name),
        "player_mulligans": row["player_mulligans"],
        "opponent_mulligans": row["opponent_mulligans"],
        "turns": row["turns"],
        "player_prizes": row["player_prizes"],
        "opponent_prizes": row["opponent_prizes"],
        "mode": effective_mode(row),
        "set_code": row["set_code"],
        "detected_set": row["detected_set"],
        "prerelease_set": row["prerelease_set"],
        "run_id": row["run_id"],
        "manual": bool(row["manual"]),
        "player_deck": effective_deck(row, "player"),
        "opponent_deck": effective_deck(row, "opponent"),
        "player_deck_override": row["player_deck_override"],
        "opponent_deck_override": row["opponent_deck_override"],
        "player_deck_guess": row["player_deck"],
        "opponent_deck_guess": row["opponent_deck"],
        "client_errors": row["client_errors"],
        "source_file": row["source_file"],
        "rank_delta": row["rank_delta"],
        "rank_shared": row["rank_shared"],
        "my_deck_id": row["my_deck_override"] or row["my_deck_id"],
        "my_deck_override": row["my_deck_override"],
        "my_deck_name": row["my_deck_name"],
        "prize_total": prize_total(
            effective_mode(row), max(row["player_prizes"] or 0, row["opponent_prizes"] or 0)
        ),
        "brief": _brief(row, player_name),
    }
    if include_log:
        payload["battle_log"] = row["battle_log"]
    return payload


def load_client_log(logs_dir: Path, source_file: str) -> str:
    path = logs_dir / "matches" / source_file.replace(".txt", "_client.log")
    if not path.is_file():
        return ""
    return path.read_text(encoding="utf-8", errors="replace")
