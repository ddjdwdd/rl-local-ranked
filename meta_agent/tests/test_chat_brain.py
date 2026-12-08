"""5C chat_brain unit tests: personality weights, event detection, tilt/FF thresholds, timing/cooldown, human_chat parsing."""
import json
import random
import time
from collections import Counter

import pytest
from rlbot import flat

from meta_agent import chat_brain as cb
from meta_agent.chat_brain import ChatBrain, PERSONALITIES, QC

QC_TABLE = json.loads((cb.ROOT / "config" / "quickchat_table.json").read_text(encoding="utf-8"))


def pkt(score=(0, 0), phase=flat.MatchPhase.Active, elapsed=30.0, goals=(0, 0), own=(0, 0), saves=(0, 0), demos=(0, 0),
        dead=(0.0, 0.0), teams=(0, 1), bots=(False, True), wall=None):
    players = [flat.PlayerInfo(team=teams[i], is_bot=bots[i], name=f"p{i}",
                               score_info=flat.ScoreInfo(goals=goals[i], own_goals=own[i], saves=saves[i], demolitions=demos[i]),
                               demolished_timeout=dead[i]) for i in range(len(teams))]
    return flat.GamePacket(players=players, teams=[flat.TeamInfo(team_index=0, score=score[0]), flat.TeamInfo(team_index=1, score=score[1])],
                           match_info=flat.MatchInfo(match_phase=phase, seconds_elapsed=elapsed if wall is None else wall, game_time_remaining=300.0 - elapsed), balls=[])


def brain(tmp_path, personality, mode="1v1", index=1, team=1, seed=1):
    return ChatBrain("p%d" % index, index, team, personality, mode, out_path=tmp_path / "bot_chat.jsonl",
                     human_chat_path=tmp_path / "human_chat.jsonl", rng=random.Random(seed), qc_table=QC_TABLE, cfg={})


class Always(random.Random):
    """rng whose random() is 0 -> every probability roll passes."""
    def random(self):
        return 0.0


def renders(event, personality):
    """every option of RESPONSES[event][personality] as the list of msgs it writes."""
    return [[QC[v] if k == "qc" else v for k, v in opt] for opt in cb.RESPONSES[event][personality][1]]


def lines(tmp_path):
    p = tmp_path / "bot_chat.jsonl"
    return [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines()] if p.exists() else []


def test_weights_sum_and_roll_distribution():
    assert abs(sum(PERSONALITIES.values()) - 1.0) < 1e-9
    rng = random.Random(42); n = 100_000
    c = Counter(cb.roll_personality(rng) for _ in range(n))
    for name, w in PERSONALITIES.items():
        assert abs(c[name] / n - w) < 0.01, (name, c[name] / n, w)


def test_all_qc_ids_exist_in_game_table():
    assert set(QC.values()) <= set(QC_TABLE), set(QC.values()) - set(QC_TABLE)


def test_human_goal_triggers_what_a_save_triple_spam(tmp_path):
    b = brain(tmp_path, "what_a_save_spammer"); b.rng = Always()
    b.tick(pkt(), now=0.0)
    b.tick(pkt(score=(1, 0), goals=(1, 0)), now=1.0)
    b.tick(pkt(score=(1, 0), goals=(1, 0)), now=10.0)
    msgs = [l["msg"] for l in lines(tmp_path)]
    assert msgs in renders("human_goal_vs", "what_a_save_spammer")


def test_timing_delay_and_spam_spacing(tmp_path):
    b = brain(tmp_path, "what_a_save_spammer")
    b._emit_lines([("qc", "what_a_save")] * 3, 100.0, 0)
    ats = sorted(o.at for o in b._heap)
    assert cb.REACT_MIN <= ats[0] - 100.0 <= cb.REACT_MAX
    assert ats[1] - ats[0] == pytest.approx(cb.SPAM_SPACING) and ats[2] - ats[1] == pytest.approx(cb.SPAM_SPACING)
    b.flush(100.0 + ats[0] - 100.0 - 0.01)
    assert not b.sent                                         # nothing before the reaction delay


def test_cooldown_after_three_messages(tmp_path):
    b = brain(tmp_path, "what_a_save_spammer")
    for i in range(5):
        b.say("qc", "Group3Message3", 0, 0.0, delay=i * 0.25)
    for t in (0.0, 0.25, 0.5, 0.75, 1.0):
        b.flush(t)
    assert len(b.sent) == 3                                   # 4th/5th inside the 3 s cooldown are dropped
    b.say("qc", "Group3Message3", 0, 4.0, delay=0.0); b.flush(4.0)
    assert len(b.sent) == 4


