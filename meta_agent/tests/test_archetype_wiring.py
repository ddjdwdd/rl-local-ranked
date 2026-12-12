import json
from pathlib import Path

from meta_agent.meta_bot import resolve_roster
from meta_agent.roster import pick_for_bot
from meta_agent.router import Role

ROOT = Path(__file__).resolve().parents[2]
MAPPING = json.loads((ROOT / "config" / "archetype_bots.json").read_text(encoding="utf-8"))
ARCH = json.loads((ROOT / "config" / "archetypes.json").read_text(encoding="utf-8"))["archetypes"]


def test_every_archetype_mapped_with_1_to_3_existing_children():
    ladder = json.loads((ROOT / "config" / "ssl_plus_ladder.json").read_text(encoding="utf-8"))["steps"]
    assert set(MAPPING["archetypes"]) == {a["id"] for a in ARCH} | {s["id"] for s in ladder}   # + SSL+ ladder steps
    for aid, a in MAPPING["archetypes"].items():
        kids = a["children"]
        assert 1 <= len(kids) <= 3, aid
        assert kids[0]["role"] == "BASE"
        assert len({k["role"] for k in kids}) == len(kids), aid
        for k in kids:
            assert Path(k["bot_toml"]).is_file(), k


def test_base_kilobyte_skill_equals_tier_index():
    # user 2026-12-12: +1 skill everywhere (HARDER). Kilobyte plays one sub-rank above its label (user, 2026-12-08): shift only at P3+ (tier T -> --skill T-1), none below
    assert MAPPING["archetypes"]["A01"]["children"][0]["args"] == ["--skill", "2", "--no-ui"]
    assert MAPPING["archetypes"]["A16"]["children"][0]["args"] == ["--skill", "11", "--no-ui"]
    assert MAPPING["archetypes"]["A50"]["children"][0]["args"] == ["--skill", "22", "--no-ui"]


def test_pick_for_bot_by_name_else_first_opponent():
    m = {"opponents": [{"name": "X", "archetype": "A01"}], "teammates": [{"name": "Y", "archetype": "A02"}]}
    assert pick_for_bot(m, "Y")["archetype"] == "A02"
    assert pick_for_bot(m, "Z")["archetype"] == "A01"


def test_resolve_roster_lazy_children_only(tmp_path, monkeypatch):
    monkeypatch.delenv("META_ROSTER", raising=False)
    mp = tmp_path / "m.json"
    mp.write_text(json.dumps({"opponents": [{"name": "Bob", "archetype": "A40", "tuning": {}}], "teammates": []}))
    roster, pick = resolve_roster("Bob", mp)
    assert pick["archetype"] == "A40"
    assert set(roster) == {Role[c["role"]] for c in MAPPING["archetypes"]["A40"]["children"]}
    assert any("--skill" in s.command for s in roster.values())


def test_resolve_roster_falls_back_to_phase1(tmp_path, monkeypatch):
    monkeypatch.delenv("META_ROSTER", raising=False)
    roster, pick = resolve_roster("Bob", tmp_path / "missing.json")
    assert pick is None and set(roster) == {Role.BASE, Role.GROUND, Role.AERIAL, Role.DEFENSE}


def test_2v2_children_capped_at_2_and_no_undocumented_2v2_bots():
    for aid, a in MAPPING["archetypes"].items():
        kids = a["children_2v2"]
        assert 1 <= len(kids) <= 2 and kids[0]["role"] == "BASE", aid
        assert all(k["bot"] != "ChronosV2" for k in kids), aid       # ChronosV2 2v2 support undocumented


def test_resolve_roster_2v2_uses_children_2v2(tmp_path, monkeypatch):
    monkeypatch.delenv("META_ROSTER", raising=False)
    mp = tmp_path / "m.json"
    picks = [{"name": n, "archetype": "A40", "tuning": {}} for n in ("O1", "O2")]
    mp.write_text(json.dumps({"mode": "2v2", "opponents": picks, "teammates": [{"name": "T", "archetype": "A01", "tuning": {}}]}))
    r_opp, p_opp = resolve_roster("O2", mp)
    r_mate, p_mate = resolve_roster("T", mp)
    assert p_opp["name"] == "O2" and set(r_opp) == {Role[c["role"]] for c in MAPPING["archetypes"]["A40"]["children_2v2"]}
    assert p_mate["archetype"] == "A01" and set(r_mate) == {Role.BASE}


def test_forced_ladder_id_uses_ladder_tuning(monkeypatch):
    monkeypatch.setenv("META_ARCHETYPE", "L05")
    monkeypatch.setenv("META_MODE", "2v2")
    roster, pick = resolve_roster("X")
    ladder = json.loads((ROOT / "config" / "ssl_plus_ladder.json").read_text(encoding="utf-8"))
    assert pick == {"archetype": "L05", "tuning": ladder["tuning"], "tier": "SSL"} and set(roster) == {Role.BASE}


def test_scripted_bots_only_at_s2_and_below():
    """user 2026-12-08: scripted (hand-coded) bots, i.e. Party Cannon V2 (RedUtils), never above S2."""
    order = ["B1", "B2", "B3", "S1", "S2"]
    for aid, a in MAPPING["archetypes"].items():
        for k in a["children"] + a["children_2v2"]:
            if "PartyCannon" in k["bot_toml"]:
                assert a["tier"] in order, (aid, a["tier"])
