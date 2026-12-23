"""Pong rendering loop (pygame-ce). Logic lives in ``logic.py``.

Player 1 (left) uses W/S, Player 2 (right) uses the arrow keys — or
swapped via the control_scheme setting. Space/click serves, P/Esc
pauses, R restarts, Q quits. Game-over overlay offers Play Again and
Back to Dashboard.
"""

from __future__ import annotations

import logging
import time
from typing import Any

from gameorbit.games.pong.audio import SoundManager
from gameorbit.games.pong.logic import AiController, PongConfig, PongGame
from gameorbit.games.pong.themes import hex_to_rgb, resolve_colors

logger = logging.getLogger("gameorbit.games.pong")

# (court_width, court_height) per window size — logic and display share it.
WINDOW_SIZES = {
    "small": (720, 480), "medium": (960, 540),
    "large": (1280, 720), "xlarge": (1600, 900),
}
_STRUCTURAL_KEYS = {"paddle_width", "paddle_height", "ball_radius", "ball_speed",
                    "win_score", "game_mode", "ai_side"}  # re-create match when changed


def config_from_settings(settings: dict, size: str) -> PongConfig:
    width, height = WINDOW_SIZES.get(str(size), (960, 540))
    return PongConfig(
        court_width=width, court_height=height,
        paddle_width=int(settings.get("paddle_width", 12)),
        paddle_height=int(settings.get("paddle_height", 100)),
        paddle_speed=520.0,
        ball_radius=int(settings.get("ball_radius", 10)),
        base_speed=float(settings.get("ball_speed", 320)),
        win_score=int(settings.get("win_score", 5)),
        mode=str(settings.get("game_mode", "2player")),
        ai_difficulty=str(settings.get("ai_difficulty", "medium")),
        ai_side="left" if str(settings.get("ai_side", "right")) == "left" else "right",
    )


def _key_inputs(settings: dict, keys) -> tuple[int, int]:
    """(left_input, right_input) from held keys, honouring control_scheme."""
    import pygame
    if str(settings.get("control_scheme", "default")) == "alternate":
        left = -1 if pygame.K_UP in keys else 1 if pygame.K_DOWN in keys else 0
        right = -1 if pygame.K_w in keys else 1 if pygame.K_s in keys else 0
    else:
        left = -1 if pygame.K_w in keys else 1 if pygame.K_s in keys else 0
        right = -1 if pygame.K_UP in keys else 1 if pygame.K_DOWN in keys else 0
    return left, right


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


def _apply_live(game: PongGame, current: dict, new_values: dict) -> PongGame:
    changed = {k for k, v in new_values.items() if current.get(k) != v}
    current.update(new_values)
    if changed & _STRUCTURAL_KEYS:
        new_game = PongGame(config_from_settings(current, str(current.get("window_size", "medium"))))
        new_game.scores = dict(game.scores)  # keep score while re-creating
        return new_game
    game.config.ai_difficulty = str(current.get("ai_difficulty", "medium"))
    return game


