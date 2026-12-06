from collections import deque
from dataclasses import dataclass, replace
import random


@dataclass(frozen=True)
class Controls:
    throttle: float = 0.0
    steer: float = 0.0
    pitch: float = 0.0
    yaw: float = 0.0
    roll: float = 0.0
    jump: bool = False
    boost: bool = False
    handbrake: bool = False
    use_item: bool = False


@dataclass
class ThrottleConfig:
    skip: int = 1             # decide a new action only every `skip` ticks
    reaction_ticks: int = 0   # actions reach the car this many ticks late
    analog_noise: float = 0.0  # gaussian sigma added to analog axes
    button_drop: float = 0.0   # probability a pressed button is dropped


_ANALOG = ("throttle", "steer", "pitch", "yaw", "roll")
_BUTTONS = ("jump", "boost", "handbrake", "use_item")


class Throttle:
    """Approximate skill throttling for bots whose logits are not accessible."""

    def __init__(self, cfg: ThrottleConfig, seed: int = 0):
        self.cfg = cfg
        self._rng = random.Random(seed)
        self._delay = deque([Controls()] * cfg.reaction_ticks)
        self._held = Controls()
        self._tick = 0

    def apply(self, action: Controls) -> Controls:
        self._delay.append(action)
        delayed = self._delay.popleft()
        if self._tick % max(1, self.cfg.skip) == 0:
            self._held = delayed
        self._tick += 1
        out = self._held
        if self.cfg.analog_noise:
            out = replace(out, **{k: max(-1.0, min(1.0, getattr(out, k) + self._rng.gauss(0, self.cfg.analog_noise))) for k in _ANALOG})
        if self.cfg.button_drop:
            out = replace(out, **{k: (getattr(out, k) and self._rng.random() >= self.cfg.button_drop) for k in _BUTTONS})
        return out
