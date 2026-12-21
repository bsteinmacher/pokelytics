import base64
import json
import shutil
from datetime import datetime, timezone
from pathlib import Path

from pokelytics.build_battle import detect
from pokelytics.build_battle_lists import lists_by_set, load_deck_lists
from pokelytics.db import connect, import_logs, list_runs, prerelease_info, save_prerelease
from pokelytics.names import card_key
from pokelytics.parser import parse_battle_file, parse_battle_text
from pokelytics.promos import Catalog, Promo, load_catalog
from pokelytics.sets import CardSet

FIXTURES = Path(__file__).parent / "fixtures"
RELEASED = datetime(2025, 10, 23, 17, tzinfo=timezone.utc)
PROMO_DAY = datetime(2025, 11, 13, 17, tzinfo=timezone.utc)

ME2 = CardSet("me2", "Phantasmal Flames", RELEASED, None)
ME6 = CardSet("me6", "Delta Reign", datetime(2026, 11, 5, 17, tzinfo=timezone.utc), "DLR")
DECKS = {
    "me2": ["Ceruledge", "Zacian", "Flygon", "Toxtricity"],
    "me6": ["Masquerain", "Magmortar", "Enamorus", "Kommo-o"],
}


def _catalog() -> Catalog:
    families = {
        "mebsp_14": "Charcadet",
        "me2_19": "Charcadet",
        "me2_20": "Charcadet",
        "mebsp_15": "Zacian",
        "me2_45": "Zacian",
        "me2_43": "Milcery",
        "me2_44": "Milcery",
        "mebsp_16": "Trapinch",
        "me2_51": "Trapinch",
        "me2_52": "Trapinch",
        "me2_53": "Trapinch",
        "mebsp_17": "Toxel",
        "me2_67": "Toxel",
        "me2_68": "Toxel",
        "me2_49": "Gligar",
        "me2_50": "Gligar",
    }
    promos = [
        Promo("mebsp_14", "Ceruledge", "Charcadet", PROMO_DAY),
        Promo("mebsp_15", "Zacian", "Zacian", PROMO_DAY),
        Promo("mebsp_16", "Flygon", "Trapinch", PROMO_DAY),
        Promo("mebsp_17", "Toxtricity", "Toxel", PROMO_DAY),
    ]
    return Catalog(families=families, promos=promos)


def _parsed(name: str):
    path = FIXTURES / name
    if name.endswith("_win.txt") or name.endswith("_loss.txt"):
        return parse_battle_file(path, "DIDIZADA")
    return parse_battle_text(path.read_text(encoding="utf-8"), "DIDIZADA")


def _detect(parsed, prizes=None):
    player, opponent = parsed.player_prizes, parsed.opponent_prizes
    if prizes is not None:
        player, opponent = prizes
    return detect(parsed.cards, player, opponent, _catalog(), DECKS, [ME2, ME6], lists_by_set())


def test_benlouis_is_flygon_against_zacian():
    found = _detect(_parsed("benlouis14.txt"))
    assert found == {"set_code": "me2", "player_deck": "Flygon", "opponent_deck": "Zacian"}


def test_dude4673_reaches_flygon_from_the_evolution_family():
    found = _detect(_parsed("2026-11-28_2358_vs-Dude4673_win.txt"))
    assert found == {"set_code": "me2", "player_deck": "Flygon", "opponent_deck": "Flygon"}


def test_pok_maln_opponent_is_ceruledge():
    found = _detect(_parsed("2026-11-29_0015_vs-Pok_Maln_loss.txt"))
    assert found == {"set_code": "me2", "player_deck": "Flygon", "opponent_deck": "Ceruledge"}


def test_ranked_logs_stay_unmarked():
    assert _detect(_parsed("2026-11-27_1818_vs-RolyPolySenpai_win.txt")) is None
    assert _detect(_parsed("2026-11-27_1826_vs-that_bobby_loss.txt")) is None


def test_five_prizes_is_not_build_and_battle():
    assert _detect(_parsed("benlouis14.txt"), prizes=(5, 0)) is None


def test_a_tied_family_does_not_pick_a_deck():
    from pokelytics.parser import SeenCard

    cards = [
        SeenCard("player", "me2", "51", "Trapinch", "pokemon"),
        SeenCard("player", "me2", "67", "Toxel", "pokemon"),
    ]
    cards += [SeenCard("player", "me2", str(number), "Card", "other") for number in range(1, 5)]
    found = detect(cards, 0, 0, _catalog(), DECKS, [ME2, ME6])
    assert found == {"set_code": "me2", "player_deck": None, "opponent_deck": None}


