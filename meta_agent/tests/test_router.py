from meta_agent.router import Router, RouterConfig, CarView, BallView, Role

ALL = {Role.BASE, Role.GROUND, Role.AERIAL, Role.DEFENSE}


def car(team=0, pos=(0, 0, 17), boost=60, wheels=True, vel=(0, 0, 0)):
    return CarView(team=team, pos=pos, vel=vel, boost=boost, has_wheel_contact=wheels)


def ball(pos=(0, 1000, 93), vel=(0, 0, 0)):
    return BallView(pos=pos, vel=vel)


def run(router, c, b, ticks):
    return [router.step(c, b) for _ in range(ticks)]


def settle(router, c, b, target, limit=100):
    """Step until the router first returns `target`; the switch happens on the last step."""
    for _ in range(limit):
        if router.step(c, b) == target:
            return
    raise AssertionError("never reached " + str(target))


def test_starts_in_base_role():
    r = Router(RouterConfig(), ALL)
    assert r.step(car(), ball()) == Role.BASE


def test_ground_ball_selects_ground_after_dwell():
    r = Router(RouterConfig(), ALL)
    out = run(r, car(), ball(), 30)
    assert out[-1] == Role.GROUND


def test_hysteresis_blocks_switch_before_28_ticks():
    r = Router(RouterConfig(), ALL)
    settle(r, car(), ball(), Role.GROUND)
    out = run(r, car(), ball(pos=(0, 1000, 900)), 27)  # wants AERIAL
    assert set(out) == {Role.GROUND}
    assert r.step(car(), ball(pos=(0, 1000, 900))) == Role.AERIAL


def test_airborne_lock_freezes_role_until_landing():
    r = Router(RouterConfig(), ALL)
    settle(r, car(), ball(), Role.GROUND)
    run(r, car(), ball(), 30)
    out = run(r, car(wheels=False, pos=(0, 0, 500)), ball(pos=(0, 1000, 900)), 80)
    assert set(out) == {Role.GROUND}
    assert r.step(car(), ball(pos=(0, 1000, 900))) == Role.AERIAL


def test_aerial_needs_boost_otherwise_ground():
    r = Router(RouterConfig(aerial_min_boost=30), ALL)
    out = run(r, car(boost=5), ball(pos=(0, 1000, 900)), 40)
    assert Role.AERIAL not in out


def test_defense_in_own_third_blue_defends_negative_y():
    r = Router(RouterConfig(), ALL)
    out = run(r, car(team=0, pos=(0, -3500, 17)), ball(pos=(0, -3800, 93), vel=(0, -800, 0)), 40)
    assert out[-1] == Role.DEFENSE


def test_defense_mirrored_for_orange():
    r = Router(RouterConfig(), ALL)
    out = run(r, car(team=1, pos=(0, 3500, 17)), ball(pos=(0, 3800, 93), vel=(0, 800, 0)), 40)
    assert out[-1] == Role.DEFENSE


def test_no_defense_in_attacking_half():
    r = Router(RouterConfig(), ALL)
    out = run(r, car(team=0, pos=(0, 3500, 17)), ball(pos=(0, 3800, 93), vel=(0, -800, 0)), 40)
    assert Role.DEFENSE not in out


def test_missing_role_falls_back_to_base():
    r = Router(RouterConfig(), {Role.BASE})
    out = run(r, car(), ball(pos=(0, 1000, 900)), 40)
    assert set(out) == {Role.BASE}
