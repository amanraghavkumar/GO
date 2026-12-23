"""Game lifecycle manager.

Games run as *child processes* (``python -m gameorbit.runner``) so a
crash or hang in a game cannot take the dashboard down, and the browser
never talks to the game window directly — it talks to this manager via
the REST API / WebSockets, and the manager supervises the process.

Guarantees: duplicate launches are rejected, stopping/restarting is
explicit, a monitor thread reaps exited processes and reports crashes
through an optional event callback (used by the WebSocket hub).
"""

from __future__ import annotations

import logging
import os
import re
import subprocess
import sys
import threading
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Callable

from gameorbit.registry import GameDefinition, GameRegistry, default_registry
from gameorbit.settings import GameSettingsManager

logger = logging.getLogger("gameorbit.launcher")

_ENTRYPOINT_RE = re.compile(r"^[A-Za-z_][\w.]*:[A-Za-z_]\w*$")


class GameAlreadyRunningError(RuntimeError):
    pass


class GameNotRunningError(RuntimeError):
    pass


class GameNotFoundError(KeyError):
    pass


@dataclass
class ManagedGame:
    game_id: str
    pid: int
    started_at: str
    process: subprocess.Popen = field(repr=False)
    crashed: bool = False


@dataclass
class LaunchResult:
    game_id: str
    pid: int
    started_at: str


class GameLauncher:
    def __init__(
        self,
        registry: GameRegistry | None = None,
        settings_manager: GameSettingsManager | None = None,
        on_event: Callable[[str, dict], None] | None = None,
        dashboard_url: str | None = None,
    ) -> None:
        if registry is None:  # an empty registry is falsy; see dashboard app
            registry = default_registry
        self.registry = registry
        self.settings_manager = settings_manager if settings_manager is not None else GameSettingsManager()
        self.on_event = on_event
        self.dashboard_url = dashboard_url  # handed to games for live settings
        self._running: dict[str, ManagedGame] = {}
        self._lock = threading.Lock()
        # PIDs we are deliberately shutting down: their non-zero exit code
        # (Windows: 1, POSIX: -SIGTERM) must not be reported as a crash.
        # Keyed by PID, not game id: on restart the old child's monitor thread
        # is still running and must not be confused with the new child.
        self._stopping: set[int] = set()

    # -- queries ---------------------------------------------------------
    def is_running(self, game_id: str) -> bool:
        with self._lock:
            return game_id in self._running

    def running_ids(self) -> list[str]:
        with self._lock:
            return list(self._running)

    def status(self, game_id: str) -> dict:
        self._reap(game_id)
        with self._lock:
            mg = self._running.get(game_id)
        if mg is None:
            return {"game_id": game_id, "running": False, "pid": None, "started_at": None}
        return {"game_id": game_id, "running": True, "pid": mg.pid, "started_at": mg.started_at}

    # -- lifecycle -------------------------------------------------------
    def launch(self, game_id: str) -> LaunchResult:
        definition = self.registry.get(game_id)
        if definition is None:
            raise GameNotFoundError(game_id)
        if not _ENTRYPOINT_RE.fullmatch(definition.entrypoint):
            raise ValueError(f"Unsafe entrypoint for {game_id!r}")
        # Hold the lock across check + spawn + record so two concurrent
        # launches cannot both pass the duplicate check and leak a child.
        with self._lock:
            if game_id in self._running:
                raise GameAlreadyRunningError(game_id)
            # Propagate sys.path so the child can import the game's module
            # (installed package, repo root, or test temp dirs) the same way.
            env = dict(os.environ)
            extra = [p for p in sys.path if p and os.path.isdir(p)]
            env["PYTHONPATH"] = os.pathsep.join(extra + [env.get("PYTHONPATH", "")]).rstrip(os.pathsep)
            if self.dashboard_url:
                env["GAMEORBIT_DASHBOARD_URL"] = self.dashboard_url
            process = subprocess.Popen(
                [sys.executable, "-m", "gameorbit.runner",
                 "--entrypoint", definition.entrypoint, "--game-id", game_id],
                stdin=subprocess.DEVNULL, env=env,
            )
            managed = ManagedGame(
                game_id=game_id, pid=process.pid,
                started_at=datetime.now(timezone.utc).isoformat(), process=process,
            )
            self._running[game_id] = managed
        self._emit("game_started", {"game_id": game_id, "pid": process.pid})
        threading.Thread(target=self._monitor, args=(managed,), daemon=True, name=f"gameorbit-monitor-{game_id}").start()
        return LaunchResult(game_id=game_id, pid=process.pid, started_at=managed.started_at)

    def stop(self, game_id: str, timeout: float = 5.0) -> None:
        with self._lock:
            mg = self._running.get(game_id)
            if mg is not None:
                # Flag this PID so the monitor thread does not treat the
                # resulting non-zero exit code as a crash.
                self._stopping.add(mg.pid)
        if mg is None:
            raise GameNotRunningError(game_id)
        if mg.process.poll() is None:
            mg.process.terminate()
            try:
                mg.process.wait(timeout=timeout)
            except subprocess.TimeoutExpired:
                mg.process.kill()
                mg.process.wait(timeout=5)
        self._reap(game_id)
        self._emit("game_stopped", {"game_id": game_id, "pid": mg.pid})

    def restart(self, game_id: str) -> LaunchResult:
        if self.is_running(game_id):
            self.stop(game_id)
        return self.launch(game_id)

    def stop_all(self) -> None:
        for game_id in self.running_ids():
            try:
                self.stop(game_id)
            except GameNotRunningError:
                pass

    # -- internals -------------------------------------------------------
    def _emit(self, event: str, payload: dict) -> None:
        if self.on_event:
            try:
                self.on_event(event, payload)
            except Exception:
                logger.exception("Launcher event handler failed for %s", event)

    def _reap(self, game_id: str) -> None:
        with self._lock:
            mg = self._running.get(game_id)
        if mg is not None and mg.process.poll() is not None:
            with self._lock:
                self._running.pop(game_id, None)

    def _monitor(self, managed: ManagedGame) -> None:
        returncode = managed.process.wait()
        with self._lock:
            requested = managed.pid in self._stopping
            self._stopping.discard(managed.pid)
            # Only unregister if the registry still points at *this* process.
            # On restart the replacement child is already running by the time
            # this thread wakes up; popping by game id alone would erase the
            # new, healthy process from the registry.
            current = self._running.get(managed.game_id)
            if current is not None and current.process is managed.process:
                self._running.pop(managed.game_id, None)
        # A stop we asked for is not a crash, whatever the exit code says
        # (terminate() yields 1 on Windows and -SIGTERM on POSIX).
        crashed = returncode != 0 and not requested
        if crashed:
            logger.warning("Game %s exited unexpectedly with code %s", managed.game_id, returncode)
            self._emit("game_crashed", {"game_id": managed.game_id, "pid": managed.pid, "exit_code": returncode})
        else:
            if not requested and returncode != 0:
                logger.info("Game %s stopped", managed.game_id)
            self._emit("game_exited", {"game_id": managed.game_id, "pid": managed.pid, "exit_code": returncode})
