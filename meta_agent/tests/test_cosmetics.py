"""user 2026-12-11: bot car presets (Octane hitbox), rank banners, ranked / tournament titles."""
import collections
import json
import random
import re
from pathlib import Path

import pytest

from meta_agent.cosmetics import TIERS, Cosmetics, family, random_prob, render_loadout_toml

ROOT = Path(__file__).resolve().parents[2]
CFG = json.loads((ROOT / "config" / "cosmetics.json").read_text(encoding="utf-8"))
COS = Cosmetics(CFG)


def counts(tier, n=6000, what="loadout", key="preset"):
    rng = random.Random(7)
    return collections.Counter(COS.roll(tier, "orange", rng)[what][key] for _ in range(n))


def test_every_listed_item_id_exists_in_the_game_item_table():
    ids = {slot: {r["id"] for r in rows} for slot, rows in COS.items.items()}
    assert set(CFG["octane_hitbox_bodies"]["ids"]) <= ids["Body"]
    pro = CFG["pro"]
    assert set(pro["body"].values()) <= ids["Body"]
    assert set(pro["wheels"]) <= ids["Wheels"] and set(pro["boosts"]) <= ids["Boost"]
    decals = {d for v in pro["decals"].values() for d in v} - {0}
    assert decals <= ids["Skin"]
    banners = {b for g in ("pre_f2p", "f2p") for v in CFG["banners"][g].values() for b in v}
    assert banners <= ids["PlayerBanner"]


def test_preset_split_random_20_then_falls_from_plat_3():
    assert random_prob("P2", CFG["presets"]) == 0.20 and random_prob("G1", CFG["presets"]) == 0.20
    falling = [random_prob(t, CFG["presets"]) for t in TIERS[TIERS.index("P2"):]]
    assert all(b < a for a, b in zip(falling, falling[1:])) and falling[-1] == pytest.approx(0.05)
    c = counts("G1")
    assert 0.17 < c["random"] / 6000 < 0.23
    assert 0.27 < c["pro_octane"] / 6000 < 0.33 and 0.47 < c["pro_fennec"] / 6000 < 0.53


def test_pro_presets_are_clean():
    rng = random.Random(3)
    for _ in range(500):
        lo = COS._pro_car(rng.choice(["octane", "fennec"]), "blue", rng)
        assert lo["car_id"] in (23, 4284)
        assert lo["hat_id"] == 0 and lo["antenna_id"] == 0 and lo["trails_id"] == 0
        assert lo["custom_color_id"] in (0, 75, 90, 98, 99, 100)


def test_random_preset_always_has_an_octane_hitbox_body():
    rng = random.Random(4)
    assert all(COS._random_car("orange", rng)["car_id"] in CFG["octane_hitbox_bodies"]["ids"] for _ in range(500))


@pytest.mark.parametrize("tier", ["B2", "G3", "D1", "C3", "GC2", "SSL"])
def test_rank_banners_half_of_the_time_and_match_the_rank(tier):
    rng = random.Random(9)
    fam = family(tier)
    kinds = collections.Counter()
    for _ in range(4000):
        b = COS.banner(tier, rng)
        kinds[b["kind"]] += 1
        if b["kind"] != "random":
            assert b["banner_id"] in CFG["banners"][b["kind"]][fam]
    assert 0.46 < (kinds["f2p"] + kinds["pre_f2p"]) / 4000 < 0.54
    if fam != "SupersonicLegend":
        assert 0.70 < kinds["f2p"] / (kinds["f2p"] + kinds["pre_f2p"]) < 0.80


@pytest.mark.parametrize("tier", ["B1", "S3", "G2", "P1", "D3"])
def test_titles_below_champ_are_rank_tournament_winners(tier):
    rng = random.Random(2)
    word = family(tier)
    kinds = collections.Counter()
    for _ in range(3000):
        t = COS.title(tier, rng)
        kinds[t["kind"]] += 1
        if t["kind"] == "tournament":
            m = re.match(r"S(\d+) \{(\w+)\} Tournament Winner", t["text"])
            assert m and m.group(2) == word and 1 <= int(m.group(1)) <= 23
        else:
            assert t["kind"] == "random" and "Tournament" not in t["text"]
    assert kinds["gc"] == 0 and 0.72 < kinds["tournament"] / 3000 < 0.78


def test_gc_title_chance_rises_from_champ():
    share = []
    for tier in ("C1", "C2", "C3", "GC1", "GC2", "GC3"):
        rng = random.Random(11)
        n = sum(COS.title(tier, rng)["kind"] == "gc" for _ in range(8000))
        share.append(n / 8000)
    assert share[0] == 0 and all(b > a for a, b in zip(share, share[1:]))
    assert share[-1] == pytest.approx(0.75 * 0.15, abs=0.015)


def test_loadout_file_parses_in_rlbot(tmp_path):
    from rlbot.config import load_player_loadout
    lo = COS._pro_car("fennec", "orange", random.Random(1))
    f = tmp_path / "lo.toml"
    f.write_text(render_loadout_toml(lo), encoding="utf-8")
    for team in (0, 1):
        got = load_player_loadout(f, team)
        assert got.car_id == 4284 and got.wheels_id == lo["wheels_id"]
        assert got.loadout_paint.car_paint_id == lo["paint"]["car_paint_id"]


def test_pro_presets_have_a_goal_explosion():
    for kind in ("octane", "fennec"):
        lo = COS._pro_car(kind, "blue", random.Random(3))
        assert lo["goal_explosion_id"] in CFG["pro"]["explosions"]
