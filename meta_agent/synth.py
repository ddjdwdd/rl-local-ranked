"""Synthetic RLBot v5 data for tests/benchmarks (no game needed)."""
import math
from rlbot import flat

# 34 standard pad locations (source: Nexto's nexto_obs.py BOOST_LOCATIONS)
BOOST_LOCATIONS = [
    (0.0, -4240.0, 70.0), (-1792.0, -4184.0, 70.0), (1792.0, -4184.0, 70.0), (-3072.0, -4096.0, 73.0),
    (3072.0, -4096.0, 73.0), (-940.0, -3308.0, 70.0), (940.0, -3308.0, 70.0), (0.0, -2816.0, 70.0),
    (-3584.0, -2484.0, 70.0), (3584.0, -2484.0, 70.0), (-1788.0, -2300.0, 70.0), (1788.0, -2300.0, 70.0),
    (-2048.0, -1036.0, 70.0), (0.0, -1024.0, 70.0), (2048.0, -1036.0, 70.0), (-3584.0, 0.0, 73.0),
    (-1024.0, 0.0, 70.0), (1024.0, 0.0, 70.0), (3584.0, 0.0, 73.0), (-2048.0, 1036.0, 70.0),
    (0.0, 1024.0, 70.0), (2048.0, 1036.0, 70.0), (-1788.0, 2300.0, 70.0), (1788.0, 2300.0, 70.0),
    (-3584.0, 2484.0, 70.0), (3584.0, 2484.0, 70.0), (0.0, 2816.0, 70.0), (-940.0, 3310.0, 70.0),
    (940.0, 3308.0, 70.0), (-3072.0, 4096.0, 73.0), (3072.0, 4096.0, 73.0), (-1792.0, 4184.0, 70.0),
    (1792.0, 4184.0, 70.0), (0.0, 4240.0, 70.0),
]
PLAYER_IDS = (1001, 1002)


def make_field_info() -> flat.FieldInfo:
    pads = [flat.BoostPad(flat.Vector3(x, y, 8.0 if z > 72 else 0.082), z > 72) for x, y, z in BOOST_LOCATIONS]
    return flat.FieldInfo(boost_pads=pads)


def make_match_config(agent_id: str, name: str, hivemind: bool = False) -> flat.MatchConfiguration:
    me = flat.PlayerConfiguration(flat.CustomBot(name=name, agent_id=agent_id, hivemind=hivemind), 0, PLAYER_IDS[0])
    opp = flat.PlayerConfiguration(flat.PsyonixBot(), 1, PLAYER_IDS[1])
    return flat.MatchConfiguration(player_configurations=[me, opp], game_mode=flat.GameMode.Soccar)


def _phys(x, y, z, vx=0.0, vy=0.0, vz=0.0, yaw=0.0):
    return flat.Physics(flat.Vector3(x, y, z), flat.Rotator(0.0, yaw, 0.0), flat.Vector3(vx, vy, vz), flat.Vector3(0, 0, 0))


def make_game_packet(frame_num: int = 1, car_pos=None, ball_pos=None, airborne=False, boost=50.0, team=0,
                     car_vel=(0.0, 800.0, 0.0), ball_vel=(100.0, 0.0, 0.0), opp_pos=(1000.0, 2000.0, 17.0),
                     match_phase=flat.MatchPhase.Active, car_yaw=math.pi / 2) -> flat.GamePacket:
    t = frame_num / 120.0
    cx, cy, cz = car_pos if car_pos else (-1000 + 300 * math.sin(t), -2000 + 10 * frame_num % 3000, 17.0)
    a = flat.PlayerInfo(physics=_phys(cx, cy, cz, *car_vel, yaw=car_yaw),
                        name="Me", team=team, boost=boost, player_id=PLAYER_IDS[0],
                        air_state=flat.AirState.InAir if airborne else flat.AirState.OnGround, is_bot=True)
    b = flat.PlayerInfo(physics=_phys(*opp_pos, 0, -800, 0, yaw=-math.pi / 2),
                        name="Opp", team=1 - team, boost=50.0, player_id=PLAYER_IDS[1], air_state=flat.AirState.OnGround, is_bot=True)
    bx, by, bz = ball_pos if ball_pos else (200.0 * math.cos(t), 300.0, 93.0)
    ball = flat.BallInfo(physics=_phys(bx, by, bz, *ball_vel))
    info = flat.MatchInfo(seconds_elapsed=t, game_time_remaining=300.0 - t, match_phase=match_phase,
                          world_gravity_z=-650.0, game_speed=1.0, frame_num=frame_num)
    return flat.GamePacket(players=[a, b], boost_pads=[flat.BoostPadState(True, 0.0) for _ in BOOST_LOCATIONS],
                           balls=[ball], match_info=info, teams=[flat.TeamInfo(0, 0), flat.TeamInfo(1, 0)])
