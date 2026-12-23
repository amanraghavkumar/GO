"""Tic Tac Toe — the second fully playable GameOrbit game.

Registered through the existing plugin system. This module imports no
pygame at import time (so discovery works headless); the renderer is
imported lazily inside :func:`run`.
"""

from __future__ import annotations

from typing import Any

from gameorbit.registry import GameDefinition, SettingDefinition, register_game
from gameorbit.games.tictactoe.themes import THEME_NAMES

_COLOR = lambda key, label, default: SettingDefinition(  # noqa: E731
    key=key, label=label, type="color", default=default, group="Appearance")

GAME = GameDefinition(
    id="tictactoe",
    name="Tic Tac Toe",
    description="Classic 3×3 strategy: outsmart a friend or the computer and get three in a row.",
    category="Puzzle",
    version="1.0.0",
    author="GameOrbit",
    entrypoint="gameorbit.games.tictactoe:run",
    cover="tictactoe-cover.svg",
    tags=["tic tac toe", "puzzle", "board", "ai", "two-player"],
    settings=[
        # Appearance
        _COLOR("x_color", "X colour", "#38bdf8"),
        _COLOR("o_color", "O colour", "#fb7185"),
        _COLOR("bg_color", "Board background colour", "#0b1220"),
        _COLOR("grid_color", "Grid colour", "#334155"),
        _COLOR("border_color", "Border colour", "#94a3b8"),
        _COLOR("highlight_color", "Winning highlight colour", "#facc15"),
        SettingDefinition(key="show_grid", label="Show grid", type="boolean", default=True,
                          group="Appearance", description="Draw the board grid lines."),
        # Themes
        SettingDefinition(key="theme", label="Theme", type="choice", default="dark",
                          options=list(THEME_NAMES), group="Themes",
                          description="Light / Dark themes override the colour pickers. "
                                      "Pick Custom Theme to use your own colours."),
        # Players
        SettingDefinition(key="player_x_name", label="Player X name", type="text", default="Player X",
                          group="Players"),
        SettingDefinition(key="player_o_name", label="Player O name", type="text", default="Player O",
                          group="Players"),
        SettingDefinition(key="game_mode", label="Game mode", type="choice", default="2player",
                          options=["2player", "vs_ai"], group="Players",
                          description="2-player: local pass-and-play. vs_ai: play against the computer."),
        SettingDefinition(key="human_symbol", label="Your symbol (vs AI)", type="choice", default="X",
                          options=["X", "O"], group="Players",
                          description="Applies on the next game."),
        SettingDefinition(key="ai_difficulty", label="AI difficulty", type="choice", default="medium",
                          options=["easy", "medium", "hard"], group="Players",
                          description="Easy: random. Medium: wins/blocks. Hard: optimal minimax — never loses."),
        # Audio
        SettingDefinition(key="sound_enabled", label="Sound ON/OFF", type="boolean", default=True,
                          group="Audio"),
        SettingDefinition(key="volume", label="Sound volume", type="range", default=60,
                          minimum=0, maximum=100, group="Audio"),
        # Display
        SettingDefinition(key="window_size", label="Window size", type="choice", default="medium",
                          options=["small", "medium", "large", "xlarge"], group="Display",
                          description="Small 480, medium 640, large 800, xlarge 960."),
        SettingDefinition(key="fullscreen", label="Fullscreen mode", type="boolean", default=False,
                          group="Display"),
        SettingDefinition(key="highlight_style", label="Winning-line highlight style", type="choice",
                          default="both", options=["line", "highlight", "both", "none"], group="Display",
                          description="Line: a line through the winning cells. Highlight: filled winning cells."),
    ],
)


@register_game(GAME)
def run(settings: dict[str, Any] | None = None) -> int:
    from gameorbit.games.tictactoe.game import run_game

    return run_game(settings or GAME.default_settings())
