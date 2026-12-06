"""Start a match, observe N seconds. Reports packet rate, CPU per process group, per-player stats and
flip-reset candidates (airborne has_double_jumped/has_dodged True->False). Usage: observe_match.py <match.toml> <secs> <out.json>"""
import sys, time, json, threading
from pathlib import Path
import psutil
from rlbot.managers import MatchManager
from rlbot import flat
OG = flat.AirState.OnGround

cfg, secs, out = Path(sys.argv[1]).resolve(), float(sys.argv[2]), Path(sys.argv[3])
mm = MatchManager()
pk = []
mm.rlbot_interface.packet_handlers.append(lambda p: pk.append(p))
th = threading.Thread(target=lambda: mm.start_match(cfg, wait_for_start=True), daemon=True); th.start()
t0 = time.time()
while th.is_alive() and time.time() - t0 < 300: time.sleep(0.5)
start_ok = not th.is_alive(); start_s = time.time() - t0
n0 = len(pk); t1 = time.time()
GROUPS = {"game": "RocketLeague", "server": "RLBotServer"}
def group(p):
    n = (p.info["name"] or "").lower()
    if n.startswith("rocketleague"): return "game"
    if n.startswith("rlbotserver"): return "server"
    if n in ("python.exe", "nexto.exe", "megabyte.exe", "rain.exe", "chronosv2.exe", "ducky.exe", "bot.exe") or "bot" in n or "gglbot" in n: return "bots"
    return None
procs = {}
for p in psutil.process_iter(["name"]):
    g = group(p)
    if g: p.cpu_percent(None); procs[p.pid] = (g, p)
cpu = {}
while time.time() - t1 < secs:
    time.sleep(1)
    tot = {}
    for pid, (g, p) in list(procs.items()):
        try: tot[g] = tot.get(g, 0) + p.cpu_percent(None)
        except Exception: pass
    for g, v in tot.items(): cpu.setdefault(g, []).append(v)
dur = time.time() - t1; got = pk[n0:]
res = {"match_started": start_ok, "start_s": round(start_s, 1), "seconds": round(dur, 1),
       "packets_per_s": round(len(got) / dur, 1), "cpu_pct_sum_over_cores": {g: {"mean": round(sum(v)/len(v), 1), "max": round(max(v), 1)} for g, v in cpu.items()},
       "cores": psutil.cpu_count(), "players": [], "flip_reset_candidates": []}
if got:
    names = [pl.name for pl in got[-1].players]
    for i, nm in enumerate(names):
        st = {"name": nm, "ticks_onground": 0, "ticks_air": 0, "max_z": 0.0, "touches": set(), "dodges": 0, "double_jumps": 0}
        prev = None
        for p in got:
            pl = p.players[i]
            z = pl.physics.location.z; st["max_z"] = max(st["max_z"], z)
            air = pl.air_state != OG; st["ticks_air" if air else "ticks_onground"] += 1
            st["touches"].add(round(pl.latest_touch.game_seconds, 3)) if pl.latest_touch else None
            if prev is not None:
                if pl.has_dodged and not prev.has_dodged: st["dodges"] += 1
                if pl.has_double_jumped and not prev.has_double_jumped: st["double_jumps"] += 1
                used = prev.has_dodged or prev.has_double_jumped
                if used and not (pl.has_dodged or pl.has_double_jumped) and pl.air_state != OG and prev.air_state != OG:
                    bz = p.balls[0].physics.location
                    d = ((bz.x-pl.physics.location.x)**2+(bz.y-pl.physics.location.y)**2+(bz.z-pl.physics.location.z)**2)**.5
                    res["flip_reset_candidates"].append({"player": nm, "t": round(p.match_info.seconds_elapsed, 2), "z": round(z), "ball_dist": round(d)})
            prev = pl
        st["touches"] = len(st["touches"]); st["max_z"] = round(st["max_z"]); res["players"].append(st)
    res["score"] = [(t.score if hasattr(t, "score") else None) for t in getattr(got[-1], "teams", [])]
out.write_text(json.dumps(res, indent=2)); print(json.dumps(res, indent=2), flush=True)
