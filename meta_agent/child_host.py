"""Hosts one RLBot v5 bot process behind a fake RLBotServer socket (the multiplexer's child side)."""
import os
import socket
import subprocess
import threading

from rlbot import flat
from meta_agent.framing import FrameReader, pack_frame


class ChildHost:
    def __init__(self, agent_id, command, cwd, match_config, field_info, team, player_index, player_id, env_extra=None, log_file=None):
        self.agent_id, self.command, self.cwd = agent_id, command, cwd
        self.match_config, self.field_info = match_config, field_info
        self.team, self.player_index, self.player_id = team, player_index, player_id
        self.env_extra = env_extra or {}
        self.log_file = log_file
        self.process = None
        self._srv = self._conn = None
        self._log_fp = None
        self._ready = threading.Event()
        self._latest = None
        self._lock = threading.Lock()
        self._cv = threading.Condition(self._lock)
        self._send_lock = threading.Lock()
        self._alive = False
        self.replies = 0
        self.wants_ball_predictions = False

    def _send(self, msg):
        frame = pack_frame(flat.CorePacket(msg).pack())
        with self._send_lock:
            self._conn.sendall(frame)

    def _child_match_config(self):
        """Return match_config with this car's CustomBot agent_id patched to the child's agent_id."""
        # flatbuffers objects cannot be deepcopied (TypeError: cannot pickle) -> copy via pack/unpack
        mc = flat.MatchConfiguration.unpack(self.match_config.pack())
        for pc in mc.player_configurations or []:
            if pc.player_id == self.player_id:
                if isinstance(pc.variety, flat.CustomBot):
                    pc.variety.agent_id = self.agent_id
                break
        return mc

    def start(self, timeout=60):
        self._srv = socket.socket()
        self._srv.bind(("127.0.0.1", 0))
        self._srv.listen(1)
        env = dict(os.environ, RLBOT_AGENT_ID=self.agent_id, RLBOT_SERVER_IP="127.0.0.1",
                   RLBOT_SERVER_PORT=str(self._srv.getsockname()[1]), **self.env_extra)
        if self.log_file:
            self._log_fp = open(self.log_file, "wb")
            out = self._log_fp
        else:
            out = subprocess.DEVNULL
        self.process = subprocess.Popen(self.command, cwd=self.cwd, env=env, stdout=out, stderr=subprocess.STDOUT)
        self._srv.settimeout(timeout)
        self._conn, _ = self._srv.accept()
        self._conn.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        self._alive = True
        threading.Thread(target=self._reader, daemon=True).start()
        if not self._ready.wait(timeout):
            self.stop()
            raise TimeoutError(f"{self.agent_id}: no InitComplete within {timeout}s")

    def _reader(self):
        fr = FrameReader()
        sent_setup = False
        try:
            while self._alive:
                data = self._conn.recv(65536)
                if not data:
                    break
                for raw in fr.feed(data):
                    msg = flat.InterfacePacket.unpack(raw).message
                    if isinstance(msg, flat.ConnectionSettings) and not sent_setup:
                        sent_setup = True
                        self.wants_ball_predictions = bool(getattr(msg, "wants_ball_predictions", False))
                        self._send(self._child_match_config())
                        self._send(self.field_info)
                        self._send(flat.ControllableTeamInfo(self.team, [flat.ControllableInfo(self.player_index, self.player_id)]))
                    elif isinstance(msg, flat.InitComplete):
                        self._ready.set()
                    elif isinstance(msg, flat.PlayerInput):
                        with self._cv:
                            self._latest = msg
                            self.replies += 1
                            self._cv.notify_all()
        except OSError:
            pass
        finally:
            with self._cv:
                self._alive = False
                self._cv.notify_all()

    def send_ball_prediction(self, ball_prediction):
        if self.wants_ball_predictions and ball_prediction is not None:
            self._send(ball_prediction)

    def send_packet(self, packet):
        self._send(fix_player_ids(packet, self._config_ids()))

    def _config_ids(self):
        ids = getattr(self, "_cfg_ids", None)
        if ids is None:
            ids = self._cfg_ids = [pc.player_id for pc in (self.match_config.player_configurations or [])]
        return ids

    def wait_replies(self, count, timeout=1.0):
        """Block until the child has sent `count` inputs in total; False on timeout."""
        with self._cv:
            self._cv.wait_for(lambda: self.replies >= count or not self._alive, timeout)
            return self.replies >= count    # a dead child ends the wait early but is not an answer

    def poll_input(self):
        """Return the newest PlayerInput received since the last call, or None."""
        with self._lock:
            msg, self._latest = self._latest, None
        return msg

    def stop(self):
        with self._cv:
            self._alive = False
            self._cv.notify_all()
        try:
            if self._conn:
                self._send(flat.DisconnectSignal())
        except OSError:
            pass
        for s in (self._conn, self._srv):
            try:
                s and s.close()
            except OSError:
                pass
        if self.process and self.process.poll() is None:
            try:
                self.process.wait(timeout=3)
            except subprocess.TimeoutExpired:
                self.process.kill()
                self.process.wait(timeout=5)
        if self._log_fp:
            try:
                self._log_fp.close()
            except OSError:
                pass
            self._log_fp = None

def fix_player_ids(packet, cfg_ids):
    """Live bug 2026-12-12: the human's player_id in GamePackets differs from the one in the MatchConfiguration the
    children got at start (child logs: 'enrich FAILED ... PlayerNotConfigured { player_index: 1 }' from ~frame 2000 on),
    so ML children (Necto/Justin/Element = buta_ppo_bot) dropped those frames and stood still. Children look players up
    by index and check the id, so give packet player i the config's id i. ~5 us, only when ids differ."""
    players = packet.players
    if all(i >= len(cfg_ids) or p.player_id == cfg_ids[i] for i, p in enumerate(players)):
        return packet
    new_players = []
    for i, p in enumerate(players):
        if i < len(cfg_ids) and p.player_id != cfg_ids[i]:
            a = {k: getattr(p, k) for k in flat.PlayerInfo.__match_args__}
            a["player_id"] = cfg_ids[i]
            p = flat.PlayerInfo(**a)
        new_players.append(p)
    a = {k: getattr(packet, k) for k in flat.GamePacket.__match_args__}
    a["players"] = new_players
    return flat.GamePacket(**a)
