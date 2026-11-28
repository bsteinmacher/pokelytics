"""Expansion list from the Pokémon TCG Live config cache."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

# Limitless uses its own set code. The game cache uses me6 for Delta Reign.
LIMITLESS_CODES = {
    "me6": "DLR",
}

SET_FILE_RE = re.compile(r"item-set-database-(.+)_\d+\.\d+\.json$")
DATE_RE = re.compile(r"(\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z)")
NAME_RE = re.compile(r'displayName\\": \\"([^"\\]+)')


@dataclass(frozen=True)
class CardSet:
    code: str
    name: str
    released_at: datetime
    limitless_code: str | None


def load_sets(cache_dir: Path) -> list[CardSet]:
    found: list[CardSet] = []
    if not cache_dir.is_dir():
        return found
    for path in sorted(cache_dir.glob("item-set-database-*_*.json")):
        match = SET_FILE_RE.search(path.name)
        if not match:
            continue
        code = match.group(1)
        if not _is_expansion(cache_dir, code):
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        dates = DATE_RE.findall(text)
        if not dates:
            continue
        released = datetime.fromisoformat(dates[0].replace("Z", "+00:00"))
        found.append(
            CardSet(
                code=code,
                name=_set_name(cache_dir, code),
                released_at=released,
                limitless_code=LIMITLESS_CODES.get(code),
            )
        )
    found.sort(key=lambda item: item.released_at)
    return found


def _is_expansion(cache_dir: Path, code: str) -> bool:
    """Main sets of the Mega Evolution block. Side lists have no booster file."""
    return code.startswith("me") and (cache_dir / f"booster-{code}_0.0.json").is_file()


def set_for_match(sets: list[CardSet], played_at: datetime) -> CardSet | None:
    chosen = None
    for item in sets:
        if item.released_at <= played_at:
            chosen = item
    return chosen


def _set_name(cache_dir: Path, code: str) -> str:
    booster = cache_dir / f"booster-{code}_0.0.json"
    if booster.is_file():
        match = NAME_RE.search(booster.read_text(encoding="utf-8", errors="replace"))
        if match:
            return match.group(1).removesuffix(" Booster Pack")
    return code.upper()
