"""Start Rocket League (Epic) in RLBot mode WITHOUT -nomovie, so the game's own loading screens play (user decision 2026-12-07).

RLBotServer's built-in Epic launcher hard-codes "-nomovie" (string found in RLBotServer.exe). It starts the game through
the Epic launcher URL and then restarts it with "-rlbot RLBot_ControllerURL=127.0.0.1:23233 RLBot_PacketSendRate=240
-nomovie" added (inferred from RLBotServer.exe strings + the running game's command line). This script does the same
without -nomovie; the match configs use launcher = "NoLaunch" so RLBotServer does not start or restart the game itself.

The Epic login arguments of the first instance are only kept in memory and passed to the restarted game; never printed or saved.
Usage: python -I scripts/start_rl.py   (exit 0 = RocketLeague.exe running in -rlbot mode)
"""
import subprocess, sys, time
import psutil

EPIC_URL = ("com.epicgames.launcher://apps/9773aa1aa54f4f7b80e44bef04986cea%3A530145df28a24424923f5828cc9031a1"
            "%3ASugar?action=launch&silent=true")   # same URL RLBotServer uses
RLBOT_ARGS = ["-rlbot", "RLBot_ControllerURL=127.0.0.1:23233", "RLBot_PacketSendRate=240"]   # RLBotServer's args minus -nomovie


def rl_procs():
    return [p for p in psutil.process_iter(["name"]) if (p.info["name"] or "").lower() == "rocketleague.exe"]


def main():
    procs = rl_procs()
    if procs:
        args = procs[0].cmdline()
        mode = "-rlbot" + (" -nomovie" if "-nomovie" in args else "") if "-rlbot" in args else "normal (no -rlbot)"
        print(f"rocket_league: already running, mode {mode} (left as is)", flush=True)
        return 0 if "-rlbot" in args else 1
    print("rocket_league: launching via Epic launcher", flush=True)
    __import__("os").startfile(EPIC_URL)   # not "cmd /c start": cmd cut the URL at '&' ("'silent' is not recognized", 2026-12-08)
    t0 = time.time(); first = None
    while time.time() - t0 < 180:
        ps = rl_procs()
        if ps:
            first = ps[0]
            try:
                args = first.cmdline()
                if len(args) > 1: break
            except psutil.Error:
                pass
        time.sleep(0.2)
    else:
        print("rocket_league: Epic did not start RocketLeague.exe within 180 s", flush=True)
        return 1
    exe = args[0]
    keep = [a for a in args[1:] if a not in ("-nomovie",)]
    # The Epic launch runs the EAC bootstrapper RocketLeague_EAC.exe, which shows 'Startfehler 10009' when its child is killed:
    # close the bootstrapper first (seen live 2026-12-07; the restarted -rlbot game is independent of it).
    for p in psutil.process_iter(["name"]):
        if (p.info["name"] or "").lower() == "rocketleague_eac.exe":
            try: p.kill()
            except psutil.Error: pass
    first.kill()
    try: first.wait(15)
    except psutil.Error: pass
    print(f"rocket_league: Epic instance started after {time.time() - t0:.0f} s, restarting it in RLBot mode without -nomovie", flush=True)
    subprocess.Popen([exe] + RLBOT_ARGS + keep, cwd=str(__import__("pathlib").Path(exe).parent),
                     creationflags=subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP, close_fds=True)
    t1 = time.time()
    while time.time() - t1 < 60:
        if rl_procs(): print("rocket_league: running in -rlbot mode (no -nomovie)", flush=True); return 0
        time.sleep(0.5)
    print("rocket_league: restarted game did not appear within 60 s", flush=True)
    return 1


if __name__ == "__main__":
    sys.exit(main())