def test_table_strings_give_the_promo_name_family_and_date(tmp_path):
    _write_table(
        tmp_path / "card-database-mebsp_3_en_0.0.json",
        [
            "Flygon",
            "(Flygon_mebsp_16_std_RareHolo_SvHolo_Holo",
            "flygon sandy flapping",
            "130",
            "Vibrava",
            "2025-11-13T17:00:00.0000000Z",
            "mebsp_16",
            "Trapinch_2014",
            "SvHolo",
        ],
    )
    _write_table(
        tmp_path / "card-database-me2_0_en_0.0.json",
        [
            "2025-11-13T17:00:00.0000000Z",
            "me2_53",
            "Trapinch_2014",
            "Holo",
        ],
    )
    catalog = load_catalog(tmp_path, [ME2])
    assert catalog.families["mebsp_16"] == "Trapinch"
    assert catalog.families["me2_53"] == "Trapinch"
    promo = next(item for item in catalog.promos if item.code == "mebsp_16")
    assert promo.name == "Flygon"
    assert promo.family == "Trapinch"
    assert promo.released_at == PROMO_DAY

    _write_table(
        tmp_path / "card-database-me5_0_en_0.0.json",
        [
            "2026-07-16T17:00:00.0000000Z",
            "me5_62",
            "MAntique Armor Fossil_2007,Armor Fossil Shieldon_2007,Unidentified Fossil_2007",
            "2026-07-16T17:00:00.0000000Z",
            "me5_72",
            "Antique Armor Fossil_0000",
            "Bastiodon",
            "+Bastiodon_mebsp_85_std_RareHolo_SvHolo_Holo",
            "2026-07-16T17:00:00.0000000Z",
            "mebsp_85",
            "MAntique Armor Fossil_2006,Armor Fossil Shieldon_2006,Unidentified Fossil_2006",
        ],
    )
    fossil = load_catalog(
        tmp_path,
        [ME2, CardSet("me5", "Pitch Black", datetime(2026, 7, 16, 17, tzinfo=timezone.utc), None)],
    )
    assert fossil.families["me5_62"] == "Antique Armor Fossil"
    assert fossil.families["me5_72"] == "Antique Armor Fossil"
    bastiodon = next(item for item in fossil.promos if item.code == "mebsp_85")
    assert bastiodon.name == "Bastiodon"
    assert bastiodon.family == "Antique Armor Fossil"


    assert bastiodon.family == "Antique Armor Fossil"


def test_official_lists_cover_the_six_boxes():
    decks = load_deck_lists()
    assert len(decks) == 28
    paldea = [deck.name for deck in decks if deck.set_code == "sv2"]
    assert paldea == ["Baxcalibur", "Tinkaton", "Murkrow", "Pelipper"]
    baxcalibur = next(deck for deck in decks if deck.name == "Baxcalibur")
    promo = next(card for card in baxcalibur.cards if card.printed == "019")
    assert promo.set_code == "svbsp"
    assert promo.number == "19"
    totals = {}
    for deck in decks:
        totals[deck.name] = sum(card.count for card in deck.cards)
    assert totals["Bastiodon"] == 40
    assert totals["Masquerain"] == 39
    forest = next(
        card
        for deck in decks
        if deck.name == "Masquerain"
        for card in deck.cards
        if card.name == "Forest of Vitality"
    )
    assert forest.printed == "117/132"
    fighting = next(
        card
        for deck in decks
        if deck.name == "Kommo-o"
        for card in deck.cards
        if card.name == "Basic Fighting Energy"
    )
    assert fighting.set_code == "mee"
    assert fighting.number == "6"


def test_a_short_concede_still_names_bastiodon_against_miraidon():
    from pokelytics.parser import SeenCard

    cards = [
        SeenCard("player", "mee", "8", "Basic Metal Energy", "other"),
        SeenCard("player", "me5", "62", "Bastiodon", "other"),
        SeenCard("player", "me3", "81", "Poké Pad", "other"),
        SeenCard("player", "me4", "79", "Philippe", "other"),
        SeenCard("player", "me5", "60", "Skarmory", "other"),
        SeenCard("opponent", "me5", "2", "Grubbin", "pokemon"),
        SeenCard("opponent", "me5", "28", "Miraidon", "pokemon"),
    ]
    found = detect(cards, 0, 0, _catalog(), _pitch(), [ME2, _PITCH], lists_by_set())
    assert found == {"set_code": "me5", "player_deck": "Bastiodon", "opponent_deck": "Miraidon"}


