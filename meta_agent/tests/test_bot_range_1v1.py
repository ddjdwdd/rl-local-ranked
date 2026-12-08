"""Division-aware 1v1 bot rank range (config/bot_range_1v1.json, Gemini spec 2026-12-08)."""
import json
import random
from pathlib import Path

import pytest

from meta_agent.roll_match import TIERS, bot_range_1v1, player_rank, roll_match

ROOT = Path(__file__).resolve().parents[2]
ld = lambda f: json.loads((ROOT / "config" / f).read_text(encoding="utf-8"))
ARCH, ARENAS, NAMES, LADDER = ld("archetypes.json"), ld("arenas.json"), ld("player_names.json"), ld("ssl_plus_ladder.json")
CFG = ld("bot_range_1v1.json")
START = ld("mmr_thresholds.json")["playlists"]["1v1"]["start_mmr"]
START2 = ld("mmr_thresholds.json")["playlists"]["2v2"]["start_mmr"]
MAPPING = ld("archetype_bots.json")["archetypes"]
TIER_OF = {a["id"]: a["tier"] for a in ARCH["archetypes"]}


def div_mmr(tier, div):
    """An MMR in the middle of the given 1v1 division (1..4) of a tier below SSL."""
    i = TIERS.index(tier)
    s0, s1 = START[tier], START[TIERS[i + 1]]
    q = (s1 - s0) / 4.0
    return s0 + q * (div - 1) + q / 2


def roll(mmr, seed=0, playlist=10, cfg=CFG):
    return roll_match(playlist, mmr, ARCH, ARENAS, NAMES, random.Random(seed), ladder=LADDER, bot_range=cfg,
                      start_mmr=START)


def bot_tiers(mmr, n=300):
    return {TIER_OF[roll(mmr, seed)["opponents"][0]["archetype"]] for seed in range(n)}


def test_player_rank_matches_plugin_plain_rank():
    assert player_rank(560, START) == (8, 1) and player_rank(574.9, START) == (8, 1) and player_rank(575, START) == (8, 2)
    assert player_rank(619.9, START) == (8, 4) and player_rank(620, START) == (9, 1)
    assert player_rank(50, START) == (0, 1) and player_rank(1342, START) == (21, 1) and player_rank(1380, START) == (21, 1)


@pytest.mark.parametrize("tier", TIERS)
def test_windows_rise_and_shrink_from_div1_to_div4(tier):
    if tier == "SSL":
        return   # SSL has no divisions (floor only): always Div 1
    w = [bot_range_1v1(div_mmr(tier, d), CFG, START) for d in (1, 2, 3, 4)]
    assert [x[1] for x in w] == [1, 2, 3, 4]
    lo, hi = [x[2] for x in w], [x[3] for x in w]
    width = [b - a for a, b in zip(lo, hi)]
    assert all(a < b for a, b in zip(lo, lo[1:])), lo
    assert all(a < b for a, b in zip(hi, hi[1:])), hi
    assert all(a > b for a, b in zip(width, width[1:])), width


def test_spot_g3():
    t, d, lo, hi = bot_range_1v1(div_mmr("G3", 1), CFG, START)
    assert (t, d) == (8, 1) and lo == pytest.approx(8.50) and hi == pytest.approx(9.4375)
    assert bot_tiers(div_mmr("G3", 1)) == {"G3", "P1"}
    t, d, lo, hi = bot_range_1v1(div_mmr("G3", 4), CFG, START)
    assert lo == pytest.approx(9.50) and hi == pytest.approx(9.75)
    assert bot_tiers(div_mmr("G3", 4)) == {"P1"}


def test_spot_p3_div4_is_c1_and_d1_div1_is_high_c1_to_mid_c2():
    assert bot_tiers(div_mmr("P3", 4)) == {"C1"}
    _, _, lo, hi = bot_range_1v1(div_mmr("D1", 1), CFG, START)
    assert lo == pytest.approx(15.75) and hi == pytest.approx(16.5)
    assert bot_tiers(div_mmr("D1", 1)) == {"C1", "C2"}


@pytest.mark.parametrize("mmr", [1175, 1224, 1284, 1342, 1381])
def test_gc1_to_ssl_below_ladder_roll_ssl_archetypes(mmr):
    ids = {roll(mmr, seed)["opponents"][0]["archetype"] for seed in range(200)}
    assert ids <= {"A47", "A48", "A49", "A50"} and len(ids) == 4


def test_ladder_zone_unchanged_from_1382():
    for s in LADDER["steps"]:
        if not s["ssl_plus"]:
            continue
        for seed in range(5):
            m = roll(s["mmr_1v1"], seed)
            assert m["opponents"][0]["archetype"] == s["id"] and m["bot_range_1v1"] is None
    for seed in range(5):
        a = roll(1382, seed); b = roll(1382, seed, cfg=None)
        a.pop("created"); b.pop("created")
        assert a == b   # same roll as without the shift (Fury zone)
    seen = {roll(1382, seed)["opponents"][0]["archetype"] for seed in range(200)}
    assert "L01" in seen


@pytest.mark.parametrize("mmr", [100, 333, div_mmr("G3", 1), div_mmr("P3", 4), 1000, 1300])
def test_opponent_mmr_anchored_to_player(mmr):
    spread = ld("mmr_thresholds.json")["math"]["opponent_spread_mmr"]
    for seed in range(50):
        assert abs(roll(mmr, seed)["opponents"][0]["mmr"] - mmr) <= spread


def test_metadata_logged():
    m = roll(div_mmr("G3", 1), 3)
    info = m["bot_range_1v1"]
    assert info["player_tier"] == "G3" and info["player_division"] == 1
    assert info["bot_range"] == [pytest.approx(8.5), pytest.approx(9.4375)]
    assert 8.5 <= info["sampled_bot_skill"] <= 9.4375
    assert info["bot_tier"] == TIERS[int(info["sampled_bot_skill"])] == m["opponents"][0]["tier"]


def test_2v2_unshifted():
    for seed in range(30):
        a = roll(div_mmr("G3", 4), seed, playlist=11); b = roll(div_mmr("G3", 4), seed, playlist=11, cfg=None)
        a.pop("created"); b.pop("created")
        assert a == b and a["bot_range_1v1"] is None


def test_disabled_unshifted():
    off = dict(CFG, enabled=False)
    for seed in range(30):
        a = roll(div_mmr("P3", 4), seed, cfg=off); b = roll(div_mmr("P3", 4), seed, cfg=None)
        a.pop("created"); b.pop("created")
        assert a == b and a["bot_range_1v1"] is None
    assert all(TIER_OF[roll(div_mmr("P3", 4), s, cfg=off)["opponents"][0]["archetype"]] != "C1" for s in range(100))


def test_every_reachable_tier_has_1v1_archetypes():
    reach = set()
    for tier in TIERS:
        divs = (1,) if tier == "SSL" else (1, 2, 3, 4)
        for d in divs:
            mmr = START["SSL"] if tier == "SSL" else div_mmr(tier, d)
            _, _, lo, hi = bot_range_1v1(mmr, CFG, START)
            reach |= set(range(int(lo), int(hi) + 1))
    assert reach == set(range(22))
    for t in reach:
        pool = [a["id"] for a in ARCH["archetypes"] if a["tier"] == TIERS[t]]
        assert pool, TIERS[t]
        for aid in pool:
            assert 1 <= len(MAPPING[aid]["children"]) <= 3, aid
