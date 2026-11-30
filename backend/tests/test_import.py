from pokelytics.db import connect, import_logs

LOG = """Setup
DIDIZADA chose heads for the opening coin flip.
DIDIZADA won the coin toss.
DIDIZADA decided to go first.
AlvaroARdz decided to go second.
DIDIZADA drew 7 cards for the opening hand.
AlvaroARdz drew 7 cards for the opening hand.
DIDIZADA's Turn
AlvaroARdz's Turn
AlvaroARdz wins.
"""

OTHER = LOG.replace("AlvaroARdz wins.", "DIDIZADA wins.")


def test_a_second_export_of_the_same_log_is_not_stored(tmp_path):
    folder = tmp_path / "matches"
    folder.mkdir()
    first = folder / "2026-11-29_2049_vs-AlvaroARdz_loss.txt"
    second = folder / "2026-11-29_2050_vs-AlvaroARdz_loss.txt"
    first.write_text(LOG, encoding="utf-8")
    second.write_text(LOG, encoding="utf-8")
    conn = connect(tmp_path / "pokelytics.sqlite")

    assert import_logs(conn, tmp_path, "DIDIZADA", []) == 1
    assert import_logs(conn, tmp_path, "DIDIZADA", []) == 0
    rows = conn.execute("SELECT source_file FROM matches ORDER BY id").fetchall()
    assert [row["source_file"] for row in rows] == [first.name]

    second.write_text(OTHER, encoding="utf-8")
    assert import_logs(conn, tmp_path, "DIDIZADA", []) == 1
    rows = conn.execute("SELECT source_file FROM matches ORDER BY played_at").fetchall()
    assert [row["source_file"] for row in rows] == [first.name, second.name]


def test_an_existing_duplicate_is_dropped_on_the_next_import(tmp_path):
    folder = tmp_path / "matches"
    folder.mkdir()
    first = folder / "2026-11-29_2049_vs-AlvaroARdz_loss.txt"
    second = folder / "2026-11-29_2050_vs-AlvaroARdz_loss.txt"
    first.write_text(LOG, encoding="utf-8")
    conn = connect(tmp_path / "pokelytics.sqlite")
    import_logs(conn, tmp_path, "DIDIZADA", [])
    second.write_text(LOG, encoding="utf-8")
    kept = conn.execute("SELECT id FROM matches").fetchone()["id"]
    conn.execute(
        """
        INSERT INTO matches (
            source_file, played_at, opponent, result, reason, won_coin, went_first,
            player_mulligans, opponent_mulligans, turns, player_prizes, opponent_prizes,
            battle_log
        )
        SELECT ?, '2026-11-29T20:50:00', opponent, result, reason, won_coin, went_first,
            player_mulligans, opponent_mulligans, turns, player_prizes, opponent_prizes,
            battle_log
        FROM matches WHERE id = ?
        """,
        (second.name, kept),
    )
    conn.commit()
    assert import_logs(conn, tmp_path, "DIDIZADA", []) == 0
    rows = conn.execute("SELECT id, source_file FROM matches").fetchall()
    assert [(row["id"], row["source_file"]) for row in rows] == [(kept, first.name)]
