"""Flappy Bird appearance themes: named palettes resolved from settings.

When ``theme != "custom"`` the palette overrides the background, ground
and pipe colour pickers; ``custom`` uses the pickers directly. The bird
colour is always set by its own picker.
"""

from __future__ import annotations

COLOR_KEYS = ("bg_color", "ground_color", "pipe_color")

THEMES: dict[str, dict[str, str]] = {
    "day": {
        "bg_color": "#70c5ce", "ground_color": "#ded895", "pipe_color": "#74bf2e",
    },
    "sunset": {
        "bg_color": "#ff9a5a", "ground_color": "#8d6e63", "pipe_color": "#7e57c2",
    },
    "night": {
        "bg_color": "#0b1220", "ground_color": "#334155", "pipe_color": "#2563eb",
    },
}

THEME_NAMES = {"day": "Day", "sunset": "Sunset", "night": "Night", "custom": "Custom Theme"}


def resolve_colors(settings: dict) -> dict[str, str]:
    palette = THEMES.get(str(settings.get("theme", "day")))
    if palette is not None:
        return dict(palette)
    return {key: str(settings.get(key, "#000000")) for key in COLOR_KEYS}


def hex_to_rgb(value: str) -> tuple[int, int, int]:
    value = value.lstrip("#")
    if len(value) != 6:
        raise ValueError(f"bad colour {value!r}")
    return tuple(int(value[i:i + 2], 16) for i in (0, 2, 4))  # type: ignore[return-value]
