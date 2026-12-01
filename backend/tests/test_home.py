import pytest

from pokelytics.db import add_rank, connect, create_manual_match, home_view, import_logs, import_rank_log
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


def test_home_counts_the_record_activity_and_matchups(tmp_path):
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
    assert home["streak"] == {"result": "loss", "count": 1}
    assert home["best_matchup"]["player_deck"] == "flygon"
    assert home["worst_matchup"]["player_deck"] == "ceruledge"
    assert {item["mode"] for item in home["modes"]} == {"ranked", "prerelease", "casual"}


def test_one_matchup_is_not_both_best_and_worst(tmp_path):
    conn = connect(tmp_path / "pokelytics.sqlite")
    for index in range(5):
        _match(conn, f"2026-11-01T10:0{index}:00", "win", "flygon", "dragapult")
    home = home_view(conn, None, None)
    assert home["best_matchup"]["opponent_deck"] == "dragapult"
    assert home["worst_matchup"] is None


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
        ("great", 280),
    ]

    conn.execute(
        "INSERT INTO rank_entries (recorded_at, league, tier, points) VALUES (?, 'master', 'master', 1433)",
        ("2026-12-01T10:00:00+00:00",),
    )
    conn.commit()
    history = home_view(conn, None, None)["rank_history"]
    assert [item["points"] for item in history] == [1433, 1445, 280]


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