def test_mega_evolution_staples_do_not_rename_a_ceruledge_game():
    from pokelytics.parser import SeenCard

    cards = [
        SeenCard("player", "me1", "119", "Lillie's Determination", "other"),
        SeenCard("player", "me1", "131", "Ultra Ball", "other"),
        SeenCard("player", "mee", "2", "Basic Fire Energy", "other"),
        SeenCard("player", "me2", "20", "Ceruledge", "other"),
        SeenCard("player", "rsv10-5", "82", "Energy Retrieval", "other"),
        SeenCard("player", "me2", "89", "Firebreather", "other"),
        SeenCard("opponent", "mee", "6", "Basic Fighting Energy", "other"),
        SeenCard("opponent", "me1", "119", "Lillie's Determination", "other"),
        SeenCard("opponent", "me1", "124", "Premium Power Pro", "other"),
        SeenCard("player", "me2", "19", "Charcadet", "pokemon"),
        SeenCard("opponent", "me2", "51", "Trapinch", "pokemon"),
        SeenCard("opponent", "me1", "116", "Fighting Gong", "other"),
        SeenCard("player", "rsv10-5", "84", "Hilda", "other"),
        SeenCard("player", "me2", "20", "Ceruledge used Infernal Slash", "other"),
        SeenCard("opponent", "me1", "125", "Rare Candy", "other"),
        SeenCard("opponent", "me2", "53", "Flygon", "pokemon"),
        SeenCard("opponent", "me2", "53", "Flygon used Cutting Wind", "other"),
        SeenCard("opponent", "me1", "124", "Premium Power Pro: 30 damage", "other"),
    ]
    decks = {
        "me1": ["Meganium", "Inteleon", "Alakazam", "Lunatone"],
        "me2": ["Ceruledge", "Zacian", "Flygon", "Toxtricity"],
    }
    mega = CardSet("me1", "Mega Evolution", datetime(2025, 9, 25, 17, tzinfo=timezone.utc), None)
    found = detect(cards, 1, 1, _catalog(), decks, [mega, ME2], lists_by_set())
    assert found == {"set_code": "me2", "player_deck": "Ceruledge", "opponent_deck": "Flygon"}


def test_a_fossil_line_without_the_promo_is_bastiodon():
    from pokelytics.parser import SeenCard

    cards = [
        SeenCard("player", "me5", "2", "Grubbin", "pokemon"),
        SeenCard("opponent", "me5", "60", "Skarmory", "pokemon"),
        SeenCard("opponent", "me5", "72", "Antique Armor Fossil", "other"),
    ]
    found = detect(cards, 0, 0, _catalog(), _pitch(), [ME2, _PITCH], lists_by_set())
    assert found == {"set_code": "me5", "player_deck": "Miraidon", "opponent_deck": "Bastiodon"}


def test_a_long_match_does_not_become_build_and_battle_from_one_shared_card():
    from pokelytics.parser import SeenCard

    cards = [SeenCard("opponent", "me5", "84", "Voltaic Lightning Energy", "energy")]
    cards += [
        SeenCard("opponent", "me6", str(number), "Other", "pokemon")
        for number in range(1, 8)
    ]
    assert detect(cards, 2, 1, _catalog(), _pitch(), [ME2, _PITCH], lists_by_set()) is None
    from pokelytics.parser import SeenCard

    cards = [
        SeenCard("player", "me5", "2", "Grubbin", "pokemon"),
        SeenCard("opponent", "me5", "78", "Gwynn", "other"),
    ]
    found = detect(cards, 0, 0, _catalog(), _pitch(), [ME2, _PITCH], lists_by_set())
    assert found["opponent_deck"] == "Dhelmise"


def test_cards_shared_by_every_deck_do_not_name_one():
    from pokelytics.parser import SeenCard

    cards = [
        SeenCard("player", "me5", "2", "Grubbin", "pokemon"),
        SeenCard("opponent", "sv9", "146", "Brock's Scouting", "other"),
        SeenCard("opponent", "me1", "119", "Lillie's Determination", "other"),
        SeenCard("opponent", "asc", "213", "Ultra Ball", "other"),
        SeenCard("opponent", "por", "81", "Poké Pad", "other"),
        SeenCard("opponent", "mee", "5", "Basic Psychic Energy", "energy"),
    ]
    found = detect(cards, 0, 0, _catalog(), _pitch(), [ME2, _PITCH], lists_by_set())
    assert found["player_deck"] == "Miraidon"
    assert found["opponent_deck"] is None


