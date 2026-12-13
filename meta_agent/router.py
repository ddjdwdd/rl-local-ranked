"""Deterministic tactical role selection with Airborne Lock and switch hysteresis.

All rules run in the car's own attacking frame: sign = 1 for Blue (team 0), -1 for Orange, ny = y * sign, so the own
goal is always at ny = -5120 and the opponent goal at ny = +5120.
"""
from dataclasses import dataclass, field
from enum import Enum
import math
import random


class Role(Enum):
    BASE = "BASE_SUBRANK"
    GROUND = "GROUND_FLICK"
    AERIAL = "AERIAL_RESET"
    DEFENSE = "DEFENSE_WALL"
    KICKOFF = "KICKOFF"


@dataclass
class CarView:
    team: int
    pos: tuple
    vel: tuple
    boost: float
    has_wheel_contact: bool
    yaw: float = 0.0


@dataclass
class BallView:
    pos: tuple
    vel: tuple


@dataclass
class RouterContext:
    opponents: tuple = ()       # (x, y, z) of every car on the other team
    kickoff: bool = False


# trigger names usable in RouterConfig.priority (first triggered AND available role wins, else BASE)
TRIGGERS = ("DEFENSE", "AERIAL", "GROUND")


@dataclass
class RouterConfig:
    hysteresis_ticks: int = 28
    aerial_ball_z: float = 500.0        # ball higher than this -> aerial candidate
    aerial_min_boost: float = 30.0
    defense_depth_y: float = 2500.0     # own defensive zone: ball_ny < -defense_depth_y
    defense_ball_nvy: float = -900.0    # ball moving at the own net faster than this (normalized vy) ...
    recover_nvy: float = -500.0         # ... while the car is goal-side of the ball or driving back faster than this
    ground_ball_z_max: float = 240.0    # possession: ball low ...
    possession_dist: float = 320.0      # ... and closer than this to the car (enter)
    possession_exit_dist: float = 460.0  # wider exit so a carry/flick setup is not cut off
    wall_x: float = 3700.0              # car on a side wall: |x| > wall_x and z > wall_z
    wall_z: float = 250.0
    wall_ball_x: float = 3300.0         # wall setup: ball near a side wall (|x| > this) and off the floor (z > wall_ball_z)
    wall_ball_z: float = 150.0
    kickoff_role: str | None = None     # role NAME that takes kickoffs when there is no KICKOFF child (None -> BASE)
    priority: tuple = field(default_factory=lambda: TRIGGERS)
    rotation_mistake: float = 0.0       # chance to be late into DEFENSE (meta_agent/rank_rotation.py)

    @classmethod
    def from_tuning(cls, tuning: dict | None, mode: str = "1v1"):
        """tuning["router"] + optional per-mode overrides tuning["router_1v1"] / ["router_2v2"]."""
        t = dict(tuning or {})
        r = {**(t.get("router") or {}), **(t.get(f"router_{mode}") or {})}
        if "switch_hysteresis_ticks" in t:
            r.setdefault("hysteresis_ticks", int(t["switch_hysteresis_ticks"]))
        if "priority" in r:
            r["priority"] = tuple(r["priority"])
        # user 2026-12-12 "add more aerials so more wall setups, its too ground focused": every archetype's aerial
        # trigger fires lower and with less boost, and AERIAL is checked before GROUND.
        r["aerial_ball_z"] = r.get("aerial_ball_z", cls.aerial_ball_z) * AERIAL_Z_SCALE
        r["aerial_min_boost"] = max(10.0, r.get("aerial_min_boost", cls.aerial_min_boost) - AERIAL_BOOST_CUT)
        pr = list(r.get("priority", TRIGGERS))
        if "AERIAL" in pr and "GROUND" in pr and pr.index("AERIAL") > pr.index("GROUND"):
            pr.remove("AERIAL"); pr.insert(pr.index("GROUND"), "AERIAL")
        r["priority"] = tuple(pr)
        known = set(cls.__dataclass_fields__)
        unknown = set(r) - known
        if unknown:
            raise KeyError(f"unknown router tuning keys: {sorted(unknown)}")
        return cls(**r)


AERIAL_Z_SCALE = 0.6      # 500 -> 300 uu
AERIAL_BOOST_CUT = 15.0   # 30 -> 15 boost (floor 10)


