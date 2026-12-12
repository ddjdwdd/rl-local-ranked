# GEMINI_INSTRUCTIONS (sync mirror) — last sync: **Phase 4 COMPLETE**, 2026-12-06 20:15

Project: **rl-local-ranked (OfflinePsyNet)** — 100% offline Local Ranked Mode for a non-EAC Rocket League (Epic build, launched by RLBotServer with `-rlbot`) + BakkesMod C++ plugin + RLBot v5 MetaBot.
Rules (user): **never guess, be certain; mark anything unverified as UNVERIFIED.** Use D: for everything (C: nearly full). Never touch live PsyNet / never call real StartMatchmaking. Never run downloaded binaries without approval. User works remotely from a phone: never ask them to create files. Keep the Epic account ID out of git/logs. 4-file logging protocol every turn: `logs/CONVERSATION_LOG.md`, `docs/PROJECT_STATE.md`, `logs/BUILD_AND_TEST_LOG.md`, `docs/GEMINI_INSTRUCTIONS.md` (this file, synced after every phase). Screenshots in `logs/screenshots/`.

## 1. Phase status
| Phase | Status |
|---|---|
| 0 env discovery | done |
| 0.5 bot research | approved |
| 1 MetaBot router + multiplexer | done (live 118 pkts/s, step p99 0.37 ms) |
| 2 BakkesMod skeleton + UE3 dump | done (plugin builds/injects/loads; UFunction paths in `docs/UE3_HOOKS_REFERENCE.md`) |
| 3 Competitive unlock + RLBotBridge | done (1v1 + 2v2 tiles unlocked offline; Play launches a local match) |
| **4 Local MMR + native promotion screen** | **DONE 2026-12-06** — see section 3 |
| 5 2v2 polish + one-click launcher + MetaBot archetype wiring + matchmaking UI + pause menu + toxic chat | not started (spec in section 8) |
| 6 calibration | not started |

## 2. Environment (verified on disk)
- RL: `D:\epic\rocketleague\Binaries\Win64\RocketLeague.exe` build **1.0.10897.0** (offsets below are for this build; re-verify after any game update).
- BakkesMod: `D:\BakkesMod\BakkesMod.exe`; plugin DLL deployed to `%APPDATA%\bakkesmod\bakkesmod\plugins\LocalRankedPlugin.dll`.
- RLBotServer v5.0.1: `D:\ranked mode\RLBot5_data\bin`. Botpack: `D:\ranked mode\botpack`.
- Repo: `D:\ranked mode\rl-local-ranked` (git). Python 3.12 venv `.venv`. MSVC `D:\VS2022BuildTools`, CMake.
- Tests: `.venv\Scripts\python.exe -m pytest -q` → **51 passed**. C++: `plugin/mmr_test.cpp`, `plugin/bridge_test.cpp`.

