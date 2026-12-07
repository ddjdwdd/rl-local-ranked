"""Rank every bot against the Kilobyte ruler (user method, 2026-12-07): each bot plays Kilobyte --skill 1, 2, 3 ... 22
(Bronze I ... SSL, GGLBot's own labels) one match each, lowest first, until it LOSES. The level it loses to is its rank.
Beats all 22 -> "SSL+".

Ladder rules (user, 2026-12-07, final):
  - win by 1-2 -> +1 level, by 3-4 -> +2, by 5-6 -> +3, by 7 (mercy: the match stops as soon as the lead is 7) -> +4
  - backtrack: a loss right after a jump does not end the ladder: the skipped levels are played one by one, lowest
    first (no jumps any more), until the bot loses or has beaten them all
  - the LOWEST lost level is the deciding one and is played best of 3; the middle margin counts. Winning 2 of 3
    means the level is beaten and the climb goes on. Otherwise the ladder ends; rank from that middle margin:
      lose by 1    -> tier of the level it lost to, Div II     (1 vs 2 goals split is Claude's choice, user said "lower division")
      lose by 2    -> tier of the level it lost to, Div I
      lose by 3-4  -> Div IV of the tier it last beat
      lose by 5    -> Div II of the tier it last beat
      lose by 6+   -> Div I of the tier it last beat
      (no win at all and lost by 3+ -> B1 Div I)
Match: 1v1, 5:00, no score limit, unlimited overtime, replays skipped, kickoff countdown kept, game speed 2x (state setting; real rate and ticks/packet are recorded).
A bot that never touches the ball is recorded as an error (broken bot), not ranked. Bot sides alternate per level. Raw scores are stored, so
ranks can be recomputed if the mapping changes. Runs in the already-running Rocket League (launcher NoLaunch).
These matches are NOT local ranked matches: the plugin only counts matches it launched itself, so the profile is untouched.

Usage: python scripts/bench_ladder.py [bot_id ...]          (no ids = every bot in config/bench_bots.json)
       python scripts/bench_ladder.py --start <bot_id> <level>  (that bot first, next match at that level, then everyone)
Create data/bench_stop.flag to stop after the current match. Resumable: results append to logs/bench/ladder.jsonl; a bot with a recorded loss (or 22 wins) is skipped.
"""
import json
import re
import statistics
import sys
import threading
import time
from pathlib import Path

import psutil
from rlbot import flat
from rlbot.managers import MatchManager

ROOT = Path(__file__).resolve().parent.parent
KB = Path("D:/ranked mode/botpack/KilobyteReduced")
TIERS = ["B1", "B2", "B3", "S1", "S2", "S3", "G1", "G2", "G3", "P1", "P2", "P3", "D1", "D2", "D3",
         "C1", "C2", "C3", "GC1", "GC2", "GC3", "SSL"]
OUT = ROOT / "logs" / "bench"
RESULTS = OUT / "ladder.jsonl"
SLOW = OUT / "slow_bots.json"          # v4 bots that could not keep up at GAME_SPEED -> played at 1x
SERVER_LOG = ROOT / "logs" / "rlbotserver.log"     # bot stdout lands here (v4 bridge timing lines)
SLOW_FRACTION = 0.85                   # median response time above this share of the tick time = too slow
MAX_TICKS_PER_PACKET = 1.2             # above this the bots miss game ticks (seen 2026-12-07 ~20:41: 120 packets/s at 2x)
RATE_CHECK_PACKETS = 240               # active-play packets to look at before deciding to fall back to 1x
MATCH_DIR = OUT / "matches"
STOP = ROOT / "data" / "bench_stop.flag"      # create to stop after the current match
GAME_SPEED = 2.0                   # user: 2x (4x made Noob Black struggle: bots got only every 2nd game tick)
MERCY_LEAD = 7                     # "wins by more than 6 goals"
MATCH_TIMEOUT_S = 20 * 60          # safety (real seconds): a stuck match is recorded as "error" and retried once
ARENAS = ["Stadium_P", "EuroStadium_P", "cs_p", "TrainStation_P", "Park_P", "UtopiaStadium_P", "wasteland_s_p",
          "NeoTokyo_Standard_P", "Underwater_P", "arc_standard_p", "farm_p", "beach_P", "Outlaw_P", "CHN_Stadium_P",
          "cs_hw_p", "music_p"]   # config/arenas.json pool: the ladder also load-tests every arena


def kb_toml(level: int) -> Path:
    p = KB / f"skill_{level}.toml"
    if not p.exists():   # same recipe as scripts/ladder.py
        p.write_text((KB / "bot.toml").read_text(encoding="utf-8")
                     .replace('name = "Kilobyte[Champ I]"', f'name = "Kilobyte {TIERS[level - 1]}"')
                     .replace("GGLBot.exe'", f"GGLBot.exe --skill {level} --no-ui'")
                     .replace('agent_id = "SubparNova/KilobyteReduced"', f'agent_id = "SubparNova/KilobyteReduced/{level}"'),
                     encoding="utf-8", newline="\n")
    return p


