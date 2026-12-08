"""Import a real Rocket League rank into data/player_profile.json.

Sources, in order: local RL logs (+ data/online_mmr_cache.json) -> Tracker Network page text -> manual entry.
Every write backs the current profile up first (backups/player_profile.<stamp>.import.json).
See config/rank_import.json for what is verified (TRN layout) and what is not (local log line format).
"""
from __future__ import annotations

import glob
import os
import re
import time
from pathlib import Path

from installer import core

ROOT = core.ROOT
PLAYLISTS = {10: "1v1", 11: "2v2"}
MODE_KEY = {10: "1v1", 11: "2v2"}
TRN_LABELS = {10: "ranked duel 1v1", 11: "ranked doubles 2v2"}
NUM = re.compile(r"^\d{1,2}(?:,\d{3})*$|^\d{1,5}$")
RANK_LINE = re.compile(r"^(Bronze|Silver|Gold|Platinum|Diamond|Champion|Grand Champion|Supersonic Legend)\b", re.I)


def mu_to_mmr(mu: float) -> float:
    return mu * 20.0 + 100.0


def settings(root: Path = ROOT) -> dict:
    return core.load_json(root / "config" / "rank_import.json", {}) or {}


def log_files(cfg: dict) -> list[Path]:
    d = os.path.expandvars(cfg.get("log_dir", "%USERPROFILE%/Documents/My Games/Rocket League/TAGame/Logs"))
    files = [Path(p) for p in glob.glob(os.path.join(d, cfg.get("log_glob", "Launch*.log")))]
    def mtime(p):
        try:
            return p.stat().st_mtime
        except OSError:
            return 0
    return sorted(files, key=mtime, reverse=True)


def scan_logs(files: list[Path], patterns: list[str], cache_path: Path | None = None) -> dict:
    """Newest value per playlist (10, 11). Files are taken newest first; inside a file the last match wins.
    Returns {'values': {10: {...}, 11: {...}}, 'files_scanned': n, 'errors': [...]}"""
    regs = [re.compile(p) for p in patterns]
    values: dict[int, dict] = {}
    errors, scanned = [], 0
    for f in files:
        try:
            raw = Path(f).read_bytes()
            ts = Path(f).stat().st_mtime
        except OSError as e:
            errors.append(f"{f}: {e}"); continue
        scanned += 1
        text = raw.decode("utf-8", "replace")
        found: dict[int, dict] = {}
        for line in text.splitlines():
            for r in regs:
                m = r.search(line)
                if not m:
                    continue
                g = m.groupdict()
                try:
                    pl = int(g["playlist"])
                    if pl not in PLAYLISTS:
                        continue
                    if g.get("mu") is not None:
                        mu = float(g["mu"]); mmr = mu_to_mmr(mu)
                    else:
                        mu = None; mmr = float(g["mmr"])
                except (KeyError, TypeError, ValueError):
                    continue
                if not (0 <= mmr <= 3500):
                    continue
                found[pl] = {"mmr": round(mmr, 1), "mu": mu, "ts": ts, "source": f"{Path(f).name}: {line.strip()[:160]}"}
                break
        for pl, v in found.items():
            if pl not in values or v["ts"] > values[pl]["ts"]:
                values[pl] = v
    if cache_path is not None and Path(cache_path).exists():
        c = core.load_json(cache_path, None)
        if not isinstance(c, dict):
            errors.append(f"{cache_path}: not valid JSON")
        else:
            for k, v in c.items():
                try:
                    pl = int(k)
                    mmr = mu_to_mmr(float(v["mu"])) if "mu" in v else float(v["mmr"])
                    ts = float(v.get("ts", 0))
                except (TypeError, ValueError, KeyError):
                    errors.append(f"{cache_path}: bad entry {k}"); continue
                if pl in PLAYLISTS and (pl not in values or ts > values[pl]["ts"]):
                    values[pl] = {"mmr": round(mmr, 1), "mu": v.get("mu"), "ts": ts,
                                  "source": f"online_mmr_cache.json ({v.get('source', 'no source')})"}
    return {"values": values, "files_scanned": scanned, "errors": errors}


