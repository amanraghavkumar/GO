import os
import time

import pytest

from gameorbit.games.snake import GAME


def test_snake_in_state(snake_client):
    games = snake_client.get("/api/state").json()["games"]
    ids = [g["id"] for g in games]
    assert "snake" in ids and "tictactoe" in ids  # both registered games
    snake = next(g for g in games if g["id"] == "snake")
    assert snake["category"] == "Arcade" and snake["cover"] == "snake-cover.svg"


def test_snake_cover_served(snake_client):
    res = snake_client.get("/api/games/snake/cover")
    assert res.status_code == 200
    assert res.headers["content-type"].startswith("image/svg")


def test_snake_settings_cover_all_categories(snake_client):
    defs = snake_client.get("/api/games/snake/settings").json()["definitions"]
    groups = {d["group"] for d in defs}
    assert {"Appearance", "Gameplay", "Themes", "Audio", "Controls", "Display"} <= groups
    keys = {d["key"] for d in defs}
    for expected in ("bg_color", "snake_body_color", "snake_head_color", "food_color",
                     "grid_color", "border_color", "speed", "difficulty", "board_width",
                     "board_height", "starting_length", "food_mode", "wall_mode",
                     "theme", "sound_enabled", "music_enabled", "volume",
                     "control_scheme", "pause_key", "restart_key", "window_size",
                     "fullscreen", "show_score", "show_high_score", "show_ui"):
        assert expected in keys


def test_snake_setting_validation(snake_client):
    assert snake_client.put("/api/games/snake/settings", json={"bg_color": "not-a-color"}).status_code == 422
    assert snake_client.put("/api/games/snake/settings", json={"speed": 99}).status_code == 422
    assert snake_client.put("/api/games/snake/settings", json={"theme": "does-not-exist"}).status_code == 422
    ok = snake_client.put("/api/games/snake/settings", json={"snake_body_color": "#00ff00", "speed": 15})
    assert ok.status_code == 200
    assert ok.json()["values"]["snake_body_color"] == "#00ff00"
    assert ok.json()["version"] > 1


def test_settings_persist_and_reset(snake_client, settings_manager):
    snake_client.put("/api/games/snake/settings", json={"speed": 22})
    # A fresh manager over the same paths sees the stored value.
    from gameorbit.settings import GameSettingsManager
    assert GameSettingsManager(settings_manager.paths).get(GAME)["speed"] == 22
    assert snake_client.post("/api/games/snake/settings/reset").json()["values"]["speed"] == 8


def test_saved_theme_roundtrip(snake_client):
    snake_client.put("/api/games/snake/settings", json={"theme": "ocean_blue", "speed": 18})
    saved = snake_client.post("/api/games/snake/saved-themes", json={"name": "My Ocean"})
    assert saved.status_code == 200
    assert snake_client.get("/api/games/snake/saved-themes").json() == ["My Ocean"]
    snake_client.put("/api/games/snake/settings", json={"theme": "dark_mode", "speed": 5})
    loaded = snake_client.post("/api/games/snake/saved-themes/My%20Ocean/apply")
    assert loaded.status_code == 200
    assert loaded.json()["values"]["theme"] == "ocean_blue"
    assert snake_client.delete("/api/games/snake/saved-themes/My%20Ocean").status_code == 200
    assert snake_client.get("/api/games/snake/saved-themes").json() == []
    assert snake_client.post("/api/games/snake/saved-themes/bad%20%2Fname/apply").status_code in (404, 422)


@pytest.mark.skipif(os.environ.get("GAMEORBIT_SKIP_GAME_LAUNCH"), reason="headless launch test")
def test_launch_stop_snake_headless(snake_client, monkeypatch):
    monkeypatch.setenv("SDL_VIDEODRIVER", "dummy")
    monkeypatch.setenv("SDL_AUDIODRIVER", "dummy")
    res = snake_client.post("/api/games/snake/launch")
    assert res.status_code == 200, res.text
    assert snake_client.get("/api/games/snake/status").json()["running"] is True
    # Duplicate launch is rejected — no double processes.
    assert snake_client.post("/api/games/snake/launch").status_code == 409
    # Live settings change while running: accepted, no restart needed.
    live = snake_client.put("/api/games/snake/settings",
                            json={"snake_body_color": "#00ff00", "speed": 20})
    assert live.status_code == 200
    assert snake_client.get("/api/games/snake/status").json()["running"] is True
    assert snake_client.post("/api/games/snake/stop").status_code == 200
    assert snake_client.get("/api/games/snake/status").json()["running"] is False
