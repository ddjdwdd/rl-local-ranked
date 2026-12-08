"""Installer helpers: plugins.cfg, profile, uninstall, archive extraction. Nothing here touches the real BakkesMod folder."""
import io
import json
import re
import tarfile
from pathlib import Path

import pytest

from installer import core, setup

ROOT = Path(__file__).resolve().parents[1]


def test_plugin_line_added_once_and_backup_once(tmp_path):
    cfg, bak = tmp_path / "cfg" / "plugins.cfg", tmp_path / "backups"
    cfg.parent.mkdir(); cfg.write_text("plugin load rconplugin\nplugin load sessionplugin\n")
    assert core.ensure_plugin_line(cfg, bak) == "added"
    assert core.ensure_plugin_line(cfg, bak) == "present"
    lines = cfg.read_text().splitlines()
    assert lines == ["plugin load rconplugin", "plugin load sessionplugin", "plugin load localrankedplugin"]
    assert (bak / "plugins.cfg.pre_install").read_text() == "plugin load rconplugin\nplugin load sessionplugin\n"


def test_plugin_line_dedupe_keeps_first_and_original_backup(tmp_path):
    cfg, bak = tmp_path / "plugins.cfg", tmp_path / "b"
    bak.mkdir(); (bak / "plugins.cfg.pre_install").write_text("ORIGINAL")
    cfg.write_text("plugin load a\nplugin load localrankedplugin\nPLUGIN LOAD LocalRankedPlugin \nplugin load b\n")
    assert core.ensure_plugin_line(cfg, bak) == "deduped"
    assert cfg.read_text().splitlines() == ["plugin load a", "plugin load localrankedplugin", "plugin load b"]
    assert (bak / "plugins.cfg.pre_install").read_text() == "ORIGINAL"     # first backup never overwritten


def test_missing_cfg_is_created(tmp_path):
    cfg = tmp_path / "cfg" / "plugins.cfg"
    assert core.ensure_plugin_line(cfg, tmp_path / "b") == "added"
    assert cfg.read_text() == "plugin load localrankedplugin\n"


def test_remove_plugin_line(tmp_path):
    cfg, bak = tmp_path / "plugins.cfg", tmp_path / "b"
    cfg.write_text("plugin load a\nplugin load localrankedplugin\nplugin load localrankedplugin\n")
    assert core.remove_plugin_line(cfg, bak) == 2
    assert cfg.read_text() == "plugin load a\n"
    assert len(list(bak.glob("plugins.cfg.pre_uninstall.*"))) == 1
    assert core.remove_plugin_line(cfg, bak) == 0


def test_profile_created_at_600_and_never_overwritten(tmp_path):
    p = tmp_path / "data" / "player_profile.json"
    assert core.init_profile_if_missing(p, ROOT)
    d = json.loads(p.read_text())
    assert d["1v1"]["mmr"] == 600 and d["2v2"]["mmr"] == 600 and d["1v1"]["placement"] == 0
    assert (d["1v1"]["tier"], d["1v1"]["division"]) == core.plain_rank(core.thresholds(ROOT)[10], 600)
    p.write_text(p.read_text().replace('"mmr":600.000', '"mmr":777.000', 1))
    assert not core.init_profile_if_missing(p, ROOT)
    assert json.loads(p.read_text())["1v1"]["mmr"] == 777


def test_profile_format_matches_plugin_saveprofile():
    real = '{"version":1,"1v1":{"mmr":738.260,"sigma":4.250,"placement":7,"wins":6,"losses":1,"peak_mmr":755.782,"peak_tier":11,"tier":10,"division":3},"2v2":{"mmr":547.088,"sigma":6.583,"placement":3,"wins":1,"losses":2,"peak_mmr":600.000,"peak_tier":0,"tier":7,"division":0}}'
    assert core.dump_profile(json.loads(real)) == real


def test_plain_rank_tables_match_plugin_header():
    h = (ROOT / "plugin" / "MmrTables.h").read_text()
    for pl, name in ((10, "kStart1v1"), (11, "kStart2v2")):
        nums = [float(x) for x in re.search(name + r"\[22\] = \{([^}]*)\}", h).group(1).split(",")]
        assert nums == core.thresholds(ROOT)[pl]
    s = core.thresholds(ROOT)[10]
    assert core.plain_rank(s, 738.26) == (10, 3) and core.plain_rank(s, 1342) == (21, 0) and core.plain_rank(s, 50) == (0, 0)


def test_extract_selected_only_needed_bots(tmp_path):
    arc = tmp_path / "pack.tar.xz"
    with tarfile.open(arc, "w:xz") as t:
        for name in ("bob_build_x86_64-windows/Kira/bot.toml", "bob_build_x86_64-windows/Kira/x86_64-pc-windows-msvc/GGLBot.exe",
                     "bob_build_x86_64-windows/Other/bot.toml", "evil.txt"):
            data = b"x"; info = tarfile.TarInfo(name); info.size = len(data); t.addfile(info, io.BytesIO(data))
    got = core.extract_selected(arc, tmp_path / "botpack", "bob_build_x86_64-windows/", {"Kira"})
    assert got == ["Kira"]
    assert (tmp_path / "botpack" / "Kira" / "x86_64-pc-windows-msvc" / "GGLBot.exe").exists()
    assert not (tmp_path / "botpack" / "Other").exists() and not (tmp_path / "botpack" / "evil.txt").exists()


