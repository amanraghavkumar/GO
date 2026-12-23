import random

import pytest

from gameorbit.games.snake.logic import (
    DOWN, LEFT, RIGHT, UP, SnakeConfig, SnakeGame, State, config_from_settings,
)


def make_game(**cfg) -> SnakeGame:
    return SnakeGame(SnakeConfig(**cfg), rng=random.Random(42))


def test_initial_state():
    g = make_game()
    assert g.state == State.READY
    assert g.length == 3
    assert g.snake[0] == (12, 12)
    assert g.food is not None and g.food not in g.snake


def test_movement_and_direction_change():
    g = make_game()
    g.start()
    assert g.step() and g.head == (13, 12)
    assert g.set_direction(DOWN)
    assert g.step() and g.head == (13, 13)


def test_reversal_rejected():
    g = make_game()
    assert not g.set_direction(LEFT)  # moving RIGHT initially
    g.start()
    assert not g.set_direction(LEFT)


def test_food_collection_grows_and_scores():
    g = make_game()
    g.start()
    g.food = (13, 12)  # directly ahead
    assert g.step()
    assert g.score == 10 and g.foods_eaten == 1 and g.length == 4
    assert g.food is not None and g.food not in g.snake


def test_wall_collision_ends_game():
    g = make_game(cols=10, rows=10, starting_length=3)
    g.snake = [(9, 5), (8, 5), (7, 5)]  # head at right wall
    g.direction = RIGHT
    g.start()
    assert not g.step()
    assert g.state == State.GAME_OVER


def test_wall_wrap_mode_teleports():
    g = make_game(cols=10, rows=10, starting_length=3, wall_mode="wrap")
    g.snake = [(9, 5), (8, 5), (7, 5)]
    g.direction = RIGHT
    g.start()
    assert g.step()
    assert g.head == (0, 5) and g.state == State.PLAYING


def test_self_collision_ends_game():
    g = make_game()
    g.snake = [(5, 5), (5, 6), (6, 6), (6, 5)]
    g.direction = DOWN
    g.start()
    assert not g.step()  # moves into its own neck/body
    assert g.state == State.GAME_OVER


def test_pause_resume():
    g = make_game()
    g.start()
    g.pause()
    assert g.state == State.PAUSED
    head = g.head
    assert g.step() is False and g.head == head  # frozen while paused
    g.resume()
    assert g.state == State.PLAYING


def test_restart_resets_score_and_length():
    g = make_game()
    g.start()
    g.food = (13, 12)
    g.step()
    assert g.score == 10
    g.reset()
    assert g.score == 0 and g.length == 3 and g.state == State.READY


def test_difficulty_affects_speed():
    assert SnakeConfig(difficulty="easy").effective_speed == pytest.approx(5.6)
    assert SnakeConfig(difficulty="hard").effective_speed == pytest.approx(11.2)
    assert SnakeConfig(difficulty="normal").effective_speed == pytest.approx(8.0)


def test_invalid_config_rejected():
    with pytest.raises(ValueError):
        SnakeConfig(cols=5)
    with pytest.raises(ValueError):
        SnakeConfig(difficulty="impossible")


def test_config_from_settings():
    cfg = config_from_settings({"board_width": 20, "board_height": 15, "speed": 12,
                               "difficulty": "hard", "wall_mode": "wrap",
                               "starting_length": 5, "food_mode": "bonus"})
    assert (cfg.cols, cfg.rows, cfg.speed) == (20, 15, 12)
    assert cfg.wall_mode == "wrap" and cfg.starting_length == 5


def test_bonus_food_spawns_in_bonus_mode():
    g = make_game(food_mode="bonus")
    g.foods_eaten = 4
    g._maybe_spawn_bonus()
    assert g.bonus_food is not None and g.bonus_ttl == 50
    # Non-bonus mode never spawns it.
    plain = make_game(food_mode="single")
    plain.foods_eaten = 4
    plain._maybe_spawn_bonus()
    assert plain.bonus_food is None


def test_speed_starts_gentle_and_ramps_with_food():
    """Snake opens slow and speeds up as it grows (regression: was constant)."""
    from gameorbit.games.snake.logic import (
        MAX_SPEED_FACTOR,
        START_SPEED_FACTOR,
        SnakeGame,
    )

    game = SnakeGame()
    top = game.config.effective_speed
    assert game.current_speed == pytest.approx(top * START_SPEED_FACTOR)
    assert game.current_speed < top, "match must not open at full speed"

    game.foods_eaten = 5
    assert game.current_speed > top * START_SPEED_FACTOR
    game.foods_eaten = 15
    assert game.current_speed == pytest.approx(top)  # reaches configured speed
    game.foods_eaten = 500
    assert game.current_speed == pytest.approx(top * MAX_SPEED_FACTOR)  # capped


def test_speed_ramp_is_monotonic_and_resets():
    from gameorbit.games.snake.logic import SnakeGame

    game = SnakeGame()
    speeds = []
    for eaten in range(0, 20):
        game.foods_eaten = eaten
        speeds.append(game.current_speed)
    assert speeds == sorted(speeds), "speed must never decrease as food is eaten"

    game.foods_eaten = 12
    game.reset()
    assert game.foods_eaten == 0
    assert game.current_speed == pytest.approx(game.config.start_speed)


def test_speed_ramp_respects_difficulty():
    from gameorbit.games.snake.logic import SnakeConfig, START_SPEED_FACTOR

    easy = SnakeConfig(difficulty="easy")
    hard = SnakeConfig(difficulty="hard")
    assert easy.start_speed == pytest.approx(8.0 * 0.7 * START_SPEED_FACTOR)
    assert hard.start_speed == pytest.approx(8.0 * 1.4 * START_SPEED_FACTOR)
    assert easy.start_speed < hard.start_speed
