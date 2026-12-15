from datetime import datetime, timezone

import pytest

from pokelytics.db import (
    _insert_run,
    _settle_run_deck,
    connect,
    create_manual_match,
    create_run,
    deck_stats,
    delete_match,
    import_logs,
    list_runs,
    prerelease_info,
    save_prerelease,
    summary,
    sync_sets,
    update_match,
    update_run,
)
from pokelytics.parser import SeenCard, detected_set
from pokelytics.sets import CardSet


def test_detected_set_ignores_basic_energy_and_the_opponent():
    cards = [
        SeenCard("player", "mee", "10", "Basic Fire Energy", "energy"),
        SeenCard("player", "me6", "12", "Iron Thorns ex", "pokemon"),
        SeenCard("player", "me6", "40", "Dunsparce", "pokemon"),
        SeenCard("player", "sv8", "1", "Crispin", "other"),
        SeenCard("opponent", "me1", "1", "Mega Lucario ex", "pokemon"),
        SeenCard("opponent", "me1", "2", "Riolu", "pokemon"),
    ]
    assert detected_set(cards) == "me6"


def test_sync_sets_drops_sets_outside_the_filter(tmp_path):
    conn = connect(tmp_path / "pokelytics.sqlite")
    old = CardSet("sv10", "Destined Rivals", datetime(2025, 5, 15, tzinfo=timezone.utc), None)
    current = CardSet("me6", "Delta Reign", datetime(2026, 11, 5, tzinfo=timezone.utc), "DLR")
    sync_sets(conn, [old, current])
    conn.execute(
        """
        INSERT INTO matches (
            source_file, played_at, opponent, result, reason, won_coin, went_first,
            player_mulligans, opponent_mulligans, turns, player_prizes, opponent_prizes,
            set_code, player_deck, battle_log
        ) VALUES (
            'a.txt', '2026-11-27T18:18:00', 'Opp', 'win', 'concede', 1, 1,
            0, 0, 4, 6, 2, 'sv10', 'iron-thorns-ex', 'log'
        )
        """
    )
    conn.commit()
    sync_sets(conn, [current])
    codes = [row["code"] for row in conn.execute("SELECT code FROM sets ORDER BY code")]
    assert codes == ["me6"]
    assert conn.execute("SELECT set_code FROM matches").fetchone()["set_code"] == "me6"


def test_prerelease_deck_replaces_the_archetype_in_stats(tmp_path):
    conn = connect(tmp_path / "pokelytics.sqlite")
    conn.execute(
        """
        INSERT INTO sets (code, name, released_at) VALUES ('me6', 'Delta Reign', '2026-11-05T17:00:00+00:00')
        """
    )
    conn.execute(
        """
        INSERT INTO matches (
            source_file, played_at, opponent, result, reason, won_coin, went_first,
            player_mulligans, opponent_mulligans, turns, player_prizes, opponent_prizes,
            mode, set_code, player_deck, opponent_deck, battle_log
        ) VALUES (
            'a.txt', '2026-11-27T18:18:00', 'Opp', 'win', 'concede', 1, 1,
            0, 0, 4, 6, 2, 'ranked', 'me6', 'iron-thorns-ex', 'zoroark', 'log'
        )
        """
    )
    conn.commit()
    saved = save_prerelease(conn, "me6", ["Blaziken", "Lucario", "Garchomp", "Meganium"], True)
    assert [item["name"] for item in saved["decks"]] == ["Blaziken", "Lucario", "Garchomp", "Meganium"]
    assert saved["available"] is True
    run = create_run(conn, "me6", "Lucario")
    update_match(conn, 1, mode="prerelease", run_id=run["id"])
    stats = deck_stats(conn, "me6", "prerelease")
    assert stats[0]["deck"] == "Lucario"
    assert stats[0]["wins"] == 1
    assert stats[0]["losses"] == 0
    recent = summary(conn, "me6", "prerelease", limit=20)
    assert recent["games"] == 1
    assert recent["top_decks"][0]["deck"] == "Lucario"
    assert recent["went_first_wins"] == 1
    assert recent["went_first_losses"] == 0


