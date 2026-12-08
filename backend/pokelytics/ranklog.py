"""Read the rank log and the screen-mode log written beside the battle logs."""

from __future__ import annotations

import csv
from datetime import datetime, timezone
from io import StringIO
from pathlib import Path

# The ladder score shown under Master. Master itself is an Elo that starts at 1500.
LADDER_FLOORS = (
    ("nest", "togepi", 0),
    ("nest", "chingling", 10),
    ("nest", "riolu", 20),
    ("quick", "pikachu", 30),
    ("quick", "diglett", 50),
    ("quick", "cutiefly", 70),
    ("quick", "snom", 90),
    ("poke", "gyarados", 110),
    ("poke", "gholdengo", 140),
    ("poke", "houndoom", 170),
    ("poke", "galvantula", 200),
    ("great", "gardevoir", 230),
    ("great", "greninja", 270),
    ("great", "corviknight", 310),
    ("great", "tyranitar", 350),
    ("ultra", "mewtwo", 390),
    ("ultra", "giratina", 430),
    ("ultra", "ogerpon", 470),
    ("ultra", "eternatus", 510),
)

_LEAGUES = {
    "nest league": "nest",
    "quick league": "quick",
    "poke league": "poke",
    "great league": "great",
    "ultra league": "ultra",
    "master league": "master",
}


def read_rank_csv(path: Path) -> list[dict]:
    if not path.is_file():
        return []
    return parse_rank_csv(path.read_text(encoding="utf-8"))


def parse_rank_csv(text: str) -> list[dict]:
    found = []
    for row in csv.DictReader(StringIO(text)):
        reading = _reading(row)
        if reading is not None:
            found.append(reading)
    return found


def _reading(row: dict) -> dict | None:
    league = _LEAGUES.get(str(row.get("league") or "").strip().casefold().replace("é", "e"))
    if league is None:
        return None
    try:
        points = int(str(row.get("points") or "").strip())
        recorded = datetime.strptime(str(row.get("timestamp") or "").strip(), "%Y-%m-%d %H:%M:%S")
    except ValueError:
        return None
    if points < 0:
        return None
    return {
        "recorded_at": recorded.astimezone().astimezone(timezone.utc).isoformat(),
        "league": league,
        "tier": _tier(league, points),
        "points": points,
    }


# A real match moves the score by much less than this. The climb into Master
# restarts the score near 1500, so that one jump is kept without a delta.
_JUMP_LIMIT = 200


def clean_rank_readings(readings: list[dict]) -> list[dict]:
    """Drop a flickering frame and a jump that is not a climb into Master.

    The first kept reading is the baseline and has no delta. A later climb
    into Master is kept with delta None, because the score starts over.
    """
    ordered = sorted(readings, key=lambda item: (item["recorded_at"], item.get("id") or 0))
    kept: list[dict] = []
    for reading in ordered:
        if not kept:
            kept.append({**reading, "delta": None})
            continue
        previous = kept[-1]
        points = reading["points"]
        before = previous["points"]
        if points is None or before is None:
            kept.append({**reading, "delta": None})
            continue
        if points == before:
            continue
        promotion = reading["league"] == "master" and previous["league"] != "master"
        if abs(points - before) > _JUMP_LIMIT and not promotion:
            continue
        kept.append({**reading, "delta": None if promotion else points - before})
    return kept


_SCREEN_MODES = {"prerelease", "casual", "ranked"}


def read_modes_csv(path: Path) -> dict[str, str]:
    """Map a battle-log sha256 to the screen shown after that export."""
    if not path.is_file():
        return {}
    found: dict[str, str] = {}
    for row in csv.DictReader(StringIO(path.read_text(encoding="utf-8"))):
        mode = str(row.get("mode") or "").strip()
        digest = str(row.get("sha256") or "").strip().lower()
        if mode in _SCREEN_MODES and len(digest) == 64 and all(char in "0123456789abcdef" for char in digest):
            found[digest] = mode
    return found


def _tier(league: str, points: int) -> str:
    if league == "master":
        return "master"
    floors = [tier for name, tier, floor in LADDER_FLOORS if name == league and floor <= points]
    if floors:
        return floors[-1]
    return next(tier for name, tier, _floor in LADDER_FLOORS if name == league)
