"""Live settings: a running 2048 process polls the dashboard over HTTP.

Mirrors the Flappy Bird live test. The poller used by
``gameorbit.games.game2048.game`` is the shared ``LiveSettingsPoller``,
keyed by the game id ``game_2048``.
"""

import threading
import time

import pytest
import uvicorn

from gameorbit.dashboard.app import create_app
from gameorbit.games.game2048 import GAME
from gameorbit.games.snake.live import LiveSettingsPoller
from gameorbit.preferences import PreferencesManager
from gameorbit.settings import GameSettingsManager
from gameorbit.themes import ThemeManager


@pytest.fixture()
def g2048_server(snake_registry, settings_manager, prefs_manager, paths):
    app = create_app(snake_registry, settings_manager=settings_manager,
                     preferences_manager=prefs_manager, paths=paths,
                     theme_manager=ThemeManager())
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=0, log_level="error"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    deadline = time.time() + 10
    while not server.started and time.time() < deadline:
        time.sleep(0.05)
    assert server.started
    yield f"http://127.0.0.1:{server.servers[0].sockets[0].getsockname()[1]}"
    server.should_exit = True
    thread.join(timeout=5)


def test_game2048_poller_detects_live_change(g2048_server, settings_manager):
    poller = LiveSettingsPoller("game_2048", base_url=g2048_server, interval=0.05)
    first = poller.poll(time.monotonic())
    assert first is not None
    assert first["board_size"] == "4"  # choice settings are strings
    assert first["target"] == "2048"
    # No change -> no re-fetch.
    assert poller.poll(time.monotonic()) is None

    settings_manager.update(GAME, {"tile_palette": "dark", "animation_speed": 250,
                                   "board_size": "5", "target": "4096"})
    time.sleep(0.1)
    updated = poller.poll(time.monotonic())
    assert updated is not None
    assert updated["tile_palette"] == "dark"
    assert updated["animation_speed"] == 250
    assert updated["board_size"] == "5"
    assert updated["target"] == "4096"


def test_game2048_poller_disabled_without_dashboard_url(monkeypatch):
    monkeypatch.delenv("GAMEORBIT_DASHBOARD_URL", raising=False)
    assert not LiveSettingsPoller("game_2048").enabled
