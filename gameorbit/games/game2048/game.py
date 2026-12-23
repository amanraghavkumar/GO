"""2048 rendering loop (pygame-ce). Logic lives in ``logic.py``.

Animations are purely visual: a move records where each tile came
from and interpolates over ``animation_speed`` ms. Input is ignored
while an animation runs, so extra moves cannot queue up.
"""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass, field
from typing import Any

from gameorbit.games.game2048.audio import SoundManager
from gameorbit.games.game2048.logic import Game2048, Game2048Config
from gameorbit.games.game2048.themes import hex_to_rgb, resolve_board_colors, tile_colors

logger = logging.getLogger("gameorbit.games.game2048")

WINDOW_SIZES = {"small": (480, 480), "medium": (640, 640),
                "large": (800, 800), "xlarge": (960, 960)}
_STRUCTURAL_KEYS = {"board_size", "target", "starting_tiles", "four_probability"}


@dataclass
class _Animation:
    from_board: list[list[int]]
    to_board: list[list[int]]
    merged: set[tuple[int, int]] = field(default_factory=set)
    start: float = 0.0
    duration: float = 0.12


def config_from_settings(settings: dict) -> Game2048Config:
    return Game2048Config(
        size=int(settings.get("board_size", "4")),
        target=int(settings.get("target", 2048)),
        starting_tiles=int(settings.get("starting_tiles", 2)),
        four_probability=float(settings.get("four_probability", 10)) / 100.0,
        undo_enabled=bool(settings.get("undo_enabled", True)),
    )


def load_best_score(paths) -> int:
    try:
        return max(0, int(paths.game_data_file("game_2048", "bestscore.json").read_text(encoding="utf-8")))
    except (OSError, ValueError):
        return 0


def save_best_score(paths, score: int) -> None:
    try:
        from gameorbit.config import atomic_write_text
        atomic_write_text(paths.game_data_file("game_2048", "bestscore.json"), str(score))
    except OSError:
        logger.exception("Could not save 2048 best score")


def _pause_key(settings: dict) -> int:
    import pygame
    return pygame.K_ESCAPE if str(settings.get("pause_key", "P")) == "Escape" else pygame.K_p


def _restart_key(settings: dict) -> int:
    import pygame
    return pygame.K_RETURN if str(settings.get("restart_key", "R")) == "Enter" else pygame.K_r


def _direction_from_keys(settings: dict, key: int) -> str | None:
    import pygame
    scheme = str(settings.get("control", "both"))
    if key in {pygame.K_LEFT, pygame.K_RIGHT, pygame.K_UP, pygame.K_DOWN}:
        if scheme == "wasd":
            return None
        return {pygame.K_LEFT: "left", pygame.K_RIGHT: "right",
                pygame.K_UP: "up", pygame.K_DOWN: "down"}[key]
    if key in {pygame.K_a, pygame.K_d, pygame.K_w, pygame.K_s}:
        if scheme == "arrows":
            return None
        return {pygame.K_a: "left", pygame.K_d: "right",
                pygame.K_w: "up", pygame.K_s: "down"}[key]
    return None


def _swipe_direction(pos_start: tuple[int, int], pos_end: tuple[int, int]) -> str | None:
    dx, dy = pos_end[0] - pos_start[0], pos_end[1] - pos_start[1]
    if max(abs(dx), abs(dy)) < 24:
        return None
    return "right" if abs(dx) > abs(dy) and dx > 0 else "left" if abs(dx) > abs(dy) else "down" if dy > 0 else "up"


def _draw_button(screen, rect, label: str, accent: tuple[int, int, int], *, font) -> None:
    import pygame
    pygame.draw.rect(screen, accent, rect, border_radius=10)
    text = font.render(label, True, (255, 255, 255))
    screen.blit(text, text.get_rect(center=rect.center))


