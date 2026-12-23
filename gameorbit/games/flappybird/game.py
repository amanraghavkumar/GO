"""Flappy Bird rendering loop (pygame-ce). Logic lives in ``logic.py``.

Flap with Space / Up Arrow / mouse click (per the control setting).
P/Esc pauses, R restarts, Q quits. Game-over overlay offers Replay
and Back to Dashboard. Best score persists in the app data directory.
"""

from __future__ import annotations

import logging
import time
from typing import Any

from gameorbit.games.flappybird.audio import SoundManager
from gameorbit.games.flappybird.logic import FlappyConfig, FlappyGame
from gameorbit.games.flappybird.themes import hex_to_rgb, resolve_colors

logger = logging.getLogger("gameorbit.games.flappybird")

WINDOW_SIZES = {"small": (360, 540), "medium": (400, 640),
                "large": (480, 768), "xlarge": (540, 864)}
_STRUCTURAL_KEYS = {"gravity", "flap_strength", "pipe_speed", "pipe_gap",
                    "pipe_spacing", "bird_size", "difficulty"}  # re-create on change


def config_from_settings(settings: dict, size: str) -> FlappyConfig:
    width, height = WINDOW_SIZES.get(str(size), (400, 640))
    return FlappyConfig(
        width=width, height=height,
        bird_radius=int(settings.get("bird_size", 16)),
        gravity=float(settings.get("gravity", 1200)),
        flap_velocity=float(settings.get("flap_strength", 420)),
        pipe_speed=float(settings.get("pipe_speed", 200)),
        pipe_gap=int(settings.get("pipe_gap", 180)),
        pipe_spacing=int(settings.get("pipe_spacing", 300)),
        difficulty=str(settings.get("difficulty", "medium")),
    )


def load_best_score(paths) -> int:
    try:
        return max(0, int(paths.game_data_file("flappybird", "bestscore.json").read_text(encoding="utf-8")))
    except (OSError, ValueError):
        return 0


def save_best_score(paths, score: int) -> None:
    try:
        from gameorbit.config import atomic_write_text
        atomic_write_text(paths.game_data_file("flappybird", "bestscore.json"), str(score))
    except OSError:
        logger.exception("Could not save Flappy Bird best score")


