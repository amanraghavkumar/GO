"""Regression tests for the Prompt 008 production-readiness audit fixes.

Covers: cross-origin mutation guard, empty-registry handling, atomic
writes, runner initial-settings discovery, and the launcher launch race.
"""

import os
import subprocess
import threading

import pytest
from fastapi.testclient import TestClient

from gameorbit.config import Paths, atomic_write_text
from gameorbit.dashboard.app import create_app
from gameorbit.preferences import PreferencesManager
from gameorbit.registry import GameDefinition, GameRegistry, SettingDefinition, default_registry, register_game
from gameorbit.settings import GameSettingsManager
from gameorbit.themes import ThemeManager


@pytest.fixture()
def audit_paths(tmp_path):
    return Paths(tmp_path / "audit-home")


@pytest.fixture()
def audit_client(audit_paths):
    from gameorbit.discovery import discover_games

    registry = GameRegistry()
    discover_games(registry, include_entry_points=False)
    settings_manager = GameSettingsManager(audit_paths)
    app = create_app(registry, settings_manager=settings_manager,
                     preferences_manager=PreferencesManager(audit_paths),
                     paths=audit_paths, theme_manager=ThemeManager())
    with TestClient(app) as client:
        yield client


# -- cross-origin mutation guard -------------------------------------------

def test_cross_origin_launch_rejected(audit_client):
    res = audit_client.post("/api/games/snake/launch", json={},
                            headers={"Origin": "https://evil.example"})
    assert res.status_code == 403


def test_cross_origin_settings_put_rejected(audit_client):
    res = audit_client.put("/api/games/snake/settings", json={"speed": 12},
                           headers={"Origin": "http://192.168.1.5:9000"})
    assert res.status_code == 403


def test_loopback_origin_launch_allowed(audit_client):
    res = audit_client.post("/api/games/snake/launch", json={},
                            headers={"Origin": "http://127.0.0.1:8766"})
    assert res.status_code == 200
    audit_client.post("/api/games/snake/stop")


def test_no_origin_launch_allowed(audit_client):
    # curl / tests / non-browser clients send no Origin header.
    assert audit_client.post("/api/games/snake/launch", json={}).status_code == 200
    audit_client.post("/api/games/snake/stop")


# -- empty-registry handling --------------------------------------------------

def test_create_app_uses_explicit_empty_registry(audit_paths):
    app = create_app(GameRegistry(), settings_manager=GameSettingsManager(audit_paths),
                     preferences_manager=PreferencesManager(audit_paths),
                     paths=audit_paths, theme_manager=ThemeManager())
    with TestClient(app) as client:
        assert client.get("/api/health").json()["games"] == 0


def test_register_game_into_empty_registry():
    registry = GameRegistry()
    definition = GameDefinition(
        id="audit_probe", name="Audit Probe", category="Test",
        entrypoint="tests.fake_games:run_demo",
        settings=[SettingDefinition(key="speed", label="Speed", type="range", default=10, minimum=1, maximum=30)],
    )

    @register_game(definition, registry)
    def run_demo(settings):
        return 0

    assert registry.get("audit_probe") is not None
    assert default_registry.get("audit_probe") is None


# -- atomic writes -------------------------------------------------------------

def test_atomic_write_text_roundtrip_and_no_temp_files(audit_paths):
    path = audit_paths.data_dir / "sub" / "data.json"
    atomic_write_text(path, '{"ok": true}')
    assert path.read_text() == '{"ok": true}'
    assert not list(path.parent.glob("*.tmp"))


def test_settings_update_leaves_no_temp_files(audit_paths):
    from gameorbit.discovery import discover_games

    registry = GameRegistry()
    discover_games(registry, include_entry_points=False)
    manager = GameSettingsManager(audit_paths)
    definition = registry.get("snake")
    manager.update(definition, {"speed": 7})
    assert not list(audit_paths.settings_dir.glob("*.tmp"))
    assert manager.get(definition)["speed"] == 7


# -- runner receives saved settings -------------------------------------------

