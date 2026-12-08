"""RL Local Ranked setup (idempotent: safe to re-run, skips what is already done).

  Install_RL_Local_Ranked.bat               -> python installer/setup.py
  Uninstall_RL_Local_Ranked.bat [--purge-data] -> python installer/setup.py --uninstall [--purge-data]

Options: --yes (no questions; downloads allowed), --no-download (never download), --check (self-check only),
         --no-relaunch (do not restart outside the Claude app / elevation).
Log: logs/install.log
"""
from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import time
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from installer import core  # noqa: E402

ROOT, WORKSPACE = core.ROOT, core.WORKSPACE
LOG = ROOT / "logs" / "install.log"
BACKUPS = ROOT / "backups"
LOCAL_PATHS = ROOT / "data" / "local_paths.json"
BUILD_DLL = ROOT / "plugin" / "build" / "Release" / core.DLL_NAME
VENV_PY = ROOT / ".venv" / "Scripts" / "python.exe"
VENV_PYW = ROOT / ".venv" / "Scripts" / "pythonw.exe"


def say(msg):
    core.log_line(LOG, msg)


class Ctx:
    def __init__(self, yes=False, no_download=False):
        self.yes, self.no_download = yes, no_download
        self.results: list[tuple[str, str, str]] = []

    def ask(self, q: str) -> bool:
        if self.yes:
            return True
        try:
            return input(f"{q} [y/N] ").strip().lower() in ("y", "yes")
        except EOFError:
            return False

    def result(self, step, status, msg):
        self.results.append((step, status, msg)); say(f"{step}: {status.upper()} - {msg}")


def _env():
    e = dict(os.environ)
    e["PIP_CACHE_DIR"] = str(WORKSPACE / "cache" / "pip")
    e["TEMP"] = e["TMP"] = str(WORKSPACE / "tmp")
    (WORKSPACE / "tmp").mkdir(parents=True, exist_ok=True)
    return e


# ---------------------------------------------------------------- 1 environment
def step_environment(ctx: Ctx):
    if sys.version_info < (3, 11):
        ctx.result("python", "fail", f"Python {sys.version.split()[0]} found, 3.11+ needed (tomllib)"); return False
    if not VENV_PY.exists():
        say("creating .venv")
        subprocess.run([sys.executable, "-m", "venv", str(ROOT / ".venv")], check=True)
    r = subprocess.run([str(VENV_PY), "-m", "pip", "install", "--disable-pip-version-check", "-r", str(ROOT / "requirements.txt")],
                       env=_env(), capture_output=True, text=True)
    if r.returncode != 0:
        ctx.result("python", "fail", "pip install -r requirements.txt failed: " + r.stdout[-400:] + r.stderr[-400:]); return False
    v = subprocess.run([str(VENV_PY), "-c", "import sys,rlbot,webview,psutil;print(sys.version.split()[0])"],
                       capture_output=True, text=True)
    if v.returncode != 0:
        ctx.result("python", "fail", "import check failed: " + v.stderr[-300:]); return False
    ctx.result("python", "ok", f".venv Python {v.stdout.strip()}, requirements installed")
    manifest = core.load_json(ROOT / "config" / "install_manifest.json")
    exe = core.rlbot_server_exe()
    src = manifest["sources"]["rlbot_server"]
    if exe:
        ctx.result("rlbotserver", "ok", str(exe) + (" (v5.0.1 hash)" if core.sha256_file(exe) == src["sha256"] else " (other build)"))
        return True
    if ctx.no_download or not ctx.ask(f"RLBotServer missing. Download {src['release']} ({src['size'] // 1_000_000} MB) from {src['repo']}?"):
        ctx.result("rlbotserver", "fail", "RLBotServer.exe missing"); return False
    core.download(src["url"], WORKSPACE / src["dest"], src["sha256"])
    ctx.result("rlbotserver", "ok", f"downloaded {WORKSPACE / src['dest']} (sha256 verified)")
    return True


