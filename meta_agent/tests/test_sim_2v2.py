"""2v2 headless wiring: forced archetype + META_MODE, and a 4-car SimMatch lineup (no bot processes are started)."""
import json
import sys
from pathlib import Path

from meta_agent.meta_bot import resolve_roster
from meta_agent.router import Role

ROOT = Path(__file__).resolve().parents[2]
MAPPING = json.loads((ROOT / "config" / "archetype_bots.json").read_text(encoding="utf-8"))
META_TOML = str(ROOT / "meta_agent" / "bot.toml")


def test_forced_archetype_uses_children_2v2_in_2v2_mode(monkeypatch):
    monkeypatch.setenv("META_ARCHETYPE", "A32")
    monkeypatch.setenv("META_MODE", "2v2")
    roster, pick = resolve_roster("any")
    assert pick["archetype"] == "A32"
    assert set(roster) == {Role[c["role"]] for c in MAPPING["archetypes"]["A32"]["children_2v2"]}


def test_forced_archetype_defaults_to_1v1_children(monkeypatch):
    monkeypatch.setenv("META_ARCHETYPE", "A32")
    monkeypatch.delenv("META_MODE", raising=False)
    roster, _ = resolve_roster("any")
    assert set(roster) == {Role[c["role"]] for c in MAPPING["archetypes"]["A32"]["children"]}


def test_sim_match_builds_2v2_lineup_with_per_bot_env(tmp_path):
    sys.path.insert(0, str(ROOT / "scripts"))
    from sim_match import SimMatch
    envs = [{"META_ARCHETYPE": a} for a in ("A12", "A13", "A14", "A15")]
    m = SimMatch([META_TOML, META_TOML], [META_TOML, META_TOML], seconds=1, log_dir=tmp_path, bot_env=envs)
    assert [b.team for b in m.bots] == [0, 0, 1, 1]
    assert [b.index for b in m.bots] == [0, 1, 2, 3]
    assert len({b.player_id for b in m.bots}) == 4
    assert [b.extra_env["META_ARCHETYPE"] for b in m.bots] == ["A12", "A13", "A14", "A15"]
    assert len(m.cars) == 4 and len(m.touches) == 4
    assert [int(c.team) for c in m.cars] == [0, 0, 1, 1]
    assert m.match_config().player_configurations[3].team == 1


def test_sim_match_1v1_call_unchanged(tmp_path):
    sys.path.insert(0, str(ROOT / "scripts"))
    from sim_match import SimMatch
    m = SimMatch(META_TOML, META_TOML, seconds=1, log_dir=tmp_path)
    assert [b.team for b in m.bots] == [0, 1] and len(m.cars) == 2
