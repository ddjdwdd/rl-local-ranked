from meta_agent.throttle import Controls, Throttle, ThrottleConfig


def c(steer=0.0, jump=False, boost=False):
    return Controls(steer=steer, jump=jump, boost=boost)


def test_passthrough_by_default():
    t = Throttle(ThrottleConfig(), seed=1)
    assert t.apply(c(steer=0.5)).steer == 0.5


def test_tick_skip_holds_last_action():
    t = Throttle(ThrottleConfig(skip=3), seed=1)
    outs = [t.apply(c(steer=s / 10)).steer for s in range(6)]
    assert outs == [0.0, 0.0, 0.0, 0.3, 0.3, 0.3]


def test_reaction_delay_shifts_actions():
    t = Throttle(ThrottleConfig(reaction_ticks=2), seed=1)
    outs = [t.apply(c(steer=s / 10)).steer for s in range(5)]
    assert outs == [0.0, 0.0, 0.0, 0.1, 0.2]


def test_analog_noise_is_seeded_and_clamped():
    cfg = ThrottleConfig(analog_noise=0.3)
    a = [Throttle(cfg, seed=7).apply(c(steer=0.9)).steer for _ in range(3)]
    b = [Throttle(cfg, seed=7).apply(c(steer=0.9)).steer for _ in range(3)]
    assert a == b and all(-1.0 <= v <= 1.0 for v in a)
    assert any(v != 0.9 for v in a)


def test_button_drop_probability_one_drops_buttons():
    t = Throttle(ThrottleConfig(button_drop=1.0), seed=1)
    out = t.apply(c(jump=True, boost=True))
    assert out.jump is False and out.boost is False
