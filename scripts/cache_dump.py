import sys, io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="ascii", errors="backslashreplace")
import sys, struct; sys.path.insert(0, "scripts")
import ue3_inst as I
cls = [o for o in I.H if I.cn(o) == "Class" and I.nm(o) == "PlaylistSkillCache_X"][0]
m = I.members(cls)
print({k: v for k, v in m.items() if v[0] in ("ArrayProperty", "IntProperty", "StructProperty")})
po = m["Players"][1]
for o in [o for o in I.H if I.cn(o) == "PlaylistSkillCache_X" and not I.nm(o).startswith("Default__")]:
    d = I.P.u64(o + po); n = I.P.u32(o + po + 8); mx = I.P.u32(o + po + 12)
    extra = {k: I.P.u32(o + v[1]) for k, v in m.items() if v[0] == "IntProperty"}
    line = "%s Players data=%x num=%d max=%d %s" % (hex(o), d, n, mx, extra)
    if d and n: line += " first=" + I.P.read(d, 132).hex()[:120]
    print(line)
print("--- element PlayerID bytes (rating+40, 72 bytes) ---")
for o in [o for o in I.H if I.cn(o) == "PlaylistSkillCache_X" and not I.nm(o).startswith("Default__")]:
    d = I.P.u64(o + po); n = I.P.u32(o + po + 8)
    for i in range(n):
        el = I.P.read(d + i * 136, 136) if False else None
    if d and n:
        for stride in (132, 136):
            pass
        for i in range(n):
            b = I.P.read(d + i * 132, 132)
            uid = b[40:112]
            sp = struct.unpack_from("<Q", uid, 48)[0]; ln = struct.unpack_from("<i", uid, 56)[0]
            s = I.P.read(sp, ln * 2).decode("utf-16le", "ignore") if sp and 0 < ln < 80 else ""
            print(hex(o), i, "uid=%x" % struct.unpack_from("<Q", uid, 0)[0], "plat", uid[64], "split", uid[7], "epicLen", ln, "epic[:4]", repr(s[:4]), "tail", uid[65:72].hex(), "pl", struct.unpack_from("<i", b, 32)[0], "mmr", struct.unpack_from("<f", b, 28)[0])
