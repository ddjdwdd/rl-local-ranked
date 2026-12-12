"""Rank-scaled corrections on top of the child bot's controls (user 2026-12-11), config/skill_limits.json.

1. Boost management (from Gold 2, strength rising linearly to SSL): no boost button at supersonic, no long-range boost
   burning on a low tank, and small steering nudges onto an active pad that lies almost on the current path.
2. Challenge jumps (Plat 1+): a share of ground jumps made to challenge an opponent on the ball are cancelled.
3. Kilobyte jump accuracy (Plat 1+): during a challenge jump its controls arrive a few ticks late.
4. Equalizer (user 2026-12-11: "nerf another aspect"): 1-3 above make the bot stronger than its rank, so from Gold 2
   all of its controls arrive a few ticks late (reaction time), rising linearly with the rank like the boost strength.

Never changes anything during kickoff / countdown / replays, and never cancels a jump or diverts while the ball is
heading at the own net.
"""
from collections import deque
import math
import random

from rlbot import flat

def equiv_2s(tier, mode):
    """User 2026-12-12: every tier rule (limits, demo awareness, cosmetics probabilities, aerial child) uses the 2s
    equivalent rank. 1v1 -> 2v2 from config/rank_equivalence.json (user's Season 23 percentile table). 2v2 and unknown
    tiers unchanged."""
    if mode == "1v1" and tier in TIERS:
        return _EQUIV().get(tier, tier)
    return tier


def _EQUIV(_c={}):
    if not _c:
        import json
        from pathlib import Path
        _c.update(json.loads((Path(__file__).resolve().parents[1] / "config" / "rank_equivalence.json")
                             .read_text(encoding="utf-8"))["1v1_to_2v2"])
    return _c


TIERS = ["B1", "B2", "B3", "S1", "S2", "S3", "G1", "G2", "G3", "P1", "P2", "P3",
         "D1", "D2", "D3", "C1", "C2", "C3", "GC1", "GC2", "GC3", "SSL"]
SUPERSONIC = 2200.0


def boost_strength(tier: str, cfg: dict) -> float:
    """0 below the first tier; the listed low tiers; then linear from cfg["ramp_from"] to SSL."""
    b = cfg.get("boost") or {}
    if tier not in TIERS or not b:
        return 0.0
    if tier in b.get("low", {}):
        return float(b["low"][tier])
    i, i0 = TIERS.index(tier), TIERS.index(b["ramp_from"])
    if i < i0:
        return 0.0
    return b["ramp_start"] + (b["ssl"] - b["ramp_start"]) * (i - i0) / (len(TIERS) - 1 - i0)


def reaction_ticks(tier: str, cfg: dict) -> int:
    """Extra control delay (ticks) of the equalizer: 0 below cfg["from_tier"], then linear to SSL."""
    r = cfg.get("reaction") or {}
    if tier not in TIERS or not r or not at_least(tier, r["from_tier"]):
        return 0
    i, i0 = TIERS.index(tier), TIERS.index(r["from_tier"])
    return int(round(r["start_ticks"] + (r["ssl_ticks"] - r["start_ticks"]) * (i - i0) / (len(TIERS) - 1 - i0)))


def at_least(tier: str, first: str) -> bool:
    return tier in TIERS and TIERS.index(tier) >= TIERS.index(first)


def _copy(cs: flat.ControllerState, **kw) -> flat.ControllerState:
    d = {k: getattr(cs, k) for k in ("throttle", "steer", "pitch", "yaw", "roll", "jump", "boost", "handbrake", "use_item")}
    d.update(kw)
    return flat.ControllerState(**d)


def _xy(v):
    return v.x, v.y


