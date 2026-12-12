"""Generates config/*.json deterministically. Run: python scripts/gen_configs.py
Placeholders (T, obs_delay_ticks, slot weights) are NOT calibrated; Phase 6 owns calibration."""
import json, random, pathlib
ROOT = pathlib.Path(__file__).resolve().parent.parent
CFG = ROOT / "config"
CFG.mkdir(exist_ok=True)

TIERS = ["B1","B2","B3","S1","S2","S3","G1","G2","G3","P1","P2","P3","D1","D2","D3",
         "C1","C2","C3","GC1","GC2","GC3","SSL"]
M1 = [100,155,215,275,335,395,440,500,560,620,680,740,800,875,920,995,1054,1100,1175,1224,1284,1342]
M2 = [100,175,235,295,355,415,475,535,595,655,715,775,835,915,995,1075,1195,1315,1435,1575,1715,1863]

def w(path, obj, keep_existing=False):
    """keep_existing: the file is hand-maintained since it was first generated (mmr_thresholds.json got
    placement_k_multiplier 2026-12-08, arenas.json got verified_in_game 2026-12-08) -> only write it when missing."""
    if keep_existing and (CFG / path).exists():
        return
    (CFG / path).write_text(json.dumps(obj, indent=2, ensure_ascii=False), encoding="utf-8")

w("mmr_thresholds.json", {
    "season": "2026 Season 23",
    "note": "Values supplied by project owner; SSL entry is a floor (1342+ / 1863+).",
    "playlists": {
        "1v1": {"start_mmr": dict(zip(TIERS, M1)), "ssl_is_floor": True},
        "2v2": {"start_mmr": dict(zip(TIERS, M2)), "ssl_is_floor": True},
    },
    "math": {
        "algorithm": "Glicko-2 (TrueSkill-style mu/sigma)",
        "settled_equal_match_delta": 9,
        "placement_matches": 10,
        "sigma_start": 8.333, "sigma_settled": 2.5,
        "demotion_hysteresis_mmr": [10, 15],
        "opponent_spread_mmr": 25, "opponent_spread_mmr_gc2_plus": 45,
    },
}, keep_existing=True)

w("arenas.json", {
    "ids_source": "rlbot python lib 2.0.0b58 utils/maps.py GAME_MAP_TO_UPK (UPK ids are library-verified)",
    "season_pool_verified": False,
    "note": "Which of these are in the Season 23 competitive pool is NOT verified; confirm in-game in Phase 2.",
    "arenas": [
        {"id": "Stadium_P", "name": "DFH Stadium"}, {"id": "EuroStadium_P", "name": "Mannfield"},
        {"id": "cs_p", "name": "Champions Field"}, {"id": "TrainStation_P", "name": "Urban Central"},
        {"id": "Park_P", "name": "Beckwith Park"}, {"id": "UtopiaStadium_P", "name": "Utopia Coliseum"},
        {"id": "wasteland_s_p", "name": "Wasteland"}, {"id": "NeoTokyo_Standard_P", "name": "Neo Tokyo"},
        {"id": "Underwater_P", "name": "AquaDome"}, {"id": "arc_standard_p", "name": "Starbase ARC"},
        {"id": "farm_p", "name": "Farmstead"}, {"id": "beach_P", "name": "Salty Shores"},
        {"id": "Outlaw_P", "name": "Deadeye Canyon"}, {"id": "CHN_Stadium_P", "name": "Forbidden Temple"},
        {"id": "cs_hw_p", "name": "Rivals Arena"}, {"id": "music_p", "name": "Neon Fields"},
    ],
}, keep_existing=True)

# ---- player names (deterministic, 240 unique) ----
rnd = random.Random(2326)
A = ["Zen","Rift","Volt","Nova","Echo","Flux","Apex","Drift","Pixel","Cobalt","Ember","Frost","Gale","Havoc","Iron","Jolt","Kite","Lunar","Mono","Neon","Onyx","Pulse","Quartz","Rogue","Slate","Tidal","Umbra","Vapor","Wisp","Xeno","Yonder","Zephyr","Blaze","Cinder","Dusk","Fable","Glitch","Hex","Ion","Jinx"]
B = ["Striker","Wing","Demo","Boost","Reset","Flick","Pinch","Mace","Turtle","Ceiling","Whiff","Save","Shot","Kuxir","Fennec","Octane","Dominus","Breakout","Wizard","Pilot","Drifter","Hunter","Ghost","Knight","Fox","Wolf","Hawk","Viper","Rider","Sage"]
S = ["","","","","x","_","xx","77","99","RL","TV","YT","11","42","07","_RL","Jr","OG"]
names = set()
while len(names) < 240:
    n = rnd.choice(A) + rnd.choice(["", "_", ".", ""]) + rnd.choice(B) + rnd.choice(S)
    names.add(n[:20])
