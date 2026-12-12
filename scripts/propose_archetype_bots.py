"""Map the 50 archetypes to measured bots.
Writes config/archetype_bots.json (LIVE) and docs/ARCHETYPE_BOT_PROPOSAL.md.

Rules
- Roles come from each archetype's slot_weights (unchanged design): GROUND_FLICK -> GROUND, AERIAL_ALLROUND / AERIAL_RESET
  -> AERIAL, DEFENSE_WALL -> DEFENSE; LOW_RANK_SCRIPT / BASE_SUBRANK -> BASE. 1v1: BASE + the 2 highest-weighted
  specialist roles (max 3 children); 2v2: BASE + the highest one (max 2).
- BASE = Kilobyte --skill = archetype tier (the ruler: its level is exact by definition).
- A specialist role gets the bot whose MEASURED level is closest to the archetype tier, at most 1 tier away; none -> role
  left out (meta_agent/router.py then falls back to BASE). Same-tier archetypes rotate between equally close bots.
- Measured level: RocketSim ladder (docs/BOT_HIERARCHY.md); SSL group placed against Kilobyte SSL by the head-to-head.
  Human-feel offset (context file): non-Kilobyte bots measured D1..GC3 count one tier lower (evidence: user found
  Wisp, ladder GC1, plays like high C3). Kilobyte itself is NOT shifted (user, C2, clearly loses to Kilobyte C3).
- Excluded: Phoenix (Defender), bots above every SSL level (Galactus, Chronos), meme/goalie bots (Bowie Knife, CaYa),
  Willo (no 1v1 tag), anything not ranked.
- 2v2: only bots tagged 2v2, or documented 1/2/3 (Necto, Nexto), or verified live in 2v2 (Party Cannon); no v4 bots.
"""
import json
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import bench_ladder as b  # noqa: E402
import sim_ladder as s  # noqa: E402

KB = "D:/ranked mode/botpack/KilobyteReduced/bot.toml"
ROLE_OF = {"GROUND_FLICK": "GROUND", "AERIAL_ALLROUND": "AERIAL", "AERIAL_RESET": "AERIAL", "DEFENSE_WALL": "DEFENSE"}
EXCLUDE = {"v5_PhoenixCS", "v5_GalactusV2", "v5_ChronosV2", "v5_Bowie_Knife_99", "v5_CaYaHeatSeekerBot", "v5_Willo24k",
           "v5_NoobBlack"}   # 2026-12-09: Noob Black like Willo - no 1v1 tag ("mainly designed for 3s"), scripted/ML UNVERIFIED
# head-to-head vs Kilobyte SSL (level 22): above it -> 22.5, below it -> 21.5 (logs/bench/sim/round_robin.txt)
SSL_GROUP = {"v5_Rain": 22.5, "v5_Megabyte": 22.5, "v5_Kira": 22.5, "v5_Dice": 22.5, "v5_Fury": 21.5}
TWO_V_TWO_DOCUMENTED = {"v5_Necto", "v5_Nexto", "v5_PartyCannonV2"}
# user 2026-12-08: the Kamael (v4 bridge, 4.44 ms, slowest in the pool) car "just pauses" in live 1v1 -> replace it with a
# faster bot at most 1 sub-rank above it (user correction): Element (native v5, 0.30 ms; mapping level 12 = P3 vs Kamael 11 = P2 -> +1; raw ladder D1 = +2 before the human-feel offset)
REPLACE = {"v4_Kamael": "v5_Element"}
# user 2026-12-08: Kilobyte plays one sub-rank above its label vs humans (Kilobyte C3 feels GC1, P2 is really P3 ... GC3 is
# really SSL, Kilobyte SSL is SSL+) -> an archetype of tier T uses Kilobyte --skill T-1 (SSL archetype = Kilobyte GC3)
# user 2026-12-12 "bots too easy" + "they randomly pause": Kilobyte Reduced weakens itself by deciding only every 18-23 ticks
# and taking a non-best action 55-70% of the time at skill 13-17 (src/SkillSettings.cpp, SubparN0va/ByteBotpack) - a held
# random action reads as a pause. Now --skill T+1 (was T-1): faster decisions, fewer random actions, harder.
HARDER = 1   # user 2026-12-12 "make the bots harder by one sub rank": Kilobyte skill +1 and other children picked one tier up
KB_SHIFT = 1   # user 2026-12-12: T+3 was too hard ("losing by mercy") -> reverted to original T-1 from P3
LADDER_IDS = {s["bot_id"] for s in json.loads((ROOT / "config" / "ssl_plus_ladder.json").read_text(encoding="utf-8"))["steps"]}
BOT_SHIFT = 1   # same shift for every other bot's ladder rank (user 2026-12-08: "bots that beat GC3 ... are SSL now")
LEVEL_ADJUST = {"v5_PartyCannonV2": -3}   # user 2026-12-08: Party Cannon one full rank lower (ladder G2 -> S2)
EXTRA_GROUND = {t: "v5_PartyCannonV2" for t in ("S1", "S2")}   # user 2026-12-08: Party Cannon in Silver, S1-S2 only
# user 2026-12-08: scripted (hand-coded, no ML model) bots only at S2 and below. Party Cannon = RedUtils (scripted);
# every other mapped bot ships a trained model / says it is trained (Ducky: POLICY.lt).
SCRIPTED = {"v5_PartyCannonV2", "v5_Beast"}   # Beast: "utility system" (bot.toml description, checked 2026-12-09) = hand-coded
SCRIPTED_MAX_TIER = 5   # S2
FORCE_TIER = {"P3": "v5_Element"}   # user 2026-12-08: P3 archetypes use Element (else they equal P2: both Kilobyte P2)
# user 2026-12-09 "swap to Justin": A39 2v2 (BASE + AERIAL Necto) was -8 vs 2 C3 rulers over 4 matches; Necto (level 17)
# is below C3 -> its 2v2 AERIAL child is Justin (level 19, 2v2-capable, already A38's 2v2 DEFENSE child)
CHILD_OVERRIDE = {("A39", "2v2", "AERIAL"): "v5_Justin_The_Ball_Destroyer_GCO"}
SHIFT_FROM = 12  # user 2026-12-08: no shift below P3 (B1..P2), shift only at P3 (level 12) and higher