# ---------------------------------------------------------------- 2 Rocket League + BakkesMod
def step_detect(ctx: Ctx):
    paths = core.load_json(LOCAL_PATHS, {}) or {}
    rl = core.detect_rocket_league()
    if rl:
        paths["rocket_league"] = rl
        note = "" if rl["store"] == "epic" else " (the launcher's start flow is verified for Epic only; Steam UNVERIFIED)"
        ctx.result("rocket_league", "ok" if rl["exe_exists"] else "warn", f"{rl['store']}: {rl['path']}{note}")
    else:
        ctx.result("rocket_league", "fail", "Rocket League not found (Epic manifests / Steam libraries)")
    exe = core.detect_bakkesmod_exe(paths.get("bakkesmod_exe"))
    if not exe:
        exe = _get_bakkesmod(ctx)
    if exe:
        paths["bakkesmod_exe"] = exe
        ctx.result("bakkesmod", "ok", exe)
    else:
        ctx.result("bakkesmod", "fail", "BakkesMod.exe not found")
    bm = core.bakkesmod_data_dir()
    if not (bm / "plugins").is_dir():
        if exe and ctx.ask("BakkesMod has not created its data folder yet. Start BakkesMod now (it creates it)?"):
            subprocess.Popen([exe], cwd=str(Path(exe).parent), close_fds=True)
            for _ in range(60):
                if (bm / "plugins").is_dir():
                    break
                time.sleep(1)
    ok = (bm / "plugins").is_dir()
    ctx.result("bakkesmod_data", "ok" if ok else "fail", str(bm) if ok else f"{bm}\\plugins missing: start BakkesMod once")
    core.save_json(LOCAL_PATHS, paths)
    return bool(rl) and bool(exe) and ok


def _get_bakkesmod(ctx: Ctx):
    """Official setup (local copy or GitHub release, sha256-checked) or let the user point at BakkesMod.exe."""
    src = core.load_json(ROOT / "config" / "install_manifest.json")["sources"]["bakkesmod_setup"]
    z = WORKSPACE / src["local"]
    if ctx.ask("BakkesMod not found. Run the official BakkesMod setup?"):
        try:
            if not (z.exists() and core.sha256_file(z) == src["sha256"]):
                if ctx.no_download:
                    raise RuntimeError("download disabled")
                core.download(src["url"], z, src["sha256"])
            out = WORKSPACE / "tmp" / "bakkesmod_setup"
            shutil.rmtree(out, ignore_errors=True)
            with zipfile.ZipFile(z) as zf:
                zf.extractall(out)
            setup = next(out.rglob("BakkesModSetup.exe"))
            say(f"starting {setup} - finish the BakkesMod setup window, then come back here")
            subprocess.run([str(setup)], cwd=str(setup.parent))
        except (StopIteration, RuntimeError, OSError) as e:
            say(f"bakkesmod setup: {e!r}")
        exe = core.detect_bakkesmod_exe()
        if exe:
            return exe
    if ctx.yes:
        return None
    try:
        import tkinter, tkinter.filedialog
        tk = tkinter.Tk(); tk.withdraw()
        p = tkinter.filedialog.askopenfilename(title="Select BakkesMod.exe", filetypes=[("BakkesMod.exe", "BakkesMod.exe")])
        tk.destroy()
    except Exception:
        p = input("Path to BakkesMod.exe (empty = skip): ").strip().strip('"')
    return p if p and Path(p).is_file() else None


