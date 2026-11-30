"""Per-side numbers read from a battle log that is already stored."""

import re

_ATTACK = re.compile(r"^(.+?)'s \([^)]+\) (.+?) used (.+)$")
_DAMAGE = re.compile(r" for (\d+) damage\.$")
_KNOCKOUT = re.compile(r"^(.+?)'s \([^)]+\) (.+?) was Knocked Out!$")
_PLAYED = re.compile(r"^(.+?) played \([^)]+\) (.+?) to the (?:Active Spot|Bench)\.$")
_EVOLVED = re.compile(r"^(.+?) evolved \([^)]+\) .+ to \([^)]+\) (.+?) (?:in the Active Spot|on the Bench)\.$")
_TRAINER = re.compile(r"^(.+?) played \([^)]+\) .+?\.$")
_ENERGY = re.compile(r"^(.+?) attached \([^)]+\) .+ Energy to ")
_MULLIGAN = re.compile(r"^(.+?) took (?:a|\d+) mulligans?\.?$")
_PRIZE = re.compile(r"^(.+?) took (?:a Prize card|(\d+) Prize cards)\.$")
_COIN = re.compile(r"^(.+?) chose (heads|tails) for the opening coin flip\.$")


def opening_coin(battle_log: str, player: str) -> dict | None:
    """Who called the opening flip, and whether they called heads or tails."""
    text = (battle_log or "").replace("\u2019", "'").replace("\u2018", "'")
    for raw in text.splitlines():
        line = raw.strip()
        if line.startswith("- "):
            line = line[2:].strip()
        coin = _COIN.match(line)
        if not coin:
            continue
        return {
            "side": "player" if coin.group(1) == player else "opponent",
            "call": coin.group(2),
        }
    return None


def side_stats(battle_log: str, player: str, opponent: str) -> dict:
    """Numbers for each player. Damage counts the attack line, not the breakdown under it."""
    text = (battle_log or "").replace("\u2019", "'").replace("\u2018", "'")
    sides = [_blank(player), _blank(opponent)]
    by_name = {player: sides[0], opponent: sides[1]}
    last_attacker = ""
    first_knockout = None
    coin_call = None

    for raw in text.splitlines():
        line = raw.strip()
        if line.startswith("- "):
            line = line[2:].strip()
        if not line or line.startswith("•"):
            continue
        coin = _COIN.match(line)
        if coin and coin.group(1) == player:
            coin_call = coin.group(2)
        if line == f"{player}'s Turn":
            by_name[player]["turns"] += 1
        elif line == f"{opponent}'s Turn":
            by_name[opponent]["turns"] += 1

        mulligan = _MULLIGAN.match(line)
        if mulligan and mulligan.group(1) in by_name:
            # The log repeats the count: "took a mulligan" and later "took N mulligans".
            amount = line.split(" took ", 1)[1]
            side = by_name[mulligan.group(1)]
            if amount.startswith("a "):
                side["_mulligan_singles"] += 1
            else:
                side["_mulligan_batch"] = max(side["_mulligan_batch"], int(amount.split(" ", 1)[0]))

        prize = _PRIZE.match(line)
        if prize and prize.group(1) in by_name:
            by_name[prize.group(1)]["prizes"] += int(prize.group(2) or 1)

        attack = _ATTACK.match(line)
        if attack and attack.group(1) in by_name:
            who, pokemon, rest = attack.groups()
            side = by_name[who]
            side["attacks"] += 1
            last_attacker = who
            hit = _DAMAGE.search(rest)
            if hit:
                amount = int(hit.group(1))
                move = rest[: hit.start()]
                if " on " in move:
                    move = move.split(" on ", 1)[0]
                side["damage"] += amount
                current = side["biggest_hit"]
                if current is None or amount > current["damage"]:
                    side["biggest_hit"] = {"pokemon": pokemon, "attack": move, "damage": amount}
            _seen(side, pokemon)
            continue

        knockout = _KNOCKOUT.match(line)
        if knockout:
            victim = knockout.group(2)
            scorer = last_attacker if last_attacker in by_name else ""
            if scorer:
                by_name[scorer]["knockouts"] += 1
                if first_knockout is None:
                    first_knockout = {"by": scorer, "pokemon": victim}
            continue

        played = _PLAYED.match(line)
        if played and played.group(1) in by_name:
            _seen(by_name[played.group(1)], played.group(2))
            continue
        evolved = _EVOLVED.match(line)
        if evolved and evolved.group(1) in by_name:
            _seen(by_name[evolved.group(1)], evolved.group(2))
            continue
        if _ENERGY.match(line) and _ENERGY.match(line).group(1) in by_name:
            by_name[_ENERGY.match(line).group(1)]["energies"] += 1
            continue
        trainer = _TRAINER.match(line)
        if trainer and trainer.group(1) in by_name and " to the " not in line:
            by_name[trainer.group(1)]["trainers"] += 1

    for side in sides:
        side["mulligans"] = max(side.pop("_mulligan_singles"), side.pop("_mulligan_batch"))
    return {"player": sides[0], "opponent": sides[1], "first_knockout": first_knockout, "coin_call": coin_call}


def prize_total(mode: str, taken: int) -> int:
    base = 4 if mode == "prerelease" else 6
    return max(base, taken)


def _blank(name: str) -> dict:
    return {
        "name": name,
        "prizes": 0,
        "knockouts": 0,
        "damage": 0,
        "biggest_hit": None,
        "attacks": 0,
        "trainers": 0,
        "energies": 0,
        "mulligans": 0,
        "_mulligan_singles": 0,
        "_mulligan_batch": 0,
        "turns": 0,
        "pokemon": [],
    }


def _seen(side: dict, name: str) -> None:
    if name and name not in side["pokemon"]:
        side["pokemon"].append(name)
