"""End-to-end Mux benchmark with real child bots at 120 Hz. Usage: python scripts/bench_mux.py [roster.toml] [seconds]"""
import sys, time, os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from meta_agent.child_host import ChildHost
from meta_agent.mux import Mux, MuxConfig
from meta_agent.roster import load_roster
from meta_agent.synth import make_field_info, make_game_packet, make_match_config, PLAYER_IDS

roster = load_roster(sys.argv[1] if len(sys.argv) > 1 else "config/roster_phase1.toml")
secs = float(sys.argv[2]) if len(sys.argv) > 2 else 20
mc = make_match_config("meta/ranked", "Meta")
hosts = {r: ChildHost(sp.agent_id, sp.command, sp.cwd, mc, make_field_info(), 0, 0, PLAYER_IDS[0], sp.env) for r, sp in roster.items()}
t0 = time.perf_counter()
with ThreadPoolExecutor(len(hosts)) as ex:
    list(ex.map(lambda h: h.start(timeout=180), hosts.values()))
print(f"children up in {time.perf_counter() - t0:.1f}s: {[r.name for r in hosts]}")
mux = Mux(hosts, MuxConfig(), 0)
step_ms, roles, period = [], {}, 1 / 120
nxt = time.perf_counter(); frame = 0; end = nxt + secs; late = 0
while time.perf_counter() < end:
    frame += 1
    # scenario cycles: ground play -> aerial ball w/ boost -> own-zone defense
    phase = (frame // 360) % 3
    ball = [(0, 1000, 93), (0, 1000, 900), (0, -3800, 93)][phase]
    car = [(0, 0, 17), (0, 0, 17), (0, -3500, 17)][phase]
    pkt = make_game_packet(frame, car_pos=car, ball_pos=ball)
    t = time.perf_counter()
    mux.step(pkt)
    d = (time.perf_counter() - t) * 1000
    step_ms.append(d); roles[mux.active_role.name] = roles.get(mux.active_role.name, 0) + 1
    nxt += period
    while time.perf_counter() < nxt:
        time.sleep(0.0002)
    if time.perf_counter() - nxt > period:
        late += 1
for h in hosts.values(): h.stop()
step_ms.sort(); q = lambda p: step_ms[min(len(step_ms) - 1, int(p * len(step_ms)))]
print(f"ticks={frame} late_ticks={late} roles={roles}")
print(f"mux.step ms: p50={q(.5):.3f} p95={q(.95):.3f} p99={q(.99):.3f} max={step_ms[-1]:.3f}")
print("child replies:", {r.name: h.replies for r, h in hosts.items()})
