"""Snake — the first fully playable GameOrbit game.

Registered through the existing plugin system. This module imports no
pygame at import time (so discovery works headless); the renderer is
imported lazily inside :func:`run`.
"""

from __future__ import annotations

from typing import Any

from gameorbit.registry import GameDefinition, SettingDefinition, register_game
from gameorbit.games.snake.themes import THEME_NAMES

_COLOR = lambda key, label, default: SettingDefinition(  # noqa: E731
    key=key, label=label, type="color", default=default, group="Appearance")

GAME = GameDefinition(
    id="snake",
    name="Snake",
    description="The classic arcade snake: eat, grow, and don't hit the walls or yourself.",
    category="Arcade",
    version="1.0.0",
    author="GameOrbit",
    entrypoint="gameorbit.games.snake:run",
    cover="snake-cover.svg",
    tags=["snake", "arcade", "classic", "keyboard"],
    settings=[
        # Appearance
        _COLOR("bg_color", "Background colour", "#0d2818"),
        _COLOR("snake_body_color", "Snake body colour", "#4caf50"),
        _COLOR("snake_head_color", "Snake head colour", "#81c784"),
        _COLOR("food_color", "Food colour", "#e53935"),
        _COLOR("grid_color", "Grid colour", "#1b4d2e"),
        _COLOR("border_color", "Border colour", "#66bb6a"),
        SettingDefinition(key="show_grid", label="Show grid", type="boolean", default=True,
                          group="Appearance", description="Draw the board grid lines."),
        # Gameplay
        SettingDefinition(key="speed", label="Top speed (cells/sec)", type="range", default=8,
                          minimum=1, maximum=30, group="Gameplay",
                          description="The match starts at 55% of this and speeds up "
                                      "with every food eaten (up to 1.6x)."),
        SettingDefinition(key="difficulty", label="Difficulty", type="choice", default="normal",
                          options=["easy", "normal", "hard"], group="Gameplay",
                          description="Easy 0.7x, normal 1.0x, hard 1.4x speed."),
        SettingDefinition(key="board_width", label="Board width (cells)", type="range", default=24,
                          minimum=10, maximum=40, group="Gameplay",
                          description="Applies on restart."),
        SettingDefinition(key="board_height", label="Board height (cells)", type="range", default=24,
                          minimum=10, maximum=40, group="Gameplay",
                          description="Applies on restart."),
        SettingDefinition(key="starting_length", label="Starting snake length", type="range", default=3,
                          minimum=3, maximum=10, group="Gameplay",
                          description="Applies on restart."),
        SettingDefinition(key="food_mode", label="Food spawning", type="choice", default="single",
                           options=["single", "bonus"], group="Gameplay",
                           description="Bonus: golden bonus food worth 25 appears every 4th bite."),
        SettingDefinition(key="wall_mode", label="Wall collision mode", type="choice", default="walls",
                          options=["walls", "wrap"], group="Gameplay",
                          description="Walls: hitting a wall ends the game. Wrap: teleport through."),
        # Themes
        SettingDefinition(key="theme", label="Theme", type="choice", default="classic_green",
                          options=list(THEME_NAMES), group="Themes",
                          description="A named theme overrides the individual colour pickers. "
                                      "Pick Custom Theme to use your own colours."),
        # Audio
        SettingDefinition(key="sound_enabled", label="Sound ON/OFF", type="boolean", default=True,
                          group="Audio"),
        SettingDefinition(key="music_enabled", label="Music ON/OFF", type="boolean", default=False,
                          group="Audio"),
        SettingDefinition(key="food_sound", label="Food collection sound", type="boolean", default=True,
                          group="Audio"),
        SettingDefinition(key="gameover_sound", label="Game over sound", type="boolean", default=True,
                          group="Audio"),
        SettingDefinition(key="volume", label="Sound volume", type="range", default=60,
                          minimum=0, maximum=100, group="Audio"),
        # Controls
        SettingDefinition(key="control_scheme", label="Keyboard controls", type="choice", default="both",
                          options=["arrows", "wasd", "both"], group="Controls"),
        SettingDefinition(key="pause_key", label="Pause key", type="choice", default="P",
                          options=["P", "Escape"], group="Controls"),
        SettingDefinition(key="restart_key", label="Restart key", type="choice", default="R",
                          options=["R", "Enter"], group="Controls"),
        # Display
        SettingDefinition(key="window_size", label="Window size", type="choice", default="medium",
                          options=["small", "medium", "large", "xlarge"], group="Display",
                          description="Small 480, medium 640, large 800, xlarge 960."),
        SettingDefinition(key="fullscreen", label="Fullscreen mode", type="boolean", default=False,
                          group="Display"),
        SettingDefinition(key="show_score", label="Show score", type="boolean", default=True,
                          group="Display"),
        SettingDefinition(key="show_high_score", label="Show high score", type="boolean", default=True,
                          group="Display"),
        SettingDefinition(key="show_ui", label="Show game UI", type="boolean", default=True,
                          group="Display"),
    ],
)


@register_game(GAME)
def run(settings: dict[str, Any] | None = None) -> int:
    from gameorbit.games.snake.game import run_game

    return run_game(settings or GAME.default_settings())
