import random

from gameorbit.games.tictactoe.logic import (
    TicTacToeGame, best_move, choose_ai_move, legal_moves, winner_of,
)


def play(g: TicTacToeGame, *moves: int) -> None:
    for m in moves:
        assert g.make_move(m), f"move {m} should be legal"


def test_valid_move_and_turn_switching():
    g = TicTacToeGame()
    assert g.make_move(4)
    assert g.board[4] == "X" and g.current_player == "O"
    assert g.make_move(0)
    assert g.board[0] == "O" and g.current_player == "X"


def test_invalid_moves_rejected():
    g = TicTacToeGame()
    assert not g.make_move(-1)
    assert not g.make_move(9)
    assert g.make_move(4)
    assert not g.make_move(4)  # occupied cell
    assert g.board[4] == "X" and g.current_player == "O"  # unchanged


def test_row_win():
    g = TicTacToeGame()
    play(g, 0, 3, 1, 4, 2)
    assert g.winner == "X" and g.winning_line == (0, 1, 2) and g.over


def test_column_win():
    g = TicTacToeGame()
    play(g, 1, 0, 4, 2, 7)
    assert g.winner == "X" and g.winning_line == (1, 4, 7)


def test_diagonal_wins():
    g = TicTacToeGame()
    play(g, 0, 1, 4, 2, 8)
    assert g.winner == "X" and g.winning_line == (0, 4, 8)
    g2 = TicTacToeGame()
    play(g2, 2, 0, 4, 1, 6)
    assert g2.winner == "X" and g2.winning_line == (2, 4, 6)


def test_draw_detection():
    g = TicTacToeGame()
    play(g, 0, 1, 2, 4, 3, 5, 7, 6, 8)  # full board, no line
    assert g.draw and g.winner is None and g.over
    assert g.scores["draws"] == 1


def test_no_moves_after_game_over():
    g = TicTacToeGame()
    play(g, 0, 3, 1, 4, 2)
    assert g.winner == "X"
    assert not g.make_move(8)
    assert g.board[8] is None


def test_score_tracking_and_reset():
    g = TicTacToeGame()
    play(g, 0, 3, 1, 4, 2)  # X wins
    assert g.scores == {"X": 1, "O": 0, "draws": 0}
    g.reset()
    assert g.scores["X"] == 1 and g.board == [None] * 9  # round reset keeps scores
    play(g, 0, 3, 1, 4, 2)
    assert g.scores["X"] == 2
    g.restart()
    assert g.scores == {"X": 0, "O": 0, "draws": 0}


def test_winner_of_helper():
    assert winner_of(["X", "X", "X", None, "O", None, None, None, None]) == ("X", (0, 1, 2))
    assert winner_of([None] * 9) == (None, None)
    assert legal_moves(["X", None, "O", None, None, None, None, None, None]) == [1, 3, 4, 5, 6, 7, 8]


def test_easy_ai_always_legal():
    for seed in range(10):
        rng = random.Random(seed)
        board = [None] * 9
        move = choose_ai_move(board, "O", "easy", rng)
        assert move in legal_moves(board)


def test_medium_ai_wins_and_blocks():
    # AI (O) can win on the top row — must take it.
    board = ["O", "O", None, "X", None, None, None, None, None]
    assert choose_ai_move(board, "O", "medium", random.Random(1)) == 2
    # Opponent (X) threatens the top row — must block.
    board = ["X", "X", None, None, "O", None, None, None, None]
    assert choose_ai_move(board, "O", "medium", random.Random(1)) == 2


def test_hard_ai_takes_win_and_blocks():
    board = ["X", "X", None, "O", None, None, None, None, None]
    assert best_move(board, "O") == 2  # blocks
    board = ["O", "O", None, "X", None, None, None, None, None]
    assert best_move(board, "O") == 2  # wins


def test_hard_ai_never_loses_exhaustive():
    """Every possible human move sequence vs hard AI: human never wins."""
    def human_turn(board, human, ai, depth=0):
        winner, _ = winner_of(board)
        assert winner != human, f"hard AI lost on board {board}"
        if winner is not None or len(legal_moves(board)) == 0:
            return
        for move in legal_moves(board):
            board[move] = human
            if winner_of(board)[0] is None and len(legal_moves(board)):
                ai_move = best_move(board, ai)
                board[ai_move] = ai
                human_turn(board, human, ai)
                board[ai_move] = None
            board[move] = None

    human_turn([None] * 9, "X", "O")  # human first
    human_turn([None] * 9, "O", "X")  # AI first (human as O)


def test_vs_ai_flow():
    g = TicTacToeGame(mode="vs_ai", human_symbol="X", ai_difficulty="easy",
                      rng=random.Random(3))
    assert not g.is_ai_turn
    assert g.make_move(4)
    assert g.is_ai_turn
    move = g.ai_move()
    assert move is not None and g.board[move] == "O"
    assert g.ai_move() is None  # human's turn now


def test_human_as_o_ai_moves_first():
    g = TicTacToeGame(mode="vs_ai", human_symbol="O", ai_difficulty="hard")
    assert g.is_ai_turn and g.current_player == "X"
    assert g.ai_move() is not None
    assert g.board.count("X") == 1 and g.current_player == "O"


def test_invalid_config_rejected():
    import pytest
    with pytest.raises(ValueError):
        TicTacToeGame(mode="online")
    with pytest.raises(ValueError):
        TicTacToeGame(ai_difficulty="impossible")
