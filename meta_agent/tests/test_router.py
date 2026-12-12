import pytest

from meta_agent.router import BallView, CarView, Role, Router, RouterConfig, RouterContext

ALL = {Role.BASE, Role.GROUND, Role.AERIAL, Role.DEFENSE}


def mirror(team, pos):
    """Blue-frame (team 0) position -> the same situation for `team`."""
    return pos if team == 0 else (pos[0], -pos[1], pos[2])


def car(team=0, pos=(0, 0, 17), boost=60, wheels=True, vel=(0, 0, 0)):
    return CarView(team=team, pos=mirror(team, pos), vel=mirror(team, vel), boost=boost, has_wheel_contact=wheels)


def ball(team=0, pos=(0, 1000, 93), vel=(0, 0, 0)):
    return BallView(pos=mirror(team, pos), vel=mirror(team, vel))


def ctx(team=0, opps=((0, 4000, 17),), kickoff=False):
    return RouterContext(opponents=tuple(mirror(team, o) for o in opps), kickoff=kickoff)


def run(router, c, b, ticks, x=None):
    return [router.step(c, b, x or ctx(c.team)) for _ in range(ticks)]


def settle(router, c, b, target, x=None, limit=100):
    for _ in range(limit):
        if router.step(c, b, x or ctx(c.team)) == target:
            return
    raise AssertionError("never reached " + str(target))


NEAR = dict(pos=(0, 800, 17))          # 200 uu from the default ball: possession
BOTH = pytest.mark.parametrize("team", [0, 1])


def test_starts_in_base_role():
    assert Router(RouterConfig(), ALL).step(car(), ball(), ctx()) == Role.BASE


@BOTH
def test_neutral_play_stays_base(team):
    r = Router(RouterConfig(), ALL)
    assert set(run(r, car(team, pos=(-2000, -1000, 17)), ball(team), 60)) == {Role.BASE}


@BOTH
def test_possession_selects_ground(team):
    r = Router(RouterConfig(), ALL)
    assert run(r, car(team, **NEAR), ball(team), 30)[-1] == Role.GROUND


@BOTH
def test_possession_exit_hysteresis(team):
    r = Router(RouterConfig(), ALL)
    settle(r, car(team, **NEAR), ball(team), Role.GROUND)
    run(r, car(team, **NEAR), ball(team), 30)
    # 400 uu: outside enter (320) but inside exit (460) -> keeps GROUND
    assert set(run(r, car(team, pos=(0, 600, 17)), ball(team), 40)) == {Role.GROUND}
    assert run(r, car(team, pos=(0, 400, 17)), ball(team), 2)[-1] == Role.BASE   # 600 uu -> leaves


def test_ground_needs_low_ball_and_wheels():
    r = Router(RouterConfig(), ALL)
    assert Role.GROUND not in run(r, car(pos=(0, 950, 17)), ball(pos=(0, 1000, 300)), 40)   # ball too high


def test_hysteresis_blocks_switch_before_28_ticks():
    r = Router(RouterConfig(), ALL)
    settle(r, car(**NEAR), ball(), Role.GROUND)
    hi = ball(pos=(0, 1000, 900))
    out = run(r, car(**NEAR), hi, 27)
    assert set(out) == {Role.GROUND}
    assert r.step(car(**NEAR), hi, ctx()) == Role.AERIAL


def test_configurable_hysteresis():
    r = Router(RouterConfig(hysteresis_ticks=5), ALL)
    settle(r, car(**NEAR), ball(), Role.GROUND)
    out = run(r, car(**NEAR), ball(pos=(0, 1000, 900)), 5)
    assert out[:4] == [Role.GROUND] * 4 and out[4] == Role.AERIAL


def test_airborne_lock_freezes_role_until_landing():
    r = Router(RouterConfig(), ALL)
    settle(r, car(**NEAR), ball(), Role.GROUND)
    run(r, car(**NEAR), ball(), 30)
    out = run(r, car(wheels=False, pos=(0, 800, 500)), ball(pos=(0, 1000, 900)), 80)
    assert set(out) == {Role.GROUND}
    assert r.step(car(**NEAR), ball(pos=(0, 1000, 900)), ctx()) == Role.AERIAL