def _seed_match(conn, name: str) -> None:
    conn.execute(
        """
        INSERT INTO matches (
            source_file, played_at, opponent, result, reason, won_coin, went_first,
            player_mulligans, opponent_mulligans, turns, player_prizes, opponent_prizes,
            set_code, battle_log
        ) VALUES (?, '2026-11-28T03:00:00', 'Opp', 'win', 'concede', 1, 1, 0, 0, 3, 6, 0, 'me6', 'log')
        """,
        (name,),
    )


def test_a_named_prerelease_deck_becomes_the_run_deck(tmp_path):
    conn = connect(tmp_path / "pokelytics.sqlite")
    conn.execute(
        "INSERT INTO sets (code, name, released_at) VALUES ('me2', 'Phantasmal Flames', '2025-11-13T17:00:00+00:00')"
    )
    save_prerelease(conn, "me2", ["Ceruledge", "Zacian", "Flygon", "Toxtricity"], True)
    _seed_match(conn, "named.txt")
    conn.execute("UPDATE matches SET prerelease_deck = 'Flygon' WHERE id = 1")
    conn.commit()
    update_match(conn, 1, mode="prerelease", prerelease_set="me2")
    runs = list_runs(conn, "me2")
    assert runs[0]["deck_name"] == "Flygon"
    assert runs[0]["games"] == 1


def test_the_sixth_prerelease_match_opens_a_new_run(tmp_path):
    conn = connect(tmp_path / "pokelytics.sqlite")
    conn.execute(
        "INSERT INTO sets (code, name, released_at) VALUES ('me6', 'Delta Reign', '2026-11-05T17:00:00+00:00')"
    )
    save_prerelease(conn, "me6", ["Blaziken", "Lucario", "Garchomp", "Meganium"], True)
    for index in range(6):
        _seed_match(conn, f"{index}.txt")
    conn.commit()
    for match_id in range(1, 7):
        update_match(conn, match_id, mode="prerelease", prerelease_set="me6")
    runs = list_runs(conn, "me6")
    assert len(runs) == 2
    sizes = sorted(run["games"] for run in runs)
    assert sizes == [1, 5]


def test_moving_the_last_match_removes_the_empty_automatic_block(tmp_path):
    conn = connect(tmp_path / "pokelytics.sqlite")
    conn.execute(
        "INSERT INTO sets (code, name, released_at) VALUES ('me5', 'Pitch Black', '2026-07-16T17:00:00+00:00')"
    )
    save_prerelease(conn, "me5", ["Miraidon", "Slowbro", "Dhelmise", "Bastiodon"], True)
    kept = create_run(conn, "me5", "Slowbro")
    phantom = _insert_run(conn, "me5", "")
    conn.execute(
        """
        INSERT INTO matches (
            source_file, played_at, opponent, result, reason, won_coin, went_first,
            player_mulligans, opponent_mulligans, turns, player_prizes, opponent_prizes,
            mode, set_code, prerelease_set, run_id, battle_log
        ) VALUES (
            'coin.txt', '2026-12-15T17:53:00', 'zitronentee', 'win', 'concede', 0, 0,
            0, 0, 0, 0, 0, 'prerelease', 'me6', 'me6', ?, 'log'
        )
        """,
        (phantom,),
    )
    conn.commit()
    update_match(conn, 1, mode="prerelease", prerelease_set="me5", run_id=kept["id"])
    assert [run["id"] for run in list_runs(conn, "me5")] == [kept["id"]]
    assert list_runs(conn, "me5")[0]["games"] == 1


