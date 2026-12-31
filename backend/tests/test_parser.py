from pathlib import Path

from pokelytics.parser import battle_identity, parse_battle_file, parse_battle_text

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


def test_you_conceded_counts_as_a_concede():
    match = parse_battle_text("You conceded. FogelHiii wins.\n", "DIDIZADA")
    assert match.reason == "concede"
    assert match.result == "loss"


def test_taking_every_prize_is_not_the_same_as_taking_one():
    match = parse_battle_text(
        "DIDIZADA took a Prize card.\nAll Prize cards taken. DIDIZADA wins.\n",
        "DIDIZADA",
    )
    assert match.reason == "prize_out"
    assert match.result == "win"


def test_inactivity_is_not_read_as_prizes():
    match = parse_battle_text(
        "DIDIZADA took 2 Prize cards.\nOpponent was inactive for too long. DIDIZADA wins.\n",
        "DIDIZADA",
    )
    assert match.reason == "timeout"
    assert match.result == "win"


def test_running_out_of_cards_is_a_win_or_a_loss():
    loss = parse_battle_text("Your deck ran out of cards. Kycm911 wins.\n", "DIDIZADA")
    assert loss.reason == "deck_out"
    assert loss.result == "loss"
    win = parse_battle_text("Opponent's deck ran out of cards. DIDIZADA wins.\n", "DIDIZADA")
    assert win.reason == "deck_out"
    assert win.result == "win"


def test_no_benched_pokemon_for_backup_is_the_same_ending():
    win = parse_battle_text("No Benched Pokémon for backup. DIDIZADA wins.\n", "DIDIZADA")
    assert win.reason == "no_bench"
    assert win.result == "win"
    loss = parse_battle_text("Knocked Out with no Benched Pokémon. Kycm911 wins.\n", "DIDIZADA")
    assert loss.reason == "no_bench"
    assert loss.result == "loss"
    switch = parse_battle_text(
        "Opponent chose Switch your Active Pokémon with 1 of your Benched Pokémon.\nDIDIZADA wins.\n",
        "DIDIZADA",
    )
    assert switch.reason == "unknown"


def test_battle_identity_ignores_accents_bullets_and_lost_characters():
    clean = "   • (me1_167) Buddy-Buddy Poffin\nDIDIZADA played Pokémon.\n"
    garbled = "   . (me1_167) Buddy-Buddy Poffin\nDIDIZADA played Pok\ufffdmon.\n"
    plain = "   . (me1_167) Buddy-Buddy Poffin\nDIDIZADA played Pokmon.\n"
    assert battle_identity(clean) == battle_identity(garbled) == battle_identity(plain)
    assert battle_identity(clean) == ". Buddy-Buddy Poffin DIDIZADA played Pokmon."


def test_battle_identity_ignores_card_codes_and_escaped_marks():
    coded = "DIDIZADA played (sv2_58) Frigibax to the Active Spot.\n"
    plain = "DIDIZADA played Frigibax to the Active Spot.\n"
    escaped = "   \\u2022 Frigibax\nFaQxxx's Paldean Tauros used Raging Horns on DIDIZADA\\u2019s Frigibax.\n"
    marked = "   • Frigibax\nFaQxxx's Paldean Tauros used Raging Horns on DIDIZADA's Frigibax.\n"
    assert battle_identity(coded) == battle_identity(plain)
    assert battle_identity(escaped) == battle_identity(marked)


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
