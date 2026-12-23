import random

import pytest

from gameorbit.games.pong.logic import (
    AiController, PongConfig, PongGame,
)


def make_game(**cfg) -> PongGame:
    defaults = dict(court_width=800, court_height=480)
    defaults.update(cfg)
    return PongGame(PongConfig(**defaults))


def test_ball_moves_and_paddle_moves():
    g = make_game()
    g.serve(1)
    x0, y0 = g.ball.x, g.ball.y
    g.update(0.1, left_input=1, right_input=-1)
    assert g.ball.x != x0  # ball travels
    assert g.left.y > 190.0 and g.right.y < 190.0  # paddles moved


def test_paddle_clamped_to_court():
    g = make_game()
    g.left.y = 0.0
    g.update(1.0, left_input=-1)
    assert g.left.y == 0.0
    g.right.y = 480 - 100
    g.update(1.0, right_input=1)
    assert g.right.y == 480 - 100


def test_wall_collision_bounces():
    g = make_game()
    g.serve(1)
    g.ball.y = 5.0
    g.ball.vy = -500.0
    events = g.update(0.05)
    assert "wall" in events
    assert g.ball.vy > 0 and g.ball.y >= g.ball.radius


def test_paddle_collision_reflects_and_speeds_up():
    g = make_game()
    g.serve(1)
    speed_before = g.ball.speed
    # Place ball just in front of the left paddle, travelling left.
    g.ball.x = g.left.x + g.left.width + 5
    g.ball.y = g.left.center
    g.ball.vx, g.ball.vy = -400.0, 0.0
    events = g.update(0.05, left_input=0)
    assert "paddle" in events
    assert g.ball.vx > 0  # reflected rightwards
    assert g.ball.speed > speed_before  # speed progression


def test_paddle_miss_scores_for_opponent():
    g = make_game()
    g.serve(1)
    g.ball.x = 5.0
    g.ball.vx, g.ball.vy = -400.0, 0.0
    g.left.y = 0.0  # paddle far from the ball
    g.ball.y = 400.0
    g.update(0.05)
    assert g.scores == {"left": 0, "right": 1}
    assert g.state == "serving"


def test_win_condition_and_game_over():
    g = make_game(win_score=3)
    for _ in range(3):
        g.serve(1)
        g.ball.x = 5.0
        g.ball.vx, g.ball.vy = -400.0, 0.0
        g.left.y = 0.0
        g.ball.y = 400.0
        g.update(0.05)
    assert g.scores["right"] == 3 and g.winner == "right" and g.state == "game_over"


def test_serve_and_restart():
    g = make_game()
    assert g.state == "serving"
    g.serve(-1)
    assert g.state == "playing" and g.ball.vx < 0
    g.scores["left"] = 2
    g.restart()
    assert g.scores == {"left": 0, "right": 0} and g.state == "serving"
    assert g.ball.vx == 0


def test_pause_freezes_ball():
    g = make_game()
    g.serve(1)
    g.pause()
    x0 = g.ball.x
    assert g.update(0.1) == [] and g.ball.x == x0
    g.resume()
    assert g.state == "playing"


def test_speed_progression_capped():
    g = make_game(base_speed=320, speed_step=50, max_speed=400)
    g.serve(1)
    for _ in range(6):
        g.ball.x = g.left.x + g.left.width + 5
        g.ball.y = g.left.center
        g.ball.vx, g.ball.vy = -400.0, 0.0
        g.update(0.05)
    assert g.ball.speed <= 400.0


def test_predict_intercept_accounts_for_walls():
    g = make_game()
    g.serve(1)
    # Ball heading right and up steeply; intercept must stay inside the court.
    g.ball.x, g.ball.y, g.ball.vx, g.ball.vy = 100.0, 100.0, 300.0, -400.0
    y = g.predict_intercept(g.right)
    assert 10 <= y <= 480 - 10
    # Ball moving away: falls back to current ball y.
    assert g.predict_intercept(g.left) == g.ball.y


@pytest.mark.parametrize("difficulty", ["easy", "medium", "hard"])
def test_ai_moves_toward_ball(difficulty):
    g = make_game()
    g.serve(1)
    ai = AiController(difficulty, rng=random.Random(7))
    # Ball heading to the right paddle from above its centre.
    g.ball.x, g.ball.y, g.ball.vx, g.ball.vy = 700.0, 60.0, 300.0, 0.0
    inputs = [ai.input(g, g.right, now) for now in (0.0, 0.3, 0.6)]
    assert -1 in inputs  # moves up toward the ball at y=60
    g.update(0.2, right_input=-1)
    assert g.right.y < 190.0


def test_ai_difficulties_speed_ordering():
    g = make_game()
    g.ball.x, g.ball.y, g.ball.vx, g.ball.vy = 700.0, 40.0, 300.0, 0.0
    speeds = {}
    for difficulty in ("easy", "medium", "hard"):
        ai = AiController(difficulty, rng=random.Random(1))
        ai.input(g, g.right, 0.0)
        speeds[difficulty] = g.right.speed
    assert speeds["easy"] < speeds["medium"] < speeds["hard"]


def test_hard_ai_returns_ball():
    """Hard AI should save most straight shots from the centre."""
    g = make_game()
    g.serve(1)
    ai = AiController("hard", rng=random.Random(42))
    for step in range(200):
        if g.state == "serving":
            g.serve(1)
        elif g.state == "game_over":
            break
        right = ai.input(g, g.right, step * 0.016)
        g.update(0.016, left_input=0, right_input=right)
    assert g.scores["left"] == 0  # human side never scored


def test_invalid_config_rejected():
    with pytest.raises(ValueError):
        PongConfig(win_score=2)
    with pytest.raises(ValueError):
        PongConfig(ball_radius=30)
    with pytest.raises(ValueError):
        PongConfig(ai_difficulty="impossible")
