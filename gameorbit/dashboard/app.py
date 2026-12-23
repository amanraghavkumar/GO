"""FastAPI dashboard backend.

The browser never touches game processes directly. It talks only to
this API and the WebSocket hub; the :class:`GameLauncher` supervises
real desktop game processes. All routes are localhost-only by
construction (``launch()`` enforces loopback binding) and validated
with Pydantic.
"""

from __future__ import annotations

import asyncio
import json
import logging
import mimetypes
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Query, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from pydantic import BaseModel, Field

from gameorbit.config import Paths, get_paths
from gameorbit.launcher import (
    GameAlreadyRunningError, GameLauncher, GameNotFoundError, GameNotRunningError,
)
from gameorbit.preferences import PreferencesManager
from gameorbit.registry import GameDefinition, GameRegistry, default_registry
from gameorbit.settings import GameSettingsManager, SettingsError
from gameorbit.themes import Theme, ThemeManager

logger = logging.getLogger("gameorbit.dashboard")

STATIC_DIR = Path(__file__).parent / "static"
_LOOPBACK_ORIGINS = ("http://127.0.0.1", "http://localhost", "http://[::1]")


def _origin_allowed(origin: str | None) -> bool:
    if not origin:  # local file / non-browser clients in tests
        return True
    return any(origin == o or origin.startswith(o + ":") for o in _LOOPBACK_ORIGINS)


class WebSocketHub:
    """Broadcasts launcher events to every connected dashboard tab."""

    def __init__(self) -> None:
        self._clients: set[WebSocket] = set()
        self._lock = asyncio.Lock()
        self._loop: asyncio.AbstractEventLoop | None = None
        self._pending: list[tuple[str, dict]] = []

    async def connect(self, ws: WebSocket) -> None:
        self._loop = asyncio.get_running_loop()
        await ws.accept()
        async with self._lock:
            self._clients.add(ws)

    async def disconnect(self, ws: WebSocket) -> None:
        async with self._lock:
            self._clients.discard(ws)

    async def broadcast(self, event: str, payload: dict) -> None:
        dead: list[WebSocket] = []
        async with self._lock:
            clients = list(self._clients)
        for ws in clients:
            try:
                await ws.send_json({"type": event, **payload})
            except Exception:
                dead.append(ws)
        for ws in dead:
            await self.disconnect(ws)

    def emit_sync(self, event: str, payload: dict) -> None:
        """Thread-safe entry point for the launcher's monitor threads."""
        loop = self._loop
        if loop is not None and loop.is_running():
            asyncio.run_coroutine_threadsafe(self.broadcast(event, payload), loop)
        else:
            self._pending.append((event, payload))  # drained on next connect

    async def drain_pending(self) -> None:
        pending, self._pending = self._pending, []
        for event, payload in pending:
            await self.broadcast(event, payload)


class GameSummary(BaseModel):
    id: str
    name: str
    description: str = ""
    category: str
    version: str = "1.0.0"
    author: str = ""
    tags: list[str] = Field(default_factory=list)
    cover: str | None = None
    favorited: bool = False
    running: bool = False
    settings_count: int = 0


class UpdatePreferencesRequest(BaseModel):
    open_browser: bool | None = None


class SetThemeRequest(BaseModel):
    theme: str = Field(min_length=1, max_length=40)


def _cover_data_uri(game_id: str, cover: str | None) -> str | None:
    """Cover art as a data URI, for the offline bootstrap embed.

    Mirrors the lookup order of the cover endpoint: user-supplied covers
    first, then the package's own ``assets`` dir (resolved via the game
    id, falling back to the entrypoint module tail, e.g. ``game2048``).
    """
    if not cover:
        return None
    import base64

    from gameorbit.config import get_paths

    # Package dir is usually the game id, but ids must start with a
    # letter, so "game_2048" lives in package "game2048": try both.
    package_dirs = {game_id, game_id.replace("_", "")}
    candidates = [(get_paths().assets_dir / cover).resolve()] + [
        (Path(__file__).resolve().parents[1] / "games" / pkg / "assets" / cover).resolve()
        for pkg in package_dirs
    ]
    for target in candidates:
        try:
            if target.is_file():
                raw = target.read_bytes()
                media = mimetypes.guess_type(str(target))[0] or "image/png"
                return f"data:{media};base64,{base64.b64encode(raw).decode('ascii')}"
        except OSError:
            continue
    return None


