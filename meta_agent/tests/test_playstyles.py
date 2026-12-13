"""2026-12-09: playstyle families, C1+ zero observation delay, quirk gating, ladder passthrough, no-repeat rolls."""
import json
import random
from pathlib import Path

import pytest

from meta_agent.rank_rotation import apply_rank_rotation
from meta_agent.meta_bot import mux_config_from_tuning, quirks_allowed
from meta_agent.mux import Mux
from meta_agent.quirks import QuirkConfig
from meta_agent.roll_match import TIERS, previous_1v1_archetypes, roll_match
from meta_agent.router import Role, Router, RouterConfig

ROOT = Path(__file__).resolve().parents[2]
ld = lambda f: json.loads((ROOT / "config" / f).read_text(encoding="utf-8"))
ARCH = ld("archetypes.json")
MAPPING = ld("archetype_bots.json")
LADDER = ld("ssl_plus_ladder.json")
BOT_RANGE = ld("bot_range_1v1.json")
START = ld("mmr_thresholds.json")["playlists"]["1v1"]["start_mmr"]
ARENAS, NAMES = ld("arenas.json"), ld("player_names.json")
FAMILIES = {"aggressive_ballchaser", "flick_dribble", "aerial_mechanical", "counter_attacker", "shadow_defender",
            "demo_disruptor", "balanced_allrounder"}
ON = {"style_quirks": True}


def tier_index(a):
    return TIERS.index(a["tier"])


def test_c1_and_above_have_zero_observation_delay():
    for a in ARCH["archetypes"]:
        d = a["tuning"]["obs_delay_ticks"]
        if tier_index(a) >= TIERS.index("C1"):
            assert d == 0, a["id"]
        else:
            assert d == int(round(14 * (1 - tier_index(a) / 21))) and d > 0, a["id"]   # B1..D3 delays unchanged
    assert LADDER["tuning"]["obs_delay_ticks"] == 0


def test_every_archetype_has_a_valid_playstyle_and_router_block():
    seen = set()
    for a in ARCH["archetypes"]:
        assert a["playstyle"] in FAMILIES
        seen.add(a["playstyle"])
        cfg = RouterConfig.from_tuning(a["tuning"])
        Router(cfg, {Role.BASE})                                   # priority names valid
        assert cfg.hysteresis_ticks == a["tuning"]["switch_hysteresis_ticks"] and 16 <= cfg.hysteresis_ticks <= 40
        assert cfg.possession_exit_dist > cfg.possession_dist
        QuirkConfig.from_tuning(a["tuning"])                       # quirk keys valid
    assert seen == FAMILIES


def test_no_quirks_written_at_gc1_and_above():
    for a in ARCH["archetypes"]:
        if tier_index(a) >= TIERS.index("GC1"):
            assert "quirks" not in a["tuning"], a["id"]
    assert "quirks" not in LADDER["tuning"]


def _signature(a):
    """What actually changes play: children (role + bot), router (only with 2+ children), quirks (toggle on)."""
    kids = MAPPING["archetypes"][a["id"]]["children"]
    return json.dumps([[(c["role"], c["bot"]) for c in kids], a["tuning"]["router"] if len(kids) > 1 else None,
                       a["tuning"].get("quirks")], sort_keys=True)


def test_same_tier_archetypes_play_differently():
    by_tier = {}
    for a in ARCH["archetypes"]:
        by_tier.setdefault(a["tier"], []).append(a)
    for t, group in by_tier.items():
        if len(group) >= 2:
            assert len({_signature(a) for a in group}) == len(group), t    # no two same-tier archetypes alike


def test_router_priority_differs_between_contrasting_styles():
    fam = {a["playstyle"]: a["tuning"]["router"] for a in ARCH["archetypes"]}
    assert fam["aerial_mechanical"]["priority"][0] == "AERIAL"
    assert fam["shadow_defender"]["priority"][0] == "DEFENSE"
    assert fam["shadow_defender"]["defense_depth_y"] < fam["aggressive_ballchaser"]["defense_depth_y"]
    assert fam["aerial_mechanical"]["aerial_ball_z"] < fam["flick_dribble"]["aerial_ball_z"]


def test_mapping_children_exist_and_no_v4():
    banned = {b for b in ld("install_manifest.json")["banned"]}
    for aid, a in MAPPING["archetypes"].items():
        for c in a["children"] + a["children_2v2"]:
            assert Path(c["bot_toml"]).exists(), (aid, c["bot_toml"])
            assert not c.get("v4") and "v4" not in c["bot_toml"].lower(), (aid, c["bot"])
            assert c["role"] in Role.__members__
        assert len(a["children"]) <= 3 and len(a["children_2v2"]) <= 2
    assert banned          # the manifest still lists the banned v4 ids


@pytest.mark.parametrize("aid", [f"L0{i}" for i in range(1, 9)])
def test_ladder_steps_are_strict_passthrough(aid):
    kids = MAPPING["archetypes"][aid]["children"]
    assert len(kids) == 1
    cfg = mux_config_from_tuning(LADDER["tuning"], aid, "SSL", settings=ON)
    class K:
        def send_packet(self, p): pass
        def poll_input(self): return None
    assert Mux({Role.BASE: K()}, cfg, 0).passthrough and not cfg.quirks.any()


