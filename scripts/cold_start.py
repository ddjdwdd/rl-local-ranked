"""One-click launcher helper: make sure RLBotServer runs and Rocket League is up in -rlbot mode, then go to the main menu.
Usage: python -I scripts/cold_start.py   (prints one status line per step; exit 0 = RL running and in the menus)."""
import subprocess, sys, threading, time
from pathlib import Path
from rlbot.managers import MatchManager

ROOT = Path(__file__).resolve().parent.parent
EXIT_RL_DIED = 2   # Rocket League vanished during startup (launcher/lifecycle.py retries once)


def running(name):
    out = subprocess.run(["tasklist", "/FI", f"IMAGENAME eq {name}"], capture_output=True, text=True).stdout
    return name.lower() in out.lower()


def start_server_detached():
    """Start RLBotServer ourselves, detached, output -> logs/rlbotserver.log. rlbot's own launcher uses shell=True and inherits the
    caller's stdout; when that caller (a terminal / background shell) dies, the server keeps running but stopped launching bots
    (seen live 2026-12-07 18:54; cause = dead output pipe is the likely explanation, UNVERIFIED)."""
    if running("RLBotServer.exe"):
        return
    import os
    # the real file lives on D:. %LOCALAPPDATA%\RLBot5 is a link to it only as seen from inside the Claude desktop app; a normal
    # session (e.g. the user double-clicking the launcher) sees an empty folder there (found 2026-12-07 21:55).
    exe = Path("D:/ranked mode/RLBot5_data/bin/RLBotServer.exe")      # arg = agent port 23234; RL itself stays on 23233
    if not exe.exists():
        exe = Path(os.environ["LOCALAPPDATA"]) / "RLBot5" / "bin" / "RLBotServer.exe"
    log = open(ROOT / "logs" / "rlbotserver.log", "ab")
    subprocess.Popen([str(exe), "23234"], cwd=str(exe.parent), stdout=log, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                     creationflags=subprocess.CREATE_NO_WINDOW | subprocess.CREATE_NEW_PROCESS_GROUP, close_fds=True)   # hidden console: bot processes
    for _ in range(50):                                                                    # inherit it -> no cmd windows (DETACHED gave each bot a visible cmd)
        if running("RLBotServer.exe"): break
        time.sleep(0.2)


def rl_died():
    if running("RocketLeague.exe"):
        return False
    print("rocket_league: the game closed or crashed during startup", flush=True)
    return True


def main():
    start_server_detached()
    mm = MatchManager()
    mm.ensure_server_started()
    print("rlbot_server: running", flush=True)
    if running("RocketLeague.exe"):
        print("rocket_league: already running (left as is)", flush=True)
        return 0
    # RLBotServer's own Epic launcher adds -nomovie (no loading screens); start the game ourselves without it (scripts/start_rl.py),
    # match configs use launcher = "NoLaunch". The warm-up match still connects RLBot and returns to the main menu as before.
    rc = subprocess.run([sys.executable, "-I", str(ROOT / "scripts" / "start_rl.py")]).returncode
    if rc != 0:
        return 1
    print("rocket_league: started -> warm-up match connects RLBotServer", flush=True)
    th = threading.Thread(target=lambda: mm.start_match(ROOT / "config" / "warmup_match.toml", wait_for_start=True), daemon=True)
    t0 = time.time(); th.start()
    while th.is_alive() and time.time() - t0 < 300:
        time.sleep(1)
        if rl_died():
            return EXIT_RL_DIED
    if th.is_alive():
        print("rocket_league: warm-up match did not start within 300 s", flush=True)
        return 1
    print(f"rocket_league: warm-up match started after {time.time() - t0:.0f} s", flush=True)
    mm.disconnect()
    # RLBot's ConsoleCommand "disconnect" did not leave the match (live test 2026-12-06), and BakkesMod rcon rejects
    # "unreal_command" (illegal_command). The plugin's own command file runs it via cvarManager->executeCommand, so wait
    # until BakkesMod has injected and the plugin is loaded, then queue it there.
    log = ROOT / "logs" / "ue3" / "plugin.log"
    start = log.stat().st_size if log.exists() else 0
    t0 = time.time()
    while time.time() - t0 < 180:
        if log.exists() and "LocalRankedPlugin loaded" in log.read_bytes()[start:].decode("utf-8", "replace"):
            break
        if rl_died():
            return EXIT_RL_DIED
        time.sleep(1)
    else:
        print("rocket_league: plugin not loaded within 180 s; leave the warm-up match manually (Esc > Leave)", flush=True)
        return 1
    time.sleep(3)   # commands queued right after a plugin load are lost; wait for registration
    with open(ROOT / "data" / "lr_cmd.txt", "a", encoding="utf-8") as f:
        f.write("unreal_command disconnect" + chr(10))
    print("rocket_league: plugin loaded -> queued 'unreal_command disconnect' (warm-up match -> main menu)", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
