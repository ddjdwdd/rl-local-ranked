"""Regression tests for the 2026-12-09 GalactusV2 (L08) live loss: ball prediction stripped, 1-tick live lag,
MetaBot agent_id leaking into the child's MatchConfiguration."""
import json
import sys
import threading
import time
from pathlib import Path

import pytest
from rlbot import flat

from meta_agent.child_host import ChildHost
from meta_agent.mux import Mux, MuxConfig
from meta_agent.router import Role, RouterConfig
from meta_agent.synth import PLAYER_IDS, make_field_info, make_game_packet, make_match_config
from meta_agent.throttle import ThrottleConfig

RAW = Path(__file__).parent / "fixtures" / "raw_child.py"


def bp(mark):
    return flat.BallPrediction(slices=[flat.PredictionSlice(game_seconds=mark, physics=flat.Physics())])


def raw_host(tmp_path, wants_bp, team=0, index=0, agent_id="child/raw"):
    out = tmp_path / f"raw_{team}_{int(wants_bp)}.json"
    cfg = make_match_config(agent_id="meta/ranked", name="Meta")   # what MetaBot receives from the real server
    pid = cfg.player_configurations[0].player_id
    host = ChildHost(agent_id=agent_id, command=[sys.executable, str(RAW), str(out), "1" if wants_bp else "0"],
                     cwd=RAW.parent, match_config=cfg, field_info=make_field_info(), team=team,
                     player_index=index, player_id=pid)
    return host, out, pid


def read_log(out, until, timeout=5.0):
    end = time.perf_counter() + timeout
    while time.perf_counter() < end:
        try:
            log = json.loads(out.read_text(encoding="utf-8"))
            if until(log):
                return log
        except (OSError, ValueError):
            pass
        time.sleep(0.01)
    raise AssertionError(f"raw child log never matched: {out.read_text(encoding='utf-8') if out.exists() else None}")


# ---------------------------------------------------------------- ChildHost

@pytest.mark.parametrize("wants", [True, False])
def test_child_host_captures_wants_ball_predictions(tmp_path, wants):
    host, out, _ = raw_host(tmp_path, wants)
    try:
        host.start(timeout=60)
        assert host.wants_ball_predictions is wants
    finally:
        host.stop()


def test_ball_prediction_forwarded_before_packet_when_requested(tmp_path):
    host, out, _ = raw_host(tmp_path, True)
    try:
        host.start(timeout=60)
        for f in range(1, 6):
            host.send_ball_prediction(bp(float(f)))
            host.send_packet(make_game_packet(frame_num=f))
            assert host.wait_replies(f, timeout=5.0)
        log = read_log(out, lambda l: "GamePacket:5" in l["order"])
    finally:
        host.stop()
    seq = [m for m in log["order"] if m == "BallPrediction" or m.startswith("GamePacket")]
    assert seq == [x for f in range(1, 6) for x in ("BallPrediction", f"GamePacket:{f}")]
    assert log["bp_marks"] == [1.0, 2.0, 3.0, 4.0, 5.0]


def test_ball_prediction_not_sent_when_not_requested(tmp_path):
    host, out, _ = raw_host(tmp_path, False)
    try:
        host.start(timeout=60)
        for f in range(1, 4):
            host.send_ball_prediction(bp(float(f)))
            host.send_packet(make_game_packet(frame_num=f))
            assert host.wait_replies(f, timeout=5.0)
        log = read_log(out, lambda l: "GamePacket:3" in l["order"])
    finally:
        host.stop()
    assert "BallPrediction" not in log["order"]


def test_match_config_patched_with_child_agent_id(tmp_path):
    host, out, pid = raw_host(tmp_path, False, agent_id="botpack/galactus")
    try:
        host.start(timeout=60)
        log = read_log(out, lambda l: l["agent_ids"] is not None)
    finally:
        host.stop()
    assert log["agent_ids"][str(pid)] == "botpack/galactus"
    # the host's own copy (MetaBot's match config) is untouched
    assert host.match_config.player_configurations[0].variety.agent_id == "meta/ranked"
    # other cars keep their own variety (PsyonixBot has no agent_id)
    assert log["agent_ids"][str(PLAYER_IDS[1])] is None


def test_child_match_config_leaves_other_custom_bots_alone():
    me = flat.PlayerConfiguration(flat.CustomBot(name="Meta", agent_id="meta/ranked"), 1, 11)
    other = flat.PlayerConfiguration(flat.CustomBot(name="Meta2", agent_id="meta/ranked"), 1, 12)
    mc = flat.MatchConfiguration(player_configurations=[me, other])
    host = ChildHost("child/x", [], ".", mc, make_field_info(), team=1, player_index=0, player_id=11)
    patched = host._child_match_config()
    assert [pc.variety.agent_id for pc in patched.player_configurations] == ["child/x", "meta/ranked"]
    assert [pc.variety.agent_id for pc in mc.player_configurations] == ["meta/ranked", "meta/ranked"]


@pytest.mark.parametrize("team,index", [(0, 0), (1, 1)])
def test_controllable_team_info_and_replies_for_blue_and_orange(tmp_path, team, index):
    host, out, _ = raw_host(tmp_path, True, team=team, index=index)
    try:
        host.start(timeout=60)
        host.send_packet(make_game_packet(frame_num=7))
        assert host.wait_replies(1, timeout=5.0)
        inp = host.poll_input()
    finally:
        host.stop()
    assert inp.player_index == index and abs(inp.controller_state.steer - 0.07) < 1e-6


# ---------------------------------------------------------------- Mux live same-tick

