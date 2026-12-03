"""Read archetype names from the public Limitless decks page."""

from __future__ import annotations

import re
from dataclasses import dataclass
from html.parser import HTMLParser
from urllib.request import Request, urlopen

from pokelytics.names import card_key

DECKS_URL = "https://play.limitlesstcg.com/decks?game=PTCG&format=standard&rotation=2026&set={code}"


@dataclass(frozen=True)
class Archetype:
    slug: str
    name: str
    share: float | None
    win_rate: float | None
    count: int | None
    icon: str | None = None
    icons: tuple[str, ...] = ()


class _DeckTableParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.rows: list[dict] = []
        self._cell = ""
        self._in_cell = False
        self._row: list[str] = []
        self._href = ""
        self._icons: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attr = {key: value or "" for key, value in attrs}
        if tag == "tr":
            self._row = []
            self._href = ""
            self._icons = []
        elif tag == "img" and "pokemon" in attr.get("class", ""):
            name = attr.get("src", "").rsplit("/", 1)[-1].removesuffix(".png")
            if name and name not in self._icons:
                self._icons.append(name)
        elif tag in {"td", "th"}:
            self._in_cell = True
            self._cell = ""
        elif tag == "a" and attr.get("href", "").startswith("/decks/") and "/matchups" not in attr["href"]:
            self._href = attr["href"]

    def handle_endtag(self, tag: str) -> None:
        if tag in {"td", "th"} and self._in_cell:
            self._row.append(self._cell.strip())
            self._in_cell = False
        elif tag == "tr" and self._href:
            self.rows.append({"href": self._href, "cells": list(self._row), "icons": list(self._icons)})

    def handle_data(self, data: str) -> None:
        if self._in_cell:
            self._cell += data


def fetch_archetypes(limitless_code: str, html: str | None = None) -> list[Archetype]:
    if html is None:
        request = Request(DECKS_URL.format(code=limitless_code), headers={"User-Agent": "pokelytics"})
        with urlopen(request, timeout=30) as response:
            html = response.read().decode("utf-8", "replace")
    return parse_archetypes(html)


def parse_archetypes(html: str) -> list[Archetype]:
    parser = _DeckTableParser()
    parser.feed(html)
    found: list[Archetype] = []
    seen: set[str] = set()
    for row in parser.rows:
        slug = _slug(row["href"])
        if not slug or slug in seen:
            continue
        seen.add(slug)
        cells = row["cells"]
        icons = tuple(row.get("icons") or [])
        found.append(
            Archetype(
                slug=slug,
                name=_name_from_cells(cells, slug),
                share=_first_percent(cells),
                win_rate=_last_percent(cells),
                count=_count(cells),
                icon=icons[0] if icons else None,
                icons=icons,
            )
        )
    return found


def _slug(href: str) -> str:
    path = href.split("?", 1)[0]
    parts = [part for part in path.split("/") if part and part != "decks"]
    return parts[0] if parts else ""


def _name_from_cells(cells: list[str], slug: str) -> str:
    words = [cell.strip() for cell in cells if cell.strip() and not re.fullmatch(r"[\d.,% \-]+", cell.strip())]
    slug_word = slug.replace("-ex", "").replace("-", " ").split()[0]
    for cell in words:
        if slug_word in cell.lower():
            return cell
    if words:
        return max(words, key=len)
    return slug.replace("-", " ").title()


def _percents(cells: list[str]) -> list[float]:
    found = []
    for cell in cells:
        found.extend(float(value) for value in re.findall(r"(\d+\.\d+)%", cell))
    return found


def _first_percent(cells: list[str]) -> float | None:
    percents = _percents(cells)
    return percents[0] if percents else None


def _last_percent(cells: list[str]) -> float | None:
    percents = _percents(cells)
    return percents[-1] if len(percents) >= 2 else None


def _count(cells: list[str]) -> int | None:
    for index, cell in enumerate(cells):
        if "%" in cell and index > 0 and cells[index - 1].replace(",", "").isdigit():
            return int(cells[index - 1].replace(",", ""))
    return None


# The main site lists one deck per archetype and the average list for a format.
USAGE_FORMAT = {
    "DLR": "TEF-DLR",
}
INDEX_URL = "https://limitlesstcg.com/decks?format={fmt}"
CARDS_URL = "https://limitlesstcg.com/decks/{deck_id}/cards?format={fmt}"
_DECK_LINK = re.compile(r'href="/decks/(\d+)"[^>]*>(.*?)</a>', re.DOTALL)
_USAGE_CARD = re.compile(
    r'data-name="([^"]+)"[\s\S]{0,500}?<span class="card-count">([0-9.]+)</span>'
)


@dataclass(frozen=True)
class UsageCard:
    name: str
    copies: float


def fetch_deck_index(format_code: str, html: str | None = None) -> list[tuple[str, str]]:
    if html is None:
        request = Request(INDEX_URL.format(fmt=format_code), headers={"User-Agent": "pokelytics"})
        with urlopen(request, timeout=30) as response:
            html = response.read().decode("utf-8", "replace")
    return parse_deck_index(html)


def parse_deck_index(html: str) -> list[tuple[str, str]]:
    import html as html_lib

    found: list[tuple[str, str]] = []
    seen: set[str] = set()
    for deck_id, inner in _DECK_LINK.findall(html):
        if deck_id in seen:
            continue
        seen.add(deck_id)
        name = re.sub(r"<[^>]+>", " ", inner)
        name = " ".join(html_lib.unescape(name).split())
        if name:
            found.append((deck_id, name))
    return found


def fetch_usage_cards(deck_id: str, format_code: str, html: str | None = None) -> list[UsageCard]:
    if html is None:
        request = Request(
            CARDS_URL.format(deck_id=deck_id, fmt=format_code),
            headers={"User-Agent": "pokelytics"},
        )
        with urlopen(request, timeout=30) as response:
            html = response.read().decode("utf-8", "replace")
    return parse_usage_cards(html)


def parse_usage_cards(html: str) -> list[UsageCard]:
    import html as html_lib

    found: list[UsageCard] = []
    seen: set[str] = set()
    for name, copies in _USAGE_CARD.findall(html):
        clean = " ".join(html_lib.unescape(name).split())
        if not clean or clean in seen:
            continue
        seen.add(clean)
        found.append(UsageCard(name=clean, copies=float(copies)))
    return found


def match_deck_id(name: str, index: list[tuple[str, str]]) -> str | None:
    target = _loose_name(name)
    if not target:
        return None
    exact = [deck_id for deck_id, deck_name in index if _loose_name(deck_name) == target]
    if len(exact) == 1:
        return exact[0]
    if exact:
        return None
    tokens = set(target.split())
    contained = [
        deck_id
        for deck_id, deck_name in index
        if tokens <= set(_loose_name(deck_name).split())
    ]
    if len(contained) == 1:
        return contained[0]
    return None


def _loose_name(name: str) -> str:
    words = [word for word in card_key(name).split() if word != "ex"]
    return " ".join(words)
