"""Multi-process input multiplexer: routes one car between several child bots."""
from dataclasses import dataclass, field

from rlbot import flat
from meta_agent.obs_delay import ObsDelayBuffer
from meta_agent.router import BallView, CarView, Role, Router, RouterConfig
from meta_agent.throttle import Controls, Throttle, ThrottleConfig


@dataclass
class MuxConfig:
    router: RouterConfig = field(default_factory=RouterConfig)
    throttle: ThrottleConfig = field(default_factory=ThrottleConfig)
    obs_delay_ticks: int = 0
    max_delay_ticks: int = 60
    seed: int = 0
    lockstep: bool = False        # headless sim: wait for child inputs (see step)
    stale_ticks: int = 60         # active child silent this long (0.5 s at 120 Hz) -> drive with a child that still answers


def views_from_packet(packet: flat.GamePacket, index: int):
    p = packet.players[index]
    loc, vel = p.physics.location, p.physics.velocity
    car = CarView(team=p.team, pos=(loc.x, loc.y, loc.z), vel=(vel.x, vel.y, vel.z), boost=p.boost,
                  has_wheel_contact=p.air_state == flat.AirState.OnGround)
    b = packet.balls[0].physics
    ball = BallView(pos=(b.location.x, b.location.y, b.location.z), vel=(b.velocity.x, b.velocity.y, b.velocity.z))
    return car, ball


def _to_controls(cs: flat.ControllerState) -> Controls:
    return Controls(cs.throttle, cs.steer, cs.pitch, cs.yaw, cs.roll, cs.jump, cs.boost, cs.handbrake, cs.use_item)


def _to_flat(c: Controls) -> flat.ControllerState:
    return flat.ControllerState(c.throttle, c.steer, c.pitch, c.yaw, c.roll, c.jump, c.boost, c.handbrake, c.use_item)


class Mux:
    """`children` maps Role -> object with send_packet(packet) and poll_input() -> PlayerInput | None."""

    def __init__(self, children: dict, cfg: MuxConfig, player_index: int):
        self.children, self.cfg, self.index = children, cfg, player_index
        self.router = Router(cfg.router, set(children))
        self._delay = ObsDelayBuffer(cfg.max_delay_ticks, cfg.obs_delay_ticks)
        self._throttle = Throttle(cfg.throttle, cfg.seed)
        self._last: dict = {}
        self._expect: dict = {}                 # lockstep: replies each child owes after the last send
        self._age: dict = {r: 0 for r in children}   # ticks since each child's last fresh input
        self.fallback_ticks = 0                 # ticks driven by another child because the active one was silent
        self.stale_events: dict = {}            # role name -> times it went silent while active
        self.driver: Role = self.router.role    # child whose controls were actually used last tick
        self._was_stale = False

    @property
    def active_role(self) -> Role:
        return self.router.role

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

    def step(self, packet: flat.GamePacket) -> flat.ControllerState:
        car, ball = views_from_packet(packet, self.index)
        role = self.router.step(car, ball)
        delayed = self._delay.push(packet)
        if not self.cfg.lockstep:
            for r, child in self.children.items():
                try:
                    child.send_packet(delayed)
                except OSError:                 # dead child: its input goes stale and _pick_driver drives with another
                    pass
        for r, child in self.children.items():
            if self.cfg.lockstep and r in self._expect:
                # headless sim only: it runs faster than real time, so wait for the answer to the PREVIOUS tick; that is
                # the same one-tick latency the real game gives children that answer within 8 ms
                child.wait_replies(self._expect[r])
            inp = child.poll_input()
            if inp is not None:
                self._last[r] = inp.controller_state
                self._age[r] = 0
            else:
                self._age[r] = self._age.get(r, 0) + 1
        if self.cfg.lockstep:
            for r, child in self.children.items():
                self._expect[r] = child.replies + 1
                child.send_packet(delayed)
        self.driver = self._pick_driver(role)
        cs = self._last.get(self.driver)
        controls = _to_controls(cs) if cs is not None else Controls()
        return _to_flat(self._throttle.apply(controls))
