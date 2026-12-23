"""Built-in dashboard themes (CSS custom properties).

A theme is data, not code: the frontend applies the returned variables
as inline styles on ``<html>``. Adding a theme = adding one entry here.
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class Theme:
    id: str
    name: str
    variables: dict[str, str] = field(default_factory=dict)


_BUILTIN: dict[str, Theme] = {}


def _register(theme: Theme) -> Theme:
    _BUILTIN[theme.id] = theme
    return theme


_register(Theme("midnight", "Midnight", {
    "--bg": "#0b0f1a", "--surface": "#131a2b", "--surface-2": "#1a2340",
    "--text": "#e8ecf7", "--muted": "#9aa7c7", "--accent": "#6d8dff",
    "--accent-2": "#9b6dff", "--good": "#3ddc97", "--danger": "#ff5c7a",
}))
_register(Theme("ember", "Ember", {
    "--bg": "#140d0b", "--surface": "#201310", "--surface-2": "#2b1a12",
    "--text": "#f7ece6", "--muted": "#c7a99a", "--accent": "#ff7a45",
    "--accent-2": "#ffb347", "--good": "#3ddc97", "--danger": "#ff5c7a",
}))
_register(Theme("forest", "Forest", {
    "--bg": "#0a130d", "--surface": "#12201a", "--surface-2": "#182b22",
    "--text": "#e6f2ea", "--muted": "#9ab8a8", "--accent": "#3ddc84",
    "--accent-2": "#6fd3c6", "--good": "#3ddc97", "--danger": "#ff5c7a",
}))
_register(Theme("light", "Light", {
    "--bg": "#f2f4fa", "--surface": "#ffffff", "--surface-2": "#e8ecf7",
    "--text": "#141a2b", "--muted": "#5a6783", "--accent": "#4d6bff",
    "--accent-2": "#8a5cf6", "--good": "#1da867", "--danger": "#e03a5c",
}))


class ThemeManager:
    def __init__(self, themes: dict[str, Theme] | None = None) -> None:
        self._themes = themes if themes is not None else _BUILTIN

    def all(self) -> list[Theme]:
        return list(self._themes.values())

    def get(self, theme_id: str) -> Theme | None:
        return self._themes.get(theme_id)

    def is_valid(self, theme_id: str) -> bool:
        return theme_id in self._themes
