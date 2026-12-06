"""MetaBot vs Kilobyte at rising ranks. Usage: ladder.py <secs_per_level> <level,level,...>
Kilobyte --skill: 1..21 = Bronze I .. Grand Champion III, 22 = SSL (from GGLBot --help)."""
import sys, json, subprocess, time, os
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
KB = Path("D:/ranked mode/botpack/KilobyteReduced")
TIERS = ["B1","B2","B3","S1","S2","S3","G1","G2","G3","P1","P2","P3","D1","D2","D3","C1","C2","C3","GC1","GC2","GC3","SSL"]
secs = sys.argv[1]; levels = [int(x) for x in sys.argv[2].split(",")]
base = (ROOT / "config/matches/test_meta_vs_psyonix.toml").read_text(encoding="utf-8").split("[[cars]]")[0]
env = dict(os.environ, TEMP="D:/ranked mode/tmp", TMP="D:/ranked mode/tmp", PYTHONPATH=str(ROOT))
py = str(ROOT / ".venv/Scripts/python.exe")
def kill():
    subprocess.run(["powershell", "-NoProfile", "-Command",
        "Get-CimInstance Win32_Process | ?{$_.CommandLine -match 'meta_agent.meta_bot' -or $_.Name -match 'GGLBot|nexto|^RLBot\\.exe'} | %{Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue}"])
results = []
for lv in levels:
    tier = TIERS[lv - 1]
    (KB / f"skill_{lv}.toml").write_text((KB / "bot.toml").read_text(encoding="utf-8")
        .replace('name = "Kilobyte[Champ I]"', f'name = "Kilobyte {tier}"')
        .replace("GGLBot.exe'", f"GGLBot.exe --skill {lv} --no-ui'").replace('agent_id = "SubparNova/KilobyteReduced"', f'agent_id = "SubparNova/KilobyteReduced/{lv}"'), encoding="utf-8", newline="\n")
    m = ROOT / f"config/matches/ladder_kb{lv}.toml"
    m.write_text(base + f'[[cars]]\nteam = 0\nconfig_file = "D:/ranked mode/rl-local-ranked/meta_agent/bot.toml"\n\n[[cars]]\nteam = 1\nconfig_file = "D:/ranked mode/botpack/KilobyteReduced/skill_{lv}.toml"\n', encoding="utf-8", newline="\n")
    out = ROOT / f"logs/live/ladder_kb{lv}.json"
    kill(); time.sleep(2)
    (ROOT / "runtime/meta_stats.json").unlink(missing_ok=True)
    subprocess.run([py, "-u", str(ROOT / "scripts/observe_match.py"), str(m), secs, str(out)], env=env, cwd=ROOT, capture_output=True)
    subprocess.run([py, "-I", "-c", "import time\nfrom rlbot.managers import MatchManager\nmm=MatchManager(); mm.rlbot_interface.connect(wants_match_communications=False, wants_ball_predictions=False)\ntime.sleep(1); mm.stop_match(); time.sleep(5)"], env=env, capture_output=True)
    r = json.loads(out.read_text()) if out.exists() else {"error": "no result"}
    st = ROOT / "runtime/meta_stats.json"
    r["meta_step_ms"] = json.loads(st.read_text()) if st.exists() else None
    results.append({"level": lv, "tier": tier, **r}); print(lv, tier, r.get("score"), r.get("packets_per_s"), flush=True)
    (ROOT / "logs/live/ladder_summary.json").write_text(json.dumps(results, indent=2))
kill()
