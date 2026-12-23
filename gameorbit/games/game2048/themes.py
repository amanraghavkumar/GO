"""2048 appearance: board themes and tile palettes.

Board themes (light/dark/custom) control the board background, grid
colour and default text colour. Tile palettes control each tile
value's background (and its own text colour where needed).
"""

from __future__ import annotations

THEMES: dict[str, dict[str, str]] = {
    "light": {"bg_color": "#faf8ef", "grid_color": "#bbada0", "text_color": "#776e65"},
    "dark": {"bg_color": "#141a2b", "grid_color": "#2a3350", "text_color": "#e8ecf7"},
}

THEME_NAMES = {"light": "Light", "dark": "Dark", "custom": "Custom Theme"}

# value -> (background, text colour)
TILE_PALETTES: dict[str, dict[int, tuple[str, str]]] = {
    "classic": {
        2: ("#eee4da", "#776e65"), 4: ("#ede0c8", "#776e65"),
        8: ("#f2b179", "#f9f6f2"), 16: ("#f5955e", "#f9f6f2"),
        32: ("#f67c5f", "#f9f6f2"), 64: ("#f65e3b", "#f9f6f2"),
        128: ("#edcf72", "#f9f6f2"), 256: ("#edcc61", "#f9f6f2"),
        512: ("#edc850", "#f9f6f2"), 1024: ("#3c3a32", "#f9f6f2"),
        2048: ("#3c3a32", "#f9f6f2"), 4096: ("#3c3a32", "#f9f6f2"),
    },
    "dark": {
        2: ("#1a2340", "#e8ecf7"), 4: ("#232f52", "#e8ecf7"),
        8: ("#38bdf8", "#0b1220"), 16: ("#818cf8", "#ffffff"),
        32: ("#fb7185", "#ffffff"), 64: ("#f97316", "#ffffff"),
        128: ("#facc15", "#0b1220"), 256: ("#a3e635", "#0b1220"),
        512: ("#34d399", "#0b1220"), 1024: ("#f472b6", "#ffffff"),
        2048: ("#facc15", "#0b1220"), 4096: ("#facc15", "#0b1220"),
    },
    "neon": {
        2: ("#0f766e", "#ffffff"), 4: ("#0891b2", "#ffffff"),
        8: ("#2563eb", "#ffffff"), 16: ("#7c3aed", "#ffffff"),
        32: ("#db2777", "#ffffff"), 64: ("#ea580c", "#ffffff"),
        128: ("#eab308", "#111827"), 256: ("#65a30d", "#ffffff"),
        512: ("#059669", "#ffffff"), 1024: ("#d946ef", "#ffffff"),
        2048: ("#facc15", "#111827"), 4096: ("#facc15", "#111827"),
    },
    "pastel": {
        2: ("#fde68a", "#78350f"), 4: ("#fecaca", "#7f1d1d"),
        8: ("#bfdbfe", "#1e3a8a"), 16: ("#ddd6fe", "#4c1d95"),
        32: ("#fbcfe8", "#9d174d"), 64: ("#fed7aa", "#7c2d12"),
        128: ("#fef08a", "#713f12"), 256: ("#bbf7d0", "#14532d"),
        512: ("#a7f3d0", "#064e3b"), 1024: ("#fda4af", "#881337"),
        2048: ("#fde047", "#713f12"), 4096: ("#fde047", "#713f12"),
    },
}


def resolve_board_colors(settings: dict) -> dict[str, str]:
    theme = str(settings.get("theme", "light"))
    palette = THEMES.get(theme)
    if palette is not None:
        return dict(palette)
    return {
        "bg_color": str(settings.get("board_bg_color", "#faf8ef")),
        "grid_color": str(settings.get("grid_color", "#bbada0")),
        "text_color": str(settings.get("text_color", "#776e65")),
    }


def tile_colors(value: int, palette_name: str) -> tuple[str, str]:
    palette = TILE_PALETTES.get(palette_name, TILE_PALETTES["classic"])
    return palette.get(value, palette.get(4096, ("#3c3a32", "#f9f6f2")))


def hex_to_rgb(value: str) -> tuple[int, int, int]:
    value = value.lstrip("#")
    if len(value) != 6:
        raise ValueError(f"bad colour {value!r}")
    return tuple(int(value[i:i + 2], 16) for i in (0, 2, 4))  # type: ignore[return-value]
