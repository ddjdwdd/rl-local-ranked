"""Headless 1v1 match: RocketSim physics + real RLBot v5 bot processes, in LOCKSTEP.

Each tick both bots receive the packet (and ball prediction if they asked for it) in the real v5 wire format and the sim
waits for both PlayerInputs before stepping 1/120 s. A bot can never miss ticks, however slow it is; a faster machine
only changes how long a match takes, not the result.

Rules modelled: 5:00 clock that runs from the first kickoff touch, 3 s countdown, goals -> new kickoff (no replays),
0:00 ends when the ball touches the ground, unlimited overtime, mercy at a 7 goal lead. Demos, boost pads and car
physics are RocketSim's. Not modelled: goal replays, scoreboard points, rendering, chat, state setting.
Collision meshes: D:/ranked mode/rocketsim_meshes (copied from a botpack bot).

Usage (single test): python scripts/sim_match.py <blue bot.toml> <orange bot.toml> [match_seconds]
"""
from __future__ import annotations

import json
import math
import os
import random
import select
import socket
import subprocess
import sys
import time
from pathlib import Path

import RocketSim as rs
from rlbot import flat

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from meta_agent.framing import FrameReader, pack_frame  # noqa: E402
from meta_agent.roster import spec_from_bot_toml  # noqa: E402

MESHES = "D:/ranked mode/rocketsim_meshes"
SIM_DIR = ROOT / "config" / "sim"
TICK = 1 / 120
COUNTDOWN_TICKS = 360
PRED_SLICES = 720
MERCY_LEAD = 7
MAX_SILENT_TICKS = 15          # this many missed answers in a row = the bot is stuck: end the match as an error
REPLY_TIMEOUT = 1.0            # s; a bot silent this long keeps its last input for that tick (counted)
_inited = False


def init_sim():
    global _inited
    if not _inited:
        rs.init(MESHES)
        _inited = True


def rotator(rot_mat) -> flat.Rotator:
    yaw, pitch, roll = rot_mat.as_angle()
    return flat.Rotator(pitch=pitch, yaw=yaw, roll=roll)


def v3(v) -> flat.Vector3:
    return flat.Vector3(v.x, v.y, v.z)


class SimBot:
    """One v5 bot process connected to us as if we were RLBotServer."""

    def __init__(self, bot_toml: str, team: int, index: int, log_dir: Path, extra_env: dict | None = None):
        self.spec = spec_from_bot_toml(bot_toml)      # Python (v4 bridge) bots already start in their root_dir
        self.team, self.index = team, index
        self.extra_env = dict(extra_env or {})         # per-bot env (e.g. META_ARCHETYPE for one MetaBot of several)
        self.player_id = 1000 + index
        self.log = log_dir / f"bot{index}.log"
        self.sock = self.srv = self.proc = None
        self.reader = FrameReader()
        self.wants_prediction = False
        self.input = flat.ControllerState()
        self.timeouts = 0
        self.silent = 0                        # missed answers in a row
        self.wait_s = 0.0                      # total time spent waiting for this bot

    def launch(self):
        self.srv = socket.socket()
        self.srv.bind(("127.0.0.1", 0))
        self.srv.listen(1)
        env = dict(os.environ, RLBOT_AGENT_ID=self.spec.agent_id, RLBOT_SERVER_IP="127.0.0.1",
                   RLBOT_SERVER_PORT=str(self.srv.getsockname()[1]), **({} if os.environ.get("SIM_BOT_THREADS") == "auto" else {"OMP_NUM_THREADS": "1", "MKL_NUM_THREADS": "1"}), **self.spec.env, **self.extra_env)
        self._logf = open(self.log, "wb")
        self.proc = subprocess.Popen(self.spec.command, cwd=self.spec.cwd, env=env, stdout=self._logf, stderr=subprocess.STDOUT,
                                     creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))

    def send(self, msg):
        self.sock.sendall(pack_frame(flat.CorePacket(msg).pack()))

    def _read(self, timeout: float):
        """messages available within timeout ([] on timeout)."""
        if not select.select([self.sock], [], [], max(0.0, timeout))[0]:
            return []
        data = self.sock.recv(65536)
        if not data:
            raise ConnectionError(f"bot {self.spec.name} disconnected")
        return [flat.InterfacePacket.unpack(raw).message for raw in self.reader.feed(data)]

    def handshake(self, match_config, field_info, timeout=180):
        self.srv.settimeout(timeout)
        self.sock, _ = self.srv.accept()
        self.sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        end = time.time() + timeout
        sent = False
        while time.time() < end:
            for m in self._read(1.0):
                if isinstance(m, flat.ConnectionSettings) and not sent:
                    sent = True
                    self.wants_prediction = bool(m.wants_ball_predictions)
                    self.send(match_config)
                    self.send(field_info)
                    self.send(flat.ControllableTeamInfo(self.team, [flat.ControllableInfo(self.index, self.player_id)]))
                elif isinstance(m, flat.InitComplete):
                    return
        raise TimeoutError(f"bot {self.spec.name}: no InitComplete in {timeout}s")

    def wait_input(self, timeout=REPLY_TIMEOUT):
        end = time.perf_counter() + timeout
        got = False
        while True:
            for m in self._read(0.0 if got else end - time.perf_counter()):
                if isinstance(m, flat.PlayerInput):
                    self.input = m.controller_state
                    got = True
            if got:
                self.silent = 0
                return
            if time.perf_counter() >= end:
                self.timeouts += 1
                self.silent += 1
                if self.silent >= MAX_SILENT_TICKS:
                    raise TimeoutError(f"bot {self.spec.name} stopped answering ({self.silent} ticks in a row)")
                return

    def close(self):
        try:
            if self.sock:
                self.send(flat.DisconnectSignal())
        except OSError:
            pass
        for s in (self.sock, self.srv):
            try:
                s and s.close()
            except OSError:
                pass
        if self.proc and self.proc.poll() is None:
            try:
                self.proc.wait(timeout=3)
            except subprocess.TimeoutExpired:
                subprocess.run(["taskkill", "/F", "/T", "/PID", str(self.proc.pid)], capture_output=True)
        if getattr(self, "_logf", None):
            self._logf.close()


