"""Time every bench bot in a short headless clip (5 s of play vs Kilobyte B1) -> logs/bench/sim/speeds.json.
The bot is always blue, so its wait is measured first and in full."""
import json, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import bench_ladder as b  # noqa: E402

OUT = ROOT / "logs" / "bench" / "sim"


def probe(bot):
    try:
        p = subprocess.run([sys.executable, str(ROOT / "scripts" / "sim_match.py"), bot["toml"], b.kb_toml(1).as_posix(), "5", "7",
                            str(OUT / "probe" / bot["id"])], capture_output=True, text=True, timeout=420, cwd=ROOT)
        line = [x for x in p.stdout.splitlines() if x.startswith('{"score"')]
        if not line:
            return bot["id"], {"ok": False, "error": (p.stderr.strip().splitlines() or ["no output"])[-1][:160]}
        m = json.loads(line[-1])
        return bot["id"], {"ok": m["timeouts"][0] <= 0.005 * m["ticks"], "ms": m["ms_per_tick"][0], "touches": m["touches"][0], "timeouts": m["timeouts"][0]}
    except subprocess.TimeoutExpired:
        return bot["id"], {"ok": False, "error": "probe timeout"}


if __name__ == "__main__":
    bots = json.loads((ROOT / "config" / "bench_bots.json").read_text(encoding="utf-8"))["bots"]
    b.kb_toml(1); OUT.mkdir(parents=True, exist_ok=True)
    f = OUT / "speeds.json"                       # resumable: keep bots already timed OK, retry the rest
    res = {k: v for k, v in (json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}).items() if v.get("ok")}
    print(f"already timed: {len(res)}", flush=True)
    with ThreadPoolExecutor(5) as ex:
        for i, r in ex.map(probe, [x for x in bots if x["id"] not in res]):
            res[i] = r; print(i, r, flush=True)
            (OUT / "speeds.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    print("DONE", flush=True)
