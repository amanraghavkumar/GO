"""Flappy Bird — the fourth fully playable GameOrbit game.

Registered through the existing plugin system. This module imports no
pygame at import time (so discovery works headless); the renderer is
imported lazily inside :func:`run`.
"""

from __future__ import annotations

from typing import Any

from gameorbit.registry import GameDefinition, SettingDefinition, register_game
from gameorbit.games.flappybird.themes import THEME_NAMES

_COLOR = lambda key, label, default: SettingDefinition(  # noqa: E731
    key=key, label=label, type="color", default=default, group="Appearance")

GAME = GameDefinition(
    id="flappybird",
    name="Flappy Bird",
    description="One tap, one bird, endless pipes. How long can you survive the sky?",
    category="Arcade",
    version="1.0.0",
    author="GameOrbit",
    entrypoint="gameorbit.games.flappybird:run",
    cover="flappybird-cover.svg",
    tags=["flappy bird", "arcade", "reflex", "one-button"],
    settings=[
        # Bird
        _COLOR("bird_color", "Bird colour", "#facc15"),
        SettingDefinition(key="bird_size", label="Bird size", type="range", default=16,
                          minimum=12, maximum=24, group="Bird",
                          description="Applies on restart."),
        SettingDefinition(key="bird_style", label="Bird appearance", type="choice", default="classic",
                          options=["classic", "chubby"], group="Bird"),
        # Environment
        _COLOR("bg_color", "Background colour", "#70c5ce"),
        _COLOR("ground_color", "Ground colour", "#ded895"),
        _COLOR("pipe_color", "Pipe colour", "#74bf2e"),
        SettingDefinition(key="pipe_style", label="Pipe style", type="choice", default="classic",
                          options=["classic", "simple", "neon"], group="Environment"),
        SettingDefinition(key="theme", label="Background theme", type="choice", default="day",
                          options=list(THEME_NAMES), group="Environment",
                          description="Day / Sunset / Night override background, ground and pipe colours."),
        # Gameplay
        SettingDefinition(key="difficulty", label="Difficulty", type="choice", default="medium",
                          options=["easy", "medium", "hard"], group="Gameplay",
                          description="Easy: wider gaps, slower pipes. Hard: narrower gaps, faster pipes."),
        SettingDefinition(key="gravity", label="Gravity", type="range", default=1200,
                          minimum=600, maximum=2400, group="Gameplay",
                          description="Applies on restart."),
        SettingDefinition(key="flap_strength", label="Flap strength", type="range", default=420,
                          minimum=250, maximum=650, group="Gameplay",
                          description="Applies on restart."),
        SettingDefinition(key="pipe_speed", label="Pipe speed", type="range", default=200,
                          minimum=100, maximum=400, group="Gameplay",
                          description="Applies on restart."),
        SettingDefinition(key="pipe_gap", label="Pipe gap size", type="range", default=180,
                          minimum=120, maximum=320, group="Gameplay",
                          description="Applies on restart."),
        SettingDefinition(key="pipe_spacing", label="Pipe spacing", type="range", default=300,
                          minimum=180, maximum=500, group="Gameplay",
                          description="Distance between pipes. Applies on restart."),
        # Audio
        SettingDefinition(key="sound_enabled", label="Sound ON/OFF", type="boolean", default=True,
                          group="Audio"),
        SettingDefinition(key="volume", label="Sound volume", type="range", default=60,
                          minimum=0, maximum=100, group="Audio"),
        # Controls & display
        SettingDefinition(key="control", label="Control selection", type="choice", default="all",
                          options=["all", "space", "mouse", "keyboard"], group="Controls",
                          description="Which inputs flap: Space / Up Arrow / mouse click."),
        SettingDefinition(key="pause_key", label="Pause key", type="choice", default="P",
                          options=["P", "Escape"], group="Controls"),
        SettingDefinition(key="restart_key", label="Restart key", type="choice", default="R",
                          options=["R", "Enter"], group="Controls"),
        SettingDefinition(key="window_size", label="Window size", type="choice", default="medium",
                          options=["small", "medium", "large", "xlarge"], group="Display",
                          description="Small 360×540, medium 400×640, large 480×768, xlarge 540×864."),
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
    from gameorbit.games.flappybird.game import run_game

    return run_game(settings or GAME.default_settings())
