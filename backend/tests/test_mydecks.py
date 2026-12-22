from pokelytics.db import connect, update_match
from pokelytics.mydecks import link_my_decks, list_my_decks, parse_deck_export, save_my_deck

EXPORT = """
Pokémon: 2
3 Iron Thorns ex TWM 77
1 Iron Thorns ex TWM 196

Trainer: 22
2 Crispin SCR 164
4 Crushing Hammer POR 71
2 Boss's Orders PAL 248

Energy: 4
4 Voltaic {L} Energy PBL 84
4 Basic {R} Energy Energy 19
4 Basic {L} Energy Energy 21
3 Mist Energy TEF 161

Total Cards: 60
"""

OTHER = """
Pokémon: 1
4 Dreepy TWM 128
4 Drakloak TWM 129
2 Dragapult ex TWM 130

Trainer: 1
4 Ultra Ball SVI 196
2 Boss's Orders PAL 248

Energy: 1
8 Basic {R} Energy Energy 19
"""


def test_the_export_uses_the_lines_and_keeps_energy_symbols():
    parsed = parse_deck_export(EXPORT)
    assert parsed.total == 27
    assert parsed.warning == "total"
    voltaic = next(card for card in parsed.cards if card["name"] == "Voltaic {L} Energy")
    assert voltaic["set_code"] == "PBL"
    assert voltaic["number"] == "84"
    assert voltaic["section"] == "energy"
    basic = next(card for card in parsed.cards if "{R}" in card["name"])
    assert basic["set_code"] == "Energy"
    assert basic["count"] == 4
    assert parsed.cards[0]["count"] == 3


LOPUNNY = """
Pokémon: 10
1 Mega Lopunny ex PFL 115
1 Dudunsparce ex JTG 178
1 Mega Froslass ex ASC 265
2 Fan Rotom ASC 250
2 Buneary PFL 83
1 Mega Lopunny ex PFL 128
4 Dunsparce JTG 120
1 Mega Froslass ex ASC 275
3 Dudunsparce TEF 129
2 Snorunt ASC 227
Trainer: 12
3 Battle Cage PFL 116
4 Ultra Ball ASC 264
3 Boss's Orders ASC 256
4 Wally's Compassion MEG 176
2 Air Balloon MEG 166
4 Buddy-Buddy Poffin MEG 167
1 Hilda WHT 171
1 Hero's Cape TEF 152
4 Poké Pad POR 113
3 Pokégear 3.0 UNB 233
4 Lillie's Determination MEG 184
2 Hilda WHT 164
Energy: 2
4 Mist Energy TEF 161
3 Bubbly {W} Energy DLR 132
Total Cards: 60
"""


def test_a_set_code_that_starts_with_a_number_stays_in_the_list():
    text = """
Pokémon: 2
2 Mega Starmie ex POR 21
3 Mew ex 30C 66

Trainer: 2
4 Pokégear 3.0 UNB 233
1 Unfair Stamp TWM 165 ACE SPEC

Energy: 1
6 Basic {W} Energy MEE 11

Total Cards: 60
"""
    parsed = parse_deck_export(text)
    mew = next(card for card in parsed.cards if card["name"] == "Mew ex")
    assert mew["set_code"] == "30C"
    assert mew["count"] == 3
    stamp = next(card for card in parsed.cards if card["name"] == "Unfair Stamp")
    assert stamp["set_code"] == "TWM"
    gear = next(card for card in parsed.cards if card["name"] == "Pokégear 3.0")
    assert gear["set_code"] == "UNB"
    assert parsed.total == 16
    assert parsed.stated == 60
    assert parsed.warning == "total"


def test_a_game_export_with_trailing_junk_still_counts_sixty():
    parsed = parse_deck_export(LOPUNNY + "\0吾")
    assert parsed.total == 60
    assert parsed.warning is None
    assert parsed.cards[0]["name"] == "Mega Lopunny ex"
    bubbly = next(card for card in parsed.cards if "Bubbly" in card["name"])
    assert bubbly["set_code"] == "DLR"
    assert bubbly["count"] == 3


def test_an_imported_list_takes_the_limitless_pair_name(tmp_path):
    conn = connect(tmp_path / "pokelytics.sqlite")
    _archetype(conn, "mega-lopunny-ex", "Mega Lopunny", 24)
    _archetype(conn, "mega-froslass-ex", "Mega Froslass", 26)
    _archetype(conn, "mega-froslass-dudunsparce", "Froslass Dudunsparce", 19)
    _archetype(conn, "lopunny-dudunsparce", "Lopunny Dudunsparce", 371)
    saved = save_my_deck(conn, "", LOPUNNY)
    assert saved["name"] == "Lopunny Dudunsparce"
    assert saved["archetype"] == "lopunny-dudunsparce"


