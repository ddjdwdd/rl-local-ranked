"""Start a match via RLBotServer; report packet flow. Usage: python scripts/launch_match.py <match.toml> [seconds]"""
import sys, time, threading
from pathlib import Path
from rlbot.managers import MatchManager

cfg = Path(sys.argv[1]).resolve()
observe = float(sys.argv[2]) if len(sys.argv) > 2 else 10
mm = MatchManager()
count = [0]
mm.rlbot_interface.packet_handlers.append(lambda p: count.__setitem__(0, count[0] + 1))
t0 = time.time()
th = threading.Thread(target=lambda: mm.start_match(cfg, wait_for_start=True), daemon=True)
th.start()
while th.is_alive() and time.time() - t0 < 240:
    time.sleep(1)
print("match_started:", not th.is_alive(), "elapsed_s:", round(time.time() - t0, 1), flush=True)
c0 = count[0]; time.sleep(observe)
rate = (count[0] - c0) / observe
p = mm.packet
print(f"packets_per_s: {rate:.1f}  players: {len(p.players) if p else None}  phase: {p.match_info.match_phase if p else None}", flush=True)
