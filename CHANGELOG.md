## 0.7.0 — Dashboard redesign (animated, glass, "premium" feel)

Purely front-end. No API, packaging or game-logic changes; the same five games
and the same `import gameorbit; gameorbit.launch()` entry point.

The dashboard was functional but flat, which is how it was reported: boring to
look at, nothing that makes you want to open it. It is now a designed product:

- **Animated backdrop:** slow-drifting colour orbs plus a masked grid, drawn
  with CSS only (compositor-friendly `transform` animation, no JS loop).
- **Glass surfaces:** sidebar, cards, panels, search and dialogs use
  backdrop blur with derived borders, so every theme (midnight, ember, forest,
  light) still controls the palette — nothing is hard-coded past the seven
  theme variables.
- **Cards:** staggered entrance, 3D pointer tilt, a spotlight that follows the
  cursor, cover art that zooms on hover, pulsing "Running" pill, ripple on
  button press, and a shine sweep across primary buttons.
- **Featured game:** the game's own cover art now bleeds into the hero panel
  instead of a flat gradient block.
- **Typography and rhythm:** tighter heading scale, sticky blurred topbar,
  uppercase section labels, custom scrollbar and selection colours.
- **Correct cover aspect ratio:** covers are 16:9 (they always were) and were
  being cropped by a fixed 152px height; the card now reserves the real ratio
  so all five covers show their full art. Cards also fit four per row at
  1440px.
