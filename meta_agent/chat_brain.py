"""Phase 5C: contextual + toxic bot chat (Tier 1 always on, Tier 2 optional async LLM, default OFF).

Delivery (verified live 2026-12-07): this module appends JSON lines to runtime/bot_chat.jsonl; the BakkesMod plugin polls the
file every 0.1 s and calls HUDBase_TA.Message_TA with the bot's PRI, so lines show in Rocket League's real chat box under the
bot's name/team colour. Quick chats use the game's own preset IDs (config/quickchat_table.json, dumped from
Localize("ChatPresets", "Group<g>Message<m>") by `lr_qc_dump`). Team-only lines (channel 1) of the other team are never shown
to the human (plugin side). RLBot v5 MatchComm `display` did NOT reach the chat box (live test), so it is not used.

Tier 1 cost: a few int compares per player per tick + a heap peek; human chat file is stat'ed every 30 ticks.
Heuristic events (open-net miss, whiff near net) are approximations from packet data, not game events.
"""
from __future__ import annotations

import heapq
import math
import json
import os
import queue
import random
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RUNTIME = ROOT / "runtime"
QC_TABLE = ROOT / "config" / "quickchat_table.json"
CHAT_CFG = ROOT / "config" / "chat.json"
SETTINGS = ROOT / "data" / "settings.json"   # launcher toggles: {"bot_chat": bool, "auto_ff": bool}; missing -> both on

# user spec 2026-12-06 (weights sum to 1.0)
PERSONALITIES = {
    "silent_grinder": 0.25,
    "wholesome_gg": 0.20,
    "passive_aggressive": 0.20,
    "what_a_save_spammer": 0.20,
    "tilted_2v2_teammate": 0.10,
    "full_toxic_text": 0.05,
}

# timing (user spec): reaction 0.4-1.8 s, 0.25 s spacing inside a spam burst, RL-style 3 s cooldown after a 3-message burst
REACT_MIN, REACT_MAX = 0.4, 1.8
SPAM_SPACING = 0.25
BURST_MAX, BURST_WINDOW, COOLDOWN = 3, 2.0, 3.0
MATCH_SECONDS = 300.0
FF_AFTER_ELAPSED = 90.0          # 5:00 match, "3:30 remaining" = 90 s elapsed (user-stated rule, see 5B forfeit)
# auto-forfeit (user 2026-12-08), never in overtime or after the end; sent as the normal ff_vote command: the plugin forfeits
# a team with no human at once; on the human's team the bot only types "ff" (the human keeps the choice).
# Mercy: from 3:30 left a MERCY_LEAD deficit forfeits at once. Comeback: from 2:00 left, when the team's own goals-per-minute
# rate says no comeback is possible, it forfeits on the opponent's next goal; its own goal discards that.
MERCY_MAX_GOALS_PER_MINUTE = 4.0   # fastest pace counted (1 goal per 15 s); the real pace is the team's own rate (_maybe_mercy_ff)
MERCY_MIN_DEFICIT = 4   # user 2026-12-08: min 3, then "add 1 goal to every case" -> 4
MERCY_MARGIN = 2          # user 2026-12-08: ff only if expected goals < deficit - 2 (margin 1, then +1 goal to every case)
MERCY_PRIOR_GOALS = 2.0   # rate = (goals + 2) / (minutes + 1): +1 'not never scoring' and +1 goal over +1 minute head start
MERCY_PRIOR_MINUTES = 1.0
MERCY_LEAD = 6            # user 2026-12-08: a 6-goal lead ends it at once (from 3:30 left, the normal FF time)
MERCY_LEAD_MIN = 2        # user 2026-12-08: lower the mercy lead gradually, minimum 2 (1:00 left = 4, as asked before)
MERCY_LEAD_SECONDS = 30.0 # user 2026-12-08: starts dropping at 2:00 left: lead = 2 + floor(seconds left / 30), clamped to 2..6
                          # (6 until 2:00, 5 from 1:59, 4 from 1:29 incl. 1:00, 3 from 0:59, 2 from 0:29)


def mercy_lead(left: float) -> int:
    return max(MERCY_LEAD_MIN, min(MERCY_LEAD, MERCY_LEAD_MIN + math.floor(left / MERCY_LEAD_SECONDS)))
COMEBACK_CHECK_PLAYED = 180.0   # user 2026-12-08: from 2:00 left, if no comeback is possible (rate rule) the bot forfeits
                                # when the opponent next scores; a bot goal discards that, a later opponent goal re-checks


def mercy_ended_phase() -> int:
    """MatchPhase.Ended as int (no forfeit once the match is over: time left 0 would always pass the rule)."""
    from rlbot import flat
    return int(flat.MatchPhase.Ended)

