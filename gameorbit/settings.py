"""Per-game settings storage with validation against the game definition.

Only keys declared in a game's ``GameDefinition.settings`` may be stored.
Values are type-checked (choice membership, numeric range, hex colour,
boolean) and merged over declared defaults, so a game always receives a
complete settings dict. Stored as one JSON file per game under the data
directory — never inside the package.
"""

from __future__ import annotations

import json
import re
from typing import Any

from gameorbit.config import Paths, atomic_write_text, get_paths
from gameorbit.registry import GameDefinition, SettingDefinition

_HEX_COLOR = re.compile(r"^#[0-9A-Fa-f]{6}$")


class SettingsError(ValueError):
    """Raised when a settings patch fails validation."""


def _validate_value(defn: SettingDefinition, value: Any) -> Any:
    t = defn.type
    if t == "boolean":
        if not isinstance(value, bool):
            raise SettingsError(f"{defn.key}: expected boolean")
    elif t in {"range", "number"}:
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise SettingsError(f"{defn.key}: expected a number")
        if defn.minimum is not None and value < defn.minimum:
            raise SettingsError(f"{defn.key}: below minimum {defn.minimum}")
        if defn.maximum is not None and value > defn.maximum:
            raise SettingsError(f"{defn.key}: above maximum {defn.maximum}")
    elif t == "color":
        if not isinstance(value, str) or not _HEX_COLOR.match(value):
            raise SettingsError(f"{defn.key}: expected #RRGGBB colour")
    elif t == "choice":
        if value not in defn.options:
            raise SettingsError(f"{defn.key}: expected one of {defn.options}")
    elif t in {"key", "text"}:
        if not isinstance(value, str) or not value.strip():
            raise SettingsError(f"{defn.key}: expected a non-empty string")
    return value


_THEME_NAME_RE = re.compile(r"^[A-Za-z0-9 _-]{1,40}$")


class GameSettingsManager:
    def __init__(self, paths: Paths | None = None) -> None:
        self.paths = paths if paths is not None else get_paths()
        self._versions: dict[str, int] = {}

    def version(self, game_id: str) -> int:
        """Monotonic counter bumped on every write — lets games detect staleness."""
        return self._versions.get(game_id, 1)

    def _load_raw(self, game_id: str) -> dict[str, Any]:
        path = self.paths.game_settings_file(game_id)
        if not path.exists():
            return {}
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return {}
        return data if isinstance(data, dict) else {}

    def get(self, definition: GameDefinition) -> dict[str, Any]:
        """Effective settings: stored values validated, filled with defaults."""
        raw = self._load_raw(definition.id)
        effective = definition.default_settings()
        for key, value in raw.items():
            defn = definition.setting_by_key(key)
            if defn is None:
                continue  # stale key from an older game version
            try:
                effective[key] = _validate_value(defn, value)
            except SettingsError:
                continue  # fall back to the declared default
        return effective

    def update(self, definition: GameDefinition, patch: dict[str, Any]) -> dict[str, Any]:
        unknown = set(patch) - {s.key for s in definition.settings}
        if unknown:
            raise SettingsError(f"Unknown setting(s) for {definition.id}: {sorted(unknown)}")
        validated = {k: _validate_value(definition.setting_by_key(k), v) for k, v in patch.items()}
        stored = self._load_raw(definition.id)
        stored.update(validated)
        path = self.paths.game_settings_file(definition.id)
        atomic_write_text(path, json.dumps(stored, indent=2, sort_keys=True))
        self._versions[definition.id] = self.version(definition.id) + 1
        return self.get(definition)

    def reset(self, definition: GameDefinition) -> dict[str, Any]:
        path = self.paths.game_settings_file(definition.id)
        try:
            path.unlink()
        except FileNotFoundError:
            pass
        self._versions[definition.id] = self.version(definition.id) + 1
        return definition.default_settings()

    # -- named themes (snapshots of a game's settings) -------------------
    def _theme_path(self, game_id: str, name: str) -> Path:
        if not _THEME_NAME_RE.fullmatch(name):
            raise SettingsError(f"Invalid theme name: {name!r}")
        return self.paths.data_dir / "themes" / game_id / f"{name}.json"

    def save_named_theme(self, definition: GameDefinition, name: str) -> dict[str, Any]:
        values = self.get(definition)
        path = self._theme_path(definition.id, name)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(values, indent=2, sort_keys=True), encoding="utf-8")
        return values

    def list_named_themes(self, game_id: str) -> list[str]:
        directory = self.paths.data_dir / "themes" / game_id
        if not directory.is_dir():
            return []
        return sorted(p.stem for p in directory.glob("*.json"))

    def load_named_theme(self, definition: GameDefinition, name: str) -> dict[str, Any]:
        path = self._theme_path(definition.id, name)
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise SettingsError(f"Saved theme not found: {name!r}") from exc
        if not isinstance(data, dict):
            raise SettingsError(f"Saved theme is corrupt: {name!r}")
        return self.update(definition, data)  # validated + persisted

    def delete_named_theme(self, game_id: str, name: str) -> None:
        self._theme_path(game_id, name).unlink(missing_ok=True)
