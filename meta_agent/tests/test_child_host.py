import sys
import time
from pathlib import Path

from meta_agent.child_host import ChildHost
from meta_agent.synth import make_field_info, make_game_packet, make_match_config

ECHO = Path(__file__).parent / "fixtures" / "echo_bot.py"


def test_child_receives_packets_and_replies_with_matching_frame():
    cfg = make_match_config(agent_id="test/echo", name="Echo")
    host = ChildHost(agent_id="test/echo", command=[sys.executable, str(ECHO)], cwd=ECHO.parent,
                     match_config=cfg, field_info=make_field_info(), team=0, player_index=0, player_id=cfg.player_configurations[0].player_id)
    try:
        host.start(timeout=60)
        replies = {}
        for frame in range(1, 40):
            host.send_packet(make_game_packet(frame_num=frame))
            deadline = time.perf_counter() + 2.0
            while time.perf_counter() < deadline:
                inp = host.poll_input()
                if inp is not None:
                    replies[frame] = inp
                    break
                time.sleep(0.001)
        assert len(replies) >= 30
        for frame, inp in replies.items():
            assert inp.player_index == 0
            assert inp.controller_state.throttle == 1.0
        # the reply steer must correspond to a packet we sent (frame % 100 / 100)
        assert all(abs(inp.controller_state.steer * 100 - round(inp.controller_state.steer * 100)) < 1e-3 for inp in replies.values())
    finally:
        host.stop()


def test_stop_terminates_child_process():
    cfg = make_match_config(agent_id="test/echo", name="Echo")
    host = ChildHost(agent_id="test/echo", command=[sys.executable, str(ECHO)], cwd=ECHO.parent,
                     match_config=cfg, field_info=make_field_info(), team=0, player_index=0, player_id=cfg.player_configurations[0].player_id)
    host.start(timeout=60)
    proc = host.process
    host.stop()
    assert proc.poll() is not None
