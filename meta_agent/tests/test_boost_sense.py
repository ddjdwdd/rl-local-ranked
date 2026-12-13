import math

from rlbot import flat

from meta_agent.boost_sense import BoostSense
from meta_agent.tests.test_demo_sense import V, car

FIELD = flat.FieldInfo(boost_pads=[flat.BoostPad(location=V(300, -3000, 70)), flat.BoostPad(location=V(0, 3000, 70))])
BACK = -math.pi / 2          # facing our goal (team 0)


def packet(boost=0.0, opp=(0, -500), ball=(0, -500, 93), vel=(0, 0, 0), active=(True, True)):
    return flat.GamePacket(
        players=[car((0, -2000), (0, -800), 0, yaw=BACK, boost=boost), car(opp, (0, 0), 1)],
        balls=[flat.BallInfo(physics=flat.Physics(location=V(*ball), velocity=V(*vel)))],
        boost_pads=[flat.BoostPadState(is_active=a) for a in active],
        match_info=flat.MatchInfo(match_phase=flat.MatchPhase.Active))


MODEL = flat.ControllerState(throttle=0.3, boost=True, jump=True)


def test_takes_goal_side_pad_when_empty_and_opponent_is_first():
    b = BoostSense("D3", 0, FIELD)
    out = b.apply(MODEL, packet())
    assert out.throttle == 1.0 and out.steer > 0 and not out.jump and not out.boost and b.stats["boost_runs"] == 1


def test_model_kept_with_boost_or_when_first_to_ball_or_save_needed():
    b = BoostSense("D3", 0, FIELD)
    assert b.apply(MODEL, packet(boost=50)).throttle == MODEL.throttle
    assert b.apply(MODEL, packet(opp=(0, 4000))).jump                                    # we are first
    assert b.apply(MODEL, packet(ball=(0, -3500, 93), vel=(0, -1500, 0), opp=(0, -3400))).jump    # shot on our net
    assert b.apply(MODEL, packet(active=(False, True))).jump                             # pad taken
    assert b.stats["boost_runs"] == 0


def test_only_from_diamond():
    assert BoostSense("P3", 0, FIELD).apply(MODEL, packet()).jump
