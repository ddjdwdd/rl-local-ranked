"""Inspect live UE3 instances: python scripts/ue3_inst.py ClassName [ClassName...]  (members read from the class' property chain)"""
import sys, struct; sys.path.insert(0, "scripts")
import rlmem
u = rlmem.UE3(); P = u.p
H = {o: (outer, ni, num, cls) for o, outer, ni, num, cls in u.all_headers()}
nm = lambda o: u.name(H[o][1]) if o in H else None
cn = lambda o: nm(H[o][3]) if o in H else None
def members(c):
    out = {}
    while c and c in H:
        p = P.u64(c + 0x88)
        while p:
            if cn(p) != "Function":
                out.setdefault(nm(p), (cn(p), P.u32(p + 0x98), P.u32(p + 0xC8) if cn(p) == "BoolProperty" else P.u64(p + 0xC8)))
            p = P.u64(p + 0x60)
        c = P.u64(c + 0x80)   # SuperField
    return out
def fstr(a):
    ptr = P.u64(a); n = P.u32(a + 8)
    return P.read(ptr, n * 2).decode("utf-16le", "ignore").rstrip("\0") if ptr and n and n < 400 else ""
def show(o, m):
    r = {}
    for k, (t, off, x) in m.items():
        if t == "BoolProperty": r[k] = bool(P.u32(o + off) & x)
        elif t == "IntProperty": r[k] = struct.unpack("<i", P.read(o + off, 4))[0]
        elif t == "FloatProperty": r[k] = round(struct.unpack("<f", P.read(o + off, 4))[0], 2)
        elif t == "StrProperty": r[k] = fstr(o + off)
        elif t == "NameProperty": r[k] = u.name(P.u32(o + off))
        elif t == "ByteProperty": r[k] = P.read(o + off, 1)[0]
        elif t == "ObjectProperty":
            v = P.u64(o + off); r[k] = ("%s:%s" % (cn(v), nm(v))) if v in H else None
    return r
if __name__ == "__main__":
    for c in sys.argv[1:]:
        cls = [o for o in H if cn(o) == "Class" and nm(o) == c]
        if not cls: print(c, "no class"); continue
        m = members(cls[0]); xs = [o for o in H if cn(o) == c]
        print("==", c, len(xs), "instances;", len(m), "members")
        for o in xs[:20]: print(hex(o), nm(o), show(o, m))