def pool():
    res = s.load()
    sp = json.loads((ROOT / "logs" / "bench" / "sim" / "speeds.json").read_text(encoding="utf-8"))
    out = []
    for x in json.loads((ROOT / "config" / "bench_bots.json").read_text(encoding="utf-8"))["bots"]:
        rk = b.rank_of(res.get(x["id"], []))
        if not rk or x["id"] in EXCLUDE:
            continue
        if x["id"].startswith("v4_"):   # user 2026-12-08: ban every v4 bot (Python + v4 bridge chain; Kamael paused live)
            continue
        if x["id"] in LADDER_IDS:       # bots on the SSL / SSL+ ladder (config/ssl_plus_ladder.json) live only there
            continue
        # user 2026-12-08: the ladder is measured against Kilobyte labels, and Kilobyte plays one sub-rank above its label, so
        # every bot is one sub-rank above its ladder rank (replaces the old -1 "human feel" offset from the Wisp report).
        # Ladder rank only (user: "SSL and SSL+ are different"): ladder GC3 + shift = SSL (Dice); ladder SSL or SSL+ + shift
        # = SSL+ zone (23.5: the 2035+ hierarchy, never an archetype child). The round-robin SSL_GROUP is not used here.
        raw = b.TIERS.index(rk["rank"]) + 1 if rk["rank"] != "SSL+" else 23
        level = 23.5 if rk["rank"] == "SSL+" else raw + (BOT_SHIFT if raw >= SHIFT_FROM else 0)
        level += LEVEL_ADJUST.get(x["id"], 0)
        if level >= 23:
            level = 23.5
        tags = []
        try:
            tags = tomllib.loads(Path(x["toml"]).read_text(encoding="utf-8")).get("details", {}).get("tags", [])
        except (OSError, ValueError):
            pass
        v4 = x["id"].startswith("v4_")
        out.append({"id": x["id"], "name": x["name"], "toml": x["toml"], "level": level, "rank": rk, "v4": v4,
                    "ms": sp.get(x["id"], {}).get("ms"), "two": not v4 and ("2v2" in tags or x["id"] in TWO_V_TWO_DOCUMENTED)})
    return out


def pick(cands, t, rot):
    near = [c for c in cands if abs(c["level"] - t) <= 1]
    if not near:
        return None
    best = min(abs(c["level"] - t) for c in near)
    same = sorted([c for c in near if abs(c["level"] - t) == best], key=lambda c: (c["v4"], c["ms"] or 9, c["name"]))
    return same[rot % len(same)]