def run_game(settings: dict, *, paths=None) -> int:
    """Full Pong application. Returns a process exit code (0 = clean)."""
    import pygame

    from gameorbit.config import get_paths
    from gameorbit.games.snake.live import LiveSettingsPoller

    paths = paths or get_paths()
    paths.ensure_dirs()
    pygame.init()
    pygame.display.set_caption("Pong — GameOrbit")

    current: dict[str, Any] = dict(settings)
    game = PongGame(config_from_settings(current, str(current.get("window_size", "medium"))))
    sounds = SoundManager(current)
    poller = LiveSettingsPoller("pong")
    ai = AiController(str(current.get("ai_difficulty", "medium")))
    display_cfg = (current.get("window_size", "medium"), bool(current.get("fullscreen", False)))
    screen = pygame.display.set_mode(WINDOW_SIZES.get(str(current.get("window_size", "medium")), (960, 540)),
                                     pygame.FULLSCREEN if display_cfg[1] else 0)
    font = pygame.font.SysFont("Segoe UI, Arial", 32)
    small = pygame.font.SysFont("Segoe UI, Arial", 18)
    clock = pygame.time.Clock()
    running = True
    last_time = time.monotonic()

    def serve() -> None:
        if game.state in {"serving", "game_over"}:
            direction = 1 if game.winner != "right" else -1
            game.serve(direction)

    try:
        while running:
            now = time.monotonic()
            dt = min(now - last_time, 0.05)
            last_time = now
            if poller.enabled:
                incoming = poller.poll(now)
                if incoming:
                    game = _apply_live(game, current, incoming)
                    sounds.configure(current)
                    ai.difficulty = str(current.get("ai_difficulty", "medium"))
                    new_display = (current.get("window_size", "medium"), bool(current.get("fullscreen", False)))
                    if new_display != display_cfg:
                        display_cfg = new_display
                        game = PongGame(config_from_settings(current, str(new_display[0])))
                        game.scores = dict(game.scores)
                        screen = pygame.display.set_mode(WINDOW_SIZES.get(str(new_display[0]), (960, 540)),
                                                         pygame.FULLSCREEN if new_display[1] else 0)

            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    running = False
                elif event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_q:
                        running = False
                    elif event.key == _pause_key(current):
                        game.toggle_pause()
                    elif event.key == _restart_key(current):
                        game.restart()
                    elif event.key == pygame.K_SPACE:
                        serve()
                elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    w, h = screen.get_size()
                    if game.state == "game_over":
                        again = pygame.Rect(w // 2 - 110, h // 2 + 40, 220, 48)
                        back = pygame.Rect(w // 2 - 110, h // 2 + 100, 220, 48)
                        if again.collidepoint(event.pos):
                            game.restart(); serve()
                        elif back.collidepoint(event.pos):
                            running = False
                    elif game.state == "serving":
                        serve()

            keys = pygame.key.get_pressed()
            left_input, right_input = _key_inputs(current, keys)
            if game.config.mode == "vs_ai":
                if game.config.ai_side == "right":
                    right_input = ai.input(game, game.right, now)
                else:
                    left_input = ai.input(game, game.left, now)
            for event_name in game.update(dt, left_input, right_input):
                if event_name == "paddle":
                    sounds.play("hit")
                elif event_name == "wall":
                    sounds.play("wall")
            if game.state == "game_over":
                sounds.play("win")
            elif game.state == "serving" and (game.scores["left"] or game.scores["right"]):
                sounds.play("score")
            clock.tick(60)
            _render(screen, game, current, font, small)
            pygame.display.flip()
    finally:
        pygame.quit()
    return 0


def _render(screen, game: PongGame, settings: dict, font, small) -> None:
    import pygame
    colors = resolve_colors(settings)
    w, h = screen.get_size()
    screen.fill(hex_to_rgb(colors["bg_color"]))
    if settings.get("show_border", True):
        pygame.draw.rect(screen, hex_to_rgb(colors["court_color"]), (4, 4, w - 8, h - 8), 2)
    if settings.get("show_center_line", True):
        for y in range(12, h - 12, 28):
            pygame.draw.rect(screen, hex_to_rgb(colors["court_color"]), (w // 2 - 2, y, 4, 16))
    pygame.draw.rect(screen, hex_to_rgb(colors["left_paddle_color"]),
                     (game.left.x, game.left.y, game.left.width, game.left.height), border_radius=4)
    pygame.draw.rect(screen, hex_to_rgb(colors["right_paddle_color"]),
                     (game.right.x, game.right.y, game.right.width, game.right.height), border_radius=4)
    pygame.draw.circle(screen, hex_to_rgb(colors["ball_color"]),
                       (int(game.ball.x), int(game.ball.y)), game.ball.radius)

    if settings.get("show_ui", True):
        left_name = str(settings.get("player_left_name", "Player 1"))
        right_name = str(settings.get("player_right_name", "Player 2"))
        if settings.get("show_scores", True):
            screen.blit(font.render(f"{game.scores['left']} : {game.scores['right']}", True, (255, 255, 255)),
                        (w // 2 - 40, 10))
            screen.blit(small.render(f"{left_name}    vs    {right_name}", True, (210, 210, 210)),
                        (w // 2 - 90, h - 26))
        if game.state == "serving":
            hint = small.render("Press Space or click to serve", True, (255, 255, 255))
            screen.blit(hint, hint.get_rect(center=(w // 2, h // 2 + 40)))
        elif game.state == "paused":
            title = font.render("Paused", True, (255, 255, 255))
            screen.blit(title, title.get_rect(center=(w // 2, h // 2 - 10)))
            hint = small.render("Press P or Esc to resume", True, (210, 210, 210))
            screen.blit(hint, hint.get_rect(center=(w // 2, h // 2 + 24)))

    if game.state == "game_over":
        import pygame as _pg
        _pg.draw.rect(screen, (8, 10, 18), (w // 2 - 180, h // 2 - 85, 360, 240), border_radius=16)
        _pg.draw.rect(screen, hex_to_rgb(colors["court_color"]), (w // 2 - 180, h // 2 - 85, 360, 240), 2, border_radius=16)
        winner_name = str(settings.get("player_left_name", "Player 1")) if game.winner == "left" \
            else str(settings.get("player_right_name", "Player 2"))
        title = font.render(f"{winner_name} wins!", True, (255, 215, 0))
        screen.blit(title, title.get_rect(center=(w // 2, h // 2 - 50)))
        _draw_button(screen, pygame.Rect(w // 2 - 110, h // 2 + 40, 220, 48), "▶ Play Again", (109, 141, 255), font=small)
        _draw_button(screen, pygame.Rect(w // 2 - 110, h // 2 + 100, 220, 48), "← Back to Dashboard", (51, 53, 71), font=small)
