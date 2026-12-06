import sys, re; sys.path.insert(0, "scripts")
import ue3_inst as I
cls = [o for o in I.H if I.cn(o) == "Class" and I.nm(o) == sys.argv[1]][0]
pat = re.compile(sys.argv[2], re.I)
for k, v in I.members(cls).items():
    if pat.search(k): print(k, v[0], v[1])
