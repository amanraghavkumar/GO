import pytest

from gameorbit.registry import GameDefinition, GameRegistry, SettingDefinition
from conftest import make_definition


def test_register_and_search(registry):
    assert registry.get("demo").name == "Demo Game"
    assert [g.id for g in registry.search("demo")] == ["demo"]
    assert registry.search("nonexistent") == []
    assert registry.categories() == ["Arcade"]


def test_duplicate_registration_rejected(registry):
    with pytest.raises(ValueError):
        registry.register(make_definition())


def test_invalid_game_id_rejected():
    with pytest.raises(ValueError):
        GameDefinition(id="Bad ID!", name="X", entrypoint="m:f")


def test_invalid_entrypoint_rejected():
    with pytest.raises(ValueError):
        GameDefinition(id="ok", name="X", entrypoint="../evil")


def test_cover_must_be_basename():
    with pytest.raises(ValueError):
        GameDefinition(id="ok", name="X", entrypoint="m:f", cover="../secret.png")


def test_default_settings(registry):
    assert registry.get("demo").default_settings()["speed"] == 10


def test_choice_requires_options():
    with pytest.raises(ValueError):
        SettingDefinition(key="x", label="X", type="choice", default="a")


def test_discovery_finds_snake():
    from gameorbit.discovery import discover_games
    reg = GameRegistry()
    loaded = discover_games(reg, include_entry_points=False)
    assert "gameorbit.games.snake" in loaded
    snake = reg.get("snake")
    assert snake is not None and snake.category == "Arcade"
    assert snake.entrypoint == "gameorbit.games.snake:run"
    assert len(snake.settings) >= 25  # full customization surface
