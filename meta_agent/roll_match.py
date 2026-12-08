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

def _pick(arch, key, target, rng, exclude=()):
    pool = [a for a in arch["archetypes"] if a["id"] not in exclude]
    pool.sort(key=lambda a: abs(a[key] - target))
    near = pool[:5]                      # nearest 5 archetypes by MMR, rolled uniformly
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

def roll_match(playlist, local_mmr, archetypes, arenas, names, rng, ladder=None):
    if playlist not in (10, 11): raise ValueError("playlist must be 10 (1v1) or 11 (2v2)")
    key = "mmr_1v1" if playlist == 10 else "mmr_2v2"
    n_opp, n_mate = (1, 0) if playlist == 10 else (2, 1)
    steps = _ladder_entries(ladder) if ladder else []
    # two_v_two=false (Kira: model built for 2 cars, crashes with 4 - headless check 2026-12-08) -> 1v1-only step
    plus = [s for s in steps if s["ssl_plus"] and (playlist == 10 or s.get("two_v_two", True))]
    in_plus = bool(plus) and local_mmr >= ladder["ssl_plus_start"]["1v1" if playlist == 10 else "2v2"]
    # below the SSL+ zone the non-SSL+ ladder steps (Fury, 'SSL near the SSL+ threshold') roll like archetypes
    pool = {"archetypes": list(archetypes["archetypes"]) + [s for s in steps if not s["ssl_plus"]]}
    taken, picks = [], []
    for _ in range(n_opp + n_mate):
        if in_plus and len(taken) < len(plus):
            p = _pick_ssl_plus(plus, key, local_mmr, taken)
        else:
            p = _pick(pool, key, local_mmr, rng, exclude=taken)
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
            "created": time.time(), "calibrated": False}

def render_toml(m, bot_toml=META_BOT_TOML):
    L = ['[rlbot]', 'launcher = "NoLaunch"', 'auto_start_agents = true', 'wait_for_agents = true', '',
         '[match]', 'game_mode = "Soccar"', f'game_map_upk = "{m["map_upk"]}"', 'skip_replays = false',
         'start_without_countdown = false', 'existing_match_behavior = "Restart"', 'enable_rendering = false', 'enable_state_setting = true', '',
         '[[cars]]', 'team = 0', 'type = "human"', '']
    for team, group in ((0, m["teammates"]), (1, m["opponents"])):
        for p in group:
            L += ['[[cars]]', f'team = {team}', f'name = "{p["name"]}"', f'config_file = "{p.get("bot_toml", bot_toml)}"', '']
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

def main(argv):
    playlist = int(argv[1]); mmr = int(argv[2]) if len(argv) > 2 else DEFAULT_MMR[playlist]
    ld = lambda f: json.loads((ROOT / "config" / f).read_text(encoding="utf-8"))
    m = roll_match(playlist, mmr, ld("archetypes.json"), ld("arenas.json"), ld("player_names.json"), random.Random(),
                   ladder=ld("ssl_plus_ladder.json"))
    (ROOT / "runtime").mkdir(exist_ok=True)
    (ROOT / "runtime" / "current_match.json").write_text(json.dumps(m, indent=2), encoding="utf-8")
    (ROOT / "runtime" / "current_match.toml").write_text(render_toml(m), encoding="utf-8", newline="\n")
    write_summary(m, ROOT / "runtime" / "match_summary.txt")
    print(json.dumps({"mode": m["mode"], "map": m["map_name"], "opponents": [(p["name"], p["tier"], p["mmr"]) for p in m["opponents"]]}))

if __name__ == "__main__":
    main(sys.argv)
