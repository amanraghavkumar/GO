"""Live settings: a running game process polls the dashboard over HTTP."""

import threading
import time

import pytest
import uvicorn

from gameorbit.dashboard.app import create_app
from gameorbit.games.snake.live import LiveSettingsPoller
from gameorbit.preferences import PreferencesManager
from gameorbit.settings import GameSettingsManager
from gameorbit.themes import ThemeManager


@pytest.fixture()
def live_server(snake_registry, settings_manager, prefs_manager, paths):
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


def test_poller_detects_change_and_deduplicates(live_server, settings_manager):
    from gameorbit.games.snake import GAME

    poller = LiveSettingsPoller("snake", base_url=live_server, interval=0.05)
    assert poller.enabled
    first = poller.poll(time.monotonic())
    assert first is not None and first["speed"] == 8  # initial defaults
    assert poller.poll(time.monotonic()) is None  # unchanged -> deduped

    settings_manager.update(GAME, {"snake_body_color": "#ff00ff", "speed": 21})
    time.sleep(0.1)
    updated = poller.poll(time.monotonic())
    assert updated is not None
    assert updated["snake_body_color"] == "#ff00ff" and updated["speed"] == 21
    assert poller.poll(time.monotonic()) is None


def test_poller_disabled_without_dashboard_url():
    poller = LiveSettingsPoller("snake", base_url="")
    assert not poller.enabled
    assert poller.poll(time.monotonic()) is None