def test_an_empty_automatic_block_is_removed_when_the_database_opens(tmp_path):
    path = tmp_path / "pokelytics.sqlite"
    conn = connect(path)
    conn.execute(
        "INSERT INTO sets (code, name, released_at) VALUES ('me5', 'Pitch Black', '2026-07-16T17:00:00+00:00')"
    )
    save_prerelease(conn, "me5", ["Miraidon", "Slowbro", "Dhelmise", "Bastiodon"], True)
    kept = create_run(conn, "me5", "Slowbro")
    conn.execute(
        """
        INSERT INTO prerelease_runs (set_code, deck_name, started_at, deck_chosen_by)
        VALUES ('me6', '', '2026-12-15T20:53:36+00:00', 'auto')
        """
    )
    conn.commit()
    conn.close()
    again = connect(path)
    assert [run["id"] for run in list_runs(again, None)] == [kept["id"]]


def test_manual_match_joins_a_run_and_only_manual_matches_can_be_deleted(tmp_path):
    conn = connect(tmp_path / "pokelytics.sqlite")
    conn.execute(
        "INSERT INTO sets (code, name, released_at) VALUES ('me6', 'Delta Reign', '2026-11-05T17:00:00+00:00')"
    )
    save_prerelease(conn, "me6", ["Blaziken", "Lucario", "Garchomp", "Meganium"], True)
    run = create_run(conn, "me6", "Blaziken")
    added = create_manual_match(
        conn,
        played_at="2026-11-28T03:40:00",
        result="loss",
        opponent="Someone",
        mode="prerelease",
        set_code="me6",
        prerelease_set="me6",
        run_id=run["id"],
    )
    assert added["manual"] is True
    assert added["run_id"] == run["id"]
    assert added["result"] == "loss"
    assert added["won_coin"] is None
    assert added["went_first"] is None
    assert added["coin_call"] is None
    edited = update_match(
        conn,
        added["id"],
        coin_call="heads",
        won_coin=True,
        went_first=False,
    )
    assert edited is not None
    assert edited["coin_call"] == "heads"
    assert edited["won_coin"] is True
    assert edited["went_first"] is False
    cleared = update_match(conn, added["id"], coin_call="", won_coin=None, went_first=None)
    assert cleared is not None
    assert cleared["coin_call"] is None
    assert cleared["won_coin"] is None
    assert cleared["went_first"] is None
    assert import_logs(conn, tmp_path, "DIDIZADA", []) == 0
    assert delete_match(conn, added["id"]) is True
    _seed_match(conn, "logged.txt")
    conn.commit()
    logged = conn.execute("SELECT id FROM matches WHERE source_file = 'logged.txt'").fetchone()
    assert delete_match(conn, logged["id"]) is False


def test_a_manual_match_records_who_called_and_both_decks(tmp_path):
    conn = connect(tmp_path / "pokelytics.sqlite")
    conn.execute(
        "INSERT INTO sets (code, name, released_at) VALUES ('me2', 'Phantasmal Flames', '2025-11-13T17:00:00+00:00')"
    )
    conn.commit()
    added = create_manual_match(
        conn,
        played_at="2026-11-30T01:00:00",
        result="loss",
        opponent="YaBoi75",
        mode="ranked",
        set_code="me2",
        prerelease_set=None,
        run_id=None,
        coin_call="tails",
        coin_caller="opponent",
        won_coin=True,
        player_deck="iron-thorns",
        opponent_deck="dragapult",
    )
    assert added["coin_choice"] == {"side": "opponent", "call": "tails"}
    assert added["player_deck"] == "iron-thorns"
    assert added["opponent_deck"] == "dragapult"
    assert added["player_deck_override"] == "iron-thorns"
    assert added["opponent_deck_override"] == "dragapult"
    legacy = create_manual_match(
        conn,
        played_at="2026-11-30T01:05:00",
        result="win",
        opponent="",
        mode="casual",
        set_code="me2",
        prerelease_set=None,
        run_id=None,
        coin_call="heads",
    )
    assert legacy["coin_choice"] == {"side": "player", "call": "heads"}
    assert legacy["player_deck"] is None
    edited = update_match(conn, added["id"], coin_caller="player", coin_call="heads")
    assert edited is not None
    assert edited["coin_choice"] == {"side": "player", "call": "heads"}
    with pytest.raises(ValueError):
        update_match(conn, added["id"], coin_caller="nobody")


