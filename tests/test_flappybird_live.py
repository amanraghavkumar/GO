"""Live settings: a running Flappy Bird process polls the dashboard over HTTP."""

import threading
import time

import pytest
import uvicorn

from gameorbit.dashboard.app import create_app
from gameorbit.games.flappybird import GAME
from gameorbit.games.snake.live import LiveSettingsPoller
from gameorbit.preferences import PreferencesManager
from gameorbit.settings import GameSettingsManager
from gameorbit.themes import ThemeManager


@pytest.fixture()
def fb_server(snake_registry, settings_manager, prefs_manager, paths):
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


def test_flappybird_poller_detects_live_change(fb_server, settings_manager):
    poller = LiveSettingsPoller("flappybird", base_url=fb_server, interval=0.05)
    first = poller.poll(time.monotonic())
    assert first is not None and first["theme"] == "day"
    assert poller.poll(time.monotonic()) is None

    settings_manager.update(GAME, {"theme": "night", "difficulty": "hard", "bird_color": "#ff0000"})
    time.sleep(0.1)
    updated = poller.poll(time.monotonic())
    assert updated is not None
    assert updated["theme"] == "night"
    assert updated["difficulty"] == "hard"
    assert updated["bird_color"] == "#ff0000"
