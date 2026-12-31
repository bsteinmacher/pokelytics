import hashlib
from datetime import datetime, timedelta, timezone

import pytest

from pokelytics.db import apply_rank_changes, connect, home_view, import_logs, list_matches
from pokelytics.parser import battle_identity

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


def test_a_coin_concede_saved_under_the_players_name_joins_the_open_run(tmp_path):
    folder = tmp_path / "matches"
    folder.mkdir()
    (folder / "2026-12-03_1529_vs-DIDIZADA_loss.txt").write_text(
        "Setup\n"
        "DIDIZADA chose tails for the opening coin flip.\n"
        "NCBIRD40 won the coin toss.\n"
        "Opponent conceded. DIDIZADA wins.\n",
        encoding="utf-8",
    )
    conn = connect(tmp_path / "pokelytics.sqlite")
    conn.execute(
        "INSERT INTO prerelease_runs (set_code, deck_name, started_at) VALUES ('me5', 'Miraidon', '2026-12-03T15:18:00')"
    )
    run_id = conn.execute("SELECT id FROM prerelease_runs").fetchone()["id"]
    conn.execute(
        """
        INSERT INTO matches (
            source_file, played_at, opponent, result, reason, player_mulligans,
            opponent_mulligans, turns, player_prizes, opponent_prizes, mode,
            prerelease_set, prerelease_deck, run_id, battle_log
        ) VALUES (
            '2026-12-03_1525_vs-T0ji1312_win.txt', '2026-12-03T15:25:00', 'T0ji1312',
            'win', 'prize_out', 0, 0, 4, 6, 0, 'prerelease', 'me5', 'Miraidon', ?, 'log'
        )
        """,
        (run_id,),
    )
    conn.commit()

    assert import_logs(conn, tmp_path, "DIDIZADA", []) == 1
    row = conn.execute(
        "SELECT opponent, result, reason, mode, prerelease_set, prerelease_deck, run_id FROM matches WHERE source_file LIKE '%1529%'"
    ).fetchone()
    assert row["opponent"] == "NCBIRD40"
    assert row["result"] == "win"
    assert row["reason"] == "concede"
    assert row["mode"] == "prerelease"
    assert row["prerelease_set"] == "me5"
    assert row["prerelease_deck"] == "Miraidon"
    assert row["run_id"] == run_id


def test_a_setup_concede_with_an_opening_hand_joins_the_open_run(tmp_path):
    folder = tmp_path / "matches"
    folder.mkdir()
    (folder / "2026-12-05_0456_vs-ungabungafunga_win.txt").write_text(
        "Setup\n"
        "DIDIZADA chose tails for the opening coin flip.\n"
        "ungabungafunga won the coin toss.\n"
        "ungabungafunga decided to go first.\n"
        "DIDIZADA drew 7 cards for the opening hand.\n"
        "- 7 drawn cards.\n"
        "   • (me5_2) Grubbin, (mee_4) Basic Lightning Energy, (sv9_146) Brock's Scouting\n"
        "ungabungafunga drew 7 cards for the opening hand.\n"
        "ungabungafunga took a mulligan.\n"
        "- Cards revealed from Mulligan 1\n"
        "   • (me5_26) Vikavolt, (me1_125) Rare Candy, (me3_81) Poké Pad\n"
        "Opponent conceded. DIDIZADA wins.\n",
        encoding="utf-8",
    )
    conn = connect(tmp_path / "pokelytics.sqlite")
    conn.execute(
        "INSERT INTO prerelease_runs (set_code, deck_name, started_at) VALUES ('me5', 'Miraidon', '2026-12-05T04:55:00')"
    )
    run_id = conn.execute("SELECT id FROM prerelease_runs").fetchone()["id"]
    for played_at, source in (
        ("2026-12-05T04:55:00", "2026-12-05_0455_vs-Nannnnnnnn_win.txt"),
        ("2026-12-05T05:03:00", "2026-12-05_0503_vs-Trainer_spector_win.txt"),
    ):
        conn.execute(
            """
            INSERT INTO matches (
                source_file, played_at, opponent, result, reason, player_mulligans,
                opponent_mulligans, turns, player_prizes, opponent_prizes, mode,
                prerelease_set, prerelease_deck, run_id, battle_log
            ) VALUES (?, ?, 'x', 'win', 'prize_out', 0, 0, 4, 4, 0, 'prerelease', 'me5', 'Miraidon', ?, 'log')
            """,
            (source, played_at, run_id),
        )
    conn.commit()

    assert import_logs(conn, tmp_path, "DIDIZADA", []) == 1
    row = conn.execute(
        "SELECT opponent, result, reason, mode, prerelease_set, prerelease_deck, run_id, turns FROM matches WHERE source_file LIKE '%ungabungafunga%'"
    ).fetchone()
    assert row["opponent"] == "ungabungafunga"
    assert row["result"] == "win"
    assert row["reason"] == "concede"
    assert row["turns"] == 0
    assert row["mode"] == "prerelease"
    assert row["prerelease_set"] == "me5"
    assert row["prerelease_deck"] == "Miraidon"
    assert row["run_id"] == run_id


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