# ---------------------------------------------------------------- 3 bots
def step_bots(ctx: Ctx, repair=True):
    m = core.load_json(ROOT / "config" / "install_manifest.json")
    v = core.verify_bots(m)
    if v["banned_present"]:
        ctx.result("bots", "fail", f"banned v4 bots in the manifest: {v['banned_present']}"); return False
    if v["ok"]:
        ctx.result("bots", "ok", f"{len(m['bots'])} bots + torch runtime present"); return True
    say(f"missing bots: {v['missing']} runtimes: {v['runtimes_missing']}")
    if not repair or ctx.no_download:
        ctx.result("bots", "fail", f"missing: {v['missing'] + v['runtimes_missing']}"); return False
    jobs = []
    if v["missing"]:
        jobs.append(("botpack", {b["folder"].split("/", 1)[1] for b in m["bots"] if b["id"] in v["missing"]}))
    if v["runtimes_missing"]:
        jobs.append(("torch_archive", {"torch-archive"}))
    for key, folders in jobs:
        src = m["sources"][key]
        if not ctx.ask(f"Download {key} {src['release']} ({src['size'] // 1_000_000} MB) from github.com/{src['repo']} "
                       f"and extract {sorted(folders)}?"):
            ctx.result("bots", "fail", "download declined"); return False
        arc = WORKSPACE / "cache" / "downloads" / f"{key}_{src['release']}.tar.xz"
        last = [0]
        def prog(done, total):
            if done - last[0] >= 50_000_000:
                last[0] = done; say(f"  {key}: {done // 1_000_000}/{total // 1_000_000} MB")
        core.download(src["url"], arc, src["sha256"], prog)
        got = core.extract_selected(arc, WORKSPACE / src["dest"], src["strip_prefix"], folders)
        say(f"extracted {got}")
    v = core.verify_bots(m)
    ctx.result("bots", "ok" if v["ok"] else "fail", "all bots present" if v["ok"] else f"still missing: {v['missing']}")
    return v["ok"]


# ---------------------------------------------------------------- 4 plugin
def step_plugin(ctx: Ctx):
    bm = core.bakkesmod_data_dir()
    try:
        st = core.deploy_dll(BUILD_DLL, bm)
        ctx.result("plugin_dll", "ok", f"{st}: {bm / 'plugins' / core.DLL_NAME}")
    except RuntimeError as e:
        state = core.plugin_dll_state(BUILD_DLL, bm)
        ctx.result("plugin_dll", "warn" if state != "missing" else "fail", f"{e} (deployed: {state})")
    except FileNotFoundError as e:
        ctx.result("plugin_dll", "fail", str(e)); return False
    r = core.ensure_plugin_line(bm / "cfg" / "plugins.cfg", BACKUPS)
    ctx.result("plugins_cfg", "ok", f"'{core.PLUGIN_LINE}' {r}")
    return True


# ---------------------------------------------------------------- 5 profile + shortcut + self-check
def step_profile_shortcut(ctx: Ctx):
    created = core.init_profile_if_missing(ROOT / "data" / "player_profile.json")
    ctx.result("profile", "ok", "created at 600 MMR" if created else "kept (existing progress not touched)")
    try:
        lnk = core.desktop_dir() / core.SHORTCUT_NAME
        core.create_shortcut(lnk, VENV_PYW, f'"{ROOT / "launcher" / "app.py"}"', ROOT,
                             icon=str(ROOT / "launcher" / "icon.ico") if (ROOT / "launcher" / "icon.ico").exists() else None)
        ctx.result("shortcut", "ok", str(lnk))
    except (OSError, subprocess.CalledProcessError) as e:
        ctx.result("shortcut", "fail", repr(e))
    return True


def self_check() -> dict:
    m = core.load_json(ROOT / "config" / "install_manifest.json")
    bm = core.bakkesmod_data_dir()
    paths = core.load_json(LOCAL_PATHS, {}) or {}
    cfg = bm / "cfg" / "plugins.cfg"
    return {
        "venv": VENV_PY.exists(),
        "rlbot_server": bool(core.rlbot_server_exe()),
        "rocket_league": bool(paths.get("rocket_league")),
        "bakkesmod_exe": bool(core.detect_bakkesmod_exe(paths.get("bakkesmod_exe"))),
        "plugin_dll": core.plugin_dll_state(BUILD_DLL, bm),
        "plugins_cfg": cfg.exists() and any(l.strip().lower() == core.PLUGIN_LINE for l in cfg.read_text(errors="replace").splitlines()),
        "bots": core.verify_bots(m)["ok"],
        "profile": (ROOT / "data" / "player_profile.json").exists(),
        "shortcut": (core.desktop_dir() / core.SHORTCUT_NAME).exists(),
    }


def _in_venv() -> bool:
    try:
        return Path(sys.executable).resolve() == VENV_PY.resolve() or Path(sys.executable).resolve() == VENV_PYW.resolve()
    except OSError:
        return False


