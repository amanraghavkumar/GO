import os

import pytest

from gameorbit.games.flappybird import GAME


def test_flappybird_in_state(snake_client):
    games = snake_client.get("/api/state").json()["games"]
    assert sorted(g["id"] for g in games) == ["flappybird", "game_2048", "pong", "snake", "tictactoe"]  # all five
    fb = next(g for g in games if g["id"] == "flappybird")
    assert fb["name"] == "Flappy Bird" and fb["cover"] == "flappybird-cover.svg"


def test_flappybird_cover_served(snake_client):
    res = snake_client.get("/api/games/flappybird/cover")
    assert res.status_code == 200
    assert res.headers["content-type"].startswith("image/svg")


def test_flappybird_settings_cover_spec(snake_client):
    defs = snake_client.get("/api/games/flappybird/settings").json()["definitions"]
    keys = {d["key"] for d in defs}
    for expected in ("bird_color", "bird_size", "bird_style", "bg_color", "ground_color",
                     "pipe_color", "pipe_style", "theme", "difficulty", "gravity",
                     "flap_strength", "pipe_speed", "pipe_gap", "pipe_spacing",
                     "sound_enabled", "volume", "control", "window_size", "fullscreen",
                     "show_score", "show_best"):
        assert expected in keys, expected
    theme = next(d for d in defs if d["key"] == "theme")
    assert set(theme["options"]) >= {"day", "sunset", "night", "custom"}
    difficulty = next(d for d in defs if d["key"] == "difficulty")
    assert set(difficulty["options"]) == {"easy", "medium", "hard"}


def test_flappybird_setting_validation(snake_client):
    assert snake_client.put("/api/games/flappybird/settings", json={"bird_color": "yellow"}).status_code == 422
    assert snake_client.put("/api/games/flappybird/settings", json={"gravity": 10}).status_code == 422
    assert snake_client.put("/api/games/flappybird/settings", json={"pipe_gap": 999}).status_code == 422
    assert snake_client.put("/api/games/flappybird/settings", json={"difficulty": "insane"}).status_code == 422
    assert snake_client.put("/api/games/flappybird/settings", json={"unknown": 1}).status_code == 422
    ok = snake_client.put("/api/games/flappybird/settings",
                          json={"bird_color": "#00ff00", "difficulty": "hard", "pipe_gap": 150})
    assert ok.status_code == 200
    assert ok.json()["values"]["difficulty"] == "hard"


def test_flappybird_settings_persist(snake_client, settings_manager):
    snake_client.put("/api/games/flappybird/settings", json={"theme": "night", "difficulty": "easy"})
    from gameorbit.settings import GameSettingsManager
    fresh = GameSettingsManager(settings_manager.paths).get(GAME)
    assert fresh["theme"] == "night" and fresh["difficulty"] == "easy"
    snake_client.post("/api/games/flappybird/settings/reset")
    assert GameSettingsManager(settings_manager.paths).get(GAME)["theme"] == "day"


def test_best_score_helpers_validate_data(tmp_path):
    from gameorbit.config import Paths
    from gameorbit.games.flappybird.game import load_best_score, save_best_score

    paths = Paths(tmp_path / "home")
    assert load_best_score(paths) == 0
    save_best_score(paths, 12)
    assert load_best_score(paths) == 12
    paths.game_data_file("flappybird", "bestscore.json").write_text("garbage")
    assert load_best_score(paths) == 0  # corrupt data falls back safely


@pytest.mark.skipif(os.environ.get("GAMEORBIT_SKIP_GAME_LAUNCH"), reason="headless launch test")
def test_launch_stop_flappybird_headless(snake_client, monkeypatch):
    monkeypatch.setenv("SDL_VIDEODRIVER", "dummy")
    monkeypatch.setenv("SDL_AUDIODRIVER", "dummy")
    res = snake_client.post("/api/games/flappybird/launch")
    assert res.status_code == 200, res.text
    assert snake_client.get("/api/games/flappybird/status").json()["running"] is True
    assert snake_client.post("/api/games/flappybird/launch").status_code == 409  # no duplicates
    for game_id in ("pong", "snake", "tictactoe"):
        assert snake_client.post(f"/api/games/{game_id}/launch").status_code == 200
    assert sorted(snake_client.get("/api/health").json()["running"]) == \
        ["flappybird", "pong", "snake", "tictactoe"]
    for game_id in ("flappybird", "pong", "snake", "tictactoe"):
        assert snake_client.post(f"/api/games/{game_id}/stop").status_code == 200
    assert snake_client.get("/api/health").json()["running"] == []
