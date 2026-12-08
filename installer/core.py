"""Shared helpers for the installer (installer/setup.py) and the launcher (launcher/app.py).

Everything here is plain functions on explicit paths so tests can point them at a temp folder.
Facts used (verified on the dev PC 2026-12-08):
- Inside the Claude desktop app (MSIX) a process has NO package identity (GetCurrentPackageFullName = 15700), but its
  writes under %APPDATA% are redirected to %LOCALAPPDATA%\\Packages\\<pkg>\\LocalCache\\Roaming. appdata_redirected()
  detects that with a probe file.
- Epic manifests: C:\\ProgramData\\Epic\\EpicGamesLauncher\\Data\\Manifests\\*.item (JSON, DisplayName 'Rocket League®',
  InstallLocation). Steam app id of Rocket League: 252950.
- plugin profile format = plugin/MMRCalculator.cpp SaveProfile (one line, %.3f numbers).
"""
from __future__ import annotations

import ctypes
import glob
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tarfile
import time
import urllib.request
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent          # rl-local-ranked
WORKSPACE = ROOT.parent                                 # D:/ranked mode on the dev PC
PLUGIN_NAME = "localrankedplugin"
PLUGIN_LINE = f"plugin load {PLUGIN_NAME}"
DLL_NAME = "LocalRankedPlugin.dll"
SHORTCUT_NAME = "RL Local Ranked.lnk"
TIERS = ["B1", "B2", "B3", "S1", "S2", "S3", "G1", "G2", "G3", "P1", "P2", "P3",
         "D1", "D2", "D3", "C1", "C2", "C3", "GC1", "GC2", "GC3", "SSL"]
TIER_NAMES = ["Bronze I", "Bronze II", "Bronze III", "Silver I", "Silver II", "Silver III", "Gold I", "Gold II", "Gold III",
              "Platinum I", "Platinum II", "Platinum III", "Diamond I", "Diamond II", "Diamond III", "Champion I",
              "Champion II", "Champion III", "Grand Champion I", "Grand Champion II", "Grand Champion III",
              "Supersonic Legend"]
ROMAN = ["I", "II", "III", "IV"]
CREATE_NO_WINDOW = 0x08000000


