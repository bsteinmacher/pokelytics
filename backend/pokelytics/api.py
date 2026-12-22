"""HTTP API for the local Pokelytics app."""

from __future__ import annotations

import threading
from datetime import datetime

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from pokelytics.art import CardPrint, art_file, choose_print, image_url, list_prints
from pokelytics.config import Config, load_config
from pokelytics.db import (
    add_rank,
    connect,
    create_manual_match,
    create_run,
    deck_stats,
    delete_match,
    get_match,
    home_view,
    import_logs,
    list_matches,
    list_runs,
    load_client_log,
    matchup_stats,
    opponent_stats,
    prerelease_available,
    prerelease_info,
    rank_history,
    refresh_archetypes,
    save_prerelease,
    summary,
    sync_sets,
    update_match,
    update_run,
)
from pokelytics.mydecks import list_my_decks, my_deck_detail, save_my_deck, set_my_deck_archived
from pokelytics.promos import load_catalog
from pokelytics.sets import load_sets

MODES = {"ranked", "prerelease", "casual"}


class MatchUpdate(BaseModel):
    player_deck: str | None = None
    opponent_deck: str | None = None
    mode: str | None = None
    prerelease_set: str | None = None
    run_id: int | None = None
    won_coin: bool | None = None
    went_first: bool | None = None
    coin_call: str | None = None
    coin_caller: str | None = None
    my_deck: int | None = None
    reason: str | None = None


class MyDeckBody(BaseModel):
    name: str = ""
    text: str
    archetype: str | None = None


class MyDeckPatch(BaseModel):
    name: str | None = None
    text: str | None = None
    archetype: str | None = None
    archived: bool | None = None


class ManualMatch(BaseModel):
    played_at: str | None = None
    result: str
    opponent: str | None = None
    mode: str = "ranked"
    set_code: str | None = None
    prerelease_set: str | None = None
    run_id: int | None = None
    won_coin: bool | None = None
    went_first: bool | None = None
    coin_call: str | None = None
    coin_caller: str | None = None
    player_deck: str | None = None
    opponent_deck: str | None = None
    reason: str | None = None


class PrereleaseDecksBody(BaseModel):
    names: list[str] = Field(min_length=4, max_length=4)
    available: bool = True


class RunCreate(BaseModel):
    set_code: str
    deck_name: str


class RunUpdate(BaseModel):
    deck_name: str
    custom: bool = False


class ArtChoice(BaseModel):
    set_code: str
    number: str
    name: str
    rarity: str = ""


class RankEntry(BaseModel):
    league: str
    tier: str
    points: int | None = None


