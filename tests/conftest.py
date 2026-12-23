import json
import sys

import pytest

from gameorbit.config import Paths
from gameorbit.launcher import GameLauncher
from gameorbit.preferences import PreferencesManager
from gameorbit.registry import GameDefinition, GameRegistry, SettingDefinition
from gameorbit.settings import GameSettingsManager
from gameorbit.themes import ThemeManager


def make_definition(game_id="demo", **overrides) -> GameDefinition:
    data = dict(
        id=game_id, name="Demo Game", description="A test-only game",
        category="Arcade", entrypoint="tests.fake_games:run_demo",
        settings=[
            SettingDefinition(key="speed", label="Speed", type="range", default=10, minimum=1, maximum=30),
            SettingDefinition(key="theme", label="Theme", type="choice", default="dark", options=["dark", "light"]),
            SettingDefinition(key="bg_color", label="Background", type="color", default="#112233"),
            SettingDefinition(key="sound", label="Sound", type="boolean", default=True),
        ],
    )
    data.update(overrides)
    return GameDefinition(**data)


@pytest.fixture()
def paths(tmp_path):
    return Paths(tmp_path / "gameorbit-home")


@pytest.fixture()
def registry():
    reg = GameRegistry()
    reg.register(make_definition())
    return reg


@pytest.fixture()
def settings_manager(paths):
    return GameSettingsManager(paths)


@pytest.fixture()
def prefs_manager(paths):
    return PreferencesManager(paths)


@pytest.fixture()
def launcher(registry, settings_manager):
    return GameLauncher(registry=registry, settings_manager=settings_manager)


@pytest.fixture()
def client(registry, settings_manager, prefs_manager, launcher, paths):
    from fastapi.testclient import TestClient

    from gameorbit.dashboard.app import create_app

    app = create_app(
        registry, settings_manager=settings_manager,
        preferences_manager=prefs_manager, launcher=launcher,
        paths=paths, theme_manager=ThemeManager(),
    )
    # Use the context manager so the lifespan handler (which stops every
    # running game on shutdown) actually runs. Returning a bare TestClient
    # skips lifespan and leaks child game processes after pytest exits.
    with TestClient(app) as client:
        yield client


@pytest.fixture()
def snake_registry():
    """A fresh registry populated by real discovery (contains Snake)."""
    from gameorbit.discovery import discover_games

    reg = GameRegistry()
    discover_games(reg, include_entry_points=False)
    return reg


@pytest.fixture()
def snake_client(snake_registry, settings_manager, prefs_manager, paths):
    from fastapi.testclient import TestClient

    from gameorbit.dashboard.app import create_app
    from gameorbit.launcher import GameLauncher

    launcher = GameLauncher(registry=snake_registry, settings_manager=settings_manager)
    app = create_app(
        snake_registry, settings_manager=settings_manager,
        preferences_manager=prefs_manager, launcher=launcher,
        paths=paths, theme_manager=ThemeManager(),
    )
    with TestClient(app) as client:
        yield client


@pytest.fixture()
def dummy_game_module(tmp_path, monkeypatch):
    """Write a real (test-only) entrypoint module that sleeps / exits."""
    module = tmp_path / "dummy_game_mod.py"
    module.write_text(
        "import time, os\n"
        "def run_sleep(settings):\n"
        "    time.sleep(30)\n"
        "    return 0\n"
        "def run_ok(settings):\n"
        "    open(os.environ['DUMMY_MARKER'], 'w').write('ran')\n"
        "    return 0\n"
        "def run_crash(settings):\n"
        "    raise RuntimeError('boom')\n",
        encoding="utf-8",
    )
    monkeypatch.syspath_prepend(str(tmp_path))
    monkeypatch.setenv("DUMMY_MARKER", str(tmp_path / "marker.txt"))
    return tmp_path