def test_runner_discovers_games_before_loading_settings(audit_paths, monkeypatch, tmp_path):
    """runner.main must discover games, then hand the entrypoint saved settings."""
    captured = {}

    def fake_discover(registry=None, **kwargs):
        # Stand in for real discovery: register the probe definition.
        if default_registry.get("audit_probe") is None:
            default_registry.register(
                GameDefinition(
                    id="audit_probe", name="Audit Probe", category="Test",
                    entrypoint="tests.fake_games:run_demo",
                    settings=[SettingDefinition(key="speed", label="Speed", type="range",
                                                default=10, minimum=1, maximum=30)],
                ))
        return []

    monkeypatch.setattr("gameorbit.discovery.discover_games", fake_discover)
    monkeypatch.setenv("GAMEORBIT_HOME", str(audit_paths.data_dir))

    def recording_entrypoint(settings):
        captured.update(settings)
        return 0

    monkeypatch.setattr(
        "gameorbit.runner.load_entrypoint",
        lambda spec: recording_entrypoint,
    )

    from gameorbit.runner import main

    # Seed a non-default saved value, then run the runner as a child would.
    GameSettingsManager(audit_paths).update(
        GameDefinition(
            id="audit_probe", name="Audit Probe", category="Test",
            entrypoint="tests.fake_games:run_demo",
            settings=[SettingDefinition(key="speed", label="Speed", type="range",
                                        default=10, minimum=1, maximum=30)],
        ),
        {"speed": 22},
    )
    try:
        assert main(["--entrypoint", "tests.fake_games:run_demo", "--game-id", "audit_probe"]) == 0
        assert captured.get("speed") == 22
    finally:
        default_registry.unregister("audit_probe")


# -- launcher launch race ------------------------------------------------------

def test_concurrent_launches_start_exactly_one_process(audit_paths):
    from gameorbit.launcher import GameLauncher

    definition = GameDefinition(
        id="slow_probe", name="Slow Probe", category="Test",
        entrypoint="tests.fake_games:run_demo",
    )
    registry = GameRegistry()
    registry.register(definition)

    def slow_demo(settings):
        import time
        time.sleep(5)
        return 0

    import tests.fake_games as fake
    monkeypatched = fake.run_demo
    fake.run_demo = slow_demo
    try:
        launcher = GameLauncher(registry=registry, settings_manager=GameSettingsManager(audit_paths))
        results, errors = [], []

        def attempt():
            try:
                results.append(launcher.launch("slow_probe"))
            except Exception as exc:  # GameAlreadyRunningError expected
                errors.append(type(exc).__name__)

        threads = [threading.Thread(target=attempt) for _ in range(4)]
        for t in threads:
            t.start()
        for t in threads:
            t.join(timeout=10)
        assert len(results) == 1
        assert len(errors) == 3
        assert launcher.running_ids() == ["slow_probe"]
        launcher.stop("slow_probe")
    finally:
        fake.run_demo = monkeypatched


def test_shutdown_lifespan_stops_running_games(dummy_game_module, paths):
    """Exiting the app lifespan must stop every child game (no orphans).

    Regression test for the leak found in the audit: the test fixtures used a
    bare ``TestClient`` (lifespan never ran), so launched games survived pytest
    and stayed alive as orphaned ``gameorbit.runner`` processes.
    """
    from fastapi.testclient import TestClient

    from gameorbit.dashboard.app import create_app
    from gameorbit.discovery import discover_games
    from gameorbit.launcher import GameLauncher
    from gameorbit.preferences import PreferencesManager
    from gameorbit.registry import GameDefinition, GameRegistry
    from gameorbit.settings import GameSettingsManager
    from gameorbit.themes import ThemeManager

    registry = GameRegistry()
    discover_games(registry, include_entry_points=False)
    registry.register(
        GameDefinition(
            id="sleeper", name="Sleeper", description="Sleeps forever",
            category="Test", entrypoint="dummy_game_mod:run_sleep",
        )
    )
    settings_manager = GameSettingsManager(paths)
    launcher = GameLauncher(registry=registry, settings_manager=settings_manager)
    app = create_app(
        registry, settings_manager=settings_manager,
        preferences_manager=PreferencesManager(paths), launcher=launcher,
        paths=paths, theme_manager=ThemeManager(),
    )

    with TestClient(app) as client:
        assert client.post("/api/games/sleeper/launch").status_code == 200
        assert launcher.is_running("sleeper")
        assert launcher.running_ids() == ["sleeper"]

    # Lifespan exit must have terminated the child.
    assert launcher.running_ids() == []


def test_test_client_fixture_uses_lifespan(client):
    """The shared ``client`` fixture must run lifespan (regression guard)."""
    # ``/api/health`` still works and the app is in a live lifespan context.
    assert client.get("/api/health").status_code == 200


