"""config/install_manifest.json covers every bot the ranked mode can start, and no banned v4 bot."""
import json
import re
from pathlib import Path

from installer import core

ROOT = Path(__file__).resolve().parents[1]
ld = lambda f: json.loads((ROOT / "config" / f).read_text(encoding="utf-8"))
MAN = ld("install_manifest.json")


def test_every_mapped_bot_is_in_the_manifest():
    tomls = {t for b in MAN["bots"] for t in b["tomls"]}
    mapping = ld("archetype_bots.json")["archetypes"]
    for aid, a in mapping.items():
        for k in a["children"] + a["children_2v2"]:
            rel = Path(k["bot_toml"]).resolve().relative_to(core.WORKSPACE.resolve()).as_posix()
            assert rel in tomls, (aid, rel)


def test_every_ladder_step_is_covered():
    mapping = ld("archetype_bots.json")["archetypes"]
    used = {a for b in MAN["bots"] for a in b["used_by"]}
    for s in ld("ssl_plus_ladder.json")["steps"]:
        assert s["id"] in mapping and s["id"] in used, s["id"]


def test_no_banned_v4_bot():
    banned = set(MAN["banned"])
    assert banned and all(b.startswith("v4_") for b in banned)
    assert not any(b["id"] in banned or b["id"].startswith("v4_") for b in MAN["bots"])
    assert not any("v4bots" in t or "v4_" in t for b in MAN["bots"] for t in b["tomls"])


def test_sources_have_url_and_sha256():
    for k, s in MAN["sources"].items():
        assert s["url"].startswith("https://github.com/"), k
        assert re.fullmatch(r"[0-9a-f]{64}", s["sha256"]), k
    assert MAN["in_house"][0]["toml"] == "rl-local-ranked/meta_agent/bot.toml"


def test_manifest_is_up_to_date():
    import sys
    sys.path.insert(0, str(ROOT / "scripts"))
    import gen_install_manifest as g
    assert g.build(ld("archetype_bots.json"), ld("bench_bots.json")) == MAN   # regenerate: python scripts/gen_install_manifest.py


def test_verify_bots_reports_missing(tmp_path):
    m = {"bots": [{"id": "X", "tomls": ["botpack/X/bot.toml"], "exes": ["botpack/X/x.exe"]}],
         "runtimes": [{"id": "torch-archive", "folder": "botpack/torch-archive"}], "banned": ["v4_A"]}
    v = core.verify_bots(m, tmp_path)
    assert not v["ok"] and v["missing"] == ["X"] and v["runtimes_missing"] == ["torch-archive"]
    (tmp_path / "botpack" / "X").mkdir(parents=True)
    (tmp_path / "botpack" / "X" / "bot.toml").write_text("x"); (tmp_path / "botpack" / "X" / "x.exe").write_text("x")
    (tmp_path / "botpack" / "torch-archive").mkdir()
    assert core.verify_bots(m, tmp_path)["ok"]
