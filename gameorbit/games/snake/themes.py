"""Snake appearance themes: named palettes that resolve to settings keys.

A theme is pure data. When ``theme != "custom"``, the palette overrides
the individual colour pickers; ``custom`` uses the pickers directly.
"""

from __future__ import annotations

# Keys mirrored in the dashboard settings definition.
COLOR_KEYS = (
    "bg_color", "snake_body_color", "snake_head_color",
    "food_color", "grid_color", "border_color",
)

THEMES: dict[str, dict[str, str]] = {
    "classic_green": {
        "bg_color": "#0d2818", "snake_body_color": "#4caf50",
        "snake_head_color": "#81c784", "food_color": "#e53935",
        "grid_color": "#1b4d2e", "border_color": "#66bb6a",
    },
    "neon_cyberpunk": {
        "bg_color": "#12001f", "snake_body_color": "#00e5ff",
        "snake_head_color": "#ff2ec4", "food_color": "#ffe600",
        "grid_color": "#3d1a5c", "border_color": "#00e5ff",
    },
    "dark_mode": {
        "bg_color": "#111418", "snake_body_color": "#3ddc97",
        "snake_head_color": "#a7f3d0", "food_color": "#ff5c7a",
        "grid_color": "#232a31", "border_color": "#3ddc97",
    },
    "light_mode": {
        "bg_color": "#f4f6f8", "snake_body_color": "#2e9e5b",
        "snake_head_color": "#1b7a41", "food_color": "#e53935",
        "grid_color": "#d6dde3", "border_color": "#2e9e5b",
    },
    "retro_arcade": {
        "bg_color": "#1a0033", "snake_body_color": "#ffcc00",
        "snake_head_color": "#ff8800", "food_color": "#ff2d95",
        "grid_color": "#4a0070", "border_color": "#ffcc00",
    },
    "ocean_blue": {
        "bg_color": "#04263b", "snake_body_color": "#29b6f6",
        "snake_head_color": "#81d4fa", "food_color": "#ffb74d",
        "grid_color": "#0a4a6b", "border_color": "#4fc3f7",
    },
    "sunset": {
        "bg_color": "#2b0f1e", "snake_body_color": "#ff7043",
        "snake_head_color": "#ffcc80", "food_color": "#ffee58",
        "grid_color": "#57203a", "border_color": "#ff7043",
    },
}

THEME_NAMES = {
    "classic_green": "Classic Green", "neon_cyberpunk": "Neon Cyberpunk",
    "dark_mode": "Dark Mode", "light_mode": "Light Mode",
    "retro_arcade": "Retro Arcade", "ocean_blue": "Ocean Blue",
    "sunset": "Sunset", "custom": "Custom Theme",
}


def resolve_colors(settings: dict) -> dict[str, str]:
    """Effective colours: named theme palette wins over individual keys."""
    theme = str(settings.get("theme", "classic_green"))
    palette = THEMES.get(theme)
    if palette is not None:
        return dict(palette)
    return {key: str(settings.get(key, "#000000")) for key in COLOR_KEYS}


def hex_to_rgb(value: str) -> tuple[int, int, int]:
    value = value.lstrip("#")
    if len(value) != 6:
        raise ValueError(f"bad colour {value!r}")
    return tuple(int(value[i:i + 2], 16) for i in (0, 2, 4))  # type: ignore[return-value]