def test_download_checks_sha256(tmp_path, monkeypatch):
    src = tmp_path / "src.bin"; src.write_bytes(b"hello")
    url = src.as_uri()
    good = core.sha256_file(src)
    out = core.download(url, tmp_path / "out.bin", good)
    assert out.read_bytes() == b"hello"
    with pytest.raises(RuntimeError):
        core.download(url, tmp_path / "bad.bin", "0" * 64)
    assert not (tmp_path / "bad.bin").exists() and not (tmp_path / "bad.bin.part").exists()


def test_uninstall_keeps_data_and_removes_dll_cfg_shortcut(tmp_path, monkeypatch):
    bm = tmp_path / "bakkesmod"; (bm / "plugins").mkdir(parents=True); (bm / "cfg").mkdir()
    (bm / "plugins" / core.DLL_NAME).write_bytes(b"dll")
    (bm / "cfg" / "plugins.cfg").write_text("plugin load a\nplugin load localrankedplugin\n")
    desk = tmp_path / "desk"; desk.mkdir(); (desk / core.SHORTCUT_NAME).write_text("lnk")
    root = tmp_path / "root"; (root / "data").mkdir(parents=True); (root / "data" / "player_profile.json").write_text("{}")
    monkeypatch.setattr(core, "bakkesmod_data_dir", lambda: bm)
    monkeypatch.setattr(core, "desktop_dir", lambda: desk)
    monkeypatch.setattr(core, "rl_mode", lambda: None)
    monkeypatch.setattr(setup, "ROOT", root); monkeypatch.setattr(setup, "BACKUPS", root / "backups")
    monkeypatch.setattr(setup, "LOG", tmp_path / "install.log")
    assert setup.uninstall(purge=False) == 0
    assert not (bm / "plugins" / core.DLL_NAME).exists()
    assert (bm / "cfg" / "plugins.cfg").read_text() == "plugin load a\n"
    assert not (desk / core.SHORTCUT_NAME).exists()
    assert (root / "data" / "player_profile.json").exists()
    assert setup.uninstall(purge=True) == 0
    assert not any((root / "data").iterdir()) and list((root / "backups").glob("data_purged_*.zip"))


def test_uninstall_refuses_dll_while_rl_runs(tmp_path, monkeypatch):
    bm = tmp_path / "bm"; (bm / "plugins").mkdir(parents=True); (bm / "plugins" / core.DLL_NAME).write_bytes(b"x")
    monkeypatch.setattr(core, "bakkesmod_data_dir", lambda: bm)
    monkeypatch.setattr(core, "desktop_dir", lambda: tmp_path)
    monkeypatch.setattr(core, "rl_mode", lambda: "rlbot")
    monkeypatch.setattr(setup, "LOG", tmp_path / "install.log")
    assert setup.uninstall(purge=False) == 2 and (bm / "plugins" / core.DLL_NAME).exists()


def test_deploy_dll_idempotent_and_blocked_while_rl_runs(tmp_path, monkeypatch):
    build = tmp_path / "build.dll"; build.write_bytes(b"v1")
    bm = tmp_path / "bm"; (bm / "plugins").mkdir(parents=True)
    monkeypatch.setattr(core, "rl_mode", lambda: None)
    assert core.deploy_dll(build, bm) == "installed"
    assert core.deploy_dll(build, bm) == "current"
    build.write_bytes(b"v2")
    monkeypatch.setattr(core, "rl_mode", lambda: "rlbot")
    with pytest.raises(RuntimeError):
        core.deploy_dll(build, bm)
    monkeypatch.setattr(core, "rl_mode", lambda: None)
    assert core.deploy_dll(build, bm) == "updated" and (bm / "plugins" / core.DLL_NAME).read_bytes() == b"v2"


def test_detect_rocket_league_epic_and_steam(tmp_path):
    man = tmp_path / "man"; man.mkdir()
    (man / "a.item").write_text(json.dumps({"DisplayName": "Fortnite", "InstallLocation": "X"}))
    (man / "b.item").write_text(json.dumps({"DisplayName": "Rocket League®", "InstallLocation": str(tmp_path / "rl")}))
    r = core.detect_rocket_league(str(man), steam_root=str(tmp_path / "nosteam"))
    assert r["store"] == "epic" and r["path"] == str(tmp_path / "rl") and r["exe_exists"] is False
    steam = tmp_path / "steam"; (steam / "steamapps").mkdir(parents=True)
    (steam / "steamapps" / "appmanifest_252950.acf").write_text('"AppState"\n{\n "installdir" "rocketleague"\n}\n')
    r = core.detect_rocket_league(str(tmp_path / "noepic"), steam_root=str(steam))
    assert r["store"] == "steam" and r["path"].endswith("rocketleague")
