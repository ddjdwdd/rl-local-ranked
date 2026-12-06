from dataclasses import dataclass
from enum import Enum


class Role(Enum):
    BASE = "BASE_SUBRANK"
    GROUND = "GROUND_FLICK"
    AERIAL = "AERIAL_RESET"
    DEFENSE = "DEFENSE_WALL"


@dataclass
class CarView:
    team: int
    pos: tuple
    vel: tuple
    boost: float
    has_wheel_contact: bool


@dataclass
class BallView:
    pos: tuple
    vel: tuple


@dataclass
class RouterConfig:
    hysteresis_ticks: int = 28
    aerial_ball_z: float = 500.0
    aerial_min_boost: float = 30.0
    defense_depth_y: float = 2500.0


class Router:
    """Deterministic role selection with Airborne Lock and switch hysteresis."""

    def __init__(self, cfg: RouterConfig, available):
        self.cfg = cfg
        self.available = set(available)
        self.role = Role.BASE
        self._since_switch = 0

    def _desired(self, car: CarView, ball: BallView) -> Role:
        sign = -1 if car.team == 0 else 1  # own goal side of the y axis
        in_own_zone = ball.pos[1] * sign > self.cfg.defense_depth_y and car.pos[1] * sign > 0
        if in_own_zone:
            want = Role.DEFENSE
        elif ball.pos[2] > self.cfg.aerial_ball_z and car.boost >= self.cfg.aerial_min_boost:
            want = Role.AERIAL
        else:
            want = Role.GROUND
        return want if want in self.available else Role.BASE

    def step(self, car: CarView, ball: BallView) -> Role:
        self._since_switch += 1
        if not car.has_wheel_contact:  # Airborne Lock
            return self.role
        want = self._desired(car, ball)
        if want != self.role and self._since_switch >= self.cfg.hysteresis_ticks:
            self.role = want
            self._since_switch = 0
        return self.role
