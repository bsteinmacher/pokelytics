"""Card art for a deck, saved once from the public Limitless card search."""

from __future__ import annotations

import re
import sqlite3
from dataclasses import dataclass
from functools import lru_cache
from html import unescape
from pathlib import Path
from urllib.error import URLError
from urllib.request import Request, urlopen

from pokelytics.build_battle_lists import load_deck_lists

SEARCH_URL = "https://limitlesstcg.com/cards?q={query}&display=list"
IMAGE_URL = "https://limitlesstcg.nyc3.cdn.digitaloceanspaces.com/tpci/{set}/{set}_{number}_R_EN_{size}.png"
# Game cache promo sets, and the Limitless codes those prints use.
PROMO_SETS = {
    "svbsp": "SVP",
    "mebsp": "MEP",
}

RARITY_RANK = {
    "special illustration rare": 0,
    "illustration rare": 1,
    "art rare": 1,
    "ultra rare": 2,
    "double rare": 3,
}


@dataclass(frozen=True)
class CardPrint:
    set_code: str
    number: str
    name: str
    rarity: str
    url: str


def search_prints(name: str, html: str | None = None) -> list[CardPrint]:
    if html is None:
        request = Request(SEARCH_URL.format(query=name.replace(" ", "+")), headers={"User-Agent": "pokelytics"})
        try:
            with urlopen(request, timeout=30) as response:
                html = response.read().decode("utf-8", "replace")
        except URLError:
            return []
    return parse_prints(html)


def parse_prints(html: str) -> list[CardPrint]:
    found: list[CardPrint] = []
    for url, body in re.findall(r'<tr data-hover="([^"]+)">(.*?)</tr>', html, re.S):
        cells = [unescape(part).strip() for part in re.sub(r"<[^>]+>", "\n", body).splitlines()]
        cells = [cell for cell in cells if cell]
        if len(cells) < 3:
            continue
        set_code, number, card_name = cells[0], cells[1], cells[2]
        if not re.fullmatch(r"[A-Z0-9]+", set_code) or not number.isdigit():
            continue
        rarity = next((cell for cell in cells[3:] if "rare" in cell.lower() or cell.lower() == "promo"), "")
        found.append(
            CardPrint(
                set_code=set_code,
                number=str(int(number)),
                name=card_name,
                rarity=rarity,
                url=image_url(set_code, number, "LG"),
            )
        )
        del url
    return found


def image_url(set_code: str, number: str, size: str = "LG") -> str:
    padded = number.zfill(3) if number.isdigit() else number
    return IMAGE_URL.format(set=set_code, number=padded, size=size)


def best_print(prints: list[CardPrint], query: str) -> CardPrint | None:
    exact = _best([item for item in prints if _fit(query, item.name) == 0])
    broader = _best([item for item in prints if _fit(query, item.name) == 1])
    if exact is None and broader is None:
        return _best([item for item in prints if _fit(query, item.name) == 2])
    if exact is None:
        return broader
    if broader is not None and _rarity(exact) >= 3 and _rarity(broader) <= 2:
        return broader
    return exact


def _best(prints: list[CardPrint]) -> CardPrint | None:
    if not prints:
        return None
    return min(prints, key=lambda item: (_rarity(item), prints.index(item)))


def _rarity(item: CardPrint) -> int:
    return RARITY_RANK.get(item.rarity.lower(), 4)


def art_file(conn: sqlite3.Connection, key: str, folder: Path, html: str | None = None) -> Path | None:
    row = conn.execute("SELECT * FROM deck_art WHERE key = ?", (key,)).fetchone()
    if row is not None and row["chosen_by"] == "user":
        path = folder / row["file"]
        return path if path.is_file() else _redownload(row, folder)
    promo = battle_promo(key)
    if promo is not None:
        return _promo_file(conn, key, promo, folder, row)
    if row is not None and (folder / row["file"]).is_file():
        return folder / row["file"]
    query = _search_name(conn, key)
    chosen = best_print(search_prints(query, html=html), query)
    if chosen is None:
        return None
    return _store(conn, key, chosen, folder, "auto")


