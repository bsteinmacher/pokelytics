"""Parse a Pokémon TCG Live battle log and its paired client log."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

CARD_RE = re.compile(
    r"\(([a-z0-9]+(?:-\d+)?)_(\d+)(?:_[a-z0-9]+)?\) "
    r"([A-Za-z0-9][^,\n]*?)"
    r"(?= to the | to \(| in the | on the | is now | and played | for \d| was |,|$)",
    re.MULTILINE,
)
FILENAME_RE = re.compile(
    r"^(?P<day>\d{4}-\d{2}-\d{2})_(?P<clock>\d{4})_vs-(?P<rest>.+)_(?P<result>win|loss|unknown)\.txt$"
)
_CARD_CODE_RE = re.compile(r"\([a-z0-9]+(?:-\d+)?_\d+(?:_[a-z0-9]+)?\) ")


class UnfinishedLog(ValueError):
    """The game saved a file before the battle had a winner."""


@dataclass
class SeenCard:
    owner: str
    set_code: str
    number: str
    name: str
    kind: str


@dataclass
class ParsedMatch:
    played_at: str
    opponent: str
    result: str
    reason: str
    won_coin: bool
    went_first: bool
    player_mulligans: int
    opponent_mulligans: int
    turns: int
    player_prizes: int
    opponent_prizes: int
    cards: list[SeenCard] = field(default_factory=list)
    pokemon_plays: list[tuple[str, str]] = field(default_factory=list)
    battle_text: str = ""
    client_errors: int = 0
    source_file: str = ""
    detected_set: str | None = None


def battle_identity(text: str) -> str:
    """Text used to tell two exports of one battle apart from two battles.

    One export can lose accents, turn bullets into dots, drop card codes,
    or write those marks as \\u escapes. Those copies still describe the
    same battle.
    """
    text = (
        text.replace("\\u2022", ".")
        .replace("\\u2019", "'")
        .replace("\\u2018", "'")
        .replace("\u2022", ".")
        .replace("\u2019", "'")
        .replace("\u2018", "'")
        .replace("\ufffd", "")
    )
    text = text.encode("ascii", "ignore").decode()
    text = _CARD_CODE_RE.sub("", text)
    return " ".join(text.split())


def clean_battle_text(raw: bytes | str) -> str:
    if isinstance(raw, str):
        raw = raw.encode("utf-8", "surrogateescape")
    raw = raw.split(b"\x00", 1)[0]
    text = raw.decode("utf-8", "replace")
    text = text.replace("\u2019", "'").replace("\u2018", "'")
    lines = []
    for line in text.splitlines():
        if _mostly_garbage(line):
            break
        lines.append(line.rstrip())
    return "\n".join(lines).strip() + "\n"


def _mostly_garbage(line: str) -> bool:
    if not line.strip():
        return False
    letters = sum(ch.isascii() and (ch.isalnum() or ch in " .,'-:()#") for ch in line)
    return letters / max(len(line), 1) < 0.6


def parse_battle_file(path: Path, player_name: str) -> ParsedMatch:
    text = clean_battle_text(path.read_bytes())
    match = FILENAME_RE.match(path.name)
    if not match:
        raise ValueError(f"unexpected battle log name: {path.name}")
    day = match.group("day")
    clock = match.group("clock")
    played_at = f"{day}T{clock[:2]}:{clock[2:]}:00"
    parsed = parse_battle_text(text, player_name)
    parsed.played_at = played_at
    named = match.group("result")
    if named == "unknown" and " wins." not in text:
        raise UnfinishedLog(path.name)
    filename_opponent = match.group("rest")
    # A concede during the coin flip can be saved under the local player's name.
    if filename_opponent.casefold() != player_name.casefold():
        parsed.opponent = filename_opponent
        if named in {"win", "loss"}:
            parsed.result = named
    elif " wins." not in text and named in {"win", "loss"}:
        parsed.result = named
    parsed.source_file = path.name
    parsed.battle_text = text
    client = path.with_name(path.stem + "_client.log")
    if client.is_file():
        parsed.client_errors = client.read_text(encoding="utf-8", errors="replace").count(
            "NullReferenceException"
        )
    return parsed


def parse_battle_text(text: str, player_name: str) -> ParsedMatch:
    text = text.replace("\u2019", "'").replace("\u2018", "'")
    lines = text.splitlines()
    names = _player_names(lines, player_name)
    opponent = next((name for name in names if name != player_name), "unknown")

    won_coin = any(line == f"{player_name} won the coin toss." for line in lines)
    went_first = _went_first(lines, player_name, opponent)
    player_mulligans = _mulligans(lines, player_name)
    opponent_mulligans = _mulligans(lines, opponent)
    turns = sum(1 for line in lines if line == f"{player_name}'s Turn")
    player_prizes = _prizes(lines, player_name)
    opponent_prizes = _prizes(lines, opponent)
    reason, winner = _ending(lines)
    result = "win" if winner == player_name else "loss" if winner else "loss"
    cards, pokemon_plays = _cards(lines, player_name, opponent)

    return ParsedMatch(
        played_at="",
        opponent=opponent,
        result=result,
        reason=reason,
        won_coin=won_coin,
        went_first=went_first,
        player_mulligans=player_mulligans,
        opponent_mulligans=opponent_mulligans,
        turns=turns,
        player_prizes=player_prizes,
        opponent_prizes=opponent_prizes,
        cards=cards,
        pokemon_plays=pokemon_plays,
        detected_set=detected_set(cards),
    )


def detected_set(cards: list[SeenCard]) -> str | None:
    """Set code that shows up most often on the local player's cards.

    Basic energy (the mee list, and any card named like basic energy) does
    not count: it appears in every deck.
    """
    counts: dict[str, int] = {}
    for card in cards:
        if card.owner != "player":
            continue
        if card.set_code == "mee":
            continue
        if card.kind == "energy" and "Basic" in card.name and "Energy" in card.name:
            continue
        counts[card.set_code] = counts.get(card.set_code, 0) + 1
    if not counts:
        return None
    return max(counts, key=lambda code: (counts[code], code))


def _player_names(lines: list[str], player_name: str) -> set[str]:
    found = {player_name}
    patterns = (
        re.compile(r"^(.+) chose .+ for the opening coin flip\.$"),
        re.compile(r"^(.+) won the coin toss\.$"),
        re.compile(r"^(.+) decided to go (?:first|second)\.$"),
        re.compile(r"^(.+) drew \d+ cards for the opening hand\.$"),
        re.compile(r"^(.+)'s Turn$"),
    )
    for line in lines:
        for pattern in patterns:
            hit = pattern.match(line)
            if hit:
                found.add(hit.group(1))
    return found


def _went_first(lines: list[str], player_name: str, opponent: str) -> bool:
    for line in lines:
        if line == f"{player_name} decided to go first.":
            return True
        if line == f"{player_name} decided to go second.":
            return False
        if line == f"{opponent} decided to go first.":
            return False
        if line == f"{opponent} decided to go second.":
            return True
    return False


def _mulligans(lines: list[str], name: str) -> int:
    singles = 0
    numbered = 0
    for line in lines:
        if line == f"{name} took a mulligan.":
            singles += 1
        else:
            hit = re.match(rf"^{re.escape(name)} took (\d+) mulligans\.$", line)
            if hit:
                numbered = max(numbered, int(hit.group(1)))
    return max(singles, numbered)


def _prizes(lines: list[str], name: str) -> int:
    total = 0
    for line in lines:
        if line == f"{name} took a Prize card.":
            total += 1
        else:
            hit = re.match(rf"^{re.escape(name)} took (\d+) Prize cards\.$", line)
            if hit:
                total += int(hit.group(1))
    return total


def _ending(lines: list[str]) -> tuple[str, str | None]:
    reason = "unknown"
    winner = None
    for line in lines:
        if "conceded." in line:
            reason = "concede"
        elif "no benched" in line.lower():
            reason = "no_bench"
        elif "inactive for too long" in line or "didn't take an action in time" in line:
            reason = "timeout"
        elif "ran out of cards" in line.lower() or ("no cards" in line.lower() and "deck" in line.lower()):
            reason = "deck_out"
        win = re.search(r"([^.]+) wins\.$", line)
        if win:
            winner = win.group(1).strip()
        if "All Prize cards taken" in line or ("took all" in line and "Prize" in line):
            reason = "prize_out"
    return reason, winner


def _cards(lines: list[str], player_name: str, opponent: str) -> tuple[list[SeenCard], list[tuple[str, str]]]:
    owners = {player_name: "player", opponent: "opponent"}
    current = ""
    seen: list[SeenCard] = []
    plays: list[tuple[str, str]] = []
    known: set[tuple[str, str, str, str]] = set()
    for line in lines:
        owner_name = _speaker(line, player_name, opponent)
        if owner_name:
            current = owner_name
        owner = owners.get(current)
        if not owner:
            continue
        kind = _kind(line)
        for match in CARD_RE.finditer(line):
            name = match.group(3).strip().rstrip(".")
            card_owner = _card_owner(line[: match.start()], owners) or owner
            if kind == "pokemon":
                plays.append((card_owner, name))
            key = (card_owner, match.group(1), match.group(2), name)
            if key in known:
                continue
            known.add(key)
            seen.append(
                SeenCard(
                    owner=card_owner,
                    set_code=match.group(1),
                    number=match.group(2),
                    name=name,
                    kind=kind if kind == "pokemon" or "Energy" in name else "other",
                )
            )
    return seen, plays


def _card_owner(prefix: str, owners: dict[str, str]) -> str:
    """The card in `Name's (set_n) Card` belongs to Name, even on the other player's line."""
    named = re.search(r"(?:^|\s)(\S+)'s $", prefix)
    if not named:
        return ""
    return owners.get(named.group(1), "")


def _speaker(line: str, player_name: str, opponent: str) -> str:
    for name in (player_name, opponent):
        if line.startswith(name + " ") or line.startswith(name + "'s "):
            return name
    return ""


def _kind(line: str) -> str:
    if "Energy" in line and "attached" in line:
        return "energy"
    if "Active Spot" in line or "Bench" in line or "evolved" in line:
        return "pokemon"
    return "other"
