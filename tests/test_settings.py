import pytest

from gameorbit.settings import SettingsError
from conftest import make_definition


def test_defaults_when_unstored(settings_manager, registry):
    assert settings_manager.get(registry.get("demo"))["speed"] == 10


def test_update_and_persist(settings_manager, registry, tmp_path):
    game = registry.get("demo")
    values = settings_manager.update(game, {"speed": 20, "theme": "light"})
    assert values["speed"] == 20 and values["theme"] == "light"
    # A fresh manager reads the same file.
    from gameorbit.settings import GameSettingsManager
    assert GameSettingsManager(settings_manager.paths).get(game)["speed"] == 20


def test_unknown_key_rejected(settings_manager, registry):
    with pytest.raises(SettingsError):
        settings_manager.update(registry.get("demo"), {"nope": 1})


def test_range_enforced(settings_manager, registry):
    with pytest.raises(SettingsError):
        settings_manager.update(registry.get("demo"), {"speed": 99})


def test_choice_enforced(settings_manager, registry):
    with pytest.raises(SettingsError):
        settings_manager.update(registry.get("demo"), {"theme": "neon"})


def test_color_enforced(settings_manager, registry):
    with pytest.raises(SettingsError):
        settings_manager.update(registry.get("demo"), {"bg_color": "red"})


def test_reset(settings_manager, registry):
    game = registry.get("demo")
    settings_manager.update(game, {"speed": 3})
    assert settings_manager.reset(game)["speed"] == 10


def test_invalid_definition_rejected():
    # No other settings apply: a definition with no settings accepts no patch.
    from gameorbit.settings import GameSettingsManager
    game = make_definition("plain", settings=[])
    with pytest.raises(SettingsError):
        GameSettingsManager().update(game, {"anything": 1})