def test_an_old_database_keeps_logged_coin_results_and_clears_manual_placeholders(tmp_path):
    import sqlite3

    path = tmp_path / "old.sqlite"
    raw = sqlite3.connect(path)
    raw.execute(
        """
        CREATE TABLE matches (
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
            run_id INTEGER,
            player_deck TEXT,
            opponent_deck TEXT,
            player_deck_override TEXT,
            opponent_deck_override TEXT,
            mode_override TEXT,
            battle_log TEXT NOT NULL,
            client_errors INTEGER NOT NULL DEFAULT 0,
            client_log TEXT NOT NULL DEFAULT '',
            manual INTEGER NOT NULL DEFAULT 0
        )
        """
    )
    raw.execute(
        """
        INSERT INTO matches (
            source_file, played_at, opponent, result, reason, won_coin, went_first,
            player_mulligans, opponent_mulligans, turns, player_prizes, opponent_prizes,
            battle_log, manual
        ) VALUES ('logged.txt', '2026-11-28T01:00:00', 'A', 'win', 'concede', 1, 0, 0, 0, 1, 6, 0, 'log', 0)
        """
    )
    raw.execute(
        """
        INSERT INTO matches (
            source_file, played_at, opponent, result, reason, won_coin, went_first,
            player_mulligans, opponent_mulligans, turns, player_prizes, opponent_prizes,
            battle_log, manual
        ) VALUES ('manual-old', '2026-11-28T02:00:00', 'B', 'loss', 'unknown', 0, 0, 0, 0, 0, 0, 0, '', 1)
        """
    )
    raw.execute(
        """
        CREATE TABLE cards_seen (
            match_id INTEGER NOT NULL REFERENCES matches(id) ON DELETE CASCADE,
            owner TEXT NOT NULL,
            set_code TEXT NOT NULL,
            number TEXT NOT NULL,
            name TEXT NOT NULL,
            kind TEXT NOT NULL
        )
        """
    )
    raw.execute(
        "INSERT INTO cards_seen (match_id, owner, set_code, number, name, kind) VALUES (1, 'player', 'me2', '1', 'Flygon', 'pokemon')"
    )
    raw.commit()
    raw.close()
    conn = connect(path)
    logged = conn.execute("SELECT won_coin, went_first FROM matches WHERE source_file = 'logged.txt'").fetchone()
    manual = conn.execute("SELECT won_coin, went_first, coin_call FROM matches WHERE manual = 1").fetchone()
    assert logged["won_coin"] == 1
    assert logged["went_first"] == 0
    assert manual["won_coin"] is None
    assert manual["went_first"] is None
    assert manual["coin_call"] is None
    assert "matches_previous" not in conn.execute("SELECT sql FROM sqlite_master WHERE name = 'cards_seen'").fetchone()["sql"]
    assert conn.execute("SELECT name FROM cards_seen").fetchone()["name"] == "Flygon"


def test_an_ambiguous_run_takes_the_limitless_deck(tmp_path):
    conn = _pitch_black(tmp_path)
    _darkrai(conn)
    run_id = _insert_run(conn, "me5", "Bastiodon")
    _run_match(conn, "a.txt", run_id, "Bastiodon", "mega-darkrai-ex", "2026-12-06T01:00:00")
    _run_match(conn, "b.txt", run_id, "Dhelmise", "mega-darkrai-ex", "2026-12-06T01:10:00")
    conn.commit()
    _settle_run_deck(conn, run_id)
    run = list_runs(conn, "me5")[0]
    assert run["deck_name"] == "Mega Darkrai ex"
    assert run["custom"] is True
    assert run["deck_chosen_by"] == "auto"


