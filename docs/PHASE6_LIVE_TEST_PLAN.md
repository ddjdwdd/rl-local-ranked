# Phase 6 combined live test (needs the user's OK before anything touches the game)

Prepared 2026-12-08. Nothing here has run in-game yet. Screenshots: `logs/screenshots/`, taken by Claude without sending input.
Rule (project): Claude does not send keys or clicks to the game; steps marked **you** are done by the user.

## 0. Before starting
- Close Rocket League (the plugin DLL cannot be replaced while it is loaded).
- Deploy the built plugin: `powershell -NoProfile -ExecutionPolicy Bypass -File scripts\build_plugin.ps1` (rebuilds and copies `LocalRankedPlugin.dll` to `%APPDATA%\bakkesmod\bakkesmod\plugins`). Change it brings: placement K x2.1.
- Cold start: `scripts\launch_local_ranked.bat` (re-tests the fixed `cold_start.py` RLBotServer path, not re-tested since the fix). Pass = main menu with ranked tiles (AUTO-READY in `logs/ue3/plugin.log`).

## 1. Arenas (automatic, about 16 x 30 s)
- `.venv\Scripts\python.exe scripts\verify_arenas.py --run --apply`: starts a human-only match on each of the 16 maps, checks packets flow (> 30/s), screenshots each, writes `verified_in_game` per map into `config/arenas.json`. Report: `logs/arena_check.json`.
- Already verified: all 16 `.upk` files exist in `D:\epic\rocketleague\TAGame\CookedPCConsole`.
- Still UNVERIFIED after this: which maps are in the Season 23 competitive pool (`season_pool_verified`).

## 2. MetaBot live (1v1 then 2v2)
- 1v1 ranked match (**you** press Play). Afterwards read `runtime/meta_stats.json`: pass = live step time p50 < 1.5 ms at 120 Hz, children spawned, role switches present. Headless reference (2026-12-08, lockstep, not comparable): p50 0.53 / p95 2.05 ms.
- If the rolled archetype is P1..C1, it includes a v4 bot: this is the first live test of the v4-child fix (`meta_agent/roster.py`).
- 2v2 ranked match: no crash for a full match, 3 MetaBots (2 opponents + teammate), each at most 2 children. 2v2 eligibility of mapped bots is UNVERIFIED until this passes.

## 3. Plugin re-checks (from the 5C/6 handoffs, never verified live)
- Freeplay: **you** press Tab after a ranked match in freeplay -> must NOT start a Play Again queue.
- Cancel then Play: **you** cancel the fake queue, then click Play once -> must queue on the first click (guard now 1 s, was 5 s).
- Tilted 2v2 teammate FF vote: needs a 2v2 with the `tilted_2v2_teammate` personality (force with `data/chat_personality.flag`) and the team down 2+ after 90 s of game clock -> bot types "ff" in team chat; bot-only team forfeits; human's team does not auto-forfeit.
- Bot quick chat appears on screen (plugin returns ok=1, on-screen UNVERIFIED).

## 4. After the tests
- Restore the release profile: `backups/player_profile.pre5a.json` (600 MMR, 0/10) and remove `data/*.flag` test files.
- Recommended by the previous session, still open: remove the Defender exclusion on `D:\ranked mode` (admin PowerShell: `Remove-MpPreference -ExclusionPath "D:\ranked mode"`) and run Claude without administrator rights.
- pytest, mmr_test, bridge_test, 4 logs, commit, Gemini handoff.
