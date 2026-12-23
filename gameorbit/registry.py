"""Game registry: typed metadata + plugin registration.

A future game adds itself without touching core code::

    from gameorbit.registry import GameDefinition, SettingDefinition, register_game

    GAME = GameDefinition(
        id="snake", name="Snake", description="...", category="Arcade",
        entrypoint="gameorbit.games.snake:run",
        settings=[SettingDefinition(key="speed", label="Speed", type="range",
                                    default=10, minimum=1, maximum=30)],
    )

    @register_game(GAME)
    def run(settings: dict) -> int: ...

The registry is the single source of truth for what the dashboard may
show. Unregistered / fake games never appear.
"""

from __future__ import annotations

import re
from typing import Any, Callable

from pydantic import BaseModel, Field, field_validator, model_validator

_GAME_ID_RE = re.compile(r"^[a-z][a-z0-9_-]{1,63}$")
_ENTRYPOINT_RE = re.compile(r"^[A-Za-z_][\w.]*:[A-Za-z_]\w*$")

SETTING_TYPES = {"color", "choice", "range", "boolean", "key", "number", "text"}


class SettingDefinition(BaseModel):
    key: str = Field(pattern=r"^[a-z][a-z0-9_]*$")
    label: str = Field(min_length=1, max_length=80)
    type: str = Field(pattern=r"^(color|choice|range|boolean|key|number|text)$")
    default: Any
    options: list[str] = Field(default_factory=list)
    minimum: float | None = None
    maximum: float | None = None
    description: str = ""
    group: str = Field(default="General", min_length=1, max_length=40)

    @model_validator(mode="after")
    def _choice_needs_options(self) -> "SettingDefinition":
        if self.type == "choice" and not self.options:
            raise ValueError("choice settings require options")
        if self.type == "choice" and self.default not in self.options:
            raise ValueError("choice default must be one of options")
        return self

    @field_validator("default")
    @classmethod
    def _validate_default(cls, v: Any, info) -> Any:
        stype = info.data.get("type")
        if stype == "boolean" and not isinstance(v, bool):
            raise ValueError("boolean default must be bool")
        if stype in {"range", "number"} and not isinstance(v, (int, float)):
            raise ValueError("numeric default must be a number")
        if stype == "color" and not (isinstance(v, str) and re.fullmatch(r"#[0-9A-Fa-f]{6}", v)):
            raise ValueError("color default must be #RRGGBB")
        if stype == "choice" and info.data.get("options") and v not in info.data["options"]:
            raise ValueError("choice default must be one of options")
        return v


class GameDefinition(BaseModel):
    id: str = Field(pattern=r"^[a-z][a-z0-9_-]{1,63}$")
    name: str = Field(min_length=1, max_length=120)
    description: str = Field(default="", max_length=500)
    category: str = Field(default="Uncategorized", min_length=1, max_length=60)
    version: str = "1.0.0"
    author: str = ""
    entrypoint: str
    cover: str | None = None  # basename only, served from the assets dir
    tags: list[str] = Field(default_factory=list)
    settings: list[SettingDefinition] = Field(default_factory=list)

    @field_validator("entrypoint")
    @classmethod
    def _valid_entrypoint(cls, v: str) -> str:
        if not _ENTRYPOINT_RE.fullmatch(v):
            raise ValueError("entrypoint must look like 'module.path:function'")
        return v

    @field_validator("cover")
    @classmethod
    def _cover_is_basename(cls, v: str | None) -> str | None:
        if v is not None and ("/" in v or "\\" in v or ".." in v or not v):
            raise ValueError("cover must be a plain file name (no paths)")
        return v

    def setting_by_key(self, key: str) -> SettingDefinition | None:
        return next((s for s in self.settings if s.key == key), None)

    def default_settings(self) -> dict[str, Any]:
        return {s.key: s.default for s in self.settings}


class GameRegistry:
    """In-memory registry of GameDefinitions (insertion = registration order)."""

    def __init__(self) -> None:
        self._games: dict[str, GameDefinition] = {}
        self._entrypoints: dict[str, Callable[..., Any]] = {}

    def register(self, definition: GameDefinition, entrypoint: Callable[..., Any] | None = None) -> GameDefinition:
        if definition.id in self._games:
            raise ValueError(f"Duplicate game id: {definition.id!r}")
        self._games[definition.id] = definition
        if entrypoint is not None:
            self._entrypoints[definition.id] = entrypoint
        return definition

    def unregister(self, game_id: str) -> None:
        self._games.pop(game_id, None)
        self._entrypoints.pop(game_id, None)

    def get(self, game_id: str) -> GameDefinition | None:
        return self._games.get(game_id)

    def all(self) -> list[GameDefinition]:
        return sorted(self._games.values(), key=lambda g: (g.name.lower(), g.id))

    def search(self, query: str = "", category: str = "") -> list[GameDefinition]:
        q = query.strip().lower()
        result = self.all()
        if category and category.lower() != "all":
            result = [g for g in result if g.category.lower() == category.lower()]
        if q:
            result = [
                g for g in result
                if q in g.name.lower() or q in g.description.lower()
                or q in g.category.lower() or any(q in t.lower() for t in g.tags)
            ]
        return result

    def categories(self) -> list[str]:
        return sorted({g.category for g in self._games.values()})

    def entrypoint_for(self, game_id: str) -> Callable[..., Any] | None:
        return self._entrypoints.get(game_id)

    def __contains__(self, game_id: str) -> bool:
        return game_id in self._games

    def __len__(self) -> int:
        return len(self._games)

    def clear(self) -> None:
        self._games.clear()
        self._entrypoints.clear()


default_registry = GameRegistry()


def register_game(definition: GameDefinition, registry: GameRegistry | None = None):
    """Decorator: register ``definition`` and bind the decorated function as its entrypoint."""
    target = registry if registry is not None else default_registry  # empty registry is falsy

    def decorator(fn: Callable[..., Any]) -> Callable[..., Any]:
        target.register(definition, entrypoint=fn)
        return fn

    return decorator