@BOTH
def test_aerial_high_ball_with_boost_when_first(team):
    r = Router(RouterConfig(), ALL)
    assert run(r, car(team, **NEAR), ball(team, pos=(0, 1000, 900)), 30)[-1] == Role.AERIAL


def test_aerial_needs_boost():
    r = Router(RouterConfig(aerial_min_boost=30), ALL)
    assert Role.AERIAL not in run(r, car(boost=5, **NEAR), ball(pos=(0, 1000, 900)), 40)


def test_aerial_needs_to_be_closer_than_nearest_opponent():
    r = Router(RouterConfig(), ALL)
    far_car = car(pos=(0, -2000, 17))
    out = run(r, far_car, ball(pos=(0, 1000, 900)), 40, ctx(opps=((0, 1200, 17),)))
    assert Role.AERIAL not in out


def test_aerial_on_side_wall():
    r = Router(RouterConfig(), ALL)
    out = run(r, car(pos=(4000, 500, 600)), ball(pos=(3000, 1000, 93)), 40)
    assert out[-1] == Role.AERIAL


@BOTH
def test_defense_in_own_third(team):
    r = Router(RouterConfig(), ALL)
    out = run(r, car(team, pos=(0, -3500, 17)), ball(team, pos=(0, -3800, 93), vel=(0, -800, 0)), 40)
    assert out[-1] == Role.DEFENSE


@BOTH
def test_defense_fast_ball_at_own_net_when_goal_side(team):
    r = Router(RouterConfig(), ALL)
    out = run(r, car(team, pos=(0, -1500, 17)), ball(team, pos=(0, -500, 93), vel=(0, -1500, 0)), 40)
    assert out[-1] == Role.DEFENSE


@BOTH
def test_defense_fast_ball_recovering_back(team):
    r = Router(RouterConfig(), ALL)
    out = run(r, car(team, pos=(0, 0, 17), vel=(0, -1200, 0)), ball(team, pos=(0, -800, 93), vel=(0, -1500, 0)), 40)
    assert out[-1] == Role.DEFENSE


@BOTH
def test_no_defense_ball_in_attacking_half(team):
    r = Router(RouterConfig(), ALL)
    out = run(r, car(team, pos=(0, 3500, 17)), ball(team, pos=(0, 3800, 93), vel=(0, -800, 0)), 40)
    assert Role.DEFENSE not in out


def test_fast_ball_but_car_upfield_and_not_recovering_is_not_defense():
    r = Router(RouterConfig(), ALL)
    out = run(r, car(pos=(0, 500, 17), vel=(0, 300, 0)), ball(pos=(0, -500, 93), vel=(0, -1500, 0)), 40)
    assert Role.DEFENSE not in out


def test_defense_depth_is_per_archetype():
    deep, early = Router(RouterConfig(defense_depth_y=3800), ALL), Router(RouterConfig(defense_depth_y=1500), ALL)
    c, b = car(pos=(-2500, -2500, 17)), ball(pos=(0, -2000, 93))
    assert Role.DEFENSE not in run(deep, c, b, 40)
    assert run(early, c, b, 40)[-1] == Role.DEFENSE


def test_priority_order_per_archetype():
    """Ball high in own third, car first to it with boost: default priority defends, aerial style goes up."""
    c, b = car(pos=(0, -3600, 17)), ball(pos=(0, -3800, 700))
    assert run(Router(RouterConfig(), ALL), c, b, 40)[-1] == Role.DEFENSE
    aer = Router(RouterConfig(priority=("AERIAL", "DEFENSE", "GROUND")), ALL)
    assert run(aer, c, b, 40)[-1] == Role.AERIAL