FESTIVAL = """
Pokémon: 9
2 Seaking PRE 21
1 Goldeen PRE 20
3 Applin SCR 12
1 Shaymin DRI 185
1 Psyduck ASC 226
4 Grookey TWM 14
1 Goldeen TWM 44
4 Thwackey PR-SV 115
3 Dipplin TWM 170

Trainer: 14
1 Ultra Ball ASC 264
4 Festival Grounds TWM 149

Energy: 2
2 Growing {G} Energy DLR 133
3 Basic {G} Energy EVO 91

Total Cards: 60
"""


def test_a_hyphenated_promo_code_stays_and_the_variant_name_wins(tmp_path):
    conn = connect(tmp_path / "pokelytics.sqlite")
    _archetype(conn, "festival-lead", "Festival Lead", 367)
    _archetype(conn, "seaking-pre", "Seaking Festival Lead", 97)
    saved = save_my_deck(conn, "", FESTIVAL + "\0吾")
    thwackey = next(card for card in saved["cards"] if card["name"] == "Thwackey")
    assert thwackey["set_code"] == "PR-SV"
    assert thwackey["count"] == 4
    assert saved["total"] == 30
    assert saved["name"] == "Festival Lead"
    assert saved["archetype"] == "festival-lead"


def test_seaking_festival_lead_is_the_list_without_applin(tmp_path):
    conn = connect(tmp_path / "pokelytics.sqlite")
    _archetype(conn, "festival-lead", "Festival Lead", 367)
    _archetype(conn, "seaking-pre", "Seaking Festival Lead", 97)
    text = """
Pokémon: 2
4 Seaking PRE 21
4 Goldeen PRE 20

Trainer: 1
4 Festival Grounds TWM 149

Energy: 1
4 Basic {G} Energy EVO 91
"""
    saved = save_my_deck(conn, "", text)
    assert saved["name"] == "Seaking Festival Lead"


def test_a_match_links_to_the_deck_it_played_and_a_manual_choice_stays(tmp_path):
    conn = connect(tmp_path / "pokelytics.sqlite")
    _match(conn, 1, "win", ["Iron Thorns ex", "Crispin", "Crushing Hammer", "Boss's Orders", "Voltaic {L} Energy"])
    _match(conn, 2, "loss", ["Dreepy", "Drakloak", "Dragapult ex", "Ultra Ball"])
    thorns = save_my_deck(conn, "Thorns", EXPORT)
    dragapult = save_my_deck(conn, "Dragapult", OTHER)
    rows = {
        row["id"]: row["my_deck_id"]
        for row in conn.execute("SELECT id, my_deck_id FROM matches")
    }
    assert rows[1] == thorns["id"]
    listed = next(row for row in list_my_decks(conn) if row["id"] == thorns["id"])
    assert listed["cards"] == 27
    assert rows[2] == dragapult["id"]
    thorns_card = next(card for card in thorns["card_stats"] if card["name"] == "Iron Thorns ex")
    update_match(conn, 1, my_deck=dragapult["id"])
    save_my_deck(conn, "Thorns", EXPORT, deck_id=thorns["id"])
    kept = conn.execute("SELECT my_deck_id, my_deck_override FROM matches WHERE id = 1").fetchone()
    assert kept["my_deck_override"] == dragapult["id"]
    detail = save_my_deck(conn, "Dragapult", OTHER, deck_id=dragapult["id"])
    dreepy = next(card for card in detail["card_stats"] if card["name"] == "Dreepy")
    assert dreepy["matches"] == 1
    assert dreepy["win_rate_seen"] == 0.0
    assert dreepy["win_rate_hidden"] == 100.0
    assert thorns_card["matches"] == 1
    assert thorns_card["win_rate_seen"] == 100.0


def test_a_second_automatic_list_gets_its_own_name(tmp_path):
    conn = connect(tmp_path / "pokelytics.sqlite")
    _archetype(conn, "iron-thorns-ex", "Iron Thorns", 100)
    first = save_my_deck(conn, "", EXPORT)
    second = save_my_deck(conn, "", EXPORT)
    named = save_my_deck(conn, "Iron Thorns", EXPORT)
    assert first["name"] == "Iron Thorns"
    assert first["archetype"] == "iron-thorns-ex"
    assert second["name"] == "Iron Thorns 2"
    assert second["archetype"] == "iron-thorns-ex"
    assert named["name"] == "Iron Thorns"


