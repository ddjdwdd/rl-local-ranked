# PROJECT_STATE (updated 2026-12-06)

## Phase checklist
- [x] Task A scaffold (repo, CLAUDE.md, configs)
- [x] Phase 0 env discovery (`scripts/setup_env.ps1` -> `runtime/env_discovery.json`)
- [x] Phase 0.5 bot research (`docs/BOT_RESEARCH_REPORT.md`) — approved 2026-12-06 (Epic RocketLeague.exe, multiplexer architecture)
- [x] Phase 1: router+multiplexer, tests, benchmarks, live -rlbot matches (118 pkts/s, MetaBot step p99 0.37 ms) DONE. Flip resets: user reported seeing Ducky hit one live (human-observed, detector saw none in 300 s, not data-verified)
- [~] Phase 2: plugin builds, injects and loads; 99 UFunction paths verified; live firing logged (docs/UE3_HOOKS_REFERENCE.md). Signatures, scoreboard, natural match end NOT verified.
- [x] Phase 3 (2v2 launch also verified; physical 2v2 mouse click not tested): 1v1 tile unlock + Play -> local MetaBot match VERIFIED by user click (2026-12-06). 2v2 click, native rank rendering not yet verified.
- [x] Phase 4 DONE 2026-12-06: local MMR + profile/history; native tiles/header; real MatchType_PublicRanked_TA flow offline (Finding Player, ranked post-match, division-up 1v1, placement completion 2v2); 2v2 bots = Party Cannon V2; profile reset to 600 / 0 placements at close. Tier promotion/demotion not shown on screen (user waived). Full summary: docs/GEMINI_INSTRUCTIONS.md
- [ ] Phase 5 not started (now also includes the Authentic Online Competitive Immersion & Toxic AI Chat spec, see bottom); Phase 6 not started

