"""Promo cards and evolution families from the game's card tables."""

from __future__ import annotations

import base64
import json
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from pokelytics.sets import CardSet

_CODE = re.compile(r"^[a-z][a-z0-9]*(?:-\d+)?_\d+$")
_FAMILY = re.compile(r"^([A-Za-z][A-Za-z' .-]*)_\d+$")
# A fossil line is stored as one marker plus a comma-separated chain:
# "MAntique Armor Fossil_2007,Armor Fossil Shieldon_2007".
_CHAIN = re.compile(r"^.([A-Z][A-Za-z' .-]*?)_\d+")
_PROMO_CODE = re.compile(r"^[a-z]+bsp_\d+$")
_PROMO_ID = re.compile(r"([A-Za-z][A-Za-z0-9]*)_([a-z]+bsp_\d+)_")
_ERA = re.compile(r"^[a-z]+")
_DATE = re.compile(r"^(\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2})")


@dataclass(frozen=True)
class Promo:
    code: str
    name: str
    family: str | None
    released_at: datetime


@dataclass(frozen=True)
class Catalog:
    families: dict[str, str]
    promos: list[Promo]


def load_catalog(cache_dir: Path, sets: list[CardSet]) -> Catalog:
    families: dict[str, str] = {}
    promos: dict[str, Promo] = {}
    paths: list[Path] = []
    eras = set()
    for item in sets:
        paths.extend(sorted(cache_dir.glob(f"card-database-{item.code}_*.json")))
        era = _ERA.match(item.code)
        if era:
            eras.add(era.group())
    for era in sorted(eras):
        paths.extend(sorted(cache_dir.glob(f"card-database-{era}bsp_*.json")))
    for path in paths:
        _read_table(path, families, promos)
    return Catalog(families=families, promos=list(promos.values()))


def read_table_strings(payload: bytes) -> list[str]:
    return [match.group().decode("utf-8", "replace") for match in re.finditer(rb"[\x20-\x7e]{3,}", payload)]


def _read_table(path: Path, families: dict[str, str], promos: dict[str, Promo]) -> None:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        encoded = data["keys"]["table"]["contentBinary"]
        raw = base64.b64decode(encoded)
    except (OSError, json.JSONDecodeError, KeyError, TypeError, ValueError):
        return
    _read_strings(read_table_strings(raw), families, promos)


def _read_strings(strings: list[str], families: dict[str, str], promos: dict[str, Promo]) -> None:
    for index, code in enumerate(strings):
        if not _CODE.match(code):
            continue
        family = _family_after(strings, index)
        if family:
            families[code] = family
        if not _PROMO_CODE.match(code):
            continue
        name, released = _promo_details(strings, index, code)
        if name is None or released is None:
            continue
        promos[code] = Promo(code=code, name=name, family=family, released_at=released)


def _family_after(strings: list[str], index: int) -> str | None:
    if index + 1 >= len(strings):
        return None
    text = strings[index + 1]
    match = _FAMILY.match(text)
    if match:
        return match.group(1)
    chain = _CHAIN.match(text)
    if chain:
        return chain.group(1).strip()
    return None


def _promo_details(strings: list[str], index: int, code: str) -> tuple[str | None, datetime | None]:
    name = None
    released = None
    start = max(0, index - 12)
    for previous in reversed(strings[start:index]):
        if _CODE.match(previous):
            break
        if name is None:
            found = _PROMO_ID.search(previous)
            if found and found.group(2) == code:
                name = found.group(1)
        if released is None:
            dated = _DATE.match(previous)
            if dated:
                released = _parse_date(previous)
    return name, released


def _parse_date(text: str) -> datetime:
    stamp = _DATE.match(text).group(1)
    fraction = re.match(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.(\d+)", text)
    if fraction:
        stamp += "." + fraction.group(1)[:6]
    if text.endswith("Z"):
        stamp += "+00:00"
    parsed = datetime.fromisoformat(stamp)
    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)
