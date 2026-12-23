"""Game discovery: import every submodule of ``gameorbit.games``.

Games self-register on import. Import failures are logged and skipped
so one broken game cannot prevent the dashboard from starting. Also
honours the ``gameorbit.games`` setuptools entry-point group for
third-party installs.
"""

from __future__ import annotations

import importlib
import logging
import pkgutil
from typing import Iterable

from gameorbit.registry import GameRegistry, default_registry

logger = logging.getLogger("gameorbit.discovery")


def _discover_package(package: str = "gameorbit.games", registry: GameRegistry | None = None) -> list[str]:
    if registry is None:
        registry = default_registry
    try:
        pkg = importlib.import_module(package)
    except ImportError:
        return []
    imported: list[str] = []
    for mod in pkgutil.iter_modules(pkg.__path__, prefix=package + "."):
        if mod.name.endswith(".base") or mod.name.endswith(".__init__"):
            continue
        try:
            module = importlib.import_module(mod.name)
            # If the module was imported before (e.g. by an earlier test),
            # its decorator only registered into the default registry —
            # re-register into the requested registry when missing.
            game_def = getattr(module, "GAME", None)
            if game_def is not None and registry.get(game_def.id) is None:
                registry.register(game_def, entrypoint=getattr(module, "run", None))
            imported.append(mod.name)
        except Exception:
            logger.exception("Failed to import game module %s; skipping", mod.name)
    return imported


def _discover_entry_points(registry: GameRegistry | None = None) -> list[str]:
    try:
        from importlib.metadata import entry_points
    except ImportError:
        return []
    try:
        eps = entry_points(group="gameorbit.games")
    except TypeError:  # very old importlib.metadata
        return []
    loaded: list[str] = []
    for ep in eps:
        try:
            ep.load()
            loaded.append(ep.name)
        except Exception:
            logger.exception("Failed to load game entry point %s; skipping", ep.name)
    return loaded


def discover_games(
    registry: GameRegistry | None = None,
    *,
    package: str = "gameorbit.games",
    include_entry_points: bool = True,
) -> Iterable[str]:
    """Discover and register all available games. Returns loaded names."""
    loaded = _discover_package(package, registry)
    if include_entry_points:
        loaded += _discover_entry_points(registry)
    logger.info("Discovered %d game module(s)", len(loaded))
    return loaded
