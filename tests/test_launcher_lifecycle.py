"""PLAY flow with fake system operations (no process is started or stopped)."""
from launcher.lifecycle import Lifecycle


class FakeOps:
    def __init__(self, rl=None, bm=False, srv=False, cold_rc=0, rl_ticks=3, deploy="updated"):
        self.rl, self.bm, self.srv, self.cold_rc, self.rl_ticks, self.deploy = rl, bm, srv, cold_rc, rl_ticks, deploy
        self.calls, self.stopped = [], []

    def rl_mode(self):
        if self.rl == "rlbot" and self.rl_ticks is not None:
            self.rl_ticks -= 1
            if self.rl_ticks < 0:
                self.rl = None
        return self.rl

    def bakkesmod_running(self): return self.bm
    def server_running(self): return self.srv
    def bakkesmod_exe(self): return "C:/BM/BakkesMod.exe"

    def deploy_dll(self):
        self.calls.append("deploy")
        if isinstance(self.deploy, Exception):
            raise self.deploy
        return self.deploy

    def start_bakkesmod(self, exe):
        self.calls.append("start_bm"); self.bm = True; return "bm-proc"

    def run_cold_start(self, log):
        self.calls.append("cold_start")
        if self.cold_rc == 0:
            self.srv = True; self.rl = "rlbot"
        return self.cold_rc

    def processes(self, name): return ["srv-proc"] if name == "RLBotServer.exe" and self.srv else []
    def stop(self, p): self.stopped.append(p)
    def sleep(self, s): self.calls.append("sleep")


def test_cold_start_then_cleanup_of_own_helpers():
    ops = FakeOps()
    log = []
    assert Lifecycle(ops, log.append, poll_s=0).play() == 0
    assert ops.calls[:3] == ["deploy", "start_bm", "cold_start"]
    assert sorted(ops.stopped) == ["bm-proc", "srv-proc"]
    assert any("Rocket League closed" in l for l in log)


def test_helpers_that_were_already_running_are_left_alone():
    ops = FakeOps(bm=True, srv=True)
    assert Lifecycle(ops, lambda m: None, poll_s=0).play() == 0
    assert "start_bm" not in ops.calls and ops.stopped == []


def test_game_already_running_no_dll_update_no_wait():
    ops = FakeOps(rl="rlbot", bm=True, srv=True, rl_ticks=None)
    assert Lifecycle(ops, lambda m: None).play() == 0
    assert "deploy" not in ops.calls and "sleep" not in ops.calls


def test_dll_locked_is_logged_not_fatal():
    ops = FakeOps(deploy=RuntimeError("locked"))
    log = []
    assert Lifecycle(ops, log.append, poll_s=0).play() == 0
    assert any("not updated" in l for l in log)


def test_cold_start_failure_stops_own_helpers():
    ops = FakeOps(cold_rc=1)
    assert Lifecycle(ops, lambda m: None).play() == 3
    assert ops.stopped == ["bm-proc"]


def test_no_double_start_while_busy():
    ops = FakeOps()
    life = Lifecycle(ops, lambda m: None)
    life.busy = True
    assert life.play() == 1 and ops.calls == []


class CrashOps(FakeOps):
    """cold_start returns the codes in order (2 = game died during startup)."""

    def __init__(self, codes):
        super().__init__()
        self.codes, self.slept = list(codes), []

    def run_cold_start(self, log):
        self.cold_rc = self.codes.pop(0)
        return super().run_cold_start(log)

    def sleep(self, s):
        self.slept.append(s)


def test_startup_crash_is_retried_once():
    ops = CrashOps([2, 0])
    assert Lifecycle(ops, log=lambda *_: None).play() == 0
    assert ops.calls.count("cold_start") == 2 and ops.calls.count("start_bm") == 1


def test_two_startup_crashes_give_up():
    ops = CrashOps([2, 2, 0])
    assert Lifecycle(ops, log=lambda *_: None).play() == 3
    assert ops.calls.count("cold_start") == 2 and ops.codes == [0]


def test_other_cold_start_failure_is_not_retried():
    ops = CrashOps([1, 0])
    assert Lifecycle(ops, log=lambda *_: None).play() == 3
    assert ops.calls.count("cold_start") == 1
