from pathlib import Path

from pokelytics.stats import opening_coin, side_stats

LOG = Path(__file__).parent / "fixtures" / "benlouis14.txt"


def test_benlouis14_log_splits_the_two_sides():
    stats = side_stats(LOG.read_text(encoding="utf-8"), "DIDIZADA", "Benlouis14")
    you = stats["player"]
    them = stats["opponent"]

    assert you["prizes"] == 4
    assert them["prizes"] == 0
    assert you["knockouts"] == 4
    assert them["knockouts"] == 0
    assert stats["first_knockout"] == {"by": "DIDIZADA", "pokemon": "Milcery"}
    assert you["damage"] == 360
    assert them["damage"] == 150
    assert you["biggest_hit"] == {"pokemon": "Flygon", "attack": "Cutting Wind", "damage": 130}
    assert them["biggest_hit"] == {"pokemon": "Zacian", "attack": "Limit Break", "damage": 140}
    assert you["attacks"] == 5
    assert them["attacks"] == 2
    assert you["trainers"] == 3
    assert them["trainers"] == 4
    assert you["energies"] == 6
    assert them["energies"] == 5
    assert you["mulligans"] == 0
    assert them["mulligans"] == 0
    assert you["turns"] == 6
    assert them["turns"] == 5
    assert you["pokemon"] == ["Gligar", "Trapinch", "Vibrava", "Gliscor", "Flygon", "Jigglypuff"]
    assert them["pokemon"] == ["Milcery", "Zacian", "Alcremie"]
    assert stats["coin_call"] == "heads"
    assert opening_coin(LOG.read_text(encoding="utf-8"), "DIDIZADA") == {
        "side": "player",
        "call": "heads",
    }


def test_the_opponent_can_be_the_one_who_calls_the_coin():
    log = "YaBoi75 chose tails for the opening coin flip.\nYaBoi75 won the coin toss.\n"
    assert opening_coin(log, "DIDIZADA") == {"side": "opponent", "call": "tails"}


def test_a_repeated_mulligan_line_is_counted_once():
    log = "\n".join(
        [
            "DIDIZADA took a mulligan.",
            "- Cards revealed from Mulligan 1",
            "DIDIZADA took 2 mulligans.",
            "- Cards revealed from Mulligan 2",
            "that_bobby drew 2 more cards because DIDIZADA took at least 1 mulligan.",
        ]
    )
    stats = side_stats(log, "DIDIZADA", "that_bobby")
    assert stats["player"]["mulligans"] == 2
    assert stats["opponent"]["mulligans"] == 0


def test_an_empty_log_does_not_invent_numbers():
    stats = side_stats("", "DIDIZADA", "unknown")
    assert stats["player"]["prizes"] == 0
    assert stats["player"]["damage"] == 0
    assert stats["player"]["pokemon"] == []
    assert stats["first_knockout"] is None
    assert stats["coin_call"] is None
