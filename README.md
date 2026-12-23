# GameOrbit

A local game-launching platform for Python games. It is **not** just a
folder of games — it is a dashboard + launcher: games are discovered,
registered as plugins, launched as supervised processes, and
configured from the browser, without writing extra code per game.

## The idea

```python
import gameorbit

gameorbit.launch()
```

That is all a user needs. `launch()` starts a local dashboard server,
opens the default browser, and shows a game-selection dashboard. Clicking
a card launches that game. Games run in their own desktop windows,
separate from the browser.

## Status: 0.6.2 — five games, audited for production use

The platform foundation plus five complete games — **Snake**,
**Tic Tac Toe**, **Pong**, **Flappy Bird**, and **2048** — each
playable, customizable live from the dashboard, with persistent
settings and saved themes. See [CHANGELOG.md](CHANGELOG.md) for the
full history and [AUDIT_REPORT.md](AUDIT_REPORT.md) for the production
readiness audit, measured performance, and known limitations.

## Install

```bash
pip install gameorbit          # dashboard + launcher
pip install "gameorbit[games]" # + pygame-ce (needed to play any game)
```

From a source checkout (development):

```bash
pip install -e ".[dev,games]"  # + pytest / httpx for tests
```

### Requirements

**Python 3.10 or newer.** Every supported version is tested in CI, not assumed:

| Version | 3.10 | 3.11 | 3.12 | 3.13 | 3.14 | 3.15 |
| --- | --- | --- | --- | --- | --- | --- |
| Tests | ✅ 203 | ✅ 203 | ✅ 203 | ✅ 203 | ✅ 203 | ✅ 203 |

- **Python 3.9 and older:** not supported. The code uses `X | Y` union
  annotations (3.10+) that Pydantic evaluates at runtime; on 3.9 this raises
  `TypeError` unless every annotation is rewritten to `Optional[...]`.
  Supporting an end-of-life interpreter is not worth that cost.
- **Linux:** tested (CI + local).
- **Windows / macOS:** CI smoke-tested on Python 3.13 only. Games need a
  desktop session (they open real windows).
- The `[games]` extra (pygame-ce) is needed to actually play; the dashboard
  alone installs without it.
- **Testing on exactly Python 3.10.0:** that patch release has a CPython
  dataclass bug (bpo-44649) that makes pytest 9.2.0 crash at startup. The `dev`
  extra pins `pytest<9.2` so the suite still runs; 3.10.1+ is unaffected.

## Run

```python
import gameorbit
gameorbit.launch()            # browser opens at http://127.0.0.1:8765/
```

Or: `python -m gameorbit` / `gameorbit`.

`launch()` always opens the **dashboard**, never a specific game.
Optional arguments (`host`, `port`, `open_browser`, `block`) exist for
embedding/testing; the default binds to `127.0.0.1` and picks the next
free port if 8765 is busy.

## Dashboard

![GameOrbit dashboard](docs/screenshot-home.png)

Animated, glassy, and fully themeable — the backdrop, card tilt, spotlight and
entrance animations are pure CSS/JS and switch themselves off for users with
`prefers-reduced-motion` set. Four built-in themes ship with it: Midnight,
Ember, Forest and Light.


- **Home** — featured game + all games
- **Explore Games** — search + category filters
- **My Games** — favorited + recently played
- **Recently Played** — play history (kept in preferences)
- **Favorites** — starred games
- **Settings** — theme picker, browser-open preference, and per-game
  settings generated from each game's declared schema

Clicking a game card (or its ▶ Play button) launches it; a running game
shows a Stop button and a live status pill, updated over WebSockets.
Settings are stored per game in `~/.local/share/gameorbit/settings/`
(override with `$GAMEORBIT_HOME`).

## Playing Snake

1. Run `gameorbit.launch()` and open the dashboard.
2. Click the **Snake** card (or ▶ Play). The game opens in its own window.
3. Move with **Arrow keys / WASD**, pause with **P** (or Esc), restart
   with **R**, quit with **Q** or the game-over screen's
   *Back to Dashboard* button.