def test_a_run_that_agrees_on_the_starter_deck_keeps_it(tmp_path):
    conn = _pitch_black(tmp_path)
    _darkrai(conn)
    run_id = _insert_run(conn, "me5", "Bastiodon")
    _run_match(conn, "a.txt", run_id, "Bastiodon", "mega-darkrai-ex", "2026-12-06T01:00:00")
    _run_match(conn, "b.txt", run_id, "Bastiodon", "mega-darkrai-ex", "2026-12-06T01:10:00")
    conn.commit()
    _settle_run_deck(conn, run_id)
    run = list_runs(conn, "me5")[0]
    assert run["deck_name"] == "Bastiodon"
    assert run["custom"] is False


def test_a_chosen_run_keeps_its_name_when_the_starter_decks_disagree(tmp_path):
    conn = _pitch_black(tmp_path)
    _darkrai(conn)
    run_id = _insert_run(conn, "me5", "Bastiodon")
    _run_match(conn, "a.txt", run_id, "Bastiodon", "mega-darkrai-ex", "2026-12-06T01:00:00")
    _run_match(conn, "b.txt", run_id, "Dhelmise", "mega-darkrai-ex", "2026-12-06T01:10:00")
    conn.commit()
    update_run(conn, run_id, "Darkrai teste", custom=True)
    _settle_run_deck(conn, run_id)
    run = list_runs(conn, "me5")[0]
    assert run["deck_name"] == "Darkrai teste"
    assert run["custom"] is True
    assert run["deck_chosen_by"] == "user"


def test_update_run_rejects_a_name_outside_the_starter_decks(tmp_path):
    conn = _pitch_black(tmp_path)
    run = create_run(conn, "me5", "Miraidon")
    with pytest.raises(ValueError):
        update_run(conn, run["id"], "Mega Darkrai ex")


def _pitch_black(tmp_path):
    conn = connect(tmp_path / "pokelytics.sqlite")
    conn.execute(
        "INSERT INTO sets (code, name, released_at) VALUES ('me5', 'Pitch Black', '2026-07-16T17:00:00+00:00')"
    )
    save_prerelease(conn, "me5", ["Miraidon", "Dhelmise", "Bastiodon", "Ceruledge"], True)
    return conn


def _darkrai(conn):
    conn.execute(
        """
        INSERT INTO archetypes (limitless_code, slug, name, share, win_rate, count, fetched_at)
        VALUES ('PBL', 'mega-darkrai-ex', 'Mega Darkrai ex', 1, 0.5, 10, '2026-12-01T00:00:00+00:00')
        """
    )
    conn.commit()


def _run_match(conn, source, run_id, starter, slug, played_at):
    conn.execute(
        """
        INSERT INTO matches (
            source_file, played_at, opponent, result, reason, won_coin, went_first,
            player_mulligans, opponent_mulligans, turns, player_prizes, opponent_prizes,
            mode, prerelease_set, prerelease_deck, run_id, player_deck, battle_log
        ) VALUES (?, ?, 'Opp', 'win', 'concede', 1, 1, 0, 0, 3, 2, 1, 'prerelease', 'me5', ?, ?, ?, 'log')
        """,
        (source, played_at, starter, run_id, slug),
    )


def test_a_set_without_prerelease_rejects_a_new_run(tmp_path):
    conn = connect(tmp_path / "pokelytics.sqlite")
    conn.execute(
        "INSERT INTO sets (code, name, released_at) VALUES ('me5', 'Pitch Black', '2026-07-16T17:00:00+00:00')"
    )
    save_prerelease(conn, "me5", ["", "", "", ""], False)
    info = prerelease_info(conn, "me5")
    assert info["available"] is False
    try:
        create_run(conn, "me5", "Anything")
    except ValueError as exc:
        assert "no prerelease" in str(exc)
    else:
        raise AssertionError("expected the set to reject a run")
