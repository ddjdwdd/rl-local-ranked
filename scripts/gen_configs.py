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

def w(path, obj):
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
})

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
})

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
arch = []; n = 0
for gi, (g, cnt, tl) in enumerate(GROUPS):
    for i in range(cnt):
        n += 1; t = tl[i]; ti = TIERS.index(t)
        slots = SLOTS[g]; raw = [rnd.uniform(.5, 1.5) for _ in slots]
        arch.append({
            "id": f"A{n:02d}", "name": f"{g} {STYLES[(n*5) % len(STYLES)]}", "rank_group": g, "tier": t,
            "mmr_1v1": M1[ti], "mmr_2v2": M2[ti],
            "slot_weights": {s: round(r/sum(raw), 3) for s, r in zip(slots, raw)},
            "bot_binding": None,
            "tuning": {"softmax_T": round(1.0 + 0.9*(1 - ti/21), 2),
                       "obs_delay_ticks": int(round(14*(1 - ti/21))),
                       "switch_hysteresis_ticks": 28, "airborne_lock": True,
                       "calibrated": False},
        })
assert len(arch) == 50
w("archetypes.json", {"count": 50, "note": "role-slot placeholders only; softmax_T / obs_delay_ticks are uncalibrated starting guesses for Phase 6.",
                      "archetypes": arch})
print("ok", len(names), "names,", len(arch), "archetypes")
