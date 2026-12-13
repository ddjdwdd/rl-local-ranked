from rlbot import flat

from meta_agent.kickoff import Kickoff
from meta_agent.tests.test_demo_sense import V, car


def packet(players, phase=flat.MatchPhase.Kickoff):
    return flat.GamePacket(players=players, balls=[flat.BallInfo(physics=flat.Physics(location=V(0, 0, 93)))],
                           match_info=flat.MatchInfo(match_phase=phase))


BASE = flat.ControllerState(throttle=0.25)


def at(dist):
    return packet([car((-dist, 0), (0, 0), 0), car((3000, 0), (0, 0), 1)])


def test_styles_by_rank():
    assert Kickoff("B2", 0).style == "drive" and Kickoff("S1", 0).style == "front"
    assert Kickoff("P3", 0).style == "diagonal"
    assert Kickoff("D1", 0).style is None and Kickoff("GC1", 0).style is None and Kickoff("SSL", 0).style is None
    assert Kickoff(None, 0).style is None
    assert Kickoff("D1", 0).apply(BASE, at(3000)).throttle == 0.25


def test_bronze_drives_straight_without_boost_or_flip():
    k = Kickoff("B1", 0, seed=1)
    for d in (3000, 1500, 600, 200):
        out = k.apply(BASE, at(d))
        assert out.throttle == 1.0 and not out.boost and not out.jump


def test_plat_boosts_then_diagonal_flips_and_hands_back():
    k = Kickoff("P2", 0, seed=1)
    first = k.apply(BASE, at(3000))
    assert first.boost and not first.jump
    outs = [k.apply(BASE, at(600)) for _ in range(20)]
    assert any(o.jump and o.pitch == -1.0 and o.yaw != 0 for o in outs) and k.stats["flips"] == 1
    after = k.apply(BASE, packet([car((-100, 0), (0, 0), 0)], phase=flat.MatchPhase.Active))
    assert after.throttle == 0.25 and k.tick is None


def test_only_the_closest_teammate_is_scripted():
    k = Kickoff("G2", 1, seed=1)
    p = packet([car((-2000, 0), (0, 0), 0), car((-4000, 0), (0, 0), 0)])
    assert k.apply(BASE, p).throttle == 0.25 and k.stats["scripted"] == 0


def test_next_kickoff_after_a_goal_is_scripted_again():
    k = Kickoff("S2", 0, seed=1)
    k.apply(BASE, at(3000))
    k.apply(BASE, packet([car((-100, 0), (0, 0), 0)], phase=flat.MatchPhase.Active))
    k.apply(BASE, packet([car((-100, 0), (0, 0), 0)], phase=flat.MatchPhase.GoalScored))
    assert k.apply(BASE, at(3000)).throttle == 1.0 and k.stats["scripted"] == 2
