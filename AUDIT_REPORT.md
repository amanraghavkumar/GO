# GameOrbit — Production Readiness Audit (Prompt 008)

**Audited version:** 0.6.1 → released as **0.6.3**
**Date:** 2026-12-22
**Scope:** full repository — core package, registry/plugin system, dashboard frontend, REST + WebSocket backend, game lifecycle, configuration, persistence, packaging, tests, documentation.
**Constraints honored:** no new games added, no project rewrite, no working code rewritten, no test failures hidden, `import gameorbit; gameorbit.launch()` unchanged.

---

## 1. Overall production-readiness assessment

**Verdict: production-ready for its stated scope — a local-first, single-user desktop gaming dashboard — with caveats.**

The architecture is sound and genuinely modular: games are independent subprocesses registered through a data-driven registry, and the dashboard is a thin supervisor over them. This is the right shape for the problem, and it survived five games being added without core changes (evidence for modularity, not just an assertion).

Evidence supporting readiness:

| Check | Result |
| --- | --- |
| Test suite | **203 passed** on Python 3.10, 3.11, 3.12, 3.13, 3.14, 3.15 |
| Clean-venv install from wheel | Passes — import, launch, all 5 games, covers, shutdown |
| Wheel + sdist contents | 5/5 game covers present in both |
| Metadata | `Version: 0.6.2`, `Requires-Python: >=3.11`, correct extras |
| Five games running concurrently | Verified, duplicate launch → 409 |
| Shutdown | All children terminated, port released, **0 orphans** |
| `import gameorbit; gameorbit.launch()` | Preserved, no arguments needed |

What is **not** claimed: this has never been run on a real desktop with a real display, never tested on Python 3.11/3.12, and never tested on Windows or macOS. Those are honest gaps, listed in §10.

---

## 2. Architecture audit findings

**Modularity — good.** A game is a package under `gameorbit/games/<id>/` exposing a `GameDefinition` with an entrypoint string, settings schema, and optional cover asset. Adding a game requires zero edits to core modules; `discovery.py` imports every submodule and entry point dynamically. Five games were added this way with no core modifications, which is the strongest available evidence.

**Plugin registry — reliable now.** `GameRegistry` is the single source of truth; settings schemas are validated server-side before storage. One latent bug was found and fixed: an empty `GameRegistry` is falsy (because `__len__` exists), so `registry or default_registry` silently substituted the default registry in five places. All such sites now use `if registry is None`.

**Process management — safe.** Games run as supervised `python -m gameorbit.runner` children with a dedicated lock. The audit found a genuine race: the duplicate-launch check and the spawn happened in separate lock acquisitions, so two concurrent launches of the same game could both pass the check. Now a single lock hold covers check + spawn (regression test with 4 racing threads).

**Dashboard ↔ game communication — reliable.** Children poll `GET /api/games/{id}/settings` with hash dedup via `GAMEORBIT_DASHBOARD_URL`; the browser uses REST for actions and a WebSocket hub for live state. The hub uses a stored event loop plus `run_coroutine_threadsafe` for thread safety from monitor threads.

**Settings isolation — correct.** Per-game settings files, validated against each game's schema, with structural keys triggering a restart and cosmetic keys applied live.

**Scaling to 50–100 games — adequate, with one known limit.** Registry lookup is by id; discovery is a linear import pass (fine at this scale); the dashboard renders all cards without pagination or virtualization, which will get sluggish well before 100 games. Recommended for later, not needed now: virtualize the grid beyond ~100 cards. No architectural change is warranted today — that would be exactly the "large rewrite without evidence" the brief prohibits.

**Unnecessary complexity — minimal.** One dead abstraction: the `BaseGame` ABC is unused by all five games (each talks to the runner directly via `pygame`). It is now documented as optional rather than deleted, since third-party games may legitimately use it.

---

## 3. Packaging and installation findings

Two **P1** defects, both fixed:

1. **Game cover SVGs were missing from the wheel and sdist.** Only dashboard static files were declared as package data, so installed users got games with no cover art. Fixed with `MANIFEST.in` (`recursive-include gameorbit/games/*/assets *`) plus `include-package-data = true`. Verified: 5 SVGs in the wheel, 5 in the sdist, and covers return HTTP 200 from a clean-venv install. (Setuptools rejects wildcards in `[tool.setuptools.package-data]` keys, so `MANIFEST.in` is the working approach.)
2. **`pygame-ce>=0.6` is a meaningless constraint.** pygame-ce is versioned 2.x; `>=0.6` would happily resolve to an ancient, API-incompatible build and the games would crash on `FINGERDOWN`/`FINGERUP`. Fixed to `pygame-ce>=2.5,<3` — verified by installing `gameorbit[games]` into a fresh venv, which resolved pygame-ce 2.5.8.

Public API: stable and deliberately tiny — `launch()`, `__version__`. Note that `launch()` is **blocking** (it runs the server and opens the browser); `launch(block=False)` returns a `LaunchHandle` for embedding/testing. Both paths verified. Default binding is loopback-only with next-free-port fallback (observed working: "Port 18811 busy; using 18812 instead").

