from pathlib import Path
from meta_agent.roster import load_roster, spec_from_bot_toml
from meta_agent.router import Role


def write_bot(tmp_path, name="B", run="x86_64-pc-windows-msvc\\bot.exe --manual=Off", env=""):
    d = tmp_path / name
    (d / "x86_64-pc-windows-msvc").mkdir(parents=True)
    (d / "bot.toml").write_text(f"""[settings]
agent_id = "dev/{name}"
name = "{name}"
hivemind = true
run_command = '{run}'
{env}
""", encoding="utf-8")
    return d / "bot.toml"


def test_spec_resolves_exe_cwd_and_strips_manual_arg(tmp_path):
    spec = spec_from_bot_toml(write_bot(tmp_path), extra_args=["--no-ui"])
    exe = tmp_path / "B" / "x86_64-pc-windows-msvc" / "bot.exe"
    assert Path(spec.command[0]) == exe
    assert spec.command[1:] == ["--no-ui"]
    assert Path(spec.cwd) == exe.parent
    assert spec.agent_id == "dev/B" and spec.hivemind is True


def test_spec_reads_environment_table(tmp_path):
    p = write_bot(tmp_path, env='[settings.environment]\nVARIANT = "standard"')
    assert spec_from_bot_toml(p).env == {"VARIANT": "standard"}


def test_load_roster_maps_roles(tmp_path):
    a = write_bot(tmp_path, "A"); b = write_bot(tmp_path, "C")
    cfg = tmp_path / "roster.toml"
    cfg.write_text(f"""
[[child]]
role = "BASE"
bot_toml = '{a.as_posix()}'
args = ["--no-ui"]

[[child]]
role = "AERIAL"
bot_toml = '{b.as_posix()}'
""", encoding="utf-8")
    roster = load_roster(cfg)
    assert set(roster) == {Role.BASE, Role.AERIAL}
    assert roster[Role.BASE].command[1:] == ["--no-ui"]
    assert roster[Role.AERIAL].agent_id == "dev/C"