tags = ["NRG","G2","FaZe","SSG","KC","GEN","ENVY","Vit","MOUZ","TSM","BDS","DIG","FUR","PWR","TEAM","ZEN","RGE","SPC","Oxg","Ven","Dnm","Gl4","LUX","VOX","ARC","NXT","PRX","CZN","KRN","EDG","AXL","BLK","STR","HYP","FLX","SLK","RUN","MDN","ORB","TRK","PLS","ZPR","WLF","DRK","ICE","FIR","SKY","OPX","VLT","NVA","RFT","EMB","FRS","GLE","HVC","IRN"]
w("player_names.json", {"names": sorted(names), "club_tags": sorted(set(tags)),
                         "note": "Fictional/generated handles. Check against real players before shipping publicly."})

# ---- archetypes: counts per rank group ----
GROUPS = [("Bronze",4,["B1","B2","B3","B3"]),
          ("Silver",5,["S1","S1","S2","S3","S3"]),
          ("Gold",6,["G1","G1","G2","G2","G3","G3"]),
          ("Platinum",7,["P1","P1","P2","P2","P3","P3","P3"]),
          ("Diamond",8,["D1","D1","D1","D2","D2","D3","D3","D3"]),
          ("Champion",9,["C1","C1","C1","C2","C2","C2","C3","C3","C3"]),
          ("Grand Champion",7,["GC1","GC1","GC1","GC2","GC2","GC3","GC3"]),
          ("SSL",4,["SSL","SSL","SSL","SSL"])]
STYLES = ["ball-chaser","boost-starver","passive-rotator","wall-hugger","kickoff-gambler","demo-happy","fast-aerial-hopeful","shadow-defender","power-shooter","dribbler","backboard-reader","greedy-challenger"]
# slot weights by group (sum 1.0). Slots are role placeholders, no real bot names until Phase 0.5 is approved.
SLOTS = {
 "Bronze":["LOW_RANK_SCRIPT"], "Silver":["LOW_RANK_SCRIPT","BASE_SUBRANK"], "Gold":["BASE_SUBRANK","LOW_RANK_SCRIPT"],
 "Platinum":["BASE_SUBRANK","GROUND_FLICK"], "Diamond":["BASE_SUBRANK","GROUND_FLICK","AERIAL_ALLROUND"],
 "Champion":["BASE_SUBRANK","GROUND_FLICK","AERIAL_ALLROUND","DEFENSE_WALL"],
 "Grand Champion":["BASE_SUBRANK","GROUND_FLICK","AERIAL_ALLROUND","AERIAL_RESET","DEFENSE_WALL"],
 "SSL":["GROUND_FLICK","AERIAL_RESET","AERIAL_ALLROUND","DEFENSE_WALL"]}
# ---- playstyle families (2026-12-09): the archetype name's style picks router thresholds, trigger priority, kickoff
# role, preferred specialist roles (scripts/propose_archetype_bots.py labels the same measured bots with them) and
# optional quirks. Quirks are written only below GC1 and only act when the launcher's style_quirks toggle is on.
FAMILY_OF = {"ball-chaser": "aggressive_ballchaser", "greedy-challenger": "aggressive_ballchaser",
             "kickoff-gambler": "demo_disruptor", "dribbler": "flick_dribble", "power-shooter": "balanced_allrounder",
             "fast-aerial-hopeful": "aerial_mechanical", "backboard-reader": "counter_attacker",
             "wall-hugger": "aerial_mechanical", "passive-rotator": "counter_attacker",
             "shadow-defender": "shadow_defender", "boost-starver": "demo_disruptor", "demo-happy": "demo_disruptor"}
