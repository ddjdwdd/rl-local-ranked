import pytest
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
    kw.setdefault("car_pos", (0, 800, 17))       # 200 uu from the ball: possession -> GROUND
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
        out = mux.step(make_game_packet(f, ball_pos=(0, 1000, 900), airborne=True, car_pos=(0, 800, 400)))
    assert out.throttle == 0.9
    out = mux.step(make_game_packet(300, ball_pos=(0, 1000, 900), car_pos=(0, 800, 17)))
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


# ---------------------------------------------------------------- 2026-12-09: passthrough, prediction, kickoff, quirks
from meta_agent.mux import context_from_packet  # noqa: E402
from meta_agent.quirks import QuirkConfig, apply_quirks  # noqa: E402
from meta_agent.router import BallView, CarView  # noqa: E402


class BpChild(FakeChild):
    def __init__(self, throttle):
        super().__init__(throttle)
        self.bps = []

    def send_ball_prediction(self, bp):
        self.bps.append(bp)


def test_single_child_no_delay_is_passthrough_and_skips_router():
    kid = FakeChild(0.3)
    mux = make({Role.BASE: kid})
    assert mux.passthrough
    def boom(*a, **k):
        raise AssertionError("router used in passthrough")
    mux.router.step = boom
    assert mux.step(ground_packet(1)).throttle == 0.3 and mux.active_role == Role.BASE


def test_passthrough_returns_child_object_unchanged():
    cs = flat.ControllerState(throttle=0.77, steer=-0.31, pitch=0.5, yaw=0.25, roll=-1.0, jump=True, boost=True)
    class Kid(FakeChild):
        def poll_input(self):
            return flat.PlayerInput(0, cs)
    out = make({Role.BASE: Kid(0)}).step(ground_packet(1))
    assert (out.throttle, out.steer, out.pitch, out.yaw, out.roll, out.jump, out.boost) == (0.77, -0.31, 0.5, 0.25, -1.0, True, True)


def test_no_passthrough_with_delay_throttle_quirks_or_two_children():
    assert not make({Role.BASE: FakeChild(0)}, obs_delay_ticks=2).passthrough
    assert not make({Role.BASE: FakeChild(0)}, throttle=ThrottleConfig(reaction_ticks=1)).passthrough
    assert not make({Role.BASE: FakeChild(0)}, quirks=QuirkConfig(boost_conservation=True)).passthrough
    assert not make({Role.BASE: FakeChild(0), Role.GROUND: FakeChild(1)}).passthrough
    assert not make({Role.BASE: FakeChild(0)}, passthrough=False).passthrough


def test_passthrough_forwards_ball_prediction():
    kid = BpChild(0.1)
    make({Role.BASE: kid}).step(ground_packet(1), ball_prediction="bp1")
    assert kid.bps == ["bp1"] and kid.received == [1]


def test_obs_delay_delays_ball_prediction_with_its_packet():
    kid = BpChild(0.5)
    mux = make({Role.BASE: kid}, obs_delay_ticks=2)
    for f in range(1, 7):
        mux.step(ground_packet(f), ball_prediction=f"bp{f}")
    assert kid.received[2:] == [1, 2, 3, 4]
    assert kid.bps[2:] == ["bp1", "bp2", "bp3", "bp4"]


@pytest.mark.parametrize("phase,kick", [(flat.MatchPhase.Kickoff, True), (flat.MatchPhase.Countdown, True),
                                        (flat.MatchPhase.Active, False)])
def test_context_kickoff_from_match_phase(phase, kick):
    p = make_game_packet(1, ball_pos=(500, 0, 93), match_phase=phase)
    _, b = views_from_packet(p, 0)
    assert context_from_packet(p, 0, b).kickoff is kick


def test_context_kickoff_from_still_center_ball_and_opponents():
    p = make_game_packet(1, ball_pos=(0, 0, 93), ball_vel=(0, 0, 0), opp_pos=(10, 20, 17))
    _, b = views_from_packet(p, 0)
    c = context_from_packet(p, 0, b)
    assert c.kickoff and c.opponents == ((10.0, 20.0, 17.0),)


def test_kickoff_routes_to_kickoff_role_in_mux():
    kids = {Role.BASE: FakeChild(0.1), Role.GROUND: FakeChild(0.9)}
    mux = Mux(kids, MuxConfig(router=RouterConfig(kickoff_role="GROUND")), player_index=0)
    out = mux.step(make_game_packet(1, car_pos=(0, -4608, 17), ball_pos=(0, 0, 93), ball_vel=(0, 0, 0),
                                    match_phase=flat.MatchPhase.Kickoff))
    assert out.throttle == 0.9 and mux.active_role == Role.GROUND


def _car(boost=10, vel=(0, 2250, 0), yaw=1.5708, pos=(0, 0, 17), wheels=True):
    return CarView(team=0, pos=pos, vel=vel, boost=boost, has_wheel_contact=wheels, yaw=yaw)


def test_quirk_boost_conservation():
    cs = flat.ControllerState(throttle=1.0, boost=True)
    q = QuirkConfig(boost_conservation=True)
    assert apply_quirks(cs, _car(), BallView((0, 3000, 93), (0, 0, 0)), q).boost is False
    assert apply_quirks(cs, _car(boost=50), BallView((0, 3000, 93), (0, 0, 0)), q) is cs        # enough boost
    assert apply_quirks(cs, _car(vel=(0, 1500, 0)), BallView((0, 3000, 93), (0, 0, 0)), q) is cs  # not supersonic
    assert apply_quirks(cs, _car(wheels=False), BallView((0, 3000, 93), (0, 0, 0)), q) is cs     # never in the air


def test_quirk_aggression_bias_only_straight_low_ball_approach():
    q = QuirkConfig(aggression_boost_bias=True)
    straight = flat.ControllerState(throttle=1.0, steer=0.0)
    car = _car(boost=60, vel=(0, 1200, 0))
    assert apply_quirks(straight, car, BallView((0, 2500, 93), (0, 0, 0)), q).boost is True
    assert apply_quirks(straight, car, BallView((2500, 0, 93), (0, 0, 0)), q) is straight      # ball off to the side
    assert apply_quirks(straight, car, BallView((0, 2500, 600), (0, 0, 0)), q) is straight     # ball in the air
    assert apply_quirks(straight, car, BallView((0, 600, 93), (0, 0, 0)), q) is straight       # too close
    turning = flat.ControllerState(throttle=1.0, steer=0.5)
    assert apply_quirks(turning, car, BallView((0, 2500, 93), (0, 0, 0)), q) is turning
    after = apply_quirks(straight, car, BallView((0, 2500, 93), (0, 0, 0)), q)
    assert (after.throttle, after.steer, after.pitch, after.jump) == (1.0, 0.0, 0.0, False)   # only boost changed


def test_quirks_off_never_touch_controls():
    cs = flat.ControllerState(throttle=1.0, boost=True)
    assert apply_quirks(cs, _car(), BallView((0, 3000, 93), (0, 0, 0)), QuirkConfig()) is cs
    with pytest.raises(KeyError):
        QuirkConfig.from_tuning({"quirks": {"boost_hog": True}})