class ThreadedChild:
    """Answers each packet on a background thread after `delay` s, like a real child process."""

    def __init__(self, delay=0.0005, first_delay=None, wants_bp=True):
        self.delay, self.first_delay, self.wants_ball_predictions = delay, first_delay, wants_bp
        self.replies, self._latest, self.got_bp, self.order = 0, None, [], []
        self._cv = threading.Condition()

    def send_ball_prediction(self, ball_prediction):
        if self.wants_ball_predictions:
            self.order.append("bp")
            self.got_bp.append(ball_prediction)

    def send_packet(self, packet):
        f = packet.match_info.frame_num
        self.order.append(f)
        d = self.first_delay if (self.first_delay is not None and self.replies == 0) else self.delay

        def reply():
            time.sleep(d)
            with self._cv:
                self._latest = flat.PlayerInput(0, flat.ControllerState(throttle=1.0, steer=(f % 100) / 100.0,
                                                                         pitch=0.123456, boost=True, jump=f % 2 == 0))
                self.replies += 1
                self._cv.notify_all()
        threading.Thread(target=reply, daemon=True).start()

    def wait_replies(self, count, timeout=1.0):
        with self._cv:
            return self._cv.wait_for(lambda: self.replies >= count, timeout)

    def poll_input(self):
        with self._cv:
            msg, self._latest = self._latest, None
        return msg


def packet_for(frame, team):
    return make_game_packet(frame_num=frame, ball_pos=(0, 1000, 93), team=team)


@pytest.mark.parametrize("team", [0, 1])
def test_live_mux_returns_same_tick_controls(team):
    kid = ThreadedChild(delay=0.0005)
    # generous budget: this checks which tick's controls come back, not timing (5 ms missed on a loaded PC, 2026-12-11)
    mux = Mux({Role.BASE: kid}, MuxConfig(router=RouterConfig(), lockstep=False, live_wait_s=0.2, live_warmup_s=0.2), 0)
    for f in range(1, 41):
        out = mux.step(packet_for(f, team))
        assert abs(out.steer - (f % 100) / 100.0) < 1e-6, f"tick {f}: got controls of another tick"
    assert mux.same_tick_hits == 40 and mux.live_wait_timeouts == 0


def test_live_mux_tick0_warmup_allowance():
    kid = ThreadedChild(delay=0.0005, first_delay=0.012)    # first inference 12 ms > 5 ms budget, < 20 ms warm-up
    mux = Mux({Role.BASE: kid}, MuxConfig(router=RouterConfig(), lockstep=False, live_wait_s=0.005), 0)
    out = mux.step(packet_for(1, 0))
    assert abs(out.steer - 0.01) < 1e-6 and mux.live_wait_timeouts == 0


def test_live_mux_without_wait_has_one_tick_lag():
    """Documents the pre-fix behaviour the live_wait_s > 0 path removes."""
    kid = ThreadedChild(delay=0.002)
    mux = Mux({Role.BASE: kid}, MuxConfig(router=RouterConfig(), lockstep=False, live_wait_s=0.0), 0)
    out1 = mux.step(packet_for(1, 0))
    time.sleep(0.01)
    out2 = mux.step(packet_for(2, 0))
    assert out1.throttle == 0.0 and abs(out2.steer - 0.01) < 1e-6


def test_live_mux_forwards_ball_prediction_before_packet():
    kid = ThreadedChild()
    mux = Mux({Role.BASE: kid}, MuxConfig(router=RouterConfig(), lockstep=False, live_wait_s=0.005), 0)
    preds = [bp(float(f)) for f in range(1, 4)]
    for f, b in zip(range(1, 4), preds):
        mux.step(packet_for(f, 0), ball_prediction=b)
    assert kid.order == ["bp", 1, "bp", 2, "bp", 3]
    assert kid.got_bp == preds


def test_noop_throttle_passes_controller_state_untouched():
    kid = ThreadedChild()
    mux = Mux({Role.BASE: kid}, MuxConfig(router=RouterConfig(), lockstep=False, live_wait_s=0.005), 0)
    out = mux.step(packet_for(4, 0))
    assert out.pitch == pytest.approx(0.123456) and out.boost is True and out.jump is True and out.steer == pytest.approx(0.04)
    assert out.throttle == 1.0 and out.yaw == 0.0 and out.handbrake is False


def test_active_throttle_still_applies():
    kid = ThreadedChild()
    cfg = MuxConfig(router=RouterConfig(), lockstep=False, live_wait_s=0.005, throttle=ThrottleConfig(reaction_ticks=1))
    mux = Mux({Role.BASE: kid}, cfg, 0)
    assert mux.step(packet_for(1, 0)).throttle == 0.0
    assert mux.step(packet_for(2, 0)).steer == pytest.approx(0.01)


@pytest.mark.parametrize("team", [0, 1])
def test_lockstep_mux_returns_same_tick_controls(team):
    kid = ThreadedChild(delay=0.003)
    mux = Mux({Role.BASE: kid}, MuxConfig(router=RouterConfig(), lockstep=True), 0)
    for f in range(1, 21):
        assert mux.step(packet_for(f, team)).steer == pytest.approx((f % 100) / 100.0)


def test_real_child_same_tick_through_mux(tmp_path):
    """End to end: real child process over TCP, live mode, same-tick controls with ball prediction."""
    host, out, _ = raw_host(tmp_path, True)
    try:
        host.start(timeout=60)
        mux = Mux({Role.BASE: host}, MuxConfig(router=RouterConfig(), lockstep=False, live_wait_s=0.005), 0)
        hits = 0
        for f in range(1, 61):
            o = mux.step(packet_for(f, 0), ball_prediction=bp(float(f)))
            hits += abs(o.steer - (f % 100) / 100.0) < 1e-6
            time.sleep(1 / 240)
    finally:
        host.stop()
    assert hits >= 57, f"same-tick {hits}/60 (timeouts {mux.live_wait_timeouts})"
