"""Pure Flappy Bird logic — no pygame import, fully unit-testable.

Bird physics (gravity, flap impulse, terminal velocity), pipe
generation with fairness guarantees (gap centres are bounded and
consecutive gaps never jump implausibly), circle-vs-rectangle
collision, and scoring. The renderer owns pixels; this owns state.
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field

DIFFICULTY_PROFILES = {
    "easy": {"gap_mult": 1.15, "speed_mult": 0.85},
    "medium": {"gap_mult": 1.0, "speed_mult": 1.0},
    "hard": {"gap_mult": 0.85, "speed_mult": 1.2},
}


@dataclass
class FlappyConfig:
    width: int = 400
    height: int = 640
    ground_height: int = 80
    bird_x: int = 90
    bird_radius: int = 16
    gravity: float = 1200.0
    flap_velocity: float = 420.0
    max_fall_speed: float = 900.0
    pipe_speed: float = 200.0
    pipe_gap: int = 180
    pipe_spacing: int = 300
    pipe_width: int = 72
    difficulty: str = "medium"

    def __post_init__(self) -> None:
        if not (300 <= self.width <= 900 and 450 <= self.height <= 1200):
            raise ValueError("court dimensions out of range")
        if not (12 <= self.bird_radius <= 24):
            raise ValueError("bird_radius must be 12..24")
        if not (600 <= self.gravity <= 2400):
            raise ValueError("gravity must be 600..2400")
        if not (250 <= self.flap_velocity <= 650):
            raise ValueError("flap_velocity must be 250..650")
        if self.max_fall_speed < self.flap_velocity:
            raise ValueError("max_fall_speed must exceed flap_velocity")
        if not (100 <= self.pipe_speed <= 400):
            raise ValueError("pipe_speed must be 100..400")
        if not (120 <= self.pipe_gap <= 320):
            raise ValueError("pipe_gap must be 120..320")
        if not (180 <= self.pipe_spacing <= 500):
            raise ValueError("pipe_spacing must be 180..500")
        if self.difficulty not in DIFFICULTY_PROFILES:
            raise ValueError(f"unknown difficulty {self.difficulty!r}")
        if self.pipe_gap < 2 * self.bird_radius + 30:
            raise ValueError("pipe_gap too small for the bird — impossible to pass")
        if self.pipe_spacing < self.pipe_width + 100:
            raise ValueError("pipe_spacing must leave room after each pipe")

    @property
    def effective_gap(self) -> int:
        return max(2 * self.bird_radius + 30, round(self.pipe_gap * DIFFICULTY_PROFILES[self.difficulty]["gap_mult"]))

    @property
    def base_speed(self) -> float:
        return self.pipe_speed * DIFFICULTY_PROFILES[self.difficulty]["speed_mult"]

    def speed_at(self, score: int) -> float:
        """Difficulty progression: +2 px/s per 5 points, capped at +40."""
        return self.base_speed + min(40.0, 2.0 * (score // 5))


@dataclass
class Pipe:
    x: float
    gap_center: float
    scored: bool = False


@dataclass
class FlappyGame:
    config: FlappyConfig = field(default_factory=FlappyConfig)
    state: str = "ready"  # ready | playing | paused | game_over
    bird_y: float = field(init=False)
    velocity: float = 0.0
    pipes: list[Pipe] = field(default_factory=list)
    score: int = 0
    best_score: int = 0
    new_best: bool = False
    _rng: random.Random = field(default_factory=random.Random)

    def __post_init__(self) -> None:
        self.bird_y = self.config.height / 3
        self.reset()

    # -- lifecycle -------------------------------------------------------
    def reset(self) -> None:
        """Fresh run: bird centred, pipes cleared, score zeroed (best kept)."""
        self.state = "ready"
        self.bird_y = self.config.height / 3
        self.velocity = 0.0
        self.score = 0
        self.new_best = False
        self.pipes = []
        self._spawn_pipe(self.config.width + 120)

    def restart(self) -> None:
        self.reset()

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

    # -- input ----------------------------------------------------------
    def flap(self) -> None:
        """Flap: from the ready screen this also starts the run."""
        if self.state == "ready":
            self.state = "playing"
        if self.state == "playing":
            self.velocity = -self.config.flap_velocity

    # -- simulation ------------------------------------------------------
    def update(self, dt: float) -> list[str]:
        """Advance physics and pipes. Returns event names ('score', 'hit')."""
        if self.state != "playing":
            return []
        events: list[str] = []
        cfg = self.config
        self.velocity = min(cfg.max_fall_speed, self.velocity + cfg.gravity * dt)
        self.bird_y += self.velocity * dt
        if self.bird_y < cfg.bird_radius:  # ceiling clamps, never kills
            self.bird_y = cfg.bird_radius
            self.velocity = max(self.velocity, 0.0)
        for pipe in self.pipes:
            pipe.x -= cfg.speed_at(self.score) * dt
            if not pipe.scored and pipe.x + cfg.pipe_width < cfg.bird_x:
                pipe.scored = True
                self.score += 1
                events.append("score")
        self.pipes = [p for p in self.pipes if p.x + cfg.pipe_width > -10]
        if not self.pipes or self.pipes[-1].x < cfg.width - cfg.pipe_spacing:
            last = self.pipes[-1] if self.pipes else None
            self._spawn_pipe(last.x + cfg.pipe_spacing if last else cfg.width + 120)
        if self._collides():
            self.state = "game_over"
            if self.score > self.best_score:
                self.best_score = self.score
                self.new_best = True
            events.append("hit")
        return events

    def _collides(self) -> bool:
        cfg = self.config
        if self.bird_y + cfg.bird_radius >= cfg.height - cfg.ground_height:
            return True
        bx, by, r = cfg.bird_x, self.bird_y, cfg.bird_radius
        for pipe in self.pipes:
            if pipe.x - r < bx < pipe.x + cfg.pipe_width + r:
                gap_top = pipe.gap_center - cfg.effective_gap / 2
                gap_bottom = pipe.gap_center + cfg.effective_gap / 2
                if by - r < gap_top or by + r > gap_bottom:
                    return True
        return False

    def _spawn_pipe(self, x: float) -> None:
        cfg = self.config
        gap = cfg.effective_gap
        lo = gap / 2 + 24
        hi = cfg.height - cfg.ground_height - gap / 2 - 24
        if hi < lo:  # never generate an impossible gap
            lo = hi = (gap / 2 + cfg.height - cfg.ground_height - gap / 2) / 2
        previous = self.pipes[-1].gap_center if self.pipes else None
        if previous is None:
            center = self._rng.uniform(lo, hi)
        else:
            max_jump = cfg.height * 0.45  # keep consecutive gaps reachable
            center = self._rng.uniform(max(lo, previous - max_jump), min(hi, previous + max_jump))
        self.pipes.append(Pipe(x, center))
