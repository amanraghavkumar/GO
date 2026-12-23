"""Pure Snake game logic — no pygame import, fully unit-testable.

The renderer (``game.py``) owns pixels; this module owns state:
snake position, direction, food, score, collisions, pause/restart.
"""

from __future__ import annotations

import random
from dataclasses import dataclass
from enum import Enum
from typing import Iterable

UP, DOWN, LEFT, RIGHT = (0, -1), (0, 1), (-1, 0), (1, 0)
DIRECTIONS = {UP, DOWN, LEFT, RIGHT}
_OPPOSITES = {UP: DOWN, DOWN: UP, LEFT: RIGHT, RIGHT: LEFT}


class State(str, Enum):
    READY = "ready"
    PLAYING = "playing"
    PAUSED = "paused"
    GAME_OVER = "game_over"


DIFFICULTY_SPEED_MULT = {"easy": 0.7, "normal": 1.0, "hard": 1.4}
FOOD_POINTS = 10
BONUS_POINTS = 25

# Speed ramp. The configured "speed" is the *top* speed, not the starting
# speed: a match opens gently (START_SPEED_FACTOR of the configured speed) and
# gets faster with every food eaten, up to MAX_SPEED_FACTOR of it.
START_SPEED_FACTOR = 0.55
SPEED_GAIN_PER_FOOD = 0.03
MAX_SPEED_FACTOR = 1.6


@dataclass(frozen=True)
class SnakeConfig:
    cols: int = 24
    rows: int = 24
    speed: float = 8.0  # cells per second at difficulty "normal"
    difficulty: str = "normal"
    wall_mode: str = "walls"  # "walls" (die) | "wrap"
    starting_length: int = 3
    food_mode: str = "single"  # "single" | "bonus"

    def __post_init__(self) -> None:
        if not (10 <= self.cols <= 40 and 10 <= self.rows <= 40):
            raise ValueError("board must be 10..40 cells per side")
        if not (1.0 <= self.speed <= 30.0):
            raise ValueError("speed must be 1..30 cells/sec")
        if self.difficulty not in DIFFICULTY_SPEED_MULT:
            raise ValueError(f"unknown difficulty {self.difficulty!r}")
        if self.wall_mode not in {"walls", "wrap"}:
            raise ValueError("wall_mode must be 'walls' or 'wrap'")
        if not (3 <= self.starting_length <= 10):
            raise ValueError("starting_length must be 3..10")
        if self.food_mode not in {"single", "bonus"}:
            raise ValueError("food_mode must be 'single' or 'bonus'")

    @property
    def effective_speed(self) -> float:
        """Top speed for this difficulty (cells/sec)."""
        return self.speed * DIFFICULTY_SPEED_MULT[self.difficulty]

    @property
    def start_speed(self) -> float:
        """Speed on the first move (cells/sec) — deliberately gentle."""
        return self.effective_speed * START_SPEED_FACTOR

    def ramped_speed(self, foods_eaten: int) -> float:
        """Speed after eating ``foods_eaten`` foods, capped at MAX_SPEED_FACTOR."""
        factor = START_SPEED_FACTOR + max(0, foods_eaten) * SPEED_GAIN_PER_FOOD
        return self.effective_speed * min(MAX_SPEED_FACTOR, factor)


def config_from_settings(settings: dict) -> SnakeConfig:
    """Build a SnakeConfig from dashboard settings (validated upstream)."""
    return SnakeConfig(
        cols=int(settings.get("board_width", 24)),
        rows=int(settings.get("board_height", 24)),
        speed=float(settings.get("speed", 8)),
        difficulty=str(settings.get("difficulty", "normal")),
        wall_mode=str(settings.get("wall_mode", "walls")),
        starting_length=int(settings.get("starting_length", 3)),
        food_mode=str(settings.get("food_mode", "single")),
    )