def test_paldea_lines_name_baxcalibur_and_pelipper():
    from pokelytics.parser import SeenCard

    released = datetime(2023, 6, 8, 17, tzinfo=timezone.utc)
    paldea = CardSet("sv2", "Paldea Evolved", released, "PAL")
    catalog = Catalog(
        families={"sv2_58": "Frigibax", "svbsp_19": "Frigibax", "svbsp_22": "Wingull"},
        promos=[
            Promo("svbsp_19", "Baxcalibur", "Frigibax", released),
            Promo("svbsp_22", "Pelipper", "Wingull", released),
        ],
    )
    cards = [
        SeenCard("player", "sv2", "58", "Frigibax", "pokemon"),
        SeenCard("player", "sv2", "59", "Arctibax", "pokemon"),
        SeenCard("opponent", "svbsp", "22", "Pelipper", "pokemon"),
    ]
    found = detect(
        cards,
        0,
        0,
        catalog,
        {"sv2": ["Baxcalibur", "Tinkaton", "Murkrow", "Pelipper"]},
        [paldea],
        lists_by_set(),
    )
    assert found == {"set_code": "sv2", "player_deck": "Baxcalibur", "opponent_deck": "Pelipper"}


def test_the_log_energy_name_matches_the_printed_list():
    assert card_key("Voltaic Lightning Energy") == card_key("Voltaic Energy")
    assert card_key("Voltaic {L} Energy") == card_key("Voltaic Energy")
    assert card_key("Basic Lightning Energy") != card_key("Basic Metal Energy")


def test_seed_fills_blank_names_and_keeps_a_custom_name(tmp_path):
    path = tmp_path / "pokelytics.sqlite"
    conn = connect(path)
    info = prerelease_info(conn, "me5")
    assert [item["name"] for item in info["decks"]] == ["Miraidon", "Slowbro", "Dhelmise", "Bastiodon"]
    dhelmise = next(item for item in info["lists"] if item["name"] == "Dhelmise")
    assert any(card["name"] == "Gwynn" for card in dhelmise["cards"])
    save_prerelease(conn, "me6", ["Masquerain", "Magmortar", "Enamorous", "Kommo-o"], True)
    save_prerelease(conn, "me1", ["One", "Two", "Three", "Four"], True)
    again = connect(path)
    assert [item["name"] for item in prerelease_info(again, "me6")["decks"]][2] == "Enamorus"
    assert [item["name"] for item in prerelease_info(again, "me1")["decks"]] == [
        "One",
        "Two",
        "Three",
        "Four",
    ]


def _pitch():
    return {"me5": ["Miraidon", "Slowbro", "Dhelmise", "Bastiodon"]}


_PITCH = CardSet("me5", "Pitch Black", datetime(2026, 7, 16, 17, tzinfo=timezone.utc), None)


def test_a_ranked_screen_keeps_a_build_and_battle_match_in_the_run(tmp_path):
    import hashlib

    from pokelytics.db import create_manual_match, create_run

    logs = tmp_path / "matches"
    logs.mkdir()
    source = FIXTURES / "2026-11-28_2358_vs-Dude4673_win.txt"
    dest = logs / source.name
    shutil.copy(source, dest)
    digest = hashlib.sha256(dest.read_bytes()).hexdigest()
    (tmp_path / "modes.csv").write_text(
        f"timestamp,mode,sha256\n2026-11-28 23:59:00,ranked,{digest}\n",
        encoding="utf-8",
    )
    conn = connect(tmp_path / "pokelytics.sqlite")
    save_prerelease(conn, "me2", DECKS["me2"], True)
    run = create_run(conn, "me2", "Flygon")
    create_manual_match(
        conn,
        played_at="2026-11-28T22:00:00",
        result="win",
        opponent="Earlier",
        mode="prerelease",
        set_code="me2",
        prerelease_set="me2",
        run_id=run["id"],
    )
    import_logs(conn, tmp_path, "DIDIZADA", [ME2, ME6], _catalog())
    row = conn.execute(
        "SELECT mode, screen_mode, run_id, rank_delta FROM matches WHERE opponent = 'Dude4673'"
    ).fetchone()
    assert (row["mode"], row["screen_mode"], row["run_id"], row["rank_delta"]) == (
        "prerelease",
        "ranked",
        run["id"],
        None,
    )
    seated = conn.execute(
        "SELECT COUNT(*) AS games FROM matches WHERE run_id = ?",
        (run["id"],),
    ).fetchone()
    assert seated["games"] == 2


