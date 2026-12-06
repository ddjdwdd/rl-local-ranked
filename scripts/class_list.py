import sys, re, io; sys.path.insert(0, "scripts")
import ue3_inst as I
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="ascii", errors="backslashreplace")
pat = re.compile(sys.argv[1], re.I)
for o in I.H:
    if I.cn(o) == "Class" and pat.search(I.nm(o)): print(I.nm(o))
