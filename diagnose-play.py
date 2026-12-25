r"""Diagnose why "Play" does not open a game window.

Run it from your GameOrbit folder with the venv python:

    .\.venv\Scripts\python.exe diagnose-play.py

It prints your environment, then does exactly what the dashboard's Play
button does, so the real error becomes visible. Nothing is modified.
Safe to delete afterwards.
"""

from __future__ import annotations

import os
import platform
import subprocess
import sys
import time

BAR = "=" * 62


def head(title: str) -> None:
    print(f"\n{BAR}\n{title}\n{BAR}")


def main() -> int:
    head("1. Versions")
    print("python      :", sys.version.split()[0])
    print("executable  :", sys.executable)
    print("platform    :", platform.platform())
    try:
        import gameorbit

        print("gameorbit   :", gameorbit.__version__)
        print("location    :", os.path.dirname(gameorbit.__file__))
    except Exception as exc:  # noqa: BLE001
        print("gameorbit   : IMPORT FAILED ->", exc)
        return 1
    try:
        import pygame

        print("pygame-ce   :", pygame.version.ver, "| SDL", ".".join(map(str, pygame.get_sdl_version())))
    except Exception as exc:  # noqa: BLE001
        print("pygame      : IMPORT FAILED ->", exc)
        print('\nFIX:  .\\.venv\\Scripts\\python.exe -m pip install "pygame-ce>=2.5,<3"')
        return 1

    head("2. Display environment (the usual culprit)")
    bad = False
    for var in ("SDL_VIDEODRIVER", "SDL_AUDIODRIVER"):
        value = os.environ.get(var)
        if value:
            print(f"{var} = {value}   <-- SET")
            if value == "dummy":
                bad = True
        else:
            print(f"{var} = (not set)   ok")
    if bad:
        print(
            "\nPROBLEM FOUND: SDL_VIDEODRIVER=dummy makes pygame draw to a\n"
            "hidden buffer instead of a real window. That is why the game\n"
            "'launches' but you never see it.\n\n"
            "FIX (PowerShell, this session only):\n"
            '    Remove-Item Env:SDL_VIDEODRIVER -ErrorAction SilentlyContinue\n'
            '    Remove-Item Env:SDL_AUDIODRIVER -ErrorAction SilentlyContinue\n\n'
            "FIX (permanent, if it is set at user level):\n"
            '    [Environment]::SetEnvironmentVariable("SDL_VIDEODRIVER", $null, "User")\n'
            '    [Environment]::SetEnvironmentVariable("SDL_AUDIODRIVER", $null, "User")\n'
            "    (then close and reopen PowerShell)"
        )

    head("3. Can pygame open a real window? (3 seconds)")
    try:
        import pygame

        pygame.init()
        screen = pygame.display.set_mode((420, 240))
        pygame.display.set_caption("GameOrbit window test")
        for i in range(3):
            screen.fill((18, 20, 34))
            pygame.display.flip()
            time.sleep(1)
        pygame.quit()
        print("OK: a window appeared and pygame could draw to it.")
    except Exception as exc:  # noqa: BLE001
        print("FAILED:", type(exc).__name__, exc)
        return 1

    head("4. Run a game exactly like the Play button does")
    from gameorbit.discovery import discover_games
    from gameorbit.registry import default_registry

    discover_games()
    games = sorted(g.id for g in default_registry.all())
    print("registered games:", ", ".join(games) or "NONE")
    if "snake" not in games:
        print("PROBLEM: snake is not registered — discovery is failing.")
        return 1

    definition = default_registry.get("snake")
    argv = [
        sys.executable,
        "-m",
        "gameorbit.runner",
        "--entrypoint",
        definition.entrypoint,
        "--game-id",
        "snake",
    ]
    print("command:", " ".join(argv))
    print("waiting 6 seconds — the snake window should appear...")

    proc = subprocess.Popen(argv, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    deadline = time.time() + 6
    while time.time() < deadline:
        if proc.poll() is not None:
            break
        time.sleep(0.2)

    if proc.poll() is None:
        print("\nRESULT: the game process is RUNNING (pid %s)." % proc.pid)
        print("So the game did start — the window was probably behind the browser")
        print("or minimised. Try Alt+Tab, or check the taskbar.")
        proc.terminate()
        try:
            out = proc.communicate(timeout=5)[0]
        except subprocess.TimeoutExpired:
            proc.kill()
            out = ""
        return 0

    out = proc.communicate()[0] or ""
    print(f"\nRESULT: the game process EXITED immediately (code {proc.returncode})")
    print("--- game output ---")
    print(out.strip() or "(no output)")
    print("-------------------")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
