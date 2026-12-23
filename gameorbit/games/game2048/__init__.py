"""2048 — the fifth fully playable GameOrbit game.

Registered through the existing plugin system. This module imports no
pygame at import time (so discovery works headless); the renderer is
imported lazily inside :func:`run`.
"""

from __future__ import annotations

from typing import Any

from gameorbit.registry import GameDefinition, SettingDefinition, register_game
from gameorbit.games.game2048.themes import THEME_NAMES

_COLOR = lambda key, label, default: SettingDefinition(  # noqa: E731
    key=key, label=label, type="color", default=default, group="Appearance")

GAME = GameDefinition(
    id="game_2048",
    name="2048",
    description="Slide and merge the numbered tiles — how high can you go?",
    category="Puzzle",
    version="1.0.0",
    author="GameOrbit",
    entrypoint="gameorbit.games.game2048:run",
    cover="2048-cover.svg",
    tags=["2048", "puzzle", "numbers", "single-player"],
    settings=[
        # Board
        SettingDefinition(key="board_size", label="Board size", type="choice", default="4",
                          options=["3", "4", "5"], group="Board",
                          description="3×3, 4×4 or 5×5. Applies immediately (new board)."),
        _COLOR("board_bg_color", "Board background colour", "#faf8ef"),
        _COLOR("grid_color", "Grid colour", "#bbada0"),
        _COLOR("text_color", "Text colour", "#776e65"),
        SettingDefinition(key="theme", label="Board theme", type="choice", default="light",
                          options=list(THEME_NAMES), group="Board",
                          description="Light / Dark themes override the board colours."),
        # Tiles
        SettingDefinition(key="tile_palette", label="Tile colour palette", type="choice", default="classic",
                          options=["classic", "dark", "neon", "pastel"], group="Tiles"),
        SettingDefinition(key="tile_shape", label="Tile style", type="choice", default="rounded",
                          options=["rounded", "square"], group="Tiles"),
        SettingDefinition(key="animation_speed", label="Tile animation speed (ms)", type="range", default=120,
                          minimum=60, maximum=300, group="Tiles",
                          description="Lower = snappier. Set Animation on/off to disable."),
        SettingDefinition(key="animate", label="Animation on/off", type="boolean", default=True,
                          group="Tiles"),
        # Gameplay
        SettingDefinition(key="starting_tiles", label="Starting tile count", type="range", default=2,
                          minimum=1, maximum=3, group="Gameplay",
                          description="Tiles placed at the start of a new game."),
        SettingDefinition(key="four_probability", label="Chance of a 4 (percent)", type="range", default=10,
                          minimum=0, maximum=50, group="Gameplay",
                          description="New tiles are 4s this often, otherwise 2s."),
        SettingDefinition(key="target", label="Target tile", type="choice", default="2048",
                          options=["512", "1024", "2048", "4096"], group="Gameplay",
                          description="Reaching this tile wins — then keep playing if you like."),
        SettingDefinition(key="undo_enabled", label="Undo available", type="boolean", default=True,
                          group="Gameplay",
                          description="Press U or the Undo button to revert the last move."),
        # Audio
        SettingDefinition(key="sound_enabled", label="Sound ON/OFF", type="boolean", default=True,
                          group="Audio"),
        SettingDefinition(key="volume", label="Sound volume", type="range", default=60,
                          minimum=0, maximum=100, group="Audio"),
        # Controls & display
        SettingDefinition(key="control", label="Keyboard control configuration", type="choice", default="both",
                          options=["arrows", "wasd", "both"], group="Controls",
                          description="Arrow keys, WASD, or both. Mouse/touch swipe also works."),
        SettingDefinition(key="pause_key", label="Pause key", type="choice", default="P",
                          options=["P", "Escape"], group="Controls"),
        SettingDefinition(key="restart_key", label="Restart key", type="choice", default="R",
                          options=["R", "Enter"], group="Controls"),
        SettingDefinition(key="window_size", label="Window size", type="choice", default="medium",
                          options=["small", "medium", "large", "xlarge"], group="Display",
                          description="Small 480, medium 640, large 800, xlarge 960."),
        SettingDefinition(key="fullscreen", label="Fullscreen mode", type="boolean", default=False,
                          group="Display"),
        SettingDefinition(key="show_score", label="Show score", type="boolean", default=True,
                          group="Display"),
        SettingDefinition(key="show_best", label="Show best score", type="boolean", default=True,
                          group="Display"),
    ],
)


@register_game(GAME)
def run(settings: dict[str, Any] | None = None) -> int:
    from gameorbit.games.game2048.game import run_game

    return run_game(settings or GAME.default_settings())