def test_single_child_archetypes_are_passthrough_only_without_delay():
    for a in ARCH["archetypes"]:
        if len(MAPPING["archetypes"][a["id"]]["children"]) != 1:
            continue
        cfg = mux_config_from_tuning(a["tuning"], a["id"], a["tier"], settings={})
        class K:
            def send_packet(self, p): pass
            def poll_input(self): return None
        assert Mux({Role.BASE: K()}, cfg, 0).passthrough == (a["tuning"]["obs_delay_ticks"] == 0)


def test_quirks_gating():
    a10 = next(a for a in ARCH["archetypes"] if a["id"] == "A10")
    assert a10["tuning"].get("quirks")
    assert mux_config_from_tuning(a10["tuning"], "A10", "G1", settings=ON).quirks.any()
    assert not mux_config_from_tuning(a10["tuning"], "A10", "G1", settings={}).quirks.any()        # default off
    assert not mux_config_from_tuning({"quirks": {"boost_conservation": True}}, "A44", "GC2", settings=ON).quirks.any()
    assert not mux_config_from_tuning({"quirks": {"boost_conservation": True}}, "L03", "SSL", settings=ON).quirks.any()
    assert not quirks_allowed(None, None, ON) and not quirks_allowed("A10", "G1", {"style_quirks": False})


def test_mux_config_reads_router_block():
    a = next(a for a in ARCH["archetypes"] if a["playstyle"] == "aerial_mechanical" and a["tier"] == "C1" or a["id"] == "A42")
    cfg = mux_config_from_tuning(a["tuning"], a["id"], a["tier"], settings={})
    assert cfg.router.priority[0] == "AERIAL" and cfg.router.kickoff_role == "AERIAL" and cfg.obs_delay_ticks == 0


# ---------------------------------------------------------------- rolls

def roll(mmr, seed, playlist=10, avoid=()):
    return roll_match(playlist, mmr, ARCH, ARENAS, NAMES, random.Random(seed), ladder=LADDER, bot_range=BOT_RANGE,
                      start_mmr=START, avoid=avoid)


TIER_SIZE = {t: sum(a["tier"] == t for a in ARCH["archetypes"]) for t in TIERS}


@pytest.mark.parametrize("mmr", [150, 230, 420, 700, 1000, 1180, 1240])
def test_1v1_never_repeats_last_archetype_when_pool_allows(mmr):
    last = roll(mmr, 0)["opponents"][0]["archetype"]
    repeats = 0
    for seed in range(1, 150):
        m = roll(mmr, seed, avoid=(last,))
        got = m["opponents"][0]["archetype"]
        if got == last:
            repeats += 1      # allowed only when the sampled tier has a single archetype (B1, B2: A01, A02)
            assert m["bot_range_1v1"] and TIER_SIZE[m["bot_range_1v1"]["bot_tier"]] == 1, (mmr, seed, got)
        last = got
    assert repeats == 0 or mmr < 200       # 150: player B2 -> bot tiers B1/B2 only (one archetype each)


def test_1v1_single_archetype_pool_may_repeat():
    """B1 has one archetype (A01): avoiding it must not empty the pool."""
    got = {roll(100, s, avoid=("A01",))["opponents"][0]["archetype"] for s in range(30)}
    assert "A01" in got


def test_1v1_ladder_steps_ignore_avoid():
    a = roll(1410, 0)["opponents"][0]["archetype"]
    assert a.startswith("L") and roll(1410, 1, avoid=(a,))["opponents"][0]["archetype"] == a


@pytest.mark.parametrize("mmr", [300, 700, 1100, 1500, 2100])
def test_2v2_never_duplicates_archetypes(mmr):
    for seed in range(100):
        m = roll(mmr, seed, playlist=11)
        ids = [p["archetype"] for p in m["opponents"] + m["teammates"]]
        assert len(ids) == len(set(ids)) == 3


def test_previous_1v1_archetypes(tmp_path):
    f = tmp_path / "m.json"
    assert previous_1v1_archetypes(f) == ()
    f.write_text(json.dumps({"mode": "1v1", "opponents": [{"archetype": "A12"}]}))
    assert previous_1v1_archetypes(f) == ("A12",)
    f.write_text(json.dumps({"mode": "2v2", "opponents": [{"archetype": "A12"}]}))
    assert previous_1v1_archetypes(f) == ()
    f.write_text("{bad")
    assert previous_1v1_archetypes(f) == ()


def test_a37_a39_calibration_overrides_are_1v1_only():
    """user 2026-12-09 'raise A37/A39': narrower Necto triggers + BASE kickoffs in 1v1 only (2v2 got worse with them)."""
    for aid in ("A37", "A39"):
        a = next(x for x in ARCH["archetypes"] if x["id"] == aid)
        one = mux_config_from_tuning(a["tuning"], aid, "C3", settings={}, mode="1v1").router
        two = mux_config_from_tuning(a["tuning"], aid, "C3", settings={}, mode="2v2").router
        assert one.kickoff_role is None and two.kickoff_role is not None
        assert one != two and two == apply_rank_rotation(   # rank defense depth/mistakes are applied on top (2026-12-13)
            RouterConfig.from_tuning({k: v for k, v in a["tuning"].items() if k != "router_1v1"}), "C3", "2v2")