def test_own_goal_and_save_and_demo_events(tmp_path):
    b = brain(tmp_path, "passive_aggressive"); b.rng = Always()
    b.tick(pkt(), now=0.0)
    b.tick(pkt(score=(0, 1), own=(1, 0)), now=1.0)            # human own goal -> "Thanks!"
    b.tick(pkt(score=(0, 1), own=(1, 0)), now=5.0)
    assert [l["msg"] for l in lines(tmp_path)] in renders("human_own_goal", "passive_aggressive")
    n = len(lines(tmp_path))
    b.tick(pkt(score=(0, 1), own=(1, 0), demos=(1, 0), dead=(0.0, 3.0)), now=20.0)   # human demoed the bot -> "Nice demo!"
    b.tick(pkt(score=(0, 1), own=(1, 0), demos=(1, 0), dead=(0.0, 3.0)), now=25.0)
    assert [l["msg"] for l in lines(tmp_path)[n:]] in renders("demoed_by_human", "passive_aggressive")
    n = len(lines(tmp_path))
    b.tick(pkt(score=(0, 1), own=(1, 0), demos=(1, 1), dead=(3.0, 0.0)), now=40.0)   # bot demoed the human -> "Nice bump!"
    b.tick(pkt(score=(0, 1), own=(1, 0), demos=(1, 1), dead=(3.0, 0.0)), now=45.0)
    assert [l["msg"] for l in lines(tmp_path)[n:]] in renders("demoed_human", "passive_aggressive")


def test_kickoff_goal_and_replay_toxic(tmp_path):
    b = brain(tmp_path, "full_toxic_text"); b.rng = Always()
    b.tick(pkt(phase=flat.MatchPhase.Countdown, elapsed=0.0), now=0.0)
    b.tick(pkt(phase=flat.MatchPhase.Kickoff, elapsed=0.0), now=0.1)       # kickoff_start -> "free elo" (text)
    b.tick(pkt(phase=flat.MatchPhase.Active, elapsed=3.0), now=3.0)
    b.tick(pkt(phase=flat.MatchPhase.GoalScored, score=(0, 1), goals=(0, 1), elapsed=4.0), now=4.0)   # bot scores 4 s after kickoff
    b.tick(pkt(phase=flat.MatchPhase.Replay, score=(0, 1), goals=(0, 1), elapsed=4.0), now=10.0)
    b.tick(pkt(phase=flat.MatchPhase.Replay, score=(0, 1), goals=(0, 1), elapsed=4.0), now=20.0)
    msgs = [l["msg"] for l in lines(tmp_path)]
    k, g, r = (renders(e, "full_toxic_text") for e in ("kickoff_start", "kickoff_goal_self", "replay"))
    assert any(msgs[:len(o)] == o for o in k)
    assert any(o[0] in msgs for o in g) and any(o[0] in msgs for o in r)


def test_silent_grinder_mostly_silent(tmp_path):
    b = brain(tmp_path, "silent_grinder", seed=3)
    b.tick(pkt(), now=0.0)
    b.tick(pkt(score=(0, 1), goals=(0, 1)), now=1.0); b.tick(pkt(score=(0, 1), goals=(0, 1)), now=9.0)
    assert lines(tmp_path) == []


def test_tilted_2v2_team_chat_and_ff_threshold(tmp_path):
    # human (0) + tilted bot teammate (1) on team 0 vs two bots
    kw = dict(teams=(0, 0, 1, 1), bots=(False, True, True, True), goals=(0, 0, 0, 0), own=(0,) * 4, saves=(0,) * 4, demos=(0,) * 4, dead=(0.0,) * 4)
    b = ChatBrain("p1", 1, 0, "tilted_2v2_teammate", "2v2", out_path=tmp_path / "bot_chat.jsonl",
                  human_chat_path=tmp_path / "h.jsonl", rng=Always(), qc_table=QC_TABLE, cfg={})
    b.tick(pkt(elapsed=60.0, **kw), now=0.0)
    kw2 = dict(kw, goals=(0, 0, 2, 0))
    b.tick(pkt(score=(0, 2), elapsed=80.0, **kw2), now=1.0)     # down 2 but before 90 s elapsed: no ff
    b.tick(pkt(score=(0, 2), elapsed=80.0, **kw2), now=5.0)
    assert not any(l.get("cmd") for l in lines(tmp_path))
    assert all(l["channel"] == 1 for l in lines(tmp_path) if not l["preset"])   # flames are team-only in 2v2
    kw3 = dict(kw, goals=(0, 0, 3, 0))
    b.tick(pkt(score=(0, 3), elapsed=95.0, **kw3), now=10.0)
    b.tick(pkt(score=(0, 3), elapsed=95.0, **kw3), now=15.0)
    out = lines(tmp_path)
    assert [l for l in out if l.get("cmd") == "ff_vote"] and any(l["msg"] == "ff" and l["channel"] == 1 for l in out)
    b.tick(pkt(score=(0, 4), elapsed=120.0, **dict(kw, goals=(0, 0, 4, 0))), now=20.0); b.tick(pkt(score=(0, 4), elapsed=120.0, **dict(kw, goals=(0, 0, 4, 0))), now=30.0)
    assert len([l for l in lines(tmp_path) if l.get("cmd")]) == 1   # votes once


