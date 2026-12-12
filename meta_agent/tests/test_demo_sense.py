import math

from rlbot import flat

from meta_agent.demo_sense import DemoSense, tier_prob


def V(x, y, z=17.0):
    return flat.Vector3(x, y, z)


def car(pos, vel, team, yaw=0.0, boost=50.0, demo=0.0, ground=True):
    return flat.PlayerInfo(physics=flat.Physics(location=V(*pos), rotation=flat.Rotator(0, yaw, 0), velocity=V(*vel),
                                                angular_velocity=V(0, 0, 0)),
                           team=team, boost=boost, demolished_timeout=demo,
                           air_state=flat.AirState.OnGround if ground else flat.AirState.InAir)


def packet(players, ball=(0.0, 4000.0, 93.0)):
    return flat.GamePacket(players=players, balls=[flat.BallInfo(physics=flat.Physics(location=V(*ball)))],
                           match_info=flat.MatchInfo(match_phase=flat.MatchPhase.Active))


def sure(tier="SSL"):
    d = DemoSense(tier, 0, seed=1)
    d.p = 1.0
    return d


def test_equal_probability_rises_with_tier():
    assert tier_prob("B1") == 0.0 and tier_prob("P3") == 0.0 and tier_prob("D1") > 0.4 and abs(tier_prob("SSL") - 0.75) < 1e-9 and tier_prob("D1") < tier_prob("C1")


def test_hops_over_incoming_supersonic_car():
    d = sure()
    p = packet([car((0, 0), (0, 0), 0), car((-500, 0), (2300, 0), 1)])
    out = d.apply(flat.ControllerState(throttle=1.0), p)
    assert out.jump and d.stats["dodges"] == 1
    assert d.apply(flat.ControllerState(), p).jump      # keeps holding a few ticks


def test_slow_car_is_no_threat():
    d = sure()
    out = d.apply(flat.ControllerState(), packet([car((0, 0), (0, 0), 0), car((-500, 0), (1500, 0), 1)]))
    assert not out.jump and d.stats["dodge_chances"] == 0


def test_drives_into_opponent_ahead_when_ball_far():
    d = sure()
    p = packet([car((0, 0), (1900, 0), 0, yaw=0.0), car((1000, 100), (0, 0), 1)], ball=(-3000, -4000, 93))
    out = d.apply(flat.ControllerState(throttle=0.2), p)
    assert d.stats["demo_attempts"] == 1
    out = d.apply(flat.ControllerState(throttle=0.2), p)
    assert out.throttle == 1.0 and out.boost and out.steer > 0


def test_no_demo_when_ball_close():
    d = sure()
    p = packet([car((0, 0), (1900, 0), 0), car((1000, 0), (0, 0), 1)], ball=(500, 0, 93))
    d.apply(flat.ControllerState(), p)
    assert d.stats["demo_chances"] == 0


def test_respawn_side_steers_and_self_corrects():
    d = sure()
    for _ in range(2):   # ball on +x, both respawns land on -x -> mapping flips
        out = d.apply(flat.ControllerState(), packet([car((0, -4000), (0, 0), 0, demo=2.0)], ball=(2000, 0, 93)))
        assert out.steer == -1.0 * d.steer_sign
        d.apply(flat.ControllerState(), packet([car((-2000, -4600), (0, 0), 0)], ball=(2000, 0, 93)))
    assert d.steer_sign == -1.0 and d.stats["respawn_choices"] == 2


def test_no_dodge_below_d1():
    d = DemoSense("P3", 0, seed=1)
    out = d.apply(flat.ControllerState(), packet([car((0, 0), (0, 0), 0), car((-500, 0), (2300, 0), 1)]))
    assert not out.jump and d.stats["dodges"] == 0


def test_rules_use_2s_equivalent_in_1v1():
    from meta_agent.skill_limits import equiv_2s
    assert equiv_2s("P1", "1v1") == "P3" and equiv_2s("P2", "1v1") == "D2" and equiv_2s("D1", "1v1") == "C2"
    assert equiv_2s("P1", "2v2") == "P1" and equiv_2s("GC1", "1v1") == "SSL" and equiv_2s("S2", "1v1") == "S2"
    assert tier_prob(equiv_2s("P1", "1v1")) == 0 and tier_prob(equiv_2s("P2", "1v1")) > 0
