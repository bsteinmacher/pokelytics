from urllib.error import URLError

from pokelytics.art import CardPrint, _icon_name, art_file, battle_promo, best_print, choose_print, parse_prints
from pokelytics.db import connect

HTML = """
<table>
<tr data-hover="https://limitlesstcg.nyc3.cdn.digitaloceanspaces.com/tpci/PFL/PFL_053_R_EN_XS.png"><td>PFL</td><td>53</td><td>Flygon</td><td>Stage 2</td><td>Rare</td></tr>
<tr data-hover="https://limitlesstcg.nyc3.cdn.digitaloceanspaces.com/tpci/SSP/SSP_222_R_EN_XS.png"><td>SSP</td><td>222</td><td>Flygon ex</td><td>Stage 2</td><td>Ultra Rare</td></tr>
<tr data-hover="https://limitlesstcg.nyc3.cdn.digitaloceanspaces.com/tpci/PFL/PFL_101_R_EN_XS.png"><td>PFL</td><td>101</td><td>Flygon</td><td>Stage 2</td><td>Art Rare</td></tr>
<tr data-hover="https://limitlesstcg.nyc3.cdn.digitaloceanspaces.com/tpci/MEW/MEW_001_R_EN_XS.png"><td>MEW</td><td>1</td><td>Flygon ex</td><td>Stage 2</td><td>Special Illustration Rare</td></tr>
</table>
"""


class _Body:
    def __init__(self, payload: bytes) -> None:
        self.payload = payload

    def read(self) -> bytes:
        return self.payload

    def __enter__(self):
        return self

    def __exit__(self, *args) -> bool:
        return False


def test_the_rarest_print_of_the_named_card_wins():
    prints = parse_prints(HTML)
    chosen = best_print(prints, "Flygon")
    assert chosen is not None
    assert chosen.set_code == "PFL"
    assert chosen.number == "101"
    assert chosen.rarity == "Art Rare"
    ex = best_print(prints, "Flygon ex")
    assert ex is not None
    assert ex.rarity == "Special Illustration Rare"


def _table(*rows: tuple[str, str, str, str]) -> str:
    body = []
    for set_code, number, name, rarity in rows:
        body.append(
            f'<tr data-hover="https://example.test/{set_code}.png">'
            f"<td>{set_code}</td><td>{number}</td><td>{name}</td><td>Stage 2</td><td>{rarity}</td></tr>"
        )
    return "<table>" + "".join(body) + "</table>"


def test_ogerpon_picks_the_teal_mask_ultra_rare_ahead_of_other_masks():
    prints = parse_prints(
        _table(
            ("TWM", "25", "Teal Mask Ogerpon ex", "Double Rare"),
            ("TWM", "190", "Teal Mask Ogerpon ex", "Ultra Rare"),
            ("TWM", "199", "Cornerstone Mask Ogerpon ex", "Ultra Rare"),
        )
    )
    chosen = best_print(prints, "Ogerpon")
    assert chosen is not None
    assert chosen.name == "Teal Mask Ogerpon ex"
    assert chosen.number == "190"
    cornerstone = best_print(prints, "Ogerpon Cornerstone")
    assert cornerstone is not None
    assert cornerstone.name == "Cornerstone Mask Ogerpon ex"
    assert cornerstone.number == "199"


def test_a_mega_form_with_a_letter_searches_as_mega_first():
    assert _icon_name("charizard-mega-x") == "Mega Charizard X"
    assert _icon_name("charizard-mega-y") == "Mega Charizard Y"
    assert _icon_name("venusaur-mega") == "Mega Venusaur"
    prints = parse_prints(
        _table(
            ("PFL", "13", "Mega Charizard X ex", "Double Rare"),
            ("PFL", "109", "Mega Charizard X ex", "Ultra Rare"),
        )
    )
    chosen = best_print(prints, _icon_name("charizard-mega-x"))
    assert chosen is not None
    assert chosen.number == "109"


def test_mew_does_not_take_mewtwo():
    prints = parse_prints(
        _table(
            ("MEW", "1", "Mewtwo", "Ultra Rare"),
            ("MEW", "2", "Mew ex", "Ultra Rare"),
        )
    )
    chosen = best_print(prints, "Mew")
    assert chosen is not None
    assert chosen.name == "Mew ex"
    assert best_print(parse_prints(_table(("MEW", "1", "Mewtwo", "Ultra Rare"))), "Mew") is None


def test_a_plain_card_gives_way_to_the_full_art_ex():
    prints = [
        CardPrint("TEF", "62", "Iron Thorns", "Rare", ""),
        CardPrint("TWM", "196", "Iron Thorns ex", "Ultra Rare", ""),
    ]
    chosen = best_print(prints, "Iron Thorns")
    assert chosen is not None
    assert chosen.number == "196"


def test_a_build_battle_deck_uses_its_promo_print():
    tinkaton = battle_promo("Tinkaton")
    assert tinkaton is not None
    assert tinkaton.set_code == "SVP"
    assert tinkaton.number == "20"
    assert tinkaton.name == "Tinkaton"
    miraidon = battle_promo("Miraidon")
    assert miraidon is not None
    assert miraidon.set_code == "MEP"
    assert miraidon.number == "82"
    assert battle_promo("Crustle") is None
    assert battle_promo("Flygon ex") is None


def test_auto_art_for_a_build_battle_deck_is_the_promo(tmp_path, monkeypatch):
    monkeypatch.setattr("pokelytics.art.urlopen", lambda *args, **kwargs: _Body(b"png"))
    conn = connect(tmp_path / "pokelytics.sqlite")
    folder = tmp_path / "art"
    folder.mkdir()
    stale = folder / "PAL_240.png"
    stale.write_bytes(b"old")
    conn.execute(
        """
        INSERT INTO deck_art (key, set_code, number, name, rarity, file, chosen_by)
        VALUES ('Tinkaton', 'PAL', '240', 'Tinkaton ex', 'Ultra Rare', 'PAL_240.png', 'auto')
        """
    )
    conn.commit()
    path = art_file(conn, "Tinkaton", folder, html=HTML)
    row = conn.execute("SELECT set_code, number, name, chosen_by FROM deck_art WHERE key = 'Tinkaton'").fetchone()
    assert path is not None
    assert path.name == "SVP_020.png"
    assert row["set_code"] == "SVP"
    assert row["number"] == "20"
    assert row["name"] == "Tinkaton"
    assert row["chosen_by"] == "auto"


def test_a_chosen_print_is_not_replaced(tmp_path, monkeypatch):
    monkeypatch.setattr("pokelytics.art.urlopen", lambda *args, **kwargs: _Body(b"png"))
    conn = connect(tmp_path / "pokelytics.sqlite")
    folder = tmp_path / "art"
    choose_print(conn, "Flygon", CardPrint("PFL", "101", "Flygon", "Art Rare", "https://example.test/a.png"), folder)
    path = art_file(conn, "Flygon", folder, html=HTML)
    row = conn.execute("SELECT number, chosen_by FROM deck_art WHERE key = 'Flygon'").fetchone()
    assert path is not None
    assert path.name == "PFL_101.png"
    assert row["number"] == "101"
    assert row["chosen_by"] == "user"


def test_a_missing_network_leaves_the_art_empty(tmp_path, monkeypatch):
    def offline(*args, **kwargs):
        raise URLError("offline")

    monkeypatch.setattr("pokelytics.art.urlopen", offline)
    conn = connect(tmp_path / "pokelytics.sqlite")
    assert art_file(conn, "Flygon", tmp_path / "art") is None
    assert art_file(conn, "Tinkaton", tmp_path / "art") is None
