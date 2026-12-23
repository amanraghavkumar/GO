"""Tic Tac Toe appearance themes: named palettes resolved from settings.

When ``theme != "custom"`` the palette overrides the individual colour
pickers; ``custom`` uses the pickers directly.
"""

from __future__ import annotations

COLOR_KEYS = ("x_color", "o_color", "bg_color", "grid_color", "border_color", "highlight_color")

THEMES: dict[str, dict[str, str]] = {
    "light": {
        "x_color": "#2563eb", "o_color": "#dc2626", "bg_color": "#f4f6f8",
        "grid_color": "#94a3b8", "border_color": "#334155", "highlight_color": "#facc15",
    },
    "dark": {
        "x_color": "#38bdf8", "o_color": "#fb7185", "bg_color": "#0b1220",
        "grid_color": "#334155", "border_color": "#94a3b8", "highlight_color": "#facc15",
    },
}

THEME_NAMES = {"light": "Light", "dark": "Dark", "custom": "Custom Theme"}


def resolve_colors(settings: dict) -> dict[str, str]:
    palette = THEMES.get(str(settings.get("theme", "dark")))
    if palette is not None:
        return dict(palette)
    return {key: str(settings.get(key, "#000000")) for key in COLOR_KEYS}


def hex_to_rgb(value: str) -> tuple[int, int, int]:
    value = value.lstrip("#")
    if len(value) != 6:
        raise ValueError(f"bad colour {value!r}")
    return tuple(int(value[i:i + 2], 16) for i in (0, 2, 4))  # type: ignore[return-value]
