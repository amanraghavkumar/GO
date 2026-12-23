import os

import pytest

from gameorbit.games.game2048 import GAME


def test_game2048_in_state(snake_client):
    games = snake_client.get("/api/state").json()["games"]
    assert sorted(g["id"] for g in games) == ["flappybird", "game_2048", "pong", "snake", "tictactoe"]  # all five
    game = next(g for g in games if g["id"] == "game_2048")
    assert game["name"] == "2048" and game["cover"] == "2048-cover.svg"


def test_game2048_cover_served(snake_client):
    res = snake_client.get("/api/games/game_2048/cover")
    assert res.status_code == 200
    assert res.headers["content-type"].startswith("image/svg")


def test_game2048_settings_cover_spec(snake_client):
    defs = snake_client.get("/api/games/game_2048/settings").json()["definitions"]
    keys = {d["key"] for d in defs}
    for expected in ("board_size", "board_bg_color", "grid_color", "theme", "text_color",
                     "tile_palette", "tile_shape", "animation_speed", "animate",
                     "starting_tiles", "four_probability", "target", "undo_enabled",
                     "sound_enabled", "volume", "control", "window_size", "fullscreen",
                     "show_score", "show_best"):
        assert expected in keys, expected
    size = next(d for d in defs if d["key"] == "board_size")
    assert set(size["options"]) == {"3", "4", "5"}
    target = next(d for d in defs if d["key"] == "target")
    assert set(target["options"]) == {"512", "1024", "2048", "4096"}


def test_game2048_setting_validation(snake_client):
    assert snake_client.put("/api/games/game_2048/settings", json={"board_size": "6"}).status_code == 422
    assert snake_client.put("/api/games/game_2048/settings", json={"target": "100"}).status_code == 422
    assert snake_client.put("/api/games/game_2048/settings", json={"four_probability": 99}).status_code == 422
    assert snake_client.put("/api/games/game_2048/settings", json={"grid_color": "grey"}).status_code == 422
    ok = snake_client.put("/api/games/game_2048/settings",
                          json={"board_size": "5", "target": "1024", "tile_palette": "neon"})
    assert ok.status_code == 200
    assert ok.json()["values"]["board_size"] == "5"


def test_game2048_settings_persist(snake_client, settings_manager):
    snake_client.put("/api/games/game_2048/settings", json={"theme": "dark", "tile_palette": "pastel"})
    from gameorbit.settings import GameSettingsManager
    fresh = GameSettingsManager(settings_manager.paths).get(GAME)
    assert fresh["theme"] == "dark" and fresh["tile_palette"] == "pastel"
    snake_client.post("/api/games/game_2048/settings/reset")
    assert GameSettingsManager(settings_manager.paths).get(GAME)["theme"] == "light"


def test_best_score_helpers_validate_data(tmp_path):
    from gameorbit.config import Paths
    from gameorbit.games.game2048.game import load_best_score, save_best_score

    paths = Paths(tmp_path / "home")
    assert load_best_score(paths) == 0
    save_best_score(paths, 42)
    assert load_best_score(paths) == 42
    paths.game_data_file("game_2048", "bestscore.json").write_text("not-a-number")
    assert load_best_score(paths) == 0


@pytest.mark.skipif(os.environ.get("GAMEORBIT_SKIP_GAME_LAUNCH"), reason="headless launch test")
def test_launch_stop_game2048_headless(snake_client, monkeypatch):
    monkeypatch.setenv("SDL_VIDEODRIVER", "dummy")
    monkeypatch.setenv("SDL_AUDIODRIVER", "dummy")
    res = snake_client.post("/api/games/game_2048/launch")
    assert res.status_code == 200, res.text
    assert snake_client.get("/api/games/game_2048/status").json()["running"] is True
    assert snake_client.post("/api/games/game_2048/launch").status_code == 409  # no duplicates
    for game_id in ("flappybird", "pong", "snake", "tictactoe"):
        assert snake_client.post(f"/api/games/{game_id}/launch").status_code == 200
    assert sorted(snake_client.get("/api/health").json()["running"]) == \
        ["flappybird", "game_2048", "pong", "snake", "tictactoe"]
    for game_id in ("game_2048", "flappybird", "pong", "snake", "tictactoe"):
        assert snake_client.post(f"/api/games/{game_id}/stop").status_code == 200
    assert snake_client.get("/api/health").json()["running"] == []