def match_toml(bot_toml: str, level: int, n: int) -> Path:
    bot_blue = level % 2 == 1
    kb = kb_toml(level).as_posix()   # backslashes in a TOML basic string are escapes (RLBotServer rejected the match, 20:02)
    cars = [("0", bot_toml), ("1", kb)] if bot_blue else [("0", kb), ("1", bot_toml)]
    L = ['[rlbot]', 'launcher = "NoLaunch"', 'auto_start_agents = true', 'wait_for_agents = true', '',
         '[match]', 'game_mode = "Soccar"', f'game_map_upk = "{ARENAS[n % len(ARENAS)]}"', 'skip_replays = true',
         'start_without_countdown = false', 'existing_match_behavior = "Restart"', 'enable_rendering = false',
         'enable_state_setting = true', '',
         '[mutators]', 'match_length = "FiveMinutes"', 'max_score = "Unlimited"', 'overtime = "Unlimited"', '']
    for team, cfg in cars:
        L += ['[[cars]]', f'team = {team}', f'config_file = "{cfg}"', '']
    MATCH_DIR.mkdir(parents=True, exist_ok=True)
    p = MATCH_DIR / f"current_{level}.toml"
    p.write_text("\n".join(L), encoding="utf-8", newline="\n")
    return p, (0 if bot_blue else 1)


def kill_bots():
    """Stop the bot processes of the finished match; never touches RL, RLBotServer or shells.
    Only: descendants of RLBotServer, executables inside the botpack, and python running the v4 bridge/worker."""
    doomed = {}
    for p in psutil.process_iter(["pid", "name", "exe", "cmdline"]):
        try:
            name = (p.info["name"] or "").lower(); exe = (p.info["exe"] or "").lower().replace("/", "\\")
            args = " ".join(p.info["cmdline"] or []).lower().replace("/", "\\")
            if name == "rlbotserver.exe":
                # never conhost.exe: it is the server's own console; killing it made every later bot die with
                # 0xC0000142 (STATUS_DLL_INIT_FAILED) at launch (live 2026-12-07 20:20)
                doomed.update({c.pid: c for c in p.children(recursive=True)
                               if c.name().lower() not in ("rocketleague.exe", "conhost.exe")})
            elif r"ranked mode\botpack" in exe:
                doomed[p.pid] = p
            elif name == "python.exe" and (r"scripts\v4bridge.py" in args or r"v4_runtime\worker.py" in args):
                doomed[p.pid] = p
        except (psutil.Error, OSError):
            pass
    for p in doomed.values():
        try:
            p.kill()
        except (psutil.Error, OSError):
            pass


def bridge_p50(text: str):
    """median of the v4 bridge's per-2s 'p50=..ms' timing lines of one match (first two skipped: warm-up)."""
    vals = [float(m) for m in re.findall(r"V4 bridge metrics n=\d+ p50=([\d.]+)ms", text)]
    vals = vals[2:] if len(vals) > 4 else vals
    return round(statistics.median(vals), 2) if vals else None


def misses_ticks(ticks_per_packet) -> bool:
    return ticks_per_packet is not None and ticks_per_packet > MAX_TICKS_PER_PACKET


def too_slow(p50, speed) -> bool:
    return p50 is not None and p50 > SLOW_FRACTION * 1000 / 120 / speed


def slow_bots() -> set:
    return set(json.loads(SLOW.read_text(encoding="utf-8"))) if SLOW.exists() else set()


