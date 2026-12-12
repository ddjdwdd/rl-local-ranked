"""RL Local Ranked launcher (pywebview, plain HTML UI in launcher/ui.html).

Start: double-click 'RL Local Ranked' on the desktop (pythonw, no console) or Launch_RL_Local_Ranked.vbs / .bat.
Log: logs/launcher.log
"""
from __future__ import annotations

import os
import subprocess
import sys
import threading
import time
from collections import deque
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VERSION = (ROOT / "VERSION").read_text(encoding="utf-8").strip() if (ROOT / "VERSION").exists() else "?"
sys.path.insert(0, str(ROOT))
from installer import core  # noqa: E402
from launcher import rank_import  # noqa: E402
from launcher.lifecycle import BUILD_DLL, Lifecycle  # noqa: E402

PROFILE = ROOT / "data" / "player_profile.json"
SETTINGS = ROOT / "data" / "settings.json"
BOT_RANGE = ROOT / "config" / "bot_range_1v1.json"
BACKUPS = ROOT / "backups"
LOG = ROOT / "logs" / "launcher.log"


class Api:
    def __init__(self):
        self._log = deque(maxlen=200)
        self._life = Lifecycle(log=self.log)
        self._window = None
        self._bots_cache = (0.0, None)
        self._pending = None       # values waiting for confirmation: {10: mmr, 11: mmr, 'source': str}

    # ------------------------------------------------ log
    def log(self, msg):
        line = f"{time.strftime('%H:%M:%S')} {msg}"
        self._log.append(line)
        try:
            LOG.parent.mkdir(parents=True, exist_ok=True)
            with open(LOG, "a", encoding="utf-8") as f:
                f.write(time.strftime("%Y-%m-%d ") + line + "\n")
        except OSError:
            pass

    # ------------------------------------------------ state for the UI
    def get_state(self):
        prof = core.read_profile(PROFILE)
        modes = {}
        for key in ("1v1", "2v2"):
            m = prof[key]
            modes[key] = {"mmr": round(m["mmr"]), "rank": core.TIER_NAMES[m["tier"]],
                          "division": "" if m["tier"] == 21 else f"Division {core.ROMAN[m['division']]}",
                          "tier": m["tier"], "placement": min(10, m["placement"]), "wins": m["wins"], "losses": m["losses"]}
        st = core.load_json(SETTINGS, {}) or {}
        br = core.load_json(BOT_RANGE, {}) or {}
        return {"modes": modes, "status": self._status(), "busy": self._life.busy, "phase": self._life.phase,
                "log": list(self._log)[-40:],
                "settings": {"bot_range": bool(br.get("enabled", True)), "bot_chat": bool(st.get("bot_chat", True)),
                             "auto_ff": bool(st.get("auto_ff", True)),
                             "style_quirks": bool(st.get("style_quirks", False))}}

    def _status(self):
        bm_dir = core.bakkesmod_data_dir()
        paths = core.load_json(ROOT / "data" / "local_paths.json", {}) or {}
        bm_exe = core.detect_bakkesmod_exe(paths.get("bakkesmod_exe"))
        bm = "ok" if core.running("BakkesMod.exe") else ("idle" if bm_exe else "bad")
        dll = core.plugin_dll_state(BUILD_DLL, bm_dir)
        dll_s = {"current": "ok", "no_build": "ok", "outdated": "idle", "missing": "bad"}[dll]
        srv = "ok" if core.running("RLBotServer.exe") else ("idle" if core.rlbot_server_exe() else "bad")
        t, cached = self._bots_cache
        if cached is None or time.time() - t > 30:
            cached = core.verify_bots(core.load_json(ROOT / "config" / "install_manifest.json"))
            self._bots_cache = (time.time(), cached)
        mode = core.rl_mode()
        rl = {"rlbot": "ok", "normal": "warn", None: "idle"}[mode]
        return {"BakkesMod": [bm, "running" if bm == "ok" else ("not running" if bm == "idle" else "not found")],
                "Plugin DLL": [dll_s, dll],
                "RLBotServer": [srv, "running" if srv == "ok" else ("not running" if srv == "idle" else "not found")],
                "Bots Ready": ["ok" if cached["ok"] else "bad",
                               "all present" if cached["ok"] else f"missing {cached['missing'] + cached['runtimes_missing']}"],
                "Rocket League": [rl, {"rlbot": "running (-rlbot)", "normal": "running WITHOUT -rlbot", None: "not running"}[mode]],
                "Steam (Shift+Tab, Input)": self._steam_input()}

    def _steam_input(self):
        """Steam Input reaches the game only if Steam's overlay/input DLL got into RocketLeague.exe (game started from the
        Steam shortcut 'RL Local Ranked' -> launcher -> start_rl.py). Checked every 10 s."""
        t, cached = getattr(self, "_si_cache", (0.0, None))
        if cached is None or time.time() - t > 10:
            cached = ["idle", "game not running"]
            try:
                import psutil
                for p in psutil.process_iter(["name"]):
                    if (p.info["name"] or "").lower() == "rocketleague.exe":
                        mods = {m.path.rsplit("\\", 1)[-1].lower() for m in p.memory_maps()}
                        cached = (["ok", "active (Steam hook loaded)"] if "gameoverlayrenderer64.dll" in mods
                                  else ["warn", "off - start the launcher from the Steam shortcut 'RL Local Ranked'"])
                        break
            except Exception as e:             # access denied etc.: say so, never guess
                cached = ["idle", f"unknown ({type(e).__name__})"]
            self._si_cache = (time.time(), cached)
        return cached

    # ------------------------------------------------ PLAY
    def play(self):
        if self._life.busy:
            return {"ok": False, "msg": "already running"}
        threading.Thread(target=self._life.play, daemon=True).start()
        return {"ok": True}

    # ------------------------------------------------ settings toggles
    def set_toggle(self, name, value):
        value = bool(value)
        if name == "bot_range":
            br = core.load_json(BOT_RANGE)
            br["enabled"] = value
            core.save_json(BOT_RANGE, br)
        elif name in ("bot_chat", "auto_ff", "style_quirks"):
            st = core.load_json(SETTINGS, {}) or {}
            st[name] = value
            core.save_json(SETTINGS, st)
        else:
            return {"ok": False}
        self.log(f"setting {name} = {value} (applies from the next match)")
        return {"ok": True}

    # ------------------------------------------------ rank import
    def import_local(self):
        r = rank_import.scan_local()
        vals = {pl: v["mmr"] for pl, v in r["values"].items()}
        self._pending = dict(vals, source="local logs")
        src = {str(pl): {"mmr": v["mmr"], "when": time.strftime("%Y-%m-%d %H:%M", time.localtime(v["ts"])) if v["ts"] else "?",
                         "source": v["source"]} for pl, v in r["values"].items()}
        return {"found": src, "files": r["files_scanned"], "errors": r["errors"][:5], "verified_format": r["verified_format"]}

    def import_trn(self, platform, user):
        import webview
        if not user.strip():
            return {"error": "enter a username"}
        url = rank_import.trn_url(platform, user)
        self.log(f"TRN: opening {url}")
        w = webview.create_window("Tracker Network - waiting for the profile", url, width=1100, height=800)
        res, t0 = {}, time.time()
        while time.time() - t0 < 60:
            time.sleep(1.5)
            try:
                text = w.evaluate_js("document.body ? document.body.innerText : ''") or ""
            except Exception:
                continue
            res = rank_import.parse_trn_text(text)
            if 10 in res and 11 in res:
                break
        try:
            w.destroy()
        except Exception:
            pass
        if not res:
            return {"error": "no rating found on the page (profile private, wrong name, or page did not load in 60 s)"}
        self._pending = dict({pl: v["mmr"] for pl, v in res.items()}, source=f"TRN {platform}/{user}")
        return {"found": {str(pl): {"mmr": v["mmr"], "rank": v["rank"], "source": url} for pl, v in res.items()}}

    def import_manual(self, mmr_1v1, mmr_2v2):
        vals = {}
        for pl, v in ((10, mmr_1v1), (11, mmr_2v2)):
            if v not in (None, ""):
                vals[pl] = float(v)
        self._pending = dict(vals, source="manual")
        return {"found": {str(pl): {"mmr": v, "source": "manual"} for pl, v in vals.items()}}

    def import_preview(self, modes, placements):
        if not self._pending:
            return {"error": "nothing to import"}
        prof = core.read_profile(PROFILE)
        return {"rows": rank_import.preview(prof, self._pending, [int(m) for m in modes], placements)}

    def import_apply(self, modes, placements):
        if not self._pending:
            return {"error": "nothing to import"}
        try:
            r = rank_import.apply_import(PROFILE, self._pending, [int(m) for m in modes], placements, BACKUPS)
        except ValueError as e:
            return {"error": str(e)}
        self.log(f"rank imported from {self._pending.get('source')} for {modes} (backup {r['backup']})")
        self._after_profile_change()
        self._pending = None
        return {"ok": True, "backup": r["backup"]}

    def _after_profile_change(self):
        if core.rl_mode() is not None:      # the plugin re-reads the profile file; refresh the in-game tiles too
            core.queue_plugin_command("lr_rank_sync")

    # ------------------------------------------------ maintenance
    def reload_plugin(self):
        if core.rl_mode() is None:
            try:
                return {"ok": True, "msg": "deployed: " + core.deploy_dll(BUILD_DLL, core.bakkesmod_data_dir())}
            except (RuntimeError, FileNotFoundError) as e:
                return {"ok": False, "msg": str(e)}
        r = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
                            str(ROOT / "scripts" / "hot_reload_plugin.ps1")], capture_output=True, text=True,
                           creationflags=core.CREATE_NO_WINDOW, timeout=120)
        self.log("hot reload: " + (r.stdout.strip().splitlines() or ["(no output)"])[-1])
        return {"ok": r.returncode == 0, "msg": r.stdout[-600:]}

    def verify_bots(self):
        v = core.verify_bots(core.load_json(ROOT / "config" / "install_manifest.json"))
        self._bots_cache = (time.time(), v)
        return v

    def repair(self):
        py = ROOT / ".venv" / "Scripts" / "python.exe"
        core.relaunch_via_explorer([f'cd /d "{ROOT}"', f'"{py}" "{ROOT / "installer" / "setup.py"}" --no-relaunch', "pause"],
                                   "repair_setup")
        self.log("repair: installer started in its own window")
        return {"ok": True}

    def reset_season(self):
        r = rank_import.reset_season(PROFILE, BACKUPS)
        self.log(f"season reset to 600 MMR (backup {r['backup']})")
        self._after_profile_change()
        return {"ok": True, "backup": r["backup"]}


def main():
    if "--no-relaunch" not in sys.argv and core.appdata_redirected():
        pyw = ROOT / ".venv" / "Scripts" / "pythonw.exe"
        core.relaunch_via_explorer([f'cd /d "{ROOT}"', f'start "" "{pyw}" "{Path(__file__).resolve()}" --no-relaunch'],
                                   "relaunch_launcher")
        return 0
    import webview
    api = Api()
    api.log("launcher started")
    api._window = webview.create_window(f"RL Local Ranked {VERSION}", str(ROOT / "launcher" / "ui.html"), js_api=api,
                                       width=900, height=680, min_size=(760, 560), background_color="#0e1014")
    webview.start()
    return 0


if __name__ == "__main__":
    sys.exit(main())
