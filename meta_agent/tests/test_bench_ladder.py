"""scripts/bench_ladder.py: ladder rules (user, 2026-12-07) and the bot-process cleanup matcher."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
import bench_ladder as b  # noqa: E402


def game(level, margin):
    return {"level": level, "margin": margin, "result": "win" if margin > 0 else "loss"}


@pytest.mark.parametrize("margin,jump", [(1, 1), (2, 1), (3, 2), (4, 2), (5, 3), (6, 3), (7, 4), (9, 4)])
def test_win_margin_sets_the_jump(margin, jump):
    assert b.next_level(game(4, margin)) == 4 + jump


def lost(level, margin):
    """a decided best-of-3 loss: the middle margin is `margin`."""
    return [game(level, margin), game(level, margin), game(level, margin)]


@pytest.mark.parametrize("margin,tier,div", [(-1, "S2", "Div II"), (-2, "S2", "Div I"), (-3, "S1", "Div IV"), (-4, "S1", "Div IV")])
def test_loss_margin_gives_rank(margin, tier, div):
    r = b.rank_of([game(1, 8), game(4, 2), *lost(5, margin)])     # beat S1 (level 4), lost to S2 (level 5)
    assert (r["rank"], r["division"]) == (tier, div)


@pytest.mark.parametrize("margin,div", [(-5, "Div II"), (-6, "Div I"), (-7, "Div I")])
def test_big_loss_gives_division_of_last_beaten(margin, div):
    r = b.rank_of([game(1, 2), *lost(2, margin)])
    assert (r["rank"], r["division"]) == ("B1", div)


def test_deciding_loss_needs_three_matches_and_the_middle_margin_counts():
    rs = [game(1, 2), game(2, -6)]
    assert b.plan_level(rs) == 2 and b.rank_of(rs) is None
    rs.append(game(2, 3))
    assert b.plan_level(rs) == 2                       # 1-1: third match decides
    rs.append(game(2, -1))
    assert b.plan_level(rs) is None
    r = b.rank_of(rs)
    assert (r["rank"], r["division"], r["lost_by"]) == ("B2", "Div II", 1)      # middle of -6, +3, -1


def test_winning_two_of_three_beats_the_level_and_climbs_on():
    rs = [game(1, 2), game(2, -6), game(2, 3), game(2, 4)]
    assert b.plan_level(rs) == 4                       # middle margin +3 -> jump two levels from level 2
    assert b.rank_of(rs) is None


def test_loss_after_a_jump_backtracks_over_skipped_levels():
    rs = [game(4, 7), game(8, -3)]                     # mercy at S1 jumps to level 8, lost there
    assert b.plan_level(rs) == 5 and b.rank_of(rs) is None
    rs.append(game(5, 9))                              # a big win while backtracking still moves only one level
    assert b.plan_level(rs) == 6
    rs += lost(6, -1)                                  # loses a skipped level: that is now the deciding loss
    assert b.plan_level(rs) is None
    r = b.rank_of(rs)
    assert (r["rank"], r["division"], r["lost_to"], r["beat_up_to"]) == ("S3", "Div II", "S3", "S2")


def test_all_skipped_levels_beaten_then_series_at_the_original_loss():
    rs = [game(4, 5), game(7, -3), game(5, 1), game(6, 2)]
    assert b.plan_level(rs) == 7
    rs += [game(7, -3), game(7, -3)]
    r = b.rank_of(rs)
    assert (r["rank"], r["division"], r["lost_to"]) == ("S3", "Div IV", "G1")


def test_ssl_has_no_divisions():
    r = b.rank_of([game(21, 3), game(22, -2), game(22, -2), game(22, -2)])
    assert (r["rank"], r["division"]) == ("SSL", None)


def test_new_bot_and_errors_have_no_rank():
    assert b.plan_level([]) == 1
    assert b.rank_of([game(1, 2)]) is None
    assert b.rank_of([{"level": 1, "result": "error"}]) is None


class Proc:
    def __init__(self, pid, name, exe, cmd, killed):
        self.pid, self.info, self._killed = pid, {"pid": pid, "name": name, "exe": exe, "cmdline": cmd}, killed

    def kill(self):
        self._killed.append(self.pid)

    def children(self, recursive=False):
        return []

    def name(self):
        return self.info["name"]


def test_cleanup_kills_only_bot_processes(monkeypatch):
    killed = []
    procs = [
        Proc(1, "python.exe", r"D:\ranked mode\rl-local-ranked\.venv\Scripts\python.exe",
             [r".venv\Scripts\python.exe", "-u", r"scripts\v4bridge.py", "x.cfg"], killed),
        Proc(2, "python.exe", r"C:\py\python.exe", ["python", r"D:\ranked mode\vendor\EvilRLBot\build\windows-source\v4_runtime\worker.py"], killed),
        Proc(3, "bot.exe", r"D:\ranked mode\botpack\NoobBlack\x\bot.exe", ["bot.exe"], killed),
        Proc(4, "bash.exe", r"C:\Program Files\Git\bin\bash.exe", ["bash", "-c", "sed scripts/v4bridge.py; ls 'D:/ranked mode/botpack/'"], killed),
        Proc(5, "python.exe", r"C:\py\python.exe", ["python", "scripts/gen_v4_bots.py"], killed),
        Proc(6, "RocketLeague.exe", r"D:\epic\rocketleague\Binaries\Win64\RocketLeague.exe", ["RocketLeague.exe"], killed),
    ]
    monkeypatch.setattr(b.psutil, "process_iter", lambda *a, **k: procs)
    b.kill_bots()
    assert sorted(killed) == [1, 2, 3]


def test_cleanup_spares_the_server_console(monkeypatch):
    killed = []
    kids = [Proc(11, "conhost.exe", "", [], killed), Proc(12, "cmd.exe", "", [], killed), Proc(13, "GGLBot.exe", "", [], killed)]
    server = Proc(10, "RLBotServer.exe", r"C:\x\RLBotServer.exe", ["RLBotServer.exe", "23234"], killed)
    server.children = lambda recursive=False: kids
    monkeypatch.setattr(b.psutil, "process_iter", lambda *a, **k: [server])
    b.kill_bots()
    assert sorted(killed) == [12, 13]


def test_bridge_timing_and_slow_threshold():
    line = "20:39:31     INFO:      Kamael[ v5_bridge.py:653 - get_output() ] V4 bridge metrics n=240 p50=%sms p95=9.9ms\n"
    text = "".join(line % v for v in ("40.0", "30.0", "6.0", "7.0", "5.0", "6.5"))
    assert b.bridge_p50(text) == 6.25              # two warm-up lines skipped
    assert b.bridge_p50("no timing here") is None
    assert b.too_slow(6.25, 2.0) and not b.too_slow(6.25, 1.0) and not b.too_slow(None, 2.0)
    assert b.rank_of([game(1, 1), {"level": 2, "result": "slow"}]) is None
    assert b.plan_level([game(1, 1), {"level": 2, "result": "slow"}]) == 2


def test_missed_ticks_threshold():
    assert b.misses_ticks(2.0) and b.misses_ticks(1.3)
    assert not b.misses_ticks(1.0) and not b.misses_ticks(1.16) and not b.misses_ticks(None)


def test_generated_v4_run_command_is_clean():
    import gen_v4_bots
    assert gen_v4_bots.BRIDGE_CMD == r".venv\Scripts\python.exe -u scripts\v4bridge.py"
    assert "\v" not in gen_v4_bots.BRIDGE_CMD