def play(bot: dict, level: int, n: int) -> dict:
    speed = 1.0 if bot["id"] in slow_bots() else GAME_SPEED
    log_from = SERVER_LOG.stat().st_size if SERVER_LOG.exists() else 0
    toml, bot_team = match_toml(bot["toml"], level, n)
    mm = MatchManager()
    last = {}
    frames = [0, None, None]   # packets, first frame_num, last frame_num -> game ticks per bot packet

    def on_packet(p):
        last["p"] = p
        if p.match_info.match_phase == flat.MatchPhase.Active:
            if frames[2] is not None and 0 < p.match_info.frame_num - frames[2] < 30:
                frames[0] += 1; frames[1] = (frames[1] or 0) + p.match_info.frame_num - frames[2]
            frames[2] = p.match_info.frame_num
    mm.rlbot_interface.packet_handlers.append(on_packet)
    t0 = time.time(); err = None
    th = threading.Thread(target=lambda: mm.start_match(toml, wait_for_start=True), daemon=True); th.start()
    th.join(300)
    if th.is_alive():
        err = "start timeout"
    touches = set()
    ended = mercy = False; prev_phase = None; rate = [0.0, 0.0]; mark = None   # rate = [game s, real s] while Active
    while err is None and time.time() - t0 < MATCH_TIMEOUT_S:
        time.sleep(0.25)
        p = last.get("p")
        if not p:
            continue
        mi = p.match_info
        if mi.match_phase == flat.MatchPhase.Ended:
            ended = True; break
        if len(p.teams) == 2 and abs(p.teams[0].score - p.teams[1].score) >= MERCY_LEAD:
            ended = mercy = True; break
        if speed > 1.0 and frames[0] >= RATE_CHECK_PACKETS and misses_ticks(frames[1] / frames[0]):
            # the game is not sending enough packets for 2x: finish this match at normal speed
            speed = 1.0
            mm.set_game_state_parts(match_info=flat.DesiredMatchInfo(game_speed=1.0))
            frames[0], frames[1] = 0, None; rate = [0.0, 0.0]; mark = None
            print(f"{bot['id']}: bots were missing ticks at {GAME_SPEED}x -> this match continues at 1x", flush=True)
        # packet.game_speed keeps reading 1.0 at 4x (measured 2026-12-07), so (re)apply on every phase change and measure the real rate
        phase = mi.match_phase; now = time.perf_counter()
        if speed != 1.0 and phase != prev_phase and phase in (flat.MatchPhase.Countdown, flat.MatchPhase.Kickoff, flat.MatchPhase.Active):
            mm.set_game_state_parts(match_info=flat.DesiredMatchInfo(game_speed=speed))
        if phase == flat.MatchPhase.Active and prev_phase == flat.MatchPhase.Active and mark:
            rate[0] += mi.seconds_elapsed - mark[0]; rate[1] += now - mark[1]
        mark = (mi.seconds_elapsed, now); prev_phase = phase
        for pl in p.players:
            if pl.team == bot_team and pl.latest_touch:
                touches.add(round(pl.latest_touch.game_seconds, 3))
    p = last.get("p")
    score = [t.score for t in p.teams] if p and len(p.teams) == 2 else None
    if err is None and not ended:
        err = "match timeout"
    try:
        mm.stop_match()
    except Exception:
        pass
    time.sleep(3); kill_bots(); time.sleep(2)
    if err is None and not touches:
        err = "bot never touched the ball (broken?)"
    res = {"ticks_per_packet": round(frames[1] / frames[0], 2) if frames[0] else None, "touches": len(touches), "bot": bot["id"], "level": level, "tier": TIERS[level - 1], "bot_team": bot_team, "score": score, "mercy": mercy,
           "speed_measured": round(rate[0] / rate[1], 2) if rate[1] > 1 else None,
           "secs": round(time.time() - t0), "map": ARENAS[n % len(ARENAS)], "ts": int(time.time())}
    res["speed_set"] = speed
    p50 = None
    if SERVER_LOG.exists():
        with open(SERVER_LOG, "rb") as f:
            f.seek(log_from); p50 = bridge_p50(f.read().decode("utf-8", "replace"))
    res["bridge_p50_ms"] = p50                      # None for v5 bots (no bridge: their response time is not measured)
    if err or score is None:
        res["result"] = "error"; res["error"] = err or "no packet"
    else:
        res["margin"] = score[bot_team] - score[1 - bot_team]
        res["result"] = "win" if res["margin"] > 0 else "loss"
        if too_slow(p50, speed) and speed > 1.0:    # does not count; replayed at 1x
            res["result"] = "slow"
            OUT.mkdir(parents=True, exist_ok=True)
            SLOW.write_text(json.dumps(sorted(slow_bots() | {bot["id"]})), encoding="utf-8")
        elif too_slow(p50, speed):
            res["note"] = "too slow even at 1x: its rank is probably lower than the bot really is"
        if res["result"] in ("win", "loss") and misses_ticks(res["ticks_per_packet"]):
            res["result"] = "error"; res["error"] = f"bots missed ticks ({res['ticks_per_packet']} per packet): not counted"
    return res


def load_results():
    out = {}
    if RESULTS.exists():
        for line in RESULTS.read_text(encoding="utf-8").splitlines():
            r = json.loads(line); out.setdefault(r["bot"], []).append(r)
    return out


DIVS = ["Div I", "Div II", "Div III", "Div IV"]


SERIES = 3      # best of 3 for the deciding level (user, 2026-12-07: single matches are noisy)


