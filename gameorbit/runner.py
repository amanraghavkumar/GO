"""Child-process entry point for games: ``python -m gameorbit.runner``.

The dashboard's launcher passes a validated ``module:function``
entrypoint. The runner loads that function, passes it the game's
effective settings (read from the same data directory), and exits with
the function's return code. No eval/exec is used — imports only.
"""

from __future__ import annotations

import argparse
import importlib
import logging
import sys
from typing import Any

logger = logging.getLogger("gameorbit.runner")


def load_entrypoint(spec: str):
    if ":" not in spec:
        raise ValueError(f"Invalid entrypoint {spec!r}")
    module_name, _, attr = spec.partition(":")
    if not module_name or not attr or ".." in module_name or attr.startswith("_"):
        raise ValueError(f"Invalid entrypoint {spec!r}")
    module = importlib.import_module(module_name)
    fn = getattr(module, attr, None)
    if not callable(fn):
        raise ValueError(f"Entrypoint {spec!r} is not callable")
    return fn


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="GameOrbit game runner")
    parser.add_argument("--entrypoint", required=True)
    parser.add_argument("--game-id", default=None, help="Used to load per-game settings")
    args = parser.parse_args(argv)

    fn = load_entrypoint(args.entrypoint)
    settings: dict[str, Any] = {}
    if args.game_id:
        # The child process starts with an empty default registry; discover
        # first so the game receives its *saved* settings, not defaults.
        from gameorbit.discovery import discover_games
        from gameorbit.registry import default_registry
        from gameorbit.settings import GameSettingsManager

        discover_games()
        definition = default_registry.get(args.game_id)
        if definition is not None:
            settings = GameSettingsManager().get(definition)
    try:
        result = fn(settings)
    except Exception:
        logger.exception("Game entrypoint %s crashed", args.entrypoint)
        return 1
    return int(result) if isinstance(result, int) else 0


if __name__ == "__main__":
    sys.exit(main())