def test_triggered_but_missing_role_tries_next_then_base():
    r = Router(RouterConfig(), {Role.BASE, Role.GROUND})
    assert set(run(r, car(**NEAR), ball(pos=(0, 1000, 900)), 40)) == {Role.BASE}
    assert run(r, car(**NEAR), ball(), 40)[-1] == Role.GROUND


def test_missing_role_falls_back_to_base():
    r = Router(RouterConfig(), {Role.BASE})
    assert set(run(r, car(**NEAR), ball(pos=(0, 1000, 900)), 40)) == {Role.BASE}


@BOTH
def test_kickoff_switches_at_once_and_holds_hysteresis_after(team):
    r = Router(RouterConfig(kickoff_role="GROUND"), ALL)
    run(r, car(team, pos=(-2000, -1000, 17)), ball(team), 5)
    k = ctx(team, kickoff=True)
    assert r.step(car(team, pos=(0, -4608, 17)), ball(team, pos=(0, 0, 93)), k) == Role.GROUND
    run(r, car(team, pos=(0, -4608, 17)), ball(team, pos=(0, 0, 93)), 100, k)
    after = run(r, car(team, pos=(-2000, -1000, 17)), ball(team), 27)
    assert set(after) == {Role.GROUND}       # no switch away mid 50/50
    assert r.step(car(team, pos=(-2000, -1000, 17)), ball(team), ctx(team)) == Role.BASE


def test_kickoff_prefers_kickoff_child_else_base():
    assert Router(RouterConfig(kickoff_role="GROUND"), ALL | {Role.KICKOFF}).step(car(), ball(), ctx(kickoff=True)) == Role.KICKOFF
    assert Router(RouterConfig(), ALL).step(car(), ball(), ctx(kickoff=True)) == Role.BASE
    assert Router(RouterConfig(kickoff_role="AERIAL"), {Role.BASE}).step(car(), ball(), ctx(kickoff=True)) == Role.BASE


def test_from_tuning_reads_router_block_and_hysteresis():
    cfg = RouterConfig.from_tuning({"switch_hysteresis_ticks": 20,
                                    "router": {"aerial_ball_z": 350, "priority": ["AERIAL", "GROUND", "DEFENSE"],
                                               "kickoff_role": "GROUND"}})
    # aerial bias (user 2026-12-12): ball height x0.6, min boost -15 (floor 10), AERIAL before GROUND
    assert cfg.hysteresis_ticks == 20 and cfg.aerial_ball_z == 350 * 0.6 and cfg.priority == ("AERIAL", "GROUND", "DEFENSE")
    d = RouterConfig.from_tuning(None)
    assert d.aerial_ball_z == 300 and d.aerial_min_boost == 15 and d.priority == ("DEFENSE", "AERIAL", "GROUND")
    g = RouterConfig.from_tuning({"router": {"priority": ["GROUND", "DEFENSE", "AERIAL"], "aerial_min_boost": 20}})
    assert g.priority == ("AERIAL", "GROUND", "DEFENSE") and g.aerial_min_boost == 10
    with pytest.raises(KeyError):
        RouterConfig.from_tuning({"router": {"aerial_z": 1}})
    with pytest.raises(ValueError):
        Router(RouterConfig(priority=("FLY",)), ALL)


def test_ball_on_side_wall_triggers_aerial_for_wall_setups():
    r = Router(RouterConfig(), ALL)
    car = CarView(pos=(3000.0, 0.0, 17.0), vel=(0.0, 0.0, 0.0), boost=50.0, has_wheel_contact=True, team=0)
    ball = BallView(pos=(3600.0, 200.0, 300.0), vel=(0.0, 0.0, 0.0))
    assert r.desired(car, ball, RouterContext(opponents=[(-3000.0, 0.0, 17.0)])) == Role.AERIAL
    mid = BallView(pos=(0.0, 200.0, 200.0), vel=(0.0, 0.0, 0.0))
    assert r.desired(car, mid, RouterContext(opponents=[(-3000.0, 0.0, 17.0)])) != Role.AERIAL
