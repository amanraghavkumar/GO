"""Snake rendering loop (pygame-ce). Logic lives in ``logic.py``.

States: ready -> playing <-> paused -> game_over. Buttons (Play Again,
Back to Dashboard) are real pygame.Rect hit tests; Back exits the
process cleanly, leaving the dashboard running.
"""

from __future__ import annotations

import logging
import time
from typing import Any

from gameorbit.games.snake.audio import SoundManager
from gameorbit.games.snake.live import LiveSettingsPoller
from gameorbit.games.snake.logic import (
    DOWN, LEFT, RIGHT, UP, SnakeConfig, SnakeGame, State, config_from_settings,
)
from gameorbit.games.snake.themes import hex_to_rgb, resolve_colors

logger = logging.getLogger("gameorbit.games.snake")

WINDOW_SIZES = {"small": (480, 480), "medium": (640, 640), "large": (800, 800), "xlarge": (960, 960)}
_LIVE_KEYS = {
    "bg_color", "snake_body_color", "snake_head_color", "food_color",
    "grid_color", "border_color", "show_grid", "speed", "difficulty",
    "sound_enabled", "music_enabled", "food_sound", "gameover_sound",
    "volume", "control_scheme", "pause_key", "restart_key",
    "show_score", "show_high_score", "show_ui", "window_size", "fullscreen",
    "theme", "wall_mode", "food_mode",
}
_STRUCTURAL_KEYS = {"board_width", "board_height", "starting_length"}


def load_high_score(paths) -> int:
    try:
        return max(0, int(paths.game_data_file("snake", "highscore.json").read_text(encoding="utf-8")))
    except (OSError, ValueError):
        return 0


def save_high_score(paths, score: int) -> None:
    try:
        from gameorbit.config import atomic_write_text
        atomic_write_text(paths.game_data_file("snake", "highscore.json"), str(score))
    except OSError:
        logger.exception("Could not save Snake high score")


def _key_bindings(settings: dict) -> dict[int, tuple[int, int]]:
    """pygame key constant -> direction, honouring control_scheme."""
    import pygame
    mapping: dict[int, tuple[int, int]] = {}
    scheme = str(settings.get("control_scheme", "both"))
    if scheme in {"arrows", "both"}:
        mapping.update({pygame.K_UP: UP, pygame.K_DOWN: DOWN, pygame.K_LEFT: LEFT, pygame.K_RIGHT: RIGHT})
    if scheme in {"wasd", "both"}:
        mapping.update({pygame.K_w: UP, pygame.K_s: DOWN, pygame.K_a: LEFT, pygame.K_d: RIGHT})
    return mapping


def _pause_key(settings: dict) -> int:
    import pygame
    return pygame.K_ESCAPE if str(settings.get("pause_key", "P")) == "Escape" else pygame.K_p


def _restart_key(settings: dict) -> int:
    import pygame
    return pygame.K_RETURN if str(settings.get("restart_key", "R")) == "Enter" else pygame.K_r


def _draw_button(screen, rect, label: str, accent: tuple[int, int, int], *, font) -> None:
    import pygame
    pygame.draw.rect(screen, accent, rect, border_radius=10)
    text = font.render(label, True, (255, 255, 255))
    screen.blit(text, text.get_rect(center=rect.center))