def battle_promo(name: str) -> CardPrint | None:
    """The Build & Battle promo print for this deck name, if the name is one of those decks."""
    return _battle_promos().get(name)


@lru_cache(maxsize=1)
def _battle_promos() -> dict[str, CardPrint]:
    found: dict[str, CardPrint] = {}
    for deck in load_deck_lists():
        promo = next(
            (
                card
                for card in deck.cards
                if card.set_code in PROMO_SETS and card.number
            ),
            None,
        )
        if promo is None:
            continue
        limitless = PROMO_SETS[promo.set_code]
        found[deck.name] = CardPrint(
            set_code=limitless,
            number=str(int(promo.number)),
            name=promo.name,
            rarity="Promo",
            url=image_url(limitless, promo.number),
        )
    return found


def _promo_file(
    conn: sqlite3.Connection,
    key: str,
    promo: CardPrint,
    folder: Path,
    row: sqlite3.Row | None,
) -> Path | None:
    if (
        row is not None
        and row["set_code"] == promo.set_code
        and str(row["number"]) == promo.number
        and (folder / row["file"]).is_file()
    ):
        return folder / row["file"]
    try:
        return _store(conn, key, promo, folder, "auto")
    except URLError:
        if row is not None and (folder / row["file"]).is_file():
            return folder / row["file"]
        return None


def list_prints(conn: sqlite3.Connection, key: str, html: str | None = None) -> list[CardPrint]:
    return search_prints(_search_name(conn, key), html=html)


def choose_print(conn: sqlite3.Connection, key: str, chosen: CardPrint, folder: Path) -> Path:
    return _store(conn, key, chosen, folder, "user")


def _store(conn: sqlite3.Connection, key: str, chosen: CardPrint, folder: Path, chosen_by: str) -> Path:
    path = _download(chosen, folder)
    conn.execute(
        """
        INSERT INTO deck_art (key, set_code, number, name, rarity, file, chosen_by)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(key) DO UPDATE SET
            set_code = excluded.set_code,
            number = excluded.number,
            name = excluded.name,
            rarity = excluded.rarity,
            file = excluded.file,
            chosen_by = excluded.chosen_by
        """,
        (key, chosen.set_code, chosen.number, chosen.name, chosen.rarity, path.name, chosen_by),
    )
    conn.commit()
    return path


def _download(chosen: CardPrint, folder: Path) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    destination = folder / f"{chosen.set_code}_{chosen.number.zfill(3)}.png"
    if destination.is_file() and destination.stat().st_size > 0:
        return destination
    request = Request(chosen.url, headers={"User-Agent": "pokelytics"})
    with urlopen(request, timeout=30) as response:
        destination.write_bytes(response.read())
    return destination


def _redownload(row: sqlite3.Row, folder: Path) -> Path | None:
    chosen = CardPrint(row["set_code"], row["number"], row["name"], row["rarity"], image_url(row["set_code"], row["number"]))
    try:
        return _download(chosen, folder)
    except URLError:
        return None


def _search_name(conn: sqlite3.Connection, key: str) -> str:
    row = conn.execute(
        "SELECT name, icon FROM archetypes WHERE slug = ? ORDER BY fetched_at DESC LIMIT 1",
        (key,),
    ).fetchone()
    if row is None:
        return key
    if row["icon"]:
        return _icon_name(row["icon"])
    return row["name"]


def _icon_name(icon: str) -> str:
    mega = re.fullmatch(r"(.+)-mega(?:-([a-z]))?", icon)
    if mega:
        base = mega.group(1).replace("-", " ").title()
        form = f" {mega.group(2).upper()}" if mega.group(2) else ""
        return f"Mega {base}{form}"
    if icon.endswith("-alola"):
        return f"Alolan {icon.removesuffix('-alola').replace('-', ' ').title()}"
    return icon.replace("-", " ").title()


def _fit(query: str, name: str) -> int:
    left = _normal(query)
    right = _normal(name)
    if not left or not right:
        return 3
    if left == right:
        return 0
    if right.startswith(f"{left} "):
        return 1
    left_words = left.split()
    right_words = set(right.split())
    if all(word in right_words for word in left_words):
        return 2
    return 3


def _normal(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", value.lower()).strip()