def scan_local(root: Path = ROOT) -> dict:
    cfg = settings(root)
    pats = [p["regex"] for p in cfg.get("log_patterns", [])]
    r = scan_logs(log_files(cfg), pats, root / "data" / "online_mmr_cache.json")
    r["verified_format"] = any(p.get("verified") for p in cfg.get("log_patterns", []))
    return r


def parse_trn_text(text: str) -> dict:
    """{10: {'mmr': int, 'rank': str|None}, 11: {...}} from a TRN profile page's innerText (layout verified 2026-12-08)."""
    lines = [l.strip() for l in (text or "").splitlines() if l.strip()]
    low = [l.lower() for l in lines]
    out: dict[int, dict] = {}
    for pl, label in TRN_LABELS.items():
        for i, l in enumerate(low):                       # ratings card: label / Current / number
            if l == label and i + 2 < len(lines) and low[i + 1] == "current" and NUM.match(lines[i + 2]):
                out[pl] = {"mmr": int(lines[i + 2].replace(",", "")), "rank": None}
                break
        for i, l in enumerate(low):                       # playlist table: label / rank / number
            if l == label and i + 2 < len(lines) and RANK_LINE.match(lines[i + 1]) and NUM.match(lines[i + 2]):
                mmr = int(lines[i + 2].replace(",", ""))
                if pl in out:
                    out[pl]["rank"] = lines[i + 1]
                else:
                    out[pl] = {"mmr": mmr, "rank": lines[i + 1]}
                break
    return out


def trn_url(platform: str, user: str, root: Path = ROOT) -> str:
    from urllib.parse import quote
    cfg = settings(root)
    if platform not in cfg.get("trn_platforms", {"epic": 1, "steam": 1, "psn": 1, "xbl": 1}):
        raise ValueError(f"unknown platform {platform!r}")
    return cfg.get("trn_url", "https://rocketleague.tracker.network/rocket-league/profile/{platform}/{user}/overview").format(
        platform=platform, user=quote(user.strip(), safe=""))


def preview(profile: dict, values: dict, modes: list[int], placements: str, root: Path = ROOT) -> list[dict]:
    """Rows describing what apply_import would change. placements: 'complete' (10/10, settled) or 'keep'."""
    th = core.thresholds(root)
    rows = []
    for pl in modes:
        if pl not in values:
            continue
        m = profile[MODE_KEY[pl]]
        new = float(values[pl])
        t, d = core.plain_rank(th[pl], new)
        rows.append({"playlist": pl, "mode": MODE_KEY[pl],
                     "old_mmr": round(m["mmr"], 1), "old_rank": core.rank_text(m["tier"], m["division"]),
                     "new_mmr": round(new, 1), "new_rank": core.rank_text(t, d),
                     "placements": f"{10 if placements == 'complete' else min(10, m['placement'])}/10"})
    return rows


def apply_import(profile_path: Path, values: dict, modes: list[int], placements: str, backup_dir: Path,
                 root: Path = ROOT) -> dict:
    """Back up, then set MMR (+ rank, peak, placements) for the chosen modes. Returns {'backup': path, 'profile': dict}."""
    if not modes:
        raise ValueError("no mode chosen")
    prof = core.read_profile(profile_path, root)
    th = core.thresholds(root)
    for pl in modes:
        if pl not in values:
            raise ValueError(f"no value for playlist {pl}")
        mmr = float(values[pl])
        if not (0 <= mmr <= 3500):
            raise ValueError(f"MMR out of range: {mmr}")
        m = prof[MODE_KEY[pl]]
        t, d = core.plain_rank(th[pl], mmr)
        m.update(mmr=mmr, tier=t, division=d)
        if mmr > m["peak_mmr"]:
            m["peak_mmr"], m["peak_tier"] = mmr, t
        if placements == "complete":
            m["placement"], m["sigma"] = 10, 2.5   # settled (config math.sigma_settled)
    bak = core.write_profile(profile_path, prof, backup_dir, tag=".import")
    return {"backup": str(bak) if bak else None, "profile": prof, "time": time.time()}


def reset_season(profile_path: Path, backup_dir: Path, root: Path = ROOT) -> dict:
    bak = core.write_profile(profile_path, core.default_profile(root), backup_dir, tag=".season_reset")
    return {"backup": str(bak) if bak else None}
