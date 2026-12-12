"""Optional post-router style quirks: small, bounded boost-button edits that add personality without touching aim.

Off by default. MetaBot forces them off on the SSL+ ladder (L01-L08), on GC1-SSL archetypes and when the launcher's
`style_quirks` setting is off (default). Only the boost button is ever changed, and only with wheels on the ground.
"""
from dataclasses import dataclass
import math

from rlbot import flat

SUPERSONIC = 2200.0


@dataclass
class QuirkConfig:
    boost_conservation: bool = False     # patient styles: no boost feathering at supersonic when boost < 20
    aggression_boost_bias: bool = False  # ballchasers: boost on a straight, low-ball approach the child chose to coast

    def any(self) -> bool:
        return self.boost_conservation or self.aggression_boost_bias

    @classmethod
    def from_tuning(cls, tuning: dict | None):
        q = dict((tuning or {}).get("quirks") or {})
        unknown = set(q) - set(cls.__dataclass_fields__)
        if unknown:
            raise KeyError(f"unknown quirk keys: {sorted(unknown)}")
        return cls(**{k: bool(v) for k, v in q.items()})


def _replace_boost(cs: flat.ControllerState, boost: bool) -> flat.ControllerState:
    return flat.ControllerState(throttle=cs.throttle, steer=cs.steer, pitch=cs.pitch, yaw=cs.yaw, roll=cs.roll,
                                jump=cs.jump, boost=boost, handbrake=cs.handbrake, use_item=cs.use_item)


def apply_quirks(cs: flat.ControllerState, car, ball, cfg: QuirkConfig) -> flat.ControllerState:
    if not cfg.any() or not car.has_wheel_contact:
        return cs
    speed = math.sqrt(sum(v * v for v in car.vel))
    if cfg.boost_conservation and cs.boost and car.boost < 20 and speed >= SUPERSONIC:
        return _replace_boost(cs, False)
    if cfg.aggression_boost_bias and not cs.boost and car.boost >= 40 and speed < 2100 and cs.throttle >= 0.99 \
            and abs(cs.steer) < 0.1 and not cs.jump and not cs.handbrake and ball.pos[2] < 300:
        dx, dy = ball.pos[0] - car.pos[0], ball.pos[1] - car.pos[1]
        dist = math.hypot(dx, dy)
        if 1200 <= dist <= 4000:
            off = abs((math.atan2(dy, dx) - car.yaw + math.pi) % (2 * math.pi) - math.pi)
            if off < math.radians(15):
                return _replace_boost(cs, True)
    return cs