def test_a_newer_variation_does_not_take_the_older_lists_matches(tmp_path):
    conn = connect(tmp_path / "pokelytics.sqlite")
    _archetype(conn, "iron-thorns-ex", "Iron Thorns", 100)
    seen = ["Iron Thorns ex", "Crispin", "Crushing Hammer", "Boss's Orders", "Voltaic {L} Energy", "Future Booster Energy Capsule"]
    _match(conn, 1, "win", seen)
    _match(conn, 2, "loss", seen)
    conn.execute("UPDATE matches SET mode = 'casual' WHERE id = 2")
    conn.commit()
    first = save_my_deck(conn, "", EXPORT)
    variation = EXPORT.replace(
        "4 Crushing Hammer POR 71",
        "4 Crushing Hammer POR 71\n2 Future Booster Energy Capsule TEF 149",
    )
    second = save_my_deck(conn, "Iron Thorns teste", variation)
    linked = {
        row["id"]: row["my_deck_id"]
        for row in conn.execute("SELECT id, my_deck_id FROM matches")
    }
    assert linked[1] == first["id"]
    assert linked[2] == first["id"]
    ranked = {row["id"]: row for row in list_my_decks(conn, None, "ranked")}
    assert ranked[first["id"]]["games"] == 1
    assert ranked[first["id"]]["wins"] == 1
    assert ranked[second["id"]]["games"] == 0
    update_match(conn, 1, my_deck=second["id"])
    save_my_deck(conn, "", EXPORT, deck_id=first["id"])
    kept = conn.execute("SELECT my_deck_id, my_deck_override FROM matches WHERE id = 1").fetchone()
    assert kept["my_deck_id"] == first["id"]
    assert kept["my_deck_override"] == second["id"]
    chosen = {row["id"]: row for row in list_my_decks(conn, None, "ranked")}
    assert chosen[first["id"]]["games"] == 0
    assert chosen[second["id"]]["games"] == 1


LUCARIO = """
Pokémon: 6
3 Mega Lucario ex MEG 77
3 Riolu MEG 76
2 Makuhita MEG 80
2 Hariyama MEG 81
3 Solrock MEG 90
1 Meowth ex POR 12

Trainer: 6
4 Ultra Ball SVI 196
4 Poké Pad POR 113
4 Lillie's Determination MEG 184
2 Boss's Orders PAL 248
1 Unfair Stamp TWM 165
1 Judge SVI 176

Energy: 1
8 Basic {F} Energy Energy 6
"""

DRAGAPULT_LOG = """
DIDIZADA's Turn
Rival's Turn
DIDIZADA played (sv6-5_72) Munkidori to the Active Spot.
DIDIZADA played (me2-5_247) Dreepy to the Bench.
DIDIZADA played (sv6-5_84) Fezandipiti ex to the Bench.
DIDIZADA evolved (me2-5_247) Dreepy to (me2-5_248) Drakloak on the Bench.
DIDIZADA played (sv8-5_79) Dunsparce to the Bench.
DIDIZADA evolved (me2-5_248) Drakloak to (sv8-5_165) Dragapult ex on the Bench.
DIDIZADA played (me2-5_264) Ultra Ball.
DIDIZADA played (me3_113) Poké Pad.
DIDIZADA played (me1_184) Lillie's Determination.
DIDIZADA played (sv2_248) Boss's Orders.
DIDIZADA played (sv6_165) Unfair Stamp.
Rival played (svbsp_189) N's Zorua to the Active Spot.
Opponent conceded. DIDIZADA wins.
"""


def test_staple_trainers_do_not_link_a_saved_list(tmp_path):
    conn = connect(tmp_path / "pokelytics.sqlite")
    save_my_deck(conn, "Lucario Hariyama", LUCARIO, archetype="lucario-hariyama")
    _match(conn, 1, "win", ["Ultra Ball", "Poké Pad", "Unfair Stamp", "Boss's Orders", "Lillie's Determination"])
    row = conn.execute("SELECT my_deck_id FROM matches WHERE id = 1").fetchone()
    assert row["my_deck_id"] is None


