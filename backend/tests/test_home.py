import pytest

from pokelytics.db import add_rank, connect, create_manual_match, home_view, import_logs, import_rank_log, summary
from pokelytics.ranklog import parse_rank_csv


def _match(conn, played_at: str, result: str, player: str, opponent: str, mode: str = "ranked") -> None:
    create_manual_match(
        conn,
        played_at=played_at,
        result=result,
        opponent="someone",
        mode=mode,
        set_code="me2",
        prerelease_set=None,
        run_id=None,
        player_deck=player,
        opponent_deck=opponent,
    )


def test_home_counts_the_record_activity_and_mode_highlights(tmp_path):
    conn = connect(tmp_path / "pokelytics.sqlite")
    for index in range(5):
        _match(conn, f"2026-11-01T10:0{index}:00", "win", "flygon", "dragapult")
    for index in range(5):
        _match(conn, f"2026-11-02T10:0{index}:00", "loss", "ceruledge", "gardevoir")
    _match(conn, "2026-11-03T10:00:00", "win", "ceruledge", "gardevoir")
    _match(conn, "2026-11-03T11:00:00", "loss", "flygon", "dragapult", mode="casual")

    home = home_view(conn, None, None)
    assert home["wins"] == 6
    assert home["losses"] == 6
    assert "trend" not in home
    by_day = {item["day"]: item for item in home["activity"]}
    assert by_day["2026-11-01"] == {"day": "2026-11-01", "games": 5, "wins": 5, "losses": 0}
    assert by_day["2026-11-02"] == {"day": "2026-11-02", "games": 5, "wins": 0, "losses": 5}
    assert by_day["2026-11-03"] == {"day": "2026-11-03", "games": 2, "wins": 1, "losses": 1}
    assert {item["mode"] for item in home["modes"]} == {"ranked", "prerelease", "casual"}
    by_mode = {item["mode"]: item for item in home["modes"]}
    assert by_mode["ranked"]["streak"] == {"result": "win", "count": 1}
    assert by_mode["ranked"]["most_played"]["deck"] == "ceruledge"
    assert by_mode["ranked"]["best_deck"]["deck"] == "flygon"
    assert by_mode["ranked"]["worst_deck"]["deck"] == "ceruledge"
    assert by_mode["casual"]["streak"] == {"result": "loss", "count": 1}
    assert by_mode["casual"]["most_played"]["deck"] == "flygon"
    assert by_mode["casual"]["best_deck"] is None
    assert by_mode["casual"]["worst_deck"] is None
    assert by_mode["prerelease"]["streak"] == {"result": None, "count": 0}
    assert by_mode["prerelease"]["most_played"] is None


def test_history_cards_split_the_deck_you_play_from_the_one_you_face(tmp_path):
    conn = connect(tmp_path / "pokelytics.sqlite")
    for index in range(4):
        _match(conn, f"2026-11-01T10:0{index}:00", "win", "flygon", "dragapult")
    _match(conn, "2026-11-01T10:04:00", "loss", "flygon", "dragapult")
    _match(conn, "2026-11-01T11:00:00", "win", "miraidon", "gardevoir")
    _match(conn, "2026-11-01T11:01:00", "win", "miraidon", "gardevoir")
    _match(conn, "2026-11-01T12:00:00", "loss", "ceruledge", "dragapult")
    _match(conn, "2026-11-01T12:01:00", "loss", "ceruledge", "ceruledge")
    _match(conn, "2026-11-01T13:00:00", "win", "pikachu", "dragapult")

    stats = summary(conn, None, "ranked")
    assert stats["most_played"]["deck"] == "flygon"
    assert stats["best_deck"]["deck"] == "miraidon"
    assert stats["worst_deck"]["deck"] == "ceruledge"
    assert stats["most_faced"]["deck"] == "dragapult"


