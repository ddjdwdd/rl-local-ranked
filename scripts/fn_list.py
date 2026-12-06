"""List functions of classes (own + parent chain stops at Object): fn_list.py Class [filterRegex]"""
import sys, re, io; sys.path.insert(0, "scripts")
import ue3_inst as I
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="ascii", errors="backslashreplace")
pat = re.compile(sys.argv[2] if len(sys.argv) > 2 else ".", re.I)
c = [o for o in I.H if I.cn(o) == "Class" and I.nm(o) == sys.argv[1]][0]
while c and I.nm(c) not in ("Object",):
    p = I.P.u64(c + 0x88); out = []
    while p:
        if I.cn(p) == "Function" and pat.search(I.nm(p)): out.append(I.nm(p))
        p = I.P.u64(p + 0x60)
    if out: print(I.nm(c) + ":", ", ".join(out))
    c = I.P.u64(c + 0x80)