def test_import_stores_the_log_identity(tmp_path):
    folder = tmp_path / "matches"
    folder.mkdir()
    path = folder / "2026-11-29_2049_vs-AlvaroARdz_loss.txt"
    path.write_text(LOG, encoding="utf-8")
    conn = connect(tmp_path / "pokelytics.sqlite")

    assert import_logs(conn, tmp_path, "DIDIZADA", []) == 1
    row = conn.execute("SELECT battle_log, log_identity FROM matches").fetchone()
    assert row["log_identity"] == battle_identity(row["battle_log"])


def test_connect_fills_a_missing_log_identity(tmp_path):
    folder = tmp_path / "matches"
    folder.mkdir()
    path = folder / "2026-11-29_2049_vs-AlvaroARdz_loss.txt"
    path.write_text(LOG, encoding="utf-8")
    database = tmp_path / "pokelytics.sqlite"
    conn = connect(database)
    import_logs(conn, tmp_path, "DIDIZADA", [])
    conn.execute("UPDATE matches SET log_identity = NULL")
    conn.commit()
    conn.close()

    conn = connect(database)
    row = conn.execute("SELECT battle_log, log_identity FROM matches").fetchone()
    assert row["log_identity"] == battle_identity(row["battle_log"])


def test_a_phone_export_without_card_codes_does_not_duplicate_the_coded_log(tmp_path):
    folder = tmp_path / "matches"
    folder.mkdir()
    coded = folder / "2026-12-31_1202_vs-FaQxxx_loss.txt"
    recapture = folder / "2026-12-31_1208_vs-FaQxxx_loss.txt"
    coded.write_text(
        "Setup\n"
        "FaQxxx chose tails for the opening coin flip.\n"
        "DIDIZADA played (sv2_58) Frigibax to the Active Spot.\n"
        "Knocked Out with no Benched Pokémon. FaQxxx wins.\n",
        encoding="utf-8",
    )
    recapture.write_text(
        "Setup\n"
        "FaQxxx chose tails for the opening coin flip.\n"
        "DIDIZADA played Frigibax to the Active Spot.\n"
        "Knocked Out with no Benched Pok\ufffdmon. FaQxxx wins.\n",
        encoding="utf-8",
    )
    conn = connect(tmp_path / "pokelytics.sqlite")

    assert import_logs(conn, tmp_path, "DIDIZADA", []) == 1
    rows = conn.execute("SELECT source_file FROM matches").fetchall()
    assert [row["source_file"] for row in rows] == [coded.name]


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


RANK = """timestamp,league,points,delta,rgb
2026-12-01 17:40:48,Master League,1433,,"169,81,192"
2026-12-01 18:34:47,Master League,1419,-14,"168,81,193"
2026-12-01 18:37:21,Quick League,1419,+0,"211,149,235"
2026-12-02 15:12:57,Master League,1432,+13,"168,80,191"
2026-12-02 15:23:01,Ultra League,1,-1431,"220,178,85"
"""


