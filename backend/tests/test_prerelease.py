from datetime import datetime, timezone

from pokelytics.db import (
    connect,
    deck_stats,
    prerelease_decks,
    save_prerelease_decks,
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
    saved = save_prerelease_decks(conn, "me6", ["Blaziken", "Lucario", "Garchomp", "Meganium"])
    assert [item["name"] for item in saved] == ["Blaziken", "Lucario", "Garchomp", "Meganium"]
    assert len(prerelease_decks(conn, "me6")) == 4
    update_match(conn, 1, mode="prerelease", prerelease_set="me6", prerelease_deck="Lucario")
    stats = deck_stats(conn, "me6", "prerelease")
    assert stats[0]["deck"] == "Lucario"
    assert stats[0]["wins"] == 1
    assert stats[0]["losses"] == 0
    recent = summary(conn, "me6", "prerelease", limit=20)
    assert recent["games"] == 1
    assert recent["top_decks"][0]["deck"] == "Lucario"
    assert recent["went_first_wins"] == 1
    assert recent["went_first_losses"] == 0
