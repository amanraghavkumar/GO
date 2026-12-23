"""User preferences: favorites, recently played, active theme.

Stored as a single JSON document in the data directory. Independent of
any game; the dashboard reads it via ``/api/state``.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any

from pydantic import BaseModel, Field

from gameorbit.config import Paths, atomic_write_text, get_paths


class UserPreferences(BaseModel):
    favorites: list[str] = Field(default_factory=list)
    recently_played: list[dict[str, Any]] = Field(default_factory=list)  # [{game_id, played_at}]
    theme: str = "midnight"
    open_browser: bool = True


class PreferencesManager:
    MAX_RECENT = 10

    def __init__(self, paths: Paths | None = None) -> None:
        self.paths = paths if paths is not None else get_paths()
        self._cache: UserPreferences | None = None

    def load(self) -> UserPreferences:
        if self._cache is not None:
            return self._cache
        path = self.paths.preferences_file
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            self._cache = UserPreferences.model_validate(data)
        except (OSError, json.JSONDecodeError, ValueError):
            self._cache = UserPreferences()
        return self._cache

    def save(self) -> None:
        prefs = self.load()
        atomic_write_text(self.paths.preferences_file, prefs.model_dump_json(indent=2))

    def toggle_favorite(self, game_id: str) -> bool:
        prefs = self.load()
        if game_id in prefs.favorites:
            prefs.favorites.remove(game_id)
        else:
            prefs.favorites.append(game_id)
        self.save()
        return game_id in prefs.favorites

    def is_favorite(self, game_id: str) -> bool:
        return game_id in self.load().favorites

    def record_played(self, game_id: str) -> None:
        prefs = self.load()
        prefs.recently_played = [r for r in prefs.recently_played if r.get("game_id") != game_id]
        prefs.recently_played.insert(
            0, {"game_id": game_id, "played_at": datetime.now(timezone.utc).isoformat()}
        )
        prefs.recently_played = prefs.recently_played[: self.MAX_RECENT]
        self.save()

    def set_theme(self, theme_id: str) -> None:
        self.load().theme = theme_id
        self.save()

    def update(self, patch: dict[str, Any]) -> UserPreferences:
        prefs = self.load()
        for key in ("open_browser",):
            if key in patch:
                setattr(prefs, key, bool(patch[key]))
        self.save()
        return prefs