def test_an_unsaved_dragapult_game_is_not_labeled_as_lucario(tmp_path):
    conn = connect(tmp_path / "pokelytics.sqlite")
    conn.execute(
        "INSERT INTO sets (code, name, released_at, limitless_code) VALUES ('me6', 'Delta Reign', '2026-11-05T17:00:00+00:00', 'DLR')"
    )
    _archetype(conn, "lucario-hariyama", "Lucario Hariyama", 254)
    _archetype(conn, "dragapult-ex", "Dragapult", 1697)
    _archetype(conn, "dragapult-dudunsparce", "Dragapult Dudunsparce", 382)
    save_my_deck(conn, "Lucario Hariyama", LUCARIO, archetype="lucario-hariyama")
    conn.execute(
        """
        INSERT INTO matches (
            id, source_file, played_at, opponent, result, reason,
            player_mulligans, opponent_mulligans, turns, player_prizes, opponent_prizes,
            mode, set_code, player_deck, battle_log
        ) VALUES (
            1, 'dragapult.txt', '2026-12-22T03:08:00', 'Rival', 'win', 'concede',
            0, 0, 4, 3, 0, 'ranked', 'me6', 'lucario-hariyama', ?
        )
        """,
        (DRAGAPULT_LOG,),
    )
    conn.executemany(
        """
        INSERT INTO cards_seen (match_id, owner, set_code, number, name, kind)
        VALUES (1, 'player', 'twm', ?, ?, 'other')
        """,
        [
            (str(index), name)
            for index, name in enumerate(
                [
                    "Munkidori",
                    "Dreepy",
                    "Fezandipiti ex",
                    "Drakloak",
                    "Dunsparce",
                    "Dragapult ex",
                    "Ultra Ball",
                    "Poké Pad",
                    "Lillie's Determination",
                    "Boss's Orders",
                    "Unfair Stamp",
                    "Meowth ex",
                ],
                start=1,
            )
        ],
    )
    conn.commit()
    link_my_decks(conn)
    row = conn.execute("SELECT my_deck_id, player_deck FROM matches WHERE id = 1").fetchone()
    assert row["my_deck_id"] is None
    assert row["player_deck"] == "dragapult-ex"


def test_a_ranked_match_takes_the_saved_list_before_the_limitless_name(tmp_path):
    conn = connect(tmp_path / "pokelytics.sqlite")
    _archetype(conn, "mega-lopunny-ex", "Mega Lopunny", 24)
    _archetype(conn, "lopunny-dudunsparce", "Lopunny Dudunsparce", 371)
    _match(conn, 1, "win", ["Mega Lopunny ex"])
    _match(conn, 2, "loss", ["Dragapult ex"])
    _match(conn, 3, "win", ["Mega Lopunny ex", "Buneary"])
    conn.execute(
        """
        UPDATE matches
        SET player_deck = CASE id WHEN 2 THEN 'dragapult' ELSE 'mega-lopunny-ex' END,
            player_deck_override = CASE id WHEN 3 THEN 'ceruledge' ELSE NULL END
        """
    )
    conn.commit()
    saved = save_my_deck(conn, "", LOPUNNY)
    rows = {
        row["id"]: row
        for row in conn.execute(
            "SELECT id, my_deck_id, player_deck, player_deck_override FROM matches"
        )
    }
    assert rows[1]["my_deck_id"] == saved["id"]
    assert rows[1]["player_deck"] == "lopunny-dudunsparce"
    assert rows[2]["my_deck_id"] is None
    assert rows[2]["player_deck"] == "dragapult"
    assert rows[3]["player_deck"] == "mega-lopunny-ex"
    assert rows[3]["player_deck_override"] == "ceruledge"


def _archetype(conn, slug: str, name: str, count: int) -> None:
    conn.execute(
        """
        INSERT INTO archetypes (limitless_code, slug, name, share, win_rate, count, fetched_at)
        VALUES ('DLR', ?, ?, 1.0, 50.0, ?, '2026-12-03T00:00:00+00:00')
        """,
        (slug, name, count),
    )
    conn.commit()


def _match(conn, match_id: int, result: str, names: list[str]) -> None:
    conn.execute(
        """
        INSERT INTO matches (
            id, source_file, played_at, opponent, result, reason,
            player_mulligans, opponent_mulligans, turns, player_prizes, opponent_prizes,
            mode, battle_log
        ) VALUES (?, ?, '2026-12-03T12:00:00', 'Rival', ?, 'prize_out', 0, 0, 6, 6, 2, 'ranked', 'log')
        """,
        (match_id, f"{match_id}.txt", result),
    )
    conn.executemany(
        """
        INSERT INTO cards_seen (match_id, owner, set_code, number, name, kind)
        VALUES (?, 'player', 'twm', ?, ?, 'pokemon')
        """,
        [(match_id, str(index), name) for index, name in enumerate(names, start=1)],
    )
    conn.commit()
