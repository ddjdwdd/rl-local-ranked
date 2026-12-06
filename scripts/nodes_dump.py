import sys; sys.path.insert(0, "scripts")
import ue3_inst as I
seen = {}
for o in I.H:
    c = I.cn(o)
    if c and "MenuTreeNode" in c and not I.nm(o).startswith("Default__"):
        seen.setdefault(c, []).append(I.u.name(I.P.u32(o + 96)))
for c, v in seen.items(): print(c, v[:40])
