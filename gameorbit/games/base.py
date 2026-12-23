"""Base class for future pygame-ce games.

Games are plain functions/classes whose entrypoint receives the merged
per-game settings dict. They run in a *separate process* (see
``gameorbit.launcher``), so a crashing game can never take the dashboard
down. This module is an interface only — no games ship in Prompt 001.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any


class BaseGame(ABC):
    """Optional class-based interface. Function entrypoints are simpler."""

    def __init__(self, settings: dict[str, Any] | None = None) -> None:
        self.settings: dict[str, Any] = settings or {}

    @abstractmethod
    def run(self) -> int:
        """Run the game loop. Return a process exit code (0 = clean exit)."""
        raise NotImplementedError