def install(ctx: Ctx, skip_env=False, argv=()) -> int:
    say("==== install start")
    if not skip_env:
        if not step_environment(ctx):
            return 1
        if not _in_venv():   # the rest needs the venv packages (psutil): continue in the venv's Python
            return subprocess.run([str(VENV_PY), str(Path(__file__).resolve()), *argv, "--no-relaunch", "--skip-env"]).returncode
    step_detect(ctx)
    step_bots(ctx)
    step_plugin(ctx)
    step_profile_shortcut(ctx)
    chk = self_check()
    say("self-check: " + ", ".join(f"{k}={v}" for k, v in chk.items()))
    bad = [s for s, st, _ in ctx.results if st == "fail"]
    say("==== install " + ("DONE" if not bad else f"DONE WITH PROBLEMS: {bad}"))
    return 0 if not bad else 2


def uninstall(purge: bool) -> int:
    say("==== uninstall start")
    bm = core.bakkesmod_data_dir()
    rc = 0
    dll = bm / "plugins" / core.DLL_NAME
    if dll.exists():
        if core.rl_mode() is not None:
            say("plugin_dll: Rocket League is running - close it and run the uninstaller again"); rc = 2
        else:
            dll.unlink(); say(f"plugin_dll: removed {dll}")
    n = core.remove_plugin_line(bm / "cfg" / "plugins.cfg", BACKUPS)
    say(f"plugins_cfg: removed {n} line(s)")
    for lnk in (core.desktop_dir() / core.SHORTCUT_NAME,):
        if lnk.exists():
            lnk.unlink(); say(f"shortcut: removed {lnk}")
    if purge:
        data = ROOT / "data"
        if data.exists() and any(data.iterdir()):
            BACKUPS.mkdir(exist_ok=True)
            z = shutil.make_archive(str(BACKUPS / f"data_purged_{core.stamp()}"), "zip", data)
            for p in data.iterdir():
                shutil.rmtree(p) if p.is_dir() else p.unlink()
            say(f"data: purged (backup {z})")
    else:
        say("data: kept (pass --purge-data to remove it)")
    say("==== uninstall " + ("DONE" if rc == 0 else "INCOMPLETE"))
    return rc


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="RL Local Ranked setup")
    ap.add_argument("--uninstall", action="store_true")
    ap.add_argument("--purge-data", action="store_true")
    ap.add_argument("--yes", action="store_true")
    ap.add_argument("--no-download", action="store_true")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--no-relaunch", action="store_true")
    ap.add_argument("--skip-env", action="store_true", help=argparse.SUPPRESS)
    a = ap.parse_args(argv)
    raw = list(sys.argv[1:] if argv is None else argv)
    if not a.no_relaunch and (core.is_elevated() or core.appdata_redirected()):
        why = "elevated" if core.is_elevated() else "inside an app package (AppData is redirected)"
        args = " ".join(x for x in (sys.argv[1:] if argv is None else argv)) + " --no-relaunch"
        py = VENV_PY if VENV_PY.exists() else Path(sys.executable)
        bat = core.relaunch_via_explorer([f'cd /d "{ROOT}"', f'"{py}" "{Path(__file__).resolve()}" {args}', "pause"], "relaunch_setup")
        say(f"running {why}: restarted outside through explorer.exe ({bat}); see the new window and logs/install.log")
        return 0
    if (a.check or a.uninstall) and not _in_venv() and VENV_PY.exists():
        return subprocess.run([str(VENV_PY), str(Path(__file__).resolve()), *raw, "--no-relaunch"]).returncode
    if a.check:
        chk = self_check(); say("self-check: " + ", ".join(f"{k}={v}" for k, v in chk.items()))
        return 0 if all(v in (True, "current") for v in chk.values()) else 2
    if a.uninstall:
        return uninstall(a.purge_data)
    return install(Ctx(yes=a.yes, no_download=a.no_download), skip_env=a.skip_env,
                   argv=[x for x in raw if x not in ("--no-relaunch", "--skip-env")])


if __name__ == "__main__":
    sys.exit(main())