class Prediction:
    """720 future ball slices (120 Hz) like RLBotServer sends; recomputed only when the ball leaves the cached path."""

    def __init__(self, arena):
        self.arena = arena
        self.cache, self.made_at = [], 0

    def message(self, tick: int, seconds: float) -> flat.BallPrediction:
        k = tick - self.made_at
        ball = self.arena.ball.get_state()
        fresh = bool(self.cache) and 0 < k <= 240
        if fresh:
            p = self.cache[k - 1][1]
            fresh = abs(p.x - ball.pos.x) + abs(p.y - ball.pos.y) + abs(p.z - ball.pos.z) < 2.0
        if not fresh:
            states = self.arena.get_ball_prediction(PRED_SLICES + 241, 1)[1:]   # [0] is the current state (checked)
            self.cache = []
            for i, s in enumerate(states):
                phys = flat.Physics(location=v3(s.pos), velocity=v3(s.vel), angular_velocity=v3(s.ang_vel))
                self.cache.append((flat.PredictionSlice(game_seconds=seconds + (i + 1) * TICK, physics=phys), s.pos))
            self.made_at, k = tick, 0
        return flat.BallPrediction(slices=[c[0] for c in self.cache[k:k + PRED_SLICES]])


class SimMatch:
    def __init__(self, blue_toml, orange_toml, seconds: float = 300.0, seed: int | None = None, log_dir: Path | None = None,
                 bot_env: list[dict] | None = None):
        """blue_toml / orange_toml: one bot.toml path or a list (2v2: two per team). bot_env: optional per-bot env dicts,
        in index order (blue cars first, then orange)."""
        init_sim()
        self.rng = random.Random(seed)
        self.seconds = seconds
        self.log_dir = Path(log_dir or ROOT / "logs" / "sim")
        self.log_dir.mkdir(parents=True, exist_ok=True)
        blue = [blue_toml] if isinstance(blue_toml, (str, Path)) else list(blue_toml)
        orange = [orange_toml] if isinstance(orange_toml, (str, Path)) else list(orange_toml)
        lineup = [(str(t), 0) for t in blue] + [(str(t), 1) for t in orange]
        envs = list(bot_env or []) + [None] * len(lineup)
        self.bots = [SimBot(t, team, i, self.log_dir, envs[i]) for i, (t, team) in enumerate(lineup)]
        self.arena = rs.Arena(rs.GameMode.SOCCAR)
        self.cars = [self.arena.add_car(rs.Team.BLUE if b.team == 0 else rs.Team.ORANGE, rs.CarConfig(rs.CarConfig.OCTANE))
                     for b in self.bots]
        # RLBot lists the 34 pads sorted by (y, x) (checked against the real FieldInfo)
        self.pads = sorted(self.arena.get_boost_pads(), key=lambda p: (round(p.get_pos().y), round(p.get_pos().x)))
        self.score = [0, 0]
        self.touches = [set() for _ in self.bots]
        self.goal = None
        self.arena.set_goal_score_callback(self._on_goal)
        self.frame = 0

    def _on_goal(self, arena, team, data):
        if self.goal is None:
            self.goal = int(team)

    # ---------- messages
    def match_config(self) -> flat.MatchConfiguration:
        real = flat.MatchConfiguration.unpack((SIM_DIR / "real_match_config.bin").read_bytes())
        real.player_configurations = [
            flat.PlayerConfiguration(variety=flat.CustomBot(name=b.spec.name, agent_id=b.spec.agent_id, root_dir=b.spec.cwd,
                                                            run_command="", hivemind=b.spec.hivemind),
                                     team=b.team, player_id=b.player_id) for b in self.bots]
        real.script_configurations = []
        return real

    def packet(self, phase, remaining: float, overtime: bool) -> flat.GamePacket:
        now = self.frame * TICK
        players = []
        for i, (car, bot) in enumerate(zip(self.cars, self.bots)):
            s = car.get_state()
            cfg = car.get_config()
            hi = s.ball_hit_info
            touch = None
            if hi.is_valid:
                t = hi.tick_count_when_hit * TICK
                self.touches[i].add(hi.tick_count_when_hit)
                rel = hi.relative_pos_on_ball
                n = math.sqrt(rel.x ** 2 + rel.y ** 2 + rel.z ** 2) or 1.0
                bp = hi.ball_pos
                touch = flat.Touch(game_seconds=t, location=flat.Vector3(bp.x + rel.x, bp.y + rel.y, bp.z + rel.z),
                                   normal=flat.Vector3(rel.x / n, rel.y / n, rel.z / n), ball_index=0)
            if s.is_on_ground:
                air, dodge = flat.AirState.OnGround, -1.0
            else:
                air = flat.AirState.Jumping if s.is_jumping else flat.AirState.Dodging if s.is_flipping else flat.AirState.InAir
                dodge = max(0.0, 1.25 - s.air_time_since_jump) if s.has_jumped and not (s.has_flipped or s.has_double_jumped) else -1.0
            players.append(flat.PlayerInfo(
                physics=flat.Physics(location=v3(s.pos), rotation=rotator(s.rot_mat), velocity=v3(s.vel), angular_velocity=v3(s.ang_vel)),
                score_info=flat.ScoreInfo(goals=car.goals, saves=car.saves, shots=car.shots, assists=car.assists, demolitions=car.demos),
                hitbox=flat.BoxShape(length=cfg.hitbox_size.x, width=cfg.hitbox_size.y, height=cfg.hitbox_size.z),
                hitbox_offset=v3(cfg.hitbox_pos_offset), latest_touch=touch, air_state=air, dodge_timeout=dodge,
                demolished_timeout=s.demo_respawn_timer if s.is_demoed else -1.0, is_supersonic=s.is_supersonic, is_bot=True,
                name=bot.spec.name, team=bot.team, boost=s.boost, player_id=bot.player_id, has_jumped=s.has_jumped,
                has_double_jumped=s.has_double_jumped, has_dodged=s.has_flipped, last_input=bot.input))
        pads = []
        for p in self.pads:
            st = p.get_state()
            pads.append(flat.BoostPadState(is_active=st.is_active,
                                           timer=0.0 if st.is_active else max(0.0, (10.0 if p.is_big else 4.0) - st.cooldown)))
        b = self.arena.ball.get_state()
        ball = flat.BallInfo(physics=flat.Physics(location=v3(b.pos), rotation=rotator(b.rot_mat), velocity=v3(b.vel),
                                                  angular_velocity=v3(b.ang_vel)), shape=flat.SphereShape(diameter=182.5))
        info = flat.MatchInfo(seconds_elapsed=now, game_time_remaining=remaining, is_overtime=overtime, match_phase=phase,
                              world_gravity_z=-650.0, game_speed=1.0, frame_num=self.frame)
        return flat.GamePacket(players=players, boost_pads=pads, balls=[ball], match_info=info,
                               teams=[flat.TeamInfo(team_index=0, score=self.score[0]), flat.TeamInfo(team_index=1, score=self.score[1])])

    # ---------- one lockstep tick
    def tick(self, phase, remaining, overtime, frozen=False):
        packet = pack_frame(flat.CorePacket(self.packet(phase, remaining, overtime)).pack())
        pred = None
        if any(b.wants_prediction for b in self.bots):
            pred = pack_frame(flat.CorePacket(self.prediction.message(self.frame, self.frame * TICK)).pack())
        for bot in self.bots:
            bot.sock.sendall(pred + packet if bot.wants_prediction else packet)
        for car, bot in zip(self.cars, self.bots):
            t = time.perf_counter()
            bot.wait_input()
            bot.wait_s += time.perf_counter() - t      # bots answer in parallel: the second one's wait is what is left
            c = bot.input
            car.set_controls(rs.CarControls() if frozen else rs.CarControls(
                throttle=c.throttle, steer=c.steer, pitch=c.pitch, yaw=c.yaw, roll=c.roll,
                boost=c.boost, jump=c.jump, handbrake=c.handbrake))
        self.arena.step(1)
        self.frame += 1

    def kickoff(self, remaining, overtime):
        self.arena.reset_kickoff(self.rng.randrange(1 << 30))
        self.goal = None
        for _ in range(COUNTDOWN_TICKS):
            self.tick(flat.MatchPhase.Countdown, remaining, overtime, frozen=True)

    def run(self) -> dict:
        t0 = time.time()
        try:
            for bot in self.bots:
                bot.launch()
            fi = flat.FieldInfo.unpack((SIM_DIR / "real_field_info.bin").read_bytes())
            mc = self.match_config()
            for bot in self.bots:
                bot.handshake(mc, fi)
            self.prediction = Prediction(self.arena)
            remaining, overtime, mercy = float(self.seconds), False, False
            limit = int((self.seconds + 600) / TICK)
            while True:
                self.kickoff(remaining, overtime)
                touched = False
                while self.goal is None and self.frame < limit:
                    b = self.arena.ball.get_state()
                    touched = touched or abs(b.vel.x) + abs(b.vel.y) > 1.0
                    self.tick(flat.MatchPhase.Active if touched else flat.MatchPhase.Kickoff, remaining, overtime)
                    if touched:
                        remaining = remaining + TICK if overtime else max(0.0, remaining - TICK)
                    if not overtime and remaining <= 0.0 and self.arena.ball.get_state().pos.z < 100.0:
                        break
                if self.goal is not None:
                    self.score[self.goal] += 1          # the callback team is the SCORING team (checked: +y goal -> 0 = blue)
                    if abs(self.score[0] - self.score[1]) >= MERCY_LEAD:
                        mercy = True
                        break
                    if overtime:
                        break
                    if remaining > 0.0:
                        continue
                if self.frame >= limit:
                    raise TimeoutError("sim match never ended")
                if self.score[0] != self.score[1]:
                    break
                overtime, remaining = True, 0.0
            self.tick(flat.MatchPhase.Ended, remaining, overtime, frozen=True)
            return {"score": list(self.score), "mercy": mercy, "overtime": overtime, "game_s": round(self.frame * TICK, 1),
                    "secs": round(time.time() - t0, 1), "touches": [len(t) for t in self.touches],
                    "timeouts": [b.timeouts for b in self.bots], "ticks": self.frame,
                    "ms_per_tick": [round(b.wait_s * 1000 / max(1, self.frame), 3) for b in self.bots]}
        finally:
            for bot in self.bots:
                bot.close()


if __name__ == "__main__":
    secs = float(sys.argv[3]) if len(sys.argv) > 3 else 60.0
    seed = int(sys.argv[4]) if len(sys.argv) > 4 else 1
    log_dir = sys.argv[5] if len(sys.argv) > 5 else None
    print(json.dumps(SimMatch(sys.argv[1], sys.argv[2], seconds=secs, seed=seed, log_dir=log_dir).run()), flush=True)