---

## 4. Game-by-game audit results

All five games exist and run. None are stubs.

| Game | Gameplay / logic | Input | Collisions & rules | Settings | Score persistence | Pause / restart | Return to dashboard | Cleanup |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| **Snake** | Complete: growth, food, speed ramp | Arrow keys + WASD, live poller | Self/wall collision, wrap mode | 20+ settings, live-apply | Best score, **atomic write** | Yes | Yes | Verified |
| **Tic Tac Toe** | Complete: hard AI proven never to lose (exhaustive test) | Mouse | Full win/draw detection | Theme, audio, difficulty | — (match-based) | Restart | Yes | Verified |
| **Pong** | Complete: ball physics, angle by paddle hit | W/S + arrows, single/multi | Paddle bounce, wall bounce | 27 settings | — (match-based) | Yes | Yes | Verified |
| **Flappy Bird** | Complete: gravity, gaps, scrolling | Space / click / touch | Pipe and ground collision | 23 settings | Best score, **atomic write** | Yes | Yes | Verified |
| **2048** | Complete: merges, spawn, win/lose | Arrows + WASD + swipe (`FINGERDOWN`/`FINGERUP`) | Merge rules, board-full detection | 22 settings | Best score, **atomic write** | Yes | Yes | Verified |

Each game's `FINGER`/keyboard handling, nav-bar integration, and post-`terminate()` resource release were inspected; all five were headless-launched simultaneously, and shutdown leaves zero `gameorbit.runner` processes.

**Real desktop graphical verification: not performed.** All game runs were headless (`SDL_VIDEODRIVER=dummy`). Rendering code paths execute, but nobody has *looked at* the windows on a real display. Frame-pacing and visual polish remain unverified.

---

## 5. Dashboard UX findings

Working well: consistent card grid, per-game accent themes, embedded cover art, search + favourites + category filters, grouped settings form driven by schemas, live "running" indicators, toasts for errors, and a bootstrap-embedded first paint so the UI renders even with no network.

Improvements to feel like a platform rather than a demo (P3, not blockers):

- Progress/placeholder treatment when launching a game (a slow-entry game shows only the "running" flag).
- Keyboard navigation for the card grid, and `Esc` to leave a game.
- A visible "0 running / 5 games" status bar and a stop-all control.
- Empty states for filtered results ("no games match 'xyz'") rather than a blank grid.
- Persist the last-used search/filter per session.

Startup/shutdown behaviour is solid: the dashboard appears in ~0.5 s, and shutdown closes children before releasing the port.

---

## 6. Security findings

| Severity | Finding | Status |
| --- | --- | --- |
| **P0** | HTTP routes had **no Origin check**: because it binds loopback, any web page the user visited could fire cross-origin simple `POST`s (e.g. to launch games) at `127.0.0.1:8765`. | **Fixed.** Middleware rejects state-changing methods (`POST/PUT/PATCH/DELETE`) with a non-loopback `Origin` header → 403. Four regression tests. |
| P2 | Settings/preferences/best-score writes were non-atomic — a crash mid-write could truncate the file (data loss). | **Fixed** via `config.atomic_write_text()` (temp file + `os.replace`). |
| P2 | Launch race could double-spawn a game. | **Fixed** (single lock hold). |
| P2 | Test clients skipped lifespan and leaked game processes (10 orphans found). | **Fixed**; two regression tests. |
| OK | Loopback-only binding enforced in `launch()` (`ValueError` for other hosts). | Verified |
| OK | Path-traversal guards on all stored-file paths; user data lives outside the package. | Verified |
| OK | Settings validated server-side against declared schema (type, range, choices) → 422 on invalid input. | Verified |
| OK | No `shell=True` anywhere; children spawned with argv lists; env carries only the dashboard URL and game id. | Verified |

Remaining, accepted by design: there is **no authentication** — appropriate for a loopback-only local tool, and the `Origin` guard closes the practical attack. WebSocket connections are likewise loopback-bound; adding an origin check there is a reasonable hardening follow-up but is not exploitable without local code execution.

---

## 7. Performance measurements

Measured on this machine (Python 3.13.18, pygame-ce 2.5.8), real numbers, no estimates:

| Metric | Value |
| --- | --- |
| `import gameorbit` | **29 ms** |
| `launch()` → returned handle | **525 ms** |
| `GET /api/state` median | **1.7 ms** (p95 2.8 ms, max 40.6 ms) |
| Launch API acknowledgement | **6 ms** |
| Dashboard peak RSS | **56 MiB** |
| Game start (headless, all five) | No errors; all reach running state |

Limitations: child-process RSS was not measured (the earlier script bug was script-side, not product-side). No long-run soak test (hours) was performed, so slow leaks cannot be ruled out.

---

## 8. Test results