def test_deck_cards_add_every_block_that_used_the_name(tmp_path):
    conn = connect(tmp_path / "pokelytics.sqlite")
    for index in range(5):
        _match(conn, f"2026-11-01T10:0{index}:00", "win", "miraidon", "dhelmise")
    for index, result in enumerate(("win", "win", "win", "loss", "loss")):
        _match(conn, f"2026-11-02T10:0{index}:00", result, "slowbro", "dhelmise")
    for index in range(4):
        _match(conn, f"2026-11-03T10:0{index}:00", "win", "miraidon", "bastiodon")
    _match(conn, "2026-11-03T10:04:00", "loss", "miraidon", "bastiodon")

    stats = summary(conn, None, "ranked", 5)
    assert stats["games"] == 5
    assert (stats["most_played"]["deck"], stats["most_played"]["wins"], stats["most_played"]["losses"]) == (
        "miraidon",
        9,
        1,
    )
    assert stats["best_deck"]["deck"] == "miraidon"
    assert (stats["worst_deck"]["deck"], stats["worst_deck"]["wins"], stats["worst_deck"]["losses"]) == (
        "slowbro",
        3,
        2,
    )
    assert stats["most_faced"]["games"] == 10
    assert stats["most_faced"]["deck"] == "dhelmise"


def test_master_rank_stores_points_and_other_leagues_do_not(tmp_path):
    conn = connect(tmp_path / "pokelytics.sqlite")
    first = add_rank(conn, "great", "greninja", 1500)
    assert first["points"] is None
    second = add_rank(conn, "master", "master", None)
    assert second["points"] == 1500
    with pytest.raises(ValueError):
        add_rank(conn, "ultra", "pikachu", None)


SAMPLE = """timestamp,league,points,delta,rgb
2026-12-01 17:40:48,Master League,1433,,"169,81,192"
2026-12-01 18:05:12,Master League,1445,+12,"169,81,192"
2026-12-01 18:20:00,Great League,280,-1165,"0,108,178"
not a rank,Unknown League,nope,,
"""


def test_rank_csv_reads_the_league_points_and_quoted_color(tmp_path):
    readings = parse_rank_csv(SAMPLE)
    assert [(item["league"], item["tier"], item["points"]) for item in readings] == [
        ("master", "master", 1433),
        ("master", "master", 1445),
        ("great", "greninja", 280),
    ]
    assert readings[0]["recorded_at"].startswith("2026-12-01T")


def test_rank_csv_imports_once_and_ignores_a_repeated_score(tmp_path):
    database = tmp_path / "pokelytics.sqlite"
    path = tmp_path / "rank.csv"
    path.write_text(SAMPLE, encoding="utf-8")
    conn = connect(database)
    assert import_rank_log(conn, path) == 3
    assert import_rank_log(conn, path) == 0
    shown = home_view(conn, None, None)["rank_history"]
    assert [(item["league"], item["points"]) for item in shown] == [
        ("master", 1433),
        ("master", 1445),
    ]

    conn.execute(
        "INSERT INTO rank_entries (recorded_at, league, tier, points) VALUES (?, 'master', 'master', 1433)",
        ("2026-12-01T10:00:00+00:00",),
    )
    conn.commit()
    history = home_view(conn, None, None)["rank_history"]
    assert [item["points"] for item in history] == [1433, 1445]


def test_match_import_also_reads_the_rank_file(tmp_path):
    (tmp_path / "rank.csv").write_text(
        'timestamp,league,points,delta,rgb\n2026-12-01 17:40:48,Master League,1433,,"169,81,192"\n',
        encoding="utf-8",
    )
    conn = connect(tmp_path / "pokelytics.sqlite")
    assert import_logs(conn, tmp_path, "DIDIZADA", []) == 0
    assert home_view(conn, None, None)["rank"]["points"] == 1433


def test_saved_arceus_rank_becomes_master(tmp_path):
    database = tmp_path / "pokelytics.sqlite"
    conn = connect(database)
    conn.execute(
        "INSERT INTO rank_entries (recorded_at, league, tier, points) VALUES (?, 'arceus', 'arceus', 1620)",
        ("2026-11-01T00:00:00+00:00",),
    )
    conn.commit()
    conn.close()

    again = connect(database)
    row = again.execute("SELECT league, tier, points FROM rank_entries").fetchone()
    assert (row["league"], row["tier"], row["points"]) == ("master", "master", 1620)
    again.close()