def _summary(game: GameDefinition, *, favorites: set[str], launcher: GameLauncher) -> GameSummary:
    return GameSummary(
        id=game.id, name=game.name, description=game.description, category=game.category,
        version=game.version, author=game.author, tags=game.tags, cover=game.cover,
        favorited=game.id in favorites, running=launcher.is_running(game.id),
        settings_count=len(game.settings),
    )


def create_app(
    registry: GameRegistry | None = None,
    *,
    settings_manager: GameSettingsManager | None = None,
    preferences_manager: PreferencesManager | None = None,
    launcher: GameLauncher | None = None,
    paths: Paths | None = None,
    theme_manager: ThemeManager | None = None,
    dashboard_url: str | None = None,
) -> FastAPI:
    # NB: explicit "is None" checks — an empty GameRegistry is falsy
    # (it defines __len__), so `registry or default_registry` would
    # silently discard a caller-supplied empty registry.
    if registry is None:
        registry = default_registry
    if paths is None:
        paths = get_paths()
    if settings_manager is None:
        settings_manager = GameSettingsManager(paths)
    if preferences_manager is None:
        preferences_manager = PreferencesManager(paths)
    if theme_manager is None:
        theme_manager = ThemeManager()
    hub = WebSocketHub()
    if launcher is None:
        launcher = GameLauncher(registry=registry, settings_manager=settings_manager,
                                on_event=hub.emit_sync, dashboard_url=dashboard_url)
    else:
        launcher.on_event = hub.emit_sync
        if dashboard_url:
            launcher.dashboard_url = dashboard_url

    @asynccontextmanager
    async def _lifespan(_app: FastAPI):
        yield
        # Stop every running game so a dashboard shutdown never leaves
        # orphaned game windows behind.
        launcher.stop_all()

    app = FastAPI(title="GameOrbit Dashboard", version="0.6.5", docs_url="/api/docs", lifespan=_lifespan)
    app.state.registry = registry
    app.state.launcher = launcher
    app.state.hub = hub

    @app.middleware("http")
    async def _reject_cross_origin_mutations(request: Request, call_next):
        # The server binds loopback only, but a web page open in the user's
        # browser could still issue cross-origin "simple" requests (e.g.
        # POST /api/games/{id}/launch needs no body). Reject state-changing
        # requests whose Origin is not loopback — same rule as the
        # WebSocket. Requests with no Origin (curl, tests, same-origin
        # fetch with no Origin header) are unaffected.
        if request.method in {"POST", "PUT", "PATCH", "DELETE"}:
            origin = request.headers.get("origin")
            if origin and not _origin_allowed(origin):
                return JSONResponse(status_code=403, content={"detail": "Cross-origin requests are not allowed"})
        return await call_next(request)

    def _require_game(game_id: str) -> GameDefinition:
        game = registry.get(game_id)
        if game is None:
            raise HTTPException(status_code=404, detail=f"Game not found: {game_id}")
        return game

    # -- frontend --------------------------------------------------------
    @app.get("/", include_in_schema=False)
    async def index() -> HTMLResponse:
        # Serve the page with its CSS/JS inlined and the initial state
        # embedded as bootstrap data. The static files stay the single
        # source of truth, but this makes the dashboard render its game
        # cards in sandboxed, no-network embeds (e.g. an iframe preview)
        # where subresource *and* API requests would fail. In a normal
        # browser the live fetch still wins and bootstrap is just a seed.
        html = (STATIC_DIR / "index.html").read_text(encoding="utf-8")
        css = (STATIC_DIR / "style.css").read_text(encoding="utf-8")
        js = (STATIC_DIR / "app.js").read_text(encoding="utf-8")
        bootstrap = _state_payload()
        bootstrap["games"] = [g.model_dump() for g in bootstrap["games"]]
        for entry in bootstrap["games"]:
            data_uri = _cover_data_uri(entry["id"], entry.get("cover"))
            if data_uri:
                entry["cover_data"] = data_uri
        html = html.replace(
            '<link rel="stylesheet" href="/static/style.css">',
            f"<style>\n{css}\n</style>", 1)
        html = html.replace(
            '<script src="/static/app.js"></script>',
            f'<script>window.__GAMEORBIT_BOOTSTRAP__ = {json.dumps(bootstrap)};</script>\n'
            f"<script>\n{js}\n</script>", 1)
        return HTMLResponse(html, headers={"Cache-Control": "no-store"})

    @app.get("/static/{path:path}", include_in_schema=False)
    async def static_files(path: str) -> FileResponse:
        target = (STATIC_DIR / path).resolve()
        if STATIC_DIR.resolve() not in target.parents or not target.is_file():
            raise HTTPException(status_code=404, detail="Not found")
        return FileResponse(target, media_type=mimetypes.guess_type(str(target))[0] or "application/octet-stream")

    # -- health / state -------------------------------------------------
    @app.get("/api/health")
    async def health() -> dict:
        from gameorbit import __version__

        return {
            "status": "ok",
            "version": __version__,
            "games": len(registry),
            "running": launcher.running_ids(),
        }

    def _state_payload() -> dict:
        prefs = preferences_manager.load()
        return {
            "games": [_summary(g, favorites=set(prefs.favorites), launcher=launcher) for g in registry.all()],
            "categories": registry.categories(),
            "favorites": prefs.favorites,
            "recently_played": prefs.recently_played,
            "theme": prefs.theme,
            "preferences": prefs.model_dump(),
            "themes": [{"id": t.id, "name": t.name, "variables": t.variables} for t in theme_manager.all()],
        }

    @app.get("/api/state")
    async def state() -> dict:
        return _state_payload()

    # -- games ----------------------------------------------------------
    @app.get("/api/games")
    async def list_games(query: str = Query(default="", max_length=120), category: str = Query(default="")) -> list[GameSummary]:
        prefs = preferences_manager.load()
        return [_summary(g, favorites=set(prefs.favorites), launcher=launcher)
                for g in registry.search(query, category)]

    @app.get("/api/games/{game_id}")
    async def get_game(game_id: str) -> dict:
        game = _require_game(game_id)
        return {"game": _summary(game, favorites={f for f in preferences_manager.load().favorites}, launcher=launcher),
                "settings_definitions": [s.model_dump() for s in game.settings]}

    @app.get("/api/games/{game_id}/cover", include_in_schema=False)
    async def get_cover(game_id: str):
        game = _require_game(game_id)
        if not game.cover:
            raise HTTPException(status_code=404, detail="Game has no cover art")
        # User-supplied covers first, then covers shipped with the game package.
        # The package directory usually matches the game id, but the module
        # tail of the entrypoint is authoritative when they differ
        # (e.g. game id "game_2048" lives in package "game2048").
        package_dirs = [game_id]
        module_tail = game.entrypoint.split(":", 1)[0].rstrip(".").rsplit(".", 1)[-1]
        if module_tail and module_tail != game_id:
            package_dirs.append(module_tail)
        candidates = [(paths.assets_dir / game.cover).resolve()] + [
            (Path(__file__).resolve().parents[1] / "games" / pkg / "assets" / game.cover).resolve()
            for pkg in package_dirs
        ]
        for target in candidates:
            if target.is_file():
                return FileResponse(target, media_type=mimetypes.guess_type(str(target))[0] or "image/png")
        raise HTTPException(status_code=404, detail="Cover not found")

    # -- settings -------------------------------------------------------
    @app.get("/api/games/{game_id}/settings")
    async def get_settings(game_id: str) -> dict:
        game = _require_game(game_id)
        return {"definitions": [s.model_dump() for s in game.settings],
                "values": settings_manager.get(game),
                "version": settings_manager.version(game_id)}

    @app.put("/api/games/{game_id}/settings")
    async def put_settings(game_id: str, patch: dict[str, Any]) -> dict:
        game = _require_game(game_id)
        try:
            values = settings_manager.update(game, patch)
        except SettingsError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        # Notify other tabs / the running game (polls REST) of the change.
        await hub.broadcast("settings_updated", {"game_id": game_id, "version": settings_manager.version(game_id)})
        return {"values": values, "version": settings_manager.version(game_id)}

    # -- saved themes (named per-game settings snapshots) ---------------
    @app.get("/api/games/{game_id}/saved-themes")
    async def list_saved_themes(game_id: str) -> list[str]:
        _require_game(game_id)
        return settings_manager.list_named_themes(game_id)

    @app.post("/api/games/{game_id}/saved-themes")
    async def save_saved_theme(game_id: str, req: dict[str, Any]) -> dict:
        game = _require_game(game_id)
        name = str(req.get("name", "")).strip()
        try:
            values = settings_manager.save_named_theme(game, name)
        except SettingsError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        return {"name": name, "values": values}

    @app.post("/api/games/{game_id}/saved-themes/{name}/apply")
    async def apply_saved_theme(game_id: str, name: str) -> dict:
        game = _require_game(game_id)
        try:
            values = settings_manager.load_named_theme(game, name)
        except SettingsError as exc:
            raise HTTPException(status_code=404 if "not found" in str(exc) else 422, detail=str(exc)) from exc
        return {"name": name, "values": values, "version": settings_manager.version(game_id)}

    @app.delete("/api/games/{game_id}/saved-themes/{name}")
    async def delete_saved_theme(game_id: str, name: str) -> dict:
        _require_game(game_id)
        settings_manager.delete_named_theme(game_id, name)
        return {"deleted": name}

    @app.post("/api/games/{game_id}/settings/reset")
    async def reset_settings(game_id: str) -> dict:
        game = _require_game(game_id)
        return {"values": settings_manager.reset(game)}

    # -- lifecycle ------------------------------------------------------
    @app.post("/api/games/{game_id}/launch")
    async def launch_game(game_id: str) -> dict:
        _require_game(game_id)
        try:
            result = launcher.launch(game_id)
        except GameNotFoundError:
            raise HTTPException(status_code=404, detail="Game not found") from None
        except GameAlreadyRunningError:
            raise HTTPException(status_code=409, detail=f"Game already running: {game_id}") from None
        preferences_manager.record_played(game_id)
        return {"game_id": result.game_id, "pid": result.pid, "started_at": result.started_at}

    @app.post("/api/games/{game_id}/stop")
    async def stop_game(game_id: str) -> dict:
        _require_game(game_id)
        try:
            launcher.stop(game_id)
        except GameNotRunningError:
            raise HTTPException(status_code=409, detail=f"Game is not running: {game_id}") from None
        return {"game_id": game_id, "running": False}

    @app.post("/api/games/{game_id}/restart")
    async def restart_game(game_id: str) -> dict:
        _require_game(game_id)
        try:
            result = launcher.restart(game_id)
        except GameNotFoundError:
            raise HTTPException(status_code=404, detail="Game not found") from None
        preferences_manager.record_played(game_id)
        return {"game_id": result.game_id, "pid": result.pid, "started_at": result.started_at}

    @app.get("/api/games/{game_id}/status")
    async def game_status(game_id: str) -> dict:
        _require_game(game_id)
        return launcher.status(game_id)

    # -- favorites / preferences / themes -------------------------------
    @app.post("/api/games/{game_id}/favorite")
    async def toggle_favorite(game_id: str) -> dict:
        _require_game(game_id)
        return {"game_id": game_id, "favorited": preferences_manager.toggle_favorite(game_id)}

    @app.get("/api/favorites")
    async def favorites() -> list[str]:
        return preferences_manager.load().favorites

    @app.get("/api/recently-played")
    async def recently_played() -> list[dict]:
        return preferences_manager.load().recently_played

    @app.get("/api/preferences")
    async def get_preferences() -> dict:
        return preferences_manager.load().model_dump()

    @app.put("/api/preferences")
    async def put_preferences(req: UpdatePreferencesRequest) -> dict:
        patch = {k: v for k, v in req.model_dump().items() if v is not None}
        return preferences_manager.update(patch).model_dump()

    @app.get("/api/themes")
    async def list_themes() -> list[dict]:
        return [{"id": t.id, "name": t.name, "variables": t.variables} for t in theme_manager.all()]

    @app.put("/api/themes")
    async def set_theme(req: SetThemeRequest) -> dict:
        if not theme_manager.is_valid(req.theme):
            raise HTTPException(status_code=422, detail=f"Unknown theme: {req.theme}")
        preferences_manager.set_theme(req.theme)
        theme = theme_manager.get(req.theme)
        return {"id": theme.id, "name": theme.name, "variables": theme.variables}

    # -- websocket ------------------------------------------------------
    @app.websocket("/ws")
    async def websocket(ws: WebSocket) -> None:
        if not _origin_allowed(ws.headers.get("origin")):
            await ws.close(code=4403)
            return
        await hub.connect(ws)
        await ws.send_json({"type": "hello", "games": len(registry), "running": launcher.running_ids()})
        await hub.drain_pending()
        try:
            while True:
                data = await ws.receive_text()
                if data.strip() == "ping":
                    await ws.send_json({"type": "pong"})
        except WebSocketDisconnect:
            pass
        finally:
            await hub.disconnect(ws)

    return app
