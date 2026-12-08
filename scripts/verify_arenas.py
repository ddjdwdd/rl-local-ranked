"""Check that every map in config/arenas.json exists on disk and (with --run) loads in the running game.

  python scripts/verify_arenas.py            dry run: file check + writes one match file per map, touches nothing
  python scripts/verify_arenas.py --run      starts a human-only match on each map through RLBotServer, checks that
                                             game packets flow, screenshots the game window (no keys, no clicks)
  python scripts/verify_arenas.py --run --apply   also writes verified_in_game true/false per map into config/arenas.json
  --only Stadium_P,cs_p                       limit to some maps

Report: logs/arena_check.json, screenshots logs/screenshots/arena_<id>.jpg.
Needs Rocket League running with -rlbot and RLBotServer, and the player in the menus (not in a ranked match).
"""
import argparse
import json
import os
import sys
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MAPS_DIR = Path("D:/epic/rocketleague/TAGame/CookedPCConsole")
WORK = ROOT / "runtime" / "arena_check"
REPORT = ROOT / "logs" / "arena_check.json"
START_TIMEOUT_S = 120
OBSERVE_S = 5


def match_toml(map_id):
    return "\n".join([
        "[rlbot]", 'launcher = "NoLaunch"', "auto_start_agents = true", "wait_for_agents = true", "",
        "[match]", 'game_mode = "Soccar"', f'game_map_upk = "{map_id}"', "skip_replays = true",
        "start_without_countdown = true", 'existing_match_behavior = "Restart"', "enable_rendering = false",
        "enable_state_setting = false", "",
        "[[cars]]", "team = 0", 'type = "human"', ""])


def file_check(arenas):
    files = {f.lower(): f for f in os.listdir(MAPS_DIR)}
    return {a["id"]: files.get(a["id"].lower() + ".upk") for a in arenas}


def load_check(mm, map_id, toml_path):
    """Start the match and report whether packets flow. Returns a result dict."""
    count = [0]
    handler = lambda p: count.__setitem__(0, count[0] + 1)  # noqa: E731
    mm.rlbot_interface.packet_handlers.append(handler)
    try:
        started = threading.Event()
        error = []

        def go():
            try:
                mm.start_match(toml_path, wait_for_start=True)
                started.set()
            except Exception as exc:  # reported, not raised: one bad map must not stop the run
                error.append(repr(exc))

        t0 = time.time()
        threading.Thread(target=go, daemon=True).start()
        started.wait(START_TIMEOUT_S)
        load_s = round(time.time() - t0, 1)
        c0 = count[0]
        time.sleep(OBSERVE_S)
        rate = (count[0] - c0) / OBSERVE_S
        packet = mm.packet
        ok = started.is_set() and rate > 30 and packet is not None
        return {"started": started.is_set(), "load_s": load_s, "packets_per_s": round(rate, 1),
                "phase": str(packet.match_info.match_phase) if packet else None, "error": error[0] if error else None,
                "ok": ok}
    finally:
        mm.rlbot_interface.packet_handlers.remove(handler)


def screenshot(map_id):
    sys.path.insert(0, str(ROOT / "scripts"))
    import gemini_claude_bridge as bridge  # window lookup + capture only; this never sends input
    hwnd = bridge.find_rl_window()
    if not hwnd:
        return None
    path = bridge.capture(bridge.client_rect(hwnd))
    if not path:
        return None
    target = ROOT / "logs" / "screenshots" / f"arena_{map_id}.jpg"
    os.replace(path, target)
    return str(target.relative_to(ROOT))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", action="store_true")
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--only", default="")
    args = ap.parse_args()

    cfg_path = ROOT / "config" / "arenas.json"
    cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
    only = {x.strip().lower() for x in args.only.split(",") if x.strip()}
    arenas = [a for a in cfg["arenas"] if not only or a["id"].lower() in only]
    on_disk = file_check(arenas)
    WORK.mkdir(parents=True, exist_ok=True)
    report = {"checked_at": time.strftime("%Y-%m-%d %H:%M:%S"), "ran_in_game": args.run, "maps": {}}

    mm = None
    if args.run:
        from rlbot.managers import MatchManager
        mm = MatchManager()
    try:
        for a in arenas:
            entry = {"name": a["name"], "file": on_disk[a["id"]]}
            toml_path = WORK / f"{a['id']}.toml"
            toml_path.write_text(match_toml(a["id"]), encoding="utf-8", newline="\n")
            if args.run and entry["file"]:
                entry.update(load_check(mm, a["id"], toml_path))
                entry["screenshot"] = screenshot(a["id"])
            report["maps"][a["id"]] = entry
            print(a["id"], json.dumps(entry), flush=True)
    finally:
        if mm:
            try:
                mm.stop_match()
            finally:
                mm.disconnect()

    REPORT.write_text(json.dumps(report, indent=1), encoding="utf-8")
    if args.run and args.apply:
        for a in cfg["arenas"]:
            result = report["maps"].get(a["id"])
            if result is not None:
                a["verified_in_game"] = bool(result.get("ok"))
        cfg_path.write_text(json.dumps(cfg, indent=2) + "\n", encoding="utf-8")
        print("updated", cfg_path)
    missing = [k for k, v in on_disk.items() if not v]
    print(f"{len(arenas)} maps, {len(arenas) - len(missing)} on disk" + (f", MISSING: {missing}" if missing else ""))
    return 1 if missing else 0


if __name__ == "__main__":
    sys.exit(main())
