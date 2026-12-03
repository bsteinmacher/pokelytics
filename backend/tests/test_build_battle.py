import base64
import json
import shutil
from datetime import datetime, timezone
from pathlib import Path

from pokelytics.build_battle import detect
from pokelytics.db import connect, import_logs, list_runs, save_prerelease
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
    return detect(parsed.cards, player, opponent, _catalog(), DECKS, [ME2, ME6])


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
