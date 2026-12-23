"""Pure 2048 logic — no pygame import, fully unit-testable.

Board is a list of rows of ints (0 = empty). Moves slide every tile
towards one edge and merge each pair at most once. A new tile spawns
only after a successful (board-changing) move.
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field

DIRECTIONS = ("up", "down", "left", "right")


@dataclass(frozen=True)
class Game2048Config:
    size: int = 4
    target: int = 2048
    starting_tiles: int = 2
    four_probability: float = 0.10  # chance a new tile is a 4, not a 2
    undo_enabled: bool = True

    def __post_init__(self) -> None:
        if self.size not in (3, 4, 5):
            raise ValueError("board size must be 3, 4 or 5")
        if self.target not in (512, 1024, 2048, 4096):
            raise ValueError("target must be 512, 1024, 2048 or 4096")
        if not (1 <= self.starting_tiles <= 3):
            raise ValueError("starting_tiles must be 1..3")
        if not (0.0 <= self.four_probability <= 0.5):
            raise ValueError("four_probability must be 0.0..0.5")


def slide_merge(line: list[int]) -> tuple[list[int], int]:
    """Slide one row/column towards index 0, merging equal neighbours once.

    Returns (new line, score gained). E.g. [2, 2, 2, 0] -> [4, 2, 0, 0],
    [2, 2, 4, 0] -> [4, 4, 0, 0] (no double merge into 8).
    """
    tiles = [v for v in line if v]
    merged: list[int] = []
    gained = 0
    i = 0
    while i < len(tiles):
        if i + 1 < len(tiles) and tiles[i] == tiles[i + 1]:
            merged.append(tiles[i] * 2)
            gained += tiles[i] * 2
            i += 2
        else:
            merged.append(tiles[i])
            i += 1
    merged += [0] * (len(line) - len(merged))
    return merged, gained


@dataclass
class Game2048:
    config: Game2048Config = field(default_factory=Game2048Config)
    board: list[list[int]] = field(init=False)
    score: int = 0
    best_score: int = 0
    won: bool = False
    keep_playing: bool = False
    over: bool = False
    _history: tuple[list[list[int]], int, bool] | None = None
    _rng: random.Random = field(default_factory=random.Random)

    def __post_init__(self) -> None:
        self.board = [[0] * self.config.size for _ in range(self.config.size)]
        self.new_game()

    # -- lifecycle -------------------------------------------------------
    def new_game(self) -> None:
        self.board = [[0] * self.config.size for _ in range(self.config.size)]
        self.score = 0
        self.won = False
        self.keep_playing = False
        self.over = False
        self._history = None
        for _ in range(self.config.starting_tiles):
            self._spawn()

    def restart(self) -> None:
        self.new_game()

    def can_undo(self) -> bool:
        """True when an undo would actually restore the previous state."""
        return bool(self.config.undo_enabled and self._history is not None)

    def undo(self) -> bool:
        """Restore the board and score from before the last move."""
        if not self.config.undo_enabled or self._history is None:
            return False
        board, score, was_won = self._history
        self.board = [row[:] for row in board]
        self.score = score
        self.won = was_won
        self.keep_playing = self.won  # undoing back past a win keeps playing state
        self.over = False
        self._history = None
        return True

    def continue_after_win(self) -> None:
        self.keep_playing = True

    # -- moves -----------------------------------------------------------
    def move(self, direction: str) -> bool:
        """Slide all tiles. False (no spawn) if the board does not change."""
        if direction not in DIRECTIONS or self.over:
            return False
        if self.won and not self.keep_playing:
            return False
        new_board, gained = self._moved_board(direction)
        if new_board == self.board:
            return False
        self._history = ([row[:] for row in self.board], self.score, self.won)
        self.board = new_board
        self.score += gained
        self._spawn()
        if not self.won and any(v >= self.config.target for row in self.board for v in row):
            self.won = True
        if not self.has_moves():
            self.over = True
        return True

    def _moved_board(self, direction: str) -> tuple[list[list[int]], int]:
        n = self.config.size
        gained = 0
        result = [[0] * n for _ in range(n)]
        lines: list[list[tuple[int, int]]] = []  # (row, col) per line, in slide order
        if direction == "left":
            lines = [[(r, c) for c in range(n)] for r in range(n)]
        elif direction == "right":
            lines = [[(r, c) for c in range(n - 1, -1, -1)] for r in range(n)]
        elif direction == "up":
            lines = [[(r, c) for r in range(n)] for c in range(n)]
        else:  # down
            lines = [[(r, c) for r in range(n - 1, -1, -1)] for c in range(n)]
        for line in lines:
            values = [self.board[r][c] for r, c in line]
            slid, line_gain = slide_merge(values)
            gained += line_gain
            for (r, c), value in zip(line, slid):
                result[r][c] = value
        return result, gained

    # -- helpers ----------------------------------------------------------
    def _spawn(self) -> None:
        empty = [(r, c) for r in range(self.config.size) for c in range(self.config.size)
                 if self.board[r][c] == 0]
        if not empty:
            return
        r, c = self._rng.choice(empty)
        self.board[r][c] = 4 if self._rng.random() < self.config.four_probability else 2

    def has_moves(self) -> bool:
        if any(0 in row for row in self.board):
            return True
        n = self.config.size
        for r in range(n):
            for c in range(n):
                if (r + 1 < n and self.board[r + 1][c] == self.board[r][c]) or \
                   (c + 1 < n and self.board[r][c + 1] == self.board[r][c]):
                    return True
        return False

    def can_move(self, direction: str) -> bool:
        if self.over or (self.won and not self.keep_playing):
            return False
        new_board, _ = self._moved_board(direction)
        return new_board != self.board

    @property
    def empty_cells(self) -> int:
        return sum(row.count(0) for row in self.board)
