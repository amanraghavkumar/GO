import random

import pytest

from gameorbit.games.game2048.logic import (
    Game2048, Game2048Config, slide_merge,
)


def make_game(board=None, **cfg) -> Game2048:
    defaults = dict(size=4, target=2048, starting_tiles=2)
    defaults.update(cfg)
    game = Game2048(Game2048Config(**defaults), )
    game._rng = random.Random(42)
    if board is not None:
        game.board = [row[:] for row in board]
        game.score = 0
    return game


def test_slide_merge_rules():
    assert slide_merge([2, 2, 2, 0]) == ([4, 2, 0, 0], 4)
    assert slide_merge([2, 2, 4, 0]) == ([4, 4, 0, 0], 4)  # no double merge
    assert slide_merge([4, 4, 8, 8]) == ([8, 16, 0, 0], 24)
    assert slide_merge([2, 0, 2, 2]) == ([4, 2, 0, 0], 4)
    assert slide_merge([2, 4, 8, 16]) == ([2, 4, 8, 16], 0)
    assert slide_merge([0, 0, 0, 0]) == ([0, 0, 0, 0], 0)


def test_move_left_merges_and_scores():
    g = make_game([[2, 2, 0, 0], [0, 0, 0, 0], [0, 0, 0, 0], [0, 0, 0, 0]])
    assert g.move("left")
    assert g.board[0][0] == 4 and g.score == 4


def test_move_right_up_down():
    g = make_game([[2, 2, 0, 0], [0, 0, 0, 0], [0, 0, 0, 0], [0, 0, 0, 0]])
    assert g.move("right")
    assert g.board[0][3] == 4

    g = make_game([[2, 0, 0, 0], [2, 0, 0, 0], [0, 0, 0, 0], [0, 0, 0, 0]])
    assert g.move("up")
    assert g.board[0][0] == 4

    g = make_game([[2, 0, 0, 0], [2, 0, 0, 0], [0, 0, 0, 0], [0, 0, 0, 0]])
    assert g.move("down")
    assert g.board[3][0] == 4


def test_invalid_move_does_not_spawn():
    board = [[2, 4, 8, 16], [32, 64, 128, 256], [512, 1024, 2, 4], [8, 16, 32, 64]]
    g = make_game(board)
    assert not g.move("left")
    assert g.board == board  # unchanged, no new tile


def test_new_tile_only_after_successful_move():
    g = make_game([[2, 0, 0, 0], [0, 0, 0, 0], [0, 0, 0, 0], [0, 0, 0, 0]])
    count = sum(v != 0 for row in g.board for v in row)
    assert g.move("right")
    after = sum(v != 0 for row in g.board for v in row)
    assert after == count + 1  # exactly one spawn


def test_no_merge_of_unequal_tiles():
    g = make_game([[2, 4, 0, 0], [0, 0, 0, 0], [0, 0, 0, 0], [0, 0, 0, 0]])
    assert g.move("left") is False  # already compacted, no merge possible


def test_win_detection_and_continue():
    g = make_game([[1024, 1024, 0, 0], [0, 0, 0, 0], [0, 0, 0, 0], [0, 0, 0, 0]], target=2048)
    assert g.move("left")
    assert g.won and g.board[0][0] == 2048
    assert not g.move("right")  # input blocked until the player continues
    g.continue_after_win()
    assert g.move("right")


def test_game_over_detection():
    # Full board, checkerboard: no empties and no equal neighbours.
    board = [[2, 4, 2, 4], [4, 2, 4, 2], [2, 4, 2, 4], [4, 2, 4, 2]]
    g = make_game(board)
    assert not g.has_moves()
    assert not g.move("left")


def test_game_over_after_last_merge_fills_board():
    # One merge leaves a single empty, which the spawn fills; the
    # resulting board has no equal neighbours and no empty cells.
    board = [[2, 2, 8, 16], [32, 64, 128, 256], [512, 1024, 2, 4], [8, 16, 32, 64]]
    g = make_game(board)
    assert g.move("left")
    assert g.board[0] == [4, 8, 16, g.board[0][3]]
    assert g.board[0][3] in (2, 4)
    assert g.over


def test_undo_restores_board_and_score():
    g = make_game([[2, 2, 0, 0], [0, 0, 0, 0], [0, 0, 0, 0], [0, 0, 0, 0]])
    assert g.move("left")
    assert g.score == 4
    assert g.undo()
    assert g.board == [[2, 2, 0, 0], [0, 0, 0, 0], [0, 0, 0, 0], [0, 0, 0, 0]]
    assert g.score == 0
    assert not g.undo()  # single-step undo


def test_undo_disabled_by_setting():
    g = make_game([[2, 2, 0, 0], [0, 0, 0, 0], [0, 0, 0, 0], [0, 0, 0, 0]], undo_enabled=False)
    g.move("left")
    assert not g.undo()


def test_undo_does_not_touch_best_score():
    g = make_game([[2, 2, 0, 0], [0, 0, 0, 0], [0, 0, 0, 0], [0, 0, 0, 0]])
    g.best_score = 100
    g.move("left")
    g.undo()
    assert g.best_score == 100


def test_restart_and_new_game():
    g = make_game()
    g.move("left")
    g.restart()
    assert g.score == 0 and g.empty_cells == 16 - 2 and not g.over


@pytest.mark.parametrize("size", [3, 4, 5])
def test_board_sizes(size):
    g = make_game(size=size)
    assert len(g.board) == size and all(len(row) == size for row in g.board)
    assert sum(v != 0 for row in g.board for v in row) == 2
    g.move("left")  # valid on every size


@pytest.mark.parametrize("target", [512, 1024, 2048, 4096])
def test_target_variants(target):
    g = make_game([[target // 2, target // 2, 0, 0], [0, 0, 0, 0], [0, 0, 0, 0], [0, 0, 0, 0]],
                  target=target)
    assert g.move("left")
    assert g.won


def test_starting_tile_probabilities():
    # Probability 0 -> every new tile is a 2.
    g2 = make_game(four_probability=0.0)
    assert all(v in (0, 2) for row in g2.board for v in row)
    # Probability 0.5 -> both values appear across many seeded games.
    values = set()
    for _ in range(30):
        g = make_game(four_probability=0.5)
        values.update(v for row in g.board for v in row if v)
    assert {2, 4} <= values


def test_invalid_config_rejected():
    with pytest.raises(ValueError):
        Game2048Config(size=6)
    with pytest.raises(ValueError):
        Game2048Config(target=100)
    with pytest.raises(ValueError):
        Game2048Config(four_probability=0.9)


def test_can_move_matches_move():
    g = make_game([[2, 2, 0, 0], [0, 0, 0, 0], [0, 0, 0, 0], [0, 0, 0, 0]])
    assert g.can_move("left")
    assert not g.can_move("up")  # nothing can move up in this board