def _logged(conn, source, played_at, opponent, mode="ranked", mode_override=None, manual=0):
    conn.execute(
        """
        INSERT INTO matches (
            source_file, played_at, opponent, result, reason,
            player_mulligans, opponent_mulligans, turns, player_prizes, opponent_prizes,
            mode, mode_override, manual, battle_log
        ) VALUES (?, ?, ?, 'win', 'concede', 0, 0, 4, 3, 0, ?, ?, ?, 'log')
        """,
        (source, played_at, opponent, mode, mode_override, manual),
    )


def test_rank_changes_land_on_the_ranked_matches_around_them(tmp_path):
    conn = connect(tmp_path / "pokelytics.sqlite")
    _logged(conn, "old.txt", "2026-12-01T16:22:00", "Earlier")
    _logged(conn, "pre.txt", "2026-12-01T18:09:00", "Shadow", mode="prerelease")
    _logged(conn, "myrais.txt", "2026-12-01T18:34:00", "Myrais", mode="casual", mode_override="ranked")
    _logged(conn, "hand.txt", "2026-12-01T19:00:00", "Hand", mode_override="casual")
    _logged(conn, "manual.txt", "2026-12-01T18:34:00", "Manual", manual=1)
    _logged(conn, "noon.txt", "2026-12-02T12:00:00", "Noon")
    _logged(conn, "one.txt", "2026-12-02T15:12:00", "dwikaputra")
    _logged(conn, "two.txt", "2026-12-02T15:12:00", "dwikaputra-2")
    conn.commit()
    (tmp_path / "rank.csv").write_text(RANK, encoding="utf-8")

    import_logs(conn, tmp_path, "DIDIZADA", [])
    rows = {
        row["opponent"]: row
        for row in conn.execute("SELECT opponent, mode, mode_override, rank_delta, rank_shared FROM matches")
    }
    assert (rows["Earlier"]["mode"], rows["Earlier"]["rank_delta"]) == ("ranked", None)
    assert (rows["Shadow"]["mode"], rows["Shadow"]["rank_delta"]) == ("prerelease", None)
    assert (rows["Myrais"]["mode"], rows["Myrais"]["mode_override"]) == ("casual", "ranked")
    assert (rows["Myrais"]["rank_delta"], rows["Myrais"]["rank_shared"]) == (-14, 1)
    assert rows["Hand"]["rank_delta"] is None
    assert rows["Hand"]["mode_override"] == "casual"
    assert rows["Manual"]["rank_delta"] is None
    assert (rows["Noon"]["mode"], rows["Noon"]["rank_delta"]) == ("casual", None)
    assert (rows["dwikaputra"]["rank_delta"], rows["dwikaputra"]["rank_shared"]) == (13, 2)
    assert (rows["dwikaputra-2"]["rank_delta"], rows["dwikaputra-2"]["rank_shared"]) == (13, 2)

    shown = list_matches(conn, None, None)
    mine = next(item for item in shown if item["opponent"] == "Myrais")
    assert (mine["rank_delta"], mine["rank_shared"], mine["mode"]) == (-14, 1, "ranked")
    home = home_view(conn, None, None)
    assert (home["rank"]["league"], home["rank"]["points"]) == ("master", 1432)
    assert [item["points"] for item in home["rank_history"]] == [1433, 1419, 1432]