# Quick chat IDs (game's own table; text in config/quickchat_table.json)
QC = {
    "i_got_it": "Group1Message1", "need_boost": "Group1Message2", "take_shot": "Group1Message3", "defending": "Group1Message4",
    "go_for_it": "Group1Message5", "all_yours": "Group1Message7", "rotating_back": "Group1Message16",
    "nice_shot": "Group2Message1", "great_pass": "Group2Message2", "thanks": "Group2Message3", "what_a_save": "Group2Message4",
    "nice_one": "Group2Message5", "what_a_play": "Group2Message6", "nice_block": "Group2Message8", "nice_bump": "Group2Message9",
    "nice_demo": "Group2Message10", "we_got_this": "Group2Message11",
    "omg": "Group3Message1", "noooo": "Group3Message2", "wow": "Group3Message3", "close_one": "Group3Message4", "no_way": "Group3Message5",
    "whew": "Group3Message7", "siiick": "Group3Message8", "calculated": "Group3Message9", "okay": "Group3Message11", "yes": "Group3Message12",
    "unlucky": "Group3Message13", "oof": "Group3Message15", "dots": "Group3Message16",
    "cursing": "Group4Message1", "no_problem": "Group4Message2", "whoops": "Group4Message3", "sorry": "Group4Message4",
    "my_bad": "Group4Message5", "my_fault": "Group4Message7", "all_good": "Group4Message8",
    "gg": "Group5Message1", "well_played": "Group5Message2", "that_was_fun": "Group5Message3", "what_a_game": "Group5Message6",
    "good_luck": "Group6Message1", "have_fun": "Group6Message2", "lets_do_this": "Group6Message5",
    "bumping": "Group1Message11", "great_clear": "Group2Message7", "holy_cow": "Group3Message6", "brutal": "Group3Message10",
    "this_isnt_rl": "Group3Message14", "be_careful": "Group3Message17", "lets_lock_in": "Group3Message18", "oops": "Group4Message6",
    "rematch": "Group5Message4", "nice_moves": "Group5Message7", "get_ready": "Group6Message3", "this_is_rl": "Group6Message4",
    "here_we_go": "Group6Message6", "ill_do_my_best": "Group6Message8",
}

