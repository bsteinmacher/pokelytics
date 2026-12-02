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


def test_a_cardless_unknown_log_joins_the_open_run_around_it(tmp_path):
    folder = tmp_path / "matches"
    folder.mkdir()
    (folder / "2026-11-30_1446_vs-reny_unknown.txt").write_text(
        "Opponent conceded. DIDIZADA wins.\n",
        encoding="utf-8",
    )
    (folder / "2026-11-30_1418_vs-Other_unknown.txt").write_text(
        "Other chose heads for the opening coin flip.\nOpponent conceded. DIDIZADA wins.\n",
        encoding="utf-8",
    )
    conn = connect(tmp_path / "pokelytics.sqlite")
    conn.execute(
        "INSERT INTO prerelease_runs (set_code, deck_name, started_at) VALUES ('me2', 'Flygon', '2026-11-30T14:31:00')"
    )
    run_id = conn.execute("SELECT id FROM prerelease_runs").fetchone()["id"]
    for played_at, source in (
        ("2026-11-30T14:31:00", "2026-11-30_1431_vs-WhiteTiger_win.txt"),
        ("2026-11-30T14:49:00", "2026-11-30_1449_vs-Serial_win.txt"),
    ):
        conn.execute(
            """
            INSERT INTO matches (
                source_file, played_at, opponent, result, reason, player_mulligans,
                opponent_mulligans, turns, player_prizes, opponent_prizes, mode,
                prerelease_set, run_id, battle_log
            ) VALUES (?, ?, 'x', 'win', 'concede', 0, 0, 1, 0, 0, 'prerelease', 'me2', ?, 'log')
            """,
            (source, played_at, run_id),
        )
    conn.commit()

    assert import_logs(conn, tmp_path, "DIDIZADA", []) == 2
    reny = conn.execute(
        "SELECT result, mode, run_id FROM matches WHERE source_file LIKE '%reny%'"
    ).fetchone()
    other = conn.execute(
        "SELECT mode, run_id FROM matches WHERE source_file LIKE '%Other%'"
    ).fetchone()
    assert reny["result"] == "win"
    assert reny["mode"] == "prerelease"
    assert reny["run_id"] == run_id
    assert other["mode"] == "ranked"
    assert other["run_id"] is None


def test_an_unknown_file_uses_the_winner_in_the_log(tmp_path):
    folder = tmp_path / "matches"
    folder.mkdir()
    finished = folder / "2026-11-30_1446_vs-reny_unknown.txt"
    finished.write_text(
        "reny chose tails for the opening coin flip.\n"
        "DIDIZADA won the coin toss.\n"
        "Opponent conceded. DIDIZADA wins.\n",
        encoding="utf-8",
    )
    unfinished = folder / "2026-11-30_1447_vs-reny_unknown.txt"
    unfinished.write_text("Setup\n", encoding="utf-8")
    conn = connect(tmp_path / "pokelytics.sqlite")

    assert import_logs(conn, tmp_path, "DIDIZADA", []) == 1
    row = conn.execute("SELECT opponent, result, reason FROM matches").fetchone()
    assert row["opponent"] == "reny"
    assert row["result"] == "win"
    assert row["reason"] == "concede"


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


BROKEN = """Setup
   . (me1_167) Buddy-Buddy Poffin
DIDIZADA played Pok\ufffdmon.
Opponent conceded. DIDIZADA wins.
"""

GOOD = """Setup
   • (me1_167) Buddy-Buddy Poffin
DIDIZADA played Pokémon.
Opponent conceded. DIDIZADA wins.
"""


def test_a_garbled_unknown_export_gives_way_to_the_finished_log(tmp_path):
    folder = tmp_path / "matches"
    folder.mkdir()
    unknown = folder / "2026-12-02_1512_vs-dwikaputra_unknown.txt"
    finished = folder / "2026-12-02_1512_vs-dwikaputra_win.txt"
    unknown.write_text(BROKEN, encoding="utf-8")
    finished.write_text(GOOD, encoding="utf-8")
    conn = connect(tmp_path / "pokelytics.sqlite")

    assert import_logs(conn, tmp_path, "DIDIZADA", []) == 1
    assert import_logs(conn, tmp_path, "DIDIZADA", []) == 0
    rows = conn.execute("SELECT source_file, battle_log FROM matches").fetchall()
    assert [row["source_file"] for row in rows] == [finished.name]
    assert "Pokémon" in rows[0]["battle_log"]


def test_a_stored_garbled_copy_is_replaced_by_the_finished_log(tmp_path):
    folder = tmp_path / "matches"
    folder.mkdir()
    unknown = folder / "2026-12-02_1512_vs-dwikaputra_unknown.txt"
    finished = folder / "2026-12-02_1512_vs-dwikaputra_win.txt"
    unknown.write_text(BROKEN, encoding="utf-8")
    conn = connect(tmp_path / "pokelytics.sqlite")
    import_logs(conn, tmp_path, "DIDIZADA", [])
    finished.write_text(GOOD, encoding="utf-8")
    kept = conn.execute("SELECT id FROM matches").fetchone()["id"]
    conn.execute(
        """
        INSERT INTO matches (
            source_file, played_at, opponent, result, reason, won_coin, went_first,
            player_mulligans, opponent_mulligans, turns, player_prizes, opponent_prizes,
            battle_log
        )
        SELECT ?, '2026-12-02T15:12:00', opponent, result, reason, won_coin, went_first,
            player_mulligans, opponent_mulligans, turns, player_prizes, opponent_prizes,
            ?
        FROM matches WHERE id = ?
        """,
        (finished.name, GOOD, kept),
    )
    conn.commit()

    assert import_logs(conn, tmp_path, "DIDIZADA", []) == 0
    rows = conn.execute("SELECT source_file FROM matches").fetchall()
    assert [row["source_file"] for row in rows] == [finished.name]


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
