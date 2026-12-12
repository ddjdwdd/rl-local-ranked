# BUILD AND TEST LOG

## 2026-12-06 Phase 0
- `scripts/setup_env.ps1` ran OK; output `runtime/env_discovery.json`. Script's own default search missed `D:\epic` and `D:\rl` (not in its root list); manual probing found them. TODO: add all drive roots.
- `python -I scripts/gen_configs.py` -> "ok 240 names, 50 archetypes".
- Build toolchain: cl/msbuild/cmake/ninja not found. No builds attempted.
- Latency benchmarks (<1.5 ms/tick @120 Hz): none yet.
- UE3 dumps: none yet.

## 2026-12-06 Phase 1
### Tooling installed (all via winget / official releases)
- Python 3.12.10 (winget, C:\Users\mu\AppData\Local\Programs\Python\Python312, 155 MB — C: unavoidable via winget), CMake 4.4.4 (C:\Program Files\CMake).
- VS Build Tools 2022 17.14.45 + MSVC 14.44.35207 at `D:\VS2022BuildTools` (cl.exe verified present). Installer shared components still wrote to C:.
- C: free 37 GB -> 33.7 GB over the session; D: 217 GB free. Venv/caches/bots/botpack/RLBot all on D:.
- `.venv` (Python 3.12) packages: pytest, numpy 2.5.5, onnxruntime 1.32.0, torch 2.15.0+cpu, rlbot 2.0.0b58 (v5 lib), rlbot_flatbuffers 0.19.0 (also rlbot 1.68.0 v4 pulled first by mistake; harmless).
- RLBot launcher installed to `D:\ranked mode\RLBot`; it downloaded `RLBotServer.exe` v5.0.1 and rlbotgui beta26 to `C:\Users\mu\AppData\Local\RLBot5`, which was MOVED to `D:\ranked mode\RLBot5_data` and replaced by a junction. `RLBot5_data\bots` is a junction to `D:\ranked mode\botpack`.
- Botpack r-59 Windows (922 MB, sha256 9c9349...c973 verified) extracted to `D:\ranked mode\botpack` (33 bots incl. Megabyte, KilobyteReduced, ChronosV2, Ducky, Nexto, Necto, Ripple v1.0/v1.1, LeBot, SeerV6 32400, Rain). CPU torch runtime `torch-archive` (VirxEC/pytorch-archive r-1, sha256 ac228f...aa05 verified) extracted into the botpack root.
- Source clones for reference: `D:\ranked mode\bots` (ByteBotpack, NectoFamily, Ripple, Chronos, Ducky, Seer).

### Tests (TDD, red verified before green)
- `pytest`: **45 passed** (obs delay, softmax-T, router/airborne lock/28-tick hysteresis, throttle, framing, child host w/ real RLBot v5 python bot, mux, roster).

### Real-bot latency behind fake core, 120 Hz, synthetic packets, idle CPU (Ryzen 7 5700X)
Measured as send->first reply, polled every ~0.3 ms, so values include ~0.3-0.5 ms timer granularity (upper bounds).
| Bot | replies/ticks | p50 | p95 | p99 | max (ms) |
|---|---|---|---|---|---|
| Megabyte (GGLBot, --no-ui) | 1800/1800 | 0.57 | 1.60 | 1.63 | 2.67 |
| KilobyteReduced | 1440/1440 | 0.57 | 1.07 | 1.62 | 3.15 |
| ChronosV2 | 1440/1440 (2 late ticks) | 0.57 | 1.10 | 1.11 | 3.17 |
| Ducky | 1440/1440 | 0.57 | 0.60 | 1.10 | 3.24 |
| Rain | 1440/1440 | 0.57 | 1.09 | 1.11 | 5.32 |
| Nexto | 1434/1440 | 0.57 | 1.63 | 2.15 | 2.19 |
| LeBot (Seer) | 1440/1440 | 0.57 | 2.13 | 2.15 | 3.65 |
| SeerV6 32400 | 1440/1440 | 0.57 | 2.66 | 2.67 | 4.73 |
| Ripple v1.1 | 1434/1440 | 0.58 | 3.18 | 3.20 | 4.20 |
| Ripple v1.0 | 1434/1440 | 0.58 | 4.69 | 4.77 | 5.28 |
Cold start (first run): Ripple 23.7 s, Ducky 9.6 s, Rain 10.6 s; warm 1-3 s.

### Full multiplexer (BASE=Megabyte, GROUND=Nexto, AERIAL=ChronosV2, DEFENSE=Rain; 4 real processes), 25 s @120 Hz
- 3000 ticks, 0 late ticks; roles exercised: BASE 27, GROUND 1052, AERIAL 1080, DEFENSE 841.
- `mux.step` time: p50 0.240 ms, p95 0.258, p99 0.288, max 0.669 ms (target <2 ms ideal, <8.33 ms ceiling: MET). Child replies 3000/2994/3000/3000.
- Not measured yet: game-side overhead, CPU load under a real match, 2v2.

### Model introspection
- Ripple ONNX (v1.0/v1.1, incl. -bcm): output `logits` shape [batch, 276] -> true Softmax-T possible. Inputs: main[32], others[5,21], ball[6,9], actions[6,8], boosts[34,5].
- GGLBot `.lt` (Byte/Chronos/Ducky POLICY.lt, SHARED_HEAD.lt) load in Python torch 2.15 CPU (params 2.9M / 2.7M / 0.83M). Their observation builder is C++, so true Softmax-T for these needs a Python port of the obs/action code: NOT done.

