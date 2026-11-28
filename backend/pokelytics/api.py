"""HTTP API for the local Pokelytics app."""

from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from pokelytics.config import Config, load_config
from pokelytics.db import (
    connect,
    deck_stats,
    get_match,
    import_logs,
    list_matches,
    load_client_log,
    matchup_stats,
    opponent_stats,
    refresh_archetypes,
    summary,
    sync_sets,
    update_match,
)
from pokelytics.sets import load_sets

MODES = {"ranked", "prerelease", "casual"}
ROOT = Path(__file__).resolve().parents[2]


class MatchUpdate(BaseModel):
    player_deck: str | None = None
    opponent_deck: str | None = None
    mode: str | None = None


def create_app(config: Config | None = None) -> FastAPI:
    settings = config or load_config()
    app = FastAPI(title="Pokelytics")
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["http://127.0.0.1:5173", "http://localhost:5173"],
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.on_event("startup")
    def startup() -> None:
        _prepare(settings)

    @app.post("/api/import")
    def import_now() -> dict:
        return {"imported": _prepare(settings)}

    @app.get("/api/sets")
    def sets() -> list[dict]:
        with connect(settings.database) as conn:
            rows = conn.execute(
                "SELECT code, name, released_at, limitless_code FROM sets ORDER BY released_at DESC"
            ).fetchall()
        return [dict(row) for row in rows]

    @app.get("/api/archetypes")
    def archetypes(set: str | None = None) -> list[dict]:
        with connect(settings.database) as conn:
            if set:
                row = conn.execute("SELECT limitless_code FROM sets WHERE code = ?", (set,)).fetchone()
                code = row["limitless_code"] if row else None
                if not code:
                    return []
                rows = conn.execute(
                    """
                    SELECT slug, name, share, win_rate, count
                    FROM archetypes WHERE limitless_code = ?
                    ORDER BY count DESC
                    """,
                    (code,),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT slug, name, share, win_rate, count FROM archetypes ORDER BY count DESC"
                ).fetchall()
        return [dict(row) for row in rows]

    @app.post("/api/archetypes/refresh")
    def refresh(set: str) -> dict:
        with connect(settings.database) as conn:
            row = conn.execute("SELECT limitless_code FROM sets WHERE code = ?", (set,)).fetchone()
            if row is None or not row["limitless_code"]:
                raise HTTPException(404, "set has no Limitless code")
            count = refresh_archetypes(conn, row["limitless_code"])
            import_logs(conn, settings.logs_dir, settings.player_name, load_sets(settings.game_cache_dir))
        return {"count": count}

    @app.get("/api/summary")
    def summary_route(set: str | None = None, mode: str | None = None) -> dict:
        with connect(settings.database) as conn:
            return summary(conn, set, mode)

    @app.get("/api/decks")
    def decks(set: str | None = None, mode: str | None = None) -> list[dict]:
        with connect(settings.database) as conn:
            return deck_stats(conn, set, mode)

    @app.get("/api/matchups")
    def matchups(set: str | None = None, mode: str | None = None) -> list[dict]:
        with connect(settings.database) as conn:
            return matchup_stats(conn, set, mode)

    @app.get("/api/opponents")
    def opponents(set: str | None = None, mode: str | None = None) -> list[dict]:
        with connect(settings.database) as conn:
            return opponent_stats(conn, set, mode)

    @app.get("/api/matches")
    def matches(set: str | None = None, mode: str | None = None) -> list[dict]:
        with connect(settings.database) as conn:
            return list_matches(conn, set, mode)

    @app.get("/api/matches/{match_id}")
    def match_detail(match_id: int) -> dict:
        with connect(settings.database) as conn:
            payload = get_match(conn, match_id)
        if payload is None:
            raise HTTPException(404, "match not found")
        payload["client_log"] = load_client_log(settings.logs_dir, payload["source_file"])
        return payload

    @app.patch("/api/matches/{match_id}")
    def match_update(match_id: int, body: MatchUpdate) -> dict:
        if body.mode is not None and body.mode not in MODES and body.mode != "":
            raise HTTPException(400, "mode must be ranked, prerelease, or casual")
        with connect(settings.database) as conn:
            payload = update_match(
                conn,
                match_id,
                body.player_deck,
                body.opponent_deck,
                body.mode,
            )
        if payload is None:
            raise HTTPException(404, "match not found")
        return payload

    dist = ROOT / "web" / "dist"
    if dist.is_dir():
        app.mount("/", StaticFiles(directory=dist, html=True), name="web")
    return app


def _prepare(settings: Config) -> int:
    sets = load_sets(settings.game_cache_dir)
    with connect(settings.database) as conn:
        sync_sets(conn, sets)
        for item in sets:
            if not item.limitless_code:
                continue
            have = conn.execute(
                "SELECT 1 FROM archetypes WHERE limitless_code = ? LIMIT 1",
                (item.limitless_code,),
            ).fetchone()
            if have is None:
                try:
                    refresh_archetypes(conn, item.limitless_code)
                except OSError:
                    pass
        return import_logs(conn, settings.logs_dir, settings.player_name, sets)
