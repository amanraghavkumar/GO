"""Pure Tic Tac Toe logic — no pygame import, fully unit-testable.

The renderer (``game.py``) owns pixels; this module owns the board,
turn order, win/draw detection, score tracking, and the AI
(random on easy, win/block heuristic on medium, alpha-beta minimax
on hard — hard never loses against optimal or any play).
"""

from __future__ import annotations

import random
from typing import Literal

Player = Literal["X", "O"]
Cell = Player | None
Board = list[Cell]

WIN_LINES = (
    (0, 1, 2), (3, 4, 5), (6, 7, 8),  # rows
    (0, 3, 6), (1, 4, 7), (2, 5, 8),  # columns
    (0, 4, 8), (2, 4, 6),             # diagonals
)


def other(player: Player) -> Player:
    return "O" if player == "X" else "X"


def legal_moves(board: Board) -> list[int]:
    return [i for i, cell in enumerate(board) if cell is None]


def winner_of(board: Board) -> tuple[Player | None, tuple[int, int, int] | None]:
    """Return (winning player, winning line) or (None, None)."""
    for line in WIN_LINES:
        if board[line[0]] is not None and board[line[0]] == board[line[1]] == board[line[2]]:
            return board[line[0]], line  # type: ignore[return-value]
    return None, None


def is_full(board: Board) -> bool:
    return all(cell is not None for cell in board)


# -- AI ------------------------------------------------------------------

def _minimax(board: Board, ai: Player, turn: Player, alpha: int, beta: int, depth: int) -> int:
    winner, _ = winner_of(board)
    if winner == ai:
        return 10 - depth  # prefer faster wins
    if winner is not None:
        return depth - 10  # prefer slower losses
    if is_full(board):
        return 0
    if turn == ai:
        value = -10_000
        for move in legal_moves(board):
            board[move] = ai
            value = max(value, _minimax(board, ai, other(turn), alpha, beta, depth + 1))
            board[move] = None
            alpha = max(alpha, value)
            if alpha >= beta:
                break
        return value
    value = 10_000
    for move in legal_moves(board):
        board[move] = turn
        value = min(value, _minimax(board, ai, other(turn), alpha, beta, depth + 1))
        board[move] = None
        beta = min(beta, value)
        if alpha >= beta:
            break
    return value


def best_move(board: Board, ai: Player) -> int | None:
    """Optimal minimax move for ``ai`` (or None on a full board)."""
    moves = legal_moves(board)
    if not moves:
        return None
    best_score, best = -10_000, moves[0]
    for move in moves:
        board[move] = ai
        score = _minimax(board, ai, other(ai), -10_000, 10_000, 1)
        board[move] = None
        if score > best_score:
            best_score, best = score, move
    return best


def _completing_move(board: Board, player: Player) -> int | None:
    """A move that wins immediately for ``player``, if one exists."""
    for line in WIN_LINES:
        values = [board[i] for i in line]
        if values.count(player) == 2 and values.count(None) == 1:
            return line[values.index(None)]
    return None


def _heuristic_move(board: Board, ai: Player, rng: random.Random) -> int | None:
    win = _completing_move(board, ai)
    if win is not None:
        return win
    block = _completing_move(board, other(ai))
    if block is not None:
        return block
    moves = legal_moves(board)
    return rng.choice(moves) if moves else None


def choose_ai_move(board: Board, ai: Player, difficulty: str,
                   rng: random.Random | None = None) -> int | None:
    """Pick a move for ``ai`` according to ``difficulty`` (easy/medium/hard)."""
    rng = rng or random.Random()
    if difficulty == "hard":
        return best_move(board, ai)
    if difficulty == "medium":
        return _heuristic_move(board, ai, rng)
    moves = legal_moves(board)
    return rng.choice(moves) if moves else None


# -- Game state ----------------------------------------------------------

class TicTacToeGame:
    def __init__(
        self,
        *,
        mode: str = "2player",
        human_symbol: Player = "X",
        ai_difficulty: str = "medium",
        rng: random.Random | None = None,
    ) -> None:
        if mode not in {"2player", "vs_ai"}:
            raise ValueError(f"unknown mode {mode!r}")
        if ai_difficulty not in {"easy", "medium", "hard"}:
            raise ValueError(f"unknown AI difficulty {ai_difficulty!r}")
        self.mode = mode
        self.human_symbol: Player = human_symbol
        self.ai_difficulty = ai_difficulty
        self.rng = rng or random.Random()
        self.scores: dict[str, int] = {"X": 0, "O": 0, "draws": 0}
        self.board: Board = [None] * 9
        self.current_player: Player = "X"
        self.winner: Player | None = None
        self.winning_line: tuple[int, int, int] | None = None
        self.draw = False

    @property
    def ai_symbol(self) -> Player:
        return other(self.human_symbol)

    @property
    def over(self) -> bool:
        return self.winner is not None or self.draw

    @property
    def is_ai_turn(self) -> bool:
        return self.mode == "vs_ai" and not self.over and self.current_player == self.ai_symbol

    def make_move(self, index: int) -> bool:
        """Place the current player's mark. False for illegal moves."""
        if self.over or not isinstance(index, int) or not 0 <= index < 9:
            return False
        if self.board[index] is not None:
            return False
        self.board[index] = self.current_player
        winner, line = winner_of(self.board)
        if winner is not None:
            self.winner, self.winning_line = winner, line
            self.scores[winner] += 1
        elif is_full(self.board):
            self.draw = True
            self.scores["draws"] += 1
        else:
            self.current_player = other(self.current_player)
        return True

    def ai_move(self) -> int | None:
        """Let the computer play. Returns the cell it chose, or None."""
        if not self.is_ai_turn:
            return None
        move = choose_ai_move(self.board, self.ai_symbol, self.ai_difficulty, self.rng)
        if move is None or not self.make_move(move):
            return None
        return move

    def reset(self) -> None:
        """New round: clear the board, keep the score."""
        self.board = [None] * 9
        self.current_player = "X"
        self.winner = None
        self.winning_line = None
        self.draw = False

    def restart(self) -> None:
        """Full restart: clear the board and reset scores."""
        self.scores = {"X": 0, "O": 0, "draws": 0}
        self.reset()