def _flap_input(control: str, event) -> bool:
    import pygame
    if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
        return control in {"all", "mouse"}
    if event.type == pygame.KEYDOWN:
        if control in {"all", "keyboard"} and event.key in {pygame.K_SPACE, pygame.K_UP}:
            return True
        if control == "space" and event.key == pygame.K_SPACE:
            return True
    return False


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
    """Full Flappy Bird application. Returns a process exit code (0 = clean)."""
    import pygame

    from gameorbit.config import get_paths
    from gameorbit.games.snake.live import LiveSettingsPoller

    paths = paths or get_paths()
    paths.ensure_dirs()
    pygame.init()
    pygame.display.set_caption("Flappy Bird — GameOrbit")

    current: dict[str, Any] = dict(settings)
    game = FlappyGame(config_from_settings(current, str(current.get("window_size", "medium"))))
    game.best_score = load_best_score(paths)
    sounds = SoundManager(current)
    poller = LiveSettingsPoller("flappybird")
    display_cfg = (current.get("window_size", "medium"), bool(current.get("fullscreen", False)))
    screen = pygame.display.set_mode(WINDOW_SIZES.get(str(current.get("window_size", "medium")), (400, 640)),
                                     pygame.FULLSCREEN if display_cfg[1] else 0)
    font = pygame.font.SysFont("Segoe UI, Arial", 36)
    small = pygame.font.SysFont("Segoe UI, Arial", 18)
    clock = pygame.time.Clock()
    running = True

    try:
        while running:
            dt = min(clock.tick(60) / 1000.0, 0.05)
            if poller.enabled:
                incoming = poller.poll(time.monotonic())
                if incoming:
                    changed = {k for k, v in incoming.items() if current.get(k) != v}
                    current.update(incoming)
                    sounds.configure(current)
                    if changed & _STRUCTURAL_KEYS:
                        game = FlappyGame(config_from_settings(current, str(current.get("window_size", "medium"))))
                        game.best_score = load_best_score(paths)
                    new_display = (current.get("window_size", "medium"), bool(current.get("fullscreen", False)))
                    if new_display != display_cfg:
                        display_cfg = new_display
                        screen = pygame.display.set_mode(WINDOW_SIZES.get(str(new_display[0]), (400, 640)),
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
                    elif _flap_input(str(current.get("control", "all")), event) and game.state in {"ready", "playing"}:
                        game.flap()
                        sounds.play("flap")
                elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    w, h = screen.get_size()
                    if game.state == "game_over":
                        replay = pygame.Rect(w // 2 - 110, h // 2 + 60, 220, 48)
                        back = pygame.Rect(w // 2 - 110, h // 2 + 120, 220, 48)
                        if replay.collidepoint(event.pos):
                            game.restart()
                        elif back.collidepoint(event.pos):
                            running = False
                    elif _flap_input(str(current.get("control", "all")), event) and game.state in {"ready", "playing"}:
                        game.flap()
                        sounds.play("flap")

            for name in game.update(dt):
                if name == "score":
                    sounds.play("score")
                elif name == "hit":
                    sounds.play("hit")
                    if game.new_best:
                        save_best_score(paths, game.best_score)
            _render(screen, game, current, font, small)
            pygame.display.flip()
    finally:
        pygame.quit()
    return 0


def _render(screen, game: FlappyGame, settings: dict, font, small) -> None:
    import pygame
    import math
    colors = resolve_colors(settings)
    cfg = game.config
    w, h = screen.get_size()
    screen.fill(hex_to_rgb(colors["bg_color"]))

    for pipe in game.pipes:
        gap_top = pipe.gap_center - cfg.effective_gap / 2
        gap_bottom = pipe.gap_center + cfg.effective_gap / 2
        style = str(settings.get("pipe_style", "classic"))
        colour = hex_to_rgb(colors["pipe_color"])
        if style == "neon":
            pygame.draw.rect(screen, colour, (pipe.x, 0, cfg.pipe_width, gap_top), 3)
            pygame.draw.rect(screen, colour, (pipe.x, gap_bottom, cfg.pipe_width, cfg.height - cfg.ground_height - gap_bottom), 3)
        else:
            pygame.draw.rect(screen, colour, (pipe.x, 0, cfg.pipe_width, gap_top))
            pygame.draw.rect(screen, colour, (pipe.x, gap_bottom, cfg.pipe_width, cfg.height - cfg.ground_height - gap_bottom))
            if style == "classic":  # wider lips at the gap ends
                pygame.draw.rect(screen, colour, (pipe.x - 5, gap_top - 26, cfg.pipe_width + 10, 26))
                pygame.draw.rect(screen, colour, (pipe.x - 5, gap_bottom, cfg.pipe_width + 10, 26))

    pygame.draw.rect(screen, hex_to_rgb(colors["ground_color"]),
                     (0, cfg.height - cfg.ground_height, w, cfg.ground_height))
    pygame.draw.line(screen, hex_to_rgb(colors["ground_color"]), (0, cfg.height - cfg.ground_height), (w, cfg.height - cfg.ground_height), 3)

    # Bird: rotated ellipse with eye and beak.
    angle = max(-25.0, min(70.0, game.velocity * 0.08))
    body = pygame.Surface((cfg.bird_radius * 2 + 4, cfg.bird_radius * 2 + 4), pygame.SRCALPHA)
    style = str(settings.get("bird_style", "classic"))
    if style == "chubby":
        pygame.draw.ellipse(body, hex_to_rgb(str(settings.get("bird_color", "#facc15"))),
                             (0, cfg.bird_radius // 3, cfg.bird_radius * 2 + 4, cfg.bird_radius * 2))
    else:
        pygame.draw.circle(body, hex_to_rgb(str(settings.get("bird_color", "#facc15"))),
                           (cfg.bird_radius + 2, cfg.bird_radius + 2), cfg.bird_radius)
    pygame.draw.circle(body, (255, 255, 255), (cfg.bird_radius + 6, cfg.bird_radius - 2), 5)
    pygame.draw.circle(body, (20, 20, 20), (cfg.bird_radius + 8, cfg.bird_radius - 2), 2)
    pygame.draw.polygon(body, (249, 115, 22),
                        [(cfg.bird_radius * 2 - 2, cfg.bird_radius + 2),
                         (cfg.bird_radius * 2 + 4, cfg.bird_radius + 6),
                         (cfg.bird_radius * 2 - 2, cfg.bird_radius + 10)])
    rotated = pygame.transform.rotate(body, -angle)
    screen.blit(rotated, rotated.get_rect(center=(cfg.bird_x, game.bird_y)))

    if settings.get("show_score", True):
        score_text = font.render(str(game.score), True, (255, 255, 255))
        screen.blit(score_text, score_text.get_rect(center=(w // 2, 50)))
    if settings.get("show_best", True):
        best_text = small.render(f"Best: {game.best_score}", True, (240, 240, 240))
        screen.blit(best_text, best_text.get_rect(center=(w // 2, 92)))

    if game.state == "ready":
        title = font.render("Flappy Bird", True, (255, 255, 255))
        screen.blit(title, title.get_rect(center=(w // 2, h // 3)))
        hint = small.render("Press Space / ↑ / click to flap", True, (240, 240, 240))
        screen.blit(hint, hint.get_rect(center=(w // 2, h // 3 + 50)))
    elif game.state == "paused":
        title = font.render("Paused", True, (255, 255, 255))
        screen.blit(title, title.get_rect(center=(w // 2, h // 2 - 10)))
        hint = small.render("Press P or Esc to resume", True, (210, 210, 210))
        screen.blit(hint, hint.get_rect(center=(w // 2, h // 2 + 24)))
    elif game.state == "game_over":
        import pygame as _pg
        _pg.draw.rect(screen, (8, 10, 18), (w // 2 - 180, h // 2 - 95, 360, 300), border_radius=16)
        _pg.draw.rect(screen, hex_to_rgb(colors["pipe_color"]), (w // 2 - 180, h // 2 - 95, 360, 300), 2, border_radius=16)
        title = font.render("Game Over", True, (255, 92, 122))
        screen.blit(title, title.get_rect(center=(w // 2, h // 2 - 60)))
        lines = [f"Score: {game.score}", f"Best: {game.best_score}"]
        if game.new_best:
            lines.append("★ New Best! ★")
        for i, line in enumerate(lines):
            text = small.render(line, True, (255, 215, 0) if "New Best" in line else (240, 240, 240))
            screen.blit(text, text.get_rect(center=(w // 2, h // 2 - 20 + i * 26)))
        _draw_button(screen, pygame.Rect(w // 2 - 110, h // 2 + 60, 220, 48), "▶ Replay", (109, 141, 255), font=small)
        _draw_button(screen, pygame.Rect(w // 2 - 110, h // 2 + 120, 220, 48), "← Back to Dashboard", (51, 53, 71), font=small)