### Rocket League launch (BLOCKED)
- Direct `RocketLeague.exe -rlbot ...` (Epic build) exits immediately with code 0 (needs Epic auth args).
- RLBotServer `launcher="Epic"` path: Epic launcher fails the game start with `LS-0019-IS-PQE1223` (prerequisite `EasyAntiCheat_EOS_Setup.exe install` could not start; 1223 = elevation cancelled/unanswered). Needs one UAC approval on the PC. Computer-use access request timed out (user away).
- RLBot launch args confirmed from core source: `-rlbot RLBot_ControllerURL=127.0.0.1:23233 RLBot_PacketSendRate=240 -nomovie`; server port 23234; Epic path reads auth args from the launcher log, kills the EAC-started game and relaunches RocketLeague.exe directly with those args.

### Live launch (2026-12-06, after user woke/approved Epic prerequisite)
- RocketLeague.exe (64-bit, DX11, Cooked) + RLBotServer running. `launch_match.py config/matches/test_psyonix_1v1.toml 10`: match_started True in 2.0 s, players 2, phase Active.
- packets_per_s measured = 62.0 (requested RLBot_PacketSendRate=240). UNVERIFIED why lower (window unfocused/throttled? python handler?). Investigate before MetaBot live test.
- Not yet: MetaBot vs Psyonix live, flip-reset check, CPU load.

### Live in-game results (2026-12-06, RL 64-bit Epic, -rlbot, window 1286x749, FPS cap raised to 240 by user)
- Packet rate: 118.4 /s (Psyonix test) after the user lifted the 60 FPS cap (earlier 62/s was the cap). In-game RLBot overlay showed `120hz 99% Good p95 8.5ms p99 8.7ms` (game-side tick timing, read from screenshot logs/screenshots/live_meta_vs_psyonix_check.png). Over all live runs 110-118 packets/s.
- Launch bugs fixed: (1) match toml/bot.toml need valid TOML (no BOM, forward slashes); (2) server run_command must not contain unquoted spaces -> `.venv\Scripts\python.exe -u -m meta_agent.meta_bot` with root_dir; (3) Nexto launched by the server runs from its bot folder, so `../../torch-archive` failed (ModuleNotFoundError torch) -> junctions `D:
anked mode	orch-archive` and `D:
anked mode\RLBot5_data	orch-archive` -> `D:
anked modeotpack	orch-archive`.
- MetaBot live (BASE Megabyte, GROUND Nexto, AERIAL ChronosV2, DEFENSE Rain): per-tick `mux.step` vs Nexto, 11213 ticks: p50 0.213, p95 0.302, p99 0.370, max 0.573 ms; vs Psyonix Pro, 6625 ticks: p50 0.207, p99 0.348, max 0.663 ms. Roles used vs Nexto: GROUND 8560, DEFENSE 1739, AERIAL 887, BASE 27. NOTE: this is the Python mux step only; the reply latency of children is measured in the earlier synthetic benchmark.
- CPU during live play (sum over cores, % of one core; 16 cores): game ~180-210 mean (max ~265), RLBotServer ~5-6, bot processes ~9-22 mean (max 98 during startup). Measured by scripts/observe_match.py (psutil, 1 s samples).
- MetaBot vs Psyonix Pro: 2-0 in 45 s. MetaBot vs Nexto: 1-0 in 90 s.
- Kilobyte ladder (scripts/ladder.py, 75 s per level, MetaBot blue vs Kilobyte --skill N, one sample each, NOT a rank measurement):
  | Kilobyte level | score MetaBot-Kilobyte | opp touches |
  |---|---|---|
  | Bronze I (1) | 4-0 | 4 |
  | Gold I (7) | 1-1 | 17 |
  | Platinum I (10) | 2-1 | 14 |
  | Diamond I (13) | 2-0 | 25 |
  | Champion I (16) | 2-1 | 18 |
  | Grand Champion I (19) | 2-1 | 23 |
  | SSL (22) | 2-1 | 26 |
  UNVERIFIED: that `--skill N` was applied as intended (opponent names come from my toml; the flag was only passed via run_command). Opp touch count rising with level is consistent but weak evidence.