def run_game(settings: dict, *, paths=None) -> int:
    """Full 2048 application. Returns a process exit code (0 = clean)."""
    import pygame

    from gameorbit.config import get_paths
    from gameorbit.games.snake.live import LiveSettingsPoller

    paths = paths or get_paths()
    paths.ensure_dirs()
    pygame.init()
    pygame.display.set_caption("2048 — GameOrbit")

    current: dict[str, Any] = dict(settings)
    game = Game2048(config_from_settings(current))
    game.best_score = load_best_score(paths)
    sounds = SoundManager(current)
    poller = LiveSettingsPoller("game_2048")
    display_cfg = (current.get("window_size", "medium"), bool(current.get("fullscreen", False)))
    screen = pygame.display.set_mode(WINDOW_SIZES.get(str(current.get("window_size", "medium")), (640, 640)),
                                     pygame.FULLSCREEN if display_cfg[1] else 0)
    font = pygame.font.SysFont("Segoe UI, Arial", 28)
    small = pygame.font.SysFont("Segoe UI, Arial", 18)
    clock = pygame.time.Clock()
    running = True
    paused = False
    anim: _Animation | None = None
    swipe_start: tuple[int, int] | None = None

    def try_move(direction: str) -> None:
        nonlocal anim
        if paused or (anim and time.monotonic() - anim.start < anim.duration):
            return
        previous = [row[:] for row in game.board]
        if not game.move(direction):
            return
        sounds.play("merge" if any(a != b for ra, rb in zip(previous, game.board) for a, b in zip(ra, rb))
                    and game.score > 0 else "move")
        if game.score > game.best_score:
            game.best_score = game.score
            save_best_score(paths, game.best_score)
        if game.won and not game.keep_playing:
            sounds.play("win")
        elif game.over:
            sounds.play("over")
        if current.get("animate", True):
            merged = {(r, c) for r, row in enumerate(game.board) for c, v in enumerate(row)
                      if v and v >= 4 and any(pv == v // 2 for pv in previous[r])}
            anim = _Animation(previous, [row[:] for row in game.board], merged,
                              time.monotonic(), max(0.02, float(current.get("animation_speed", 120)) / 1000.0))
        else:
            anim = None

    try:
        while running:
            if poller.enabled:
                incoming = poller.poll(time.monotonic())
                if incoming:
                    changed = {k for k, v in incoming.items() if current.get(k) != v}
                    current.update(incoming)
                    sounds.configure(current)
                    if changed & _STRUCTURAL_KEYS:
                        game = Game2048(config_from_settings(current))
                        game.best_score = load_best_score(paths)
                        anim = None
                    new_display = (current.get("window_size", "medium"), bool(current.get("fullscreen", False)))
                    if new_display != display_cfg:
                        display_cfg = new_display
                        screen = pygame.display.set_mode(WINDOW_SIZES.get(str(new_display[0]), (640, 640)),
                                                         pygame.FULLSCREEN if new_display[1] else 0)

            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    running = False
                elif event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_q:
                        running = False
                    elif event.key == _pause_key(current):
                        paused = not paused
                    elif not paused and event.key == pygame.K_RETURN and game.won and not game.keep_playing:
                        game.continue_after_win()
                    elif not paused and event.key == _restart_key(current):
                        game.new_game(); anim = None
                    elif not paused and event.key == pygame.K_u and game.can_undo():
                        game.undo(); anim = None
                    elif not paused:
                        direction = _direction_from_keys(current, event.key)
                        if direction:
                            try_move(direction)
                elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    if game.won and not game.keep_playing:
                        w, h = screen.get_size()
                        if pygame.Rect(w // 2 - 110, h // 2 + 40, 220, 48).collidepoint(event.pos):
                            game.continue_after_win()
                        elif pygame.Rect(w // 2 - 110, h // 2 + 100, 220, 48).collidepoint(event.pos):
                            game.new_game(); anim = None
                    elif game.over:
                        w, h = screen.get_size()
                        if pygame.Rect(w // 2 - 110, h // 2 + 40, 220, 48).collidepoint(event.pos):
                            game.new_game(); anim = None
                        elif pygame.Rect(w // 2 - 110, h // 2 + 100, 220, 48).collidepoint(event.pos):
                            running = False
                    else:
                        origin, _, _ = _tile_rects(game.config.size, screen.get_size())
                        clicked = next((label for label, rect in _toolbar_rects(screen.get_size(), origin)
                                        if rect.collidepoint(event.pos)), None)
                        if clicked == "New Game":
                            game.new_game(); anim = None
                        elif clicked == "Undo" and game.can_undo():
                            game.undo(); anim = None
                        elif clicked == "Back to Dashboard":
                            running = False
                        elif clicked is None:
                            swipe_start = event.pos
                elif event.type == pygame.MOUSEBUTTONUP and event.button == 1 and swipe_start:
                    direction = _swipe_direction(swipe_start, event.pos)
                    swipe_start = None
                    if direction and not paused:
                        try_move(direction)
                elif event.type == pygame.FINGERDOWN:
                    # Finger events report normalized (0..1) coordinates.
                    w, h = screen.get_size()
                    swipe_start = (int(event.x * w), int(event.y * h))
                elif event.type == pygame.FINGERUP and swipe_start:
                    w, h = screen.get_size()
                    direction = _swipe_direction(swipe_start, (int(event.x * w), int(event.y * h)))
                    swipe_start = None
                    if direction and not paused:
                        try_move(direction)

            if game.won and not game.keep_playing and not paused:
                pass  # overlay handled in _render; input handled above
            clock.tick(60)
            _render(screen, game, current, font, small, anim)
            pygame.display.flip()
    finally:
        pygame.quit()
    return 0


def _toolbar_rects(window: tuple[int, int], origin: int) -> list[tuple[str, pygame.Rect]]:
    """The normal-play toolbar: New Game / Undo / Back to Dashboard."""
    import pygame
    toolbar_y = window[1] - 48
    return [(label, pygame.Rect(origin + slot * 190, toolbar_y, 170, 40))
            for slot, label in enumerate(["New Game", "Undo", "Back to Dashboard"])]


def _tile_rects(size: int, window: tuple[int, int]) -> tuple[int, int, int]:
    w, h = window
    # Reserve the bottom 56px for the toolbar so it never overlaps the board.
    board = min(w, h - 56) - 80
    origin = (w - board) // 2
    return origin, board, board // size


def _render(screen, game: Game2048, settings: dict, font, small, anim: _Animation | None) -> None:
    import pygame
    import math
    colors = resolve_board_colors(settings)
    w, h = screen.get_size()
    screen.fill(hex_to_rgb(colors["bg_color"]))
    origin, board_px, cell = _tile_rects(game.config.size, (w, h))
    gap = 4
    pygame.draw.rect(screen, hex_to_rgb(colors["grid_color"]), (origin, 80, board_px, board_px), border_radius=10)
    for r in range(game.config.size):
        for c in range(game.config.size):
            pygame.draw.rect(screen, hex_to_rgb(colors["grid_color"]),
                             (origin + c * cell + gap, 80 + r * cell + gap, cell - 2 * gap, cell - 2 * gap),
                             border_radius=6)

    progress = 1.0
    if anim is not None:
        progress = min(1.0, (time.monotonic() - anim.start) / max(0.01, anim.duration))
    palette = str(settings.get("tile_palette", "classic"))
    shape = str(settings.get("tile_shape", "rounded"))
    # Draw from the previous board interpolated towards the new board.
    drawn: set[tuple[int, int]] = set()
    for r in range(game.config.size):
        for c in range(game.config.size):
            value = game.board[r][c]
            if not value:
                continue
            from_pos = (r, c)
            if anim is not None and progress < 1.0:
                candidates = [(pr, pc) for pr in range(game.config.size) for pc in range(game.config.size)
                              if anim.from_board[pr][pc] == value and (pr, pc) not in drawn]
                if candidates:
                    from_pos = min(candidates, key=lambda p: abs(p[0] - r) + abs(p[1] - c))
            drawn.add(from_pos)
            dr = from_pos[0] + (r - from_pos[0]) * progress
            dc = from_pos[1] + (c - from_pos[1]) * progress
            scale = 1.0
            if anim is not None and (r, c) in anim.merged and progress > 0.5:
                scale = 1.0 + 0.12 * math.sin((progress - 0.5) * 2 * math.pi)
            _draw_tile(screen, origin + dc * cell + gap, 80 + dr * cell + gap,
                       (cell - 2 * gap) * scale, value, palette, shape, font, small)
    if settings.get("show_score", True):
        screen.blit(font.render(f"Score: {game.score}", True, hex_to_rgb(colors["text_color"])), (origin, 12))
    if settings.get("show_best", True):
        screen.blit(small.render(f"Best: {game.best_score}", True, hex_to_rgb(colors["text_color"])),
                    (origin, 44))

    if game.won and not game.keep_playing:
        _overlay(screen, "You Win!", "Target reached!", font, small)
        _draw_button(screen, pygame.Rect(w // 2 - 110, h // 2 + 40, 220, 48), "▶ Keep Playing", (109, 141, 255), font=small)
        _draw_button(screen, pygame.Rect(w // 2 - 110, h // 2 + 100, 220, 48), "New Game", (51, 53, 71), font=small)
    elif game.over:
        _overlay(screen, "Game Over", f"Score: {game.score}", font, small)
        _draw_button(screen, pygame.Rect(w // 2 - 110, h // 2 + 40, 220, 48), "▶ Try Again", (109, 141, 255), font=small)
        _draw_button(screen, pygame.Rect(w // 2 - 110, h // 2 + 100, 220, 48), "← Back to Dashboard", (51, 53, 71), font=small)
    else:
        for label, rect in _toolbar_rects((w, h), origin):
            accent = (51, 53, 71) if label != "Undo" or game.can_undo() else (28, 30, 42)
            _draw_button(screen, rect, label, accent, font=small)


def _draw_tile(screen, x: float, y: float, size: float, value: int, palette: str,
               shape: str, font, small) -> None:
    import pygame
    bg, fg = tile_colors(value, palette)
    rect = pygame.Rect(int(x), int(y), int(size), int(size))
    pygame.draw.rect(screen, hex_to_rgb(bg), rect, border_radius=8 if shape == "rounded" else 0)
    text_font = small if len(str(value)) > 3 else font
    text = text_font.render(str(value), True, hex_to_rgb(fg))
    screen.blit(text, text.get_rect(center=rect.center))


def _overlay(screen, title: str, subtitle: str, font, small) -> None:
    import pygame
    w, h = screen.get_size()
    pygame.draw.rect(screen, (8, 10, 18), (w // 2 - 180, h // 2 - 95, 360, 300), border_radius=16)
    t = font.render(title, True, (255, 215, 0))
    screen.blit(t, t.get_rect(center=(w // 2, h // 2 - 60)))
    s = small.render(subtitle, True, (240, 240, 240))
    screen.blit(s, s.get_rect(center=(w // 2, h // 2 - 20)))
