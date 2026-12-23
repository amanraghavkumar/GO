import time

import pytest

from gameorbit.launcher import GameAlreadyRunningError, GameNotRunningError
from conftest import make_definition


def _register(reg, entrypoint, game_id="dummy"):
    reg.register(make_definition(game_id, entrypoint=entrypoint))


def test_launch_real_subprocess_and_stop(registry, settings_manager, dummy_game_module):
    _register(registry, "dummy_game_mod:run_sleep")
    from gameorbit.launcher import GameLauncher
    launcher = GameLauncher(registry=registry, settings_manager=settings_manager)
    try:
        result = launcher.launch("dummy")
        assert result.pid > 0 and launcher.is_running("dummy")
        with pytest.raises(GameAlreadyRunningError):
            launcher.launch("dummy")
        launcher.stop("dummy")
        assert not launcher.is_running("dummy")
    finally:
        launcher.stop_all()


def test_game_exit_is_reaped_and_not_running(registry, settings_manager, dummy_game_module):
    _register(registry, "dummy_game_mod:run_ok")
    from gameorbit.launcher import GameLauncher
    launcher = GameLauncher(registry=registry, settings_manager=settings_manager)
    launcher.launch("dummy")
    deadline = time.time() + 10
    while launcher.is_running("dummy") and time.time() < deadline:
        time.sleep(0.1)
    assert not launcher.is_running("dummy")
    assert (dummy_game_module / "marker.txt").read_text() == "ran"


def test_stop_non_running_raises(launcher):
    with pytest.raises(GameNotRunningError):
        launcher.stop("demo")


def test_unknown_game_launch_raises(launcher):
    with pytest.raises(KeyError):
        launcher.launch("nope")


def test_restart(registry, settings_manager, dummy_game_module):
    _register(registry, "dummy_game_mod:run_sleep")
    from gameorbit.launcher import GameLauncher
    launcher = GameLauncher(registry=registry, settings_manager=settings_manager)
    try:
        first = launcher.launch("dummy")
        second = launcher.restart("dummy")
        assert second.pid != first.pid
        assert launcher.is_running("dummy")
    finally:
        launcher.stop_all()


def test_old_monitor_does_not_unregister_the_replacement_child(
    registry, settings_manager, dummy_game_module
):
    """The previous child's monitor thread must not erase the new child.

    Regression test for the Windows-only restart race. Modelled deterministically:
    restart, then let the *old* child's monitor thread finish late (which is
    exactly what happened on Windows) and assert the replacement is still
    registered. Before the fix the thread popped by game id, so ``is_running``
    returned False while a healthy game was running.
    """
    _register(registry, "dummy_game_mod:run_sleep")
    from gameorbit.launcher import GameLauncher

    launcher = GameLauncher(registry=registry, settings_manager=settings_manager)
    try:
        launcher.launch("dummy")
        with launcher._lock:
            old = launcher._running["dummy"]

        launcher.restart("dummy")          # replacement child registered
        assert launcher.is_running("dummy")

        launcher._monitor(old)             # old monitor thread wakes up late

        assert launcher.is_running("dummy"), "old monitor erased the new child"
        assert launcher.running_ids() == ["dummy"]
    finally:
        launcher.stop_all()
