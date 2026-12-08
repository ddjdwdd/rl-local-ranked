"""SSL+ ladder (user 2026-12-08): Fury near the SSL+ threshold, then one bot per step, +50 MMR in 2v2."""
import json
import random
from pathlib import Path

from meta_agent.roll_match import roll_match
from meta_agent.meta_bot import resolve_roster
from meta_agent.router import Role

ROOT = Path(__file__).resolve().parents[2]
ld = lambda f: json.loads((ROOT / "config" / f).read_text(encoding="utf-8"))
ARCH, ARENAS, NAMES, LADDER = ld("archetypes.json"), ld("arenas.json"), ld("player_names.json"), ld("ssl_plus_ladder.json")
MAPPING = ld("archetype_bots.json")


def roll(playlist, mmr, seed=0):
    return roll_match(playlist, mmr, ARCH, ARENAS, NAMES, random.Random(seed), ladder=LADDER)


def test_user_numbers_2v2():
    m = {s["bot_id"]: s["mmr_2v2"] for s in LADDER["steps"]}
    assert m["v5_Fury"] == 1965 and m["kilobyte_SSL"] == 2035 and LADDER["ssl_plus_start"]["2v2"] == 2035
    plus = [s["mmr_2v2"] for s in LADDER["steps"] if s["ssl_plus"]]
    assert all(b - a == 50 for a, b in zip(plus, plus[1:]))


def test_1v1_steps_follow_hierarchy_order():
    plus = [s for s in LADDER["steps"] if s["ssl_plus"]]
    assert [s["bot_id"] for s in plus] == ["kilobyte_SSL", "v5_Megabyte", "v5_Rain", "v5_Kira", "v5_Dice",
                                          "v5_ChronosV2", "v5_GalactusV2"]
    assert all(a["mmr_1v1"] < b["mmr_1v1"] for a, b in zip(plus, plus[1:]))


def test_every_50_mmr_moves_up_one_bot_in_1v1_and_2v2():
    for playlist, key in ((10, "mmr_1v1"), (11, "mmr_2v2")):
        for s in (s for s in LADDER["steps"] if s["ssl_plus"] and (playlist == 10 or s.get("two_v_two", True))):
            for seed in range(5):
                opp = roll(playlist, s[key], seed)["opponents"][0]
                assert opp["archetype"] == s["id"] and opp["mmr"] == s[key]


def test_just_below_a_step_gets_the_previous_bot():
    assert roll(11, 2084)["opponents"][0]["archetype"] == "L02"   # Kilobyte SSL
    assert roll(11, 5000)["opponents"][0]["archetype"] == "L08"   # top: GalactusV2


def test_2v2_ssl_plus_three_different_bots():
    m = roll(11, 2235)
    ids = [p["archetype"] for p in m["opponents"] + m["teammates"]]
    assert ids[0] == "L06" and len(set(ids)) == 3 and all(i.startswith("L") for i in ids)


def test_kira_1v1_only():
    # headless 2v2 check 2026-12-08: Kira's model crashes with 4 cars (obs 167 != 109) -> never rolled in 2v2
    kira = next(s for s in LADDER["steps"] if s["bot_id"] == "v5_Kira")
    assert kira["two_v_two"] is False
    assert roll(10, kira["mmr_1v1"])["opponents"][0]["archetype"] == kira["id"]
    for mmr in (2185, 2200, 2234, 2235, 3000):
        for seed in range(20):
            m = roll(11, mmr, seed)
            assert kira["id"] not in [p["archetype"] for p in m["opponents"] + m["teammates"]], (mmr, seed)
    assert roll(11, 2200)["opponents"][0]["archetype"] == "L04"   # step below Kira: Rain


def test_below_ssl_plus_fury_can_roll_but_no_ssl_plus_bot():
    seen = set()
    for seed in range(200):
        seen.add(roll(11, 1965, seed)["opponents"][0]["archetype"])
    assert "L01" in seen and not any(i in seen for i in ("L02", "L03", "L08"))


def test_low_mmr_never_gets_ladder_bots():
    for seed in range(50):
        assert not roll(10, 900, seed)["opponents"][0]["archetype"].startswith("L")


def test_ladder_steps_resolve_to_single_bot_rosters(tmp_path):
    for s in LADDER["steps"]:
        assert [c["role"] for c in MAPPING["archetypes"][s["id"]]["children"]] == ["BASE"]
    p = tmp_path / "m.json"
    p.write_text(json.dumps({"mode": "1v1", "opponents": [{"name": "X", "archetype": "L02", "tuning": LADDER["tuning"]}],
                             "teammates": []}), encoding="utf-8")
    roster, pick = resolve_roster("X", match_path=p)
    assert list(roster) == [Role.BASE] and "--skill" in roster[Role.BASE].command and "22" in roster[Role.BASE].command
