#!/usr/bin/env python3
"""GameOrbit preflight check — apne laptop pe PyPI se pehle sab kuch verify karein.

Usage:
    python preflight.py              # dashboard + saare 5 games (windows khulenge)
    python preflight.py --no-games   # sirf dashboard/API check, koi game window nahi
    python preflight.py --port 8899  # custom port

Exit code 0 = sab pass, 1 = kuch fail hua (details neeche dikhengi).
"""

from __future__ import annotations

import argparse
import json
import os
import platform
import subprocess
import sys
import time
import urllib.error
import urllib.request

GREEN, RED, YELLOW, DIM, RESET = "\033[92m", "\033[91m", "\033[93m", "\033[2m", "\033[0m"
if os.name == "nt" and not os.environ.get("WT_SESSION"):
    GREEN = RED = YELLOW = DIM = RESET = ""

RESULTS: list[tuple[str, bool, str]] = []


def record(name: str, ok: bool, detail: str = "") -> bool:
    RESULTS.append((name, ok, detail))
    mark = f"{GREEN}PASS{RESET}" if ok else f"{RED}FAIL{RESET}"
    print(f"  [{mark}] {name}" + (f" {DIM}— {detail}{RESET}" if detail else ""))
    return ok


def info(msg: str) -> None:
    print(f"{DIM}        {msg}{RESET}")


def section(title: str) -> None:
    print(f"\n{YELLOW}▶ {title}{RESET}")


# Openers that ignore system proxies: localhost ko proxy se bypass karna zaroori hai.
_opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def get(url: str, timeout: float = 15):
    with _opener.open(url, timeout=timeout) as r:
        return r.status, r.read()


def post(url: str, body: dict | None = None, timeout: float = 30):
    data = json.dumps(body or {}).encode()
    req = urllib.request.Request(
        url, data=data, method="POST", headers={"Content-Type": "application/json"}
    )
    try:
        with _opener.open(req, timeout=timeout) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as exc:  # 409 / 422 bhi valid responses hain
        return exc.code, exc.read()


def put(url: str, body: dict, timeout: float = 30):
    """Settings endpoint PUT use karta hai (POST nahi -> 405)."""
    req = urllib.request.Request(
        url, data=json.dumps(body).encode(), method="PUT",
        headers={"Content-Type": "application/json"},
    )
    try:
        with _opener.open(req, timeout=timeout) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read()


