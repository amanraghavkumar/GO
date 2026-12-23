# GameOrbit Roadmap

## Prompt 001 — Foundation ✅

- Package skeleton, `gameorbit.launch()` dashboard, FastAPI backend
- Registry, discovery, launcher (subprocess lifecycle), settings,
  preferences, themes
- Dashboard: Home / Explore / My Games / Recently Played / Favorites /
  Settings, search, category filters, WebSockets, empty state
- Tests for all of the above. **No games.**

## Prompt 002 — Snake ✅

- Complete pygame-ce Snake (logic/rendering split, headless-testable)
- 28-setting customization: appearance, gameplay, 7 themes + custom,
  audio, controls, display; live polling from the running game
- Saved themes, high score, pause/restart/game-over screens

## Prompt 003 — Identity correction ✅

- Renamed PyGameBox → GameOrbit throughout (package, metadata,
  branding, docs, env vars). No behaviour changes.

## Prompt 004 — Tic Tac Toe ✅

- Two-player local mode and single-player AI (easy/medium/hard minimax)
- 18-setting customization with live updates, persistent settings
- Win highlighting, score tracking, pause/restart/game-over screens

## Prompt 005 — Pong ✅

- Two-player and AI (easy/medium/hard) modes, substepped physics,
  speed progression, configurable winning score, live customization

## Prompt 006 — Flappy Bird ✅

- Gravity/flap physics, fairness-bounded pipe generation, three
  difficulties, persistent best score, live customization

## Prompt 007 — 2048 ✅

- Fifth game via the plugin architecture only: pure slide/merge
  logic (3×3/4×4/5×5, targets 512–4096, single-step undo, no tile
  spawned on invalid moves), keyboard + swipe input, sliding/merge
  animations with an input lock, win/game-over overlays, 22 live
  settings, persistent best score. All previous games unchanged.

## Prompt 008 — Production readiness audit ✅

- Full repository audit (architecture, packaging, games, dashboard UX,
  security, performance, tests, docs) with findings classified P0–P3.
- Fixes: game covers now ship in wheel/sdist (`MANIFEST.in`); runner
  discovers games so children receive saved settings; HTTP Origin guard
  against cross-origin mutations; launcher launch race closed; atomic
  settings/preferences/best-score writes; empty-registry `or`-fallback
  bugs fixed; deprecated FastAPI shutdown hook migrated to lifespan.
- 199 tests passing (10 new regression tests). No new games.

## Next

- **Packaging**: PyPI release, CI, typed build.
- **More games** (one per prompt, via plugins only).

## Explicitly not planned yet

- Remote/cloud hosting, accounts, leaderboards, game recording.
- A JS game runtime — games stay native pygame-ce processes.