def test_a_manual_match_keeps_how_it_ended(tmp_path):
    from pokelytics.db import create_manual_match, update_match

    conn = connect(tmp_path / "pokelytics.sqlite")
    added = create_manual_match(
        conn,
        played_at="2026-12-06T14:13:00",
        result="loss",
        opponent="Kycm911",
        mode="ranked",
        set_code=None,
        prerelease_set=None,
        run_id=None,
        reason="deck_out",
    )
    assert added["result"] == "loss"
    assert added["reason"] == "deck_out"
    blank = create_manual_match(
        conn,
        played_at="2026-12-06T14:20:00",
        result="win",
        opponent="Opp",
        mode="casual",
        set_code=None,
        prerelease_set=None,
        run_id=None,
    )
    assert blank["reason"] == "unknown"
    edited = update_match(conn, added["id"], reason="no_bench")
    assert edited is not None
    assert edited["reason"] == "no_bench"
    cleared = update_match(conn, added["id"], reason="")
    assert cleared is not None
    assert cleared["reason"] == "unknown"
    _logged(conn, "logged.txt", "2026-12-06T15:00:00", "Logged")
    logged_id = conn.execute("SELECT id FROM matches WHERE source_file = 'logged.txt'").fetchone()["id"]
    kept = update_match(conn, logged_id, reason="deck_out")
    assert kept is not None
    assert kept["reason"] == "concede"
    with pytest.raises(ValueError):
        update_match(conn, added["id"], reason="forfeit")
    with pytest.raises(ValueError):
        create_manual_match(
            conn,
            played_at="2026-12-06T14:30:00",
            result="win",
            opponent="Opp",
            mode="casual",
            set_code=None,
            prerelease_set=None,
            run_id=None,
            reason="forfeit",
        )


def test_a_manual_ranked_match_takes_the_change_after_it(tmp_path):
    conn = connect(tmp_path / "pokelytics.sqlite")
    _logged(conn, "loss.txt", "2026-12-05T14:59:00", "pedroshk")
    _logged(conn, "pre.txt", "2026-12-05T21:00:00", "Bawbag666", mode="prerelease")
    from pokelytics.db import create_manual_match

    added = create_manual_match(
        conn,
        played_at="2026-12-06T14:13:00",
        result="win",
        opponent="unknown",
        mode="ranked",
        set_code=None,
        prerelease_set=None,
        run_id=None,
    )
    (tmp_path / "rank.csv").write_text(
        """timestamp,league,points,delta,rgb
2026-12-04 14:40:44,Master League,1429,+12,"168,80,192"
2026-12-05 15:00:06,Master League,1415,-14,"169,81,192"
2026-12-06 14:14:28,Master League,1427,+12,"169,81,192"
""",
        encoding="utf-8",
    )
    import_logs(conn, tmp_path, "DIDIZADA", [])
    rows = {
        row["opponent"]: row
        for row in conn.execute("SELECT opponent, mode, rank_delta, rank_shared FROM matches")
    }
    assert (rows["pedroshk"]["rank_delta"], rows["pedroshk"]["rank_shared"]) == (-14, 1)
    assert (rows["unknown"]["rank_delta"], rows["unknown"]["rank_shared"]) == (12, 1)
    assert rows["Bawbag666"]["rank_delta"] is None
    assert added["manual"] is True


def test_the_latest_match_waits_before_it_becomes_casual(tmp_path):
    conn = connect(tmp_path / "pokelytics.sqlite")
    _logged(conn, "solo.txt", "2026-12-02T18:00:00", "Solo")
    recorded = (
        datetime.fromisoformat("2026-12-02T17:40:00").astimezone().astimezone(timezone.utc).isoformat()
    )
    conn.execute(
        "INSERT INTO rank_entries (recorded_at, league, tier, points) VALUES (?, 'master', 'master', 1432)",
        (recorded,),
    )
    conn.commit()
    start = datetime.fromisoformat("2026-12-02T18:00:00").astimezone()

    apply_rank_changes(conn, now=start + timedelta(minutes=5))
    assert conn.execute("SELECT mode, rank_delta FROM matches").fetchone()["mode"] == "ranked"

    apply_rank_changes(conn, now=start + timedelta(minutes=11))
    row = conn.execute("SELECT mode, rank_delta FROM matches").fetchone()
    assert (row["mode"], row["rank_delta"]) == ("casual", None)


def _modes(folder, name: str, body: str, mode: str) -> None:
    matches = folder / "matches"
    matches.mkdir(exist_ok=True)
    path = matches / name
    path.write_text(body, encoding="utf-8")
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    (folder / "modes.csv").write_text(
        f"timestamp,mode,sha256\n2026-12-08 12:00:01,{mode},{digest}\n",
        encoding="utf-8",
    )


