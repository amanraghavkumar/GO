"""Live settings: a running Tic Tac Toe process polls the dashboard over HTTP."""

import threading
import time

import pytest
import uvicorn

from gameorbit.dashboard.app import create_app
from gameorbit.games.snake.live import LiveSettingsPoller
from gameorbit.games.tictactoe import GAME
from gameorbit.preferences import PreferencesManager
from gameorbit.settings import GameSettingsManager
from gameorbit.themes import ThemeManager


@pytest.fixture()
def ttt_server(snake_registry, settings_manager, prefs_manager, paths):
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


def test_tictactoe_poller_detects_live_change(ttt_server, settings_manager):
    poller = LiveSettingsPoller("tictactoe", base_url=ttt_server, interval=0.05)
    first = poller.poll(time.monotonic())
    assert first is not None and first["theme"] == "dark"
    assert poller.poll(time.monotonic()) is None

    settings_manager.update(GAME, {"theme": "light", "game_mode": "vs_ai", "ai_difficulty": "hard"})
    time.sleep(0.1)
    updated = poller.poll(time.monotonic())
    assert updated is not None
    assert updated["theme"] == "light"
    assert updated["game_mode"] == "vs_ai"
    assert updated["ai_difficulty"] == "hard"
