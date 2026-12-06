"""Benchmark real botpack bots behind the fake core at 120 Hz.
Usage: python scripts/bench_children.py <BotFolder> [bot.toml name] [seconds] [extra args...]"""
import sys, time, tomllib, statistics, shlex
from pathlib import Path
from meta_agent.child_host import ChildHost
from meta_agent.synth import make_field_info, make_game_packet, make_match_config, PLAYER_IDS

POOL = Path(r"D:\ranked mode\botpack")
folder = POOL / sys.argv[1]
toml_name = sys.argv[2] if len(sys.argv) > 2 else "bot.toml"
secs = float(sys.argv[3]) if len(sys.argv) > 3 else 15
extra = sys.argv[4:]
cfg_path = folder / toml_name
st = tomllib.loads(cfg_path.read_text(encoding="utf-8"))
s = st["settings"]
root = (cfg_path.parent / s.get("root_dir", ".")).resolve()
cmd = shlex.split(s["run_command"].replace("\\", "/"), posix=True); cmd = [c for c in cmd if not c.startswith("--manual")]
cmd[0] = str((root / cmd[0]).resolve()) if not Path(cmd[0]).is_absolute() else cmd[0]
cmd += extra
env_extra = {k: str(v) for k, v in st["settings"].get("environment", {}).items()}
mc = make_match_config(s["agent_id"], s["name"], hivemind=bool(s.get("hivemind", False)))
host = ChildHost(s["agent_id"], cmd, Path(cmd[0]).parent, mc, make_field_info(), 0, 0, PLAYER_IDS[0], env_extra, log_file=str(Path("D:/ranked mode/tmp") / (sys.argv[1].replace(" ", "_") + ".log")))
t0 = time.perf_counter()
try:
    host.start(timeout=float(__import__("os").environ.get("INIT_TIMEOUT", 120)))
except Exception as e:
    print(f"{sys.argv[1]}: START FAILED: {e!r}  cmd={cmd}")
    host.stop(); sys.exit(1)
print(f"{sys.argv[1]}: init {time.perf_counter() - t0:.1f}s cmd={cmd}")
period = 1 / 120
lat, missed = [], 0
sent_at = {}
nxt = time.perf_counter()
frame = 0
end = nxt + secs
while time.perf_counter() < end:
    frame += 1
    pkt = make_game_packet(frame)
    t_send = time.perf_counter()
    host.send_packet(pkt)
    # wait until next tick; collect any reply
    nxt += period
    got = None
    while True:
        now = time.perf_counter()
        inp = host.poll_input()
        if inp is not None and got is None:
            got = now - t_send
        if now >= nxt:
            break
        time.sleep(0.0003)
    if got is None:
        missed += 1
    else:
        lat.append(got * 1000)
host.stop()
if lat:
    lat.sort()
    q = lambda p: lat[min(len(lat) - 1, int(p * len(lat)))]
    print(f"{sys.argv[1]}: ticks={frame} replies={host.replies} missed_ticks={missed} "
          f"reply_ms p50={q(.5):.2f} p95={q(.95):.2f} p99={q(.99):.2f} max={lat[-1]:.2f}")
else:
    print(f"{sys.argv[1]}: no replies in {secs}s (ticks={frame})")
