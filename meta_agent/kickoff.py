"""Rank-based kickoffs for one MetaBot car (user 2026-12-13 "start kickoffs").

The AI models kick off far better than a low rank would, so below Diamond the kickoff is scripted:
  Bronze  drive straight, no boost management, no flip
  Silver  boost straight, front flip (late / early by a wide margin)
  Gold    boost, front flip (tighter timing)
  Plat    boost, diagonal flip
  Diamond and up: the model's own kickoff (scripted speedflips would be worse than what the models do).
Styles per rank follow the rotation research report (estimates). The rank used is the 2s equivalent (user rule).
In 2v2 only the car closest to the ball is scripted; the other keeps the model's output.
Runs after every other override. META_KICKOFF=0 disables.
"""
import math
import random

from rlbot import flat

from meta_agent.skill_limits import TIERS

STYLES = {"B": "drive", "S": "front", "G": "front", "P": "diagonal"}
FLIP_AT = {"S": (850.0, 350.0), "G": (800.0, 200.0), "P": (850.0, 100.0)}   # flip distance to ball, +- jitter (uu)
MAX_TICKS = 480          # 4 s: give up and hand back to the model
JUMP_HOLD, JUMP_GAP, DODGE_HOLD = 6, 3, 8


def _controls(**kw):
    a = {k: False if k in ("jump", "boost", "handbrake", "use_item") else 0.0
         for k in flat.ControllerState.__match_args__}
    a.update(kw)
    return flat.ControllerState(**a)


class Kickoff:
    def __init__(self, tier, index, seed=None, enabled=True):
        self.index = index
        group = tier[0] if tier in TIERS and tier != "SSL" and not tier.startswith("GC") else None
        self.group = group if enabled else None
        self.style = STYLES.get(self.group)
        self.rng = random.Random(seed)
        self.tick = None          # ticks since this kickoff started (None = not running)
        self.flip = 0             # ticks into the flip sequence (0 = not flipping)
        self.flip_at = 0.0
        self.done = False         # one script per kickoff
        self.stats = {"style": self.style or "model", "scripted": 0, "flips": 0}

    def apply(self, out, packet):
        if self.style is None:
            return out
        phase = packet.match_info.match_phase
        if phase not in (flat.MatchPhase.Kickoff, flat.MatchPhase.Active):
            self.tick, self.flip, self.done = None, 0, False
            return out
        if self.tick is None:
            if phase != flat.MatchPhase.Kickoff or self.done or not self._is_taker(packet):
                return out
            base, jitter = FLIP_AT.get(self.group, (0.0, 0.0))
            self.tick, self.flip_at = 0, base + self.rng.uniform(-jitter, jitter)
            self.stats["scripted"] += 1
        self.tick += 1
        me = packet.players[self.index]
        ball = packet.balls[0].physics.location
        dx, dy = ball.x - me.physics.location.x, ball.y - me.physics.location.y
        dist = math.hypot(dx, dy)
        ang = math.atan2(dy, dx) - me.physics.rotation.yaw
        ang = (ang + math.pi) % (2 * math.pi) - math.pi
        flipping_done = self.flip > JUMP_HOLD + JUMP_GAP + DODGE_HOLD
        touched = phase == flat.MatchPhase.Active and (self.flip == 0 or flipping_done)
        if touched or self.tick > MAX_TICKS:
            self.tick, self.flip, self.done = None, 0, True
            return out
        steer = max(-1.0, min(1.0, 3.0 * ang))
        drive = dict(throttle=1.0, steer=steer, boost=self.style != "drive" and me.boost > 0)
        if self.style != "drive" and self.flip == 0 and dist < self.flip_at \
                and me.air_state == flat.AirState.OnGround and abs(ang) < 0.5:
            self.flip = 1
            self.stats["flips"] += 1
        if not self.flip:
            return _controls(**drive)
        t, self.flip = self.flip, self.flip + 1
        if t <= JUMP_HOLD:
            return _controls(jump=True, **drive)
        if t <= JUMP_HOLD + JUMP_GAP:
            return _controls(**drive)
        if t <= JUMP_HOLD + JUMP_GAP + DODGE_HOLD:     # second jump = dodge: pitch -1 forward, yaw to the side
            side = 0.0 if self.style == "front" else max(-0.6, min(0.6, 0.45 if ang >= 0 else -0.45))
            return _controls(jump=True, pitch=-1.0, yaw=side, throttle=1.0, boost=drive["boost"])
        return _controls(throttle=1.0, steer=steer)

    def _is_taker(self, packet):
        """True if no teammate is closer to the ball (tie: lower index takes it)."""
        me = packet.players[self.index]
        ball = packet.balls[0].physics.location

        def d(p):
            return math.hypot(p.physics.location.x - ball.x, p.physics.location.y - ball.y)

        mine = d(me)
        for i, p in enumerate(packet.players):
            if i != self.index and p.team == me.team and (d(p) < mine - 1 or (abs(d(p) - mine) <= 1 and i < self.index)):
                return False
        return True