def test_a_ranked_screen_with_a_rank_change_beats_build_and_battle_cards(tmp_path):
    import hashlib

    logs = tmp_path / "matches"
    logs.mkdir()
    source = FIXTURES / "2026-11-28_2358_vs-Dude4673_win.txt"
    dest = logs / source.name
    shutil.copy(source, dest)
    digest = hashlib.sha256(dest.read_bytes()).hexdigest()
    (tmp_path / "modes.csv").write_text(
        f"timestamp,mode,sha256\n2026-11-28 23:59:00,ranked,{digest}\n",
        encoding="utf-8",
    )
    (tmp_path / "rank.csv").write_text(
        "timestamp,league,points\n"
        "2026-11-28 20:00:00,Master League,1430\n"
        "2026-11-28 23:59:10,Master League,1443\n",
        encoding="utf-8",
    )
    conn = connect(tmp_path / "pokelytics.sqlite")
    save_prerelease(conn, "me2", DECKS["me2"], True)
    import_logs(conn, tmp_path, "DIDIZADA", [ME2, ME6], _catalog())
    row = conn.execute("SELECT mode, screen_mode, run_id, rank_delta FROM matches").fetchone()
    assert (row["mode"], row["screen_mode"], row["run_id"], row["rank_delta"]) == (
        "ranked",
        "ranked",
        None,
        13,
    )


def test_a_casual_screen_keeps_build_and_battle_cards_out_of_the_run(tmp_path):
    import hashlib

    logs = tmp_path / "matches"
    logs.mkdir()
    source = FIXTURES / "2026-11-28_2358_vs-Dude4673_win.txt"
    dest = logs / source.name
    shutil.copy(source, dest)
    digest = hashlib.sha256(dest.read_bytes()).hexdigest()
    (tmp_path / "modes.csv").write_text(
        f"timestamp,mode,sha256\n2026-11-28 23:59:00,casual,{digest}\n",
        encoding="utf-8",
    )
    conn = connect(tmp_path / "pokelytics.sqlite")
    save_prerelease(conn, "me2", DECKS["me2"], True)
    import_logs(conn, tmp_path, "DIDIZADA", [ME2, ME6], _catalog())
    row = conn.execute("SELECT mode, screen_mode, run_id, rank_delta FROM matches").fetchone()
    assert (row["mode"], row["screen_mode"], row["run_id"], row["rank_delta"]) == (
        "casual",
        "casual",
        None,
        None,
    )


def test_import_marks_the_match_and_keeps_an_override(tmp_path):
    logs = tmp_path / "matches"
    logs.mkdir()
    shutil.copy(FIXTURES / "2026-11-28_2358_vs-Dude4673_win.txt", logs)
    conn = connect(tmp_path / "pokelytics.sqlite")
    save_prerelease(conn, "me2", DECKS["me2"], True)
    added = import_logs(conn, tmp_path, "DIDIZADA", [ME2, ME6], _catalog())
    assert added == 1
    row = conn.execute("SELECT * FROM matches").fetchone()
    assert row["mode"] == "prerelease"
    assert row["prerelease_set"] == "me2"
    assert row["prerelease_deck"] == "Flygon"
    assert row["opponent_deck"] == "Flygon"
    assert row["mode_override"] is None
    runs = list_runs(conn, "me2")
    assert len(runs) == 1
    assert runs[0]["deck_name"] == "Flygon"
    assert runs[0]["games"] == 1

    conn.execute(
        "UPDATE matches SET mode_override = 'ranked', prerelease_deck = 'Zacian' WHERE id = ?",
        (row["id"],),
    )
    conn.commit()
    assert import_logs(conn, tmp_path, "DIDIZADA", [ME2, ME6], _catalog()) == 0
    again = conn.execute("SELECT * FROM matches WHERE id = ?", (row["id"],)).fetchone()
    assert again["mode_override"] == "ranked"
    assert again["prerelease_deck"] == "Zacian"
    assert again["run_id"] == row["run_id"]


def _write_table(path: Path, strings: list[str]) -> None:
    raw = b"\x00".join(item.encode() for item in strings)
    payload = {"keys": {"table": {"contentBinary": base64.b64encode(raw).decode()}}}
    path.write_text(json.dumps(payload), encoding="utf-8")
