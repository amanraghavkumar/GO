import random

import pytest

from gameorbit.games.flappybird.logic import FlappyConfig, FlappyGame, Pipe


def make_game(**cfg) -> FlappyGame:
    defaults = dict(width=400, height=640, ground_height=80)
    defaults.update(cfg)
    return FlappyGame(FlappyConfig(**defaults))


def test_gravity_accelerates_fall():
    g = make_game()
    g.flap()  # starts playing, vy = -420
    g.update(0.1)
    assert g.velocity > -420  # gravity pulled velocity back up
    assert g.velocity == pytest.approx(-420 + 1200 * 0.1)


def test_flap_impulse_and_terminal_velocity():
    g = make_game()
    g.flap()
    assert g.velocity == -420.0
    for _ in range(30):
        g.update(0.1)
    assert g.velocity <= 900.0  # never exceeds max fall speed
    assert g.velocity == 900.0


def test_vertical_movement_and_ceiling_clamp():
    g = make_game()
    g.flap()
    g.bird_y = 17.0
    g.velocity = -500.0
    g.update(0.016)
    assert g.bird_y >= g.config.bird_radius  # clamped, not dead
    assert g.state == "playing"


def test_ground_collision_ends_game():
    g = make_game()
    g.flap()
    g.bird_y = 640 - 80 - 5  # just above the ground
    g.velocity = 500.0
    events = g.update(0.1)
    assert g.state == "game_over" and "hit" in events


def test_pipe_collision_ends_game():
    g = make_game()
    g.flap()
    # Bird sits at the pipe's x with the gap far above.
    g.pipes = [Pipe(x=g.config.bird_x, gap_center=100.0)]
    events = g.update(0.001)
    assert g.state == "game_over" and "hit" in events


def test_pipe_generation_is_fair():
    g = make_game()
    for _ in range(50):
        x = g.pipes[-1].x + g.config.pipe_spacing
        g._spawn_pipe(x)
    gap = g.config.effective_gap
    for pipe in g.pipes:
        assert gap / 2 + 24 <= pipe.gap_center <= 640 - 80 - gap / 2 - 24
    centers = [p.gap_center for p in g.pipes]
    for a, b in zip(centers, centers[1:]):
        assert abs(a - b) <= 640 * 0.45 + 1  # reachable jump


def test_pipes_move_and_spacing_maintained():
    g = make_game()
    g.flap()
    x0 = g.pipes[0].x
    g.update(0.1)
    assert g.pipes[0].x < x0
    xs = [p.x for p in g.pipes]
    assert all(b - a == pytest.approx(g.config.pipe_spacing) for a, b in zip(xs, xs[1:]))


def test_score_when_passing_pipe():
    g = make_game()
    g.flap()
    g.pipes = [Pipe(x=g.config.bird_x - g.config.pipe_width + 10, gap_center=g.bird_y)]
    events = g.update(0.1)
    assert g.score == 1 and "score" in events
    assert g.pipes[0].scored
    assert g.update(0.1) == [] or "score" not in g.update(0.1)  # not double-counted


def test_restart_and_pause_resume():
    g = make_game()
    g.flap()
    g.pause()
    y0 = g.bird_y
    assert g.update(0.1) == [] and g.bird_y == y0
    g.resume()
    assert g.state == "playing"
    g.restart()
    assert g.state == "ready" and g.score == 0 and g.pipes and len(g.pipes) == 1


def test_difficulty_affects_gap_and_speed():
    easy = make_game(difficulty="easy")
    medium = make_game(difficulty="medium")
    hard = make_game(difficulty="hard")
    assert easy.config.effective_gap > medium.config.effective_gap > hard.config.effective_gap
    assert easy.config.base_speed < medium.config.base_speed < hard.config.base_speed


def test_speed_progression():
    g = make_game()
    assert g.config.speed_at(0) < g.config.speed_at(10)
    assert g.config.speed_at(1000) == g.config.base_speed + 40  # capped


def test_best_score_updates_only_when_exceeded():
    g = make_game()
    g.best_score = 5
    g.score = 3
    g.state = "playing"
    g.bird_y = 640 - 80 - 2  # force ground hit
    g.velocity = 600
    g.update(0.1)
    assert g.state == "game_over" and g.best_score == 5 and not g.new_best
    g.restart()
    g.best_score = 5
    g.score = 9
    g.state = "playing"
    g.bird_y = 640 - 80 - 2
    g.velocity = 600
    g.update(0.1)
    assert g.best_score == 9 and g.new_best
    g.restart()
    assert g.best_score == 9  # restart never resets the best


def test_impossible_configurations_rejected():
    with pytest.raises(ValueError):
        FlappyConfig(pipe_gap=60, bird_radius=20)  # gap smaller than bird
    with pytest.raises(ValueError):
        FlappyConfig(pipe_spacing=120, pipe_width=72)  # spacing too tight
    with pytest.raises(ValueError):
        FlappyConfig(gravity=10)
    with pytest.raises(ValueError):
        FlappyConfig(difficulty="impossible")
