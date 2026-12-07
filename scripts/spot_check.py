"""Replay chosen headless-ladder matches in the REAL game (normal speed) -> logs/bench/spotcheck.jsonl.
Safe to run while scripts/sim_ladder.py is running: cleanup only touches what RLBotServer launched.
Usage: python scripts/spot_check.py <bot_id>:<level> ...
       <bot_id>:vs:<other_bot_id>   exhibition between two bench bots (first one blue; not part of any ladder)"""
import json
import sys
from pathlib import Path

import psutil

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import bench_ladder as b  # noqa: E402


def kill_server_bots():
    """only descendants of RLBotServer (never its console): the headless run's bots must survive."""
    for p in psutil.process_iter(["name"]):
        try:
            if (p.info["name"] or "").lower() == "rlbotserver.exe":
                for c in p.children(recursive=True):
                    if c.name().lower() not in ("rocketleague.exe", "conhost.exe"):
                        c.kill()
        except (psutil.Error, OSError):
            pass


def main(argv):
    if not any((p.info["name"] or "").lower() == "rlbotserver.exe" for p in psutil.process_iter(["name"])):
        sys.exit("RLBotServer is not running (start scripts/start_server_background.bat without admin rights first)")
    b.kill_bots = kill_server_bots
    b.GAME_SPEED = 1.0
    bots = {x["id"]: x for x in json.loads((ROOT / "config" / "bench_bots.json").read_text(encoding="utf-8"))["bots"]}
    out = ROOT / "logs" / "bench" / "spotcheck.jsonl"
    kilobyte = b.kb_toml
    for n, arg in enumerate(argv):
        if ":vs:" in arg:
            bot_id, other = arg.split(":vs:")
            b.kb_toml = lambda level, other=other: Path(bots[other]["toml"])
            r = b.play(bots[bot_id], 1, n)                 # level 1 puts the first bot on blue
            r.update(opponent=other, tier=None, level=None)
        else:
            bot_id, level = arg.rsplit(":", 1)
            b.kb_toml = kilobyte
            r = b.play(bots[bot_id], int(level), n)
        with open(out, "a", encoding="utf-8") as f:
            f.write(json.dumps(r) + "\n")
        print(json.dumps(r), flush=True)


if __name__ == "__main__":
    main(sys.argv[1:])