FAMILIES = {
    "aggressive_ballchaser": dict(hyst=20, roles=["GROUND", "AERIAL"], quirks={"aggression_boost_bias": True},
        router={"aerial_ball_z": 420, "aerial_min_boost": 20, "defense_depth_y": 3800, "possession_dist": 360,
                "possession_exit_dist": 500, "priority": ["GROUND", "AERIAL", "DEFENSE"], "kickoff_role": "GROUND"}),
    "flick_dribble": dict(hyst=32, roles=["GROUND"], quirks={},
        router={"aerial_ball_z": 700, "aerial_min_boost": 45, "defense_depth_y": 3000, "possession_dist": 420,
                "possession_exit_dist": 600, "priority": ["GROUND", "DEFENSE", "AERIAL"], "kickoff_role": "GROUND"}),
    "aerial_mechanical": dict(hyst=24, roles=["AERIAL"], quirks={},
        router={"aerial_ball_z": 300, "aerial_min_boost": 25, "defense_depth_y": 3000, "possession_dist": 280,
                "possession_exit_dist": 420, "priority": ["AERIAL", "DEFENSE", "GROUND"], "kickoff_role": "AERIAL"}),
    "counter_attacker": dict(hyst=32, roles=["DEFENSE", "GROUND"], quirks={"boost_conservation": True, "aggression_boost_bias": True},
        router={"aerial_ball_z": 550, "aerial_min_boost": 45, "defense_depth_y": 2000, "possession_dist": 300,
                "possession_exit_dist": 440, "priority": ["DEFENSE", "GROUND", "AERIAL"]}),
    "shadow_defender": dict(hyst=36, roles=["DEFENSE"], quirks={"boost_conservation": True},
        router={"aerial_ball_z": 600, "aerial_min_boost": 50, "defense_depth_y": 1500, "defense_ball_nvy": -700,
                "possession_dist": 260, "possession_exit_dist": 400, "priority": ["DEFENSE", "GROUND", "AERIAL"]}),
    "demo_disruptor": dict(hyst=24, roles=["GROUND"], quirks={"boost_conservation": True, "aggression_boost_bias": True},
        router={"aerial_ball_z": 500, "aerial_min_boost": 30, "defense_depth_y": 2800, "possession_dist": 300,
                "possession_exit_dist": 440, "priority": ["GROUND", "DEFENSE", "AERIAL"], "kickoff_role": "GROUND"}),
    "balanced_allrounder": dict(hyst=28, roles=[], quirks={},
        router={"priority": ["DEFENSE", "AERIAL", "GROUND"]}),
}
# per-archetype router overrides (calibration, user 2026-12-09 "raise A37/A39"): vs the C3 ruler (Kilobyte C2 alone)
# 1v1 goal diff A37 -8, A39 -4, A38 -1 -> Necto (level 17, below C3) drove 25-35% in A37 (GROUND) / A39 (AERIAL).
# Narrower Necto triggers hand those ticks back to the Kilobyte BASE (logs/bench/calib_style); round 1 (triggers only)
# left Necto on kickoffs (~5k ticks/match) and did not help (1v1 -7 / -8) -> round 2: kickoffs to BASE too.
ARCH_OVERRIDES = {
    "A37": {"possession_dist": 180, "possession_exit_dist": 260, "kickoff_role": None},
    "A39": {"aerial_ball_z": 650, "aerial_min_boost": 45, "kickoff_role": None},
}
NO_DELAY_FROM = TIERS.index("C1")     # C1..SSL: obs_delay_ticks 0 (high ranks never sluggish/blind)
NO_QUIRK_FROM = TIERS.index("GC1")    # GC1..SSL: no quirks (MetaBot also forces them off there)

arch = []; n = 0
for gi, (g, cnt, tl) in enumerate(GROUPS):
    for i in range(cnt):
        n += 1; t = tl[i]; ti = TIERS.index(t)
        slots = SLOTS[g]; raw = [rnd.uniform(.5, 1.5) for _ in slots]
        style = STYLES[(n*5) % len(STYLES)]; fam = FAMILIES[FAMILY_OF[style]]
        tuning = {"softmax_T": round(1.0 + 0.9*(1 - ti/21), 2),
                  "obs_delay_ticks": 0 if ti >= NO_DELAY_FROM else int(round(14*(1 - ti/21))),
                  "switch_hysteresis_ticks": fam["hyst"], "airborne_lock": True,
                  "router": dict(fam["router"])}
        if f"A{n:02d}" in ARCH_OVERRIDES:      # 1v1 only: in 2v2 the same change cost A39 -12 over 4 matches
            tuning["router_1v1"] = dict(ARCH_OVERRIDES[f"A{n:02d}"])
        if fam["quirks"] and ti < NO_QUIRK_FROM:
            tuning["quirks"] = dict(fam["quirks"])
        tuning["calibrated"] = False
        arch.append({
            "id": f"A{n:02d}", "name": f"{g} {style}", "rank_group": g, "tier": t,
            "mmr_1v1": M1[ti], "mmr_2v2": M2[ti],
            "playstyle": FAMILY_OF[style], "preferred_roles": list(fam["roles"]),
            "slot_weights": {s: round(r/sum(raw), 3) for s, r in zip(slots, raw)},
            "bot_binding": None,
            "tuning": tuning,
        })
assert len(arch) == 50
w("archetypes.json", {"count": 50, "note": "role-slot placeholders only; softmax_T / obs_delay_ticks are uncalibrated starting guesses for Phase 6. playstyle / tuning.router / tuning.quirks: style families (scripts/gen_configs.py FAMILIES, 2026-12-09); C1+ obs_delay_ticks 0.",
                      "archetypes": arch})
print("ok", len(names), "names,", len(arch), "archetypes")
