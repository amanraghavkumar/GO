"""Live settings polling for a running game process.

The dashboard is the source of truth (``PUT /api/games/{id}/settings``).
A running game polls ``GET .../settings`` over HTTP and applies changes
when the payload hash differs from the last applied one. Polling fails
silently — if the dashboard goes away, the game keeps its last settings
and stays playable.
"""

from __future__ import annotations

import hashlib
import json
import os
import urllib.error
import urllib.request
from typing import Any


class LiveSettingsPoller:
    def __init__(self, game_id: str = "snake", *, base_url: str | None = None,
                 interval: float = 0.4, timeout: float = 2.0) -> None:
        self.game_id = game_id
        self.base_url = (base_url or os.environ.get("GAMEORBIT_DASHBOARD_URL", "")).rstrip("/")
        self.interval = interval
        self.timeout = timeout
        self._last_fetch = 0.0
        self._last_hash: str | None = None

    @property
    def enabled(self) -> bool:
        return bool(self.base_url)

    def _hash(self, values: dict) -> str:
        return hashlib.sha256(json.dumps(values, sort_keys=True).encode()).hexdigest()

    def poll(self, now: float) -> dict[str, Any] | None:
        """Return new settings values if changed, else None."""
        if not self.enabled or now - self._last_fetch < self.interval:
            return None
        self._last_fetch = now
        url = f"{self.base_url}/api/games/{self.game_id}/settings"
        try:
            with urllib.request.urlopen(url, timeout=self.timeout) as response:
                payload = json.loads(response.read().decode("utf-8"))
        except (OSError, urllib.error.URLError, json.JSONDecodeError, ValueError):
            return None
        values = payload.get("values")
        if not isinstance(values, dict):
            return None
        digest = self._hash(values)
        if digest == self._last_hash:
            return None
        self._last_hash = digest
        return values
