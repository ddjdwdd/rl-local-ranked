import json
import math
from pathlib import Path
from rlbot import flat
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from meta_agent.child_host import ChildHost
from meta_agent.mux import Mux, MuxConfig
from meta_agent.roster import load_archetype_roster
from meta_agent.router import Role
from meta_agent.synth import BOOST_LOCATIONS, _phys, make_field_info

ROOT = Path(__file__).resolve().parent.parent


def make_1v1_setup(bot_index: int):
    """Build 1v1 MatchConfig + FieldInfo + 10-tick shot setup with Galactus on Orange (team=1)."""
    human_id, bot_id = 1001, 1002
    spec = load_archetype_roster(json.loads((ROOT / "config" / "archetype_bots.json").read_text()), "L08", "1v1")[Role.BASE]
    c_human = flat.PlayerConfiguration(flat.Human(), 0, human_id)
    c_bot = flat.PlayerConfiguration(flat.CustomBot(name="HexShot_RL", agent_id=spec.agent_id), 1, bot_id)
    mc = flat.MatchConfiguration(player_configurations=[c_human, c_bot], game_mode=flat.GameMode.Soccar)
    fi = make_field_info()

    packets = []
    for f in range(1, 21):
        t = f / 120.0
        # Orange bot at (0, 1500, 17) facing -Y (yaw = -pi/2) with ball directly ahead at (0, 500, 93)
        p_bot = flat.PlayerInfo(
            physics=_phys(0.0, 1500.0 - 8.0 * f, 17.0, 0.0, -900.0, 0.0, yaw=-math.pi / 2),
            name="HexShot_RL", team=1, boost=100.0, player_id=bot_id,
            air_state=flat.AirState.OnGround, is_bot=True,
        )
        p_human = flat.PlayerInfo(
            physics=_phys(-1500.0, -3500.0, 17.0, 0.0, 0.0, 0.0, yaw=math.pi / 2),
            name="Human", team=0, boost=50.0, player_id=human_id,
            air_state=flat.AirState.OnGround, is_bot=False,
        )
        players = [p_bot, p_human] if bot_index == 0 else [p_human, p_bot]
        ball = flat.BallInfo(physics=_phys(0.0, 500.0, 93.0, 0.0, -100.0, 0.0))
        mi = flat.MatchInfo(seconds_elapsed=10.0 + t, game_time_remaining=290.0 - t,
                            match_phase=flat.MatchPhase.Active, world_gravity_z=-650.0, game_speed=1.0, frame_num=f)
        packets.append(flat.GamePacket(
            players=players, boost_pads=[flat.BoostPadState(True, 0.0) for _ in BOOST_LOCATIONS],
            balls=[ball], match_info=mi, teams=[flat.TeamInfo(0, 0), flat.TeamInfo(1, 0)],
        ))
    return spec, mc, fi, bot_id, packets


def run_case(label: str, bot_index: int, live_wait_s: float):
    spec, mc, fi, bot_id, packets = make_1v1_setup(bot_index)
    host = ChildHost(spec.agent_id, spec.command, spec.cwd, mc, fi, team=1, player_index=bot_index, player_id=bot_id, env_extra=spec.env)
    host.start(timeout=60)
    try:
        mux = Mux({Role.BASE: host}, MuxConfig(obs_delay_ticks=0, lockstep=False, live_wait_s=live_wait_s), bot_index)
        outs = [mux.step(p) for p in packets]
        sample = [(round(o.throttle, 2), round(o.steer, 2), o.boost, o.jump) for o in outs[:6]]
        print(f"[{label}] wants_bp={host.wants_ball_predictions} replies={host.replies} "
              f"same_tick={mux.same_tick_hits} timeouts={mux.live_wait_timeouts} first6(thr,str,bst,jmp)={sample}")
    finally:
        host.stop()


if __name__ == "__main__":
    run_case("idx0_old_async", bot_index=0, live_wait_s=0.0)
    run_case("idx0_new_sync",  bot_index=0, live_wait_s=0.005)
    run_case("idx1_new_sync",  bot_index=1, live_wait_s=0.005)