# event -> {personality: (probability, [option1, option2, option3])}; exactly 3 unique options per pair (user 2026-12-07).
# An option is a list of lines: ("qc", key) quick chat, ("text", str) all-chat text, ("flame", str) = team chat in 2v2
# (all chat in 1v1). Several lines = spam burst. The same option is never picked twice in a row for one event.
L = lambda *ks: [("qc", k) for k in ks]
T = lambda *ts: [("text", t) for t in ts]
F = lambda *ts: [("flame", t) for t in ts]
SAVE3 = L("what_a_save", "what_a_save", "what_a_save")
RESPONSES = {
    "kickoff_start": {
        "wholesome_gg": (0.8, [L("good_luck"), L("have_fun"), L("good_luck", "have_fun")]),
        "passive_aggressive": (0.2, [L("good_luck"), L("get_ready"), L("ill_do_my_best")]),
        "what_a_save_spammer": (0.3, [L("lets_do_this"), L("here_we_go"), L("this_is_rl")]),
        "full_toxic_text": (0.4, [T("free elo"), T("this will be quick"), T("gl, you'll need it")]),
        "tilted_2v2_teammate": (0.2, [L("lets_lock_in"), T("dont throw"), L("get_ready")]),
        "silent_grinder": (0.05, [L("good_luck"), L("have_fun"), L("gg")])},
    "self_goal": {
        "wholesome_gg": (0.35, [L("yes"), L("whew"), L("we_got_this")]),
        "passive_aggressive": (0.5, [L("calculated"), L("okay"), L("thanks")]),
        "what_a_save_spammer": (0.45, [SAVE3, L("siiick", "siiick"), L("what_a_save", "calculated")]),
        "full_toxic_text": (0.7, [L("calculated"), T("ez"), T("too easy")]),
        "tilted_2v2_teammate": (0.3, [L("calculated"), L("yes"), T("finally something")]),
        "silent_grinder": (0.05, [L("yes"), L("calculated"), L("whew")])},
    "human_goal_vs": {
        "wholesome_gg": (0.6, [L("nice_shot"), L("what_a_play"), L("nice_one")]),
        "passive_aggressive": (0.55, [L("nice_shot"), L("wow"), L("okay")]),
        "what_a_save_spammer": (0.65, [SAVE3, L("what_a_save", "what_a_save"), L("nice_shot", "what_a_save")]),
        "full_toxic_text": (0.6, [T("lucky", "?"), T("lucky"), T("how", "lol")]),
        "tilted_2v2_teammate": (0.4, [F("??"), F("defend??"), L("cursing")]),
        "silent_grinder": (0.05, [L("nice_shot"), L("wow"), L("oof")])},
    "mate_goal": {
        "wholesome_gg": (0.7, [L("nice_shot"), L("great_pass"), L("what_a_play")]),
        "passive_aggressive": (0.35, [T("finally"), L("okay"), L("nice_shot")]),
        "what_a_save_spammer": (0.4, [L("what_a_save"), SAVE3, L("siiick")]),
        "full_toxic_text": (0.4, [T("ez"), L("calculated"), T("cant stop us")]),
        "tilted_2v2_teammate": (0.3, [L("calculated"), F("finally"), L("yes")]),
        "silent_grinder": (0.05, [L("nice_shot"), L("great_pass"), L("yes")])},
    "conceded": {
        "wholesome_gg": (0.25, [L("close_one"), L("we_got_this"), L("all_good")]),
        "passive_aggressive": (0.3, [L("okay"), L("wow"), L("dots")]),
        "what_a_save_spammer": (0.4, [SAVE3, L("what_a_save", "what_a_save"), L("no_way")]),
        "full_toxic_text": (0.3, [T("lag"), T("lucky"), T("whatever")]),
        "tilted_2v2_teammate": (0.6, [F("rotate bro"), F("where are you going"), F("my teammate is a bot")]),
        "silent_grinder": (0.03, [L("oof"), L("wow"), L("dots")])},
    "self_own_goal": {
        "wholesome_gg": (0.6, [L("whoops"), L("sorry"), L("my_bad")]),
        "passive_aggressive": (0.35, [L("dots"), L("okay"), L("oops")]),
        "what_a_save_spammer": (0.45, [L("whoops"), L("what_a_save"), L("oops", "oops")]),
        "full_toxic_text": (0.35, [L("oof"), T("lag"), T("ball was cursed")]),
        "tilted_2v2_teammate": (0.45, [L("cursing"), F("bro"), L("cursing", "cursing")]),
        "silent_grinder": (0.1, [L("sorry"), L("whoops"), L("my_fault")])},
    "human_own_goal": {
        "wholesome_gg": (0.3, [L("unlucky"), L("close_one"), L("all_good")]),
        "passive_aggressive": (0.6, [L("thanks"), L("thanks", "thanks"), L("wow")]),
        "what_a_save_spammer": (0.45, [L("what_a_save"), SAVE3, L("thanks")]),
        "full_toxic_text": (0.65, [T("thanks for the free goal", "lol"), T("thx"), T("wrong net buddy")]),
        "tilted_2v2_teammate": (0.6, [F("are you serious"), F("bro what"), L("cursing")]),
        "silent_grinder": (0.05, [L("thanks"), L("oof"), L("dots")])},
    "self_save": {
        "wholesome_gg": (0.15, [L("whew"), L("close_one"), L("i_got_it")]),
        "passive_aggressive": (0.15, [L("whew"), L("okay"), L("nice_block")]),
        "what_a_save_spammer": (0.35, [L("what_a_save"), SAVE3, L("what_a_save", "siiick")]),
        "full_toxic_text": (0.3, [T("denied"), T("not today"), T("nope")]),
        "tilted_2v2_teammate": (0.2, [F("you're welcome"), L("whew"), F("i have to do everything")]),
        "silent_grinder": (0.03, [L("whew"), L("close_one"), L("defending")])},
    "human_save_vs": {
        "wholesome_gg": (0.45, [L("what_a_save"), L("nice_block"), L("close_one")]),
        "passive_aggressive": (0.35, [L("what_a_save"), L("okay"), L("wow")]),
        "what_a_save_spammer": (0.65, [SAVE3, L("what_a_save", "what_a_save"), L("what_a_save", "no_way")]),
        "full_toxic_text": (0.3, [T("lucky save"), T("you got lucky"), T("?")]),
        "tilted_2v2_teammate": (0.3, [L("noooo"), L("cursing"), F("shoot it better")]),
        "silent_grinder": (0.03, [L("what_a_save"), L("close_one"), L("wow")])},
    "demoed_human": {
        "wholesome_gg": (0.2, [L("sorry"), L("oops"), L("whoops")]),
        "passive_aggressive": (0.4, [L("nice_bump"), L("okay"), L("thanks")]),
        "what_a_save_spammer": (0.3, [L("what_a_save"), L("nice_demo"), L("siiick")]),
        "full_toxic_text": (0.6, [T("sit"), T("stay down"), T("you good?")]),
        "tilted_2v2_teammate": (0.2, [L("calculated"), T("move"), L("bumping")]),
        "silent_grinder": (0.03, [L("sorry"), L("oops"), L("bumping")])},
    "demoed_by_human": {
        "wholesome_gg": (0.25, [L("nice_demo"), L("nice_bump"), L("wow")]),
        "passive_aggressive": (0.45, [L("nice_demo"), L("nice_bump"), L("wow")]),
        "what_a_save_spammer": (0.35, [L("nice_bump"), L("what_a_save"), L("no_way")]),
        "full_toxic_text": (0.5, [T("demo bot"), T("cant beat me fair huh"), T("tryhard")]),
        "tilted_2v2_teammate": (0.35, [L("cursing"), T("really?"), L("cursing", "cursing")]),
        "silent_grinder": (0.03, [L("oof"), L("nice_demo"), L("wow")])},
    "open_net_miss_human": {
        "wholesome_gg": (0.3, [L("unlucky"), L("close_one"), L("oof")]),
        "passive_aggressive": (0.55, [L("wow"), L("okay"), L("nice_shot")]),
        "what_a_save_spammer": (0.55, [L("what_a_save"), SAVE3, L("close_one")]),
        "full_toxic_text": (0.6, [T("how", "lol"), T("open net btw"), T("lmao")]),
        "tilted_2v2_teammate": (0.55, [F("HOW"), F("open net bro"), L("cursing")]),
        "silent_grinder": (0.05, [L("close_one"), L("whew"), L("oof")])},
    "whiff_near_net_human": {
        "wholesome_gg": (0.2, [L("unlucky"), L("close_one"), L("oof")]),
        "passive_aggressive": (0.35, [L("okay"), L("wow"), L("nice_shot")]),
        "what_a_save_spammer": (0.35, [L("what_a_save"), L("close_one"), L("whew")]),
        "full_toxic_text": (0.4, [T("whiff"), T("lol"), T("nice touch")]),
        "tilted_2v2_teammate": (0.5, [F("hit the ball??"), F("whiff"), L("cursing")]),
        "silent_grinder": (0.03, [L("whew"), L("close_one"), L("oof")])},
    "kickoff_goal_self": {
        "wholesome_gg": (0.35, [L("yes"), L("whew"), L("no_way")]),
        "passive_aggressive": (0.5, [L("calculated"), L("okay"), L("thanks")]),
        "what_a_save_spammer": (0.5, [SAVE3, L("siiick"), L("calculated")]),
        "full_toxic_text": (0.75, [T("kickoff diff"), T("learn kickoffs"), L("calculated")]),
        "tilted_2v2_teammate": (0.3, [L("calculated"), L("yes"), L("siiick")]),
        "silent_grinder": (0.05, [L("calculated"), L("yes"), L("whew")])},
    "lead_lost": {
        "wholesome_gg": (0.2, [L("close_one"), L("lets_lock_in"), L("we_got_this")]),
        "passive_aggressive": (0.25, [L("wow"), L("okay"), L("dots")]),
        "what_a_save_spammer": (0.3, [L("no_way"), L("what_a_save"), L("noooo")]),
        "full_toxic_text": (0.3, [T("lucky"), T("lag"), T("thats not fair lol")]),
        "tilted_2v2_teammate": (0.45, [L("noooo"), F("we were up!!"), L("cursing")]),
        "silent_grinder": (0.03, [L("lets_lock_in"), L("noooo"), L("oof")])},
    "replay": {   # only over a replay of its own team's goal
        "full_toxic_text": (0.7, [T("watch the replay, take notes"), T("save this replay"), T("too easy")])},
    "match_end_win": {
        "wholesome_gg": (0.95, [L("gg"), L("gg", "well_played"), L("gg", "that_was_fun")]),
        "passive_aggressive": (0.65, [L("gg"), L("gg", "okay"), L("gg", "thanks")]),
        "what_a_save_spammer": (0.75, [L("gg"), L("gg", "what_a_save"), L("what_a_game")]),
        "full_toxic_text": (0.85, [T("ggez"), T("gg go next"), T("ez")]),
        "tilted_2v2_teammate": (0.5, [L("gg"), L("gg", "calculated"), T("carried")]),
        "silent_grinder": (0.35, [L("gg"), L("well_played"), L("gg", "well_played")])},
    "match_end_loss": {
        "wholesome_gg": (0.95, [L("gg", "well_played"), L("gg", "nice_moves"), L("gg", "rematch")]),
        "passive_aggressive": (0.55, [L("gg"), L("gg", "okay"), L("well_played", "dots")]),
        "what_a_save_spammer": (0.65, [L("gg"), L("what_a_save"), L("gg", "what_a_game")]),
        "full_toxic_text": (0.5, [T("lag"), T("lucky"), T("whatever, gg")]),
        "tilted_2v2_teammate": (0.45, [T("my teammate is a bot"), L("gg"), T("unreal")]),
        "silent_grinder": (0.25, [L("gg"), L("well_played"), L("gg", "rematch")])},
    # replies to the human's chat
    "human_compliment": {
        "wholesome_gg": (0.75, [L("thanks"), L("thanks", "nice_one"), L("no_problem")]),
        "passive_aggressive": (0.55, [L("okay"), L("thanks"), L("dots")]),
        "what_a_save_spammer": (0.45, [L("what_a_save"), L("thanks"), SAVE3]),
        "full_toxic_text": (0.5, [T("i know"), T("ik"), T("obviously")]),
        "tilted_2v2_teammate": (0.3, [L("thanks"), L("okay"), T("finally someone noticed")]),
        "silent_grinder": (0.1, [L("thanks"), L("no_problem"), L("okay")])},
    "human_gg": {
        "wholesome_gg": (0.9, [L("gg"), L("gg", "well_played"), L("that_was_fun")]),
        "passive_aggressive": (0.6, [L("gg"), L("okay"), L("gg", "dots")]),
        "what_a_save_spammer": (0.7, [L("gg"), L("what_a_save"), L("gg", "what_a_game")]),
        "full_toxic_text": (0.6, [T("ez"), T("gg ez"), T("go next")]),
        "tilted_2v2_teammate": (0.5, [L("gg"), T("whatever"), L("okay")]),
        "silent_grinder": (0.3, [L("gg"), L("well_played"), L("gg", "well_played")])},
    "human_toxic": {
        "wholesome_gg": (0.45, [L("no_problem"), L("all_good"), L("have_fun")]),
        "passive_aggressive": (0.55, [L("okay"), L("thanks"), L("dots")]),
        "what_a_save_spammer": (0.4, [L("what_a_save"), SAVE3, L("okay")]),
        "full_toxic_text": (0.75, [T("cry about it"), T("scoreboard"), T("mad?")]),
        "tilted_2v2_teammate": (0.5, [L("cursing"), T("whatever"), T("talk after you score")]),
        "silent_grinder": (0.05, [L("okay"), L("dots"), L("gg")])},
    "human_sorry": {
        "wholesome_gg": (0.75, [L("all_good"), L("no_problem"), L("we_got_this")]),
        "passive_aggressive": (0.5, [L("okay"), L("dots"), L("thanks")]),
        "what_a_save_spammer": (0.4, [L("what_a_save"), L("all_good"), L("no_problem")]),
        "full_toxic_text": (0.5, [T("you should be"), T("lol"), T("its ok, bad players happen")]),
        "tilted_2v2_teammate": (0.55, [F("yeah you should be"), F("just play better"), L("okay")]),
        "silent_grinder": (0.1, [L("all_good"), L("no_problem"), L("okay")])},
    "human_other": {
        "wholesome_gg": (0.2, [L("okay"), L("have_fun"), L("we_got_this")]),
        "passive_aggressive": (0.15, [L("dots"), L("okay"), L("wow")]),
        "what_a_save_spammer": (0.2, [L("what_a_save"), L("okay"), L("siiick")]),
        "full_toxic_text": (0.3, [T("?"), T("ok"), T("didnt ask")]),
        "tilted_2v2_teammate": (0.15, [L("okay"), T("focus"), L("dots")]),
        "silent_grinder": (0.02, [L("okay"), L("dots"), L("gg")])},
}