def test_tilted_never_votes_ff_in_1v1(tmp_path):
    b = brain(tmp_path, "tilted_2v2_teammate"); b.rng = Always()
    b.tick(pkt(elapsed=100.0), now=0.0)
    b.tick(pkt(score=(3, 0), goals=(3, 0), elapsed=100.0), now=1.0); b.tick(pkt(score=(3, 0), goals=(3, 0), elapsed=100.0), now=9.0)
    assert not any(l.get("cmd") for l in lines(tmp_path))


@pytest.mark.parametrize("line,expected", [
    ('{"ts":1,"channel":0,"preset":true,"msg":"Group2Message1"}', ("human_compliment", 0)),
    ('{"ts":1,"channel":0,"preset":true,"msg":"Group5Message1"}', ("human_gg", 0)),
    ('{"ts":1,"channel":1,"preset":true,"msg":"Group4Message4"}', ("human_sorry", 1)),
    ('{"ts":1,"channel":0,"preset":false,"msg":"ez trash"}', ("human_toxic", 0)),
    ('{"ts":1,"channel":0,"preset":false,"msg":"gg wp"}', ("human_gg", 0)),
    ('{"ts":1,"channel":0,"preset":false,"msg":"hello there"}', ("human_other", 0)),
    ('not json', None),
    ('{"msg": 5}', None),
])
def test_parse_human_chat_line(line, expected):
    assert cb.parse_human_chat_line(line) == expected


def test_human_chat_tail_skips_old_and_replies(tmp_path):
    h = tmp_path / "human_chat.jsonl"
    h.write_text('{"ts":1,"channel":0,"preset":true,"msg":"Group5Message1"}\n', encoding="utf-8")   # before the match: ignored
    b = brain(tmp_path, "wholesome_gg"); b.rng = Always()
    for i in range(30):
        b.tick(pkt(), now=float(i) * 0.01)
    assert lines(tmp_path) == []
    with open(h, "a", encoding="utf-8") as f:
        f.write('{"ts":2,"channel":0,"preset":true,"msg":"Group2Message1"}\n{"ts":2,"channel":0,"preset":false,"msg":"partial')   # last line incomplete
    for i in range(30):
        b.tick(pkt(), now=1.0 + i * 0.01)
    b.tick(pkt(), now=5.0)
    assert [l["msg"] for l in lines(tmp_path)] in renders("human_compliment", "wholesome_gg")   # reply to "Nice shot!"


def test_tick_cost_under_0_1_ms(tmp_path):
    b = brain(tmp_path, "passive_aggressive")
    p = pkt(); b.tick(p, now=0.0)
    n = 5000; t0 = time.perf_counter()
    for i in range(n):
        b.tick(p, now=i / 120)
    per = (time.perf_counter() - t0) / n * 1000
    assert per < 0.1, per


def test_tier2_off_by_default(tmp_path):
    b = brain(tmp_path, "full_toxic_text")
    assert b.tier2.enabled is False and b.tier2._th is None


def test_no_replay_trash_talk_after_conceding(tmp_path):
    b = brain(tmp_path, "full_toxic_text"); b.rng = Always()
    b.tick(pkt(), now=0.0)
    b.tick(pkt(score=(1, 0), goals=(1, 0), phase=flat.MatchPhase.GoalScored), now=1.0)   # human scores
    b.tick(pkt(score=(1, 0), goals=(1, 0), phase=flat.MatchPhase.Replay), now=3.0)
    b.tick(pkt(score=(1, 0), goals=(1, 0), phase=flat.MatchPhase.Replay), now=10.0)
    msgs = [l["msg"] for l in lines(tmp_path)]
    assert msgs in renders("human_goal_vs", "full_toxic_text")


