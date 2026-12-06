"""Find functions whose bytecode references a property/function: who_refs.py OwnerClass Member [Member...]"""
import sys, struct, io; sys.path.insert(0, "scripts")
import ue3_inst as I
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="ascii", errors="backslashreplace")
H, nm, cn, P = I.H, I.nm, I.cn, I.P
targets = {}
cls = [o for o in H if cn(o) == "Class" and nm(o) == sys.argv[1]][0]
for m in sys.argv[2:]:
    p = P.u64(cls + 0x88)
    while p:
        if nm(p) == m: targets[p] = m; break
        p = P.u64(p + 0x60)
print("targets", {hex(k): v for k, v in targets.items()})
for fn in [o for o in H if cn(o) == "Function"]:
    sp = P.u64(fn + 0x98); n = P.u32(fn + 0xA0)
    if not sp or n == 0 or n > 20000: continue
    try: code = P.read(sp, n)
    except Exception: continue
    for i in range(n - 7):
        v = struct.unpack_from("<Q", code, i)[0]
        if v in targets:
            outer = H[fn][0]
            print(nm(outer) if outer in H else "?", nm(fn), "->", targets[v]); break
