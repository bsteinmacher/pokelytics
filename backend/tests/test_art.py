from urllib.error import URLError

from pokelytics.art import CardPrint, art_file, best_print, choose_print, parse_prints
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


def test_a_plain_card_gives_way_to_the_full_art_ex():
    prints = [
        CardPrint("TEF", "62", "Iron Thorns", "Rare", ""),
        CardPrint("TWM", "196", "Iron Thorns ex", "Ultra Rare", ""),
    ]
    chosen = best_print(prints, "Iron Thorns")
    assert chosen is not None
    assert chosen.number == "196"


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
