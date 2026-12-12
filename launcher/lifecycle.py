"""PLAY flow of the launcher. All system access goes through an Ops object so tests can fake it.

play(): update the plugin DLL (only while Rocket League is closed) -> start BakkesMod if needed -> scripts/cold_start.py
(starts RLBotServer detached, then Rocket League in -rlbot mode via scripts/start_rl.py, warm-up match back to the menu)
-> watch RocketLeague.exe -> when it closes, stop the helpers THIS launcher started (never ones that were already running).
"""
from __future__ import annotations

import os
import subprocess
import sys
import threading
import time
from pathlib import Path

from installer import core

ROOT = core.ROOT
BUILD_DLL = ROOT / "plugin" / "build" / "Release" / core.DLL_NAME


RL_DIED = 2      # scripts/cold_start.py EXIT_RL_DIED


class Ops:
    """Real system operations."""
    def rl_mode(self):
        return core.rl_mode()

    def bakkesmod_running(self):
        return bool(core.running("BakkesMod.exe"))

    def server_running(self):
        return bool(core.running("RLBotServer.exe"))

    def bakkesmod_exe(self):
        paths = core.load_json(ROOT / "data" / "local_paths.json", {}) or {}
        return core.detect_bakkesmod_exe(paths.get("bakkesmod_exe"))

    def deploy_dll(self):
        return core.deploy_dll(BUILD_DLL, core.bakkesmod_data_dir())

    def start_bakkesmod(self, exe):
        import psutil
        p = subprocess.Popen([exe], cwd=str(Path(exe).parent), close_fds=True)
        for _ in range(25):                       # return the running BakkesMod.exe (psutil.Process) for a clean stop later
            procs = core.running("BakkesMod.exe")
            if procs:
                return procs[0]
            time.sleep(0.2)
        return psutil.Process(p.pid)

    def run_cold_start(self, log):
        py = ROOT / ".venv" / "Scripts" / "python.exe"
        env = dict(os.environ, TEMP=str(core.WORKSPACE / "tmp"), TMP=str(core.WORKSPACE / "tmp"))
        p = subprocess.Popen([str(py), "-I", str(ROOT / "scripts" / "cold_start.py")], cwd=str(ROOT), env=env,
                             stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, text=True,
                             creationflags=core.CREATE_NO_WINDOW)
        for line in p.stdout:
            log(line.rstrip())
        return p.wait()

    def processes(self, name):
        return core.running(name)

    def stop(self, proc):
        core.kill_tree(proc)

    def sleep(self, s):
        time.sleep(s)


class Lifecycle:
    def __init__(self, ops: Ops | None = None, log=print, poll_s: float = 2.0):
        self.ops = ops or Ops()
        self.log = log
        self.poll_s = poll_s
        self.busy = False
        self.phase = "idle"
        self.started: dict[str, object] = {}     # helpers this launcher started: name -> process
        self._lock = threading.Lock()

    def play(self) -> int:
        with self._lock:
            if self.busy:
                self.log("already starting / running"); return 1
            self.busy = True
        try:
            return self._play()
        finally:
            self.busy = False
            self.phase = "idle"

    def _play(self) -> int:
        self.phase = "preparing"
        rl_before = self.ops.rl_mode()
        if rl_before is None:
            try:
                st = self.ops.deploy_dll()
                self.log(f"plugin DLL: {st}")
            except (RuntimeError, FileNotFoundError) as e:
                self.log(f"plugin DLL: not updated - {e}")
        else:
            self.log(f"Rocket League already running ({rl_before}); plugin DLL left as is")
        if not self.ops.bakkesmod_running():
            exe = self.ops.bakkesmod_exe()
            if not exe:
                self.log("BakkesMod.exe not found - run the installer"); return 2
            self.started["BakkesMod.exe"] = self.ops.start_bakkesmod(exe)
            self.log("BakkesMod started")
        server_before = self.ops.server_running()
        self.phase = "starting"
        rc = self.ops.run_cold_start(self.log)
        if rc == RL_DIED:   # seen 2026-12-11: heap-corruption crash 8 s after start; one retry
            self.log("retrying once")
            self.ops.sleep(5)
            rc = self.ops.run_cold_start(self.log)
        if not server_before and self.ops.server_running():
            for p in self.ops.processes("RLBotServer.exe"):
                self.started["RLBotServer.exe"] = p
        if rc != 0:
            self.log(f"cold start failed (exit {rc})")
            if self.ops.rl_mode() is None:
                self.stop_helpers()
            return 3
        if rl_before is not None:
            self.log("ready (game was already running)")
            return 0
        self.phase = "in_game"
        self.log("ready: Play > Competitive in Rocket League")
        self.wait_for_rl_exit()
        self.stop_helpers()
        return 0

    def wait_for_rl_exit(self):
        while self.ops.rl_mode() is not None:
            self.ops.sleep(self.poll_s)
        self.log("Rocket League closed")

    def stop_helpers(self):
        for name in ("RLBotServer.exe", "BakkesMod.exe"):
            p = self.started.pop(name, None)
            if p is not None:
                try:
                    self.ops.stop(p); self.log(f"stopped {name} (started by the launcher)")
                except Exception as e:  # never crash the UI on cleanup
                    self.log(f"could not stop {name}: {e!r}")
