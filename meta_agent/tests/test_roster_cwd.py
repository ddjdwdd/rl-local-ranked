from pathlib import Path

from meta_agent.roster import spec_from_bot_toml


def _toml(tmp_path, root_dir, run_command):
    p = tmp_path / "bot.toml"
    p.write_text(f'[settings]\nagent_id = "x/y"\nname = "Y"\nroot_dir = "{root_dir}"\nrun_command = \'{run_command}\'\n',
                 encoding="utf-8")
    return p


def test_python_bot_starts_in_root_dir(tmp_path):
    root = tmp_path.as_posix()
    spec = spec_from_bot_toml(_toml(tmp_path, root, r".venv\Scripts\python.exe -u scripts\v4bridge.py a.cfg"))
    assert Path(spec.cwd) == tmp_path.resolve()
    assert spec.command[1:3] == ["-u", "scripts/v4bridge.py"]


def test_native_bot_starts_next_to_its_exe(tmp_path):
    spec = spec_from_bot_toml(_toml(tmp_path, ".", r"x86_64-pc-windows-msvc\\bot.exe"))
    assert Path(spec.cwd) == (tmp_path / "x86_64-pc-windows-msvc").resolve()


def test_real_v4_mapping_entry_resolves_its_script():
    spec = spec_from_bot_toml("D:/ranked mode/v4bots/v4_Nexto_EZ/bot.toml")
    assert (Path(spec.cwd) / spec.command[2]).is_file()