# ---------------------------------------------------------------- small utils
def log_line(path: Path | None, msg: str):
    line = f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] {msg}"
    print(line, flush=True)
    if path:
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "a", encoding="utf-8") as f:
            f.write(line + "\n")


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load_json(p: Path, default=None):
    try:
        return json.loads(Path(p).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def save_json(p: Path, data):
    p = Path(p); p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(p.suffix + ".tmp")
    tmp.write_text(json.dumps(data, indent=1), encoding="utf-8")
    os.replace(tmp, p)


def stamp() -> str:
    return time.strftime("%Y%m%d-%H%M%S")


# ---------------------------------------------------------------- context: elevation / MSIX redirection
def is_elevated() -> bool:
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except (AttributeError, OSError):
        return False


def appdata_redirected() -> bool:
    """True if writes to %APPDATA% land in an MSIX package's LocalCache (e.g. when started from the Claude app)."""
    appdata, local = os.environ.get("APPDATA"), os.environ.get("LOCALAPPDATA")
    if not appdata or not local:
        return False
    name = f"rllr_probe_{uuid.uuid4().hex}.tmp"
    probe = Path(appdata) / name
    try:
        probe.write_text("x", encoding="ascii")
    except OSError:
        return False
    hits = glob.glob(os.path.join(local, "Packages", "*", "LocalCache", "Roaming", name))
    for p in [str(probe)] + hits:
        try:
            os.remove(p)
        except OSError:
            pass
    return bool(hits)


def relaunch_via_explorer(bat_lines: list[str], name: str) -> Path:
    """Write runtime/<name>.bat and start it through explorer.exe: it then runs as the normal, non-elevated user,
    outside any MSIX package (same trick as scripts/deploy_plugin.ps1)."""
    bat = ROOT / "runtime" / f"{name}.bat"
    bat.parent.mkdir(parents=True, exist_ok=True)
    bat.write_text("@echo off\r\n" + "\r\n".join(bat_lines) + "\r\n", encoding="ascii", errors="replace")
    subprocess.Popen(["explorer.exe", str(bat)], close_fds=True)
    return bat


# ---------------------------------------------------------------- processes
def running(name: str) -> list:
    import psutil
    out = []
    for p in psutil.process_iter(["name", "exe"]):
        if (p.info["name"] or "").lower() == name.lower():
            out.append(p)
    return out


def rl_mode() -> str | None:
    """None (not running), 'rlbot' or 'normal'."""
    ps = running("RocketLeague.exe")
    if not ps:
        return None
    try:
        return "rlbot" if "-rlbot" in ps[0].cmdline() else "normal"
    except Exception:
        return "normal"


def kill_tree(proc):
    import psutil
    try:
        kids = proc.children(recursive=True)
    except psutil.Error:
        kids = []
    for p in kids + [proc]:
        try:
            p.terminate()
        except psutil.Error:
            pass
    psutil.wait_procs(kids + [proc], timeout=5)
    for p in kids + [proc]:
        try:
            if p.is_running():
                p.kill()
        except psutil.Error:
            pass


# ---------------------------------------------------------------- detection
def detect_rocket_league(manifest_dir=r"C:\ProgramData\Epic\EpicGamesLauncher\Data\Manifests", steam_root=None) -> dict | None:
    """{'store': 'epic'|'steam', 'path': install dir, 'exe': ...} or None."""
    for item in sorted(glob.glob(os.path.join(manifest_dir, "*.item"))):
        d = load_json(Path(item), {}) or {}
        if str(d.get("DisplayName", "")).startswith("Rocket League") and d.get("InstallLocation"):
            exe = Path(d["InstallLocation"]) / "Binaries" / "Win64" / "RocketLeague.exe"
            return {"store": "epic", "path": d["InstallLocation"], "exe": str(exe), "exe_exists": exe.exists()}
    for lib in _steam_libraries(steam_root):
        acf = Path(lib) / "steamapps" / "appmanifest_252950.acf"
        if acf.exists():
            inst = _vdf_value(acf.read_text(encoding="utf-8", errors="replace"), "installdir") or "rocketleague"
            path = Path(lib) / "steamapps" / "common" / inst
            exe = path / "Binaries" / "Win64" / "RocketLeague.exe"
            return {"store": "steam", "path": str(path), "exe": str(exe), "exe_exists": exe.exists()}
    return None


def _vdf_value(text, key):
    import re
    m = re.search(r'"%s"\s+"([^"]*)"' % key, text)
    return m.group(1).replace("\\\\", "\\") if m else None


def _steam_libraries(steam_root=None):
    roots = []
    if steam_root:
        roots.append(steam_root)
    else:
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam") as k:
                roots.append(winreg.QueryValueEx(k, "SteamPath")[0])
        except OSError:
            pass
    libs = []
    import re
    for r in roots:
        libs.append(r)
        vdf = Path(r) / "steamapps" / "libraryfolders.vdf"
        if vdf.exists():
            libs += [p.replace("\\\\", "\\") for p in re.findall(r'"path"\s+"([^"]+)"', vdf.read_text(encoding="utf-8", errors="replace"))]
    return list(dict.fromkeys(libs))


def bakkesmod_data_dir() -> Path:
    return Path(os.environ.get("APPDATA", "")) / "bakkesmod" / "bakkesmod"


def detect_bakkesmod_exe(saved: str | None = None) -> str | None:
    cands = []
    if saved:
        cands.append(saved)
    for p in running("BakkesMod.exe"):
        try:
            cands.append(p.exe())
        except Exception:
            pass
    try:
        import winreg
        for hive in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
            for base in (r"Software\Microsoft\Windows\CurrentVersion\Uninstall",
                         r"Software\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall"):
                try:
                    with winreg.OpenKey(hive, base) as k:
                        for i in range(winreg.QueryInfoKey(k)[0]):
                            sub = winreg.EnumKeyEx(k, i) if hasattr(winreg, "EnumKeyEx") else winreg.EnumKey(k, i)
                            if "bakkesmod" not in sub.lower():
                                continue
                            with winreg.OpenKey(k, sub) as s:
                                try:
                                    cands.append(str(Path(winreg.QueryValueEx(s, "InstallLocation")[0]) / "BakkesMod.exe"))
                                except OSError:
                                    pass
                except OSError:
                    pass
    except ImportError:
        pass
    for d in ("D:/BakkesMod", os.path.join(os.environ.get("ProgramFiles", "C:/Program Files"), "BakkesMod"),
              os.path.join(os.environ.get("ProgramFiles(x86)", "C:/Program Files (x86)"), "BakkesMod")):
        cands.append(os.path.join(d, "BakkesMod.exe"))
    for c in cands:
        if c and Path(c).is_file():
            return str(Path(c))
    return None


def rlbot_server_exe(workspace: Path = WORKSPACE) -> Path | None:
    for p in (workspace / "RLBot5_data" / "bin" / "RLBotServer.exe",
              Path(os.environ.get("LOCALAPPDATA", "")) / "RLBot5" / "bin" / "RLBotServer.exe"):
        if p.is_file():
            return p
    return None


# ---------------------------------------------------------------- plugins.cfg
def ensure_plugin_line(cfg: Path, backup_dir: Path) -> str:
    """Exactly one 'plugin load localrankedplugin' line. Backs the file up once (backups/plugins.cfg.pre_install).
    Returns 'added', 'deduped' or 'present'."""
    lines = cfg.read_text(encoding="utf-8", errors="replace").splitlines() if cfg.exists() else []
    is_ours = lambda l: l.strip().lower() == PLUGIN_LINE
    n = sum(1 for l in lines if is_ours(l))
    if n == 1:
        return "present"
    backup_dir.mkdir(parents=True, exist_ok=True)
    first = backup_dir / "plugins.cfg.pre_install"
    if cfg.exists() and not first.exists():
        shutil.copy2(cfg, first)
    keep, seen = [], False
    for l in lines:
        if is_ours(l):
            if seen:
                continue
            seen = True
        keep.append(l)
    if not seen:
        keep.append(PLUGIN_LINE)
    cfg.parent.mkdir(parents=True, exist_ok=True)
    cfg.write_text("\n".join(keep) + "\n", encoding="ascii", errors="replace")
    return "added" if n == 0 else "deduped"


def remove_plugin_line(cfg: Path, backup_dir: Path) -> int:
    if not cfg.exists():
        return 0
    lines = cfg.read_text(encoding="utf-8", errors="replace").splitlines()
    keep = [l for l in lines if l.strip().lower() not in (PLUGIN_LINE, f"plugin unload {PLUGIN_NAME}")]
    removed = len(lines) - len(keep)
    if removed:
        backup_dir.mkdir(parents=True, exist_ok=True)
        shutil.copy2(cfg, backup_dir / f"plugins.cfg.pre_uninstall.{stamp()}")
        cfg.write_text("\n".join(keep) + ("\n" if keep else ""), encoding="ascii", errors="replace")
    return removed


def plugin_dll_state(build_dll: Path, bm_dir: Path) -> str:
    """'missing' (not deployed), 'current' (same hash as the build), 'outdated', 'no_build' (deployed, no build to compare)."""
    dst = bm_dir / "plugins" / DLL_NAME
    if not dst.exists():
        return "missing"
    if not build_dll.exists():
        return "no_build"
    return "current" if sha256_file(dst) == sha256_file(build_dll) else "outdated"


def deploy_dll(build_dll: Path, bm_dir: Path) -> str:
    """Copy the plugin DLL (only when it differs). Raises if Rocket League runs (BakkesMod holds the DLL then)."""
    if not build_dll.exists():
        raise FileNotFoundError(f"plugin not built: {build_dll} (run scripts\\build_plugin.ps1)")
    if not (bm_dir / "plugins").is_dir():
        raise FileNotFoundError(f"BakkesMod plugins folder not found: {bm_dir / 'plugins'} (start BakkesMod once)")
    state = plugin_dll_state(build_dll, bm_dir)
    if state == "current":
        return "current"
    if rl_mode() is not None:
        raise RuntimeError("Rocket League is running: close it to update the plugin DLL (or use Hot-Reload)")
    dst = bm_dir / "plugins" / DLL_NAME
    shutil.copy2(build_dll, dst)
    if sha256_file(dst) != sha256_file(build_dll):
        raise RuntimeError("hash mismatch after copy")
    return "updated" if state != "missing" else "installed"


# ---------------------------------------------------------------- profile (plugin format)
def thresholds(root: Path = ROOT) -> dict:
    t = load_json(root / "config" / "mmr_thresholds.json")["playlists"]
    return {10: [t["1v1"]["start_mmr"][n] for n in TIERS], 11: [t["2v2"]["start_mmr"][n] for n in TIERS]}


def plain_rank(starts: list, mmr: float) -> tuple[int, int]:
    """(tier 0..21, division 0..3): plugin lr::PlainRank."""
    t = 0
    for i, s in enumerate(starts):
        if mmr >= s:
            t = i
    if mmr < starts[0]:
        return 0, 0
    if t == 21:
        return 21, 0
    q = (starts[t + 1] - starts[t]) / 4.0
    return t, max(0, min(3, int((mmr - starts[t]) // q)))


def rank_text(tier: int, div: int) -> str:
    return TIER_NAMES[tier] + ("" if tier == 21 else f" Div {ROMAN[div]}")


def default_mode(starts, mmr=600.0) -> dict:
    t, d = plain_rank(starts, mmr)
    return {"mmr": mmr, "sigma": 8.333, "placement": 0, "wins": 0, "losses": 0, "peak_mmr": mmr, "peak_tier": t,
            "tier": t, "division": d}


def default_profile(root: Path = ROOT, mmr=600.0) -> dict:
    th = thresholds(root)
    return {"version": 1, "1v1": default_mode(th[10], mmr), "2v2": default_mode(th[11], mmr)}


def dump_profile(p: dict) -> str:
    """Exactly the plugin's SaveProfile layout."""
    def mode(name, m):
        return ('"%s":{"mmr":%.3f,"sigma":%.3f,"placement":%d,"wins":%d,"losses":%d,"peak_mmr":%.3f,"peak_tier":%d,'
                '"tier":%d,"division":%d}') % (name, m["mmr"], m["sigma"], m["placement"], m["wins"], m["losses"],
                                                m["peak_mmr"], m["peak_tier"], m["tier"], m["division"])
    return '{"version":%d,%s,%s}' % (p.get("version", 1), mode("1v1", p["1v1"]), mode("2v2", p["2v2"]))


def read_profile(path: Path, root: Path = ROOT) -> dict:
    d = load_json(path)
    base = default_profile(root)
    if not isinstance(d, dict):
        return base
    for k in ("1v1", "2v2"):
        if isinstance(d.get(k), dict):
            base[k].update({a: d[k][a] for a in base[k] if a in d[k]})
    return base


def write_profile(path: Path, prof: dict, backup_dir: Path | None, tag: str = "") -> Path | None:
    """Backs the current file up first (backups/player_profile.<stamp><tag>.json), then writes atomically."""
    bak = None
    if backup_dir is not None and Path(path).exists():
        backup_dir.mkdir(parents=True, exist_ok=True)
        bak = backup_dir / f"player_profile.{stamp()}{tag}.json"
        i = 1
        while bak.exists():
            bak = backup_dir / f"player_profile.{stamp()}{tag}.{i}.json"; i += 1
        shutil.copy2(path, bak)
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    tmp = Path(str(path) + ".tmp")
    tmp.write_text(dump_profile(prof), encoding="ascii")
    os.replace(tmp, path)
    return bak


def init_profile_if_missing(path: Path, root: Path = ROOT) -> bool:
    if Path(path).exists():
        return False
    write_profile(path, default_profile(root), None)
    return True


# ---------------------------------------------------------------- bots (config/install_manifest.json)
def verify_bots(manifest: dict, workspace: Path = WORKSPACE) -> dict:
    """{'ok': bool, 'missing': [bot ids], 'runtimes_missing': [...], 'banned_present': [...]}"""
    missing = [b["id"] for b in manifest["bots"]
               if not all((workspace / t).is_file() for t in b["tomls"]) or not all((workspace / e).is_file() for e in b["exes"])]
    rt = [r["id"] for r in manifest.get("runtimes", []) if not (workspace / r["folder"]).is_dir()]
    banned = set(manifest.get("banned", []))
    used_banned = [b["id"] for b in manifest["bots"] if b["id"] in banned]
    return {"ok": not missing and not rt and not used_banned, "missing": missing, "runtimes_missing": rt,
            "banned_present": used_banned}


def download(url: str, dest: Path, sha256: str, progress=None) -> Path:
    """Download to dest (via dest.part), check sha256; reuse an existing file with the right hash."""
    if dest.exists() and sha256_file(dest) == sha256:
        return dest
    dest.parent.mkdir(parents=True, exist_ok=True)
    part = dest.with_name(dest.name + ".part")
    h = hashlib.sha256(); done = 0
    with urllib.request.urlopen(url, timeout=60) as r, open(part, "wb") as f:
        total = int(r.headers.get("Content-Length") or 0)
        while True:
            chunk = r.read(1 << 20)
            if not chunk:
                break
            f.write(chunk); h.update(chunk); done += len(chunk)
            if progress:
                progress(done, total)
    if h.hexdigest() != sha256:
        part.unlink(missing_ok=True)
        raise RuntimeError(f"sha256 mismatch for {url}")
    os.replace(part, dest)
    return dest


def extract_selected(archive: Path, dest: Path, strip_prefix: str, folders: set[str]) -> list[str]:
    """Extract only members '<strip_prefix><folder>/...' for the given top folders into dest/<folder>/...
    Uses tarfile's 'data' filter (no absolute paths, no '..', no links out of dest)."""
    done = set()
    with tarfile.open(archive, mode="r:xz") as t:
        for m in t:
            if not m.name.startswith(strip_prefix):
                continue
            rel = m.name[len(strip_prefix):]
            top = rel.split("/", 1)[0]
            if not rel or top not in folders:
                continue
            m.name = rel
            t.extract(m, dest, filter="data")
            done.add(top)
    return sorted(done)


# ---------------------------------------------------------------- shortcuts
def desktop_dir() -> Path:
    buf = ctypes.create_unicode_buffer(260)
    ctypes.windll.shell32.SHGetFolderPathW(None, 0x10, None, 0, buf)   # CSIDL_DESKTOPDIRECTORY
    return Path(buf.value)


def create_shortcut(lnk: Path, target: Path, args: str, workdir: Path, icon: str | None = None) -> None:
    ps = ("$s=(New-Object -ComObject WScript.Shell).CreateShortcut($env:LR_LNK);$s.TargetPath=$env:LR_TARGET;"
          "$s.Arguments=$env:LR_ARGS;$s.WorkingDirectory=$env:LR_WD;" + ("$s.IconLocation=$env:LR_ICON;" if icon else "") +
          "$s.Description='RL Local Ranked';$s.Save()")
    env = dict(os.environ, LR_LNK=str(lnk), LR_TARGET=str(target), LR_ARGS=args, LR_WD=str(workdir), LR_ICON=icon or "")
    subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", ps], env=env, check=True,
                   creationflags=CREATE_NO_WINDOW, capture_output=True)


# ---------------------------------------------------------------- plugin command file (read by the running plugin)
def queue_plugin_command(cmd: str, root: Path = ROOT):
    with open(root / "data" / "lr_cmd.txt", "a", encoding="utf-8") as f:
        f.write(cmd + "\n")
