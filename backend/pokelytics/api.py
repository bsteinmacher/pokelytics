"""HTTP API for the local Pokelytics app."""

from __future__ import annotations

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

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
    prerelease_decks,
    refresh_archetypes,
    save_prerelease_decks,
    summary,
    sync_sets,
    update_match,
)
from pokelytics.sets import load_sets

MODES = {"ranked", "prerelease", "casual"}


class MatchUpdate(BaseModel):
    player_deck: str | None = None
    opponent_deck: str | None = None
    mode: str | None = None
    prerelease_set: str | None = None
    prerelease_deck: str | None = None


class PrereleaseDecksBody(BaseModel):
    names: list[str] = Field(min_length=4, max_length=4)


def create_app(config: Config | None = None) -> FastAPI:
    settings = config or load_config()
    app = FastAPI(title="Pokelytics")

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
    def summary_route(set: str | None = None, mode: str | None = None, limit: int | None = None) -> dict:
        with connect(settings.database) as conn:
            return summary(conn, set, mode, limit)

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
        changes = body.model_dump(exclude_unset=True)
        with connect(settings.database) as conn:
            if changes.get("prerelease_set"):
                _require_set(conn, changes["prerelease_set"])
            deck_name = changes.get("prerelease_deck")
            if deck_name:
                set_code = changes.get("prerelease_set")
                if not set_code:
                    current = conn.execute(
                        "SELECT prerelease_set FROM matches WHERE id = ?",
                        (match_id,),
                    ).fetchone()
                    set_code = current["prerelease_set"] if current else None
                names = {
                    item["name"]
                    for item in prerelease_decks(conn, set_code or "")
                    if item["name"]
                }
                if deck_name not in names:
                    raise HTTPException(400, "deck is not one of the four prerelease decks")
            payload = update_match(conn, match_id, **changes)
        if payload is None:
            raise HTTPException(404, "match not found")
        return payload

    @app.get("/api/prerelease/{set_code}/decks")
    def prerelease_list(set_code: str) -> list[dict]:
        with connect(settings.database) as conn:
            _require_set(conn, set_code)
            return prerelease_decks(conn, set_code)

    @app.put("/api/prerelease/{set_code}/decks")
    def prerelease_save(set_code: str, body: PrereleaseDecksBody) -> list[dict]:
        with connect(settings.database) as conn:
            _require_set(conn, set_code)
            return save_prerelease_decks(conn, set_code, body.names)

    return app


def _require_set(conn, set_code: str) -> None:
    row = conn.execute("SELECT 1 FROM sets WHERE code = ?", (set_code,)).fetchone()
    if row is None:
        raise HTTPException(404, "set not found")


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