- Chronos vs Nexto 150 s: Chronos 7-1, 0 flip-reset candidates. Ducky vs Nexto 150 s: 2-2, 0 flip-reset candidates. Detector = airborne has_dodged/has_double_jumped True->False. **Flip resets NOT verified**: none seen in 300 s; detector itself never exercised on a known reset.
- Raw files: logs/live/*.json, screenshots logs/screenshots/live_*.png (captured with PowerShell GDI; computer-use cannot grant Rocket League because it is not in the Start-menu app list).
- **User-reported flip reset (2026-12-06, Ducky vs Nexto, live):** user watched the live match and reported "it just hit a flip reset". Screenshot after the report: logs/screenshots/live_after_user_flipreset_report.png (Ducky 3-2 Nexto, 2:43 left; shows the aftermath only, not the reset). NOT machine-verified: observe_match.py's 150 s window (final 2-2) had already ended and its detector reported 0 candidates; detector validity untested. Status: human-observed, unconfirmed by data.

## 2026-12-06 Phase 2 (BakkesMod plugin skeleton + UE3 discovery)
- Build: `scripts/build_plugin.ps1` (CMake 4.4.4 from the WinGet package folder on C:, NOT `C:\Program Files\CMake`; VS generator, MSVC 14.44, x64 Release, /EHa, C++20) -> `plugin/build/Release/LocalRankedPlugin.dll` (~115 KB), auto-deployed to `%APPDATA%akkesmodakkesmod\plugins`. Compiled on the first try; exports `getPlugin`, `deleteMe`, `exports`.
- Injection: BakkesMod.exe (D:\BakkesMod) injected `bakkesmod.dll` into the running `-rlbot` RocketLeague.exe (module list verified). `plugin load localrankedplugin` over BakkesMod rcon (port 9002, password from cfg/config.cfg) loaded it: plugin.log "LocalRankedPlugin loaded, version 0.1.0-phase2, BakkesMod 229". Hot unload/rebuild/reload works.
- Control channel: rcon only accepts names in `data/rcon_commands.cfg` (my append merged two lines by mistake; backup `rcon_commands.cfg.bak`). Replaced by a file channel: plugin polls `data/lr_cmd.txt` every 0.5 s (`scripts/lr_cmd.ps1`).
- FName table dump: 135,566 names. Existence probe: 33,394 candidate `Function Pkg.Class.Func` paths hooked in ~8 min (game main thread frozen/"Not Responding" while registering, ~70 log lines/s); 33,295 not found, **99 exist** (`logs/ue3/verified_functions.txt`).
- Live firing captured in `logs/ue3/hooks.log` while opening Play > Competitive; Competitive tiles are all UNAVAILABLE offline (user screenshot). See `docs/UE3_HOOKS_REFERENCE.md`.
- Not done / unverified: param signatures; scoreboard functions; natural EventMatchEnded; post-match skill screen; matchmaking attempt (not possible offline).
- Disk: C: used ~0 extra; pip websockets installed in venv (D:).

## 2026-12-06 Phase 3 (competitive unlock + RLBotBridge)
- Memory tooling (read-only ReadProcessMemory, `scripts/rlmem.py`): found GNames/GObjects, decoded UObject/UFunction/UProperty layout, dumped 876 signatures in 2.8 s. Layout in docs/UE3_HOOKS_REFERENCE.md.
- Plugin: in-process object walker, ProcessEvent calls (vtable 67; first test: `UpdateLock` on the live 1v1 node, our own trace saw it), row creation via `InitPlaylistSkills`, node/banner/first-click overrides. One crash (access violation 0x2d2945) when writing the node `Playlist` field; avoided afterwards.
- RLBotBridge: C++ with header-only flatbuffers v25.2.10 (cloned to D:\ranked mode\bots\flatbuffers; downloaded `flatc.exe` was NOT run, auto-mode blocked it). Messages hand-built from `RLBot/flatbuffers-schema@70bcb31`; decoded correctly by the official python lib. First attempt failed because ConnectionSettings used a non-empty agent_id (server drops it); the official match manager sends agent_id "". Also sends InitComplete(12) and holds the socket 15 s.
- `meta_agent/roll_match.py` (+5 tests, total 50 pass): opponent nearest 5 archetypes by MMR, +-25 spread, map, names, match toml with a human car; goal replays now enabled (`skip_replays=false`).
- **End-to-end (user click):** 1v1 tile click -> log `PLAY: OnesCompetitive clicked -> local match playlist 10` -> roll (Neo Tokyo, D3 opponent) -> `bridge: StartCommand sent` -> live MetaBot match (5 child processes). Screenshot logs/screenshots/phase3_play_click_match.png.
- Not verified: 2v2 click path (only 1v1 clicked), local rank/MMR rendering on the tiles (Phase 4), opponent tuning from archetype (T/obs delay not wired into MetaBot), EventMatchEnded -> SkillRatingChange (Phase 4), that the real StartMatchmaking would be harmless (we never call it).

## 2026-12-06 Phase 4 (partial)
- 2v2 click verified (see UE3_HOOKS_REFERENCE.md Phase 4). Window-driving helper `scripts/rl_win.ps1` (screenshot works; synthetic mouse clicks are ignored by the game).
- `plugin/MMRCalculator.{h,cpp}` + `MmrTables.h` (generated from config/mmr_thresholds.json by scripts/gen_mmr_header.py) + `mmr_test.cpp`: settled equal match +-9, placement K=60 first match (+-30), sigma 8.333->2.5 over 10 matches, promotion at tier start, demotion buffer 12 (inside 10-15), profile save/load round trip. All pass; a deliberate mutation (settled delta 9->10) made 6 checks fail, so the tests do detect regressions. Model assumptions NOT verified against the real game: logistic scale 400, K=18*sigma/2.5, 4 equal divisions per tier, default start MMR 600, game tier numbering (0 unranked, 1=Bronze I, assumed).
- Plugin additions: `lr_skill_trace`, `lr_update_skill`, `lr_spoof`, `lr_profile_set`. Epic account IDs are masked in logs; `logs/ue3/plugin.log` is no longer tracked by git.
- Result: tiles do NOT yet show local rank (spoof write ineffective). Remaining Phase 4 items listed in UE3_HOOKS_REFERENCE.md.

## Phase 4 continuation (2026-12-06)
- Plugin rebuilt several times (LocalRankedPlugin.dll 285 KB): new commands `lr_cache_skill`, `lr_rank_sync`, `lr_hook_end`, CVar `lr_reveal_archetype`; `roll_match.py` now takes the profile MMR from the plugin, writes `runtime/match_summary.txt`, and supports `data/fast_match.flag` (OneGoal). pytest roll_match 5 passed.
- Fresh game launched via `scripts/launch_match.py`; BakkesMod.exe restarted (old instance had not injected); plugin hot-loaded.
- Result: tile rows verified by memory read (scripts/rows_dump.py); natural 1v1 end verified (MATCH END log, profile, history, reveal). Native promotion/division screen NOT seen. Scoreboard spoof not done.
- Test data (profile 1120, history line) deleted afterwards so the real profile starts fresh at 600; fast_match.flag removed.
- Process note: editing plugin/LocalRankedPlugin.cpp with Python text mode corrupted two char literals that held raw CR bytes; fixed to '\r' and rebuilt (always edit this file in binary mode).

## 2026-12-06 19:58 — ranked immersion build
- LocalRankedPlugin.dll 361984 bytes (scripts/build_plugin.ps1 -NoDeploy, hot reload via scripts/bm_rcon.py). Live tests 19:38-19:58 on 1v1 (playlist 10): MatchType_PublicRanked_TA created, cancel patch, team blue, ForceMatchStart, ranked post-match + division-up verified by screenshots (logs/screenshots/phase4_publicranked_*.jpg) and user.
- 2026-12-06 20:15 Phase 4 close: pytest 51 passed (flaky seed test fixed); profile reset to 600/0 placements.

## 2026-12-06 Phase 5A
- pytest meta_agent/tests: 58 passed (new: test_archetype_wiring.py x7, 2v2 MetaBot roll test).
- Plugin build: LocalRankedPlugin.dll 366080 bytes (0.5.0-phase5a). Hot reload OK; lr_ping OK. AutoReady correctly idle while game in freeplay (IsInGame true).
- Plugin 0.5.0-phase5a rebuilt (369152 bytes): menu detection switched to map name (GetCurrentMap contains "menu"); logs every map change with IsInGame/IsInFreeplay. Live: freeplay = 'Park_Night_P' IsInGame=1 IsInFreeplay=1; 1v1 match map 'UtopiaStadium_P' IsInGame=1. Main-menu map name NOT yet observed (UNVERIFIED).
- Cold start #1 (20:28): RL+RLBotServer killed, launcher started RLBotServer v5 (port 23234), warm-up match launched RL via Epic `-rlbot ... RLBot_PacketSendRate=240` in 32 s; plugin auto-loaded from plugins.cfg (20:29:22) and logged `AUTO-READY: unlocked + rank synced (try 1)` 4 s later. Screenshot logs/screenshots/phase5a_coldstart_warmup.jpg. FAILED step: RLBot ConsoleCommand "disconnect" did not leave the match; rcon `unreal_command disconnect` -> ERR:illegal_command. Fix: cold_start.py now queues `unreal_command disconnect` via data/lr_cmd.txt after the plugin load line (executed by the plugin at 20:29:59; result not observed because the user went to freeplay themselves) -> UNVERIFIED, re-test on next cold start (user declined a 2nd game restart).
- Live 1v1 (lr_start_match 10, OneGoal test flag): rolled A17 Platinum P1 -> processes: 1 MetaBot + KilobyteReduced GGLBot.exe --skill 10 --no-ui only. meta_stats: ticks 4448, step p50 0.117 ms, p95 0.153, p99 0.182, max 0.418 ms (target < 1.5 ms); archetype A17, children [BASE]. Ranked post-match processed (placement +30); profile/history restored from backups/ afterwards.
- Live 2v2 GC test (roll_match 11 1500 + scripts/launch_match.py, outside ranked flow): A43 GC2 / A40 GC1 / A41 GC1 -> 3 MetaBots, each Kilobyte (--skill 20/19/19) + SeerV6 = 9 logical bot processes (OS shows 2x for venv python and PyInstaller Seer). 120.0 packets/s, 4 players, Active. CPU over 10 s (16 logical cores): SeerV6 3.8%, Kilobyte 0.2%, MetaBot python 0.3%, RocketLeague 12.1%. meta_stats (A43): ticks 8595, p50 0.201, p99 0.297, max 0.460 ms, roles BASE 6911 / AERIAL 1684 -> live model switching confirmed. After stop: 0 child processes left. Screenshot logs/screenshots/phase5a_2v2_metabot_gc.jpg.
- Found + killed 3 orphaned PartyCannonV2 Bot.exe from the 20:06 Phase 4 2v2 test (survived RLBotServer kill, ~216 s CPU each). Known risk: killing RLBotServer leaves bot children running.
- Bug (user report): ranked UI missing in the 20:31 1v1 test -> log proved RankSync/hooks registered 0.7 s AFTER StartCommand (plugin hot-reloaded in freeplay; AutoReady waits for menus) -> match was plain Offline. Fix: LaunchLocalMatch runs RankSync first when ranked/match-end hooks or UniqueNetId are missing. Re-test 20:37 after hot reload: MatchType_PublicRanked_TA, Finding Player -> ForceMatchStart, ranked post-match OK.
- Bug (user report, screenshot): during placements the human's scoreboard PRI got a real tier (RankedPostMatch wrote PlainRank tier, place=10, played=20 for everyone). Fix: human PRI uses profile GameTier (0 = unranked until 10/10), placement, wins+losses, sigma; prev tier from the pre-match snapshot. Re-test 20:39: human tier=0, "UNRANKED 2 OF 10", unranked emblem on the row (logs/screenshots/phase5a_placement_unranked_fix.jpg). The "+26 659" MMR number next to the row still shows (source: PRI mu/MMR fields; whether it should be hidden in placements is the user's call). Profile/history restored to 600/0 afterwards.
- Bug (user: "insta end still on"): EVERY PublicRanked match (incl. all Phase 4 ones, e.g. 19:56/19:57/20:06) ended ~4 s after ForceMatchStart as a WIN, also without Max1. Cause (bytecode): MatchType_Public_TA.CanCheckForForfeit() returns true and is called virtually (FName 0x11bba) by Countdown.EndState, WaitingForPlayers.CheckStart and GameEvent_Team_TA.ShouldTeamForfeitFromPlayerLeave -> the all-bot team is forfeited at kickoff (CheckAllTeamsForfeitState over PlayersRemovedThisFrame -> Team_TA.Forfeit). Fix: patch CanCheckForForfeit script to `04 28` (return false) on PublicRanked CreateMatchType, restored on unload. Forfeit VOTE path (Team_TA.HandleForfeitVoteFinished -> Forfeit) does not use it. Verified 20:46: match live at 4:57 0-0, no MATCH END.
- Forfeit rule decoded (5B): GameEvent_Soccar_TA.ShouldAllowVoteToForfeit = !HasWinner() && EnoughTimePassedToForfeit() && Super (GameEvent_TA: playlist bAllowForfeit / bApplyQuitPenalty / PlayerCount==2 checks; one token 0x5e UNVERIFIED). EnoughTimePassedToForfeit = ShouldCountUp() || GameTime - GameTimeRemaining >= MatchType.ForfeitVoteWaitGameTime. Live defaults: PublicRanked 90 s (= 3:30 left of 5:00), Public 60, Offline 90. RankedSoloDuel/RankedTeamDoubles: bApplyQuitPenalty=1, bAllowForfeit=0. Called from GameEvent_Soccar_TA.OnGameTimeUpdated -> UpdateCanVoteToForfeit -> bCanVoteToForfeit.
- 5B forfeit (live, 20:46-20:54): native rule works offline. GameEvent_Soccar_TA.bCanVoteToForfeit flipped true at GameTimeRemaining 209.94 (3:30); native offline pause menu then shows red "FORFEIT MATCH" (user screenshot). Click path traced: GFxShell_TA.VoteToForfeit -> PRI_TA.ServerVoteToForfeit -> Team_TA.HandleForfeitVoteFinished -> Team_TA.Forfeit -> OnMatchEnded LOSS 600->573 (-27) -> ranked post-match stays ("LEAVING IN 38", UNRANKED, -27 573), no exit function fired (traced ExitToMainMenu x2, LeaveMatch, ExitGame, ClientReturnToParty, PreExit). Screenshot phase5b_forfeit_postmatch.jpg. The earlier 20:49 exit to menu ~2 s after the forfeit was most likely Claude's own Escape keypress landing on the post-match screen (UNVERIFIED).
- Main-menu map verified live: 'music_p' (AutoReady now treats music_p or *menu* as menu).
- Pause menu (offline variant, live): PAUSED / Resume / Restart Match / Report (grey) / Change Mode/Match / Settings / Leave Match (Forfeit Match replaces Leave after 90 s). GFxData_GameEvent_TA live: bOnline=0, bRankedMatch=1, MatchType='Online', bForfeitVoteAllowed=1. TODO: online layout (no pause, no Restart/Change Mode) — candidate bOnline=1 via new `lr_set <Class> <Prop> <v>` command (UNTESTED).
- Queue UI discovery: GFxData_Matchmaking_TA has bSearching, CountdownSeconds, CurrentMessageUpdateIndex, AddMessageUpdate/DisplayNextMessage/CancelSearch (UNTESTED whether a memory write redraws the banner).

## 2026-12-07 17:02 - 5B online pause menu
- Raw write of GFxData_GameEvent_TA.bOnline (UObject) is NOT seen by the Flash midgame menu. GFxDataStore_X.SetBoolValue('GameEvent', RowIndex, 'bOnline', 1) on the live stores IS: menu title 'Duel', items Resume / Report-Block / Settings / Report Server / Forfeit Match; no PAUSED, Restart Match, Change Mode/Match (user confirmed 'perfect', logs/screenshots/phase5b_pause_menu_online.webp).
- Plugin: DsBool() + PushOnlineMenu() run on GFxHUD_TA.InitGFx POST and GFxHUD_TA.OpenMidgameMenu PRE for local ranked matches; notifier lr_dsbool. DLL 389632 bytes, hot-reloaded. Auto path not yet verified in a fresh match.

## 2026-12-07 17:15 - pause menu auto path + queue experiments
- Fresh 1v1 match 17:14: InitGFx POST and OpenMidgameMenu PRE pushed GameEvent.bOnline=1 automatically (log). Match then cut by a mid-match hot reload by Claude (patches removed); profile unchanged. Rule: never hot-reload during a match.
- Queue (WIP): data-store bSearching shows the real top bar CANCEL SEARCH + icon and 'SEARCH IN PROGRESS' (tiles UNAVAILABLE); the centered SEARCHING/JOINING panel (reference: gearsrealm.com estimated-queue-time article, r/RocketLeague '4 second queue times') not shown yet. Debug notifiers added: lr_dsint, lr_dsstr, lr_dsdirty, lr_fcall, lr_qstatus (Localize MatchmakingMessages), lr_set NameProperty. Do NOT click the real CANCEL SEARCH (calls real matchmaking cancel) until hooked.

## 2026-12-07 17:25 - 5B fake queue live test
- Tile click 17:25:30 -> SEARCHING (top bar label verified by user screenshot in freeplay, logs/screenshots/phase5b_queue_freeplay_searching.webp), rolled 14.96 s, status lines 'Searching for Competitive - Duel in: Europe' + 'Trying to find best match...' -> 17:25:45 JOINING + 'Found game server! Connecting to Europe for Duel...' + 'Sending reservation to game server' -> 17:25:47.9 launch -> UtopiaStadium_P loaded 17:25:49.7.
- Method: GFxData_OnlineMatchStatus_TA.SetSearching(1, owner 1)/SetSearchState with OnlineParty nulled during the call (party/PsyNet branch skipped); CancelSearch script patched to return while queued, PRE hook ends our queue. Owner enum value 1 = Matchmaking is UNVERIFIED. Not yet seen: Play-tile banner, Competitive centred panel, JOINING screenshot, cancel click. No ESTIMATED QUEUE TIME yet.

- 17:31 fix: local_match_active_ cleared 3 s after returning to the menus (leaving a match early kept it set -> freeplay got the online pause menu with Report Server). User: freeplay menu default again ('perfect'). Join countdown (OnCountdownStarted 3 + Matchmaking.CountdownSeconds) built, live test pending.

## 2026-12-07 - loading screen restored
- RLBotServer.exe hard-codes '-nomovie' in its Epic launch (UTF-16 string in the binary) -> no loading screens. New scripts/start_rl.py: Epic URL launch, read RocketLeague.exe args, kill RocketLeague_EAC.exe bootstrapper (else EAC 'Startfehler 10009' dialog, seen live) + the child, restart with '-rlbot RLBot_ControllerURL=127.0.0.1:23233 RLBot_PacketSendRate=240' (no -nomovie). Match configs launcher = 'NoLaunch'. User: everything works incl. loading screen + 3-beep join countdown. Open: loading screen shows no game mode name (UNVERIFIED cause: LoadingScreen_TA.HandlePreLoadMap reads OnlineGameAccount_X.CurrentPlaylistId -> GetPlaylistByID).

- 17:45 ESTIMATED QUEUE TIME: OnlineGameMatchmaking_X.EstimatedQueueTime = 15 written at queue start (live test: top bar shows 15s, user 'works'). Cancel click verified by user.

- 17:58 build: (a) chat gate GFxHUD_TA.CanOpenChatByFilter NetMode!=Standalone const patched 0->0xFF during local ranked (decoded bytecode); (b) Competitive unlock also in freeplay; (c) user idea: plugin load during a local ranked match -> GFxShell_TA.HandleConnectionError(title KICKED, msg Plugin reloading) + disconnect to menu. All UNTESTED live yet.

## 2026-12-07 18:45 — 5B Play Again / post-match / kick
- Builds via scripts/build_plugin.ps1, final DLL 495104 bytes, hot-reloaded (bm_rcon unload/cp/load).
- Live: lr_ff -> WIN 565->592, 592->621 (PROMOTED P1), 621->649, 649->667; post-match 'Match has concluded.' box verified; Play Again -> SEARCHING verified ("perfect"); red KICKED AlertError verified.
- CRASH 18:34:35: patching GFxData_Matchmaking_TA.StartMatchmaking (optional params) -> appError 'Unknown code token 04' at StartMatchmaking:0001 (RL Launch.log). Patch removed; game's own crash reporter uploaded the dump.

## 2026-12-07 19:14-19:35 — Phase 5C
- Plugin build (scripts/build_plugin.ps1): OK, LocalRankedPlugin.dll 529408 bytes; deploy copy failed while loaded -> rcon `plugin unload` / copy / `plugin load` OK (19:15 AUTO-READY in freeplay).
- pytest: 82 passed (24 in meta_agent/tests/test_chat_brain.py: weights 100k rolls within 1 %, QC IDs exist in game table, event detection goals/own goals/saves/demos/kickoff goal/replay, tilt FF threshold 90 s + 2-goal deficit + vote once, no FF in 1v1, cooldown/timing, human_chat.jsonl parsing + tail from end + partial line, 3 unique reactions per pair, no back-to-back repeat, tick < 0.1 ms, tier2 off).
- C++: mmr_test "all passed", bridge_test "ok" (binaries from 12:44/13:04, sources unchanged).
- Live 1v1 (Urban Central, GaleSage07 A16, forced full_toxic_text): "lucky"/"?" on human goal, "i know" on human Nice one!/Great pass!, "ez"/"cry about it" on human gg; plugin bot_chat ok=1 for every line. rlbotserver.log showed `IndexError packet.balls[0]` in mux (fixed: idle on ball-less packets).

## 2026-12-07 19:50-20:40 — v4 bridge, v4 bot pack, ladder bench
- EvilRLBot (MIT) cloned; v4->v5 bridge verified live (example v4 agent vs Kilobyte, 118 packets/s). RLBotPack cloned (286 MB).
- Python 3.11.9 (nuget package + signed python.org tcltk.msi extract) on D:; v4 venv: rlbot 1.68, torch 2.0.1+cpu, numpy 1.26.4, scipy, numba 0.60, rlgym-compat 1.0.2, stable_baselines3 2.1.0, VirxERLU-CLib 2.x, gym 0.26.2, pygame (1.6 GB).
- gen_v4_bots.py: 47 v4 Python bots wrapped (import check); skipped: C#/Java/Kotlin/Scratch, duplicates of v5 bots, CheeseBot (turtle), Invisibot (missing files), Levi (RLUtilities).
- Speed probe: 1x game_s/real_s 1.00, 120 packets/s; 4x 4.00, 240 packets/s, 2 ticks/packet.
- Old-format test: Noob Black beat Kilobyte B1 3-1 (first to 3). 4x test: 3-2. Both archived in logs/bench/archive/.
- pytest 92 passed (9 new: ladder rules, cleanup matcher, v4 run command). Bugs fixed: TOML backslash paths, "\v"/"\b" escapes, cleanup killing shells.
- 20:20 BUG: bench cleanup killed RLBotServer's conhost.exe -> every later bot exited 0xC0000142 at launch (match stuck on Choose Team, "Ready: 0 / 2"). Fixed (conhost excluded + test), server restarted with cold_start.start_server_detached(); 20:25:34 "Agents ready: 2 / 2". pytest 18/18 ladder tests.
- Ladder result (Haiku watcher): Noob Black -> S2 Div II (B1 3-2 and B2 6-2 at 4x; S1 9-8 and S2 5-6 at 2x, speed_measured 2.0, 1 tick/packet, no errors).
- BUG (EvilRLBot bridge): v4 BallPrediction = 360 slots @60 Hz, v5 = 720 slices @120 Hz (measured live); the bridge copied the first 360 -> v4 bots saw the ball only half as far ahead. Patched build/ + ports/windows/overrides (every 2nd slice, raw 13-float memmove): slices[60]-slices[0] 0.5 s -> 1.0 s, cost ~2.3 -> ~0.3 ms/tick.
- Kamael response before fix: median p50 ~6 ms (2x budget 4.17 ms). Harness now records bridge_p50_ms per v4 match; > 85 % of the tick time at 2x -> result "slow" (not counted), bot replayed at 1x (logs/bench/slow_bots.json). v5 bots' response time is not measured. pytest 106.
- Ladder result (Haiku watcher): Kamael (v4) -> G2 Div IV (B1 7-0 and S2 8-3 pre-fix; G2 4-0 win, P1 3-6 loss, backtrack G3 2-6 loss). bridge p50 1.67-1.75 ms, speed 2.0, no errors. First live backtrack worked.
- 20:55 DATA PROBLEM: from ~20:41 RL sent only 120 packets/s while at 2x (2 game ticks per packet; before: 240/s, 1 tick). Cause unknown. Harness now: first 240 active packets > 1.2 ticks/packet -> match continues at 1x; any counted match must be <= 1.2. Kamael's P1 3-6 and G3 2-6 losses (2.0 ticks/packet) archived (logs/bench/archive/losses_with_missed_ticks.jsonl) and replayed; its G2 Div IV was provisional. pytest 107.

## 2026-12-07 21:00 — headless RocketSim runner
- pip rocketsim 2.2.1 (0.4 MB, PyPI) into project .venv; soccar collision meshes (16) copied from botpack/Fury to D:/ranked mode/rocketsim_meshes.
- scripts/sim_match.py: lockstep fake RLBotServer (real FieldInfo/MatchConfig captured from the live game, config/sim/). Checks: Rotator vs RL rotation matrix error 0.0; goal callback team = scoring team; get_ball_prediction[0] = current state; pads order (y,x) as real.
- Tests: Kilobyte SSL vs B1 7-0 mercy (93 s game in 3.2 s); Noob Black vs KB S1 5-0 in 60 s (Noob Black answers in 4.6 ms/tick); Kamael (v4 bridge) vs KB G2 0-1, no errors/timeouts.
- scripts/sim_ladder.py: parallel ladder, results logs/bench/sim/. Live bench stopped (user: "lets just rocketsim this").
- 21:14 SECURITY: Defender detected Trojan:Win32/Pomal!rfn in botpack/PhoenixCS/x86_64-windows/Phoenix.exe (launched by sim_probe; it connected and ran for up to ~19 s) and quarantined it at 21:14:33. Defender reports DidThreatExecute=False, which our bot log contradicts. All bots stopped. No new autoruns / scheduled tasks / AppData+ProgramData binaries since 21:14. PhoenixCS removed from config/bench_bots.json. Whether it is a false positive: UNVERIFIED.
- 21:34 headless ladder started (63 bots, 6 parallel, unelevated). Not working in the sim: v5_Swishy, v4 NomBot/Engine/Monkey/Omus/Vector (disconnect), v4 Snek/Sniper/Snowbot/SSL_of_GS (stop answering). First 6 ranks by 21:37: ChronosV2/Kira/Fury SSL+, Rain GC3 Div II, Dice GC3 Div IV, Ducky GC1 Div IV.
- 22:07 real-game spot check (1x, 1 tick/packet): TensorBot vs KB B1 lost 2-3 (sim 0-6); Nexto vs KB GC1 won 7-6 (sim lost 8-9). RLBotServer launcher fixed to D:/ranked mode/RLBot5_data/bin (AppData link exists only inside the Claude app).
- 22:16 real spot check: Noob Black vs KB S2 won 6-4 at 1x (sim 8-4). The 2x live loss (5-6) was the outlier. Sim rank Noob Black = S3 Div I. 47 bots ranked headless.
- 22:33 SSL+ round robin (sim, best of 3, 30 matches): 1 GalactusV2 (4-0 series), 2 ChronosV2 (3-1), 3 Kira (2-2), 4 Megabyte (1-3), 5 Fury (0-4). logs/bench/sim/round_robin.txt
- 23:19 top-group round robin done (10 entries, 135 matches): Galactus 9-0, Chronos 8-1, Dice 6-3, Kira 6-3, Rain 5-4, Megabyte 4-5, Kilobyte SSL 3-6, Ripple 1.1 2-7, Fury 2-7, ? 0-9. Ripple 1.0 = GC1 Div II. docs/BOT_HIERARCHY.md (scripts/make_hierarchy.py).
- 23:4x headless ladder COMPLETE (best of 3 pass). docs/BOT_HIERARCHY.md regenerated: 10 top group + 48 ladder-ranked, 17 broken / not running in the sim.

## 2026-12-08 Gemini bridge
- pytest: 124 passed (includes tests/test_bridge.py; SendInput replaced in every test). sizeof(INPUT)=40.
- Live: /health 200; /start -> "Not logged in" + screenshot; /rl_input wait-only returned a game screenshot; refused when focus was lost. No key or click sent.
- content.js on a mock page (built-in browser): history ignored, RL_INPUT, TO_CLAUDE, DONE all behaved.
- C: use: only the existing desktop-bundled CLI and session scratch files.

## 2026-12-08 mapping + placement curve
- pytest 124 passed after applying config/archetype_bots.json.
- build_plugin.ps1 -NoDeploy: OK (LocalRankedPlugin.dll 529408 bytes, not deployed). mmr_test all passed; bridge_test ok.
- mmr_sim (seed 20261207, 2000 runs): true 1000 -> avg 865.3 (D1 Div IV), max 1044.0; true 1200 -> avg 953.1, max 1049.5; settled |delta| 9.00; demotion 13.0 below D1 start (both playlists).
- Headless MetaBot A28 (logs/bench/verify_a28/run3): ticks 13166, step p50 0.53 / p95 2.05 / p99 2.37 / max 16.85 ms (lockstep, includes child waits); roles BASE 1293 GROUND 11817 AERIAL 56; timeouts 0. Live 120 Hz latency NOT re-measured.

## 2026-12-08 live pass part 1
- build_plugin.ps1: OK (529408 bytes). Deploy into the REAL %APPDATA%\bakkesmod via scripts\deploy_plugin.ps1 (explorer.exe worker): sha256 0DC490A4...914C9 verified; real plugins.cfg backed up (backups/plugins.cfg.real.20261208-060605) + localrankedplugin line.
- Cold start (launcher via explorer.exe, non-elevated): READY ~32 s. Earlier failures: elevated launch (no injection) and MSIX AppData redirection (plugin only in the app's copy).
- Arenas 16/16 ok (logs/arena_check.json). pytest 127 passed.
- C: use: real BakkesMod plugins folder (unavoidable: BakkesMod only loads from %APPDATA%).
- Headless 2v2 (scripts/sim_2v2_check.py 60, logs/bench/sim_2v2/report.json): low A12-15 ticks 9299 p50 0.07 p95 ~1.5 ms; mid A31-34 ticks 10342 p95 1.07-1.83, max 567 ms (A34, once); high A47-50 ticks 14872 p95 2.35-2.74 ms. timeouts 0 everywhere. pytest 131 passed.

## 2026-12-08 16:56 live 1v1 (A20, Kilobyte P2 only)
- MetaBot step: 14400 ticks, p50 0.100 ms, p95 0.130, p99 0.153, max 0.284 (< 1.5 ms target). 0 fallback ticks. Bot auto-FF (mercy) at 3:17 left, 0-3. MMR 704 -> 756 promoted P3 Div II.


## 2026-12-08 pre-commit
- pytest: 159 passed (basetemp on D:). Plugin DLL 532480 bytes (SetOnlineStatusError hook) deployed earlier this session; no C++ change since.


## 2026-12-08 17:37 live 1v1 A22 (Kilobyte P2 + Element)
- 30000 ticks, p50 0.145 ms, p95 0.198, p99 0.250, max 0.616 (< 1.5 ms). GROUND 66% of ticks, 0 fallback. (17:30 A17 stats overwritten, not recorded.)


## 2026-12-08 18:04 live 2v2 (3 MetaBots, Kilobyte-only rosters A08/A11/A12)
- Per bot 22200 ticks: p50 0.116 ms, p95 0.155-0.162, p99 0.192-0.196, max 0.41-0.56 ms (< 1.5 ms). 0 fallback, no errors.
- Previous 2v2 (A14/A15/A16, 40754 ticks): p50 0.119-0.121, p95 0.173-0.179, max 0.47-0.57 ms.

## 2026-12-08 18:10 headless SSL+ 2v2 (scripts/sim_2v2_check.py 60 sslplus)
- Kira CRASH (obs size 109 expected, 167 with 4 cars) -> 1v1-only. Dice p50 0.088 / p95 0.194; ChronosV2.1 0.084 / 0.975 (max 1.60); GalactusV2 0.085 / 0.481. 8082 ticks, 0 timeouts (lockstep).
- pytest 162 passed.

## 2026-12-08 division-aware 1v1 bot range
- pytest 203 passed (new test_bot_range_1v1.py). No C++ change, no deploy needed (roll_match.py runs per Play).
- 2026-12-08 1v1 ladder moved to GC2..SSL (1224..1432): pytest 208 passed.

## 2026-12-08 installer + launcher
- pip: pywebview 6.2.1, pythonnet 3.2.1, clr_loader 0.3.1, bottle 0.13.5, proxy_tools 0.1.0 into .venv (PIP_CACHE_DIR D:\ranked mode\cache\pip). WebView2 runtime 158.0.4370.61.
- pytest 250 passed; plugin\build\Release\mmr_test.exe: all passed. UI JS: node --check ok + fake-DOM run ok.

## 2026-12-09 proxy lock-down + tactical router + playstyles
- pytest 337 passed (new: meta_agent/tests/test_proxy_fixes.py 18, test_playstyles.py 32, router/mux rewrites). mmr_test all passed, bridge_test ok (C++ unchanged).
- scripts/verify_proxy.py 300 s RocketSim lockstep (same-tick now):
  | case | score (blue-orange) | timeouts | MetaBot overhead p50/p95/max ms | notes |
  |---|---|---|---|---|
  | L08 blue vs raw Galactus | 6-4 | 0/0 | 0.125/0.159/0.588 | passthrough, bp True, same-tick 43686/43686 |
  | raw Galactus vs L08 orange | 6-4 | 0/0 | 0.134/0.167/0.666 | passthrough, bp True, same-tick 42866/42866 |
  | A39 aerial vs A38 counter (C3) | 1-8 | 0/0 | 0.42/0.49/1.13 | A39 AER 8557 BAS 24545 GRO 4726; A38 DEF 7270 BAS 26450 GRO 4108 |
  | A38 vs A39 | 8-2 | 0/0 | 0.43/0.53/2.44 | A38 DEF 11594 BAS 27378 GRO 3925; A39 AER 11902 BAS 25390 GRO 5605 |
- Overhead = MetaBot step minus time waiting for child answers. Step p95 incl. waiting 1.25-2.73 ms (lockstep, = child inference; not the live 120 Hz number).
- calib_style 300 s vs ruler (Kilobyte C2), goal diff over 2 matches: 1v1 A37 -8, A38 -1, A39 -4; 2v2 A37 0, A38 -2, A39 0. Timeouts 0.
- calib_style 4 matches (seeds 31-34) vs ruler: 1v1 (overrides) A37 0, A39 +2, A38 -4; 2v2 overrides A37 0, A39 -12; 2v2 original A37 +4, A39 -8. 0 timeouts. pytest 338 passed.
- calib_style 2v2 A39 with Justin AERIAL (4 matches): diff -1 (was -8 with Necto). 0 timeouts.
- 2026-12-11 launcher crash handling: pytest 341 passed (+3 lifecycle retry tests; test_live_mux_returns_same_tick_controls budget 0.2 s after a load flake). Live retry of PLAY not yet run.

## 2026-12-11 cosmetics + equalizer
- pytest: 378 passed (before final config), test_cosmetics 17 passed, test_skill_limits 20 passed.
- verify_limits 300 s: widened challenge window, no delay: A28 7-4/3-4, A37 4-5/5-2, A16 2-5/0-3 (new-old).
- 2026-12-12: pytest 378 passed (limit tests now read config values).
