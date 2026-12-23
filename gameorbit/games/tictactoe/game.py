"""Tic Tac Toe rendering loop (pygame-ce). Logic lives in ``logic.py``.

Mouse clicks and number keys 1-9 place marks; the computer moves after
a short delay in vs_ai mode. P/Esc pauses, R restarts, N starts a new
round, Q quits. Game-over overlay offers Replay and Back to Dashboard.
"""

from __future__ import annotations

import logging
import time
from typing import Any

from gameorbit.games.tictactoe.audio import SoundManager
from gameorbit.games.tictactoe.logic import TicTacToeGame
from gameorbit.games.tictactoe.themes import hex_to_rgb, resolve_colors

logger = logging.getLogger("gameorbit.games.tictactoe")

WINDOW_SIZES = {"small": (480, 480), "medium": (640, 640), "large": (800, 800), "xlarge": (960, 960)}
_STRUCTURAL_KEYS = {"game_mode", "human_symbol"}  # reset the board when changed
AI_DELAY = 0.35  # seconds before the computer answers


def _cell_rects(window: tuple[int, int], margin: int = 60) -> list[tuple[int, int, int]]:
    """(x, y, size) for the 3x3 cells, centred in the window."""
    w, h = window
    size = (min(w, h) - 2 * margin) // 3
    origin_x, origin_y = (w - size * 3) // 2, (h - size * 3) // 2 + 30
    return [(origin_x + (i % 3) * size, origin_y + (i // 3) * size, size) for i in range(9)]


def _cell_at(window: tuple[int, int], pos: tuple[int, int]) -> int | None:
    for index, (x, y, size) in enumerate(_cell_rects(window)):
        if x <= pos[0] < x + size and y <= pos[1] < y + size:
            return index
    return None


def _draw_button(screen, rect, label: str, accent: tuple[int, int, int], *, font) -> None:
    import pygame
    pygame.draw.rect(screen, accent, rect, border_radius=10)
    text = font.render(label, True, (255, 255, 255))
    screen.blit(text, text.get_rect(center=rect.center))


def _apply_live(game: TicTacToeGame, current: dict, new_values: dict) -> dict:
    changed = {k for k, v in new_values.items() if current.get(k) != v}
    current.update(new_values)
    if changed & {"game_mode", "human_symbol"}:
        game.mode = str(current.get("game_mode", "2player"))
        game.human_symbol = "O" if str(current.get("human_symbol", "X")) == "O" else "X"
        game.reset()  # new mode / symbol starts a fresh board (scores kept)
    game.ai_difficulty = str(current.get("ai_difficulty", "medium"))
    return current


def run_game(settings: dict, *, paths=None) -> int:
    """Full Tic Tac Toe application. Returns a process exit code (0 = clean)."""
    import pygame

    from gameorbit.config import get_paths
    from gameorbit.games.snake.live import LiveSettingsPoller

    paths = paths or get_paths()
    paths.ensure_dirs()
    pygame.init()
    pygame.display.set_caption("Tic Tac Toe — GameOrbit")

    current: dict[str, Any] = dict(settings)
    game = TicTacToeGame(
        mode=str(current.get("game_mode", "2player")),
        human_symbol="O" if str(current.get("human_symbol", "X")) == "O" else "X",
        ai_difficulty=str(current.get("ai_difficulty", "medium")),
    )
    sounds = SoundManager(current)
    poller = LiveSettingsPoller("tictactoe")
    display_cfg = (current.get("window_size", "medium"), bool(current.get("fullscreen", False)))
    screen = pygame.display.set_mode(WINDOW_SIZES.get(str(current.get("window_size", "medium")), (640, 640)),
                                     pygame.FULLSCREEN if display_cfg[1] else 0)
    font = pygame.font.SysFont("Segoe UI, Arial", 28)
    small = pygame.font.SysFont("Segoe UI, Arial", 18)
    clock = pygame.time.Clock()
    paused = False
    ai_at: float | None = None
    running = True

    def place(index: int) -> None:
        nonlocal ai_at
        if paused or not game.make_move(index):
            return
        sounds.play("win" if game.winner else "draw" if game.draw else "move")
        if game.is_ai_turn:
            ai_at = time.monotonic() + AI_DELAY

    try:
        while running:
            now = time.monotonic()
            if poller.enabled:
                incoming = poller.poll(now)
                if incoming:
                    _apply_live(game, current, incoming)
                    sounds.configure(current)
                    new_display = (current.get("window_size", "medium"), bool(current.get("fullscreen", False)))
                    if new_display != display_cfg:
                        display_cfg = new_display
                        screen = pygame.display.set_mode(WINDOW_SIZES.get(str(new_display[0]), (640, 640)),
                                                         pygame.FULLSCREEN if new_display[1] else 0)
            if ai_at is not None and now >= ai_at and not paused:
                ai_at = None
                if game.ai_move() is not None:
                    sounds.play("win" if game.winner else "draw" if game.draw else "move")

            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    running = False
                elif event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_q:
                        running = False
                    elif event.key in {pygame.K_p, pygame.K_ESCAPE}:
                        paused = not paused
                    elif not paused and event.key in {pygame.K_1, pygame.K_2, pygame.K_3,
                                                       pygame.K_4, pygame.K_5, pygame.K_6,
                                                       pygame.K_7, pygame.K_8, pygame.K_9}:
                        place(event.key - pygame.K_1)
                    elif not paused and event.key == pygame.K_r:
                        game.restart()
                    elif not paused and event.key == pygame.K_n:
                        game.reset()
                elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1 and not paused:
                    w, h = screen.get_size()
                    if game.over:
                        replay = pygame.Rect(w // 2 - 110, h // 2 + 40, 220, 48)
                        back = pygame.Rect(w // 2 - 110, h // 2 + 100, 220, 48)
                        if replay.collidepoint(event.pos):
                            game.reset()
                        elif back.collidepoint(event.pos):
                            running = False
                        continue
                    index = _cell_at((w, h), event.pos)
                    if index is not None:
                        place(index)
                    else:
                        # Bottom toolbar: New Game / Restart / Back.
                        toolbar_y = h - 56
                        for slot, (label, action) in enumerate([
                            ("New Game", lambda: game.reset()),
                            ("Restart", lambda: game.restart()),
                            ("Back to Dashboard", lambda: None),
                        ]):
                            rect = pygame.Rect(20 + slot * 190, toolbar_y, 170, 44)
                            if rect.collidepoint(event.pos):
                                if label == "Back to Dashboard":
                                    running = False
                                else:
                                    action()
            clock.tick(60)
            _render(screen, game, current, font, small)
            if paused:
                _render(screen, game, current, font, small)
                w, h = screen.get_size()
                title = font.render("Paused", True, (255, 255, 255))
                screen.blit(title, title.get_rect(center=(w // 2, h // 2 - 10)))
                hint = small.render("Press P or Esc to resume", True, (210, 210, 210))
                screen.blit(hint, hint.get_rect(center=(w // 2, h // 2 + 24)))
            pygame.display.flip()
    finally:
        pygame.quit()
    return 0


def _render(screen, game: TicTacToeGame, settings: dict, font, small) -> None:
    import pygame
    colors = resolve_colors(settings)
    w, h = screen.get_size()
    screen.fill(hex_to_rgb(colors["bg_color"]))
    cell_rects = _cell_rects((w, h))

    if settings.get("show_grid", True):
        for x, y, size in cell_rects:
            pygame.draw.rect(screen, hex_to_rgb(colors["grid_color"]), (x, y, size, size), width=3)
    pygame.draw.rect(screen, hex_to_rgb(colors["border_color"]),
                     (cell_rects[0][0] - 4, cell_rects[0][1] - 4,
                      cell_rects[8][0] + cell_rects[8][2] - cell_rects[0][0] + 8,
                      cell_rects[8][1] + cell_rects[8][2] - cell_rects[0][1] + 8), width=3)

    # Winning highlight (behind the marks).
    style = str(settings.get("highlight_style", "both"))
    if game.winning_line and style in {"highlight", "both"}:
        for index in game.winning_line:
            x, y, size = cell_rects[index]
            pygame.draw.rect(screen, hex_to_rgb(colors["highlight_color"]), (x + 2, y + 2, size - 4, size - 4))

    for index, mark in enumerate(game.board):
        if mark is None:
            continue
        x, y, size = cell_rects[index]
        colour = hex_to_rgb(colors["x_color"] if mark == "X" else colors["o_color"])
        inset = size // 6
        if mark == "X":
            pygame.draw.line(screen, colour, (x + inset, y + inset), (x + size - inset, y + size - inset), 5)
            pygame.draw.line(screen, colour, (x + size - inset, y + inset), (x + inset, y + size - inset), 5)
        else:
            pygame.draw.circle(screen, colour, (x + size // 2, y + size // 2), size // 2 - inset, 5)

    if game.winning_line and style in {"line", "both"}:
        first, last = game.winning_line[0], game.winning_line[-1]
        fx, fy, fs = cell_rects[first]
        lx, ly, ls = cell_rects[last]
        pygame.draw.line(screen, hex_to_rgb(colors["highlight_color"]),
                         (fx + fs // 2, fy + fs // 2), (lx + ls // 2, ly + ls // 2), 6)

    # Scoreboard + turn indicator.
    x_name = str(settings.get("player_x_name", "Player X"))
    o_name = str(settings.get("player_o_name", "Player O"))
    header = f"{x_name} (X): {game.scores['X']}    {o_name} (O): {game.scores['O']}    Draws: {game.scores['draws']}"
    screen.blit(small.render(header, True, (220, 220, 220)), (12, 10))
    if game.winner:
        status = f"{x_name if game.winner == 'X' else o_name} wins!"
    elif game.draw:
        status = "It's a draw!"
    elif game.is_ai_turn:
        status = "Computer is thinking…"
    else:
        status = f"{x_name if game.current_player == 'X' else o_name}'s turn"
    screen.blit(font.render(status, True, (255, 255, 255)), (12, 36))

    if game.over:
        import pygame as _pg
        _pg.draw.rect(screen, (8, 10, 18), (w // 2 - 180, h // 2 - 85, 360, 240), border_radius=16)
        _pg.draw.rect(screen, hex_to_rgb(colors["border_color"]), (w // 2 - 180, h // 2 - 85, 360, 240), 2, border_radius=16)
        title = font.render("Game Over", True, (255, 92, 122))
        screen.blit(title, title.get_rect(center=(w // 2, h // 2 - 50)))
        _draw_button(screen, pygame.Rect(w // 2 - 110, h // 2 + 40, 220, 48), "▶ Replay", (109, 141, 255), font=small)
        _draw_button(screen, pygame.Rect(w // 2 - 110, h // 2 + 100, 220, 48), "← Back to Dashboard", (51, 53, 71), font=small)
    else:
        toolbar_y = h - 56
        for slot, label in enumerate(["New Game", "Restart", "Back to Dashboard"]):
            _draw_button(screen, pygame.Rect(20 + slot * 190, toolbar_y, 170, 44), label, (51, 53, 71), font=small)