HUMAN_PRESET_CLASS = {   # human quick chat ID -> reply category
    "Group2Message1": "human_compliment", "Group2Message2": "human_compliment", "Group2Message4": "human_compliment",
    "Group2Message5": "human_compliment", "Group2Message6": "human_compliment", "Group2Message9": "human_compliment",
    "Group2Message10": "human_compliment", "Group5Message1": "human_gg", "Group5Message2": "human_gg", "Group5Message6": "human_gg",
    "Group4Message1": "human_toxic", "Group3Message3": "human_toxic", "Group3Message11": "human_toxic", "Group3Message16": "human_toxic",
    "Group4Message4": "human_sorry", "Group4Message5": "human_sorry", "Group4Message7": "human_sorry", "Group4Message3": "human_sorry",
}


def roll_personality(rng: random.Random) -> str:
    """Weighted roll over PERSONALITIES (user spec weights)."""
    x = rng.random(); acc = 0.0
    for name, w in PERSONALITIES.items():
        acc += w
        if x < acc:
            return name
    return "silent_grinder"


def classify_human_text(msg: str) -> str:
    m = msg.strip().lower()
    if not m:
        return "human_other"
    if m in ("gg", "ggs", "gg wp", "ggwp", "good game", "wp", "well played"):
        return "human_gg"
    if any(w in m for w in ("nice", "good shot", "great", "wow nice", "what a save", "ns", "nt")):
        return "human_compliment"
    if any(w in m for w in ("sorry", "my bad", "mb", "oops")):
        return "human_sorry"
    if any(w in m for w in ("ez", "trash", "bad", "noob", "bot", "lol", "?", "uninstall", "cry", "l ")) or m in ("l", "?"):
        return "human_toxic"
    return "human_other"


