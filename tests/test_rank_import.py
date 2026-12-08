"""Rank import: local log parser (format UNVERIFIED -> synthetic lines), TRN text parser (layout verified), backups."""
import json
import os
import time
from pathlib import Path

import pytest

from installer import core
from launcher import rank_import as ri

ROOT = Path(__file__).resolve().parents[1]
PATS = [p["regex"] for p in json.loads((ROOT / "config" / "rank_import.json").read_text(encoding="utf-8"))["log_patterns"]]


def _log(path, lines, mtime):
    path.write_text("\n".join(lines), encoding="utf-8")
    os.utime(path, (mtime, mtime))
    return path


def test_mu_conversion():
    assert ri.mu_to_mmr(25.0) == 600.0 and ri.mu_to_mmr(62.1) == pytest.approx(1342.0)


def test_newest_file_and_last_line_win(tmp_path):
    old = _log(tmp_path / "Launch-backup-1.log", ["x PlaylistId=(10) Mu=(30.0)", "x PlaylistId=(11) Mu=(40.0)"], 1000)
    new = _log(tmp_path / "Launch.log", ["[0001.00] noise", "y PlaylistId=(10) Mu=(31.0)", "y PlaylistId=(10) Mu=(32.5)"], 2000)
    r = ri.scan_logs([new, old], PATS)
    assert r["values"][10]["mmr"] == 750.0 and "Launch.log" in r["values"][10]["source"]   # 32.5*20+100
    assert r["values"][11]["mmr"] == 900.0                                                  # only in the older file
    assert r["files_scanned"] == 2 and not r["errors"]


def test_mmr_pattern_and_other_playlists_ignored(tmp_path):
    f = _log(tmp_path / "Launch.log", ["PlaylistID=13 MMR=999", "Playlist=11 MMR=1234.5"], 1)
    r = ri.scan_logs([f], PATS)
    assert 13 not in r["values"] and r["values"][11]["mmr"] == 1234.5


def test_missing_corrupt_and_empty_logs(tmp_path):
    bad = tmp_path / "Launch.log"; bad.write_bytes(b"\x00\xff\xfe garbage \x80\x81 PlaylistId=(10) Mu=(abc)")
    r = ri.scan_logs([tmp_path / "missing.log", bad], PATS)
    assert r["values"] == {} and len(r["errors"]) == 1 and r["files_scanned"] == 1
    assert ri.scan_logs([], PATS)["values"] == {}


def test_real_offline_log_line_has_no_rating(tmp_path):
    # the only playlist line seen in this PC's logs (2026-12-08): no rating in it
    f = _log(tmp_path / "Launch.log", ["[0010.00] Online: TryToPlayOnlineWithAntiCheat ControllerID=(-1) PlaylistId=(10)"], 1)
    assert ri.scan_logs([f], PATS)["values"] == {}


def test_cache_newer_than_log_wins(tmp_path):
    f = _log(tmp_path / "Launch.log", ["PlaylistId=(10) Mu=(30)"], 1000)
    cache = tmp_path / "online_mmr_cache.json"
    cache.write_text(json.dumps({"10": {"mmr": 1111, "ts": 5000, "source": "test"}, "11": {"mu": 50, "ts": 10}}))
    r = ri.scan_logs([f], PATS, cache)
    assert r["values"][10]["mmr"] == 1111 and r["values"][11]["mmr"] == 1100
    cache.write_text("{not json")
    assert ri.scan_logs([f], PATS, cache)["errors"]


TRN = """RATINGS
ALL-TIME BEST
Ranked Doubles 2v2
2,446
RANKED DUEL 1V1
Current
1,232
Top 3.4%
All-Time Best
1,300
RANKED DOUBLES 2V2
Current
1,602
Top 2.0%
PLAYLISTS
Playlist/Rank
Rating
Ranked Duel 1v1
Grand Champion II Division I
1,232
Top 3.4%
Ranked Doubles 2v2
Grand Champion II Division II
1,602
"""


def test_trn_parser_verified_layout():
    r = ri.parse_trn_text(TRN)
    assert r[10] == {"mmr": 1232, "rank": "Grand Champion II Division I"}
    assert r[11] == {"mmr": 1602, "rank": "Grand Champion II Division II"}


def test_trn_parser_table_only_and_empty():
    r = ri.parse_trn_text("Ranked Duel 1v1\nSupersonic Legend Division I\n1,732\n")
    assert r == {10: {"mmr": 1732, "rank": "Supersonic Legend Division I"}}
    assert ri.parse_trn_text("") == {} and ri.parse_trn_text("LOADING PROFILE\nCompiling profile data...") == {}


def test_trn_url_quotes_user():
    assert ri.trn_url("epic", "a b/c") == "https://rocketleague.tracker.network/rocket-league/profile/epic/a%20b%2Fc/overview"
    with pytest.raises(ValueError):
        ri.trn_url("nintendo", "x")


def test_apply_import_backs_up_first(tmp_path):
    p = tmp_path / "player_profile.json"
    core.write_profile(p, core.default_profile(ROOT), None)
    before = p.read_text()
    r = ri.apply_import(p, {10: 1250.0, 11: 900.0}, [10], "keep", tmp_path / "backups", ROOT)
    assert r["backup"] and Path(r["backup"]).read_text() == before
    d = json.loads(p.read_text())
    assert d["1v1"]["mmr"] == 1250 and d["2v2"]["mmr"] == 600            # only the chosen mode
    assert (d["1v1"]["tier"], d["1v1"]["division"]) == core.plain_rank(core.thresholds(ROOT)[10], 1250)
    assert d["1v1"]["placement"] == 0 and d["1v1"]["peak_mmr"] == 1250


def test_apply_import_complete_placements_and_errors(tmp_path):
    p = tmp_path / "player_profile.json"
    core.write_profile(p, core.default_profile(ROOT), None)
    ri.apply_import(p, {10: 700, 11: 1500}, [10, 11], "complete", tmp_path / "b", ROOT)
    d = json.loads(p.read_text())
    assert d["2v2"]["placement"] == 10 and d["2v2"]["sigma"] == 2.5 and d["1v1"]["placement"] == 10
    with pytest.raises(ValueError):
        ri.apply_import(p, {10: 700}, [11], "keep", tmp_path / "b", ROOT)
    with pytest.raises(ValueError):
        ri.apply_import(p, {10: 99999}, [10], "keep", tmp_path / "b", ROOT)
    with pytest.raises(ValueError):
        ri.apply_import(p, {10: 700}, [], "keep", tmp_path / "b", ROOT)
    assert len(list((tmp_path / "b").glob("player_profile.*.json"))) == 1


def test_preview_rows(tmp_path):
    prof = core.default_profile(ROOT)
    rows = ri.preview(prof, {10: 1342, 11: 700}, [10, 11], "complete", ROOT)
    assert rows[0]["new_rank"] == "Supersonic Legend" and rows[0]["placements"] == "10/10"
    assert rows[1]["old_mmr"] == 600 and rows[1]["placements"] == "10/10"


def test_reset_season_backs_up(tmp_path):
    p = tmp_path / "player_profile.json"
    core.write_profile(p, core.default_profile(ROOT, 999), None)
    r = ri.reset_season(p, tmp_path / "b", ROOT)
    assert Path(r["backup"]).exists() and json.loads(p.read_text())["1v1"]["mmr"] == 600
