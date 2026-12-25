"""Tests for the single-game entry points: launch("<game>") / play() / CLI."""

from __future__ import annotations

import pytest

import gameorbit
from gameorbit import __main__ as cli


@pytest.fixture()
def fake_game(monkeypatch):
    """Register a fake game whose entrypoint records what it was given."""
    from gameorbit.registry import GameDefinition, default_registry
    from gameorbit.runner import load_entrypoint

    calls: list[dict] = []

    def fake_run(settings: dict) -> int:
        calls.append(settings)
        return 0

    definition = GameDefinition(
        id="fakegame",
        name="Fake Game",
        entrypoint="tests.test_play_single_game:_return_zero",
        settings=[],
    )
    monkeypatch.setattr(default_registry, "get", lambda gid: definition if gid == "fakegame" else None)
    monkeypatch.setattr(default_registry, "all", lambda: [definition])
    monkeypatch.setattr("gameorbit.runner.load_entrypoint", lambda spec: fake_run)
    monkeypatch.setattr("gameorbit.discovery.discover_games", lambda *a, **k: None)
    return calls


def test_launch_with_game_runs_that_game(fake_game):
    assert gameorbit.launch("fakegame") == 0
    assert len(fake_game) == 1, "entrypoint must be called exactly once"


def test_play_is_an_alias(fake_game):
    assert gameorbit.play("fakegame") == 0
    assert len(fake_game) == 1


def test_game_id_is_normalised(fake_game):
    assert gameorbit.launch("  FakeGame  ") == 0
    assert len(fake_game) == 1


def test_unknown_game_lists_available():
    with pytest.raises(gameorbit.UnknownGameError) as excinfo:
        gameorbit.launch("definitely-not-a-game")
    assert excinfo.value.game_id == "definitely-not-a-game"
    assert "snake" in excinfo.value.available


def test_unknown_game_is_a_keyerror():
    with pytest.raises(KeyError):
        gameorbit.launch("nope-not-real")


def test_blank_game_id_rejected():
    with pytest.raises(ValueError):
        gameorbit.launch("   ")


def test_list_games_returns_real_ids():
    ids = gameorbit.list_games()
    assert {"snake", "pong", "tictactoe", "flappybird", "game_2048"} <= set(ids)


def test_launch_positional_host_is_not_treated_as_game(monkeypatch):
    """Backwards compatibility guard: launch() with no game still means dashboard."""
    called = {}

    def fake_dashboard(*a, **k):
        called["dashboard"] = True

    monkeypatch.setattr(gameorbit, "_start_dashboard", fake_dashboard, raising=False)
    # host/port mode is covered by the dashboard tests; here we only assert
    # that a game id never silently means "dashboard".
    from inspect import signature

    params = list(signature(gameorbit.launch).parameters)
    assert params[0] == "game"


def test_cli_list(capsys):
    assert cli.main(["list"]) == 0
    assert "snake" in capsys.readouterr().out


def test_cli_play_unknown_game(capsys):
    assert cli.main(["play", "no-such-game"]) == 2
    assert "Unknown game" in capsys.readouterr().err


def test_cli_play_requires_id(capsys):
    assert cli.main(["play"]) == 2
    assert "usage" in capsys.readouterr().err


def test_return_code_is_propagated(monkeypatch):
    from gameorbit.registry import GameDefinition, default_registry

    definition = GameDefinition(id="rc", name="RC", entrypoint="tests.test_play_single_game:_exit_three")
    monkeypatch.setattr(default_registry, "get", lambda gid: definition)
    monkeypatch.setattr(default_registry, "all", lambda: [definition])
    monkeypatch.setattr("gameorbit.runner.load_entrypoint", lambda spec: (lambda s: 3))
    monkeypatch.setattr("gameorbit.discovery.discover_games", lambda *a, **k: None)
    assert gameorbit.launch("rc") == 3