def test_three_unique_reactions_per_event_and_personality():
    for event, per in cb.RESPONSES.items():
        for pers, (prob, opts) in per.items():
            assert pers in PERSONALITIES and 0 < prob <= 1, (event, pers)
            assert len(opts) == 3 and len({tuple(o) for o in opts}) == 3, (event, pers)
            for o in opts:
                for k, v in o:
                    assert k in ("qc", "text", "flame") and (k != "qc" or v in QC), (event, pers, v)


def test_reaction_never_repeats_back_to_back(tmp_path):
    b = brain(tmp_path, "full_toxic_text", seed=7); b.rng.random = lambda: 0.0
    picks = []
    for i in range(200):
        b.react("human_toxic", float(i) * 10)
        picks.append(b._last_opt["human_toxic"])
    assert all(a != c for a, c in zip(picks, picks[1:])) and set(picks) == {0, 1, 2}


def test_ff_uses_game_clock_not_wall_time(tmp_path):
    """live 19:41: seconds_elapsed (replays + countdowns) passed 90 s while the clock showed 4:11 -> no ff yet."""
    kw = dict(teams=(0, 0, 1, 1), bots=(False, True, True, True), own=(0,) * 4, saves=(0,) * 4, demos=(0,) * 4, dead=(0.0,) * 4)
    b = ChatBrain("p1", 1, 0, "tilted_2v2_teammate", "2v2", out_path=tmp_path / "bot_chat.jsonl",
                  human_chat_path=tmp_path / "h.jsonl", rng=Always(), qc_table=QC_TABLE, cfg={})
    b.tick(pkt(elapsed=40.0, wall=100.0, goals=(0, 0, 3, 0), score=(0, 3), **kw), now=0.0)
    b.tick(pkt(elapsed=49.0, wall=140.0, goals=(0, 0, 4, 0), score=(0, 4), **kw), now=1.0)
    b.tick(pkt(elapsed=49.0, wall=140.0, goals=(0, 0, 4, 0), score=(0, 4), **kw), now=9.0)
    assert not any(l.get("cmd") for l in lines(tmp_path))


def run30(b, p, now):
    for i in range(30):
        b.tick(p, now=now + i * 0.01)


def cmds(path):
    return [l["cmd"] for l in lines(path) if l.get("cmd")]


# mercy FF (user 2026-12-08). Bot = team 1 (score[1]); elapsed = clock seconds played.
# 1) from 3:30 left (90 s played): deficit >= 6 -> forfeit at once.
# 2) from 2:00 left (180 s played): no comeback possible (deficit >= 4 and rate * minutes left < deficit - 2, rate =
#    (goals + 2) / (minutes + 1)) -> armed; forfeit when the opponent next scores; a bot goal discards it.
def goal(b, before, after, elapsed, now):
    b.tick(pkt(score=before, goals=before, elapsed=elapsed), now=now)
    b.tick(pkt(score=after, goals=after, elapsed=elapsed), now=now + 0.01)
    b.flush(now + 50.0)


def test_lead_6_forfeits_at_once_from_3_30_left(tmp_path):
    b = brain(tmp_path, "silent_grinder")
    run30(b, pkt(score=(6, 0), goals=(6, 0), elapsed=89.0), 0.0); b.flush(50.0)
    assert cmds(tmp_path) == []                                    # 3:31 left: not yet
    run30(b, pkt(score=(6, 0), goals=(6, 0), elapsed=90.0), 60.0); b.flush(200.0)
    assert cmds(tmp_path) == ["ff_vote"] and b.mercy_ff["reason"] == "lead"


def test_no_instant_ff_without_6_goal_lead(tmp_path):
    b = brain(tmp_path, "silent_grinder")
    run30(b, pkt(score=(4, 0), goals=(4, 0), elapsed=190.0), 0.0); b.flush(200.0)   # 1:50 left: lead 4 < 5 needed; hopeless -> only armed
    assert cmds(tmp_path) == [] and b.mercy_armed


def test_comeback_ff_on_next_opponent_goal(tmp_path):
    b = brain(tmp_path, "silent_grinder")
    run30(b, pkt(score=(4, 0), goals=(4, 0), elapsed=200.0), 0.0)   # 0.46 gpm * 1:40 = 0.77 < 2 -> armed
    assert b.mercy_armed and cmds(tmp_path) == []
    goal(b, (4, 0), (5, 0), 205.0, 10.0)
    assert cmds(tmp_path) == ["ff_vote"] and b.mercy_ff["reason"] == "comeback"


def test_bot_goal_discards_then_next_opponent_goal_forfeits(tmp_path):
    b = brain(tmp_path, "silent_grinder")
    run30(b, pkt(score=(4, 0), goals=(4, 0), elapsed=200.0), 0.0)
    goal(b, (4, 0), (4, 1), 210.0, 10.0)                             # bot scores -> discarded, stays hopeful
    assert not b.mercy_armed and cmds(tmp_path) == []
    goal(b, (4, 1), (5, 1), 220.0, 100.0)                            # opponent scores: 0.64 gpm * 1:20 = 0.86 < 2 -> ff
    assert cmds(tmp_path) == ["ff_vote"]


