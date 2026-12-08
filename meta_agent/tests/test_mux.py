from rlbot import flat
from meta_agent.mux import Mux, MuxConfig, views_from_packet
from meta_agent.router import Role, RouterConfig
from meta_agent.synth import make_game_packet
from meta_agent.throttle import ThrottleConfig


class FakeChild:
    """Implements the child protocol used by Mux: send_packet / poll_input."""
    def __init__(self, throttle):
        self.throttle, self.received, self.reply = throttle, [], True

    def send_packet(self, packet):
        self.received.append(packet.match_info.frame_num)

    def poll_input(self):
        if not self.reply:
            return None
        return flat.PlayerInput(0, flat.ControllerState(throttle=self.throttle))


def make(children, **kw):
    return Mux(children, MuxConfig(router=RouterConfig(), **kw), player_index=0)


def ground_packet(frame, **kw):
    return make_game_packet(frame, ball_pos=(0, 1000, 93), **kw)


def settle(mux, frame0=1, n=40, **kw):
    out = None
    for f in range(frame0, frame0 + n):
        out = mux.step(ground_packet(f, **kw))
    return out


def test_views_from_packet_maps_fields_and_wheel_contact():
    car, ball = views_from_packet(make_game_packet(1, car_pos=(1, 2, 3), ball_pos=(4, 5, 6), airborne=True, boost=33.0), 0)
    assert car.pos == (1.0, 2.0, 3.0) and ball.pos == (4.0, 5.0, 6.0)
    assert car.boost == 33.0 and car.has_wheel_contact is False and car.team == 0


def test_only_active_childs_controls_are_forwarded():
    mux = make({Role.BASE: FakeChild(0.1), Role.GROUND: FakeChild(0.9)})
    out = settle(mux)
    assert out.throttle == 0.9  # ground ball -> GROUND after dwell


def test_every_child_receives_every_packet_to_stay_warm():
    kids = {Role.BASE: FakeChild(0.1), Role.GROUND: FakeChild(0.9)}
    mux = make(kids)
    settle(mux, n=10)
    assert kids[Role.BASE].received == kids[Role.GROUND].received == list(range(1, 11))


def test_missing_reply_reuses_last_controls_of_active_child():
    kids = {Role.BASE: FakeChild(0.1), Role.GROUND: FakeChild(0.9)}
    mux = make(kids)
    settle(mux)
    kids[Role.GROUND].reply = False
    assert mux.step(ground_packet(100)).throttle == 0.9


def test_silent_active_child_falls_back_to_base_after_stale_ticks():
    kids = {Role.BASE: FakeChild(0.1), Role.GROUND: FakeChild(0.9)}
    mux = make(kids, stale_ticks=10)
    settle(mux)
    kids[Role.GROUND].reply = False
    outs = [mux.step(ground_packet(100 + i)).throttle for i in range(12)]
    assert outs[0] == 0.9 and outs[-1] == 0.1      # held last controls briefly, then BASE drives
    assert mux.driver == Role.BASE and mux.active_role == Role.GROUND
    assert mux.stale_events == {"GROUND": 1} and mux.fallback_ticks >= 1
    kids[Role.GROUND].reply = True
    assert mux.step(ground_packet(200)).throttle == 0.9 and mux.driver == Role.GROUND


def test_dead_child_send_error_does_not_crash():
    class Dead(FakeChild):
        def send_packet(self, packet):
            raise OSError("closed")
    kids = {Role.BASE: FakeChild(0.1), Role.GROUND: Dead(0.9)}
    kids[Role.GROUND].reply = False
    mux = make(kids, stale_ticks=5)
    assert settle(mux).throttle == 0.1


def test_no_reply_ever_gives_neutral_controls():
    kid = FakeChild(1.0); kid.reply = False
    out = make({Role.BASE: kid}).step(ground_packet(1))
    assert out.throttle == 0.0 and out.jump is False


def test_observation_delay_feeds_children_older_packets():
    kid = FakeChild(0.5)
    mux = make({Role.BASE: kid}, obs_delay_ticks=3)
    for f in range(1, 9):
        mux.step(ground_packet(f))
    assert kid.received[3:] == [1, 2, 3, 4, 5]


def test_airborne_lock_keeps_role_until_landing():
    kids = {Role.BASE: FakeChild(0.1), Role.GROUND: FakeChild(0.9), Role.AERIAL: FakeChild(0.5)}
    mux = make(kids)
    settle(mux)  # GROUND
    out = None
    for f in range(200, 260):
        out = mux.step(make_game_packet(f, ball_pos=(0, 1000, 900), airborne=True, car_pos=(0, 0, 400)))
    assert out.throttle == 0.9
    out = mux.step(make_game_packet(300, ball_pos=(0, 1000, 900)))
    assert out.throttle == 0.5


def test_throttle_applies_to_output():
    mux = make({Role.BASE: FakeChild(0.4)}, throttle=ThrottleConfig(button_drop=0.0, analog_noise=0.0, reaction_ticks=2))
    outs = [mux.step(ground_packet(f)).throttle for f in range(1, 5)]
    assert outs[:2] == [0.0, 0.0] and outs[2] == 0.4


def test_active_role_property_reflects_router():
    mux = make({Role.BASE: FakeChild(0.1), Role.GROUND: FakeChild(0.9)})
    assert mux.active_role == Role.BASE
    settle(mux)
    assert mux.active_role == Role.GROUND