## Verified local paths (checked on disk 2026-12-06)
| Item | Path / value |
|---|---|
| RL (Epic, 64-bit, current) | `D:\epic\rocketleague\Binaries\Win64\RocketLeague.exe` (37.4 MB). Folder also has `RocketLeague_EAC.exe` and `EasyAntiCheat\`. **Not yet verified that RocketLeague.exe launches without EAC.** |
| RL 2018 v1.42 (32-bit, Steam-emu, "_Offline Unlocker") | `D:\rl\rl\Rocket League 2018 v 1.42\Rocket League\Binaries\Win32\RocketLeague.exe` — belongs to a separate prior project (`D:\rl\rl`, has its own CLAUDE.md/PLAN.md). |
| Steam RL | not present (`D:\SteamLibrary\steamapps\common` has no RL) |
| BakkesMod exe | `D:\BakkesMod\BakkesMod.exe` (installers in `D:\ranked mode\installers\`) |
| BakkesMod data | `C:\Users\mu\AppData\Roaming\bakkesmod\bakkesmod` (version.txt = 229, injectorversion = 33) |
| BakkesMod SDK | `...\bakkesmod\bakkesmodsdk\include\{bakkesmod,utils}`, `...\bakkesmodsdk\lib\pluginsdk.lib` |
| RLBot v5 | **RLBotServer NOT found.** Found `D:\ranked mode\RLBot\bin\launcher.exe` (2.3 MB, "RLBot5 Launcher") and `D:\ranked mode\installers\rlbot-v5-installer.msi` (1.66 MB); install log exists, install outcome unverified |
| Weights / BotPacks | none on disk |
| Python | 3.15.2 at `C:\Program Files\Python315\python.exe`; also py 3.15-32, 2.7-32. No venvs; no rlbot/torch/onnx/pytest installed |
| Rust | `C:\Users\mu\.cargo\bin\cargo.exe`, rustc present |
| Zig 0.17.1 | `D:\rl\tools\zig-x86_64-windows-0.17.1\zig.exe` |
| Git 2.56.1, Node, winget | present |
| **MSVC / VS / MSBuild / CMake / Ninja** | **NOT FOUND** (blocks Phase 2 plugin build) |
| CPU / GPU | Ryzen 7 5700X; AMD Radeon RX 6900 XT (no CUDA) |
| Disk | C: 37 GB free (of 111), D: 225 GB free |
| Running | Epic Games Launcher (RL not running) |

## Verified UE3 UFunctions
none yet (Phase 2).

## Active blockers / open questions
1. (resolved 2026-12-06) **Epic prerequisite UAC (PQE1223)** blocks any Rocket League launch via the Epic launcher; needs one approval on the PC. Until then no live `-rlbot` match, no flip-reset check, no in-game verification.
2. True Softmax-T only for Ripple (ONNX `logits`); GGLBot `.lt` models need a Python port of the C++ obs/action code.
3. No verified flip-reset bot (Chronos/Ducky to be checked in game).
4. Season 23 competitive map pool unverified.
5. C: has 33.7 GB free; keep installs on D:.

## Commands
- Tests: `.venv\Scripts\python.exe -m pytest -q` (45 pass)
- Child bench: `$env:PYTHONPATH='.'; .venv\Scripts\python.exe scripts\bench_children.py <BotFolder> bot.toml 12`
- Mux bench: `.venv\Scripts\python.exe scripts\bench_mux.py config\roster_phase1.toml 25`
- Live match (after UAC fix): `.venv\Scripts\python.exe scripts\launch_match.py config\matches\test_psyonix_1v1.toml 10`
- Discovery: `powershell -NoProfile -ExecutionPolicy Bypass -File scripts\setup_env.ps1`
- Configs: `python -I scripts\gen_configs.py`

## Phase 1 updates (2026-12-06)
- Installed: Python 3.12.10, CMake 4.4.4, VS Build Tools 2022 (MSVC 14.44.35207, `D:\VS2022BuildTools`), RLBotServer v5.0.1 (`D:\ranked mode\RLBot5_data\bin`, junction from `%LOCALAPPDATA%\RLBot5`), botpack r-59 (`D:\ranked mode\botpack`, junction `RLBot5_data\bots`), torch-archive CPU runtime.
- Venv: `D:\ranked mode\rl-local-ranked\.venv` (Python 3.12). pip cache/TEMP: `D:\ranked mode\cache\pip`, `D:\ranked mode\tmp`.
- Resolved blockers: toolchain (installed), Python (3.12 venv), RLBotServer (installed), bot weights (botpack). C: free 33.7 GB.
- **New blocker:** Epic launcher cannot start Rocket League: prerequisite `EasyAntiCheat_EOS_Setup.exe install` fails (PQE1223, elevation not approved). Needs a UAC click on the PC (or user launches RL once from Epic). Computer-use access request timed out.
- Phase 1 bots in roster: BASE Megabyte (`--no-ui`), GROUND Nexto, AERIAL ChronosV2, DEFENSE Rain. Ducky, KilobyteReduced, Ripple, LeBot, SeerV6 also benchmarked OK. GGLBot accepts `--skill 0..22` (22 levels, likely maps 1:1 to B1..SSL; unverified) and `--no-ui`.
- Bots resolve `../../torch-archive` relative to their exe folder, so children must run with cwd = exe folder.
- Verified map UPK ids come from rlbot lib; S23 competitive pool still unverified.

## Live results 2026-12-06
- Live -rlbot works: RL 64-bit Epic launched by RLBotServer; packet rate 110-118/s with FPS cap 240 (cap 60 gave 62/s).
- MetaBot live: mux.step p50 0.21 / p99 0.37 / max 0.57 ms over 11213 ticks; CPU game ~200% (of 1600), bots ~9-22%.
- Kilobyte ladder (Bronze I..SSL): MetaBot 4-0, 1-1, 2-1, 2-0, 2-1, 2-1, 2-1 (75 s each, one sample, see BUILD_AND_TEST_LOG).
- Launch rules: no BOM / forward slashes in toml; run_command without spaces in path; Nexto needs junction `D:
anked mode	orch-archive`.
- Match configs: config/matches/test_*.toml; scripts: observe_match.py, ladder.py. Screenshots via PowerShell GDI (computer-use cannot see RL).
- Next: Phase 2 BakkesMod plugin + UFunction dump.

## Phase 2 (2026-12-06)
- Build: `powershell -File scriptsuild_plugin.ps1` (CMake is in the WinGet package folder on C:, found via PATH). Plugin DLL deployed to `%APPDATA%akkesmodakkesmod\plugins\LocalRankedPlugin.dll`.
- Load: BakkesMod.exe running, then rcon `plugin load localrankedplugin` (scriptsm_rcon.py). Console control: `powershell -File scripts\lr_cmd.ps1 "lr_ping"` (plugin polls data/lr_cmd.txt).
- Verified: 99 UFunctions (docs/UE3_HOOKS_REFERENCE.md). `GFxData_PlayerSkill_TA` and `SkillRatingChange` are not in this build's name table.
- Blocker for Phase 3: Competitive tiles show UNAVAILABLE offline; need to override the availability/accessible-playlist data.

## Phase 3 (2026-12-06)
- Plugin commands (via data/lr_cmd.txt, `powershell -NoProfile -ExecutionPolicy Bypass -File scripts\lr_cmd.ps1 "<cmd>"`): `lr_ue_init`, `lr_unlock`, `lr_trace <Function ...>`, `lr_start_match 10|11`, `lr_call`, `lr_active`, `lr_init_rows`.
- Setup after each game start: load plugin (`scripts\bm_rcon.py "plugin load localrankedplugin"`), then `lr_ue_init`, `lr_unlock`; then Play > Competitive and click 1v1.
- RLBot bridge: plugin/RLBotBridge.cpp; roller: `python -m meta_agent.roll_match 10|11`; outputs runtime/current_match.{json,toml}.
- Build-specific offsets (GNames/GObjects RVAs) are for RocketLeague.exe 1.0.10897.0; re-verify after updates.
- Known gap: plugin must be loaded/unlocked manually each game start (auto-load via plugins.cfg not done).

## Phase 5 addition — Authentic Online Competitive Immersion & Toxic AI Chat (user spec 2026-12-06)
Status: SPEC ONLY, not started. Order: finish Phase 4 first; build this in Phase 5 alongside the MetaBot archetype wiring (Softmax-T / obs-delay / specialist routing) and auto-unlock on startup. Items marked (user-stated) come from the user's spec and are NOT verified against the game; every UFunction/widget name below must be resolved by GObjects dump and logged in docs/UE3_HOOKS_REFERENCE.md before use.

1. **Official 4-15 s matchmaking UI + countdown (`plugin/MatchmakingHook.cpp`)**
   - Clicking Competitive 1v1/2v2 must NOT launch the match instantly.
   - Drive the native Scaleform matchmaking status UI (`GFxData_Matchmaking_TA` / top-right searching widget) through a rolled 4-15 s "Searching..." timer, cancelable if the player cancels the queue, then the native "Joining..." 3... 2... 1... countdown, and only then fire `RLBotBridge` -> `RLBotServer`.
2. **Authentic online-competitive in-game flags + pause menu (BakkesMod C++)**
   - Use the GObjects dumper (user: "2.8 s") on `GameEvent_Soccar_TA`, `GFxData_StartMenu_TA`, `GFxData_Chat_TA` so offline `-rlbot` matches behave like live Competitive:
     - Remove "Change Team" from the pause menu.
     - Enable "Vote to Forfeit" / "Concede" (user-stated: unlocks at 3:30 remaining / 90 s elapsed); it must cleanly end the match, apply the local Glicko-2 MMR loss, save `data/player_profile.json` + `data/match_history.jsonl`, and show the post-match screen.
     - Enable human Quick Chat and Text Chat offline and forward every message the human sends to MetaBot (via `MatchComms` or a local pipe) so bots react.
3. **Contextual + toxic AI chat engine (`meta_agent/chat_brain.py`)**
   - Use RLBot v5 native `MatchComms` (`display` string + `team_only` filter) so bots send standard Quick Chats and custom text into Rocket League's real chat box, including private team chat in 2v2. (Whether `display` text reaches the in-game chat box is UNVERIFIED.)
   - Roll a hidden chat personality/toxicity profile per bot into `runtime/current_match.json`: `silent_grinder`, `wholesome_gg`, `passive_aggressive`, `what_a_save_spammer`, `tilted_2v2_teammate`, `full_toxic_text`.
   - Two-tier zero-lag architecture; it must NEVER block the 120 Hz driving loop:
     - **Tier 1 (event + tilt state machine):** detects goals, whiffs near net, own goals, saves, demos, kickoff goals, score swings and the human's quick chats; replies with human-timed bursts (0.4-1.8 s delay, 0.25 s triple-spam, 3 s cooldown); 2v2 bot teammates vote to forfeit when tilted.
     - **Tier 2 (async local small LLM, optional/toggleable):** separate low-priority background thread, triggered ONLY during goal replays, demos or replies to human chat; calls a tiny local GGUF model (e.g. `llama.cpp` Vulkan backend so it does not compete with the CPU bot threads), prompted with live match telemetry + persona + tilt level, to produce short RL trash talk.
     - Create the JSONL dataset schema `data/toxic_chat_training.jsonl` for optional later LoRA fine-tuning.
   - Disk rule applies: model files, llama.cpp and caches go on D:.

### Phase 4 update 2026-12-06 19:58 — native online-ranked match flow (VERIFIED live 1v1)
- Plugin makes the RLBot match a real MatchType_PublicRanked_TA: PRE GameEvent_TA.GetMatchTypeFromOptions appends `?Public` (engine Concat_StrStr) + sets GRI_TA.ReplicatedGamePlaylist; ShouldCancelMatch script patched to `return false` (restored on unload); PickTeam -> human team via LoginURL ?Team= (CVar lr_human_team); WaitingForPlayers.ForceMatchStart after bot joins (2-5 s "Finding Player").
- Result: COMPETITIVE [SOLO] header, READY/Finding Player UI, ranked post-match (emblems, MMR+delta, current tier), native division-up.
- Remaining: bot "AI" badge, PreMatchLobby, 2v2, bot reservation/UniqueId, profile reset to 600 before real use.
- 2026-12-06 20:11: 2v2 ranked flow verified live (Party Cannon V2 bots for all 2v2 slots, user decision); placement completion screen verified (P3, 10/10); UpdatedPlayerSkillRating.MMR@28/PrevMMR@128 are mu-scale ((mmr-100)/20) — game tiles now equal plugin MMR.


## Phase 5 plan (2026-12-06)
Full approved plan (5A/5B/5C, review notes, new requirement: bot chat incl. toxic text must show in the REAL in-game chat box — MatchComms first, else the game's own chat path via the plugin, overlay last resort) is in CLAUDE.md section "Phase 5 plan". Status: not started.

- 2026-12-06 (Phase 5A, in progress): **2v2 bots changed (user correction):** Party Cannon V2 is no longer the global 2v2 bot. `meta_agent/roll_match.py` now emits MetaBot for all 1v1 and 2v2 bot cars; each MetaBot resolves its own rolled archetype by car name (`meta_agent/meta_bot.py resolve_roster`, RLBot v5 sets `Bot.name` from the match config car name) and lazy-spawns only that archetype's children from `config/archetype_bots.json` (1v1 max 3, 2v2 max 2 -> 2v2 worst case 3 MetaBots + 6 children = 9 processes, Phase 4 Phase1-roster worst case was 15). Party Cannon V2 allowed only as a Platinum archetype slot (none assigned now). pytest 58 passed. Live 2v2 not yet run.
- 2026-12-06 Phase 5A DONE (commit feat(phase5a)): MetaBot archetype wiring (config/archetype_bots.json, 1v1 max 3 / 2v2 max 2 children, verified live 1v1 A17 + 2v2 GC switching), plugin auto-load via plugins.cfg (backup backups/plugins.cfg.bak-20261206) + AutoReady (verified on cold start: AUTO-READY try 1), one-click launcher `scripts\launch_local_ranked.bat` (cold start verified up to AUTO-READY). UNVERIFIED: warm-up match exit via plugin `unreal_command disconnect`; main-menu map name (AutoReady treats map names containing "menu" as menus); post-match auto re-sync.
- Launch: double-click `D:\ranked mode\rl-local-ranked\scripts\launch_local_ranked.bat`.
- 2026-12-06 21:00 BREAK (user low on usage). 5A done. 5B in progress: DONE forfeit (native, verified), kickoff insta-win fix (CanCheckForForfeit patch), placement scoreboard tier fix, music_p menu detection. NEXT: (1) online pause layout test: during a ranked match queue `lr_set GFxData_GameEvent_TA bOnline 1`, user presses Esc (Claude must NOT send keys to the game); (2) queue banner test: `lr_set GFxData_Matchmaking_TA bSearching 1` + CountdownSeconds in main menu, fallback = stretch RankedFoundPoll delay to 4-15 s; (3) offline chat -> MetaBot; then commit 5B, then 5C. Profile is reset to 600/0 (backups/player_profile.pre5a.json).

- 2026-12-07: 5B pause menu = online layout via GFxDataStore_X.SetBoolValue(GameEvent,row,bOnline,1) (user-verified). Remaining 5B: queue banner 4-15 s, offline chat.
- 2026-12-07: 5B queue UI done (SEARCHING 4-15 s, JOINING, 3-beep countdown, loading screen via own launcher without -nomovie, launcher=NoLaunch). Remaining 5B: loading-screen game mode label (check), cancel-click test, estimated queue time, offline chat.
- 2026-12-07 18:45: 5B post-match + kick (all user-verified live):
  - Reload kick: red box = GFxShell_TA.AlertError(Error@0, Title@16, ModalClass@32=GFxModal_Error_TA) on EVERY live GFxShell_TA (CreateModal_NoShow on the first shell only did not draw).
  - PLAY AGAIN (ranked post-match) -> fake 4-15 s queue: GFxHUD_TA.PostMatchRequeue -> GFxData_GameEvent_TA.PostMatchRequeue (Flash event hides 'Tab PLAY AGAIN') -> GFxData_MenuTree_TA.StartMatchmaking (patched 04 0B while post-match; PRE hook registered at load -> QueueStart) -> real GFxData_Matchmaking_TA.StartMatchmaking never runs.
    - NEVER patch GFxData_Matchmaking_TA.StartMatchmaking (optional params): appError 'Unknown code token 04' -> game crash (18:34).
  - 60 s post-match: offline GameEvent_TA.Finished.OnGameStateTimeLapsed (FinishTime=60) loads a NEW match -> patched to return; own 60 s timer -> GFxShell_TA.HandleConnectionError(4, "", "Match has concluded.") + disconnect = CONNECTION LOST '?' box in main menu (matches online). Skipped if in freeplay / no ranked GameEvent.
  - Forfeit: lr_ff [team] = Team_TA.Forfeit() (what a passed vote calls); match_end falls back to the non-bForfeit team if MatchWinner/GameWinner are unset.
  - Open: queue re-click cooldown after cancel (user report, details pending); freeplay after post-match: no kick verified live; Play Again disarmed on non-ranked match types (built 18:44, verify); test profile now P1 Div IV 667 MMR -> restore backups/player_profile.pre5a.json before real use.
- 2026-12-07 19:30: **5C DONE** (bot chat):
  - Delivery: RLBot MatchComms does NOT reach the chat box; plugin calls HUDBase_TA.Message_TA with the bot's PRI from runtime/bot_chat.jsonl (verified live: bot text reactions + replies to human chat). Bot quick chat ID path: plugin ok=1, on-screen UNVERIFIED.
  - meta_agent/chat_brain.py (in each MetaBot): 6 hidden personalities (silent_grinder 25, wholesome_gg 20, passive_aggressive 20, what_a_save_spammer 20, tilted_2v2_teammate 10, full_toxic_text 5) rolled in roll_match.py; 21 events x 3 unique reactions per personality (no back-to-back repeat, user request); timing 0.4-1.8 s, 0.25 s burst spacing, 3 msgs -> 3 s cooldown; 2v2 tilted flames team-only; tilted FF vote when down 2+ after 90 s (plugin BotFfVote, UNVERIFIED live); open-net miss = position heuristic (UNVERIFIED vs game stats).
  - Tier 2 (async local LLM over llama.cpp HTTP) wired, default OFF (config/chat.json); data/toxic_chat_training.jsonl schema + 6 examples. Nothing downloaded.
  - 5B polish: plugin MMR logs rounded (lround); MetaBot idles on ball-less packets (IndexError in mux after match end).
  - Open: freeplay Tab Play-Again disarm (built 18:44) UNVERIFIED live; queue cooldown after cancel (no details); profile = pre5a (restore again if test matches changed it).
  - Test aid: data/chat_personality.flag forces one personality (gitignored, removed).
- 2026-12-07 (Phase 6 start): **User decision: no local AI model (Tier 2 LLM) — chat stays rule-based Tier 1 only; tier2.enabled=false, nothing downloaded.**
- Queue cooldown after cancel = Phase 3 repeat-click guard (HandlePrivilegeCheck ignored clicks within 5 s of the last Play click). Changed to: ignore while a fake queue runs or within 1 s.
- 2026-12-07 20:00-20:40: **Bot ladder bench** (user method): every bot climbs Kilobyte --skill 1..22 at 2x game speed. Rules: lead 7 = mercy (match stopped, skip 2 levels); win 1-6 = next level; loss by 1-2 = that tier Div II / Div I; loss by 3-4 = Div IV of last beaten tier; loss by 5+ = not specified yet. Files: scripts/bench_ladder.py (resumable; data/bench_stop.flag stops after the current match), config/bench_bots.json (27 v5 + 47 v4), logs/bench/ladder.jsonl + ranks.json + run.log.
  - v4 bots: D:/ranked mode/vendor/RLBotPack via EvilRLBot bridge (scripts/v4bridge.py, scripts/gen_v4_bots.py), Python 3.11 at D:/ranked mode/python311_pkg + venv vendor/EvilRLBot/.venv-v4-311.
  - 4x speed measured: game time 4.00x, but each bot packet covered 2 game ticks (packet.game_speed keeps reading 1.0).
  - Final ladder jumps (user): win 1-2 +1, 3-4 +2, 5-6 +3, mercy 7 +4. Loss: 1 = that tier Div II, 2 = Div I, 3-4 = Div IV of last beaten, 5+ = Div II of last beaten. Never kill conhost.exe under RLBotServer (bots then fail with 0xC0000142).
  - Loss by 5 = Div II, loss by 6 or 7 = Div I of the last beaten tier (user 20:27; 7 = Claude's reading, mercy can end a match there).
  - Backtrack (user): a loss after a jump replays the skipped levels one by one (lowest first, no further jumps); the lowest lost level decides the rank. scripts/bench_ladder.py plan_level(); pytest 105.
  - v4 bridge patch (our copy of EvilRLBot): ball prediction downsampled to v4's 60 Hz. Re-apply if vendor/EvilRLBot is re-cloned.
- 2026-12-07 21:10: headless ladder = scripts/sim_ladder.py (RocketSim 2.2.1, lockstep, config/sim/ captured messages). Sim results are separate (logs/bench/sim/); validate against real-game before binding archetypes.
  - Best of 3 (user 22:2x): the deciding (lowest lost) level is played 3 times, middle margin counts; 2 of 3 wins = beaten, climb on. Headless rematches use a new kickoff seed and swapped sides. pytest 108.
- 2026-12-07 23:45: bot bench complete -> docs/BOT_HIERARCHY.md. Next: rebuild archetype bot mapping from measured ranks (show table first), arena load check, release cleanup (profile restore, cold start, commit, Gemini handoff). Remind: remove Defender exclusion D:\ranked mode; run Claude non-admin.

## Gemini bridge (2026-12-08)
- Relay: `scripts\start_bridge.bat` (127.0.0.1:8765, log logs\bridge.log). Do NOT run it as administrator. Restart resets the 6-hop limit.
- Extension: `D:\ranked mode\chrome_claude_bridge` (outside this git repo). Gemini commands must be inside code blocks (see its README).
- Spawned Claude: `--permission-mode dontAsk`, prompt via stdin.
- CLI: %LOCALAPPDATA%\Claude-Data\*\claude-code\<ver>\*\claude.exe (2.1.335 verified), auto-detected.
- BLOCKER: CLI not signed in (extension loaded 2026-12-08).
- VERIFIED 2026-12-08 on real Gemini: editor, send, stop and reply selectors. VERIFIED: image attach + RL screenshot round trip. UNVERIFIED: real SendInput into Rocket League (never sent); a signed-in `claude -p` round trip.

## 2026-12-08 Phase 6 progress (Gemini-directed)
- config/archetype_bots.json = measured mapping (docs/ARCHETYPE_BOT_PROPOSAL.md). 2v2 eligibility UNVERIFIED live.
- Placement K multiplier 2.1 (config math.placement_k_multiplier): 10-0 from 600 -> 1000-1075. Built, NOT deployed (deploy needs RL closed or the plugin unloaded).
- 2026-12-08 06:10 VERIFIED: Claude desktop app = MSIX; %APPDATA% writes from inside it go to %LOCALAPPDATA%\Packages\Claude_pzs8sxrjxfjjc\LocalCache\Roaming. Real BakkesMod data = C:\Users\mu\AppData\Roaming\bakkesmod\bakkesmod (stock install, now + LocalRankedPlugin.dll + plugins.cfg line). Deploy ONLY via scripts\deploy_plugin.ps1 (explorer.exe worker). Start the game/launcher via explorer.exe from Claude (non-elevated, outside the package). Cold start verified 06:06 (READY ~32 s; lands on the title screen).
- 2026-12-08 06:20: headless 2v2 (4 MetaBots, children_2v2) verified in RocketSim lockstep for G, C1/C2, SSL tiers (scripts/sim_2v2_check.py). Live 2v2 still UNVERIFIED. Full session summary: full_project_context_handoff.md section 7.

- 2026-12-08 (Phase 6 live tuning, user-directed): red 'temporarily disabled' text removed (SetOnlineStatusError hook, verified on screen); freeplay Tab guard PASS; quick chat both ways PASS; live 1v1 step p50 ~0.10 ms. MetaBot: stale-child fallback to BASE + live meta_stats/child logs/meta_bot_errors.log. Mapping: v4 bots banned; Kilobyte shift -1 tier only at P3+ (bots +1 only if ladder >= P3); P3 forced Element; Party Cannon -1 full rank and added to Silver; SSL+ ladder config/ssl_plus_ladder.json (Fury 1382/1965, Kilobyte SSL 1409/2035 then Megabyte, Rain, Kira, Dice, ChronosV2.1, GalactusV2 every ~20/50). Auto-FF (bot teams): mercy lead 6 from 3:30 left, dropping 1 per 30 s from 2:00 to min 2; comeback rule from 2:00 left (rate (goals+2)/(min+1), deficit >= 4, expected < deficit-2) fires on the opponent's next goal, a bot goal discards it. pytest 159 pass. Open: live 2v2, release reset.
- 2026-12-08 18:12: VERIFIED live 2v2 (3 MetaBots): step p50 0.116 / max 0.56 ms, chat both ways, bot-team Forfeit ok, MMR 502 -> 547 promoted, menu return. NOT verified: tilted-teammate FF vote. Headless SSL+ 2v2: Dice / ChronosV2.1 / GalactusV2 OK; Kira crashes with 4 cars -> 1v1-only (ladder two_v_two=false, skipped in 2v2 rolls). pytest 162. Open: division-aware 1v1 percentile shift, release reset (both wait for the user).
- 2026-12-08: 1v1 division-aware bot range (config/bot_range_1v1.json, enabled) in meta_agent/roll_match.py: below 1382 the archetype tier comes from a per-division window (e.g. G3 Div I -> G3/P1, P3 Div IV -> C1, D1 Div I -> C1/C2, GC1+ -> SSL A47-A50); opponent MMR stays player MMR +-25; 2v2 and 1382+ unchanged. pytest 203. Not yet played live. Next (waits for user): Installer + Launcher, release reset.
- 2026-12-08: 1v1 SSL+ ladder moved into 1v1 GC2..SSL (Fury 1224 ... GalactusV2 1432+, labels now "SSL X"); 1v1 shift ends at 1224; Fury zone 1224-1253 = Fury + A47-A50, opponent MMR anchored to the player. 2v2 ladder unchanged. pytest 208. Not played live.
- 2026-12-08: Installer (Install_/Uninstall_RL_Local_Ranked.bat -> installer/setup.py) and pywebview launcher (launcher/app.py, desktop shortcut 'RL Local Ranked') built; config/install_manifest.json (19 bots, sources + sha256). Rank import: local logs (format UNVERIFIED: no rating in 34 offline logs), TRN (layout verified), manual; backups first. Toggles: bot range (off -> 1v1 ladder from 1342), bot chat, auto-FF (data/settings.json). pytest 250, mmr_test pass. Live launcher test + real installer run: by the user (pending). Then pre5a restore + GEMINI_HANDOFF_FINAL.

## 2026-12-09 proxy lock-down (NOT committed, waiting for the user's live test)
- Fixed: child MatchConfiguration agent_id patch (deepcopy raised -> unpatched), ball prediction forwarded before each packet when the child asks, same-tick controls live (5 ms budget, 20 ms warm-up) and headless, single-child passthrough (all SSL ladder steps; 1-child archetypes only when obs_delay 0).
- Router: tactical triggers in the own attacking frame, per-archetype priority/thresholds/kickoff role; default role BASE.
- Playstyles: 7 families (scripts/gen_configs.py FAMILIES), C1+ obs_delay 0, quirks opt-in (launcher style_quirks, default off, < GC1 only). New low-tier children TensorBot (B1-B2), Beast (B2-B3); Noob Black excluded. 1v1 no immediate archetype repeat.
- Open: A38 beat A39 8-1 / 8-2 at C3 (same bots, other roles) -> same-tier strength spread; G2..P2 archetypes are single Kilobyte -> identical unless style_quirks on.
- 2026-12-09 calibration: A37/A39 1v1 raised to the C3 ruler (router_1v1 overrides). Open: A39 2v2 (BASE + AERIAL Necto) -8 vs 2 rulers over 4 matches, with or without overrides.

### 2026-12-11 — bot cosmetics, launcher rank icon, equalizer (uncommitted)
- Bot loadouts: meta_agent/cosmetics.py + config/cosmetics.json; roll_match writes runtime/loadouts/<team><i>.toml and `loadout_file` per car (RLBotServer key verified in binary). Data: data/rl_data (items/palettes from rlbotgui.exe, titles from RL WebCache).
- Banner + title rolled into runtime/current_match.json (`cosmetics`); NOT shown in game yet (plugin PRI work, names UNVERIFIED).
- Launcher: rank icon slot launcher/ranks/<0..22>.png (EMPTY, no local image source) + "Unranked" during placements.
- skill_limits: widened challenge window = the equalizer (A/B about even); reaction delay code present, set to 0.

### 2026-12-12 — v1.0 (first public push)
- VERSION file = 1.0 (launcher title + header show it). Git tag v1.0. GitHub: public repo ddjdwdd/rl-local-ranked (user request "public repo").
- Steam: shortcut 'RL Local Ranked' fixed via scripts/steam_shortcut.py (launcher\app.py, StartDir project root). Launcher light "Steam (Shift+Tab, Input)" = gameoverlayrenderer64.dll in RocketLeague.exe. Steam was restarted via explorer (outside the Claude container). Steam Input/overlay in game UNVERIFIED (needs a Steam-started run).
- Bot buffs (user: "still too easy", no sims): challenge cancel 0.25 -> 0.15 -> 0.08, Kilobyte jump delay 3-8 -> 2-6 -> 1-4 ticks.
- OPEN: "bots randomly pause" - live stats of last match (A32/A29/A30, 27600 ticks) show 0-1 live wait timeouts, 1 stale fallback, no dead children: cause not found yet.
- Plugin: unchanged this session; deployed DLL sha256 eabcf82c... = plugin/build/Release (hot reload skipped: RL not running 18:06).
