"""Multi-process input multiplexer: routes one car between several child bots."""
from dataclasses import dataclass, field
import time

from rlbot import flat
from meta_agent.obs_delay import ObsDelayBuffer
from meta_agent.quirks import QuirkConfig, apply_quirks
from meta_agent.router import BallView, CarView, Role, Router, RouterConfig, RouterContext
from meta_agent.throttle import Controls, Throttle, ThrottleConfig


@dataclass
class MuxConfig:
    router: RouterConfig = field(default_factory=RouterConfig)
    throttle: ThrottleConfig = field(default_factory=ThrottleConfig)
    quirks: QuirkConfig = field(default_factory=QuirkConfig)
    obs_delay_ticks: int = 0
    max_delay_ticks: int = 60
    seed: int = 0
    lockstep: bool = False        # headless sim: wait (up to lockstep_wait_s) for every child's same-tick answer
    defense_alias: bool = False         # see Mux.__init__
    lockstep_wait_s: float = 0.9  # stays under sim_match.REPLY_TIMEOUT (1.0 s)
    stale_ticks: int = 60         # active child silent this long (0.5 s at 120 Hz) -> drive with a child that still answers
    live_wait_s: float = 0.005    # bounded same-tick wait in live mode (5 ms << 8.33 ms 120 Hz budget); 0 = no wait
    live_warmup_s: float = 0.020  # wait budget until the first same-tick answer (first inference / model warm-up)
    passthrough: bool = True      # 1 child, no delay, no throttle, no quirks -> skip Router / ObsDelayBuffer / Throttle


def views_from_packet(packet: flat.GamePacket, index: int):
    p = packet.players[index]
    loc, vel = p.physics.location, p.physics.velocity
    car = CarView(team=p.team, pos=(loc.x, loc.y, loc.z), vel=(vel.x, vel.y, vel.z), boost=p.boost,
                  has_wheel_contact=p.air_state == flat.AirState.OnGround, yaw=p.physics.rotation.yaw)
    b = packet.balls[0].physics
    ball = BallView(pos=(b.location.x, b.location.y, b.location.z), vel=(b.velocity.x, b.velocity.y, b.velocity.z))
    return car, ball


_KICKOFF_PHASES = (flat.MatchPhase.Countdown, flat.MatchPhase.Kickoff)


def context_from_packet(packet: flat.GamePacket, index: int, ball: BallView) -> RouterContext:
    me = packet.players[index]
    opps = tuple((p.physics.location.x, p.physics.location.y, p.physics.location.z)
                 for i, p in enumerate(packet.players) if i != index and p.team != me.team)
    still_center = abs(ball.pos[0]) < 1 and abs(ball.pos[1]) < 1 and sum(v * v for v in ball.vel) < 1
    return RouterContext(opponents=opps, kickoff=packet.match_info.match_phase in _KICKOFF_PHASES or still_center)


def _to_controls(cs: flat.ControllerState) -> Controls:
    return Controls(cs.throttle, cs.steer, cs.pitch, cs.yaw, cs.roll, cs.jump, cs.boost, cs.handbrake, cs.use_item)


def _to_flat(c: Controls) -> flat.ControllerState:
    return flat.ControllerState(
        throttle=c.throttle, steer=c.steer, pitch=c.pitch, yaw=c.yaw, roll=c.roll,
        jump=c.jump, boost=c.boost, handbrake=c.handbrake, use_item=c.use_item,
    )


def _throttle_is_noop(cfg: ThrottleConfig) -> bool:
    return cfg.skip <= 1 and cfg.reaction_ticks == 0 and not cfg.analog_noise and not cfg.button_drop