def create_app(config: Config | None = None) -> FastAPI:
    settings = config or load_config()
    app = FastAPI(title="Pokelytics")
    prepare_lock = threading.Lock()

    def run_prepare() -> int:
        with prepare_lock:
            return _prepare(settings)

    @app.on_event("startup")
    def startup() -> None:
        threading.Thread(target=run_prepare, daemon=True).start()

    @app.post("/api/import")
    def import_now() -> dict:
        return {"imported": run_prepare()}

    @app.get("/api/my-decks")
    def my_decks_list(set: str | None = None, mode: str | None = None) -> list[dict]:
        with connect(settings.database) as conn:
            return list_my_decks(conn, set, mode)

    @app.post("/api/my-decks")
    def my_decks_save(body: MyDeckBody) -> dict:
        try:
            with connect(settings.database) as conn:
                return save_my_deck(conn, body.name, body.text, body.archetype)
        except ValueError as exc:
            raise HTTPException(400, str(exc)) from exc

    @app.get("/api/my-decks/{deck_id}")
    def my_decks_detail(deck_id: int) -> dict:
        with connect(settings.database) as conn:
            found = my_deck_detail(conn, deck_id)
        if found is None:
            raise HTTPException(404, "deck not found")
        return found

    @app.patch("/api/my-decks/{deck_id}")
    def my_decks_update(deck_id: int, body: MyDeckPatch) -> dict:
        with connect(settings.database) as conn:
            if body.text is not None:
                try:
                    return save_my_deck(
                        conn,
                        body.name or "",
                        body.text,
                        body.archetype,
                        deck_id,
                    )
                except ValueError as exc:
                    raise HTTPException(400, str(exc)) from exc
            if body.name is not None:
                conn.execute(
                    "UPDATE my_decks SET name = ?, archetype = ? WHERE id = ?",
                    (body.name.strip(), (body.archetype or "").strip() or None, deck_id),
                )
                conn.commit()
                found = my_deck_detail(conn, deck_id)
            elif body.archived is not None:
                found = set_my_deck_archived(conn, deck_id, body.archived)
            else:
                raise HTTPException(400, "nothing to update")
        if found is None:
            raise HTTPException(404, "deck not found")
        return found

    @app.get("/api/sets")
    def sets(prerelease: int = 0) -> list[dict]:
        with connect(settings.database) as conn:
            rows = conn.execute(
                "SELECT code, name, released_at, limitless_code FROM sets ORDER BY released_at DESC"
            ).fetchall()
            found = [dict(row) for row in rows]
            if prerelease:
                found = [row for row in found if prerelease_available(conn, row["code"])]
        return found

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
                    SELECT slug, name, share, win_rate, count, icons
                    FROM archetypes WHERE limitless_code = ?
                    ORDER BY count DESC
                    """,
                    (code,),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT slug, name, share, win_rate, count, icons FROM archetypes ORDER BY count DESC"
                ).fetchall()
        return [dict(row) for row in rows]

    @app.post("/api/archetypes/refresh")
    def refresh(set: str) -> dict:
        with connect(settings.database) as conn:
            row = conn.execute("SELECT limitless_code FROM sets WHERE code = ?", (set,)).fetchone()
            if row is None or not row["limitless_code"]:
                raise HTTPException(404, "set has no Limitless code")
            count = refresh_archetypes(conn, row["limitless_code"])
            sets = load_sets(settings.game_cache_dir)
            catalog = load_catalog(settings.game_cache_dir, sets)
            import_logs(conn, settings.logs_dir, settings.player_name, sets, catalog)
        return {"count": count}

    @app.get("/api/home")
    def home_route(set: str | None = None, mode: str | None = None) -> dict:
        with connect(settings.database) as conn:
            return home_view(conn, _set_filter(set), _mode_filter(mode))

    @app.get("/api/rank")
    def rank_route() -> list[dict]:
        with connect(settings.database) as conn:
            return rank_history(conn)

    @app.post("/api/rank")
    def rank_save(body: RankEntry) -> dict:
        try:
            with connect(settings.database) as conn:
                return add_rank(conn, body.league, body.tier, body.points)
        except ValueError as exc:
            raise HTTPException(400, str(exc)) from exc

    @app.get("/api/art/{key}/prints")
    def art_prints(key: str) -> list[dict]:
        with connect(settings.database) as conn:
            return [_print_payload(item) for item in list_prints(conn, key)]

    @app.put("/api/art/{key}")
    def art_choose(key: str, body: ArtChoice) -> dict:
        chosen = CardPrint(body.set_code, body.number, body.name, body.rarity, image_url(body.set_code, body.number))
        with connect(settings.database) as conn:
            path = choose_print(conn, key, chosen, _art_dir(settings))
        return {"file": path.name}

    @app.get("/api/art/{key}")
    def art_image(key: str) -> FileResponse:
        with connect(settings.database) as conn:
            path = art_file(conn, key, _art_dir(settings))
        if path is None:
            raise HTTPException(404, "no art")
        return FileResponse(path, media_type="image/png")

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

    @app.post("/api/matches")
    def match_create(body: ManualMatch) -> dict:
        if body.result not in {"win", "loss"}:
            raise HTTPException(400, "result must be win or loss")
        if body.mode not in MODES:
            raise HTTPException(400, "mode must be ranked, prerelease, or casual")
        if body.coin_call not in {None, "", "heads", "tails"}:
            raise HTTPException(400, "coin call must be heads or tails")
        if body.coin_caller not in {None, "", "player", "opponent"}:
            raise HTTPException(400, "coin caller must be player or opponent")
        played_at = body.played_at or datetime.now().strftime("%Y-%m-%dT%H:%M:%S")
        try:
            with connect(settings.database) as conn:
                if body.set_code:
                    _require_set(conn, body.set_code)
                if body.prerelease_set:
                    _require_prerelease_set(conn, body.prerelease_set)
                return create_manual_match(
                    conn,
                    played_at=played_at,
                    result=body.result,
                    opponent=body.opponent or "",
                    mode=body.mode,
                    set_code=body.set_code,
                    prerelease_set=body.prerelease_set,
                    run_id=body.run_id,
                    won_coin=body.won_coin,
                    went_first=body.went_first,
                    coin_call=body.coin_call,
                    coin_caller=body.coin_caller,
                    player_deck=body.player_deck,
                    opponent_deck=body.opponent_deck,
                    reason=body.reason,
                )
        except ValueError as exc:
            raise HTTPException(400, str(exc)) from exc

    @app.get("/api/matches")
    def matches(set: str | None = None, mode: str | None = None) -> list[dict]:
        with connect(settings.database) as conn:
            return list_matches(conn, set, mode, settings.player_name)

    @app.get("/api/matches/{match_id}")
    def match_detail(match_id: int) -> dict:
        with connect(settings.database) as conn:
            payload = get_match(conn, match_id, settings.player_name)
        if payload is None:
            raise HTTPException(404, "match not found")
        payload["client_log"] = load_client_log(settings.logs_dir, payload["source_file"])
        return payload

    @app.patch("/api/matches/{match_id}")
    def match_update(match_id: int, body: MatchUpdate) -> dict:
        if body.mode is not None and body.mode not in MODES and body.mode != "":
            raise HTTPException(400, "mode must be ranked, prerelease, or casual")
        if body.coin_caller not in {None, "", "player", "opponent"}:
            raise HTTPException(400, "coin caller must be player or opponent")
        changes = body.model_dump(exclude_unset=True)
        try:
            with connect(settings.database) as conn:
                if changes.get("prerelease_set"):
                    _require_prerelease_set(conn, changes["prerelease_set"])
                payload = update_match(conn, match_id, player_name=settings.player_name, **changes)
        except ValueError as exc:
            raise HTTPException(400, str(exc)) from exc
        if payload is None:
            raise HTTPException(404, "match not found")
        return payload

    @app.delete("/api/matches/{match_id}")
    def match_delete(match_id: int) -> dict:
        with connect(settings.database) as conn:
            deleted = delete_match(conn, match_id)
        if deleted is None:
            raise HTTPException(404, "match not found")
        if not deleted:
            raise HTTPException(400, "only a match added by hand can be deleted")
        return {"deleted": match_id}

    @app.get("/api/prerelease/runs")
    def runs(set: str | None = None) -> list[dict]:
        with connect(settings.database) as conn:
            return list_runs(conn, set, settings.player_name)

    @app.post("/api/prerelease/runs")
    def run_create(body: RunCreate) -> dict:
        try:
            with connect(settings.database) as conn:
                _require_set(conn, body.set_code)
                return create_run(conn, body.set_code, body.deck_name)
        except ValueError as exc:
            raise HTTPException(400, str(exc)) from exc

    @app.patch("/api/prerelease/runs/{run_id}")
    def run_update(run_id: int, body: RunUpdate) -> dict:
        try:
            with connect(settings.database) as conn:
                payload = update_run(conn, run_id, body.deck_name, body.custom)
        except ValueError as exc:
            raise HTTPException(400, str(exc)) from exc
        if payload is None:
            raise HTTPException(404, "run not found")
        return payload

    @app.get("/api/prerelease/{set_code}/decks")
    def prerelease_list(set_code: str) -> dict:
        with connect(settings.database) as conn:
            _require_set(conn, set_code)
            return prerelease_info(conn, set_code)

    @app.put("/api/prerelease/{set_code}/decks")
    def prerelease_save(set_code: str, body: PrereleaseDecksBody) -> dict:
        with connect(settings.database) as conn:
            _require_set(conn, set_code)
            return save_prerelease(conn, set_code, body.names, body.available)

    return app


def _art_dir(settings: Config):
    return settings.database.parent / "art"


def _print_payload(item: CardPrint) -> dict:
    return {"set_code": item.set_code, "number": item.number, "name": item.name, "rarity": item.rarity}


def _set_filter(value: str | None) -> str | None:
    if not value or value == "all":
        return None
    return value


def _mode_filter(value: str | None) -> str | None:
    if not value or value == "all":
        return None
    return value


def _require_set(conn, set_code: str) -> None:
    row = conn.execute("SELECT 1 FROM sets WHERE code = ?", (set_code,)).fetchone()
    if row is None:
        raise HTTPException(404, "set not found")


def _require_prerelease_set(conn, set_code: str) -> None:
    _require_set(conn, set_code)
    if not prerelease_available(conn, set_code):
        raise HTTPException(400, "this set has no prerelease")


def _prepare(settings: Config) -> int:
    sets = load_sets(settings.game_cache_dir)
    catalog = load_catalog(settings.game_cache_dir, sets)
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
        return import_logs(conn, settings.logs_dir, settings.player_name, sets, catalog)
