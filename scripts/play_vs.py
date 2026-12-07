"""Put the human (blue) into a 1v1 against a bench bot (orange) in the running game. Not a ranked match.
Usage: python scripts/play_vs.py <bot_id>          Needs RLBotServer running (it launches the bot)."""
import json
import sys
from pathlib import Path

import psutil
from rlbot.managers import MatchManager

ROOT = Path(__file__).resolve().parent.parent


def main(bot_id):
    if not any((p.info["name"] or "").lower() == "rlbotserver.exe" for p in psutil.process_iter(["name"])):
        sys.exit("RLBotServer is not running (start scripts/start_server_background.bat without admin rights first)")
    bot = {x["id"]: x for x in json.loads((ROOT / "config" / "bench_bots.json").read_text(encoding="utf-8"))["bots"]}[bot_id]
    cfg = ROOT / "logs" / "bench" / "matches" / "human_vs.toml"
    cfg.parent.mkdir(parents=True, exist_ok=True)
    cfg.write_text("\n".join([
        '[rlbot]', 'launcher = "NoLaunch"', 'auto_start_agents = true', 'wait_for_agents = true', '',
        '[match]', 'game_mode = "Soccar"', 'game_map_upk = "Stadium_P"', 'skip_replays = false', 'start_without_countdown = false',
        'existing_match_behavior = "Restart"', 'enable_rendering = false', 'enable_state_setting = false', '',
        '[[cars]]', 'team = 0', 'type = "human"', '',
        '[[cars]]', 'team = 1', f'config_file = "{bot["toml"]}"', '']), encoding="utf-8", newline="\n")
    mm = MatchManager()
    mm.start_match(cfg, wait_for_start=False)
    mm.disconnect()                 # otherwise the script stays connected and never exits (seen live 22:32)
    print(f"match started: you (blue) vs {bot['name']} (orange)")


if __name__ == "__main__":
    main(sys.argv[1])