def children(a, bots, mode, rot):
    t = b.TIERS.index(a["tier"]) + 1
    # ramp so P2 -> P3 is no cliff: P1 +1, P2 +2, P3 and up -KB_SHIFT (+3); below P1 unchanged
    k = min(22, max(1, t + min(-KB_SHIFT, max(0, t - (SHIFT_FROM - 3))) if KB_SHIFT < 0 else
                    t - (KB_SHIFT if t >= SHIFT_FROM else 0)))   # no shift below P3; skill 0 exists (README) but its strength is unlabelled/UNVERIFIED -> B1 stays skill 1
    k = min(22, k + HARDER)
    kids = [{"role": "BASE", "bot": f"Kilobyte {b.TIERS[k - 1]}", "bot_toml": KB, "args": ["--skill", str(k), "--no-ui"], "level": t}]
    roles = {}
    for slot, w in a["slot_weights"].items():
        r = ROLE_OF.get(slot)
        if r:
            roles[r] = max(roles.get(r, 0), w)
    used = set()
    if a["tier"] in EXTRA_GROUND:                       # user 2026-12-08: Silver archetypes get Party Cannon as GROUND
        c = next((x for x in bots if x["id"] == EXTRA_GROUND[a["tier"]] and (mode == "1v1" or x["two"])), None)
        if c:
            used.add(c["id"])
            kids.append({"role": "GROUND", "bot": c["name"], "bot_toml": c["toml"], "args": [], "level": c["level"],
                         "v4": c["v4"], "ms": c["ms"]})
    # 2026-12-09 playstyle families: the archetype's preferred roles come first (added even if its rank group has no such
    # slot), then the slot-weight order. The bots are the same measured, level-matched ones; only their role label (the
    # tactical situation meta_agent/router.py hands them) changes.
    pref = [r for r in a.get("preferred_roles", []) if r in ("GROUND", "AERIAL", "DEFENSE")]
    order = pref + [r for r, _ in sorted(roles.items(), key=lambda x: -x[1]) if r not in pref]
    if a["tier"] in EXTRA_GROUND:
        order = [r for r in order if r != "GROUND"]     # Silver: GROUND is Party Cannon (above)
    if mode == "1v1" and t >= 11:                       # rule tier = 2s equivalent (config/rank_equivalence.json): 1s P2 = 2s D2 >= P3               # user 2026-12-12 "more aerials / wall setups": P3+ always gets an AERIAL child first
        order = ["AERIAL"] + [r for r in order if r != "AERIAL"]
    for r in order:
        if len(kids) >= (3 if mode == "1v1" else 2):
            break
        cands = [c for c in bots if c["id"] not in used and (mode == "1v1" or c["two"])
                 and not (c["id"] in SCRIPTED and t > SCRIPTED_MAX_TIER)]
        c = pick(cands, min(len(b.TIERS), t + HARDER), rot)
        if not c and a["tier"] in FORCE_TIER:          # user: P3 differs from P2 by using Element (D2 after the shift)
            c = next((x for x in cands if x["id"] == FORCE_TIER[a["tier"]]), None)
        forced = CHILD_OVERRIDE.get((a["id"], mode, r))
        if forced:
            c = next((x for x in cands if x["id"] == forced), c)
        if c and c["id"] in REPLACE:
            c = next((x for x in cands if x["id"] == REPLACE[c["id"]]), None)   # already used in this archetype -> drop role
        if c:
            used.add(c["id"])
            kids.append({"role": r, "bot": c["name"], "bot_toml": c["toml"], "args": [], "level": c["level"],
                         "v4": c["v4"], "ms": c["ms"]})
    return kids


def main():
    bots = pool()
    arch = json.loads((ROOT / "config" / "archetypes.json").read_text(encoding="utf-8"))["archetypes"]
    seen = {}
    out = {"note": "LIVE. Generated by scripts/propose_archetype_bots.py.", "archetypes": {}}
    for a in arch:
        rot = seen.get(a["tier"], 0); seen[a["tier"]] = rot + 1
        out["archetypes"][a["id"]] = {"name": a["name"], "tier": a["tier"], "children": children(a, bots, "1v1", rot),
                                      "children_2v2": children(a, bots, "2v2", rot)}
    # SSL+ ladder (config/ssl_plus_ladder.json): one bot per step, same bot in 1v1 and 2v2, no other children
    toml_of = {x["id"]: x["toml"] for x in json.loads((ROOT / "config" / "bench_bots.json").read_text(encoding="utf-8"))["bots"]}
    for st in json.loads((ROOT / "config" / "ssl_plus_ladder.json").read_text(encoding="utf-8"))["steps"]:
        if st["bot_id"] == "kilobyte_SSL":
            kid = {"role": "BASE", "bot": "Kilobyte SSL", "bot_toml": KB, "args": ["--skill", "22", "--no-ui"], "level": 23}
        else:
            kid = {"role": "BASE", "bot": st["name"].split(" ", 1)[1], "bot_toml": toml_of[st["bot_id"]], "args": [],
                   "level": 23.5 if st["ssl_plus"] else 22}
        out["archetypes"][st["id"]] = {"name": st["name"], "tier": "SSL", "children": [kid], "children_2v2": [kid]}
    (ROOT / "config" / "archetype_bots.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    lv = lambda x: b.TIERS[min(21, int(x) - 1)] + ("+" if x % 1 or x > 22 else "")
    f = lambda kids: " + ".join(f"{k['role'][:3]}:{k['bot']}" + ("" if k["role"] == "BASE" else f" ({lv(k['level'])}{', v4' if k.get('v4') else ''})")
                                for k in kids)
    rows = ["| ID | Archetype | Tier | 1v1 (max 3) | 2v2 (max 2) |", "|---|---|---|---|---|"]
    for k, a in out["archetypes"].items():
        rows.append(f"| {k} | {a['name'].rsplit(' ', 1)[-1]} | {a['tier']} | {f(a['children'])} | {f(a['children_2v2'])} |")
    (ROOT / "docs" / "ARCHETYPE_BOT_PROPOSAL.md").write_text("# Archetype bot mapping (applied to config/archetype_bots.json)\n\n" + "\n".join(rows) + "\n",
                                                            encoding="utf-8")
    print("\n".join(rows))


if __name__ == "__main__":
    main()
