"""Wrap the legacy RLBot v4 Python bots (D:/ranked mode/vendor/RLBotPack) as RLBot v5 bots via scripts/v4bridge.py:
writes D:/ranked mode/v4bots/<id>/bot.toml, checks each bot module imports in the v4 venv (Python 3.11), and adds the
working ones to config/bench_bots.json. Skipped: non-Python bots (C#/Java/Kotlin/Scratch runtimes not installed),
scripts/mutators/minigames, mirror bots, and v4 copies of bots already benched from the v5 botpack."""
import configparser, json, re, subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PACK = Path("D:/ranked mode/vendor/RLBotPack/RLBotPack")
OUT = Path("D:/ranked mode/v4bots")
PY = Path("D:/ranked mode/vendor/EvilRLBot/.venv-v4-311/Scripts/python.exe")
SKIP_NAMES = {"Beast from the East", "Element", "Necto", "Nexto", "Nexto (Toxic!)", "Noob Black", "TensorBot",   # in v5 pack
              "Mirror Bot", "Dojo"}                                                                            # not players
# raw string: "\v" in a normal string is a vertical tab; cmd.exe (RLBotServer launcher) needs backslashes
BRIDGE_CMD = r".venv\Scripts\python.exe -u scripts\v4bridge.py"
IMPORT_CHECK = ("import sys,importlib.util,os; f=sys.argv[1]; d=os.path.dirname(f); os.chdir(d); sys.path.insert(0,d); "
                "s=importlib.util.spec_from_file_location('botmod', f); m=importlib.util.module_from_spec(s); "
                "sys.modules['botmod']=m; s.loader.exec_module(m); print('IMPORT_OK')")


def main():
    found, skipped = [], []
    for cfg in sorted(PACK.rglob("*.cfg")):
        c = configparser.ConfigParser(strict=False, interpolation=None)
        try:
            c.read_string(cfg.read_text(encoding="utf-8", errors="ignore"))
        except configparser.Error:
            continue
        if not c.has_section("Locations") or cfg.name.startswith("_"):
            continue
        name = c.get("Locations", "name", fallback="").strip()
        pyf = c.get("Locations", "python_file", fallback="").strip()
        lang = c.get("Details", "language", fallback="").strip().lower() if c.has_section("Details") else ""
        if not pyf or not name:
            continue
        if any(x in lang for x in ("c#", "java", "kotlin", "scratch")):
            skipped.append((name, "language " + lang)); continue
        if name in SKIP_NAMES:
            skipped.append((name, "duplicate / not a player")); continue
        mod = (cfg.parent / pyf.replace("\\", "/")).resolve()
        if not mod.exists():
            skipped.append((name, "python_file missing")); continue
        try:
            r = subprocess.run([str(PY), "-c", IMPORT_CHECK, str(mod)], capture_output=True, text=True, timeout=240)
            ok = "IMPORT_OK" in r.stdout
            why = "" if ok else (r.stderr.strip().splitlines() or ["?"])[-1][:140]
        except subprocess.TimeoutExpired:
            ok, why = False, "import timeout"
        if not ok:
            skipped.append((name, "import failed: " + why)); continue
        bid = "v4_" + re.sub(r"[^A-Za-z0-9]+", "_", name).strip("_")
        d = OUT / bid; d.mkdir(parents=True, exist_ok=True)
        (d / "bot.toml").write_text(
            "[settings]\n"
            f'agent_id = "v4bridge/{bid}"\n'
            f"name = {json.dumps(name[:31])}\n"
            'root_dir = "D:/ranked mode/rl-local-ranked"\n'
            f"run_command = '{BRIDGE_CMD} \"{cfg.resolve().as_posix()}\"'\n"
            "\n[details]\n"
            'description = "RLBot v4 bot through the v4->v5 bridge"\n'
            'language = "Python"\n', encoding="utf-8", newline="\n")
        found.append({"id": bid, "name": name, "toml": (d / "bot.toml").as_posix(), "source": "v4 RLBotPack"})
    reg = ROOT / "config" / "bench_bots.json"
    data = json.loads(reg.read_text(encoding="utf-8"))
    data["bots"] = [b for b in data["bots"] if b["source"] != "v4 RLBotPack"] + found
    reg.write_text(json.dumps(data, indent=1), encoding="utf-8")
    (ROOT / "logs" / "bench").mkdir(parents=True, exist_ok=True)
    (ROOT / "logs" / "bench" / "v4_import_report.txt").write_text(
        "\n".join([f"OK   {b['name']}" for b in found] + [f"SKIP {n}: {w}" for n, w in skipped]) + "\n", encoding="utf-8")
    print(f"wrapped {len(found)}, skipped {len(skipped)}")
    for n, w in skipped:
        print(f"SKIP {n}: {w}")


if __name__ == "__main__":
    main()
