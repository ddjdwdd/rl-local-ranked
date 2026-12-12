"""Demo awareness + respawn-side choice for one MetaBot car (user 2026-12-12).

1. Dodge demos: an opponent that is supersonic, close and closing fast on this car -> short jump (hop) so it passes under.
2. Execute demos: this car fast, boosted and pointed at a grounded opponent while the ball is far -> drive into it
   (steer at it, full throttle + boost) for up to 1.2 s.
   Both are rolled once per chance with the SAME tier probability (user: "equally").
3. Respawn side: RL v2.70 (Season 23, 2026-06-09, official patch notes) lets a demolished player pick the respawn side
   with the left stick. While demolished this car holds steer toward the ball's side of the field.
   UNVERIFIED: (a) that the prompt reads bot input in an offline RLBot match, (b) which steer sign is which side.
   The stats record chosen vs actual respawn side; after 2 respawns that all landed on the wrong side the sign flips.
Runs after the skill limits, in Active play only. Cost: a few float ops per opponent per tick.
"""
import math
import random

from rlbot import flat

from meta_agent.skill_limits import TIERS

SUPERSONIC = 2200.0


def tier_prob(tier):
    """User 2026-12-12 'demo awareness D1 and up': 0 below D1; D1 0.47 -> SSL 0.75 (same line as before); unknown tier
    (SSL+ ladder) 0.75. Respawn-side choice is not affected (all tiers)."""
    if tier not in TIERS:
        return 0.75
    if TIERS.index(tier) < TIERS.index("D1"):
        return 0.0
    return 0.15 + 0.60 * TIERS.index(tier) / (len(TIERS) - 1)


def _v(p):
    return (p.x, p.y, p.z)


def _sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _len(a):
    return math.sqrt(a[0] * a[0] + a[1] * a[1] + a[2] * a[2])


def _with(out, **kw):
    a = {k: getattr(out, k) for k in flat.ControllerState.__match_args__}
    a.update(kw)
    return flat.ControllerState(**a)


