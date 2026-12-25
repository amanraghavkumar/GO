import pytest

import gameorbit
from gameorbit import find_available_port


def test_version():
    assert gameorbit.__version__ == "0.8.0"


def test_find_available_port_returns_free_port():
    port = find_available_port(18765)
    assert 18765 <= port <= 18765 + 20


def test_launch_rejects_non_loopback():
    with pytest.raises(ValueError):
        gameorbit.launch(host="0.0.0.0", block=False)


def test_launch_rejects_bad_port():
    with pytest.raises(ValueError):
        gameorbit.launch(port=99999, block=False)


def test_runner_rejects_unsafe_entrypoint():
    from gameorbit.runner import load_entrypoint
    with pytest.raises(ValueError):
        load_entrypoint("../evil:run")
    with pytest.raises(ValueError):
        load_entrypoint("no_colon")
