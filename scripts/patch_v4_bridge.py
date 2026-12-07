"""Patch EvilRLBot's v4 bridge: v4 BallPrediction is 360 slices at 60 Hz, v5 sends 720 at 120 Hz (measured live
2026-12-07). Send every 2nd slice as raw floats (v4 Slice = 13 contiguous floats, 52 bytes) and memmove it in the worker."""
from pathlib import Path

EVIL = Path("D:/ranked mode/vendor/EvilRLBot")
BRIDGES = [EVIL / "build/windows-source/src/v5_bridge.py", EVIL / "ports/windows/overrides/src/v5_bridge.py"]
WORKERS = [EVIL / "build/windows-source/v4_runtime/worker.py", EVIL / "ports/windows/overrides/v4_runtime/worker.py"]

OLD_BRIDGE_START = "def _prediction_to_v4_data(prediction):"
OLD_BRIDGE_END = "def _match_to_v4_data(match):"
NEW_BRIDGE = '''def _prediction_to_v4_data(prediction):
    # rl-local-ranked patch: v4 bots index 60 Hz slices (360 slots); v5 sends 720 slices at 120 Hz. Copying the first
    # 360 showed bots only half as far ahead. Take every 2nd slice, packed as the v4 Slice layout (13 floats).
    from array import array
    raw = array("f")
    for s in prediction.slices[1::2]:
        p = s.physics
        loc, rot, vel, ang = p.location, p.rotation, p.velocity, p.angular_velocity
        raw.extend((loc.x, loc.y, loc.z, rot.pitch if rot else 0.0, rot.yaw if rot else 0.0, rot.roll if rot else 0.0,
                    vel.x, vel.y, vel.z, ang.x, ang.y, ang.z, s.game_seconds))
    return {"raw": raw.tobytes()}


'''
OLD_WORKER = '''    out = BallPrediction()
    slices = data.get("slices", ())'''
NEW_WORKER = '''    out = BallPrediction()
    raw = data.get("raw")
    if raw is not None:   # rl-local-ranked patch: pre-packed 60 Hz slices from the bridge
        import ctypes
        n = min(len(raw) // 52, len(out.slices))
        ctypes.memmove(out.slices, raw, n * 52)
        out.num_slices = n
        return out
    slices = data.get("slices", ())'''

for f in BRIDGES:
    s = f.read_text(encoding="utf-8")
    i, j = s.index(OLD_BRIDGE_START), s.index(OLD_BRIDGE_END)
    assert s.count(OLD_BRIDGE_START) == 1 and i < j
    f.write_text(s[:i] + NEW_BRIDGE + s[j:], encoding="utf-8")
    print("patched", f.relative_to(EVIL))
for f in WORKERS:
    s = f.read_text(encoding="utf-8")
    assert s.count(OLD_WORKER) == 1, f
    f.write_text(s.replace(OLD_WORKER, NEW_WORKER), encoding="utf-8")
    print("patched", f.relative_to(EVIL))
