"""Raw-socket RLBot v5 child used by tests: records every message the host sends, in order.
argv: <out.json> <wants_ball_predictions 0|1>. Replies to each GamePacket with steer = frame % 100 / 100."""
import json
import os
import socket
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from rlbot import flat  # noqa: E402
from meta_agent.framing import FrameReader, pack_frame  # noqa: E402

out_path, wants_bp = sys.argv[1], sys.argv[2] == "1"
s = socket.create_connection((os.environ["RLBOT_SERVER_IP"], int(os.environ["RLBOT_SERVER_PORT"])))
s.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)


def send(msg):
    s.sendall(pack_frame(flat.InterfacePacket(msg).pack()))


send(flat.ConnectionSettings(agent_id=os.environ["RLBOT_AGENT_ID"], wants_ball_predictions=wants_bp,
                             wants_comms=False, close_between_matches=True))
log = {"order": [], "agent_ids": None, "bp_marks": [], "index": None}


def dump():
    Path(out_path).write_text(json.dumps(log), encoding="utf-8")


fr = FrameReader()
done = False
while not done:
    data = s.recv(65536)
    if not data:
        break
    for raw in fr.feed(data):
        msg = flat.CorePacket.unpack(raw).message
        name = type(msg).__name__
        if isinstance(msg, flat.MatchConfiguration):
            log["agent_ids"] = {str(pc.player_id): getattr(pc.variety, "agent_id", None) for pc in msg.player_configurations}
        elif isinstance(msg, flat.ControllableTeamInfo):
            log["index"] = msg.controllables[0].index
            send(flat.InitComplete())
        elif isinstance(msg, flat.BallPrediction):
            log["bp_marks"].append(msg.slices[0].game_seconds if msg.slices else None)
        elif isinstance(msg, flat.GamePacket):
            f = msg.match_info.frame_num
            name = f"GamePacket:{f}"
            send(flat.PlayerInput(log["index"], flat.ControllerState(throttle=1.0, steer=(f % 100) / 100.0)))
        elif isinstance(msg, flat.DisconnectSignal):
            done = True
        log["order"].append(name)
    dump()
dump()
