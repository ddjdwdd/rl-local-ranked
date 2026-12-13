"""Low boost in defense: collect pads on the way back instead of going for a ball someone else gets first.

User 2026-12-13: "50% in danger with 0 boost picks ball over boost and then gets scored on with 0 boost in net".
From 2s-Diamond up. Acts only when ALL hold: on the ground in Active play, boost <= LOW, another car is clearly
closer to the ball, the ball is not about to go into our net, and an active pad lies ahead and no farther from our goal
than we are (so the pickup never pulls the car out of defense). Otherwise the model's output is kept.
Runs after the other overrides. META_BOOST=0 disables. Cost: a few float ops per pad when low.
"""
import math

from rlbot import flat

from meta_agent.skill_limits import TIERS

LOW = 20.0               # boost at or below which the car looks for pads
PAD_RANGE = 1800.0       # only pads this close
PAD_ANGLE = math.radians(60)
CLOSER_BY = 300.0        # another car must be this much closer to the ball
GOAL_Y = 5120.0


class BoostSense:
    def __init__(self, tier, index, field_info=None, enabled=True):
        self.index = index
        self.enabled = enabled and tier in TIERS and TIERS.index(tier) >= TIERS.index("D1")
        self.pads = [(p.location.x, p.location.y) for p in (getattr(field_info, "boost_pads", None) or [])]
        self.target = None
        self.stats = {"boost_runs": 0, "ticks": 0}

    def apply(self, out, packet):
        if not self.enabled or not self.pads:
            return out
        pad = self._pad(packet)
        if pad is None:
            self.target = None
            return out
        if self.target != pad:
            if self.target is None:
                self.stats["boost_runs"] += 1
            self.target = pad
        self.stats["ticks"] += 1
        me = packet.players[self.index]
        px, py = self.pads[pad]
        ang = math.atan2(py - me.physics.location.y, px - me.physics.location.x) - me.physics.rotation.yaw
        ang = (ang + math.pi) % (2 * math.pi) - math.pi
        a = {k: getattr(out, k) for k in flat.ControllerState.__match_args__}
        a.update(throttle=1.0, steer=max(-1.0, min(1.0, 3.0 * ang)), boost=False, jump=False, handbrake=False,
                 pitch=0.0, yaw=0.0, roll=0.0)
        return flat.ControllerState(**a)

    def _pad(self, packet):
        """Index of the pad to drive over now, or None to leave the model alone."""
        if packet.match_info.match_phase != flat.MatchPhase.Active:
            return None
        me = packet.players[self.index]
        if me.boost > LOW or me.demolished_timeout > 0 or me.air_state != flat.AirState.OnGround:
            return None
        sign = 1 if me.team == 0 else -1
        ball = packet.balls[0].physics
        bx, by = ball.location.x, ball.location.y
        if by * sign < -3000 and ball.velocity.y * sign < -500:      # shot at our net: go for the save
            return None
        mx, my = me.physics.location.x, me.physics.location.y
        mine = math.hypot(bx - mx, by - my)
        if not any(i != self.index and not p.demolished_timeout > 0
                   and math.hypot(bx - p.physics.location.x, by - p.physics.location.y) < mine - CLOSER_BY
                   for i, p in enumerate(packet.players)):
            return None                                              # we get there first: play the ball
        gy = -GOAL_Y * sign
        home = math.hypot(mx, my - gy)
        yaw = me.physics.rotation.yaw
        best, best_d = None, PAD_RANGE
        states = packet.boost_pads
        for i, (px, py) in enumerate(self.pads):
            d = math.hypot(px - mx, py - my)
            if d >= best_d or (i < len(states) and not states[i].is_active) or math.hypot(px, py - gy) > home + 200:
                continue
            ang = math.atan2(py - my, px - mx) - yaw
            if abs((ang + math.pi) % (2 * math.pi) - math.pi) <= PAD_ANGLE:
                best, best_d = i, d
        return best
