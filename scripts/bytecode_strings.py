"""Find ASCII/UTF16 string constants in all UFunction bytecode matching a regex: bytecode_strings.py regex"""
import sys, re, struct, io; sys.path.insert(0, "scripts")
import ue3_inst as I
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="ascii", errors="backslashreplace")
H, nm, cn, P = I.H, I.nm, I.cn, I.P
pat = re.compile(sys.argv[1], re.I)
asc = re.compile(rb"[ -~]{4,80}")
for fn in [o for o in H if cn(o) == "Function"]:
    sp = P.u64(fn + 0x98); n = P.u32(fn + 0xA0)
    if not sp or n == 0 or n > 30000: continue
    try: code = P.read(sp, n)
    except Exception: continue
    hits = [m.group().decode() for m in asc.finditer(code) if pat.search(m.group().decode())]
    if hits:
        outer = H[fn][0]
        print((nm(outer) if outer in H else "?") + "." + nm(fn), sorted(set(hits))[:6])