def parse_human_chat_line(line: str):
    """runtime/human_chat.jsonl line (written by the plugin's Say_TA hook) -> (category, channel) or None."""
    try:
        d = json.loads(line)
    except ValueError:
        return None
    if not isinstance(d, dict) or "msg" in d and not isinstance(d["msg"], str):
        return None
    if d.get("event") == "ff_vote":
        return ("human_ff_vote", int(d.get("channel", 1)))
    msg = d.get("msg", "")
    cat = HUMAN_PRESET_CLASS.get(msg, "human_other") if d.get("preset") else classify_human_text(msg)
    return (cat, int(d.get("channel", 0)))


@dataclass(order=True)
class _Out:
    at: float
    seq: int
    line: dict = field(compare=False)


class ChatBrain:
    """One per MetaBot (one car). Call tick(packet, now) every packet; it never blocks."""

    def __init__(self, name: str, index: int, team: int, personality: str, mode: str = "1v1",
                 out_path: Path | None = None, human_chat_path: Path | None = None, rng: random.Random | None = None,
                 qc_table: dict | None = None, cfg: dict | None = None, settings: dict | None = None):
        self.name, self.index, self.team, self.personality, self.mode = name, index, team, personality, mode
        self.out_path = Path(out_path or RUNTIME / "bot_chat.jsonl")
        self.human_path = Path(human_chat_path or RUNTIME / "human_chat.jsonl")
        self.rng = rng or random.Random()
        self.qc = qc_table if qc_table is not None else _load_json(QC_TABLE, {})
        self.cfg = cfg if cfg is not None else _load_json(CHAT_CFG, {})
        st = settings if settings is not None else (_load_json(SETTINGS, {}) or {})
        self.chat_on = bool(st.get("bot_chat", True))      # off: no bot chat lines at all (commands like ff_vote still go)
        self.auto_ff_on = bool(st.get("auto_ff", True))    # off: no mercy / comeback auto-forfeit
        self._heap: list[_Out] = []; self._seq = 0
        self._sent_times: list[float] = []; self._cooldown_until = 0.0
        self._prev = None; self._ticks = 0; self._human_off = None
        self._kickoff_t = None; self._ff_sent = False; self._ended = False; self._replay_seen = False; self.mercy_armed = False
        self._lead_sign = 0; self._pending_open_net = None; self._last_goal_mine = False; self._last_opt: dict[str, int] = {}
        self.tier2 = Tier2Adapter(self.cfg.get("tier2", {}))
        self.sent: list[dict] = []   # for tests / stats

    # ---------- output
    def say(self, kind: str, value: str, channel: int, now: float, delay: float | None = None) -> bool:
        if not self.chat_on:
            return False
        if kind == "qc" and value not in self.qc and value not in QC.values():
            return False
        d = self.rng.uniform(REACT_MIN, REACT_MAX) if delay is None else delay
        self._seq += 1
        heapq.heappush(self._heap, _Out(now + d, self._seq, {"bot": self.name, "channel": channel, "preset": kind == "qc", "msg": value}))
        return True

    def _emit_lines(self, lines, now: float, channel: int):
        base = self.rng.uniform(REACT_MIN, REACT_MAX)
        for i, (kind, val) in enumerate(lines):
            if kind == "qc":
                val = QC.get(val)
                if val is None:
                    continue
            self.say(kind, val, channel, now, delay=base + i * SPAM_SPACING)

    def flush(self, now: float):
        while self._heap and self._heap[0].at <= now:
            o = heapq.heappop(self._heap)
            if now < self._cooldown_until:
                continue                                  # RL would block it ("chat disabled"): drop, like a human hitting the cooldown
            self._sent_times = [t for t in self._sent_times if now - t < BURST_WINDOW] + [now]
            if len(self._sent_times) >= BURST_MAX:
                self._cooldown_until = now + COOLDOWN; self._sent_times = []
            line = dict(o.line, ts=round(time.time(), 3))
            self.sent.append(line)
            try:
                with open(self.out_path, "a", encoding="utf-8") as f:
                    f.write(json.dumps(line, ensure_ascii=True) + "\n")
            except OSError:
                pass

    # ---------- reactions
    def react(self, event: str, now: float, channel: int = 0) -> bool:
        entry = RESPONSES.get(event, {}).get(self.personality)
        if not entry:
            return False
        prob, options = entry
        if self.rng.random() >= prob:
            return False
        last = self._last_opt.get(event)
        idx = self.rng.choice([i for i in range(len(options)) if i != last] or [0])   # never the same reaction twice in a row
        self._last_opt[event] = idx
        flame_ch = 1 if self.mode == "2v2" else 0
        lines = [("text", v) if k == "flame" else (k, v) for k, v in options[idx]]
        ch = flame_ch if any(k == "flame" for k, _ in options[idx]) else channel
        self._emit_lines(lines, now, ch)
        if event in ("replay", "demoed_human", "human_toxic", "human_other", "human_compliment") and self.tier2.enabled:
            self.tier2.request(self, event, now)
        return True

    # ---------- per tick (Tier 1)
    def tick(self, packet, now: float | None = None):
        now = time.monotonic() if now is None else now
        self._ticks += 1
        try:
            self._detect(packet, now)
        except (AttributeError, IndexError, TypeError):
            pass
        if self._ticks % 30 == 0:
            self._poll_human(now)
            if self._prev is not None:
                self._maybe_mercy_ff(self._prev, now)
        for line in self.tier2.poll():
            self.say("text", line, 0, now, delay=0.0)
        if self._heap and self._heap[0].at <= now:
            self.flush(now)

    def _snapshot(self, packet):
        mi = packet.match_info
        return {
            "phase": int(mi.match_phase), "elapsed": float(mi.seconds_elapsed),
            # game-clock time played (5:00 match): seconds_elapsed also counts replays/countdowns (live 19:41: 'ff' at 4:11 left)
            "played": 1e9 if mi.is_overtime else MATCH_SECONDS - float(mi.game_time_remaining),
            "score": tuple(t.score for t in packet.teams),
            "players": [(p.team, p.is_bot, p.score_info.goals, p.score_info.own_goals, p.score_info.saves,
                         p.score_info.demolitions, p.demolished_timeout) for p in packet.players],
        }

    def _detect(self, packet, now):
        s = self._snapshot(packet); p0 = self._prev; self._prev = s
        if p0 is None:
            return
        from rlbot import flat  # local import keeps tests free of rlbot when using fake packets
        MP = flat.MatchPhase
        ph, ph0 = s["phase"], p0["phase"]
        me = self.index
        humans = [i for i, pl in enumerate(s["players"]) if not pl[1]]
        if ph != ph0:
            if ph == int(MP.Kickoff):
                self._kickoff_t = s["elapsed"]
                if p0["phase"] in (int(MP.Inactive), int(MP.Countdown)) and sum(s["score"]) == 0 and s["elapsed"] < 5:
                    self.react("kickoff_start", now)
            if ph == int(MP.Replay) and not self._replay_seen:
                self._replay_seen = True
                if self._last_goal_mine:          # trash talk only over a replay of its own team's goal (live 19:18: "ggez" while 0-1 down)
                    self.react("replay", now)
            if ph != int(MP.Replay):
                self._replay_seen = False
            if ph == int(MP.Ended) and not self._ended:
                self._ended = True
                my_team = s["players"][me][0]; won = s["score"][my_team] > s["score"][1 - my_team]
                self.react("match_end_win" if won else "match_end_loss", now)
        # goals
        if s["score"] != p0["score"]:
            my_team = s["players"][me][0]
            scorer = next((i for i, (a, b) in enumerate(zip(s["players"], p0["players"])) if a[2] > b[2]), None)
            own = next((i for i, (a, b) in enumerate(zip(s["players"], p0["players"])) if a[3] > b[3]), None)
            team_scored = 0 if s["score"][0] > p0["score"][0] else 1
            self._last_goal_mine = team_scored == my_team and own is None
            kickoff_goal = self._kickoff_t is not None and s["elapsed"] - self._kickoff_t < 6.0
            if own is not None:
                self.react("self_own_goal" if own == me else ("human_own_goal" if own in humans else "conceded"), now)
            elif scorer == me:
                self.react("kickoff_goal_self" if kickoff_goal else "self_goal", now)
            elif team_scored == my_team:
                self.react("mate_goal", now, channel=0)
            else:
                self.react("human_goal_vs" if scorer in humans else "conceded", now)
            lead = (s["score"][my_team] > s["score"][1 - my_team]) - (s["score"][my_team] < s["score"][1 - my_team])
            if self._lead_sign > 0 and lead <= 0:
                self.react("lead_lost", now)
            self._lead_sign = lead
            self._pending_open_net = None
            self._maybe_ff(s, now)
            self._mercy_on_goal(s, team_scored, now)
        # saves
        for i, (a, b) in enumerate(zip(s["players"], p0["players"])):
            if a[4] > b[4]:
                if i == me:
                    self.react("self_save", now)
                elif i in humans and a[0] != s["players"][me][0]:
                    self.react("human_save_vs", now)
        # demos (attacker counter) + victim flag
        mine = s["players"][me]
        if mine[5] > p0["players"][me][5]:
            victim = next((i for i, (a, b) in enumerate(zip(s["players"], p0["players"])) if a[6] > 0 >= b[6]), None)
            if victim in humans:
                self.react("demoed_human", now)
        if mine[6] > 0 and p0["players"][me][6] <= 0:
            attacker = next((i for i, (a, b) in enumerate(zip(s["players"], p0["players"])) if a[5] > b[5]), None)
            if attacker in humans:
                self.react("demoed_by_human", now)
        self._open_net(packet, s, humans, now)

    def _open_net(self, packet, s, humans, now):
        """Heuristic: a human touches the ball within 1500 uu of the goal it attacks, no defender within 1800 uu of that goal,
        and no goal follows within 2.5 s -> open_net_miss_human. Approximation from packet data (UNVERIFIED vs the game's own stats)."""
        if not humans or not packet.balls:
            return
        if self._pending_open_net and now >= self._pending_open_net[0]:
            self._pending_open_net = None
            self.react("open_net_miss_human", now)
        h = humans[0]; hp = packet.players[h]; t = getattr(hp, "latest_touch", None)
        if t is None or self._pending_open_net:
            return
        stamp = round(float(getattr(t, "game_seconds", 0.0)), 3)
        if stamp == getattr(self, "_last_touch_stamp", None):
            return
        self._last_touch_stamp = stamp
        bl = packet.balls[0].physics.location
        goal_y = 5120.0 if hp.team == 0 else -5120.0
        if abs(bl.y - goal_y) > 1500 or abs(bl.x) > 1500:
            return
        for p in packet.players:
            if p.team != hp.team:
                loc = p.physics.location
                if (loc.x ** 2 + (loc.y - goal_y) ** 2) ** 0.5 < 1800:
                    return
        self._pending_open_net = (now + 2.5,)

    def _maybe_ff(self, s, now):
        """tilted_2v2_teammate: when its team is down by 2+ after 90 s elapsed, start/accept a forfeit vote (once)."""
        if self.personality != "tilted_2v2_teammate" or self.mode != "2v2" or self._ff_sent:
            return
        my_team = s["players"][self.index][0]
        if s["played"] >= FF_AFTER_ELAPSED and s["score"][1 - my_team] - s["score"][my_team] >= 2:
            self._ff_sent = True
            self._emit_lines([("text", "ff")], now, 1)
            self._cmd("ff_vote", now + self.rng.uniform(REACT_MIN, REACT_MAX))

    def _mercy_state(self, s):
        """(deficit, seconds left, goals/min, expected goals, no comeback possible) for this bot's team."""
        my_team = s["players"][self.index][0]
        deficit = s["score"][1 - my_team] - s["score"][my_team]
        left = max(0.0, MATCH_SECONDS - s["played"])
        # own scoring rate in this match, goals per minute, with a head start so a short sample is not over-trusted
        gpm = min(MERCY_MAX_GOALS_PER_MINUTE, (s["score"][my_team] + MERCY_PRIOR_GOALS) / (s["played"] / 60.0 + MERCY_PRIOR_MINUTES))
        expected = gpm * left / 60.0
        return deficit, left, gpm, expected, deficit >= MERCY_MIN_DEFICIT and expected < deficit - MERCY_MARGIN

    def _mercy_live(self, s):
        return self.auto_ff_on and not self._ff_sent and s["played"] < 1e9 and s["phase"] != mercy_ended_phase()

    def _mercy_fire(self, s, now, reason):
        deficit, left, gpm, expected, _ = self._mercy_state(s)
        self._ff_sent = True
        self.mercy_ff = {"reason": reason, "deficit": deficit, "left": round(left, 1), "goals_per_min": round(gpm, 2),
                         "expected": round(expected, 2)}
        self._cmd("ff_vote", now + self.rng.uniform(REACT_MIN, REACT_MAX))

    def _maybe_mercy_ff(self, s, now):
        """Mercy rule (user 2026-12-08): from 3:30 left (FF_AFTER_ELAPSED played), a MERCY_LEAD-goal deficit forfeits at once.
        From 2:00 left (COMEBACK_CHECK_PLAYED) the comeback check arms ('hopeless') when no comeback is possible."""
        if not self._mercy_live(s) or s["played"] < FF_AFTER_ELAPSED:
            return
        deficit, left, _, _, hopeless = self._mercy_state(s)
        if deficit >= mercy_lead(left):
            self._mercy_fire(s, now, "lead")
        elif s["played"] >= COMEBACK_CHECK_PLAYED and hopeless and not self.mercy_armed:
            self.mercy_armed = True

    def _mercy_on_goal(self, s, team_scored, now):
        """Comeback rule (user 2026-12-08): armed + the opponent scores -> forfeit (if still no comeback possible).
        The bot's team scores -> the pending forfeit is discarded (the bot stays hopeful); a later check re-arms it."""
        if not self._mercy_live(s) or s["played"] < COMEBACK_CHECK_PLAYED:
            return
        if team_scored == s["players"][self.index][0]:
            self.mercy_armed = False              # bot scored: discard, keep playing
            return
        if self._mercy_state(s)[4]:               # opponent scored and (still / now) no comeback possible -> forfeit
            self._mercy_fire(s, now, "comeback")

    def _cmd(self, cmd: str, at: float):
        self._seq += 1
        heapq.heappush(self._heap, _Out(at, self._seq, {"bot": self.name, "cmd": cmd, "channel": 1, "preset": False, "msg": ""}))

    # ---------- human chat (runtime/human_chat.jsonl, written by the plugin's Say_TA hook)
    def _poll_human(self, now):
        try:
            size = self.human_path.stat().st_size
        except OSError:
            return
        if self._human_off is None or size < self._human_off:
            self._human_off = size; return       # start at the end: never answer chat from before this match
        if size == self._human_off:
            return
        with open(self.human_path, "rb") as f:
            f.seek(self._human_off); chunk = f.read(size - self._human_off)
        cut = chunk.rfind(b"\n")
        if cut < 0:
            return
        self._human_off += cut + 1
        for raw in chunk[:cut].decode("utf-8", "replace").splitlines():
            r = parse_human_chat_line(raw)
            if not r:
                continue
            cat, ch = r
            if cat == "human_ff_vote":
                if self.personality == "tilted_2v2_teammate" and self.mode == "2v2" and not self._ff_sent:
                    self._ff_sent = True; self._cmd("ff_vote", now + self.rng.uniform(REACT_MIN, REACT_MAX))
                continue
            self.react(cat, now, channel=0)


