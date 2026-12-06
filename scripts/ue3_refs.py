"""List UObjects (fields/functions/classes) referenced by the UnrealScript bytecode of functions: ue3_refs.py Class.Function ..."""
import sys, struct; sys.path.insert(0, "scripts")
import ue3_inst as I
H, nm, cn, P = I.H, I.nm, I.cn, I.P
def find_fn(cls, fn):
    c = [o for o in H if cn(o) == "Class" and nm(o) == cls][0]
    while c:
        p = P.u64(c + 0x88)
        while p:
            if cn(p) == "Function" and nm(p) == fn: return p
            p = P.u64(p + 0x60)
        c = P.u64(c + 0x80)
for spec in sys.argv[1:]:
    cls, fn = spec.split(".")
    f = find_fn(cls, fn); sp = P.u64(f + 0x98); n = P.u32(f + 0xA0)
    d = P.read(sp, n); refs = []
    for i in range(0, n - 7):
        v = struct.unpack_from("<Q", d, i)[0]
        if v in H and v != f and 0x10000000000 < v < 0x7fff00000000:
            refs.append("%s:%s" % (cn(v), nm(v)))
    seen = []; [seen.append(r) for r in refs if r not in seen]
    print("==", spec, "script bytes", n, "refs", len(refs)); print("  " + "  ".join(seen))