## 3. What Phase 4 delivers (all VERIFIED live with screenshots unless marked)
1. **Local MMR** (`plugin/MMRCalculator.*`, constants from `config/mmr_thresholds.json`): Glicko/TrueSkill-style mu/sigma, 10 placement matches (sigma 8.333 → 2.5), ~±9 per settled equal match, 4 equal divisions per tier, demotion buffer. Profile `data/player_profile.json` (git-ignored), history `data/match_history.jsonl`.
2. **Native menu**: Competitive 1v1/2v2 tiles show the local rank emblem + MMR (game's own number == plugin number), season-reward header (level from profile).
3. **Real online-ranked match flow offline** (the key result of this phase): the local RLBot match is created by the game as `MatchType_PublicRanked_TA`, so the game itself shows: `COMPETITIVE [SOLO]/[DOUBLES]` header, `READY ✓ / Finding Player` waiting UI, ranked post-match scoreboard (rank emblems, `[MMR change] [MMR]` per player, `LEAVING IN`, PLAY AGAIN, REPORT/BLOCK PLAYER), `CURRENT TIER` block, **native DIVISION-UP** (1v1, C3 Div II→III) and **placement completion** (2v2, "PROMOTION PLATINUM III — 10 OF 10 MATCHES PLAYED").
4. **Teams**: human always on the team from CVar `lr_human_team` (0 blue default, 1 orange, -1 random); bots fill the other slots (2v2: human + 1 bot vs 2 bots).
5. **Bots**: 1v1 = MetaBot (`meta_agent/bot.toml`, archetype roll near player MMR). **2v2 = MetaBot for all 3 bots too** (Phase 5A correction, user 2026-12-06: Party Cannon V2 is a fixed ~Platinum bot and must NOT be the global 2v2 bot; it may only sit inside a Platinum archetype slot via `config/archetype_bots.json`). Each 2v2 MetaBot finds its own rolled pick by car name and spawns at most 2 children (`children_2v2`); 1v1 spawns at most 3 (`children`). Names/MMRs shown are rolled by `meta_agent/roll_match.py`.
6. **Match end pipeline** (natural full time): hook `OnMatchEnded`/`EventMatchEnded` → read `runtime/match_summary.txt` → winner from `GameEvent_Soccar_TA.MatchWinner` → `ApplyResult` → save profile + history → re-cache skill + refresh tiles → `HandlePlayerSkillUpdated` → per-PRI `ReplicateSkillTier` (ranked scoreboard data) → console/toast reveal of the opponent archetype.
- NOT tested on screen (user waived; same code path as division-up): full tier promotion, demotion. Profile was **reset to 600 MMR / 0 of 10 placements in both modes** at phase close.

## 4. How the ranked flow works (plugin/LocalRankedPlugin.cpp, `HookRankedInit`)
All facts below were read from the game's own UnrealScript bytecode (scripts `bytecode_refs.py`, `who_refs.py`, `fn_list.py`, `bytecode_strings.py`, scratch hex dumps) and confirmed live.
- `GameEvent_TA.GetMatchTypeFromOptions(Options)` (only caller `GameEvent_TA.InitGame`): honor duel → `if HasOption(Options,"Public") return GetPlaylist().bRanked ? MatchType_PublicRanked_TA : MatchType_Public_TA` → Private / Tournament / AutoTournament / FaceIt / Lan → else `MatchType_Offline_TA`. RLBot's URL is `?game=TAGame.GameInfo_Soccar_TA?GameTags=PlayerCount8,5Minutes,Max1?Playtest` (no `?Public`).
  - **Fix**: PRE hook on GetMatchTypeFromOptions writes `GRI_TA.ReplicatedGamePlaylist`(@728) = 10/11 on every live GRI_TA and appends `?Public` to the Options FString using the engine's own `Object.Concat_StrStr` (engine-allocated buffer moved into the frame; old buffer leaked, a few bytes per match).
- `MatchType_PublicRanked_TA.ShouldCancelMatch`: first line `if (IsWaitingForPlayersTimeExpired()) return true`. `MatchType_Public_TA.IsWaitingForPlayersTimeExpired`: `Reservations && bAwaitingMigrationStart → false; switch(GameEvent.GetStateName()) { PreMatchLobby: false; WaitingForPlayers: TimeSeconds-WaitingForPlayersStartTime > WaitForPlayersTime(30); default: true }`. Offline `Reservations` is None → match cancelled at once.
  - **Fix**: patch ShouldCancelMatch script bytes 0..1 to `04 28` (EX_Return, EX_False); original bytes restored in `onUnload`.
- Start: `ShouldStartMatch` (Public/PublicRanked) needs `Reservations.AllPlayersInGame`/`IsFull` → never true offline. State `GameEvent_Soccar_TA.WaitingForPlayers.ForceMatchStart` = `StartInitialCountDown(); return;`.
  - **Fix** `RankedFoundPoll`: poll GameEvent `PRIs` count until 2 (1v1) / 4 (2v2), wait rolled 2-5 s ("Finding Player"), call the state's ForceMatchStart via ProcessEvent.
- Teams: `MatchType_TA.PickTeam`: `if (bPreAssignedTeams && C is PlayerController_TA) TeamNum = GetIntOption(C.LoginURL, "Team", ..)`, else smallest team. **Fix**: PRE hook sets `bPreAssignedTeams` and appends `?Team=<n>` to the human's `LoginURL`.
- Rating data: `UpdatedPlayerSkillRating` (72+ bytes): Mu@0 Sigma@4 Tier@8 Division@12 MatchesPlayed@16 Placement@20 WinStreak@24 **MMR@28** Playlist@32 PlayerID@40(UniqueNetId, 72 bytes) PrevMu@112 PrevSigma@116 PrevTier@120 PrevDivision@124 **PrevMMR@128**. **The game displays every MMR field as value*20+100**, so Mu, MMR and PrevMMR must all be written as `(mmr-100)/20` (writing raw MMR showed 22915 instead of 1141). Game tier numbering: 0 unranked, 1 Bronze I … 22 SSL (plugin tier+1).
- Skill cache: `OnlineGameSkill_X.CacheSkill(rating, Playlist@136)` → `PlaylistSkillCache_X`; the UniqueNetId's EpicAccountId FString must point at a buffer the plugin owns. `GFxData_Playlist_TA.UpdateSkillData` skips while `bPlayerSkillsUpdated` is set → clear it before calling.
- Season reward: `OnlineGameSkill_X.SetPlayerSeasonReward` + `CacheSeasonReward`; level 6 = Champion verified on screen, other level numbers UNVERIFIED.
- Engine offsets (build 1.0.10897.0): GNames exe+0x2476938, GObjects exe+0x2476980; UObject Outer@0x40 Name@0x48 Class@0x50; UField.Next@0x60; UStruct Super@0x80 Children@0x88 PropertySize@0x90; UFunction Script@0x98 ScriptLen@0xA0; UProperty Offset@0x98; ProcessEvent vtable slot 67. States (`UState`, class name "State") hold state-overridden functions; ProcessEvent with a state's UFunction runs that version.

## 5. Daily use / commands
1. RLBotServer starts RL (`-rlbot`); start `D:\BakkesMod\BakkesMod.exe` (injects); load: `.venv\Scripts\python.exe -I scripts\bm_rcon.py "plugin load localrankedplugin"`.
2. Commands go through `data\lr_cmd.txt` (plugin polls every 0.5 s; append lines). **Wait ~2 s after a plugin (re)load before queuing commands, or they run before registration and are lost.** Setup: `lr_ue_init`, `lr_unlock`, `lr_rank_sync` (captures UniqueNetId, installs ranked/match-end hooks, caches skill, refreshes tiles + season header).
3. Play → Competitive → click 1v1/2v2 (or `lr_start_match 10|11`).
- CVars: `lr_ranked_playlist` (default **1** = online-ranked flow), `lr_human_team` (0), `lr_reveal_archetype` (1), `lr_ranked_postgame` (0, old experiment). Debug: `lr_profile_set <10|11> <mmr> <placement>`, `lr_probe_file` (PRE-hook every line of data/probe.txt → logs/ue3/hooks.log), `lr_mmr_probe`, `lr_season <lvl> <wins>`.
- Test aid: `data/fast_match.flag` → OneGoal mutator (first goal ends the match). Removed after tests.
- Build: `powershell -NoProfile -ExecutionPolicy Bypass -File scripts\build_plugin.ps1 -NoDeploy`, then rcon `plugin unload localrankedplugin`, copy DLL, `plugin load localrankedplugin` (copy fails while loaded).
- Logs: `logs/ue3/plugin.log`, `logs/ue3/hooks.log`.

## 6. Gotchas learned (keep)
- BakkesMod keeps **one PRE hook per function per plugin**; a second registration on the same function never fires → merge logic into one hook.
- Writing a script function's return value in a POST hook does not reach the caller. Change inputs in a PRE hook, patch bytecode, or call the game's own functions instead.
- Unreal FStrings that the engine will keep or free must be engine-allocated (use `Object.Concat_StrStr`), except where the engine deep-copies (CacheSkill).
- `LocalRankedPlugin.cpp` contains raw CR characters inside old char literals: edit it in binary mode (python bytes), never through a text-mode rewrite.
- `scripts\lr_cmd.ps1` is blocked by ExecutionPolicy; append to `data\lr_cmd.txt` directly. `bm_rcon.py` needs the venv (websockets).

## 7. Open items → Phase 5 (and later)
- Bot "AI" badge on scoreboard (user: hide with an overlay later; low priority). Bots are not real reserved players (no UniqueNetId/reservation).
- PreMatchLobby state (exists in `GameEvent_Soccar_TA`; not used yet).
- Phase 5 spec item 1: 4-15 s searching with cancel + "Joining 3-2-1" before launch (currently: instant launch, then 2-5 s "Finding Player" in-match).
- Plugin auto-load/auto-unlock on game start (still manual).
- MetaBot archetype wiring — Phase 5A in progress: `config/archetype_bots.json` (generated by `scripts/gen_archetype_bots.py`, hand-editable) maps all 50 archetypes for 1v1 and 2v2. BASE = Kilobyte `--skill <tier 1..22>` (author: rank labels provisional); GROUND = Necto D1-C3 / Nexto GC1+; AERIAL/DEFENSE specialists (ChronosV2/SeerV6/Rain, skill UNVERIFIED) only at GC1+; ChronosV2 excluded from 2v2 (modes undocumented). Softmax-T not applicable (no bot exposes logits); obs-delay + hysteresis come from the archetype tuning.
- UNVERIFIED: tier promotion/demotion screens (user waived), season reward level numbers other than Champion (6), S23 map pool, flip resets of Chronos/Ducky.
- Phase 6: calibrate MMR model + bot strength vs. rank.

## 8. Phase 5 spec (user, unchanged)
### Phase 5 addition — Authentic Online Competitive Immersion & Toxic AI Chat (user spec 2026-12-06)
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


## Phase 5 plan (2026-12-06)
Full approved plan (5A/5B/5C, review notes, new requirement: bot chat incl. toxic text must show in the REAL in-game chat box — MatchComms first, else the game's own chat path via the plugin, overlay last resort) is in CLAUDE.md section "Phase 5 plan". Status: not started.


## Phase 5A sync (2026-12-06)
- **Bots:** every bot car (1v1 and 2v2) = MetaBot. `meta_agent/meta_bot.py resolve_roster()` reads runtime/current_match.json, finds its pick by car name, spawns only that archetype's children from `config/archetype_bots.json` (table: docs/ARCHETYPE_BOT_MAPPING.md). Party Cannon V2 is not used (allowed only as a Platinum slot).
- **Verified live:** 1v1 A17 -> only Kilobyte --skill 10; step p99 0.18 ms. 2v2 GC -> 3 x (Kilobyte + SeerV6), BASE/AERIAL switching, p99 0.30 ms, 120 packets/s, bots ~4.3% CPU total.
- **Auto-load:** plugins.cfg has `plugin load localrankedplugin`. Plugin AutoReady (1 s loop): in menus (map name contains "menu" — UNVERIFIED name) runs UeInit -> Unlock -> RankSync until UniqueNetId captured; re-syncs 3 s after returning to menus from a match (UNVERIFIED live).
- **Launcher:** scripts/launch_local_ranked.bat -> .ps1 -> scripts/cold_start.py: starts BakkesMod, RLBotServer, launches RL by a human-only warm-up match (config/warmup_match.toml; RLBot v5 has no launch-only command), then queues `unreal_command disconnect` through data/lr_cmd.txt (RLBot ConsoleCommand "disconnect" did NOT work; rcon rejects unreal_command). Waits for `AUTO-READY: unlocked` in logs/ue3/plugin.log.
- **Gotcha:** killing RLBotServer leaves bot child processes running (found 3 orphaned Party Cannon Bot.exe).

## Status 2026-12-06 21:00 (break)
5A done (dcd9230). 5B: forfeit verified natively offline (3:30 rule, LOSS + ranked post-match), kickoff insta-win fixed, placement scoreboard fixed. Remaining 5B: online pause layout (bOnline test), queue banner (bSearching test / fallback), offline chat forwarding. See PROJECT_STATE.md last entry.

- Flash UI reads GFx data-store tables; writing a GFxData_* UObject property directly does not update the UI. Use GFxDataStore_X.Set*Value(Table, Row, Column, Value).
- RL is started by scripts/start_rl.py (not RLBotServer): RLBot's Epic launcher adds -nomovie. Match TOMLs must use launcher = "NoLaunch".
- 2026-12-07 (0c1086d): 5B Play Again -> fake queue (MenuTree.StartMatchmaking patch; never patch Matchmaking.StartMatchmaking = crash), post-match 60 s -> 'Match has concluded.' box + main menu, red KICKED box via AlertError, lr_ff = Team_TA.Forfeit(). Open: queue cancel cooldown, restore test profile, 5C.
- 2026-12-07: **5C done** — bot chat in the REAL chat box via plugin HUDBase_TA.Message_TA(PRI, msg, channel, bPreset, TimeStamp) fed by runtime/bot_chat.jsonl (RLBot MatchComms does not render). chat_brain.py: 6 personalities, 3 unique reactions per event, human-like timing, tier 2 LLM wired OFF. See docs/GEMINI_HANDOFF_5C.md.
- 2026-12-07 night: **Phase 6 bot bench done** — docs/BOT_HIERARCHY.md (58 bots), headless RocketSim lockstep runner, v4 bridge (+ ball-prediction fix), RLBotServer path fix. Next: archetype remap from measured ranks (show table first), arenas, release cleanup. See docs/GEMINI_HANDOFF_6_BENCH.md.

## Bridge (2026-12-08)
Local bridge built (see D:\ranked mode\chrome_claude_bridge\README.md for the command format). Claude behind it is read-only (`dontAsk`): ask it to read and report, not to edit or run. Phase 6 not started.

## 2026-12-08 Phase 6 status (Claude)
- Done: measured archetype mapping, placement K x2.1, v4-child cwd fix, deploy via explorer.exe (MSIX AppData redirection), cold start, 16/16 arenas in game, headless 2v2 (3 tiers OK).
- Needs the user at the PC: ranked tiles check, live 1v1/2v2 matches + latency, plugin re-checks, release cleanup. Details: full_project_context_handoff.md section 7.

- 2026-12-08 (Phase 6 live tuning, user-directed): red 'temporarily disabled' text removed (SetOnlineStatusError hook, verified on screen); freeplay Tab guard PASS; quick chat both ways PASS; live 1v1 step p50 ~0.10 ms. MetaBot: stale-child fallback to BASE + live meta_stats/child logs/meta_bot_errors.log. Mapping: v4 bots banned; Kilobyte shift -1 tier only at P3+ (bots +1 only if ladder >= P3); P3 forced Element; Party Cannon -1 full rank and added to Silver; SSL+ ladder config/ssl_plus_ladder.json (Fury 1382/1965, Kilobyte SSL 1409/2035 then Megabyte, Rain, Kira, Dice, ChronosV2.1, GalactusV2 every ~20/50). Auto-FF (bot teams): mercy lead 6 from 3:30 left, dropping 1 per 30 s from 2:00 to min 2; comeback rule from 2:00 left (rate (goals+2)/(min+1), deficit >= 4, expected < deficit-2) fires on the opponent's next goal, a bot goal discards it. pytest 159 pass. Open: live 2v2, release reset.

- 2026-12-08 2v2 verification pass: live 2v2 PASS (p50 0.116 ms, chat, bot-team FF, promotion, menu); tilted-teammate FF not rolled. Headless SSL+ 2v2: Kira 1v1-only (model crashes with 4 cars), Dice/ChronosV2.1/GalactusV2 OK. Details: docs/GEMINI_HANDOFF_6_LIVE.md. Waiting for the user before the percentile shift / release reset.
- 2026-12-08 division-aware 1v1 bot range done (config/bot_range_1v1.json, roll_match.py, test_bot_range_1v1.py, pytest 203). Not played live yet. Waiting for the user before Installer + Launcher.
- 2026-12-08 1v1 ladder in GC2..SSL done (Fury 1224, Kilobyte SSL 1254, Megabyte 1284, Rain 1313, Kira 1342, Dice 1372, Chronos 1402, Galactus 1432+). pytest 208. Waiting for the user before Installer + Launcher.
- 2026-12-08 Installer + launcher built (README.md has Install / Launch / Rank import / Uninstall). Local log rating format UNVERIFIED (no rating line in any of 34 offline logs). pytest 250, mmr_test pass. Waiting for the user's live launcher test before the pre5a restore and GEMINI_HANDOFF_FINAL.

## 2026-12-09 sync: proxy lock-down + tactical router + playstyles (uncommitted, awaiting live test)
See docs/GEMINI_HANDOFF_6_LIVE.md section "Proxy lock-down (2026-12-09)".

### 2026-12-11 sync
Bot cosmetics (presets/banners/titles) rolled per bot; loadouts live via RLBot loadout_file. Banner/title in-game display + rank icon images still open. Skill limits balanced (widened pre-jump cancel, no delay). Uncommitted, awaiting user live test.

### 2026-12-12 sync - v1.0
Public GitHub repo, tag v1.0. Bots buffed twice (cancel 0.08, Kilobyte delay 1-4). Steam shortcut fixed; Steam Input/overlay unverified. Open: random bot pauses (no cause in stats).
