# Contributing to GameOrbit

## Development setup

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev,games]"
pytest -q
```

## Adding a game

1. Create a package `gameorbit/games/<name>/` (see `gameorbit/games/snake/`
   for the layout: `logic.py` for pure game state, `game.py` for the
   pygame-ce renderer, `themes.py`, `audio.py`, `__init__.py` for
   registration, and an `assets/` folder for the cover SVG — covers are
   shipped in the wheel/sdist automatically via `MANIFEST.in`).
2. Declare a `GameDefinition` (unique `id`, `entrypoint="gameorbit.games.<name>:run"`).
3. Decorate your `run(settings)` function with `@register_game(GAME)`.
4. Keep all game state inside the function/class — the dashboard owns
   settings, favorites, and lifecycle. `run` returns an exit code.
5. Add tests that register a definition in a `GameRegistry` fixture
   (see `tests/conftest.py`) rather than shipping test-only games.

Never add fake games or non-functional dashboard buttons. If the
dashboard can't do it yet, say so in the PR.

## Rules

- Type hints on public functions; docstrings on public modules.
- No `eval`/`exec`; no network calls from game processes except via
  the dashboard API.
- Run `pytest -q` before pushing; the suite must stay green.
- Keep core changes minimal — new games must not require core edits.
