"""Every SSL+ bot (beat Kilobyte SSL in the headless ladder), plus Kilobyte SSL, Ripple v1.1, "?", Dice and Rain, against every other
one, best of 3, sides swapped.
Results: logs/bench/sim/round_robin.jsonl and round_robin.txt (table). Resumable: rerun to add bots that became SSL+.
Refuses to run with administrator rights (third-party bots in a folder Defender does not scan)."""
import ctypes
import itertools
import json
import subprocess
import sys
import threading
import zlib
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import bench_ladder as b  # noqa: E402
import sim_ladder as s  # noqa: E402

OUT = ROOT / "logs" / "bench" / "sim"
RESULTS = OUT / "round_robin.jsonl"
LOCK = threading.Lock()


def load():
    return [json.loads(x) for x in RESULTS.read_text(encoding="utf-8").splitlines()] if RESULTS.exists() else []


def play(job, bots):
    a, c, k = job
    blue, orange = (a, c) if k % 2 == 0 else (c, a)
    seed = zlib.crc32(f"{a}:{c}:{k}".encode())
    p = subprocess.run([sys.executable, str(ROOT / "scripts" / "sim_match.py"), bots[blue]["toml"], bots[orange]["toml"], "300",
                        str(seed), str(OUT / "logs" / f"rr_{a}_{c}_{k}")], capture_output=True, text=True, timeout=1500, cwd=ROOT)
    line = [x for x in p.stdout.splitlines() if x.startswith('{"score"')]
    if not line:
        print(f"{a} vs {c} #{k}: ERROR {(p.stderr.strip().splitlines() or ['no output'])[-1][:150]}", flush=True)
        return
    m = json.loads(line[-1])
    r = {"a": a, "b": c, "game": k, "blue": blue, "orange": orange, "score": m["score"], "mercy": m["mercy"],
         "goals": {blue: m["score"][0], orange: m["score"][1]}}
    with LOCK:
        with open(RESULTS, "a", encoding="utf-8") as f:
            f.write(json.dumps(r) + "\n")
        print(f"{bots[blue]['name']} {m['score'][0]}-{m['score'][1]} {bots[orange]['name']}", flush=True)


def table(rows, ids, bots):
    st = {i: {"series": 0, "games": 0, "gf": 0, "ga": 0, "lost_series": 0} for i in ids}
    cells = {}
    for a, c in itertools.combinations(ids, 2):
        games = [r for r in rows if {r["a"], r["b"]} == {a, c}]
        wa = sum(r["goals"][a] > r["goals"][c] for r in games)
        wc = len(games) - wa
        for me, other, won in ((a, c, wa), (c, a, wc)):
            st[me]["games"] += won
            st[me]["gf"] += sum(r["goals"][me] for r in games)
            st[me]["ga"] += sum(r["goals"][other] for r in games)
        if games:
            st[a if wa > wc else c]["series"] += 1
            st[c if wa > wc else a]["lost_series"] += 1
        cells[(a, c)] = (wa, wc)
    order = sorted(ids, key=lambda i: (st[i]["series"], st[i]["games"], st[i]["gf"] - st[i]["ga"]), reverse=True)
    lines = ["#  bot                  series  games  goals"]
    for n, i in enumerate(order, 1):
        x = st[i]
        lines.append(f"{n}  {bots[i]['name']:<20} {x['series']}-{x['lost_series']}     {x['games']:<5}  {x['gf']}-{x['ga']}")
    lines.append("")
    for (a, c), (wa, wc) in cells.items():
        lines.append(f"{bots[a]['name']} {wa}-{wc} {bots[c]['name']}")
    return "\n".join(lines) + "\n"


def main():
    if "--background" in sys.argv:
        ctypes.windll.user32.ShowWindow(ctypes.windll.kernel32.GetConsoleWindow(), 0)
        OUT.mkdir(parents=True, exist_ok=True)
        sys.stdout = sys.stderr = open(OUT / "round_robin.log", "w", encoding="utf-8", buffering=1)
    if ctypes.windll.shell32.IsUserAnAdmin():
        print("Not started: administrator rights.", flush=True)
        sys.exit(1)
    bots = {x["id"]: x for x in json.loads((ROOT / "config" / "bench_bots.json").read_text(encoding="utf-8"))["bots"]}
    bots["kilobyte_SSL"] = {"id": "kilobyte_SSL", "name": "Kilobyte SSL", "toml": b.kb_toml(22).as_posix()}
    extra = ["kilobyte_SSL", "v5_Ripple", "v5_QuestionMark", "v5_Dice", "v5_Rain"]          # user: also test these at the top
    ids = sorted({k for k, v in s.load().items() if (b.rank_of(v) or {}).get("rank") == "SSL+"} | set(extra))
    done = {(r["a"], r["b"], r["game"]) for r in load()}
    jobs = [(a, c, k) for k in range(3) for a, c in itertools.combinations(ids, 2) if (a, c, k) not in done]
    print(f"SSL group: {[bots[i]['name'] for i in ids]}; matches to play: {len(jobs)}", flush=True)
    with ThreadPoolExecutor(2) as ex:      # 2 at a time: the ladder and the real game share the CPU
        list(ex.map(lambda j: play(j, bots), jobs))
    (OUT / "round_robin.txt").write_text(table(load(), ids, bots), encoding="utf-8")
    print("DONE", flush=True)


if __name__ == "__main__":
    main()
