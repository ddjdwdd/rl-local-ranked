"""Run an RLBot v4 bot (bot.cfg) inside an RLBot v5 match via EvilRLBot's bridge (MIT, D:/ranked mode/vendor/EvilRLBot).
Usage (bot.toml run_command): .venv\Scripts\python.exe -u scripts\v4bridge.py "<path to v4 bot.cfg>"
The v5 side runs in this venv (rlbot v5); the v4 bot runs in a separate worker process in EvilRLBot's .venv-v4 (rlbot 1.68)."""
import os, runpy, sys
from pathlib import Path

EVIL = Path("D:/ranked mode/vendor/EvilRLBot")
SRC = EVIL / "build" / "windows-source"          # Windows overlay tree from scripts/prepare_windows_source.py
cfg = Path(sys.argv[1]).resolve()
os.environ["EVILRLBOT_V4_CONFIG"] = str(cfg)
os.environ["EVILRLBOT_V4_SOURCE"] = str(cfg)
os.environ.setdefault("EVILRLBOT_PYTHON_V4", str(EVIL / ".venv-v4-311" / "Scripts" / "python.exe"))
os.environ["LOCALAPPDATA"] = str(EVIL / "data")      # EvilRLBot logs/config default to %LOCALAPPDATA%\EvilRLBot on C: (disk rule: D:)
os.environ.setdefault("TEMP", "D:/ranked mode/tmp"); os.environ.setdefault("TMP", "D:/ranked mode/tmp")
sys.argv = [str(SRC / "src" / "v5_bridge.py")]
os.chdir(SRC)
runpy.run_path(str(SRC / "src" / "v5_bridge.py"), run_name="__main__")
