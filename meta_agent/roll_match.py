"""Roll a local-ranked match: pick opponent archetype(s) near the player's MMR, a map and display names.
CLI (called by the BakkesMod plugin when Play is pressed): python -m meta_agent.roll_match <playlist 10|11> [local_mmr]
Writes runtime/current_match.json and runtime/current_match.toml (the match file RLBotServer is told to start)."""
import json, random, sys, time
from pathlib import Path

try:
    from meta_agent.chat_brain import roll_personality
except ImportError:   # run as a script from meta_agent/
    from chat_brain import roll_personality

ROOT = Path(__file__).resolve().parent.parent
META_BOT_TOML = "D:/ranked mode/rl-local-ranked/meta_agent/bot.toml"
SPREAD = 25          # +-MMR spread from config/mmr_thresholds.json (math.opponent_spread_mmr); wider at GC2+ in Phase 4
# 1v1 and 2v2: every bot is a MetaBot running its rolled archetype (config/archetype_bots.json). The Phase 4 global
# Party Cannon V2 override for 2v2 was removed (user decision 2026-12-06: rank-accurate 2v2).
DEFAULT_MMR = {10: 920, 11: 835}   # PLACEHOLDER local start MMR (Platinum-ish) until Phase 4 profile exists

def _avoid(cands, avoid, ident=lambda a: a["id"]):
    """Drop recently played archetypes, but only while something else is left (never an empty pool)."""
    left = [a for a in cands if ident(a) not in avoid]
    return left or cands

def _pick(arch, key, target, rng, exclude=(), avoid=()):
    pool = [a for a in arch["archetypes"] if a["id"] not in exclude]
    pool.sort(key=lambda a: abs(a[key] - target))
    near = _avoid(pool[:5], avoid)       # nearest 5 archetypes by MMR, rolled uniformly (minus last match's)
    a = rng.choice(near)
    mmr = a[key] + rng.randint(-SPREAD, SPREAD)
    return {"archetype": a["id"], "archetype_name": a["name"], "tier": a["tier"], "mmr": mmr, "tuning": a["tuning"]}

def _ladder_entries(ladder):
    return [{"id": s["id"], "name": s["name"], "tier": "SSL", "mmr_1v1": s["mmr_1v1"], "mmr_2v2": s["mmr_2v2"],
             "tuning": ladder["tuning"], "ssl_plus": s["ssl_plus"], "two_v_two": s.get("two_v_two", True)}
            for s in ladder["steps"]]

def _pick_ssl_plus(steps, key, target, exclude):
    """SSL+ zone (user 2026-12-08): the highest ladder step whose MMR <= the player's MMR; if taken, the next one down,
    then the next one up. Opponent MMR = the step's MMR."""
    free = sorted((s for s in steps if s["id"] not in exclude), key=lambda s: s[key])
    below = [s for s in free if s[key] <= target]
    s = below[-1] if below else free[0]
    return {"archetype": s["id"], "archetype_name": s["name"], "tier": s["tier"], "mmr": s[key], "tuning": s["tuning"]}

TIERS = ["B1", "B2", "B3", "S1", "S2", "S3", "G1", "G2", "G3", "P1", "P2", "P3",
         "D1", "D2", "D3", "C1", "C2", "C3", "GC1", "GC2", "GC3", "SSL"]