_CONCEDE = """Setup
Opponent chose heads for the opening coin flip.
Opponent won the coin toss.
Opponent conceded. DIDIZADA wins.
"""


def test_a_screen_prerelease_concede_opens_a_new_run(tmp_path):
    from pokelytics.db import create_manual_match, create_run, save_prerelease
    from pokelytics.sets import CardSet

    conn = connect(tmp_path / "pokelytics.sqlite")
    save_prerelease(conn, "me5", ["Miraidon", "Slowbro", "Dhelmise", "Bastiodon"], True)
    run = create_run(conn, "me5", "Miraidon")
    for number in range(5):
        create_manual_match(
            conn,
            played_at=f"2026-12-07T10:0{number}:00",
            result="win",
            opponent=f"Seat{number}",
            mode="prerelease",
            set_code="me5",
            prerelease_set="me5",
            run_id=run["id"],
        )
    _modes(tmp_path, "2026-12-08_1200_vs-Early_win.txt", _CONCEDE, "prerelease")
    pitch = CardSet("me5", "Pitch Black", datetime(2026, 7, 16, 17, tzinfo=timezone.utc), None)
    import_logs(conn, tmp_path, "DIDIZADA", [pitch])
    row = conn.execute(
        "SELECT mode, screen_mode, run_id, prerelease_set FROM matches WHERE opponent = 'Early'"
    ).fetchone()
    assert (row["mode"], row["screen_mode"], row["prerelease_set"]) == ("prerelease", "prerelease", "me5")
    assert row["run_id"] not in (None, run["id"])
    seated = conn.execute(
        "SELECT COUNT(*) AS games FROM matches WHERE run_id = ?",
        (row["run_id"],),
    ).fetchone()
    assert seated["games"] == 1


def test_a_coin_concede_joins_the_unfinished_block_even_when_the_legal_set_changed(tmp_path):
    from pokelytics.db import create_manual_match, create_run, list_runs, save_prerelease
    from pokelytics.sets import CardSet

    conn = connect(tmp_path / "pokelytics.sqlite")
    save_prerelease(conn, "me5", ["Miraidon", "Slowbro", "Dhelmise", "Bastiodon"], True)
    save_prerelease(conn, "me6", ["Miraidon", "Slowbro", "Dhelmise", "Bastiodon"], True)
    run = create_run(conn, "me5", "Slowbro")
    create_manual_match(
        conn,
        played_at="2026-12-15T06:09:00",
        result="loss",
        opponent="unknown",
        mode="prerelease",
        set_code="me6",
        prerelease_set="me5",
        run_id=run["id"],
    )
    _modes(tmp_path, "2026-12-15_1753_vs-zitronentee_win.txt", _CONCEDE, "prerelease")
    sets = [
        CardSet("me5", "Pitch Black", datetime(2026, 7, 16, 17, tzinfo=timezone.utc), None),
        CardSet("me6", "Delta Reign", datetime(2026, 11, 5, 17, tzinfo=timezone.utc), "DLR"),
    ]
    import_logs(conn, tmp_path, "DIDIZADA", sets)
    row = conn.execute(
        """
        SELECT mode, screen_mode, run_id, prerelease_set, prerelease_deck, set_code
        FROM matches WHERE opponent = 'zitronentee'
        """
    ).fetchone()
    assert row["set_code"] == "me6"
    assert (row["mode"], row["screen_mode"], row["run_id"], row["prerelease_set"], row["prerelease_deck"]) == (
        "prerelease",
        "prerelease",
        run["id"],
        "me5",
        "Slowbro",
    )
    assert [item["id"] for item in list_runs(conn, None)] == [run["id"]]


