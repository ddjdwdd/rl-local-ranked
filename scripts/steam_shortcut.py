"""Point the Steam non-Steam shortcut 'RL Local Ranked' at the launcher, so the game runs under Steam Input (user 2026-12-12).

Steam Input reaches a non-Steam game only if Steam started it (or a process Steam started spawned it): the launcher is
started from this shortcut, and scripts/start_rl.py starts the -rlbot game as its child.

Edits <Steam>/userdata/<id>/config/shortcuts.vdf (binary KeyValues). Steam keeps that file in memory and rewrites it, so
this refuses to run while steam.exe is running. A backup is written next to the file first.
Usage: python -I scripts/steam_shortcut.py [--dry-run]
"""
import shutil
import struct
import subprocess
import sys
import time
import winreg
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
NAME = "RL Local Ranked"
EXE = str(ROOT / ".venv" / "Scripts" / "pythonw.exe")
START_DIR = str(ROOT)
OPTIONS = f'"{ROOT / "launcher" / "app.py"}"'


# ---------------------------------------------------------------- binary KeyValues
def _cstr(b, i):
    j = b.index(b"\x00", i)
    return b[i:j].decode("utf-8"), j + 1


def parse(b, i=0):
    """dict of the map starting at b[i]; returns (dict, next index). Keeps insertion order."""
    out = {}
    while True:
        t = b[i]; i += 1
        if t == 0x08:
            return out, i
        key, i = _cstr(b, i)
        if t == 0x00:
            out[key], i = parse(b, i)
        elif t == 0x01:
            out[key], i = _cstr(b, i)
        elif t == 0x02:
            out[key] = ("int", struct.unpack_from("<I", b, i)[0]); i += 4
        else:
            raise ValueError(f"unknown KeyValues type {t:#x} at {i - 1}")


def dump(d):
    b = bytearray()
    for k, v in d.items():
        if isinstance(v, dict):
            b += b"\x00" + k.encode() + b"\x00" + dump(v) + b"\x08"
        elif isinstance(v, tuple):
            b += b"\x02" + k.encode() + b"\x00" + struct.pack("<I", v[1])
        else:
            b += b"\x01" + k.encode() + b"\x00" + v.encode() + b"\x00"
    return bytes(b)


def load_vdf(path):
    b = Path(path).read_bytes()
    assert b[0] == 0x00, "not a binary shortcuts.vdf"
    key, i = _cstr(b, 1)
    d, i = parse(b, i)
    assert b[i] == 0x08, "trailing data"
    return {key: d}


def save_bytes(root):
    (key, d), = root.items()
    return b"\x00" + key.encode() + b"\x00" + dump(d) + b"\x08" + b"\x08"


# ---------------------------------------------------------------- shortcut
def steam_dirs():
    k = winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam")
    steam = Path(winreg.QueryValueEx(k, "SteamPath")[0])
    return sorted((steam / "userdata").glob("*/config/shortcuts.vdf"))


def steam_running():
    out = subprocess.run(["tasklist", "/FI", "IMAGENAME eq steam.exe"], capture_output=True, text=True).stdout
    return "steam.exe" in out.lower()


def fix(root):
    sc = root["shortcuts"]
    entry = next((e for e in sc.values() if e.get("AppName", e.get("appname")) == NAME), None)
    if entry is None:
        appid = (zlib.crc32((f'"{EXE}"' + NAME).encode()) | 0x80000000) & 0xFFFFFFFF
        entry = {"appid": ("int", appid), "AppName": NAME, "Exe": "", "StartDir": "", "icon": "", "ShortcutPath": "",
                 "LaunchOptions": "", "IsHidden": ("int", 0), "AllowDesktopConfig": ("int", 1),
                 "AllowOverlay": ("int", 1), "OpenVR": ("int", 0), "Devkit": ("int", 0), "DevkitGameID": "",
                 "DevkitOverrideAppID": ("int", 0), "LastPlayTime": ("int", 0), "FlatpakAppID": "", "sortas": "",
                 "tags": {}}
        sc[str(len(sc))] = entry
    entry["Exe"] = f'"{EXE}"'
    entry["StartDir"] = START_DIR
    entry["LaunchOptions"] = OPTIONS
    entry["AllowOverlay"] = ("int", 1)
    entry["AllowDesktopConfig"] = ("int", 1)
    return entry


def main(argv):
    dry = "--dry-run" in argv
    files = steam_dirs()
    if not files:
        print("steam_shortcut: no userdata/*/config/shortcuts.vdf found"); return 1
    if steam_running() and not dry:
        print("steam_shortcut: Steam is running - close Steam first (it would overwrite the file)"); return 2
    for f in files:
        root = load_vdf(f)
        assert save_bytes(root) == f.read_bytes(), "round-trip mismatch, refusing to write"
        e = fix(root)
        print(f"{f}: Exe={e['Exe']} StartDir={e['StartDir']} LaunchOptions={e['LaunchOptions']}")
        if not dry:
            shutil.copy2(f, f.with_name(f"shortcuts.vdf.bak_{time.strftime('%Y%m%d_%H%M%S')}"))
            f.write_bytes(save_bytes(root))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
