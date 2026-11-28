"""Load config.toml from the project root."""

from __future__ import annotations

import tomllib
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


@dataclass(frozen=True)
class Config:
    player_name: str
    logs_dir: Path
    game_cache_dir: Path
    database: Path


def load_config(path: Path | None = None) -> Config:
    file = path or ROOT / "config.toml"
    data = tomllib.loads(file.read_text(encoding="utf-8"))
    database = Path(data["database"])
    if not database.is_absolute():
        database = ROOT / database
    return Config(
        player_name=data["player_name"],
        logs_dir=Path(data["logs_dir"]).expanduser(),
        game_cache_dir=Path(data["game_cache_dir"]).expanduser(),
        database=database,
    )