- **Fixed:** the "Light" theme swatch had invisible text (it painted its own
  background but inherited the current theme's text colour).
- **Fixed:** offline/preview mode logged an unhandled rejection from the theme
  fetch; it now degrades quietly with a hint instead of console noise.
- **Accessibility:** every animation is disabled under
  `prefers-reduced-motion: reduce`, focus rings are kept on all controls, and a
  `@supports` fallback drops the glass effects where `color-mix()` is missing.
- **Added:** `docs/screenshot-*.png` and a README preview.

Test suite: **209 passed** (unchanged — this release is CSS/JS polish).

## 0.6.7 — Snake speed ramp (eats food → gets faster) + speed HUD

Reported from real play on Windows: "speed is very fast from the start; it
should start slow and build up as the level goes higher". Confirmed in the
code — the board ran at a constant speed for the whole match.

- **Fixed (P2, gameplay): Snake had no speed ramp.** `effective_speed` was
  constant, so a match opened and ended at the same 8 cells/sec. It now opens
  at 55% of the configured speed and gains 3% per food eaten, reaching the
  configured speed after ~15 foods and capping at 1.6x (12.8 cells/sec on
  defaults). Restart, difficulty multiplier, pause and the live speed setting
  all still behave as before; the ramp resets with the match.
- **Changed:** the setting is now labelled **"Top speed (cells/sec)"** with a
  description explaining the 55% start and the 1.6x cap, so the number in the
  dashboard matches what players actually experience at the end of a run.
- **Added:** a live speed read-out in the HUD (`Speed 0.55x` plus a small bar),
  so the ramp is visible while playing instead of something you have to infer.
  It turns from blue to amber once you pass the configured top speed.
- Added three regression tests: start speed is below top speed and ramps
  monotonically, the cap holds, and the ramp resets on restart while still
  honouring the difficulty multiplier.

Test suite: **209 passed** (was 206).

## 0.6.5 — Windows restart race + portable process check

Found on real Windows 10 / Python 3.10.0 hardware (`2 failed, 203 passed`).

- **Fixed (P2): restart could unregister the healthy replacement child.** After
  `restart()`, the *previous* child's monitor thread wakes up, sees its process
  dead, and removed the entry for that game id — by then the new child was
  already registered, so it was erased. `is_running()` then reported `False`
  for a running game and the dashboard showed it as stopped. The monitor now
  only unregisters when the registry still points at its own process object,
  and shutdown flags are tracked by PID instead of game id. A deterministic
  regression test reproduces the old behaviour exactly (fails without the fix,
  passes with it).
- **Fixed (P2, Windows): a deliberate stop was reported as a crash.** `terminate()`
  returns exit code 1 on Windows and `-SIGTERM` on POSIX; both were treated as
  a crash, so stopping a game logged a warning and emitted `game_crashed`.
  Requested shutdowns now emit `game_exited`; genuine crashes still emit
  `game_crashed`. Two regression tests.
- **Fixed (P3, test-only): the orphan check used `ps`, which does not exist on
  Windows.** The lifespan regression test silently saw "no processes" and failed
  on Windows. It is now cross-platform (PowerShell + name filter on Windows) and
  skips cleanly where process listing is unavailable.
- **Fixed (P1 for Python 3.10.0): `pytest` 9.2.0 crashes before collection.**
  CPython 3.10.0 never initialises slotted `init=False` dataclass fields
  (bpo-44649, fixed in 3.10.1), which pytest 9.2.0's new `NodeId` relies on.
  The `dev` extra pins `pytest>=8.0,<9.2`.

Test suite: **206 passed** (was 203).

## 0.6.4 — Windows/3.10.0 testing fixes

Found while running the suite on a real Windows 10 machine with Python 3.10.0.
No new games, no API changes.

- **Fixed (P2): a deliberate stop was reported as a crash.** `terminate()`
  returns exit code 1 on Windows and `-SIGTERM` on POSIX — both non-zero — so
  the monitor thread logged a warning and emitted `game_crashed` every time the
  user clicked Stop. The launcher now tracks requested shutdowns: those emit
  `game_exited`, a genuine crash still emits `game_crashed`. Two regression
  tests added (one for each path).
- **Fixed (P1 for 3.10.0 users): `pytest` 9.2.0 crashes at session start on
  Python 3.10.0 exactly.** pytest 9.2.0 moved to a structured `NodeId`
  dataclass with a slotted `init=False` field; CPython 3.10.0 never initialises
  such fields (bpo-44649, fixed in 3.10.1), so `pytest -q` died with
  `INTERNALERROR ... AttributeError: 'NodeId' object has no attribute
  '_str_cache'` before collecting a single test. Not our bug, but it blocked
  anyone testing on 3.10.0. The `dev` extra is now pinned to
  `pytest>=8.0,<9.2`. The runtime package is unaffected, and 3.10.1+ users can
  use any pytest version.
- **Fixed (P3): preflight counted itself as a leftover game process on
  Windows.** The PowerShell process running the query had `gameorbit.runner` in
  its own command line, so the orphan check always reported "1 before, 1 after"
  and could never detect a real leak. Now filtered to `python*` processes, and
  the POSIX branch excludes the checker's own PID.

Test suite: **205 passed** (was 203; +2 for the crash/stop fix), verified on
pytest 9.0.3 and 9.1.1.

## 0.6.3 — Python 3.10+ support, verified across six interpreters

No new games. Compatibility work so the library installs and runs on every
currently relevant Python version.

- **Changed (P1 for reach): `requires-python` lowered from `>=3.11` to `>=3.10`.**
  Nothing in the codebase used 3.11-only features, so the 3.11 floor was
  costing users on 3.10 (still extremely common on Windows) for no benefit.
- **Verified, not assumed:** the full suite (203 tests) plus a real
  launch-and-play preflight (38 checks, all five games) pass on
  **3.10, 3.11, 3.12, 3.13, 3.14 and 3.15**.
- **Python 3.9 stays unsupported, with evidence:** Pydantic evaluates
  `float | None` style annotations at runtime, which raises `TypeError` on
  3.9. Supporting an EOL interpreter would require rewriting every model
  annotation or adding `eval_type_backport` — not worth it.
- **Added:** GitHub Actions CI matrix (`.github/workflows/ci.yml`) covering
  3.10–3.14 on Linux plus Windows/macOS smoke jobs on 3.13, a packaging job
  that fails the build if game cover art is missing from the wheel or sdist,
  and a clean-venv wheel install check.
- **Added:** classifiers for 3.10–3.15 and Linux/macOS/Windows.
- `preflight.py` now reads the minimum Python version from the installed
  package metadata instead of hardcoding it.

## 0.6.2 — test-harness process leak fix

No new games, no product behaviour changes. One reliability fix found while
cleaning up the audit.

- **Fixed (P2): test clients leaked game processes.** The shared `client` and
  `snake_client` fixtures returned a bare `TestClient(app)`, which never
  enters the app lifespan — and the lifespan handler is what calls
  `launcher.stop_all()` on shutdown. Games launched by tests therefore
  survived the pytest run as orphaned `python -m gameorbit.runner` processes
  (10 such processes had accumulated across earlier sessions). Fixtures now
  `yield` from a `with TestClient(app)` block so shutdown always runs.
  Production was never affected: `gameorbit.launch()` runs uvicorn, which
  fires the lifespan normally.
- **Added:** two regression tests asserting that no `gameorbit.runner` child
  survives the app lifespan.

Test suite: **202 passed** (was 199).

## 0.6.1 — Prompt 008: production readiness audit

No new games. Fixes from the full-repository audit:

- **Packaging (P1)**: game cover SVGs were missing from the wheel and
  sdist (only dashboard static files were declared as package data).
  Added `MANIFEST.in` with a glob so every game's `assets/` ships in
  both distributions; verified with a clean-venv install.
- **Runner (P1)**: child game processes never called
  `discover_games()`, so they started with an empty registry and
  received default settings instead of the user's saved ones. The
  runner now discovers games before loading settings.
- **Security (P0-class)**: state-changing HTTP requests with a
  non-loopback `Origin` header are now rejected (403), closing a
  cross-origin request-forgery path against the localhost API.
- **Launcher**: the duplicate-launch check and process spawn now run
  under one lock hold, so concurrent launches cannot leak a child.
- **Reliability**: settings, preferences, named themes, and best
  scores are written atomically (temp file + `os.replace`); empty
  registries are no longer discarded by falsy `or`-fallbacks;
  deprecated FastAPI `@app.on_event("shutdown")` migrated to a
  lifespan handler.
- 199 tests passing, including 10 new regression tests for the above.

## 0.6.0 — Prompt 007: 2048

Fifth game: standard slide-and-merge gameplay on 3×3, 4×4, or 5×5
boards with configurable target tiles (512–4096), single-step undo,
arrow/WASD and mouse/touch swipe input, sliding and merge animations
that block extra moves, win and game-over overlays, and 22 validated,
persisted, live-updating settings. Best score is stored per game
(`game_2048`) and restored on launch. All previous games unchanged.

## 0.5.0 — Prompt 006: Flappy Bird

Fourth game: gravity/flap physics, fairness-bounded pipe generation,
three difficulties, persistent best score, and 23 settings with
live colour/theme updates. Existing games unchanged.

## 0.4.0 — Prompt 005: Pong

Third game: two-player and AI (easy/medium/hard) modes, substepped
physics, speed progression, configurable winning score, and 27
persistent, live-updating settings. Snake and Tic Tac Toe unchanged.

## 0.3.0 — Prompt 004: Tic Tac Toe

Second game: two-player and AI modes (easy/medium/hard minimax),
winning-line highlighting, score tracking, and 18 persistent,
live-updating settings. Snake and the dashboard are unchanged.

# Changelog

## 0.2.0 — Prompt 003: identity correction

The project was renamed from **PyGameBox** (`pygamebox`) to **GameOrbit**
(`gameorbit`) throughout: package directory, imports, distribution
metadata, dashboard branding, documentation, tests, and internal
references (`GAMEORBIT_HOME`, `GAMEORBIT_DASHBOARD_URL`). This was a
pure migration — the Prompt 001 dashboard/registry/launcher and the
Prompt 002 Snake game are unchanged in behaviour. The old name is
retained only in this historical note.

## 0.1.0 — Prompt 002: Snake

First complete playable game: Snake with live dashboard customization,
7 themes, persistent per-game settings, and saved themes.

## 0.1.0 — Prompt 001: foundation

Dashboard, game registry, discovery, lifecycle launcher, settings,
preferences, and themes. No games yet (empty-library state).
