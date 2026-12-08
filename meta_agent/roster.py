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
    # native bots resolve ../../torch-archive relative to their executable's folder; Python bots (our v4 bridge) name their
    # script relative to root_dir, so they must start there
    cwd = root if exe.name.lower() == "python.exe" else exe.parent
    return ChildSpec(s["agent_id"], s["name"], cmd, str(cwd), env, bool(s.get("hivemind", False)))


def load_roster(path) -> dict:
    cfg = tomllib.loads(Path(path).read_text(encoding="utf-8"))
    out = {}
    for c in cfg["child"]:
        out[Role[c["role"]]] = spec_from_bot_toml(c["bot_toml"], c.get("args", []))
    return out


def pick_for_bot(match: dict, bot_name: str):
    """The rolled pick (opponent/teammate dict) this MetaBot instance plays: matched by display name, else the first opponent."""
    picks = list(match.get("opponents", [])) + list(match.get("teammates", []))
    for p in picks:
        if p.get("name") == bot_name:
            return p
    return picks[0] if picks else None


def load_archetype_roster(mapping: dict, archetype_id: str, mode: str = "1v1") -> dict:
    """Role -> ChildSpec for only the children this archetype uses (lazy spawning): 1-3 in 1v1, 1-2 in 2v2."""
    out = {}
    a = mapping["archetypes"][archetype_id]
    for c in a["children_2v2"] if mode == "2v2" else a["children"]:
        out[Role[c["role"]]] = spec_from_bot_toml(c["bot_toml"], c.get("args", []))
    return out