_PIOLIS = """Setup
DIDIZADA chose tails for the opening coin flip.
Piolis14 won the coin toss.
Piolis14 decided to go first.
DIDIZADA drew 7 cards for the opening hand.
- 7 drawn cards.
   • (mee_8) Basic Metal Energy, (me5_62_ph) Bastiodon, (me3_81) Poké Pad, (me4_79) Philippe, (me5_60) Skarmory
Piolis14 drew 7 cards for the opening hand.
- 7 drawn cards.
DIDIZADA played (me5_60) Skarmory to the Active Spot.
Piolis14 played (me5_2) Grubbin to the Active Spot.
Piolis14 played (me5_28) Miraidon to the Bench.

Piolis14's Turn
Piolis14 drew a card.
You conceded. Piolis14 wins.
"""


def test_a_concede_does_not_join_a_block_that_started_later(tmp_path):
    from pokelytics.db import _insert_run, create_manual_match, save_prerelease

    conn = connect(tmp_path / "pokelytics.sqlite")
    save_prerelease(conn, "me5", ["Miraidon", "Slowbro", "Dhelmise", "Bastiodon"], True)
    save_prerelease(conn, "sv2", ["Baxcalibur", "Tinkaton", "Murkrow", "Pelipper"], True)
    older = _insert_run(conn, "me5", "Bastiodon", "auto")
    newer = _insert_run(conn, "sv2", "Murkrow", "auto")
    create_manual_match(
        conn,
        played_at="2026-12-16T15:43:00",
        result="loss",
        opponent="Steelhammer1190",
        mode="prerelease",
        set_code="me5",
        prerelease_set="me5",
        run_id=older,
    )
    create_manual_match(
        conn,
        played_at="2026-12-17T18:33:00",
        result="loss",
        opponent="jariados37",
        mode="prerelease",
        set_code="sv2",
        prerelease_set="sv2",
        run_id=newer,
    )
    _modes(tmp_path, "2026-12-16_1550_vs-Piolis14_win.txt", _CONCEDE, "prerelease")
    import_logs(conn, tmp_path, "DIDIZADA", [])
    row = conn.execute(
        "SELECT run_id, prerelease_set, prerelease_deck FROM matches WHERE opponent = 'Piolis14'"
    ).fetchone()
    assert row["run_id"] == older
    assert row["prerelease_set"] == "me5"
    assert row["prerelease_deck"] == "Bastiodon"


def test_a_misplaced_short_concede_returns_to_its_block(tmp_path):
    from pokelytics.db import _insert_run, create_manual_match, save_prerelease
    from pokelytics.sets import CardSet

    conn = connect(tmp_path / "pokelytics.sqlite")
    save_prerelease(conn, "me5", ["Miraidon", "Slowbro", "Dhelmise", "Bastiodon"], True)
    save_prerelease(conn, "sv2", ["Baxcalibur", "Tinkaton", "Murkrow", "Pelipper"], True)
    older = _insert_run(conn, "me5", "Bastiodon", "auto")
    newer = _insert_run(conn, "sv2", "Murkrow", "auto")
    create_manual_match(
        conn,
        played_at="2026-12-16T15:43:00",
        result="loss",
        opponent="Steelhammer1190",
        mode="prerelease",
        set_code="me5",
        prerelease_set="me5",
        run_id=older,
    )
    create_manual_match(
        conn,
        played_at="2026-12-17T18:33:00",
        result="loss",
        opponent="jariados37",
        mode="prerelease",
        set_code="sv2",
        prerelease_set="sv2",
        run_id=newer,
    )
    source = "2026-12-16_1550_vs-Piolis14_loss.txt"
    conn.execute(
        """
        INSERT INTO matches (
            source_file, played_at, opponent, result, reason, player_mulligans,
            opponent_mulligans, turns, player_prizes, opponent_prizes, mode,
            set_code, detected_set, prerelease_set, prerelease_deck, run_id,
            screen_mode, opponent_deck, battle_log
        ) VALUES (
            ?, '2026-12-16T15:50:00', 'Piolis14', 'loss', 'concede', 0, 0, 0, 0, 0,
            'prerelease', 'me6', 'me5', 'sv2', 'Bastiodon', ?, 'prerelease',
            'miraidon-ex', 'old'
        )
        """,
        (source, newer),
    )
    conn.commit()
    _modes(tmp_path, source, _PIOLIS, "prerelease")
    sets = [
        CardSet("sv2", "Paldea Evolved", datetime(2023, 6, 8, 17, tzinfo=timezone.utc), "PAL"),
        CardSet("me5", "Pitch Black", datetime(2026, 7, 16, 17, tzinfo=timezone.utc), None),
    ]
    import_logs(conn, tmp_path, "DIDIZADA", sets)
    row = conn.execute(
        """
        SELECT run_id, prerelease_set, prerelease_deck, opponent_deck
        FROM matches WHERE opponent = 'Piolis14'
        """
    ).fetchone()
    assert row["run_id"] == older
    assert row["prerelease_set"] == "me5"
    assert row["prerelease_deck"] == "Bastiodon"
    assert row["opponent_deck"] == "Miraidon"
    stayed = conn.execute(
        "SELECT COUNT(*) AS games FROM matches WHERE run_id = ?",
        (newer,),
    ).fetchone()
    assert stayed["games"] == 1


