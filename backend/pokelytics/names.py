"""Shared card-name key for logs, lists, and deck exports."""

from __future__ import annotations

import re
import unicodedata
from functools import lru_cache

_WORD = re.compile(r"[a-z0-9']+")
_TYPE_WORDS = {
    "grass",
    "fire",
    "water",
    "lightning",
    "psychic",
    "fighting",
    "darkness",
    "metal",
    "colorless",
}
_SYMBOLS = {
    "G": "grass",
    "R": "fire",
    "W": "water",
    "L": "lightning",
    "P": "psychic",
    "F": "fighting",
    "D": "darkness",
    "M": "metal",
    "C": "colorless",
}


@lru_cache(maxsize=None)
def card_key(name: str) -> str:
    """Fold a card name so a log and a printed list name of the same card agree.

    The log writes the energy type in words. A list may write it as {L}.
    Basic energies keep the type, so Lightning and Metal stay different.
    """
    text = unicodedata.normalize("NFKD", name)
    text = "".join(char for char in text if not unicodedata.combining(char))
    text = re.sub(r"\{([GRWLPFDMC])\}", lambda match: _SYMBOLS[match.group(1)], text)
    words = _WORD.findall(text.lower())
    if (
        len(words) >= 3
        and words[-1] == "energy"
        and words[0] != "basic"
        and words[-2] in _TYPE_WORDS
    ):
        words.pop(-2)
    return " ".join(words)