def player_rank(mmr, start_mmr):
    """(tier 0..21, division 1..4) from config/mmr_thresholds.json start_mmr; same rule as the plugin's lr::PlainRank:
    4 equal divisions per tier, SSL (floor only) = Div 1, below B1 = B1 Div 1."""
    s = [start_mmr[n] for n in TIERS]
    t = 0
    for i, v in enumerate(s):
        if mmr >= v: t = i
    if mmr < s[0]: return 0, 1
    if t == 21: return 21, 1
    q = (s[t + 1] - s[t]) / 4.0
    return t, min(3, max(0, int((mmr - s[t]) // q))) + 1

def bot_range_1v1(local_mmr, cfg, start_mmr):
    """Division-aware bot skill window (config/bot_range_1v1.json): (player_tier, player_division, lo, hi)."""
    t, d = player_rank(local_mmr, start_mmr)
    s0, s1 = cfg["spans"][TIERS[t]]
    lf, hf = cfg["division_windows"][str(d)]
    c0, c1 = cfg.get("clamp", [0.0, 21.99])
    lo = min(c1, max(c0, s0 + lf * (s1 - s0)))
    hi = min(c1, max(c0, s0 + hf * (s1 - s0)))
    return t, d, lo, hi

def _pick_shifted(arch, cfg, start_mmr, local_mmr, rng, avoid=()):
    """1v1 below the SSL+ ladder: the archetype comes from the sampled bot tier, the opponent MMR from the player's MMR."""
    t, d, lo, hi = bot_range_1v1(local_mmr, cfg, start_mmr)
    c0, c1 = cfg.get("clamp", [0.0, 21.99])
    skill = min(c1, max(c0, rng.uniform(lo, hi)))
    bt = int(skill)
    pool = _avoid([a for a in arch["archetypes"] if a["tier"] == TIERS[bt]], avoid)
    a = rng.choice(pool)
    mmr = local_mmr + rng.randint(-SPREAD, SPREAD)
    p = {"archetype": a["id"], "archetype_name": a["name"], "tier": a["tier"], "mmr": mmr, "tuning": a["tuning"]}
    info = {"player_tier": TIERS[t], "player_division": d, "bot_range": [round(lo, 4), round(hi, 4)],
            "sampled_bot_skill": round(skill, 4), "bot_tier": TIERS[bt]}
    return p, info

def roll_match(playlist, local_mmr, archetypes, arenas, names, rng, ladder=None, bot_range=None, start_mmr=None,
               avoid=()):
    """bot_range: config/bot_range_1v1.json, start_mmr: config/mmr_thresholds.json 1v1 start_mmr (both needed for the
    division-aware 1v1 shift; without them, or with enabled=false, 1v1 rolls the nearest archetypes by MMR as before).
    avoid: archetype ids of the previous 1v1 match, not rolled again while the pool has another one (the SSL+ ladder
    steps are MMR-exact and ignore it). 2v2 never rolls one archetype twice in a match (exclude=taken)."""
    if playlist not in (10, 11): raise ValueError("playlist must be 10 (1v1) or 11 (2v2)")
    key = "mmr_1v1" if playlist == 10 else "mmr_2v2"
    n_opp, n_mate = (1, 0) if playlist == 10 else (2, 1)
    steps = _ladder_entries(ladder) if ladder else []
    # two_v_two=false (Kira: model built for 2 cars, crashes with 4 - headless check 2026-12-08) -> 1v1-only step
    plus = [s for s in steps if s["ssl_plus"] and (playlist == 10 or s.get("two_v_two", True))]
    plus_start = ladder["ssl_plus_start"]["1v1" if playlist == 10 else "2v2"] if ladder else 0
    if playlist == 10 and bot_range is not None and not bot_range.get("enabled") and start_mmr:
        plus_start = start_mmr["SSL"]   # 1v1 shift off (launcher toggle): the ladder starts at the 1v1 SSL floor (1342)
    in_plus = bool(plus) and local_mmr >= plus_start
    # below the SSL+ zone the non-SSL+ ladder steps (Fury, 'SSL near the SSL+ threshold') roll like archetypes
    pool = {"archetypes": list(archetypes["archetypes"]) + [s for s in steps if not s["ssl_plus"]]}
    taken, picks = [], []
    ladder_floor = min((s["mmr_1v1"] for s in steps), default=float("inf"))   # Fury's 1v1 MMR (GC2 start): ladder zone
    shift_on = bool(playlist == 10 and bot_range and bot_range.get("enabled") and start_mmr)
    shift = shift_on and local_mmr < ladder_floor
    fury_zone = shift_on and not shift and not in_plus
    if fury_zone:
        # 1v1 Fury zone (Fury .. Kilobyte SSL step, now GC2): roll Fury + the SSL archetypes, the same 5 entries the
        # nearest-5 roll gave when the 1v1 ladder started at 1382; nearest-5 over all archetypes at GC2 MMR would roll
        # GC1/GC2 bots, weaker than the shifted GC1 range (SSL archetypes). Opponent MMR: player MMR +-SPREAD (the SSL
        # archetypes' own 1342 is ~100 above a GC2 player and would inflate the payout)
        pool = {"archetypes": [a for a in pool["archetypes"] if a["tier"] == "SSL"]}
    shift_info = None
    for _ in range(n_opp + n_mate):
        if shift:
            p, shift_info = _pick_shifted(archetypes, bot_range, start_mmr, local_mmr, rng, avoid if playlist == 10 else ())
        elif in_plus and len(taken) < len(plus):
            p = _pick_ssl_plus(plus, key, local_mmr, taken)
        else:
            p = _pick(pool, key, local_mmr, rng, exclude=taken, avoid=avoid if playlist == 10 else ())
            if fury_zone:
                p["mmr"] = local_mmr + rng.randint(-SPREAD, SPREAD)
        taken.append(p["archetype"]); picks.append(p)
    pool = list(names["names"]); rng.shuffle(pool)
    for p in picks: p["name"] = pool.pop(); p["personality"] = roll_personality(rng)   # 5C hidden chat personality
    force = ROOT / "data" / "chat_personality.flag"     # test aid (like fast_match.flag): force one personality for all bots
    if force.exists():
        fp = force.read_text(encoding="utf-8").strip()
        for p in picks: p["personality"] = fp
    arena = rng.choice(arenas["arenas"])
    return {"playlist": playlist, "mode": "1v1" if playlist == 10 else "2v2", "local_mmr": local_mmr,
            "map_upk": arena["id"], "map_name": arena["name"], "opponents": picks[:n_opp], "teammates": picks[n_opp:],
            "created": time.time(), "calibrated": False, "bot_range_1v1": shift_info}

def apply_cosmetics(m, cos, rng, loadout_dir):
    """Car preset / banner / title per bot (meta_agent/cosmetics.py); writes one RLBot loadout file per bot."""
    from meta_agent.cosmetics import TIERS, render_loadout_toml
    loadout_dir.mkdir(parents=True, exist_ok=True)
    for team, group in (("blue", m["teammates"]), ("orange", m["opponents"])):
        for i, p in enumerate(group):
            tier = p.get("tier") if p.get("tier") in TIERS else "SSL"      # SSL+ ladder steps
            from meta_agent.skill_limits import equiv_2s
            c = cos.roll(tier, team, rng, equiv_2s(tier, m.get("mode")))
            f = loadout_dir / f"{team}{i}.toml"
            f.write_text(render_loadout_toml(c["loadout"]), encoding="utf-8", newline="\n")
            p["cosmetics"] = c
            p["loadout_file"] = f.as_posix()
    return m

def render_toml(m, bot_toml=META_BOT_TOML):
    L = ['[rlbot]', 'launcher = "NoLaunch"', 'auto_start_agents = true', 'wait_for_agents = true', '',
         '[match]', 'game_mode = "Soccar"', f'game_map_upk = "{m["map_upk"]}"', 'skip_replays = false',
         'start_without_countdown = false', 'existing_match_behavior = "Restart"', 'enable_rendering = false', 'enable_state_setting = true', '',
         '[[cars]]', 'team = 0', 'type = "human"', '']
    for team, group in ((0, m["teammates"]), (1, m["opponents"])):
        for p in group:
            L += ['[[cars]]', f'team = {team}', f'name = "{p["name"]}"', f'config_file = "{p.get("bot_toml", bot_toml)}"']
            if p.get("loadout_file"):
                L.append(f'loadout_file = "{p["loadout_file"]}"')
            L.append('')
    if (ROOT / "data" / "fast_match.flag").exists():      # test aid: first goal ends the match (still a natural full-time end)
        L += ['[mutators]', 'max_score = "OneGoal"', '']
    return "\n".join(L)

def write_summary(m, path):
    """key=value file the C++ plugin reads at match end (no JSON parser needed)."""
    opp = m["opponents"]; tm = m["teammates"]
    avg = lambda g: sum(p["mmr"] for p in g) / len(g) if g else 0.0
    L = [f"playlist={m['playlist']}", "human_team=0", f"local_mmr={m['local_mmr']}", f"opp_avg_mmr={avg(opp):.1f}", f"mate_avg_mmr={avg(tm):.1f}", f"map={m['map_name']}"]
    for i, p in enumerate(opp):
        L.append(f"opp{i}={p['name']}|{p['archetype']}|{p['archetype_name']}|{p['tier']}|{p['mmr']}")
    for i, p in enumerate(tm):
        L.append(f"mate{i}={p['name']}|{p['archetype']}|{p['archetype_name']}|{p['tier']}|{p['mmr']}")
    path.write_text("\n".join(L) + "\n", encoding="utf-8", newline="\n")

def previous_1v1_archetypes(path):
    """Archetype ids of the last rolled 1v1 match (runtime/current_match.json before it is overwritten)."""
    try:
        m = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return ()
    if m.get("mode") != "1v1":
        return ()
    return tuple(p["archetype"] for p in m.get("opponents", []) if "archetype" in p)

def main(argv):
    playlist = int(argv[1]); mmr = int(argv[2]) if len(argv) > 2 else DEFAULT_MMR[playlist]
    ld = lambda f: json.loads((ROOT / "config" / f).read_text(encoding="utf-8"))
    avoid = previous_1v1_archetypes(ROOT / "runtime" / "current_match.json")
    m = roll_match(playlist, mmr, ld("archetypes.json"), ld("arenas.json"), ld("player_names.json"), random.Random(),
                   ladder=ld("ssl_plus_ladder.json"), bot_range=ld("bot_range_1v1.json"),
                   start_mmr=ld("mmr_thresholds.json")["playlists"]["1v1"]["start_mmr"], avoid=avoid)
    (ROOT / "runtime").mkdir(exist_ok=True)
    try:
        from meta_agent.cosmetics import Cosmetics
        apply_cosmetics(m, Cosmetics(ld("cosmetics.json")), random.Random(), ROOT / "runtime" / "loadouts")
    except Exception as e:                       # cosmetics must never block a match: bots keep their own loadout
        print(f"cosmetics skipped: {e!r}", file=sys.stderr)
    (ROOT / "runtime" / "current_match.json").write_text(json.dumps(m, indent=2), encoding="utf-8")
    (ROOT / "runtime" / "current_match.toml").write_text(render_toml(m), encoding="utf-8", newline="\n")
    write_summary(m, ROOT / "runtime" / "match_summary.txt")
    print(json.dumps({"mode": m["mode"], "map": m["map_name"], "opponents": [(p["name"], p["tier"], p["mmr"]) for p in m["opponents"]],
                      "bot_range_1v1": m["bot_range_1v1"]}))

if __name__ == "__main__":
    main(sys.argv)
