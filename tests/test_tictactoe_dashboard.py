import os

import pytest

from gameorbit.games.tictactoe import GAME


def test_tictactoe_in_state(snake_client):
    games = snake_client.get("/api/state").json()["games"]
    ttt = next(g for g in games if g["id"] == "tictactoe")
    assert ttt["name"] == "Tic Tac Toe" and ttt["cover"] == "tictactoe-cover.svg"
    assert len(games) == 5  # all five games


def test_tictactoe_cover_served(snake_client):
    res = snake_client.get("/api/games/tictactoe/cover")
    assert res.status_code == 200
    assert res.headers["content-type"].startswith("image/svg")


def test_tictactoe_settings_cover_spec(snake_client):
    defs = snake_client.get("/api/games/tictactoe/settings").json()["definitions"]
    keys = {d["key"] for d in defs}
    for expected in ("x_color", "o_color", "bg_color", "grid_color", "border_color",
                     "theme", "player_x_name", "player_o_name", "sound_enabled",
                     "game_mode", "ai_difficulty", "highlight_style", "volume",
                     "window_size", "fullscreen", "show_grid"):
        assert expected in keys, expected
    theme = next(d for d in defs if d["key"] == "theme")
    assert set(theme["options"]) >= {"light", "dark", "custom"}
    mode = next(d for d in defs if d["key"] == "game_mode")
    assert set(mode["options"]) == {"2player", "vs_ai"}
    difficulty = next(d for d in defs if d["key"] == "ai_difficulty")
    assert set(difficulty["options"]) == {"easy", "medium", "hard"}


def test_tictactoe_setting_validation(snake_client):
    assert snake_client.put("/api/games/tictactoe/settings", json={"x_color": "blue"}).status_code == 422
    assert snake_client.put("/api/games/tictactoe/settings", json={"ai_difficulty": "impossible"}).status_code == 422
    assert snake_client.put("/api/games/tictactoe/settings", json={"game_mode": "online"}).status_code == 422
    assert snake_client.put("/api/games/tictactoe/settings", json={"volume": 500}).status_code == 422
    assert snake_client.put("/api/games/tictactoe/settings", json={"unknown_key": 1}).status_code == 422
    ok = snake_client.put("/api/games/tictactoe/settings",
                          json={"x_color": "#00ff00", "game_mode": "vs_ai", "ai_difficulty": "hard"})
    assert ok.status_code == 200
    assert ok.json()["values"]["game_mode"] == "vs_ai"


def test_tictactoe_settings_persist(snake_client, settings_manager):
    snake_client.put("/api/games/tictactoe/settings", json={"player_x_name": "Ada", "theme": "light"})
    from gameorbit.settings import GameSettingsManager
    fresh = GameSettingsManager(settings_manager.paths).get(GAME)
    assert fresh["player_x_name"] == "Ada" and fresh["theme"] == "light"
    snake_client.post("/api/games/tictactoe/settings/reset")
    assert GameSettingsManager(settings_manager.paths).get(GAME)["player_x_name"] == "Player X"


@pytest.mark.skipif(os.environ.get("GAMEORBIT_SKIP_GAME_LAUNCH"), reason="headless launch test")
def test_launch_stop_tictactoe_headless(snake_client, monkeypatch):
    monkeypatch.setenv("SDL_VIDEODRIVER", "dummy")
    monkeypatch.setenv("SDL_AUDIODRIVER", "dummy")
    res = snake_client.post("/api/games/tictactoe/launch")
    assert res.status_code == 200, res.text
    assert snake_client.get("/api/games/tictactoe/status").json()["running"] is True
    assert snake_client.post("/api/games/tictactoe/launch").status_code == 409  # no duplicates
    # Snake can launch independently alongside Tic Tac Toe.
    assert snake_client.post("/api/games/snake/launch").status_code == 200
    assert snake_client.get("/api/games/snake/status").json()["running"] is True
    assert snake_client.post("/api/games/tictactoe/stop").status_code == 200
    assert snake_client.post("/api/games/snake/stop").status_code == 200
    assert snake_client.get("/api/games/tictactoe/status").json()["running"] is False
