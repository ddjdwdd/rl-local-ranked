"""Read-only helpers to inspect RocketLeague.exe memory (Windows ReadProcessMemory). Used for UE3 GNames/GObjects discovery."""
import ctypes, ctypes.wintypes as w, struct, subprocess, sys
WRITE = False
k32 = ctypes.WinDLL("kernel32", use_last_error=True)
k32.OpenProcess.restype = w.HANDLE
k32.ReadProcessMemory.argtypes = [w.HANDLE, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t, ctypes.POINTER(ctypes.c_size_t)]
class MBI(ctypes.Structure):
    _fields_ = [("BaseAddress", ctypes.c_void_p), ("AllocationBase", ctypes.c_void_p), ("AllocationProtect", w.DWORD), ("PartitionId", w.WORD),
                ("RegionSize", ctypes.c_size_t), ("State", w.DWORD), ("Protect", w.DWORD), ("Type", w.DWORD)]
k32.VirtualQueryEx.argtypes = [w.HANDLE, ctypes.c_void_p, ctypes.POINTER(MBI), ctypes.c_size_t]
def pid():
    out = subprocess.run(["powershell", "-NoProfile", "-Command", "(Get-Process RocketLeague).Id"], capture_output=True, text=True).stdout.strip()
    return int(out)
class Proc:
    def __init__(self):
        self.pid = pid(); self.h = k32.OpenProcess(0x0438 if WRITE else 0x0410, False, self.pid)  # VM_READ|QUERY_INFORMATION
        if not self.h: raise OSError(ctypes.get_last_error())
    def read(self, addr, n):
        buf = ctypes.create_string_buffer(n); got = ctypes.c_size_t()
        if not k32.ReadProcessMemory(self.h, ctypes.c_void_p(addr), buf, n, ctypes.byref(got)): return None
        return buf.raw[:got.value]
    def write(self, addr, data):
        n = ctypes.c_size_t(); k32.WriteProcessMemory.argtypes = [w.HANDLE, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t, ctypes.POINTER(ctypes.c_size_t)]
        return bool(k32.WriteProcessMemory(self.h, ctypes.c_void_p(addr), data, len(data), ctypes.byref(n)))
    def u64(self, a):
        b = self.read(a, 8); return struct.unpack("<Q", b)[0] if b and len(b) == 8 else None
    def u32(self, a):
        b = self.read(a, 4); return struct.unpack("<I", b)[0] if b and len(b) == 4 else None
    def regions(self, writable_only=False):
        a = 0; mbi = MBI()
        while a < 0x7FFFFFFFFFFF and k32.VirtualQueryEx(self.h, ctypes.c_void_p(a), ctypes.byref(mbi), ctypes.sizeof(mbi)):
            base = mbi.BaseAddress or 0
            if mbi.State == 0x1000 and not (mbi.Protect & 0x101) and (mbi.Protect & 0xFE):  # committed, not guard/noaccess, readable
                if not writable_only or (mbi.Protect & 0xCC): yield base, mbi.RegionSize, mbi.Protect, mbi.Type
            a = base + mbi.RegionSize
    def find_all(self, needle, writable_only=False, limit=50):
        res = []
        for base, size, prot, typ in self.regions(writable_only):
            off = 0
            while off < size:
                n = min(size - off, 64 << 20); d = self.read(base + off, n)
                if d:
                    i = d.find(needle)
                    while i != -1:
                        res.append(base + off + i)
                        if len(res) >= limit: return res
                        i = d.find(needle, i + 1)
                off += n
        return res
    def find_u64(self, value, limit=50):
        return self.find_all(struct.pack("<Q", value), limit=limit)
def module_base(name="RocketLeague.exe"):
    out = subprocess.run(["powershell", "-NoProfile", "-Command", f"(Get-Process RocketLeague).Modules | ?{{$_.ModuleName -eq '{name}'}} | %{{ '{{0}} {{1}}' -f $_.BaseAddress.ToInt64(), $_.ModuleMemorySize }}"], capture_output=True, text=True).stdout.split()
    return int(out[0]), int(out[1])

class UE3:
    """UE3 object walker. Offsets verified empirically 2026-12-06 (RL 64-bit Epic): GNames/GObjects headers at exe+0x2476938/+0x2476980,
    FNameEntry: index@+8, UTF-16 name@+0x18; UObject: vtbl@0 Outer@0x40 Name@0x48 Class@0x50 ObjectInternalInteger@0x38."""
    GNAMES_RVA, GOBJECTS_RVA = 0x2476938, 0x2476980
    def __init__(self):
        self.p = Proc(); self.eb, self.es = module_base()
        self.gn = self.p.u64(self.eb + self.GNAMES_RVA); self.nn = self.p.u32(self.eb + self.GNAMES_RVA + 8)
        self.go = self.p.u64(self.eb + self.GOBJECTS_RVA); self.no = self.p.u32(self.eb + self.GOBJECTS_RVA + 8)
        self.ptrs = struct.unpack(f"<{self.no}Q", self.p.read(self.go, self.no * 8))
        self._n = {}
    def name(self, i):
        if i in self._n: return self._n[i]
        e = self.p.u64(self.gn + i * 8); s = None
        if e:
            d = self.p.read(e + 0x18, 200)
            if d:
                j = 0
                while j < len(d) - 1 and d[j:j + 2] != b"\0\0": j += 2
                s = d[:j].decode("utf-16le", "replace")
        self._n[i] = s; return s
    def hdr(self, o):
        d = self.p.read(o, 0x60)
        if not d or len(d) < 0x60: return None
        outer, nidx, num, cls = struct.unpack_from("<QIIQ", d, 0x40)
        return {"addr": o, "outer": outer, "name_i": nidx, "num": num, "cls": cls}
    def oname(self, o):
        h = self.hdr(o) if o else None
        return self.name(h["name_i"]) if h else None
    def all_headers(self):
        out = []
        chunk = 2048
        for s in range(0, self.no, chunk):
            blk = []
            for o in self.ptrs[s:s + chunk]:
                blk.append((o, self.p.read(o, 0x60) if o else None))
            for o, d in blk:
                if d and len(d) == 0x60:
                    outer, nidx, num, cls = struct.unpack_from("<QIIQ", d, 0x40); out.append((o, outer, nidx, num, cls))
        return out