class SnakeGame:
    def __init__(self, config: SnakeConfig | None = None, rng: random.Random | None = None) -> None:
        self.config = config or SnakeConfig()
        self.rng = rng or random.Random()
        self.state = State.READY
        self.score = 0
        self.foods_eaten = 0
        self.snake: list[tuple[int, int]] = []
        self.direction: tuple[int, int] = RIGHT
        self.food: tuple[int, int] | None = None
        self.bonus_food: tuple[int, int] | None = None
        self.bonus_ttl = 0
        self._pending: list[tuple[int, int]] = []
        self.reset()

    # -- setup ----------------------------------------------------------
    @property
    def speed_factor(self) -> float:
        """Multiplier applied to the top speed, based on food eaten."""
        return min(
            MAX_SPEED_FACTOR,
            START_SPEED_FACTOR + self.foods_eaten * SPEED_GAIN_PER_FOOD,
        )

    @property
    def current_speed(self) -> float:
        """Live speed in cells/sec — starts slow, ramps up as the snake grows."""
        return self.config.ramped_speed(self.foods_eaten)

    def reset(self, config: SnakeConfig | None = None) -> None:
        if config is not None:
            self.config = config
        cy = self.config.rows // 2
        hx = self.config.cols // 2
        self.snake = [(hx - i, cy) for i in range(self.config.starting_length)]
        self.direction = RIGHT
        self._pending = []
        self.score = 0
        self.foods_eaten = 0
        self.bonus_food = None
        self.bonus_ttl = 0
        self.state = State.READY
        self._spawn_food()

    def start(self) -> None:
        if self.state in {State.READY, State.GAME_OVER}:
            self.state = State.PLAYING

    def pause(self) -> None:
        if self.state == State.PLAYING:
            self.state = State.PAUSED

    def resume(self) -> None:
        if self.state == State.PAUSED:
            self.state = State.PLAYING

    def toggle_pause(self) -> None:
        if self.state == State.PLAYING:
            self.pause()
        elif self.state == State.PAUSED:
            self.resume()

    # -- input ----------------------------------------------------------
    def set_direction(self, new_dir: tuple[int, int]) -> bool:
        """Queue a turn. Reversals and duplicates are rejected."""
        if new_dir not in DIRECTIONS:
            return False
        reference = self._pending[-1] if self._pending else self.direction
        if new_dir == reference or new_dir == _OPPOSITES[reference]:
            return False
        if len(self._pending) < 3:
            self._pending.append(new_dir)
            return True
        return False

    # -- core loop ------------------------------------------------------
    def step(self) -> bool:
        """Advance one cell. Returns True if the game is still alive."""
        if self.state != State.PLAYING:
            return self.state == State.PLAYING
        if self._pending:
            self.direction = self._pending.pop(0)
        head_x, head_y = self.snake[0]
        dx, dy = self.direction
        new_head = (head_x + dx, head_y + dy)

        if self.config.wall_mode == "wrap":
            new_head = (new_head[0] % self.config.cols, new_head[1] % self.config.rows)
        elif not (0 <= new_head[0] < self.config.cols and 0 <= new_head[1] < self.config.rows):
            self.state = State.GAME_OVER
            return False

        eating_food = new_head == self.food
        eating_bonus = new_head == self.bonus_food and self.bonus_ttl > 0
        body_to_check = self.snake if (eating_food or eating_bonus) else self.snake[:-1]
        if new_head in body_to_check:
            self.state = State.GAME_OVER
            return False

        self.snake.insert(0, new_head)
        if eating_food:
            self.score += FOOD_POINTS
            self.foods_eaten += 1
            self._spawn_food()
        elif eating_bonus:
            self.score += BONUS_POINTS
            self.bonus_food = None
            self.bonus_ttl = 0
        else:
            self.snake.pop()
        if self.bonus_ttl > 0:
            self.bonus_ttl -= 1
            if self.bonus_ttl == 0:
                self.bonus_food = None
        self._maybe_spawn_bonus()
        return True

    def _empty_cells(self) -> list[tuple[int, int]]:
        taken = set(self.snake)
        if self.food:
            taken.add(self.food)
        if self.bonus_food:
            taken.add(self.bonus_food)
        return [(x, y) for y in range(self.config.rows) for x in range(self.config.cols) if (x, y) not in taken]

    def _spawn_food(self) -> None:
        empty = self._empty_cells()
        self.food = self.rng.choice(empty) if empty else None

    def _maybe_spawn_bonus(self) -> None:
        if self.config.food_mode != "bonus" or self.bonus_food is not None:
            return
        if self.foods_eaten and self.foods_eaten % 4 == 0:
            empty = self._empty_cells()
            if empty:
                self.bonus_food = self.rng.choice(empty)
                self.bonus_ttl = 50  # ticks

    # -- helpers for tests / renderer -----------------------------------
    @property
    def head(self) -> tuple[int, int]:
        return self.snake[0]

    @property
    def length(self) -> int:
        return len(self.snake)
