"""Headless ladder for every bot: time them first, then v5 bots fastest first, then v4 bots fastest first (user order).
Refuses to run with administrator rights: the bots are third-party programs in a folder Defender does not scan."""
import ctypes, json, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "logs" / "bench" / "sim"


def order(bots, speeds):
    ok = [b for b in bots if speeds.get(b["id"], {}).get("ok")]
    return [b["id"] for b in sorted(ok, key=lambda b: (b["source"] != "v5 botpack", speeds[b["id"]]["ms"]))]


def main():
    if "--background" in sys.argv:                 # hide the console, write everything to logs/bench/sim/run.log
        ctypes.windll.user32.ShowWindow(ctypes.windll.kernel32.GetConsoleWindow(), 0)
        OUT.mkdir(parents=True, exist_ok=True)
        sys.stdout = sys.stderr = open(OUT / "run.log", "w", encoding="utf-8", buffering=1)
    if ctypes.windll.shell32.IsUserAnAdmin():
        print("Not started: this window has administrator rights. Run it from a normal (non-admin) window.", flush=True)
        sys.exit(1)
    print("running without administrator rights", flush=True)
    py = sys.executable
    io = {"stdout": sys.stdout, "stderr": subprocess.STDOUT} if "--background" in sys.argv else {}
    print("Timing every bot (a few minutes)...", flush=True)
    subprocess.run([py, "-u", str(ROOT / "scripts" / "sim_probe.py")], cwd=ROOT, check=True, **io)
    bots = json.loads((ROOT / "config" / "bench_bots.json").read_text(encoding="utf-8"))["bots"]
    speeds = json.loads((OUT / "speeds.json").read_text(encoding="utf-8"))
    ids = order(bots, speeds)
    print(f"Starting the ladder for {len(ids)} bots; not working in the simulator: "
          f"{[b['id'] for b in bots if b['id'] not in ids]}", flush=True)
    subprocess.run([py, "-u", str(ROOT / "scripts" / "sim_ladder.py"), "--workers", "6", *ids], cwd=ROOT, check=True, **io)


if __name__ == "__main__":
    main()
