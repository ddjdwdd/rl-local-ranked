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

    @property
    def active_role(self) -> Role:
        return self.router.role

    def step(self, packet: flat.GamePacket) -> flat.ControllerState:
        car, ball = views_from_packet(packet, self.index)
        role = self.router.step(car, ball)
        delayed = self._delay.push(packet)
        if not self.cfg.lockstep:
            for r, child in self.children.items():
                child.send_packet(delayed)
        for r, child in self.children.items():
            if self.cfg.lockstep and r in self._expect:
                # headless sim only: it runs faster than real time, so wait for the answer to the PREVIOUS tick; that is
                # the same one-tick latency the real game gives children that answer within 8 ms
                child.wait_replies(self._expect[r])
            inp = child.poll_input()
            if inp is not None:
                self._last[r] = inp.controller_state
        if self.cfg.lockstep:
            for r, child in self.children.items():
                self._expect[r] = child.replies + 1
                child.send_packet(delayed)
        cs = self._last.get(role)
        controls = _to_controls(cs) if cs is not None else Controls()
        return _to_flat(self._throttle.apply(controls))
