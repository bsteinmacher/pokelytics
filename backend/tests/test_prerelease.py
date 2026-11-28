from datetime import datetime, timezone

from pokelytics.db import (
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
    assert import_logs(conn, tmp_path, "DIDIZADA", []) == 0
    assert delete_match(conn, added["id"]) is True
    _seed_match(conn, "logged.txt")
    conn.commit()
    logged = conn.execute("SELECT id FROM matches WHERE source_file = 'logged.txt'").fetchone()
    assert delete_match(conn, logged["id"]) is False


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
