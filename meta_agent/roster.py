"""Turns RLBot v5 bot.toml files + a roster file into launchable child specs."""
import shlex
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

from meta_agent.router import Role


@dataclass
class ChildSpec:
    agent_id: str
    name: str
    command: list
    cwd: str
    env: dict = field(default_factory=dict)
    hivemind: bool = False


def spec_from_bot_toml(bot_toml, extra_args=()) -> ChildSpec:
    path = Path(bot_toml)
    s = tomllib.loads(path.read_text(encoding="utf-8"))["settings"]
    root = (path.parent / s.get("root_dir", ".")).resolve()
    cmd = shlex.split(s["run_command"].replace("\\", "/"), posix=True)
    cmd = [c for c in cmd if not c.startswith("--manual")]
    exe = Path(cmd[0])
    exe = exe if exe.is_absolute() else (root / exe).resolve()
    cmd = [str(exe)] + cmd[1:] + list(extra_args)
    env = {k: str(v) for k, v in s.get("environment", {}).items()}
    # bots resolve ../../torch-archive relative to their executable's folder
    return ChildSpec(s["agent_id"], s["name"], cmd, str(exe.parent), env, bool(s.get("hivemind", False)))


def load_roster(path) -> dict:
    cfg = tomllib.loads(Path(path).read_text(encoding="utf-8"))
    out = {}
    for c in cfg["child"]:
        out[Role[c["role"]]] = spec_from_bot_toml(c["bot_toml"], c.get("args", []))
    return out