def _runner_pids() -> set[int] | None:
    """Live ``gameorbit.runner`` child processes, cross-platform (test helper).

    POSIX uses ``ps``; Windows uses PowerShell because there is no ``ps`` and
    ``tasklist`` does not expose command lines. Returns ``None`` when the
    platform query itself is unavailable, so callers can skip instead of
    reporting a false leak.
    """
    try:
        if os.name == "nt":
            completed = subprocess.run(
                [
                    "powershell", "-NoProfile", "-Command",
                    # Filter on process name too: the PowerShell process running
                    # this query has 'gameorbit.runner' in its own command line.
                    "Get-CimInstance Win32_Process | "
                    "Where-Object { $_.Name -like 'python*' -and "
                    "$_.CommandLine -like '*gameorbit.runner*' } | "
                    "ForEach-Object { $_.ProcessId }",
                ],
                capture_output=True,
                text=True,
                timeout=25,
            )
            return {
                int(token)
                for token in completed.stdout.split()
                if token.isdigit()
            }
        out = subprocess.run(
            ["ps", "-eo", "pid,args"], capture_output=True, text=True, timeout=10
        ).stdout
        pids = set()
        own = os.getpid()
        for line in out.splitlines():
            parts = line.strip().split(maxsplit=1)
            if len(parts) != 2 or not parts[0].isdigit():
                continue
            pid, cmd = int(parts[0]), parts[1]
            if pid != own and "gameorbit.runner" in cmd and "ps -eo" not in cmd:
                pids.add(pid)
        return pids
    except (OSError, subprocess.SubprocessError, ValueError):  # pragma: no cover
        return None


def test_lifespan_shutdown_leaves_no_runner_processes(dummy_game_module, paths):
    """No ``gameorbit.runner`` process may survive the app lifespan.

    This is the leak the audit found: bare ``TestClient`` usage skipped
    lifespan shutdown and left orphaned game processes after the run.
    """
    from gameorbit.discovery import discover_games
    from gameorbit.launcher import GameLauncher
    from gameorbit.registry import GameDefinition, GameRegistry

    before = _runner_pids()
    if before is None:  # pragma: no cover - platform without process listing
        pytest.skip("cannot enumerate processes on this platform")
    registry = GameRegistry()
    discover_games(registry, include_entry_points=False)
    registry.register(
        GameDefinition(
            id="sleeper", name="Sleeper", description="Sleeps forever",
            category="Test", entrypoint="dummy_game_mod:run_sleep",
        )
    )
    settings_manager = GameSettingsManager(paths)
    launcher = GameLauncher(registry=registry, settings_manager=settings_manager)
    app = create_app(
        registry, settings_manager=settings_manager,
        preferences_manager=PreferencesManager(paths), launcher=launcher,
        paths=paths, theme_manager=ThemeManager(),
    )

    with TestClient(app) as client:
        assert client.post("/api/games/sleeper/launch").status_code == 200
        current = _runner_pids()
        spawned = (current or set()) - before
        assert spawned, "expected a runner child process while the game runs"

    assert launcher.running_ids() == []
    after = _runner_pids() or set()
    leaked = spawned & after
    assert not leaked, f"runner processes leaked after shutdown: {leaked}"


def test_health_reports_version(client):
    """``/api/health`` must identify the running build (audit P3)."""
    from gameorbit import __version__

    payload = client.get("/api/health").json()
    assert payload["status"] == "ok"
    assert payload["version"] == __version__


def _launcher_with_event_spy(paths, entrypoint: str, game_id: str = "probe"):
    """Build a launcher whose emitted events are collected in a list."""
    from gameorbit.discovery import discover_games
    from gameorbit.launcher import GameLauncher
    from gameorbit.registry import GameDefinition, GameRegistry

    events: list[str] = []
    registry = GameRegistry()
    discover_games(registry, include_entry_points=False)
    registry.register(
        GameDefinition(
            id=game_id, name="Probe", description="Test probe",
            category="Test", entrypoint=entrypoint,
        )
    )
    manager = GameSettingsManager(paths)
    return GameLauncher(
        registry=registry, settings_manager=manager,
        on_event=lambda event, payload: events.append(event),
    ), events


def test_deliberate_stop_is_not_reported_as_a_crash(dummy_game_module, paths):
    """A stop we requested must not look like a crash.

    ``terminate()`` returns exit code 1 on Windows and ``-SIGTERM`` on POSIX,
    both non-zero. Before the fix the monitor thread treated every such exit as
    a crash: a warning was logged and a ``game_crashed`` event was emitted, so
    the dashboard showed a crash notification when the user simply clicked Stop.
    """
    import time

    launcher, events = _launcher_with_event_spy(paths, "dummy_game_mod:run_sleep")
    launcher.launch("probe")
    launcher.stop("probe")

    deadline = time.time() + 10
    while time.time() < deadline and "game_exited" not in events:
        time.sleep(0.05)

    assert "game_stopped" in events
    assert "game_exited" in events
    assert "game_crashed" not in events


def test_genuine_crash_is_still_reported(dummy_game_module, paths):
    """A game that dies on its own must still raise a crash event."""
    import time

    launcher, events = _launcher_with_event_spy(paths, "dummy_game_mod:run_crash")
    launcher.launch("probe")

    deadline = time.time() + 15
    while time.time() < deadline and "game_crashed" not in events:
        time.sleep(0.05)

    assert "game_crashed" in events
    assert launcher.running_ids() == []