class SkillLimits:
    def __init__(self, cfg: dict, tier: str | None, index: int, field_info=None, kilobyte_roles=(), seed: int | None = None):
        self.cfg = cfg or {}
        on = bool(self.cfg.get("enabled")) and tier in TIERS
        self.index = index
        self.strength = boost_strength(tier, self.cfg) if on else 0.0
        ch = self.cfg.get("challenge") or {}
        jd = self.cfg.get("jump_delay") or {}
        self.cancel_prob = float(ch.get("cancel_prob", 0.0)) if on and at_least(tier, ch.get("from_tier", "P1")) else 0.0
        self.delay_range = ((int(jd["min_ticks"]), int(jd["max_ticks"]))
                            if on and jd and at_least(tier, jd.get("from_tier", "P1")) else None)
        self.reaction = reaction_ticks(tier, self.cfg) if on else 0
        self._out = deque(maxlen=self.reaction + 1)
        self.kilobyte_roles = set(kilobyte_roles)
        self.rng = random.Random(seed)
        self.pads = [(p.location.x, p.location.y, bool(p.is_full_boost))
                     for p in (getattr(field_info, "boost_pads", None) or [])]
        self.stats = {"waste_cuts": 0, "pad_ticks": 0, "jumps_cancelled": 0, "jumps_delayed": 0}
        self._boost_roll = None          # decision for the current boost press
        self._pad = None                 # (pad index, take it) for the pad ahead
        self._prev_jump = False
        self._cancel_until = -1          # tick: jump stays released
        self._delay = 0                  # ticks of control delay in the running challenge jump
        self._delay_until = -1
        self._was_air = False
        self._hist = deque(maxlen=24)
        self._tick = 0

    def active(self) -> bool:
        return bool(self.strength or self.cancel_prob or self.delay_range or self.reaction)

    # ------------------------------------------------------------------ situation
    @staticmethod
    def _defending(me, ball) -> bool:
        """Ball heading at the own net (or sitting in the own box): corrections must not cost a save."""
        sign = 1 if me.team == 0 else -1
        by, vy = ball.location.y * sign, ball.velocity.y * sign
        return (vy < -500 and by < 1000) or by < -3800

    def _challenge(self, packet, me, ball) -> bool:
        d_me = math.dist(_xy(me.physics.location), _xy(ball.location))
        opp = [math.dist(_xy(p.physics.location), _xy(ball.location))
               for i, p in enumerate(packet.players) if i != self.index and p.team != me.team]
        # widened 2026-12-11 (the 600 / 250-1800 window caught 1-4 jumps a match): any ground-level ball an
        # opponent is near (< 1000) while this car is 200-2500 away from it
        return (bool(opp) and min(opp) < 1000 and 200 < d_me < 2500 and ball.location.z < 400
                and not self._defending(me, ball))

    # ------------------------------------------------------------------ jumps
    def _jumps(self, cs, packet, me, ball, driver):
        wheels = me.air_state == flat.AirState.OnGround
        edge = cs.jump and not self._prev_jump
        self._prev_jump = cs.jump
        if edge and wheels and self._tick > self._cancel_until and self._challenge(packet, me, ball):
            if self.cancel_prob and self.rng.random() < self.cancel_prob:
                self._cancel_until = self._tick + 60            # 0.5 s: also swallows the follow-up dodge press
                self.stats["jumps_cancelled"] += 1
            elif self.delay_range and driver in self.kilobyte_roles and self._tick > self._delay_until:
                self._delay = self.rng.randint(*self.delay_range)
                self._delay_until = self._tick + 180
                self._was_air = False
                self.stats["jumps_delayed"] += 1
        self._hist.append(cs)
        if self._tick <= self._delay_until:
            self._was_air = self._was_air or not wheels
            if self._was_air and wheels:                        # landed: the challenge is over
                self._delay_until = -1
            elif self._delay:
                cs = self._hist[max(0, len(self._hist) - 1 - self._delay)]
        if self._tick <= self._cancel_until and wheels and cs.jump:
            cs = _copy(cs, jump=False)
        return cs

    # ------------------------------------------------------------------ boost
    def _pad_ahead(self, packet, me, ball, cs):
        """Index and bearing of an active pad close to the current path, if there is time to take it."""
        s = self.strength
        loc, v = me.physics.location, me.physics.velocity
        speed = math.hypot(v.x, v.y)
        if (me.boost >= 30 + 40 * s or speed < 500 or cs.throttle < 0.5 or cs.jump or cs.handbrake
                or abs(cs.steer) > 0.6 or self._defending(me, ball)):
            return None
        d_ball = math.dist((loc.x, loc.y), _xy(ball.location))
        if d_ball < 1500:
            return None
        mates_closer = any(i != self.index and p.team == me.team
                           and math.dist(_xy(p.physics.location), _xy(ball.location)) < d_ball
                           for i, p in enumerate(packet.players))
        opp_closer = any(p.team != me.team and math.dist(_xy(p.physics.location), _xy(ball.location)) < d_ball - 500
                         for p in packet.players)
        if d_ball < 2500 and not (mates_closer or opp_closer):  # own turn on the ball: keep driving at it
            return None
        yaw = me.physics.rotation.yaw
        best = None
        for i, (px, py, big) in enumerate(self.pads):
            if i >= len(packet.boost_pads) or not packet.boost_pads[i].is_active:
                continue
            dist = math.dist((loc.x, loc.y), (px, py))
            reach = (1800 + 1500 * s) if big and me.boost < 40 else (800 + 900 * s)
            if not 150 < dist < reach:
                continue
            off = (math.atan2(py - loc.y, px - loc.x) - yaw + math.pi) % (2 * math.pi) - math.pi
            if abs(off) > math.radians((20 if big else 14) + 16 * s):
                continue
            score = dist / (3.0 if big else 1.0)
            if best is None or score < best[0]:
                best = (score, i, off)
        return None if best is None else best[1:]

    def _boost(self, cs, packet, me, ball):
        if me.air_state != flat.AirState.OnGround:
            self._boost_roll = None
            return cs
        s = self.strength
        if cs.boost:
            if self._boost_roll is None:
                self._boost_roll = self.rng.random() < s
            if self._boost_roll:
                v = me.physics.velocity
                speed = math.sqrt(v.x * v.x + v.y * v.y + v.z * v.z)
                far = math.dist(_xy(me.physics.location), _xy(ball.location)) > 3000
                if speed >= SUPERSONIC or (far and speed >= 1500 and me.boost < 40 * s
                                           and not self._defending(me, ball)):
                    cs = _copy(cs, boost=False)
                    self.stats["waste_cuts"] += 1
        else:
            self._boost_roll = None
        pad = self._pad_ahead(packet, me, ball, cs)
        if pad is None:
            return cs
        i, off = pad
        if self._pad is None or self._pad[0] != i:
            self._pad = (i, self.rng.random() < min(1.0, 0.2 + 0.8 * s))
        if self._pad[1]:
            self.stats["pad_ticks"] += 1
            cs = _copy(cs, steer=max(-1.0, min(1.0, 3.0 * off)))
        return cs

    # ------------------------------------------------------------------
    def apply(self, cs: flat.ControllerState, packet: flat.GamePacket, driver: str) -> flat.ControllerState:
        self._tick += 1
        if not self.active() or packet.match_info.match_phase != flat.MatchPhase.Active or not packet.balls:
            self._prev_jump, self._cancel_until, self._delay_until = cs.jump, -1, -1
            self._hist.clear()
            self._out.clear()
            return cs
        me, ball = packet.players[self.index], packet.balls[0].physics
        if self.cancel_prob or self.delay_range:
            cs = self._jumps(cs, packet, me, ball, driver)
        if self.strength:
            cs = self._boost(cs, packet, me, ball)
        if self.reaction:
            self._out.append(cs)
            cs = self._out[0]
        return cs