class Tier2Adapter:
    """Optional async local-LLM replies (config/chat.json "tier2": {"enabled": false, ...}). Default OFF.
    Runs one low-priority daemon thread; requests only for replays, demos and human-chat replies; never blocks the bot loop.
    Backend: an HTTP llama.cpp server (`/completion`) on 127.0.0.1 â€” NOT installed/downloaded (needs the user's approval)."""

    def __init__(self, cfg: dict):
        self.enabled = bool(cfg.get("enabled", False))
        self.url = cfg.get("url", "http://127.0.0.1:8080/completion")
        self.timeout = float(cfg.get("timeout_s", 2.0))
        self.max_chars = int(cfg.get("max_chars", 60))
        self._req: queue.Queue = queue.Queue(maxsize=2); self._out: queue.Queue = queue.Queue()
        self._th = None
        if self.enabled:
            self._th = threading.Thread(target=self._run, daemon=True, name="chat_tier2"); self._th.start()

    def request(self, brain: ChatBrain, event: str, now: float):
        try:
            self._req.put_nowait({"personality": brain.personality, "event": event, "mode": brain.mode})
        except queue.Full:
            pass

    def poll(self):
        out = []
        while not self._out.empty():
            out.append(self._out.get_nowait())
        return out

    def _run(self):
        import urllib.request
        try:
            if hasattr(os, "nice"):
                os.nice(10)
        except OSError:
            pass
        while True:
            r = self._req.get()
            prompt = (f"You are a Rocket League player with a '{r['personality']}' chat style in a {r['mode']} ranked match. "
                      f"Event: {r['event']}. Reply with one short in-game chat line (max {self.max_chars} chars), no slurs.\nLine:")
            try:
                body = json.dumps({"prompt": prompt, "n_predict": 24, "temperature": 0.9, "stop": ["\n"]}).encode()
                with urllib.request.urlopen(urllib.request.Request(self.url, body, {"Content-Type": "application/json"}), timeout=self.timeout) as resp:
                    txt = json.loads(resp.read()).get("content", "").strip().strip('"')[: self.max_chars]
                if txt:
                    self._out.put(txt)
            except (OSError, ValueError):
                pass


def _load_json(p: Path, default):
    try:
        return json.loads(Path(p).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default