def _dist(a, b):
    return math.sqrt((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2 + (a[2] - b[2]) ** 2)


class Router:
    def __init__(self, cfg: RouterConfig, available, rng=None):
        self.rng = rng or random.Random()
        self.mistakes = 0
        self._late = 0               # ticks this bot is still late for defense
        self._defending_now = False  # one roll per defensive situation
        self.cfg = cfg
        self.available = set(available)
        bad = [p for p in cfg.priority if p not in TRIGGERS]
        if bad:
            raise ValueError(f"unknown priority entries {bad}; allowed {TRIGGERS}")
        self.role = Role.BASE
        self._since_switch = 0
        self.switches = 0

    # ---------------------------------------------------------------- triggers
    def _kickoff_role(self) -> Role:
        if Role.KICKOFF in self.available:
            return Role.KICKOFF
        if self.cfg.kickoff_role and Role[self.cfg.kickoff_role] in self.available:
            return Role[self.cfg.kickoff_role]
        return Role.BASE

    def _defense(self, car, ball) -> bool:
        sign = 1 if car.team == 0 else -1
        bny, bnvy = ball.pos[1] * sign, ball.vel[1] * sign
        cny, cnvy = car.pos[1] * sign, car.vel[1] * sign
        if bny < -self.cfg.defense_depth_y:
            return True
        return bnvy < self.cfg.defense_ball_nvy and bny < 0 and (cny < bny or cnvy < self.cfg.recover_nvy)

    def _aerial(self, car, ball, ctx) -> bool:
        on_wall = abs(car.pos[0]) > self.cfg.wall_x and car.pos[2] > self.cfg.wall_z
        wall_ball = abs(ball.pos[0]) > self.cfg.wall_ball_x and ball.pos[2] > self.cfg.wall_ball_z   # wall setup / wall shot
        if not (ball.pos[2] > self.cfg.aerial_ball_z or on_wall or wall_ball) or car.boost < self.cfg.aerial_min_boost:
            return False
        if not ctx.opponents:
            return True
        return _dist(car.pos, ball.pos) <= min(_dist(o, ball.pos) for o in ctx.opponents)

    def _ground(self, car, ball) -> bool:
        limit = self.cfg.possession_exit_dist if self.role == Role.GROUND else self.cfg.possession_dist
        return car.has_wheel_contact and ball.pos[2] < self.cfg.ground_ball_z_max and _dist(car.pos, ball.pos) < limit

    def desired(self, car: CarView, ball: BallView, ctx: RouterContext | None = None) -> Role:
        ctx = ctx or RouterContext()
        if ctx.kickoff:
            return self._kickoff_role()
        for name in self.cfg.priority:
            role = Role[name]
            if role not in self.available:
                continue
            if (name == "DEFENSE" and self._defense(car, ball)) or (name == "AERIAL" and self._aerial(car, ball, ctx)) \
                    or (name == "GROUND" and self._ground(car, ball)):
                return role
        return Role.BASE

    def _rotation_mistake(self, want):
        """Rank-based late rotation: now and then stay on the current role for 30-60 ticks instead of defending."""
        if want != Role.DEFENSE:
            self._defending_now, self._late = False, 0
            return want
        if not self._defending_now:
            self._defending_now = True
            if self.role != Role.DEFENSE and self.rng.random() < self.cfg.rotation_mistake:
                self.mistakes += 1
                self._late = self.rng.randint(30, 60)
        if self._late:
            self._late -= 1
            return self.role
        return want

    # ---------------------------------------------------------------- step
    def step(self, car: CarView, ball: BallView, ctx: RouterContext | None = None) -> Role:
        self._since_switch += 1
        ctx = ctx or RouterContext()
        if ctx.kickoff:
            want = self._kickoff_role()
            if want != self.role:            # cars are reset at a kickoff: switch at once
                self.role = want
                self.switches += 1
            self._since_switch = 0           # leaving the kickoff waits a full hysteresis (no switch mid 50/50)
            return self.role
        if not car.has_wheel_contact:        # Airborne Lock
            return self.role
        want = self.desired(car, ball, ctx)
        want = self._rotation_mistake(want)
        if want != self.role and self._since_switch >= self.cfg.hysteresis_ticks:
            self.role = want
            self._since_switch = 0
            self.switches += 1
        return self.role