class DemoSense:
    def __init__(self, tier, index, seed=None, enabled=True):
        self.index, self.enabled = index, enabled
        self.p = tier_prob(tier)
        self.rng = random.Random(seed)
        self.hop = 0                 # ticks of jump left
        self.threat_seen = False     # one roll per threat episode
        self.chase = 0               # ticks of demo attempt left
        self.chase_target = None
        self.chance_cd = 0           # ticks until the next demo chance may be rolled
        self.steer_sign = 1.0        # respawn mapping (self-correcting, see docstring)
        self.was_demo = False
        self.want_x = 0.0
        self.stats = {"dodge_chances": 0, "dodges": 0, "demo_chances": 0, "demo_attempts": 0,
                      "respawn_choices": 0, "respawn_right_side": 0, "respawn_wrong_side": 0, "steer_sign": 1.0}

    # ------------------------------------------------------------------ main
    def apply(self, out, packet):
        if not self.enabled or packet.match_info.match_phase != flat.MatchPhase.Active:
            self.hop = self.chase = 0
            return out
        me = packet.players[self.index]
        if me.demolished_timeout > 0:
            return self._respawn(out, packet, me)
        if self.was_demo:
            self._respawn_landed(me)
        opps = [(i, p) for i, p in enumerate(packet.players) if p.team != me.team and not p.demolished_timeout > 0]
        out = self._dodge(out, me, opps)
        if self.hop:
            return out
        return self._demo(out, packet, me, opps)

    # ---------------------------------------------------------------- dodge
    def _dodge(self, out, me, opps):
        if self.hop:
            self.hop -= 1
            return _with(out, jump=self.hop > 2)       # ~7 ticks held, then released (no dodge flip)
        grounded = me.air_state == flat.AirState.OnGround
        mp, mv = _v(me.physics.location), _v(me.physics.velocity)
        threat = False
        for _, o in opps:
            ov = _v(o.physics.velocity)
            if _len(ov) < SUPERSONIC - 50:
                continue
            rel = _sub(mp, _v(o.physics.location))
            d = _len(rel)
            if d > 900 or d < 1:
                continue
            closing = sum((ov[k] - mv[k]) * rel[k] / d for k in range(3))
            if closing > 1200 and d / closing < 0.3:
                threat = True
                break
        if threat and not self.threat_seen and grounded:
            self.threat_seen = True
            self.stats["dodge_chances"] += 1
            if self.rng.random() < self.p:
                self.stats["dodges"] += 1
                self.hop = 10
                self.chase = 0
                return _with(out, jump=True)
        if not threat:
            self.threat_seen = False
        return out

    # ----------------------------------------------------------------- demo
    def _demo(self, out, packet, me, opps):
        if self.chance_cd:
            self.chance_cd -= 1
        mp, mv = _v(me.physics.location), _v(me.physics.velocity)
        speed = _len(mv)
        ball = _v(packet.balls[0].physics.location)
        yaw = me.physics.rotation.yaw
        fwd = (math.cos(yaw), math.sin(yaw))

        def aim(o):
            rel = _sub(_v(o.physics.location), mp)
            d = math.hypot(rel[0], rel[1])
            ang = math.atan2(rel[1], rel[0]) - yaw
            ang = (ang + math.pi) % (2 * math.pi) - math.pi
            return d, ang

        if self.chase:
            o = next((p for i, p in opps if i == self.chase_target), None)
            if o is None or me.air_state != flat.AirState.OnGround or _len(_sub(ball, mp)) < 800:
                self.chase = 0
                return out
            d, ang = aim(o)
            if d > 2500 or abs(ang) > math.radians(45):
                self.chase = 0
                return out
            self.chase -= 1
            return _with(out, throttle=1.0, steer=max(-1.0, min(1.0, 3.0 * ang)), boost=me.boost > 0,
                         jump=False, handbrake=False)
        if self.chance_cd or me.air_state != flat.AirState.OnGround or speed < 1700 or me.boost < 25 \
                or _len(_sub(ball, mp)) < 1500 or (mv[0] * fwd[0] + mv[1] * fwd[1]) < 0:
            return out
        for i, o in opps:
            if o.air_state != flat.AirState.OnGround:
                continue
            d, ang = aim(o)
            if 400 < d < 1800 and abs(ang) < math.radians(20):
                self.stats["demo_chances"] += 1
                self.chance_cd = 120                     # one roll per second at most
                if self.rng.random() < self.p:
                    self.stats["demo_attempts"] += 1
                    self.chase, self.chase_target = 144, i   # 1.2 s
                    self.chance_cd = 720                 # then 6 s pause
                break
        return out

    # -------------------------------------------------------------- respawn
    def _respawn(self, out, packet, me):
        if not self.was_demo:
            self.was_demo = True
            bx = packet.balls[0].physics.location.x
            self.want_x = 1.0 if bx >= 0 else -1.0
            self.stats["respawn_choices"] += 1
        # assumed: blue faces +y, so world +x is the blue player's LEFT (steer -1); orange mirrored. UNVERIFIED -> steer_sign
        side = -self.want_x if me.team == 0 else self.want_x
        return _with(out, steer=side * self.steer_sign, throttle=0.0, boost=False, jump=False)

    def _respawn_landed(self, me):
        self.was_demo = False
        x = me.physics.location.x
        if abs(x) < 200:
            return                                       # centre spawn: says nothing about the side
        if (x > 0) == (self.want_x > 0):
            self.stats["respawn_right_side"] += 1
        else:
            self.stats["respawn_wrong_side"] += 1
        if self.stats["respawn_right_side"] == 0 and self.stats["respawn_wrong_side"] >= 2:
            self.steer_sign = -self.steer_sign            # both landed wrong: the mapping is mirrored
            self.stats["respawn_right_side"] = self.stats["respawn_wrong_side"] = 0
        self.stats["steer_sign"] = self.steer_sign
