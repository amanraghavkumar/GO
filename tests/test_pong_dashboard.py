import os

import pytest

from gameorbit.games.pong import GAME


def test_pong_in_state(snake_client):
    games = snake_client.get("/api/state").json()["games"]
    ids = [g["id"] for g in games]
    assert sorted(ids) == ["flappybird", "game_2048", "pong", "snake", "tictactoe"]  # all five games
    pong = next(g for g in games if g["id"] == "pong")
    assert pong["category"] == "Arcade" and pong["cover"] == "pong-cover.svg"


def test_pong_cover_served(snake_client):
    res = snake_client.get("/api/games/pong/cover")
    assert res.status_code == 200
    assert res.headers["content-type"].startswith("image/svg")


def test_pong_settings_cover_spec(snake_client):
    defs = snake_client.get("/api/games/pong/settings").json()["definitions"]
    keys = {d["key"] for d in defs}
    for expected in ("left_paddle_color", "right_paddle_color", "ball_color", "bg_color",
                     "court_color", "theme", "paddle_height", "paddle_width", "ball_radius",
                     "ball_speed", "win_score", "ai_difficulty", "sound_enabled",
                     "player_left_name", "player_right_name", "game_mode", "ai_side",
                     "control_scheme", "window_size", "fullscreen", "show_scores"):
        assert expected in keys, expected
    mode = next(d for d in defs if d["key"] == "game_mode")
    assert set(mode["options"]) == {"2player", "vs_ai"}
    diff = next(d for d in defs if d["key"] == "ai_difficulty")
    assert set(diff["options"]) == {"easy", "medium", "hard"}


def test_pong_setting_validation(snake_client):
    assert snake_client.put("/api/games/pong/settings", json={"ball_color": "red"}).status_code == 422
    assert snake_client.put("/api/games/pong/settings", json={"win_score": 2}).status_code == 422
    assert snake_client.put("/api/games/pong/settings", json={"ai_difficulty": "impossible"}).status_code == 422
    assert snake_client.put("/api/games/pong/settings", json={"paddle_height": 999}).status_code == 422
    ok = snake_client.put("/api/games/pong/settings",
                          json={"ball_color": "#00ff00", "win_score": 7, "game_mode": "vs_ai"})
    assert ok.status_code == 200
    assert ok.json()["values"]["win_score"] == 7


def test_pong_settings_persist(snake_client, settings_manager):
    snake_client.put("/api/games/pong/settings", json={"player_left_name": "Ada", "theme": "light"})
    from gameorbit.settings import GameSettingsManager
    fresh = GameSettingsManager(settings_manager.paths).get(GAME)
    assert fresh["player_left_name"] == "Ada" and fresh["theme"] == "light"
    snake_client.post("/api/games/pong/settings/reset")
    assert GameSettingsManager(settings_manager.paths).get(GAME)["player_left_name"] == "Player 1"


@pytest.mark.skipif(os.environ.get("GAMEORBIT_SKIP_GAME_LAUNCH"), reason="headless launch test")
def test_launch_stop_pong_headless(snake_client, monkeypatch):
    monkeypatch.setenv("SDL_VIDEODRIVER", "dummy")
    monkeypatch.setenv("SDL_AUDIODRIVER", "dummy")
    res = snake_client.post("/api/games/pong/launch")
    assert res.status_code == 200, res.text
    assert snake_client.get("/api/games/pong/status").json()["running"] is True
    assert snake_client.post("/api/games/pong/launch").status_code == 409  # no duplicates
    # All three games run independently.
    assert snake_client.post("/api/games/snake/launch").status_code == 200
    assert snake_client.post("/api/games/tictactoe/launch").status_code == 200
    assert snake_client.get("/api/health").json()["running"] == ["pong", "snake", "tictactoe"]
    for game_id in ("pong", "snake", "tictactoe"):
        assert snake_client.post(f"/api/games/{game_id}/stop").status_code == 200
    assert snake_client.get("/api/health").json()["running"] == []