def run_game(settings: dict, *, paths=None) -> int:
    """Full Snake application. Returns a process exit code (0 = clean)."""
    import pygame

    from gameorbit.config import get_paths
    paths = paths or get_paths()
    paths.ensure_dirs()
    pygame.init()
    pygame.display.set_caption("Snake — GameOrbit")

    current: dict[str, Any] = dict(settings)
    game = SnakeGame(config_from_settings(current))
    sounds = SoundManager(current)
    poller = LiveSettingsPoller()
    high_score = load_high_score(paths)
    display_cfg = (current.get("window_size", "medium"), bool(current.get("fullscreen", False)))
    screen = pygame.display.set_mode(WINDOW_SIZES.get(str(current.get("window_size", "medium")), (640, 640)),
                                     pygame.FULLSCREEN if display_cfg[1] else 0)
    font = pygame.font.SysFont("Segoe UI, Arial", 28)
    small = pygame.font.SysFont("Segoe UI, Arial", 18)
    clock = pygame.time.Clock()
    accumulator = 0.0
    running = True

    def apply_live(new_values: dict) -> None:
        nonlocal game, screen, display_cfg
        changed = {k for k, v in new_values.items() if current.get(k) != v}
        if not changed:
            return
        structural = changed & _STRUCTURAL_KEYS
        current.update(new_values)
        sounds.configure(current)
        if changed & {"speed", "difficulty", "wall_mode", "food_mode"}:
            game.config = config_from_settings(current)  # live: no restart needed
        new_display = (current.get("window_size", "medium"), bool(current.get("fullscreen", False)))
        if new_display != display_cfg:
            display_cfg = new_display
            screen = pygame.display.set_mode(WINDOW_SIZES.get(str(new_display[0]), (640, 640)),
                                             pygame.FULLSCREEN if new_display[1] else 0)
        if structural and game.state == State.GAME_OVER:
            game.reset(config_from_settings(current))

    try:
        while running:
            now = time.monotonic()
            if poller.enabled:
                incoming = poller.poll(now)
                if incoming:
                    apply_live(incoming)
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    running = False
                elif event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_q:
                        running = False
                    elif event.key in _key_bindings(current):
                        game.set_direction(_key_bindings(current)[event.key])
                        if game.state == State.READY:
                            game.start()
                    elif event.key == _pause_key(current) and game.state in {State.PLAYING, State.PAUSED}:
                        game.toggle_pause()
                    elif event.key == _restart_key(current) and game.state in {State.PLAYING, State.PAUSED, State.GAME_OVER}:
                        game.reset(config_from_settings(current))
                        game.start()
                    elif event.key in {pygame.K_SPACE, pygame.K_RETURN} and game.state == State.READY:
                        game.start()
                elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    if game.state == State.READY:
                        game.start()
                    elif game.state == State.GAME_OVER:
                        w, h = screen.get_size()
                        again = pygame.Rect(w // 2 - 110, h // 2 + 40, 220, 48)
                        back = pygame.Rect(w // 2 - 110, h // 2 + 100, 220, 48)
                        if again.collidepoint(event.pos):
                            game.reset(config_from_settings(current))
                            game.start()
                        elif back.collidepoint(event.pos):
                            running = False

            if game.state == State.PLAYING:
                accumulator += clock.tick(60) / 1000.0
                # Live speed: gentle at the start, faster as food is eaten.
                interval = 1.0 / max(1.0, game.current_speed)
                while accumulator >= interval:
                    accumulator -= interval
                    foods_before = game.foods_eaten
                    alive = game.step()
                    if not alive:
                        sounds.play("gameover")
                        sounds.stop_music()
                        if game.score > high_score:
                            high_score = game.score
                            save_high_score(paths, high_score)
                        break
                    if game.foods_eaten > foods_before:
                        sounds.play("food")
                if game.state == State.PLAYING and current.get("music_enabled"):
                    sounds.start_music()
            else:
                clock.tick(60)

            _render(screen, game, current, font, small, high_score)
            pygame.display.flip()
    finally:
        sounds.stop_music()
        pygame.quit()
    return 0


def _render(screen, game: SnakeGame, settings: dict, font, small, high_score: int) -> None:
    import pygame
    colors = resolve_colors(settings)
    w, h = screen.get_size()
    cell = min(w, h) // max(game.config.cols, game.config.rows)
    board_w, board_h = cell * game.config.cols, cell * game.config.rows
    offset_x, offset_y = (w - board_w) // 2, (h - board_h) // 2

    screen.fill(hex_to_rgb(colors["bg_color"]))
    if settings.get("show_grid", True):
        for x in range(game.config.cols + 1):
            pygame.draw.line(screen, hex_to_rgb(colors["grid_color"]),
                             (offset_x + x * cell, offset_y), (offset_x + x * cell, offset_y + board_h))
        for y in range(game.config.rows + 1):
            pygame.draw.line(screen, hex_to_rgb(colors["grid_color"]),
                             (offset_x, offset_y + y * cell), (offset_x + board_w, offset_y + y * cell))
    pygame.draw.rect(screen, hex_to_rgb(colors["border_color"]),
                     (offset_x, offset_y, board_w, board_h), width=3)

    if game.food:
        fx, fy = game.food
        pygame.draw.circle(screen, hex_to_rgb(colors["food_color"]),
                           (offset_x + fx * cell + cell // 2, offset_y + fy * cell + cell // 2), max(4, cell // 3))
    if game.bonus_food:
        bx, by = game.bonus_food
        pygame.draw.circle(screen, (255, 215, 0),
                           (offset_x + bx * cell + cell // 2, offset_y + by * cell + cell // 2), max(4, cell // 3))
    for i, (sx, sy) in enumerate(game.snake):
        rect = pygame.Rect(offset_x + sx * cell + 1, offset_y + sy * cell + 1, cell - 2, cell - 2)
        pygame.draw.rect(screen, hex_to_rgb(colors["snake_head_color"] if i == 0 else colors["snake_body_color"]),
                         rect, border_radius=max(2, cell // 4))

    if settings.get("show_ui", True):
        if settings.get("show_score", True):
            screen.blit(font.render(f"Score: {game.score}", True, (240, 240, 240)), (12, 10))
        if settings.get("show_high_score", True):
            screen.blit(small.render(f"High score: {max(high_score, game.score)}", True, (200, 200, 200)), (12, 42))
        # Show the ramp so the player can see the snake speeding up as it grows:
        # 1.00x = configured top speed, 0.55x = how the match starts.
        factor = game.speed_factor
        bar_colour = (109, 141, 255) if factor < 1.0 else (255, 196, 92)
        screen.blit(small.render(f"Speed {factor:.2f}x", True, bar_colour), (12, 74))
        pygame.draw.rect(screen, (70, 74, 94), pygame.Rect(12, 96, 90, 4), border_radius=2)
        filled = int(90 * min(1.0, factor / 1.6))
        if filled:
            pygame.draw.rect(screen, bar_colour, pygame.Rect(12, 96, filled, 4), border_radius=2)

    if game.state == State.READY:
        _overlay(screen, "Ready to play?", "Press an arrow / WASD key or click to start", font, small)
    elif game.state == State.PAUSED:
        _overlay(screen, "Paused", "Press P or Esc to resume", font, small)
    elif game.state == State.GAME_OVER:
        ww, hh = screen.get_size()
        title = font.render("Game Over", True, (255, 92, 122))
        screen.blit(title, title.get_rect(center=(ww // 2, hh // 2 - 50)))
        sub = small.render(f"Score: {game.score}   High score: {max(high_score, game.score)}", True, (240, 240, 240))
        screen.blit(sub, sub.get_rect(center=(ww // 2, hh // 2)))
        _draw_button(screen, pygame.Rect(ww // 2 - 110, hh // 2 + 40, 220, 48), "▶ Play Again", (109, 141, 255), font=small)
        _draw_button(screen, pygame.Rect(ww // 2 - 110, hh // 2 + 100, 220, 48), "← Back to Dashboard", (51, 53, 71), font=small)


def _overlay(screen, title: str, hint: str, font, small) -> None:
    w, h = screen.get_size()
    t = font.render(title, True, (255, 255, 255))
    screen.blit(t, t.get_rect(center=(w // 2, h // 2 - 24)))
    s = small.render(hint, True, (210, 210, 210))
    screen.blit(s, s.get_rect(center=(w // 2, h // 2 + 14)))