def runner_process_count() -> int | None:
    """GameOrbit ke child game processes ginno. Windows/macOS/Linux — best effort."""
    try:
        if os.name == "nt":
            out = subprocess.run(
                ["powershell", "-NoProfile", "-Command",
                 # Name filter is essential: the PowerShell process running this
                 # query has 'gameorbit.runner' in its own command line, so an
                 # unfiltered match always returns 1 (it counts itself).
                 "Get-CimInstance Win32_Process | "
                 "Where-Object { $_.Name -like 'python*' -and "
                 "$_.CommandLine -like '*gameorbit.runner*' } | "
                 "Measure-Object | Select-Object -ExpandProperty Count"],
                capture_output=True, text=True, timeout=25,
            ).stdout.strip()
            return int(out) if out.isdigit() else None
        out = subprocess.run(
            ["ps", "-eo", "pid,args"], capture_output=True, text=True, timeout=25
        ).stdout
        own = os.getpid()
        count = 0
        for line in out.splitlines():
            parts = line.strip().split(maxsplit=1)
            if len(parts) != 2 or not parts[0].isdigit():
                continue
            pid, cmd = int(parts[0]), parts[1]
            if pid != own and "gameorbit.runner" in cmd:
                count += 1
        return count
    except (OSError, subprocess.SubprocessError, ValueError):
        return None


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8899)
    ap.add_argument("--no-games", action="store_true", help="game windows mat kholo")
    args = ap.parse_args()

    print(f"\n{'=' * 62}\n  GameOrbit preflight check\n{'=' * 62}")

    # ---------------------------------------------------------------- 1
    section("1. Python aur platform")
    v = sys.version_info
    # Minimum version package ke metadata se padho — code me hardcode na karein.
    min_py = "3.10"
    try:
        from importlib.metadata import metadata

        requires = metadata("gameorbit").get("Requires-Python") or ""
        import re

        m = re.search(r">=\s*(\d+)\.(\d+)", requires)
        if m:
            min_py = f"{m.group(1)}.{m.group(2)}"
    except Exception:  # noqa: BLE001 - metadata na mile to fallback
        pass
    min_tuple = tuple(int(x) for x in min_py.split("."))
    record(f"Python {platform.python_version()} (supported: >={min_py})", v[:2] >= min_tuple,
           "" if v[:2] >= min_tuple else f"GameOrbit ko Python {min_py}+ chahiye")
    record(f"Platform: {platform.system()} {platform.release()}", True,
           platform.machine())

    # ---------------------------------------------------------------- 2
    section("2. Package install")
    try:
        import gameorbit
    except ImportError as exc:
        record("import gameorbit", False, str(exc))
        
        print(f"\n{RED}Package install nahi hai. Chalayein: pip install gameorbit{RESET}")
        return 1

    record("import gameorbit", True, f"version {gameorbit.__version__}")
    record("__version__ mila", bool(getattr(gameorbit, "__version__", "")),
           gameorbit.__version__)

    try:
        import pygame
        record(f"pygame-ce {pygame.version.ver}", tuple(int(x) for x in pygame.version.ver.split(".")[:2]) >= (2, 5),
               "" if os.environ.get("SDL_VIDEODRIVER") != "dummy" else "headless mode")
    except ImportError:
        record("import pygame", False, "pip install pygame-ce")
        return 1
    except Exception as exc:  # noqa: BLE001
        record("pygame version", False, f"{type(exc).__name__}: {exc}")

    # package data (cover art) sach me aayi ya nahi
    import pathlib
    pkg_dir = pathlib.Path(gameorbit.__file__).parent
    svgs = list((pkg_dir / "games").rglob("*.svg"))
    record("Game cover art package me shamil hai", len(svgs) >= 5, f"{len(svgs)} SVG files")

    # ---------------------------------------------------------------- 3
    section("3. Dashboard start")
    before = runner_process_count()
    t0 = time.time()
    try:
        handle = gameorbit.launch(port=args.port, open_browser=False, block=False)
    except Exception as exc:  # noqa: BLE001
        record("launch()", False, f"{type(exc).__name__}: {exc}")
        return 1
    start_ms = (time.time() - t0) * 1000
    url = handle.url.rstrip("/")
    record("launch() ne handle diya", True, f"{url} ({start_ms:.0f} ms)")
    info("(browser khud kholna ho to: python -c \"import gameorbit; gameorbit.launch()\")")

    try:
        # ------------------------------------------------------------ 4
        section("4. Health aur state API")
        status, body = get(url + "/api/health")
        health = json.loads(body)
        record("/api/health", status == 200 and health.get("status") == "ok", json.dumps(health))
        record("health me version report hota hai", bool(health.get("version")), health.get("version", "missing"))

        status, body = get(url + "/api/state")
        games = json.loads(body)["games"]
        record("/api/state", status == 200 and len(games) == 5, f"{len(games)} games")
        ids = sorted(g["id"] for g in games)
        expected = ["flappybird", "game_2048", "pong", "snake", "tictactoe"]
        record("saare 5 games discover hue", ids == expected, ", ".join(ids))

        t0 = time.time()
        get(url + "/api/state")
        record("/api/state response time", True, f"{(time.time() - t0) * 1000:.0f} ms")

        status, html = get(url + "/")
        html_text = html.decode("utf-8", "replace")
        record("dashboard HTML serve hota hai", status == 200 and len(html_text) > 5000, f"{len(html_text)} bytes")
        record("offline bootstrap embed present", "__GAMEORBIT_BOOTSTRAP__" in html_text)

        # covers
        cover_ok = 0
        for gid in ids:
            try:
                st, data = get(url + f"/api/games/{gid}/cover")
                if st == 200 and data:
                    cover_ok += 1
            except urllib.error.HTTPError:
                pass
        record("har game ka cover art load hota hai", cover_ok == 5, f"{cover_ok}/5")

        # ------------------------------------------------------------ 5
        section("5. Settings save/load (persistence)")
        st, body = get(url + "/api/games/snake/settings")
        defs = json.loads(body)["definitions"]
        current = json.loads(body)["values"]
        record("snake settings schema mila", st == 200 and len(defs) > 0, f"{len(defs)} settings")
        # koi numeric setting dhoondo jise safely badla ja sake
        numeric = next((d for d in defs if d["type"] in ("range", "number")), None)
        if numeric:
            key = numeric["key"]
            lo = numeric.get("minimum")
            hi = numeric.get("maximum")
            original = current.get(key)
            probe = int(lo) + 1 if isinstance(lo, (int, float)) else 2
            if isinstance(hi, (int, float)) and probe > hi:
                probe = int(hi)
            if probe == original and isinstance(hi, (int, float)) and probe - 1 >= (lo or 0):
                probe = int(probe) - 1
            st, _ = put(url + "/api/games/snake/settings", {key: probe})
            _, body2 = get(url + "/api/games/snake/settings")
            saved = json.loads(body2)["values"].get(key)
            record(f"setting '{key}' save + reload", st == 200 and saved == probe,
                   f"set {probe}, read back {saved}")
            if original is not None:
                put(url + "/api/games/snake/settings", {key: original})
            _, body3 = get(url + "/api/games/snake/settings")
            record(f"setting '{key}' restore", json.loads(body3)["values"].get(key) == original,
                   f"wapis {original}")

        st, body = put(url + "/api/games/snake/settings", {"__invalid_key__": 123})
        record("unknown setting reject hoti hai (422)", st == 422, f"HTTP {st}")

        st, body = put(url + "/api/games/snake/settings", {"speed": 99999})
        record("out-of-range value reject hoti hai (422)", st == 422, f"HTTP {st}")

        # ------------------------------------------------------------ 6
        section("6. Game launch / stop lifecycle")
        if args.no_games:
            info("--no-games diya gaya, ye section skip kiya")
        else:
            for gid in ids:
                st, body = post(url + f"/api/games/{gid}/launch")
                launched = st == 200
                if launched:
                    # running hone tak poll karo
                    deadline = time.time() + 15
                    running = False
                    while time.time() < deadline:
                        _, st_body = get(url + f"/api/games/{gid}/status")
                        if json.loads(st_body).get("running"):
                            running = True
                            break
                        time.sleep(0.25)
                    record(f"{gid} launch", running, "window khulni chahiye")
                else:
                    record(f"{gid} launch", False, f"HTTP {st}")
                    continue

                st, _ = post(url + f"/api/games/{gid}/launch")
                record(f"{gid} duplicate launch → 409", st == 409, f"HTTP {st}")

                st, _ = post(url + f"/api/games/{gid}/stop")
                time.sleep(0.3)
                _, st_body = get(url + f"/api/games/{gid}/status")
                record(f"{gid} stop", st == 200 and not json.loads(st_body).get("running"))

            # ek saath saare games
            print()
            for gid in ids:
                post(url + f"/api/games/{gid}/launch")
            time.sleep(2)
            _, st_body = get(url + "/api/state")
            running = [g["id"] for g in json.loads(st_body)["games"] if g["running"]]
            record("paanchon games ek saath chal sakte hain", len(running) == 5, f"{len(running)}/5 running")

    finally:
        # ------------------------------------------------------------ 7
        section("7. Shutdown aur cleanup")
        try:
            handle.shutdown()
            time.sleep(1.5)
            port_closed = False
            try:
                get(url + "/api/health", timeout=3)
            except (urllib.error.URLError, OSError, TimeoutError):
                port_closed = True
            record("dashboard shutdown", port_closed, "port band ho gaya")

            after = runner_process_count()
            if before is None or after is None:
                info("process count is platform par available nahi — manually check karein")
            else:
                record("koi orphan game process nahi bacha", after <= before, f"pehle {before}, ab {after}")
        except Exception as exc:  # noqa: BLE001
            record("shutdown", False, f"{type(exc).__name__}: {exc}")

    # ---------------------------------------------------------------- summary
    failed = [r for r in RESULTS if not r[1]]
    print(f"\n{'=' * 62}")
    if failed:
        print(f"{RED}{len(failed)} check FAIL hua{RESET} ({len(RESULTS) - len(failed)}/{len(RESULTS)} pass)")
        for name, _, detail in failed:
            print(f"  {RED}✗{RESET} {name}" + (f" — {detail}" if detail else ""))
        print(f"\nForan CHANGELOG me fail ki gayi platform/Python version likh dein.")
        return 1
    print(f"{GREEN}sab {len(RESULTS)} checks PASS{RESET} — ye build PyPI ke liye theek hai.")
    print(f"{DIM}Agar games visually theek lage (graphics/audio/speed), to release kar dein.{RESET}")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        print("\nRok diya gaya (Ctrl+C).")
        sys.exit(130)
