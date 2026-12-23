"""Filesystem locations for GameOrbit user data.

Everything user-owned (per-game settings, preferences) lives under one
data directory so it never pollutes the installed package:

* ``$GAMEORBIT_HOME`` if set (used by tests),
* else ``$XDG_DATA_HOME/gameorbit`` or ``~/.local/share/gameorbit``.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path


@dataclass(frozen=True)
class Paths:
    data_dir: Path
    settings_dir: Path = field(init=False)
    assets_dir: Path = field(init=False)

    def __post_init__(self) -> None:
        object.__setattr__(self, "settings_dir", self.data_dir / "settings")
        object.__setattr__(self, "assets_dir", self.data_dir / "assets")

    def ensure_dirs(self) -> None:
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.settings_dir.mkdir(parents=True, exist_ok=True)
        self.assets_dir.mkdir(parents=True, exist_ok=True)

    def game_settings_file(self, game_id: str) -> Path:
        # game_id is validated by GameDefinition before use; guard anyway.
        if "/" in game_id or "\\" in game_id or ".." in game_id:
            raise ValueError(f"Unsafe game id: {game_id!r}")
        return self.settings_dir / f"{game_id}.json"

    @property
    def preferences_file(self) -> Path:
        return self.data_dir / "preferences.json"

    def game_data_file(self, game_id: str, filename: str) -> Path:
        """Per-game data file (high scores etc.), confined to the data dir."""
        if "/" in game_id or "\\" in game_id or ".." in game_id:
            raise ValueError(f"Unsafe game id: {game_id!r}")
        if "/" in filename or "\\" in filename or ".." in filename or not filename:
            raise ValueError("filename must be a plain file name")
        return self.data_dir / "games" / game_id / filename


def atomic_write_text(path: Path, text: str) -> None:
    """Write ``text`` to ``path`` atomically (temp file + ``os.replace``).

    A crash mid-write must never leave a truncated JSON file behind;
    readers treat corrupt files as "no data", which would silently lose
    settings or best scores.
    """
    import os
    import tempfile

    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=str(path.parent), prefix=path.name + ".", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(text)
        os.replace(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def get_paths() -> Paths:
    override = os.environ.get("GAMEORBIT_HOME")
    if override:
        return Paths(Path(override).expanduser())
    xdg = os.environ.get("XDG_DATA_HOME")
    base = Path(xdg).expanduser() if xdg else Path.home() / ".local" / "share"
    return Paths(base / "gameorbit")
