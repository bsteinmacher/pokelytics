"""Read archetype names from the public Limitless decks page."""

from __future__ import annotations

import re
from dataclasses import dataclass
from html.parser import HTMLParser
from urllib.request import Request, urlopen

DECKS_URL = "https://play.limitlesstcg.com/decks?game=PTCG&format=standard&rotation=2026&set={code}"


@dataclass(frozen=True)
class Archetype:
    slug: str
    name: str
    share: float | None
    win_rate: float | None
    count: int | None
    icon: str | None = None


class _DeckTableParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.rows: list[dict[str, str]] = []
        self._cell = ""
        self._in_cell = False
        self._row: list[str] = []
        self._href = ""
        self._icon = ""

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attr = {key: value or "" for key, value in attrs}
        if tag == "tr":
            self._row = []
            self._href = ""
            self._icon = ""
        elif tag == "img" and "pokemon" in attr.get("class", "") and not self._icon:
            self._icon = attr.get("src", "").rsplit("/", 1)[-1].removesuffix(".png")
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
            self.rows.append({"href": self._href, "cells": list(self._row), "icon": self._icon})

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
        found.append(
            Archetype(
                slug=slug,
                name=_name_from_cells(cells, slug),
                share=_first_percent(cells),
                win_rate=_last_percent(cells),
                count=_count(cells),
                icon=row.get("icon") or None,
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
