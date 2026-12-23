"""Pong — the third fully playable GameOrbit game.

Registered through the existing plugin system. This module imports no
pygame at import time (so discovery works headless); the renderer is
imported lazily inside :func:`run`.
"""

from __future__ import annotations

from typing import Any

from gameorbit.registry import GameDefinition, SettingDefinition, register_game
from gameorbit.games.pong.themes import THEME_NAMES

_COLOR = lambda key, label, default: SettingDefinition(  # noqa: E731
    key=key, label=label, type="color", default=default, group="Appearance")

GAME = GameDefinition(
    id="pong",
    name="Pong",
    description="The original table-tennis classic: two paddles, one ball, pure reflexes.",
    category="Arcade",
    version="1.0.0",
    author="GameOrbit",
    entrypoint="gameorbit.games.pong:run",
    cover="pong-cover.svg",
    tags=["pong", "arcade", "sports", "ai", "two-player"],
    settings=[
        # Appearance
        _COLOR("left_paddle_color", "Left paddle colour", "#38bdf8"),
        _COLOR("right_paddle_color", "Right paddle colour", "#fb7185"),
        _COLOR("ball_color", "Ball colour", "#facc15"),
        _COLOR("bg_color", "Background colour", "#0b1220"),
        _COLOR("court_color", "Court / centre-line colour", "#64748b"),
        SettingDefinition(key="show_center_line", label="Show centre line", type="boolean", default=True,
                          group="Appearance"),
        SettingDefinition(key="show_border", label="Show court border", type="boolean", default=True,
                          group="Appearance"),
        # Themes
        SettingDefinition(key="theme", label="Theme", type="choice", default="dark",
                          options=list(THEME_NAMES), group="Themes",
                          description="Light / Dark themes override the colour pickers. "
                                      "Pick Custom Theme to use your own colours."),
        # Gameplay
        SettingDefinition(key="paddle_height", label="Paddle height", type="range", default=100,
                          minimum=60, maximum=160, group="Gameplay",
                          description="Applies on restart."),
        SettingDefinition(key="paddle_width", label="Paddle width", type="range", default=12,
                          minimum=8, maximum=20, group="Gameplay",
                          description="Applies on restart."),
        SettingDefinition(key="ball_radius", label="Ball size", type="range", default=10,
                          minimum=6, maximum=16, group="Gameplay",
                          description="Applies on restart."),
        SettingDefinition(key="ball_speed", label="Ball speed", type="range", default=320,
                          minimum=200, maximum=600, group="Gameplay",
                          description="Starting speed; the ball gets faster with each paddle hit. "
                                      "Applies on restart."),
        SettingDefinition(key="win_score", label="Winning score", type="range", default=5,
                          minimum=3, maximum=11, group="Gameplay",
                          description="First player to reach this score wins. Applies on restart."),
        SettingDefinition(key="ai_difficulty", label="AI difficulty", type="choice", default="medium",
                          options=["easy", "medium", "hard"], group="Gameplay",
                          description="Easy: slow and inaccurate. Hard: fast, precise trajectory tracking."),
        # Players
        SettingDefinition(key="player_left_name", label="Left player name", type="text", default="Player 1",
                          group="Players"),
        SettingDefinition(key="player_right_name", label="Right player name", type="text", default="Player 2",
                          group="Players"),
        SettingDefinition(key="game_mode", label="Game mode", type="choice", default="2player",
                          options=["2player", "vs_ai"], group="Players",
                          description="2-player: local play. vs_ai: the computer plays one side."),
        SettingDefinition(key="ai_side", label="Computer plays", type="choice", default="right",
                          options=["left", "right"], group="Players",
                          description="Applies on restart."),
        # Audio
        SettingDefinition(key="sound_enabled", label="Sound effects ON/OFF", type="boolean", default=True,
                          group="Audio"),
        SettingDefinition(key="volume", label="Sound volume", type="range", default=60,
                          minimum=0, maximum=100, group="Audio"),
        # Controls
        SettingDefinition(key="control_scheme", label="Control configuration", type="choice", default="default",
                          options=["default", "alternate"], group="Controls",
                          description="Default: left W/S, right arrows. Alternate: swapped."),
        SettingDefinition(key="pause_key", label="Pause key", type="choice", default="P",
                          options=["P", "Escape"], group="Controls",
                          description="Pause/resume key."),
        SettingDefinition(key="restart_key", label="Restart key", type="choice", default="R",
                          options=["R", "Enter"], group="Controls",
                          description="Restart key."),
        # Display
        SettingDefinition(key="window_size", label="Window size", type="choice", default="medium",
                          options=["small", "medium", "large", "xlarge"], group="Display",
                          description="Small 720×480, medium 960×540, large 1280×720, xlarge 1600×900."),
        SettingDefinition(key="fullscreen", label="Fullscreen mode", type="boolean", default=False,
                          group="Display"),
        SettingDefinition(key="show_scores", label="Show scores", type="boolean", default=True,
                          group="Display"),
        SettingDefinition(key="show_ui", label="Show game UI", type="boolean", default=True,
                          group="Display"),
    ],
)


@register_game(GAME)
def run(settings: dict[str, Any] | None = None) -> int:
    from gameorbit.games.pong.game import run_game

    return run_game(settings or GAME.default_settings())
