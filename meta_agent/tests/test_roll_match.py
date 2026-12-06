import json, random
from pathlib import Path
import pytest
from meta_agent.roll_match import roll_match, render_toml

ROOT = Path(__file__).resolve().parents[2]

def load():
    return (json.loads((ROOT/"config/archetypes.json").read_text(encoding="utf-8")),
            json.loads((ROOT/"config/arenas.json").read_text(encoding="utf-8")),
            json.loads((ROOT/"config/player_names.json").read_text(encoding="utf-8")))

def test_opponent_within_spread_of_local_mmr():
    arch, arenas, names = load()
    for seed in range(30):
        m = roll_match(playlist=10, local_mmr=920, archetypes=arch, arenas=arenas, names=names, rng=random.Random(seed))
        assert abs(m["opponents"][0]["mmr"] - 920) <= 120   # nearest archetype band; spread applied on top
        assert m["playlist"] == 10 and m["mode"] == "1v1"

def test_2v2_has_teammate_and_two_opponents():
    arch, arenas, names = load()
    m = roll_match(playlist=11, local_mmr=835, archetypes=arch, arenas=arenas, names=names, rng=random.Random(1))
    assert m["mode"] == "2v2" and len(m["opponents"]) == 2 and len(m["teammates"]) == 1

def test_deterministic_for_seed():
    arch, arenas, names = load()
    a = roll_match(10, 920, arch, arenas, names, random.Random(7)); b = roll_match(10, 920, arch, arenas, names, random.Random(7))
    a.pop("created"); b.pop("created")   # wall-clock stamp, not part of the seeded roll
    assert a == b

def test_toml_has_human_and_bots_and_valid_paths():
    arch, arenas, names = load()
    m = roll_match(11, 835, arch, arenas, names, random.Random(3))
    t = render_toml(m, bot_toml="D:/ranked mode/rl-local-ranked/meta_agent/bot.toml")
    import tomllib; d = tomllib.loads(t)
    cars = d["cars"]
    assert cars[0]["type"] == "human" and cars[0]["team"] == 0
    assert sum(1 for c in cars if c["team"] == 0) == 2 and sum(1 for c in cars if c["team"] == 1) == 2
    assert all("config_file" in c for c in cars[1:])
    assert d["match"]["game_map_upk"] == m["map_upk"]

def test_goal_replays_enabled_for_ranked_matches():
    arch, arenas, names = load()
    m = roll_match(10, 920, arch, arenas, names, random.Random(2))
    import tomllib
    assert tomllib.loads(render_toml(m))["match"]["skip_replays"] is False

def test_2v2_and_1v1_bots_are_all_metabot_with_rank_accurate_archetypes():
    arch, arenas, names = load()
    m2 = roll_match(11, 835, arch, arenas, names, random.Random(3)); t2 = render_toml(m2)
    assert t2.count("meta_agent/bot.toml") == 3 and "PartyCannon" not in t2
    assert all(p["archetype_name"] != "Party Cannon V2" for p in m2["opponents"] + m2["teammates"])
    assert len({p["name"] for p in m2["opponents"] + m2["teammates"]}) == 3      # unique names -> each MetaBot finds its own pick
    m1 = roll_match(10, 920, arch, arenas, names, random.Random(3)); t1 = render_toml(m1)
    assert t1.count("meta_agent/bot.toml") == 1 and "PartyCannon" not in t1