4. Customise from the dashboard's **Settings** view (⚙️ on the card):
   colours, themes, speed, difficulty, board size, wall mode, audio,
   controls and display. Colours/speed/themes apply to a *running*
   game immediately; board size and starting length apply on restart.
5. **Save theme** snapshots the current settings as a named theme;
   load or delete them from the same panel.

## Playing Tic Tac Toe

1. Run `gameorbit.launch()` and open the dashboard.
2. Click the **Tic Tac Toe** card (or ▶ Play).
3. Play locally against a friend, or switch **Game mode** to
   `vs_ai` in Settings and pick your symbol and the AI difficulty
   (Easy = random, Medium = wins/blocks, Hard = optimal minimax).
   Click cells or use number keys 1–9. P pauses, R restarts,
   N starts a new round, Q quits.
4. Customize from Settings: X/O colours, board/grid colours,
   Light/Dark themes, player names, sound, and winning-line
   highlight style. Changes apply live while the game runs.

## Playing Pong

1. Run `gameorbit.launch()` and open the dashboard.
2. Click the **Pong** card (or ▶ Play).
3. Two-player: left paddle uses **W/S**, right paddle uses the
   **arrow keys**. Switch **Game mode** to `vs_ai` in Settings for a
   computer opponent (Easy / Medium / Hard). Space serves, P pauses,
   R restarts, Q quits. First to the winning score takes the match.
4. Customize from Settings: paddle/ball colours, Light/Dark themes,
   paddle and ball sizes, ball speed, winning score, sound, player
   names, and control layout. Changes apply live while the game runs.

## Playing Flappy Bird

1. Run `gameorbit.launch()` and open the dashboard.
2. Click the **Flappy Bird** card (or ▶ Play).
3. Flap with **Space / Up Arrow / mouse click** to stay airborne.
   P pauses, R restarts, Q quits. Your best score is saved and
   restored automatically.
4. Customize from Settings: bird colour/size/appearance, background
   theme, pipe style, gravity, flap strength, pipe speed/gap/spacing,
   difficulty (Easy / Medium / Hard), sound, and display options.
   Physics changes apply on restart; colours and themes apply live.

## Playing 2048

1. Run `gameorbit.launch()` and open the dashboard.
2. Click the **2048** card (or ▶ Play).
3. Slide tiles with the **arrow keys / WASD** or by **swiping** with
   the mouse or touch. U undoes the last move, R starts a new game,
   P pauses, Q quits. The toolbar buttons do the same. Reaching the
   target tile offers *Keep Playing* or *New Game*; your best score
   is saved and restored automatically.
4. Customize from Settings: board size (3×3 / 4×4 / 5×5), board and
   grid colours, theme, tile palette and shape, starting tile count
   and 4-tile probability, target tile (512–4096), undo availability,
   animation speed, sound, control scheme, and display options.
   Board/target changes start a fresh board; colours and themes apply
   live.

## Troubleshooting

- *Snake window doesn't open*: install pygame-ce — `pip install ".[games]"`.
- *Game starts but no sound*: sound is synthesised; check the
  Sound/volume settings. Headless test environments use dummy drivers.
- *Port already in use*: `launch()` picks the next free port automatically.

## How games are added (later prompts)

Each game is one module in `gameorbit/games/` that declares a
`GameDefinition` and registers it:

```python
from gameorbit.registry import GameDefinition, SettingDefinition, register_game

GAME = GameDefinition(
    id="snake", name="Snake", description="Classic snake.",
    category="Arcade", entrypoint="gameorbit.games.snake:run",
    settings=[SettingDefinition(key="speed", label="Speed", type="range",
                                default=10, minimum=1, maximum=30)],
)

@register_game(GAME)
def run(settings: dict) -> int:
    ...  # pygame-ce game loop using settings
    return 0
```

Discovery imports every submodule of `gameorbit/games/` on startup.
No core file changes are needed for a new game.

## Develop

```bash
pip install -e ".[dev]"
pytest -q
```

## Docs

- [ARCHITECTURE.md](ARCHITECTURE.md) — components, lifecycle, security
- [ROADMAP.md](ROADMAP.md) — planned prompts
- [CONTRIBUTING.md](CONTRIBUTING.md) — how to add a game / contribute

## License

MIT
