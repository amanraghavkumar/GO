# GameOrbit Architecture

## Components

| Module | Responsibility |
|---|---|
| `gameorbit/__init__.py` | Public API: `launch()`, port allocation, loopback enforcement |
| `gameorbit/config.py` | User-data locations (`$GAMEORBIT_HOME` → XDG data dir) |
| `gameorbit/registry.py` | `GameDefinition` / `SettingDefinition` (Pydantic), `GameRegistry`, `@register_game` |
| `gameorbit/discovery.py` | Imports all `gameorbit.games` submodules + `gameorbit.games` entry points |
| `gameorbit/launcher.py` | Lifecycle manager: launch/stop/restart, duplicate detection, crash detection |
| `gameorbit/runner.py` | Child-process entry point (`python -m gameorbit.runner`) — imports the entrypoint, passes settings |
| `gameorbit/settings.py` | Per-game settings: validated against the game's schema, merged over defaults, JSON on disk |
| `gameorbit/preferences.py` | Favorites, recently played, active theme, browser-open flag |
| `gameorbit/themes.py` | Built-in themes as CSS custom properties |
| `gameorbit/dashboard/app.py` | FastAPI REST API + WebSocket hub + static-file serving |
| `gameorbit/dashboard/static/*` | Vanilla HTML/CSS/JS dashboard (no build step) |
| `gameorbit/games/base.py` | Optional `BaseGame` ABC for class-based games (interface only) |
| `gameorbit/games/snake/` | First game: `logic.py` (pure, pygame-free state machine), `game.py` (pygame-ce renderer), `themes.py` (palettes), `audio.py` (synthesised tones), `live.py` (settings poller), `__init__.py` (registration + 28-setting schema) |
| `gameorbit/games/tictactoe/` | Second game: `logic.py` (pure board/AI, alpha-beta minimax), `game.py` (pygame-ce renderer), `themes.py`, `audio.py`, `__init__.py` (registration + 18-setting schema) |
| `gameorbit/games/pong/` | Third game: `logic.py` (pure substepped physics + trajectory-prediction AI), `game.py` (pygame-ce renderer), `themes.py`, `audio.py`, `__init__.py` (registration + 27-setting schema) |
| `gameorbit/games/flappybird/` | Fourth game: `logic.py` (pure gravity/pipe physics with fairness bounds), `game.py` (pygame-ce renderer), `themes.py`, `audio.py`, `__init__.py` (registration + 23-setting schema) |
| `gameorbit/games/game2048/` | Fifth game: `logic.py` (pure slide/merge board logic, sizes 3–5, targets 512–4096, single-step undo), `game.py` (pygame-ce renderer with animation lock + swipe input), `themes.py`, `audio.py`, `__init__.py` (registration + 22-setting schema). Game id is `game_2048` (registry ids must start with a letter); the cover fallback resolves the package directory from the entrypoint module tail |

## Request / launch flow

```
Browser ──HTTP──▶ FastAPI ──▶ GameLauncher ──subprocess──▶ gameorbit.runner ──▶ game (pygame-ce)
        ◀──WS──── WebSocketHub ◀── launcher events (started/stopped/crashed)
```

The browser **never** talks to a game window. It talks to the API; the
API supervises real desktop processes. A crashed game kills only its
own process — the dashboard keeps running.

## Lifecycle guarantees

- **Duplicate prevention**: the launcher tracks one `Popen` per game id;
  a second launch raises `GameAlreadyRunningError` (HTTP 409).
- **Stop/restart**: terminate → wait → kill on timeout; restart stops
  first, then launches. `stop_all()` runs on server shutdown.
- **Crash detection**: a monitor thread waits on each process; a
  non-zero exit broadcasts `game_crashed` over WebSockets.
- **Settings delivery**: the runner re-reads the game's validated,
  merged settings from the data directory, so the game always gets a
  complete dict.

## Configuration model

A game declares settings in its `GameDefinition`. Types: `color`,
`choice`, `range`, `boolean`, `key`, `number`, `text`. The dashboard
generates the form from that schema — games that don't declare a
setting get no UI for it. Values are validated on write (unknown keys
→ 422, bad type/range/choice → 422) and re-validated on read, falling
back to defaults for stale/corrupt entries.

## Security

- Loopback-only binding, enforced in `launch()` (non-loopback hosts
  raise `ValueError`). WebSocket origins are checked against loopback.
- State-changing HTTP requests (`POST`/`PUT`/`PATCH`/`DELETE`) with a
  non-loopback `Origin` header are rejected with 403, so a web page
  open in the user's browser cannot launch/stop games or change
  settings via cross-origin "simple" requests. Requests without an
  `Origin` header (curl, tests) are unaffected.
- No `eval`/`exec`; entrypoints are imported by name only and must match
  `module:function`.
- Cover images are basenames served from the data dir; static files are
  resolved and confined to the `static/` directory.
- Port conflicts fall back to the next free port instead of failing.
- User data lives outside the package; settings writes are per-game
  JSON files under a validated path, written atomically (temp file +
  `os.replace`) so a crash mid-write cannot corrupt them.

## Live customization (all games)

The dashboard stays the source of truth. `launch()` passes the
dashboard URL to game processes via `GAMEORBIT_DASHBOARD_URL`; each
game's `LiveSettingsPoller` (shared implementation in
`gameorbit/games/snake/live.py`) polls
`GET /api/games/{id}/settings` (0.4 s) and applies changes by
payload-hash comparison, so stale or duplicate updates are ignored.
Colours, speed, difficulty, theme, audio, HUD and window size apply
immediately; board dimensions and starting length are structural and
apply on the next reset. Settings writes bump a per-game version
counter and broadcast `settings_updated` over WebSockets. Named themes
are JSON snapshots under `data_dir/themes/<game_id>/`.

## Scaling to 50–100 games

Registration is declarative and discovery is automatic, so the core
never changes per game. The registry, settings, and preferences are all
in-memory dicts + one small JSON file per game, which stays cheap at
hundreds of games. The dashboard paginates nothing yet (fine to ~100
cards); search/category filtering runs client-side over the already
loaded game list, so it stays instant at this scale.