def by_level(rs):
    """level -> effective record. A level with a loss is only decided after SERIES matches: the middle margin counts
    (so 2 of 3 wins = beaten). Errors and slow matches are ignored."""
    games = {}
    for r in rs:
        if r["result"] in ("win", "loss"):
            games.setdefault(r["level"], []).append(r["margin"])
    out = {}
    for level, ms in games.items():
        if len(ms) >= SERIES:
            m = sorted(ms[:SERIES])[SERIES // 2]
        else:
            m = min(ms) if min(ms) < 0 else ms[0]            # a pending series counts as lost until it is complete
        out[level] = {"level": level, "margin": m, "result": "win" if m > 0 else "loss", "games": len(ms)}
    return out


def split(rs):
    """(lowest lost level's record or None, highest level beaten below it or None)."""
    lv = by_level(rs)
    losses = [r for r in lv.values() if r["result"] == "loss"]
    L = min(losses, key=lambda r: r["level"]) if losses else None
    wins = [k for k, r in lv.items() if r["result"] == "win" and (L is None or k < L["level"])]
    return L, (max(wins) if wins else None)


def plan_level(rs):
    """the next Kilobyte level this bot has to play, or None when its ladder is finished."""
    L, beat = split(rs)
    if L:
        low = (beat or 0) + 1
        if low < L["level"]:                                 # backtrack over the levels a jump skipped
            return low
        return L["level"] if L["games"] < SERIES else None   # the deciding level: best of 3
    if beat is None:
        return 1
    if beat >= 22:
        return None
    return min(22, next_level(by_level(rs)[beat]))


def rank_of(rs):
    """rank from the ladder results (user rules); None while the ladder is not finished."""
    if plan_level(rs) is not None:
        return None
    L, beat = split(rs)
    if L:
        m = -L["margin"]
        if m <= 2:
            tier, div = TIERS[L["level"] - 1], DIVS[2 - m]                       # 1 -> Div II, 2 -> Div I
        elif m <= 4:
            tier, div = (TIERS[beat - 1], "Div IV") if beat else ("B1", "Div I")    # Div IV of the tier it last beat
        else:
            tier, div = (TIERS[beat - 1], "Div II" if m == 5 else "Div I") if beat else ("B1", "Div I")
        if tier == "SSL":
            div = None                                       # SSL has no divisions in the game
        return {"rank": tier, "division": div, "lost_to": TIERS[L["level"] - 1], "lost_by": m,
                "beat_up_to": TIERS[beat - 1] if beat else None}
    return {"rank": "SSL+", "division": None, "lost_to": None, "lost_by": None, "beat_up_to": "SSL"}


def next_level(r):
    m = r["margin"]
    return r["level"] + (4 if m >= MERCY_LEAD else 3 if m >= 5 else 2 if m >= 3 else 1)


def main(ids):
    start = None
    if ids[:1] == ["--start"]:
        start, ids = (ids[1], int(ids[2])), ids[3:]
    bots = json.loads((ROOT / "config" / "bench_bots.json").read_text(encoding="utf-8"))["bots"]
    have = load_results()
    bots.sort(key=lambda b: not (have.get(b["id"]) and not rank_of(have[b["id"]])))   # unfinished ladders first
    if start:
        bots.sort(key=lambda b: b["id"] != start[0])
    if ids:
        bots = [b for b in bots if b["id"] in ids]
    OUT.mkdir(parents=True, exist_ok=True)
    n = sum(len(v) for v in load_results().values())
    for bot in bots:
        rs = load_results().get(bot["id"], [])
        if rank_of(rs):
            continue
        level = start[1] if start and bot["id"] == start[0] else plan_level(rs)
        errors = 0
        while level is not None:
            if STOP.exists():
                print("stop flag found -> stopping (rerun to resume)", flush=True); write_ranks(); return
            if not any((p.info["name"] or "").lower() == "rocketleague.exe" for p in psutil.process_iter(["name"])):
                print("Rocket League is not running -> stopping (rerun to resume)", flush=True); write_ranks(); return
            r = play(bot, level, n); n += 1
            with open(RESULTS, "a", encoding="utf-8") as f:
                f.write(json.dumps(r) + "\n")
            print(json.dumps(r), flush=True)
            if r["result"] == "error":
                errors += 1
                if errors >= 2:
                    print(f"{bot['id']}: 2 errors at level {level}, skipping bot", flush=True); break
                continue
            if r["result"] == "slow":
                print(f"{bot['id']}: {r['bridge_p50_ms']} ms per tick is too slow at 2x -> replaying at 1x", flush=True)
                continue
            errors = 0
            write_ranks()
            level = plan_level(load_results().get(bot["id"], []))
        rk = rank_of(load_results().get(bot["id"], []))
        print(f"RANK {bot['id']}: {rk}", flush=True)
    write_ranks()


def write_ranks():
    res = load_results()
    bots = json.loads((ROOT / "config" / "bench_bots.json").read_text(encoding="utf-8"))["bots"]
    (OUT / "ranks.json").write_text(json.dumps({b["id"]: rank_of(res.get(b["id"], [])) for b in bots}, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main(sys.argv[1:])
