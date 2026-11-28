from pathlib import Path

from pokelytics.parser import parse_battle_file

FIXTURES = Path(__file__).parent / "fixtures"


def test_win_against_zoroark_player():
    match = parse_battle_file(FIXTURES / "2026-11-27_1818_vs-RolyPolySenpai_win.txt", "DIDIZADA")
    assert match.opponent == "RolyPolySenpai"
    assert match.result == "win"
    assert match.reason == "concede"
    assert match.won_coin is True
    assert match.went_first is True
    assert match.player_mulligans == 2
    assert match.opponent_mulligans == 1
    assert match.turns == 7
    assert match.played_at == "2026-11-27T18:18:00"
    assert any(name == "Iron Thorns ex" for owner, name in match.pokemon_plays if owner == "player")
    assert any(name == "N's Zoroark ex" for owner, name in match.pokemon_plays if owner == "opponent")
    assert "to the Active Spot" not in match.pokemon_plays[0][1]
    assert match.detected_set not in (None, "mee")


def test_loss_with_no_bench():
    match = parse_battle_file(FIXTURES / "2026-11-27_1826_vs-that_bobby_loss.txt", "DIDIZADA")
    assert match.opponent == "that_bobby"
    assert match.result == "loss"
    assert match.reason == "no_bench"
    assert match.won_coin is False
    assert match.went_first is False
    assert match.player_mulligans == 2
    assert any(name == "Mega Golisopod ex" for owner, name in match.pokemon_plays if owner == "opponent")
    assert "\x00" not in match.battle_text
