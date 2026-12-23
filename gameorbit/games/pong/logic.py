"""Pure Pong logic — no pygame import, fully unit-testable.

Fixed-court physics with substepping so a fast ball can never tunnel
through a paddle. The renderer owns pixels; this module owns
positions, velocities, scoring, serves, and the AI controller.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass, field

PaddleInput = int  # -1 (up), 0 (idle), 1 (down)


@dataclass
class PongConfig:
    court_width: int = 800
    court_height: int = 480
    paddle_width: int = 12
    paddle_height: int = 100
    paddle_speed: float = 520.0
    ball_radius: int = 10
    base_speed: float = 320.0
    speed_step: float = 18.0
    max_speed: float = 720.0
    win_score: int = 5
    mode: str = "2player"  # "2player" | "vs_ai"
    ai_difficulty: str = "medium"
    ai_side: str = "right"  # "left" | "right"

    def __post_init__(self) -> None:
        if not (400 <= self.court_width <= 2000 and 300 <= self.court_height <= 1200):
            raise ValueError("court dimensions out of range")
        if not (8 <= self.paddle_width <= 20 and 60 <= self.paddle_height <= 160):
            raise ValueError("paddle dimensions out of range")
        if not (6 <= self.ball_radius <= 16):
            raise ValueError("ball_radius must be 6..16")
        if not (200 <= self.base_speed <= 600):
            raise ValueError("base_speed must be 200..600")
        if not (3 <= self.win_score <= 11):
            raise ValueError("win_score must be 3..11")
        if self.mode not in {"2player", "vs_ai"}:
            raise ValueError("mode must be '2player' or 'vs_ai'")
        if self.ai_difficulty not in {"easy", "medium", "hard"}:
            raise ValueError("ai_difficulty must be easy/medium/hard")
        if self.ai_side not in {"left", "right"}:
            raise ValueError("ai_side must be 'left' or 'right'")


@dataclass
class Paddle:
    x: float
    y: float  # top edge
    width: int
    height: int
    speed: float = 520.0

    @property
    def center(self) -> float:
        return self.y + self.height / 2

    def move(self, direction: PaddleInput, dt: float, court_height: int) -> None:
        if direction not in (-1, 0, 1):
            direction = 0
        self.y += direction * self.speed * dt
        self.y = max(0.0, min(court_height - self.height, self.y))

    def reset(self, court_height: int) -> None:
        self.y = (court_height - self.height) / 2


@dataclass
class Ball:
    x: float
    y: float
    vx: float
    vy: float
    radius: int = 10

    @property
    def speed(self) -> float:
        return math.hypot(self.vx, self.vy)

    def reset(self, cx: float, cy: float, direction: int = 1) -> None:
        self.x, self.y = cx, cy
        self.vx, self.vy = direction * 0.0, 0.0

    def launch(self, direction: int, base_speed: float, angle: float = 0.0) -> None:
        self.vx = direction * base_speed * math.cos(angle)
        self.vy = base_speed * math.sin(angle)


@dataclass
class PongGame:
    config: PongConfig = field(default_factory=PongConfig)
    state: str = "serving"  # serving | playing | paused | game_over
    left: Paddle = field(init=False)
    right: Paddle = field(init=False)
    ball: Ball = field(init=False)
    scores: dict[str, int] = field(default_factory=lambda: {"left": 0, "right": 0})
    winner: str | None = None
    rally_hits: int = 0

    def __post_init__(self) -> None:
        self.left = Paddle(16, 0, self.config.paddle_width, self.config.paddle_height, self.config.paddle_speed)
        self.right = Paddle(self.config.court_width - 16 - self.config.paddle_width, 0,
                            self.config.paddle_width, self.config.paddle_height, self.config.paddle_speed)
        self.ball = Ball(self.config.court_width / 2, self.config.court_height / 2, 0, 0, self.config.ball_radius)
        self.reset_positions()

    # -- setup ----------------------------------------------------------
    def reset_positions(self) -> None:
        self.left.reset(self.config.court_height)
        self.right.reset(self.config.court_height)
        self.ball.reset(self.config.court_width / 2, self.config.court_height / 2)
        self.rally_hits = 0

    def serve(self, direction: int = 1, angle: float = 0.15) -> None:
        if self.state not in {"serving", "game_over"} and self.state != "paused":
            return
        self.reset_positions()
        self.state = "playing"
        self.ball.launch(direction, self.config.base_speed, angle)

    def restart(self) -> None:
        self.scores = {"left": 0, "right": 0}
        self.winner = None
        self.state = "serving"
        self.reset_positions()

    def pause(self) -> None:
        if self.state == "playing":
            self.state = "paused"

    def resume(self) -> None:
        if self.state == "paused":
            self.state = "playing"

    def toggle_pause(self) -> None:
        if self.state == "playing":
            self.pause()
        elif self.state == "paused":
            self.resume()

    # -- simulation ------------------------------------------------------
    def update(self, dt: float, left_input: PaddleInput = 0, right_input: PaddleInput = 0) -> list[str]:
        """Advance one frame. Returns event names ('wall', 'paddle', 'score')."""
        if self.state != "playing":
            return []
        events: list[str] = []
        self.left.move(left_input, dt, self.config.court_height)
        self.right.move(right_input, dt, self.config.court_height)
        # Substep so the ball moves at most ~its radius per step.
        steps = max(1, int(math.ceil(self.ball.speed * dt / max(1, self.ball.radius))))
        sub_dt = dt / steps
        for _ in range(steps):
            self._step_ball(sub_dt, events)
            if self.state != "playing":
                break
        return events

    def _step_ball(self, dt: float, events: list[str]) -> None:
        cfg = self.config
        self.ball.x += self.ball.vx * dt
        self.ball.y += self.ball.vy * dt
        r = self.ball.radius
        if self.ball.y - r < 0:
            self.ball.y = r
            self.ball.vy = abs(self.ball.vy)
            events.append("wall")
        elif self.ball.y + r > cfg.court_height:
            self.ball.y = cfg.court_height - r
            self.ball.vy = -abs(self.ball.vy)
            events.append("wall")
        self._check_paddle(self.left, events)
        self._check_paddle(self.right, events)
        if self.ball.x + r < 0:
            self._score("right")
        elif self.ball.x - r > cfg.court_width:
            self._score("left")

    def _check_paddle(self, paddle: Paddle, events: list[str]) -> None:
        ball = self.ball
        # Ball must be travelling towards this paddle and overlapping it.
        if paddle is self.left and ball.vx >= 0:
            return
        if paddle is self.right and ball.vx <= 0:
            return
        if not (paddle.x - ball.radius < ball.x < paddle.x + paddle.width + ball.radius):
            return
        if not (paddle.y - ball.radius < ball.y < paddle.y + paddle.height + ball.radius):
            return
        offset = max(-1.0, min(1.0, (ball.y - paddle.center) / (paddle.height / 2)))
        speed = min(self.config.max_speed, ball.speed + self.config.speed_step)
        angle = offset * math.radians(55)
        direction = 1 if paddle is self.left else -1
        ball.vx = direction * speed * math.cos(angle)
        ball.vy = speed * math.sin(angle)
        ball.x = paddle.x + paddle.width + ball.radius if paddle is self.left else paddle.x - ball.radius
        self.rally_hits += 1
        events.append("paddle")

    def _score(self, scorer: str) -> None:
        self.scores[scorer] += 1
        if self.scores[scorer] >= self.config.win_score:
            self.winner = scorer
            self.state = "game_over"
        else:
            self.state = "serving"
            self.reset_positions()

    # -- AI -------------------------------------------------------------
    def predict_intercept(self, paddle: Paddle) -> float:
        """Where the ball will be when it reaches ``paddle`` (wall bounces unfolded)."""
        ball = self.ball
        if ball.vx == 0:
            return ball.y
        target_x = paddle.x + paddle.width if paddle is self.left else paddle.x
        if (paddle is self.left and ball.vx > 0) or (paddle is self.right and ball.vx < 0):
            return ball.y  # ball moving away; drift to centre instead
        t = (target_x - ball.x) / ball.vx
        if t < 0:
            return ball.y
        y = ball.y + ball.vy * t
        span = 2 * (self.config.court_height - 2 * ball.radius)
        y = (y - ball.radius) % span
        if y > self.config.court_height - 2 * ball.radius:
            y = span - y
        return y + ball.radius


# Difficulty profiles: paddle speed, aim error (px), re-think interval (s).
AI_PROFILES = {
    "easy": {"speed": 260.0, "error": 60.0, "interval": 0.25},
    "medium": {"speed": 430.0, "error": 25.0, "interval": 0.12},
    "hard": {"speed": 620.0, "error": 6.0, "interval": 0.05},
}


class AiController:
    """Drives one paddle from ball position/trajectory, per difficulty."""

    def __init__(self, difficulty: str = "medium", rng: random.Random | None = None) -> None:
        if difficulty not in AI_PROFILES:
            raise ValueError(f"unknown AI difficulty {difficulty!r}")
        self.difficulty = difficulty
        self.rng = rng or random.Random()
        self._next_think = 0.0
        self._target: float | None = None
        self._error = 0.0

    def input(self, game: PongGame, paddle: Paddle, now: float) -> PaddleInput:
        profile = AI_PROFILES[self.difficulty]
        if now >= self._next_think:
            self._next_think = now + profile["interval"]
            self._error = self.rng.uniform(-profile["error"], profile["error"])
            self._target = game.predict_intercept(paddle) + self._error
        if self._target is None:
            return 0
        # Cap AI travel speed so it is challenging but beatable.
        paddle.speed = profile["speed"]
        if paddle.center < self._target - 4:
            return 1
        if paddle.center > self._target + 4:
            return -1
        return 0
