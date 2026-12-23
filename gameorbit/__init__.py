"""GameOrbit — a local game-launching platform.

Usage (the only code a user needs)::

    import gameorbit
    gameorbit.launch()

``launch()`` starts the local dashboard server and opens the default
browser. No game name is ever required: the dashboard always opens the
game-selection screen.
"""

from __future__ import annotations

import logging
import socket
import threading
import time
import webbrowser
from dataclasses import dataclass, field
from pathlib import Path

__version__ = "0.7.0"

__all__ = ["__version__", "launch", "LaunchHandle", "GameRegistry", "default_registry"]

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


def launch(
    host: str = "127.0.0.1",
    port: int = 8765,
    *,
    open_browser: bool = True,
    block: bool = True,
):
    """Start the GameOrbit dashboard and (by default) open the browser.

    This always opens the game-selection dashboard — never a specific
    game. Parameters exist only for embedding/testing; the plain
    ``gameorbit.launch()`` call needs no arguments.
    """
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