class Mux:
    """`children` maps Role -> object with send_packet(packet), poll_input() -> PlayerInput | None and optionally
    send_ball_prediction(bp), replies (int) and wait_replies(count, timeout) for same-tick answers."""

    def __init__(self, children: dict, cfg: MuxConfig, player_index: int):
        self.children, self.cfg, self.index = children, cfg, player_index
        # user 2026-12-13 "add defense models": without a DEFENSE child the bot's specialist (AERIAL, else GROUND) also
        # defends - same process, no extra model; defensive situations leave BASE like a real DEFENSE child would
        self.aliases = {}
        if cfg.defense_alias and Role.DEFENSE not in children:
            spec = next((r for r in (Role.AERIAL, Role.GROUND) if r in children), None)
            if spec is not None:
                self.aliases[Role.DEFENSE] = spec
        self.router = Router(cfg.router, set(children) | set(self.aliases))
        self._delay = ObsDelayBuffer(cfg.max_delay_ticks, cfg.obs_delay_ticks)
        self._throttle = Throttle(cfg.throttle, cfg.seed)
        self._throttle_noop = _throttle_is_noop(cfg.throttle)
        self.passthrough = (cfg.passthrough and len(children) == 1 and cfg.obs_delay_ticks == 0
                            and self._throttle_noop and not cfg.quirks.any())
        self._last: dict = {}
        self._age: dict = {r: 0 for r in children}   # ticks since each child's last fresh input
        self.fallback_ticks = 0                 # ticks driven by another child because the active one was silent
        self.stale_events: dict = {}            # role name -> times it went silent while active
        self.driver: Role = next(iter(children)) if self.passthrough else self.router.role
        self._was_stale = False
        self.same_tick_hits = 0
        self.live_wait_timeouts = 0
        self.quirk_edits = 0
        self.last_wait_s = 0.0                  # time this tick spent waiting for child answers (not mux overhead)

    @property
    def active_role(self) -> Role:
        return self.driver if self.passthrough else self.router.role

    def _pick_driver(self, role: Role) -> Role:
        """Active role if its child answered recently, else BASE (or any child) that did; logs silent periods."""
        stale = self._age.get(role, 0) >= self.cfg.stale_ticks or role not in self._last
        if not stale:
            self._was_stale = False
            return role
        if not self._was_stale:
            self.stale_events[role.name] = self.stale_events.get(role.name, 0) + 1
            self._was_stale = True
        for r in [Role.BASE] + [r for r in self._last if r != Role.BASE]:
            if r != role and r in self._last and self._age.get(r, 0) < self.cfg.stale_ticks:
                self.fallback_ticks += 1
                return r
        return role                             # nobody answers: keep the old behaviour (last controls / neutral)

    def _exchange(self, packet, ball_prediction, role: Role):
        """Send ball prediction (first) + packet to every child, then wait for the same-tick answer: in lockstep from
        every child, live only from the active child (and BASE while the active one is stale), within the budget."""
        expected = {}
        for r, child in self.children.items():
            n0 = getattr(child, "replies", None)
            try:
                if ball_prediction is not None and hasattr(child, "send_ball_prediction"):
                    child.send_ball_prediction(ball_prediction)
                child.send_packet(packet)
            except OSError:                     # dead child: its input goes stale and _pick_driver drives with another
                continue
            if n0 is not None and hasattr(child, "wait_replies"):
                expected[r] = n0 + 1
        if not expected:
            return
        if self.cfg.lockstep:
            wait_for = list(expected)
            budget = self.cfg.lockstep_wait_s
        else:
            if self.cfg.live_wait_s <= 0:
                return
            wait_for = [role]
            if self._age.get(role, 0) >= self.cfg.stale_ticks and Role.BASE != role:
                wait_for.append(Role.BASE)
            wait_for = [r for r in wait_for if r in expected]
            budget = self.cfg.live_warmup_s if self.same_tick_hits == 0 else self.cfg.live_wait_s
        t0 = time.perf_counter()
        deadline = t0 + budget
        for r in sorted(wait_for, key=lambda x: x != role):
            rem = deadline - time.perf_counter()
            ok = rem > 0 and self.children[r].wait_replies(expected[r], timeout=rem)
            if r == role:
                if ok:
                    self.same_tick_hits += 1
                else:
                    self.live_wait_timeouts += 1
        self.last_wait_s = time.perf_counter() - t0

    def _poll(self):
        for r, child in self.children.items():
            inp = child.poll_input()
            if inp is not None:
                self._last[r] = inp.controller_state
                self._age[r] = 0
            else:
                self._age[r] = self._age.get(r, 0) + 1

    def _step_passthrough(self, packet, ball_prediction) -> flat.ControllerState:
        self.last_wait_s = 0.0
        role = self.driver
        self._exchange(packet, ball_prediction, role)
        self._poll()
        cs = self._last.get(role)
        return cs if cs is not None else flat.ControllerState()

    def step(self, packet: flat.GamePacket, ball_prediction=None) -> flat.ControllerState:
        if self.passthrough:
            return self._step_passthrough(packet, ball_prediction)
        self.last_wait_s = 0.0
        car, ball = views_from_packet(packet, self.index)
        role = self.router.step(car, ball, context_from_packet(packet, self.index, ball))
        role = self.aliases.get(role, role)     # which child drives this role
        delayed, delayed_bp = self._delay.push((packet, ball_prediction))   # prediction ages with its packet
        self._exchange(delayed, delayed_bp, role)
        self._poll()
        self.driver = self._pick_driver(role)
        cs = self._last.get(self.driver)
        if cs is None:
            return flat.ControllerState()
        if not self._throttle_noop:
            cs = _to_flat(self._throttle.apply(_to_controls(cs)))
        if self.cfg.quirks.any():
            q = apply_quirks(cs, car, ball, self.cfg.quirks)
            if q is not cs:
                self.quirk_edits += 1
            cs = q
        return cs
