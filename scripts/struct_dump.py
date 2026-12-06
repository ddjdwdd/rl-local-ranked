"""List fields of a ScriptStruct: python scripts/struct_dump.py StructName"""
import sys, io; sys.path.insert(0, "scripts")
import ue3_inst as I
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="ascii", errors="backslashreplace")
for s in [o for o in I.H if I.cn(o) == "ScriptStruct" and I.nm(o) == sys.argv[1]]:
    print("struct", hex(s), "size", I.P.u32(s + 0x90))
    p = I.P.u64(s + 0x88)
    while p:
        print("  ", I.nm(p), I.cn(p), "off", I.P.u32(p + 0x98), "size", I.P.u32(p + 0x74) * I.P.u32(p + 0x70))
        p = I.P.u64(p + 0x60)