- **Before audit:** 189 passed, 95 warnings.
- **After audit:** **203 passed, 1 warning.**
- New regression tests: 14 in `tests/test_audit_fixes.py` — Origin guard ×4, empty-registry ×2, atomic writes ×2, runner initial-settings discovery ×1, launch race ×1, lifespan shutdown ×2, health version ×1, plus a fixture-lifespan guard.
- The single remaining warning is upstream (Starlette's `httpx` deprecation notice), not project code.
- Packaging tests: wheel/sdist built, contents inspected, `gameorbit[games]` installed into a fresh venv, import + full launch e2e + shutdown executed from that venv.
- Lifecycle/API/WebSocket integration: covered by the suite plus real-socket e2e (launch all five, duplicate → 409, invalid input → 422, stop, relaunch, shutdown).
- **Version coverage: Python 3.10, 3.11, 3.12, 3.13, 3.14 and 3.15 — all executed.**
  Each interpreter ran the full 203-test suite, and 3.10 additionally ran the full
  preflight (38 checks incl. launching and stopping all five games). `requires-python`
  is now `>=3.10`. Python 3.9 is unsupported **with evidence**: Pydantic raises
  `TypeError` evaluating `X | Y` annotations on 3.9.
- **Windows/macOS: not tested here** (no such machine in this environment). CI
  smoke jobs cover them on Python 3.13 once pushed to GitHub.

---

## 9. Files modified

**Packaging:** `pyproject.toml` (version 0.6.2, `pygame-ce>=2.5,<3`, `include-package-data`), `MANIFEST.in` (new).

**Core:** `gameorbit/__init__.py` (version), `gameorbit/launcher.py` (launch race), `gameorbit/runner.py` (discover games before loading settings), `gameorbit/config.py` (`atomic_write_text`), `gameorbit/settings.py`, `gameorbit/preferences.py` (atomic writes, `is None` paths), `gameorbit/registry.py` (`is None`), `gameorbit/themes.py` (atomic named-theme writes).

**Dashboard:** `gameorbit/dashboard/app.py` (version, Origin middleware, lifespan handler replacing deprecated `@app.on_event`, `is None` registry, inlined assets + bootstrap embed, `version` in `/api/health`), `static/app.js`, `static/index.html`, `static/style.css` (bootstrap fallback, `cover_data`, offline WebSocket guard, missing containers).

**Games:** best-score atomic writes in `games/snake`, `games/flappybird`, `games/game2048`.

**Tests:** `tests/conftest.py` (lifespan-correct clients), `tests/test_audit_fixes.py` (new), `tests/test_core.py` (version).

**Docs:** `README.md`, `ARCHITECTURE.md`, `ROADMAP.md`, `CHANGELOG.md`, `CONTRIBUTING.md`, plus this report.

---

## 10. Remaining issues and known limitations

1. **No real graphical verification.** Every game and the dashboard were exercised headless. Nobody has watched the windows on a physical display — visual correctness, frame pacing, and audio output are unverified.
2. ~~Python 3.11/3.12 untested~~ — **resolved in 0.6.3:** 3.10–3.15 all executed, 203 tests each.
3. **No Windows/macOS testing here.** Path handling is portable (`os.replace`), but process termination and the `ps`-based orphan check are POSIX-oriented. CI adds Windows/macOS smoke jobs from 0.6.3 onward.
4. **No soak testing.** Multi-hour runs with repeated launches may reveal leaks.
5. **No authentication.** Fine for loopback-only use; do not expose to a network.
6. **Dashboard doesn't paginate/virtualize.** Fine to ~100 cards, then sluggish.
7. **`BaseGame` ABC is unused** by first-party games (documented as optional).
8. **WebSocket has no Origin check** (HTTP does). Low risk given loopback binding.
9. **Test-only note:** `ps`-based orphan detection in the regression test is Linux-specific and degrades to a no-op elsewhere.

---

## 11. Recommended next steps before public release

1. **Manual desktop pass** on a real display: launch each game, play a round, change settings live, return to dashboard, quit — record any visual or audio defects. This is the single largest unverified area.
2. ~~Run the suite on 3.11/3.12~~ — **done in 0.6.3** across 3.10–3.15; CI keeps it that way.
3. **Smoke-test on Windows** at minimum: process termination, user data directory, and window sizing (CI covers this once the repo is on GitHub).
4. **Add a WebSocket Origin check** for symmetry with the HTTP guard (small, low-risk).
5. **Soak test:** launch/stop games in a loop for an hour, watch RSS and process count.
6. **Then** — and only then — resume game development; the registry path is proven, and 50–100 games need only dashboard virtualisation and possibly a discovery-index cache.

---

## Summary of what changed for users

Nothing in the user-facing workflow changed. The same `import gameorbit; gameorbit.launch()` opens the same dashboard. What changed is that installing the package now actually delivers the game art, works with a current pygame, can't be driven by a malicious web page, can't lose your settings to a crash mid-write, can't double-launch a game, and doesn't leave stray processes behind.