def test_a_ranked_screen_does_not_become_casual(tmp_path):
    conn = connect(tmp_path / "pokelytics.sqlite")
    _modes(tmp_path, "2026-12-02_1800_vs-RankedOpp_win.txt", _CONCEDE, "ranked")
    recorded = (
        datetime.fromisoformat("2026-12-02T17:40:00").astimezone().astimezone(timezone.utc).isoformat()
    )
    conn.execute(
        "INSERT INTO rank_entries (recorded_at, league, tier, points) VALUES (?, 'master', 'master', 1432)",
        (recorded,),
    )
    conn.commit()
    import_logs(conn, tmp_path, "DIDIZADA", [])
    row = conn.execute(
        "SELECT mode, screen_mode, rank_delta FROM matches WHERE opponent = 'RankedOpp'"
    ).fetchone()
    assert (row["mode"], row["screen_mode"], row["rank_delta"]) == ("ranked", "ranked", None)


def test_a_mode_override_stays_above_the_screen(tmp_path):
    conn = connect(tmp_path / "pokelytics.sqlite")
    _modes(tmp_path, "2026-12-08_1205_vs-HandSet_win.txt", _CONCEDE, "casual")
    import_logs(conn, tmp_path, "DIDIZADA", [])
    match_id = conn.execute("SELECT id FROM matches WHERE opponent = 'HandSet'").fetchone()["id"]
    conn.execute("UPDATE matches SET mode_override = 'ranked' WHERE id = ?", (match_id,))
    conn.commit()
    import_logs(conn, tmp_path, "DIDIZADA", [])
    row = conn.execute(
        "SELECT mode, mode_override, screen_mode, run_id FROM matches WHERE id = ?",
        (match_id,),
    ).fetchone()
    assert row["screen_mode"] == "casual"
    assert row["mode_override"] == "ranked"
    assert (row["mode_override"] or row["mode"]) == "ranked"
    assert row["run_id"] is None


def test_a_climb_into_master_is_ranked_without_a_point_delta(tmp_path):
    conn = connect(tmp_path / "pokelytics.sqlite")
    _logged(conn, "climb.txt", "2026-12-02T10:04:00", "Climber")
    baseline = datetime.fromisoformat("2026-12-02T10:00:00").astimezone().astimezone(timezone.utc).isoformat()
    climb = datetime.fromisoformat("2026-12-02T10:05:00").astimezone().astimezone(timezone.utc).isoformat()
    conn.executemany(
        "INSERT INTO rank_entries (recorded_at, league, tier, points) VALUES (?, ?, ?, ?)",
        [
            (baseline, "ultra", "ogerpon", 480),
            (climb, "master", "master", 1500),
        ],
    )
    conn.commit()

    apply_rank_changes(conn, now=datetime.fromisoformat("2026-12-02T12:00:00").astimezone())
    row = conn.execute("SELECT mode, rank_delta, rank_shared FROM matches").fetchone()
    assert (row["mode"], row["rank_delta"], row["rank_shared"]) == ("ranked", None, None)
