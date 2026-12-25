"""GameOrbit — a local game-launching platform.

Two ways to use it::

    import gameorbit
    gameorbit.launch()             # the dashboard: pick any game
    gameorbit.launch("snake")      # one game, no dashboard
    gameorbit.play("snake")        # same thing, reads better

``launch()`` with no argument starts the local dashboard server and opens
the browser. ``launch("<game-id>")`` skips the dashboard entirely and runs
that one game with the settings saved from the dashboard.
"""

from __future__ import annotations

import logging
import socket
import threading
import time
import webbrowser
from dataclasses import dataclass, field
from pathlib import Path

__version__ = "0.8.0"

__all__ = [
    "__version__",
    "launch",
    "play",
    "list_games",
    "LaunchHandle",
    "GameRegistry",
    "UnknownGameError",
    "default_registry",
]

logger = logging.getLogger("gameorbit")

_LOOPBACK_HOSTS = {"127.0.0.1", "localhost", "::1"}


def find_available_port(start_port: int = 8765, host: str = "127.0.0.1", attempts: int = 20) -> int:
    """Return ``start_port`` if free, otherwise the next free port."""
    for candidate in range(start_port, start_port + attempts):
        with socket.socket(socket.AF_INET6 if ":" in host else socket.AF_INET, socket.SOCK_STREAM) as sock:
            try:
                sock.bind((host, candidate))
            except OSError:
                continue
            return candidate
    raise RuntimeError(f"No free port found starting at {start_port} on {host}")


@dataclass
class LaunchHandle:
    """Handle for a dashboard started with ``block=False``."""

    url: str
    host: str
    port: int
    thread: threading.Thread
    server: object = field(repr=False)

    def shutdown(self) -> None:
        server = getattr(self.server, "should_exit", None)
        if server is not None:
            self.server.should_exit = True  # type: ignore[attr-defined]
        self.thread.join(timeout=10)


def _run_server(server, url: str, open_browser: bool) -> None:
    if open_browser:
        threading.Timer(0.6, lambda: webbrowser.open(url, new=2)).start()
    server.run()


class UnknownGameError(KeyError):
    """Raised when a game id passed to ``launch()`` is not registered."""

    def __init__(self, game_id: str, available: list[str]) -> None:
        self.game_id = game_id
        self.available = available
        hint = ", ".join(available) if available else "none found"
        super().__init__(f"Unknown game {game_id!r}. Available: {hint}")


def list_games() -> list[str]:
    """Return the ids of every registered game, e.g. ``["snake", ...]``."""
    from gameorbit.discovery import discover_games
    from gameorbit.registry import default_registry

    discover_games()
    return sorted(game.id for game in default_registry.all())


def launch(
    game: str | None = None,
    host: str = "127.0.0.1",
    port: int = 8765,
    *,
    open_browser: bool = True,
    block: bool = True,
):
    """Start GameOrbit.

    ``launch()`` opens the dashboard (pick any game there).
    ``launch("<game-id>")`` runs that single game directly — no dashboard,
    no browser, no server — using the settings saved from the dashboard.

    ``block=False`` only applies to dashboard mode; a single game always
    runs until you close its window.
    """
    if game is not None:
        return _play_game(game)

    if host not in _LOOPBACK_HOSTS:
        raise ValueError(f"GameOrbit binds to localhost only (got {host!r})")
    if not (1 <= port <= 65535):
        raise ValueError("port must be between 1 and 65535")

    import uvicorn

    from gameorbit.config import get_paths
    from gameorbit.dashboard.app import create_app
    from gameorbit.discovery import discover_games

    paths = get_paths()
    paths.ensure_dirs()
    discover_games()

    actual_port = find_available_port(port, host)
    if actual_port != port:
        logger.warning("Port %s busy; using %s instead", port, actual_port)

    app = create_app(dashboard_url=f"http://{host}:{actual_port}")
    config = uvicorn.Config(app, host=host, port=actual_port, log_level="info")
    server = uvicorn.Server(config)
    url = f"http://{host}:{actual_port}/"

    if block:
        threading.Timer(0.6, lambda: webbrowser.open(url, new=2) if open_browser else None).start()
        server.run()
        return None

    thread = threading.Thread(target=_run_server, args=(server, url, open_browser), daemon=True, name="gameorbit-dashboard")
    thread.start()
    # Wait until uvicorn accepts connections (or fails fast).
    deadline = time.time() + 10
    while time.time() < deadline:
        if server.started:
            break
        if not thread.is_alive():
            raise RuntimeError("Dashboard server failed to start")
        time.sleep(0.05)
    if open_browser:
        webbrowser.open(url, new=2)
    return LaunchHandle(url=url, host=host, port=actual_port, thread=thread, server=server)


def _play_game(game_id: str) -> int:
    """Run one game in this process with its saved settings."""
    from gameorbit.discovery import discover_games
    from gameorbit.registry import default_registry
    from gameorbit.runner import load_entrypoint
    from gameorbit.settings import GameSettingsManager

    if not isinstance(game_id, str) or not game_id.strip():
        raise ValueError("game id must be a non-empty string")
    game_id = game_id.strip().lower()

    discover_games()
    definition = default_registry.get(game_id)
    if definition is None:
        available = sorted(g.id for g in default_registry.all())
        # Be kind about near-misses: "Snake" works, "snak" suggests snake.
        close = [g for g in available if g.startswith(game_id[:3])]
        raise UnknownGameError(game_id, close or available)

    entrypoint = load_entrypoint(definition.entrypoint)
    settings = GameSettingsManager().get(definition)
    logger.info("Starting %s (%s)", definition.name, game_id)
    result = entrypoint(settings)
    return int(result) if isinstance(result, int) else 0


def play(game_id: str) -> int:
    """Alias for ``launch(game_id)`` — runs one game, no dashboard."""
    return _play_game(game_id)