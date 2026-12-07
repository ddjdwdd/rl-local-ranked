"""The Kilobyte ladder (same rules as scripts/bench_ladder.py) played headless in RocketSim, many matches at once.

Usage: python scripts/sim_ladder.py [--workers N] [bot_id ...]      (no ids = every bot in config/bench_bots.json)
Results: logs/bench/sim/ladder.jsonl + ranks.json (kept apart from the real-game results). Resumable.
data/bench_stop.flag stops after the running matches.
"""
import json
import subprocess
import sys
import threading
import time
import zlib
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import bench_ladder as b  # noqa: E402  (rules: plan_level, rank_of, TIERS, kb_toml, STOP)

OUT = ROOT / "logs" / "bench" / "sim"
RESULTS = OUT / "ladder.jsonl"
LOCK = threading.Lock()
MATCH_TIMEOUT = 1500


def load():
    out = {}
    if RESULTS.exists():
        for line in RESULTS.read_text(encoding="utf-8").splitlines():
            r = json.loads(line); out.setdefault(r["bot"], []).append(r)
    return out


def play(bot, level):
    k = sum(x["level"] == level and x["result"] in ("win", "loss") for x in load().get(bot["id"], []))   # rematch number
    bot_blue = (level + k) % 2 == 1
    kb = b.kb_toml(level).as_posix()
    blue, orange = (bot["toml"], kb) if bot_blue else (kb, bot["toml"])
    team = 0 if bot_blue else 1
    log_dir = OUT / "logs" / f"{bot['id']}_{level}"          # rematches overwrite the bot logs of the same level
    seed = zlib.crc32(f"{bot['id']}:{level}:{k}".encode() if k else f"{bot['id']}:{level}".encode())
    res = {"bot": bot["id"], "level": level, "tier": b.TIERS[level - 1], "bot_team": team, "seed": seed, "ts": int(time.time())}
    try:
        p = subprocess.run([sys.executable, str(ROOT / "scripts" / "sim_match.py"), blue, orange, "300", str(seed), str(log_dir)],
                           capture_output=True, text=True, timeout=MATCH_TIMEOUT, cwd=ROOT)
        line = [x for x in p.stdout.splitlines() if x.startswith('{"score"')]
        if not line:
            res.update(result="error", error=(p.stderr.strip().splitlines() or ["no output"])[-1][:200])
            return res
        m = json.loads(line[-1])
    except subprocess.TimeoutExpired:
        res.update(result="error", error="match timeout")
        return res
    margin = m["score"][team] - m["score"][1 - team]
    res.update(score=m["score"], margin=margin, mercy=m["mercy"], overtime=m["overtime"], game_s=m["game_s"], secs=m["secs"],
               touches=m["touches"][team], timeouts=m["timeouts"][team], result="win" if margin > 0 else "loss")
    if m["touches"][team] == 0:
        res.update(result="error", error="bot never touched the ball (broken?)")
    elif m["timeouts"][team] > 0.005 * m["ticks"]:
        res.update(result="error", error=f"bot did not answer {m['timeouts'][team]} ticks")
    return res


def write_ranks(bots):
    res = load()
    (OUT / "ranks.json").write_text(json.dumps({x["id"]: b.rank_of(res.get(x["id"], [])) for x in bots}, indent=2), encoding="utf-8")


def ladder(bot, all_bots):
    errors = 0
    while True:
        with LOCK:
            level = b.plan_level(load().get(bot["id"], []))
        if level is None or b.STOP.exists():
            break
        r = play(bot, level)
        with LOCK:
            with open(RESULTS, "a", encoding="utf-8") as f:
                f.write(json.dumps(r) + "\n")
            write_ranks(all_bots)
            print(json.dumps(r), flush=True)
        if r["result"] == "error":
            errors += 1
            if errors >= 2:
                print(f"{bot['id']}: 2 errors, skipping", flush=True); return
        else:
            errors = 0
    with LOCK:
        print(f"RANK {bot['id']}: {b.rank_of(load().get(bot['id'], []))}", flush=True)


def main(argv):
    workers = 6
    if argv[:1] == ["--workers"]:
        workers, argv = int(argv[1]), argv[2:]
    bots = json.loads((ROOT / "config" / "bench_bots.json").read_text(encoding="utf-8"))["bots"]
    OUT.mkdir(parents=True, exist_ok=True)
    byid = {x["id"]: x for x in bots}
    todo = [byid[i] for i in argv if i in byid] if argv else list(bots)      # given ids keep their order
    for level in range(1, 23):
        b.kb_toml(level)                       # write all ruler configs before threads start
    with ThreadPoolExecutor(workers) as ex:
        list(ex.map(lambda x: ladder(x, bots), todo))
    write_ranks(bots)
    print("DONE", flush=True)


if __name__ == "__main__":
    main(sys.argv[1:])
