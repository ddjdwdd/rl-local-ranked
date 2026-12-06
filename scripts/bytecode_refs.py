"""Dump script bytecode size and every object reference inside a UFunction: python scripts/bytecode_refs.py Class Function"""
import sys, struct; sys.path.insert(0, "scripts")
import ue3_inst as I
cls_name, fn_name = sys.argv[1], sys.argv[2]
cls = [o for o in I.H if I.cn(o) == "Class" and I.nm(o) == cls_name][0]
fn = None; p = I.P.u64(cls + 0x88)
while p:
    if I.nm(p) == fn_name: fn = p; break
    p = I.P.u64(p + 0x60)
sp = I.P.u64(fn + 0x98); n = I.P.u32(fn + 0xA0)
print(cls_name, fn_name, "script len", n)
code = I.P.read(sp, n)
seen = []
for i in range(n - 7):
    v = struct.unpack_from("<Q", code, i)[0]
    if v in I.H and v:
        seen.append((i, I.cn(v), I.nm(v), I.nm(I.H[v][0]) if I.H[v][0] in I.H else None))
for s in seen: print(s)