def test_opponent_goal_before_2_00_left_does_not_forfeit(tmp_path):
    b = brain(tmp_path, "silent_grinder")
    goal(b, (4, 0), (5, 0), 150.0, 0.0)
    assert cmds(tmp_path) == []


def test_opponent_goal_with_comeback_still_possible(tmp_path):
    b = brain(tmp_path, "silent_grinder")
    goal(b, (6, 5), (7, 5), 185.0, 0.0)                              # deficit 2 -> keep playing
    goal(b, (7, 3), (8, 3), 190.0, 100.0)                            # deficit 5: (3+2)/4.17 gpm * 1:50 = 2.2 < 5-2 -> ff
    assert cmds(tmp_path) == ["ff_vote"]


def test_mercy_ff_never_after_match_end_or_in_overtime(tmp_path):
    b = brain(tmp_path, "silent_grinder")
    run30(b, pkt(score=(6, 0), goals=(6, 0), elapsed=300.0, phase=flat.MatchPhase.Ended), 0.0); b.flush(100.0)
    assert cmds(tmp_path) == []
    (tmp_path / "ot").mkdir()
    b2 = brain(tmp_path / "ot", "silent_grinder")
    p = pkt(score=(6, 0), goals=(6, 0), elapsed=300.0)
    p = flat.GamePacket(players=p.players, teams=p.teams, balls=[], match_info=flat.MatchInfo(
        match_phase=flat.MatchPhase.Active, seconds_elapsed=320.0, game_time_remaining=0.0, is_overtime=True))
    run30(b2, p, 0.0); b2.flush(100.0)
    assert cmds(tmp_path / "ot") == []

@pytest.mark.parametrize("left,lead", [(210, 6), (120, 6), (119, 5), (90, 5), (89, 4), (60, 4), (59, 3), (30, 3), (29, 2), (0, 2)])
def test_mercy_lead_drops_gradually_from_2_00_left(left, lead):
    assert cb.mercy_lead(left) == lead


def test_mercy_lead_4_at_1_00_left_forfeits(tmp_path):
    b = brain(tmp_path, "silent_grinder")
    run30(b, pkt(score=(4, 0), goals=(4, 0), elapsed=210.0), 0.0); b.flush(50.0)
    assert cmds(tmp_path) == []                                    # 1:30 left: needs 5
    run30(b, pkt(score=(4, 0), goals=(4, 0), elapsed=240.0), 60.0); b.flush(200.0)
    assert cmds(tmp_path) == ["ff_vote"] and b.mercy_ff["reason"] == "lead"

# launcher toggles (data/settings.json): bot chat off -> no lines; auto-FF off -> no mercy forfeit
def test_auto_ff_toggle_off_blocks_mercy(tmp_path):
    b = ChatBrain("p1", 1, 1, "silent_grinder", "1v1", out_path=tmp_path / "bot_chat.jsonl",
                  human_chat_path=tmp_path / "human_chat.jsonl", rng=random.Random(1), qc_table=QC_TABLE, cfg={},
                  settings={"auto_ff": False})
    run30(b, pkt(score=(6, 0), goals=(6, 0), elapsed=120.0), 0.0); b.flush(200.0)
    assert cmds(tmp_path) == [] and b.chat_on


def test_bot_chat_toggle_off_blocks_lines(tmp_path):
    b = ChatBrain("p1", 1, 1, "wholesome_gg", "1v1", out_path=tmp_path / "bot_chat.jsonl",
                  human_chat_path=tmp_path / "human_chat.jsonl", rng=Always(), qc_table=QC_TABLE, cfg={},
                  settings={"bot_chat": False})
    assert not b.say("text", "gg", 0, 0.0) and b.auto_ff_on
    b.flush(100.0)
    assert not (tmp_path / "bot_chat.jsonl").exists()


def test_settings_file_read(tmp_path, monkeypatch):
    f = tmp_path / "settings.json"; f.write_text('{"bot_chat": false}')
    monkeypatch.setattr(cb, "SETTINGS", f)
    b = ChatBrain("p1", 1, 1, "silent_grinder", "1v1", out_path=tmp_path / "o.jsonl", human_chat_path=tmp_path / "h.jsonl",
                  qc_table=QC_TABLE, cfg={})
    assert not b.chat_on and b.auto_ff_on
