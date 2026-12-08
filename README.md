# RL Local Ranked

An offline Competitive 1v1 and 2v2 mode for Rocket League. You play against rank-matched bots. MMR, divisions, placements and promotions are kept locally, and nothing is sent to the online servers. It needs Rocket League (Epic), BakkesMod, RLBot v5 and the bots from the RLBot v5 BotPack.

The project expects the folder layout of the development PC: this repository at `D:\ranked mode\rl-local-ranked`, with the bots, RLBotServer and caches next to it in `D:\ranked mode`. The bot configs use absolute `D:/ranked mode/...` paths, so a different folder is not verified.

## Install

Double-click **`Install_RL_Local_Ranked.bat`**. The installer can be run again at any time. It skips everything that is already done and writes its log to `logs\install.log`.

1. **Python and packages.** It checks for Python 3.11 or newer, creates `.venv` if it is missing, and installs `requirements.txt` (rlbot v5, pywebview, psutil, pytest). The pip cache and temp folders are on `D:`. It then checks for `RLBotServer.exe` v5.0.1 and offers to download it from github.com/RLBot/core if it is missing (the file's sha256 is checked).
2. **Rocket League and BakkesMod.** It finds Rocket League through the Epic manifests or the Steam libraries. The launch flow is verified for Epic only. It finds `BakkesMod.exe` from the running process, the uninstall registry entries or the usual folders. If BakkesMod is missing, it offers to run the official BakkesMod setup (version 2.0.78, sha256 checked) or lets you pick `BakkesMod.exe` yourself. The paths are saved in `data\local_paths.json`.
3. **Bots.** It checks every bot listed in `config\install_manifest.json` (19 native bots plus the torch runtime). If any are missing, it offers to download the RLBot BotPack r-59 (922 MB) and the torch runtime from GitHub, checks the sha256 and extracts only the missing bots. Banned v4 bots are never installed. MetaBot (the bot every ranked car runs) is part of this repository.
4. **Plugin.** It copies `plugin\build\Release\LocalRankedPlugin.dll` into `%APPDATA%\bakkesmod\bakkesmod\plugins\` when it differs, but only while Rocket League is closed. It backs up `plugins.cfg` once (`backups\plugins.cfg.pre_install`) and makes sure it holds exactly one `plugin load localrankedplugin` line.
5. **Profile and shortcut.** It creates `data\player_profile.json` at 600 MMR only if the file does not exist, so existing progress is never overwritten. It adds the desktop shortcut **RL Local Ranked**, which starts the launcher with `pythonw.exe` (no console window), and finishes with a self-check.

The installer must run as your normal Windows user. If it is started elevated, or from inside an app package such as the Claude desktop app (where `%APPDATA%` is redirected), it restarts itself through `explorer.exe` in a new window.

Options: `--yes` (answer yes, downloads allowed), `--no-download`, `--check` (self-check only).

## Launch

Use the **RL Local Ranked** desktop shortcut, `Launch_RL_Local_Ranked.vbs` (no console) or `Launch_RL_Local_Ranked.bat` (keeps a console for errors). The launcher log is `logs\launcher.log`.

- **Play tab.** Shows your 1v1 and 2v2 rank, division, MMR and placements (X/10), plus status dots for BakkesMod, Plugin DLL, RLBotServer, Bots Ready and Rocket League.
- **PLAY** does the following in order:
  1. Updates the plugin DLL if the build is newer (only while Rocket League is closed).
  2. Starts BakkesMod and RLBotServer if they are not running.
  3. Starts Rocket League in RLBot mode through `scripts\cold_start.py` / `scripts\start_rl.py`.
  4. Waits until you close Rocket League, then stops the helpers that the launcher itself started.

  The MMR display updates every 2 seconds.

## Local rank import

**Settings > Import real rank** has three sources. Each one first shows a preview where you choose 1v1, 2v2 or both, and whether to keep your current placements or mark them 10/10. **Apply** saves a timestamped backup to `backups\` before it writes `data\player_profile.json`.

1. **Scan local Rocket League logs.** Reads `Documents\My Games\Rocket League\TAGame\Logs\Launch*.log` (newest first) and `data\online_mmr_cache.json` if that file exists. Mu values are converted with `MMR = Mu * 20 + 100`. **The log line format is unverified.** On the development PC, none of the 34 logs (all from the offline `-rlbot` game) contain a rating, so the patterns in `config\rank_import.json` are placeholders until a real line is seen.
2. **Tracker Network.** Choose a platform (epic, steam, psn or xbl; xbl is unverified), enter the username and press *Open and read*. The profile page opens in a launcher window and the current 1v1 and 2v2 ratings are read from the page text. The page layout was verified on 2026-12-08.
3. **Manual.** Type the MMR yourself.

## Options and maintenance

- **1v1 division-aware bot range** (`config\bot_range_1v1.json`, `enabled`). When it is off, 1v1 uses the nearest-MMR bots and the SSL ladder starts at 1342 instead of 1254.
- **Bot chat** and **Bot auto-forfeit** (`data\settings.json`). These apply from the next match.
- **Hot-reload / repair plugin DLL.** Copies the DLL while the game is closed, or hot-reloads it through BakkesMod rcon while the game runs.
- **Verify bots.** Checks that every bot is present.
- **Repair.** Runs the installer.
- **Reset season to 600 MMR.** Saves a backup first.

## Uninstall

Double-click **`Uninstall_RL_Local_Ranked.bat`**. It removes `LocalRankedPlugin.dll` from BakkesMod (Rocket League must be closed), removes the `plugins.cfg` line (backing up the file first) and deletes the desktop shortcut. Your rank data in `data\` is kept. To delete it as well, run `Uninstall_RL_Local_Ranked.bat --purge-data`; a zip backup of `data\` goes to `backups\` first. Bots, RLBotServer, BakkesMod and Rocket League are not removed.

## Tests

```
.venv\Scripts\python.exe -m pytest -q -p no:cacheprovider --basetemp "D:\ranked mode\tmp\pt"
plugin\build\Release\mmr_test.exe
```
