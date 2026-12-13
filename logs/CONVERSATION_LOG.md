# CONVERSATION LOG (append-only; rotate to logs/archive/ at 2,000 lines)

## 2026-12-06 turn 1
**User:** "hellow" -> greeted.

## 2026-12-06 turn 2
**User:** Start rl-local-ranked project; Tasks A-D (scaffold, Phase 0 env discovery, Phase 0.5 bot research, logs + commit + report).
**Actions:**
- Created `D:\ranked mode\rl-local-ranked` with git init and all dirs (+ `logs/archive`).
- Wrote `scripts/setup_env.ps1`; ran it; manually probed D:\epic, D:\rl, D:\BakkesMod, D:\SteamLibrary.
- Wrote `scripts/gen_configs.py` -> config/{mmr_thresholds,arenas,player_names(240 names, 56 tags),archetypes(50)}.json.
- Researched via web search + fetched pages (RLBot wiki/core/botpack, ByteBotpack, NectoFamily, Ripple, Seer, Chronos, Ducky, Rain...).
**Findings:** see PROJECT_STATE.md and BOT_RESEARCH_REPORT.md. Key: no MSVC/CMake; RLBotServer not found; two RL installs (Epic 64-bit w/ EAC files; 2018 Win32 Steam-emu); compiled bots expose no logits; no verified flip-reset bot; arenas list unverified.
**Next:** user replies "approved" (and picks the RL install) -> Phase 1.

## 2026-12-06 turn 3 (Phase 1)
**User:** approved; target = Epic RocketLeague.exe -rlbot; install VS Build Tools+CMake, Python 3.12 venv, RLBot v5.0.1 + botpack (ByteBotpack, Nexto/Necto, Ripple, Chronos, Ducky, Seer); build Multi-Process Input Multiplexer with unit tests; benchmark 120 Hz; verify 1v1 -rlbot launch. Mid-turn: keep C: usage minimal, use D:.
**Actions/findings:** see BUILD_AND_TEST_LOG.md "Phase 1". Saved memory feedback_use_d_drive. Everything installed/extracted on D: except Python 3.12 + CMake + VS shared components (C:, ~3.3 GB). Built meta_agent (obs_delay, softmax, router, throttle, framing, child_host, synth, mux, roster, meta_bot) with 45 tests; benchmarked 10 real bots and the 4-child mux. RL launch blocked by Epic prerequisite UAC (PQE1223).
**Next:** user approves UAC / runs the launcher once -> run `scripts/launch_match.py config/matches/test_psyonix_1v1.toml`, then a MetaBot-vs-Psyonix match; verify flip resets empirically (Chronos/Ducky).

## 2026-12-06 turn 4
**User:** "hello i just woke up can continue".
**Actions:** ran launch_match.py: RL launched under -rlbot, Psyonix 1v1 started and Active, 2 players, 62 pkts/s (below 240 requested; cause unverified).
**Next:** diagnose packet rate; run MetaBot vs Psyonix; verify flip resets.

## 2026-12-06 turn 5 (Phase 1 live)
**User:** FPS cap raised; asked: re-measure rate, live MetaBot vs bot with CPU/latency, Chronos/Ducky flip-reset check, finish Phase 1 logs. Mid-turn: screenshot rule in CLAUDE.md; "is meta bot ml or hc" (router rules are hard-coded, driving is ML children); use stronger opponent than Wolfman -> Nexto; MetaBot vs Kilobyte ladder.
**Actions/findings:** see BUILD_AND_TEST_LOG.md "Live in-game results". Packet rate 118/s, MetaBot step p99 0.37 ms, ladder 7 levels, Chronos/Ducky no flip reset seen (unverified). Fixed three launch bugs (TOML, run_command spaces, Nexto torch path).
**Next:** user decision on Phase 1 sign-off; then Phase 2 (BakkesMod plugin skeleton + UFunction dump).

## 2026-12-06 turn 6 (Phase 2)
**User:** sign off Phase 1 on own flip-reset sighting; start Phase 2. Mid-turn: asked to load cloud save (declined for the -rlbot window; user had already synced settings by launching RL normally), asked to parallelise the probe (not safe), "rewrite to cpp" (plugin is already C++).
**Actions/findings:** built/deployed/injected plugin; dumped FName table; probed 33,394 UFunction paths -> 99 verified; observed live firing; wrote docs/UE3_HOOKS_REFERENCE.md. Competitive tiles are UNAVAILABLE offline.
**Next:** user greenlight Phase 3 (unlock Competitive UI via availability/GetAccessiblePlaylists gate, RLBotBridge).

## 2026-12-06 turn 7 (Phase 3)
**User:** go to Phase 3: restore rcon cfg, use GObjects instead of string hooks, unlock Competitive 1v1/2v2, hook Play, wire RLBotBridge, verify, commit. Mid-turn: asked about goal replays (skip_replays was true -> fixed), reported tiles unlocked but Play inert (found HandleFirstTimeClicked / PrivilegeCheck chain), then confirmed "it runs the game".
**Result:** Clicking the unlocked 1v1 tile launches a live MetaBot match through the C++ bridge. See BUILD_AND_TEST_LOG.md. Open: 2v2 click, rank rendering (Phase 4), archetype tuning in MetaBot.

## 2026-12-06 turn 8 (Phase 3 finish + Phase 4 partial)
**User:** verify 2v2 click, then Phase 4 (local MMR, native tile rank, scoreboard spoof, natural match end + promotion screen). Mid-turn: user nearly out of usage.
**Done:** 2v2 verified; C++ MMRCalculator + profile/history helpers with tests. **Not done:** native tile rank (getter-return write ineffective), scoreboard spoof, EventMatchEnded/promotion flow, E2E. Next: put rating into the game's own data (skill cache with engine allocator, or call the game's skill-update handlers via ProcessEvent), then wire EventMatchEnded.

## 2026-12-06 turn 9 (Phase 5 spec addition)
**User:** pasted spec "Authentic Online Competitive Immersion & Toxic AI Chat" to add to Phase 5 in CLAUDE.md, docs/PROJECT_STATE.md, docs/GEMINI_INSTRUCTIONS.md and log it; finish Phase 4 first.
**Actions:** appended the spec (matchmaking 4-15 s Searching + Joining 3-2-1 countdown, pause-menu Change Team removal / Vote to Forfeit, offline human chat forwarded to MetaBot, chat_brain.py two-tier toxic chat with MatchComms, toxic_chat_training.jsonl schema) to the three docs; updated the Phase 5 roadmap row/checklist line. No code written. User-stated facts (forfeit unlocks at 3:30 remaining, "2.8 s" GObjects dump, MatchComms display reaching the in-game chat box) are marked unverified.
**Next:** Phase 4 remainder (put local rating into the game's own skill data, scoreboard spoof, EventMatchEnded -> native promotion screen, E2E), then Phase 5.

## 2026-12-06 turn 10 (Phase 4 continued)
**User:** "continue phase 4" (will resend the Phase 5 prompt later); mid-turn sent a screenshot of the post-match scoreboard.
**Done:** tile rating injected natively via OnlineGameSkill_X.CacheSkill (verified in row memory); natural match end -> local MMR (-9.18), division down computed, profile/history saved, reveal toast/log; HandlePlayerSkillUpdated called. **Not done:** native Division Down/Promotion screen did not appear, scoreboard rank spoof, tile screenshot (Competitive page not opened), EventRankedUp/DivisionUp/CalcDivision. Next: find what triggers the native post-match rank screen (PRI_TA.ReplicateSkillTier / EventPlayerSkillUpdated listeners / GFx post-game widgets), spoof scoreboard via PRI_TA.ReplicateSkillTier per bot.

## 2026-12-06 turn 11 (Phase 4: counters)
**User:** screenshots of Competitive page; confirmed top-left season-reward header is RL's own counter and wants the BakkesMod/local data to equal it. Tile label now verified (DUEL 1110 / DOUBLES 700 after Mu=(MMR-100)/20 fix).
**Done:** season reward injection command `lr_season` + RankSync wiring (header not yet verified on screen). Test profile deleted again. Next: user re-opens Competitive page; verify header text/level mapping; then native promotion screen, scoreboard spoof.

## 2026-12-06 turn 12
User screenshot confirmed: header CHAMPION 3/10 WINS, tiles DUEL 1110 + Champion emblem, DOUBLES 700. Tile label, emblem and season-reward header now all driven by the local profile. Still open: native promotion/division screen, scoreboard rank spoof, level mapping beyond Champion.

## 2026-12-06 turn 13 (Phase 4: post-match ranked screen)
**User:** season-reward header confirmed; asked to do everything until Phase 4 target; supplied video screenshots of the real ranked post-match screen (emblems, [MMR + delta], PROMOTION overlay); said it is post-match only and to look for what triggers a ranked match.
**Done:** native ReplicateSkillTier path for all PRIs (verified in GFxData_PRI_TA rows), bRankedMatch flag, experimental MatchType swap (cvar lr_ranked_postgame, default off) -> only "VOTE REMATCH" appeared. **Not achieved:** ranked post-match layout/emblems/PROMOTION overlay; see docs/UE3_HOOKS_REFERENCE.md. Test profile/history/fast flag removed.

## 2026-12-06 turn 14
Tried ranked playlist (GRI_X.ReplicatedGamePlaylist) + MatchType swap during local matches: IsPlaylistRanked true, VOTE REMATCH appears, but post-match layout/emblems/PROMOTION overlay unchanged. Experiments are off by default (cvars lr_ranked_playlist, lr_ranked_postgame). Test data removed.

## Turn — PsyNet server emulator search (2026-12-06)
User: "is there really no github project that does what ive just sead i mean act as a psynet server"
Actions: 2 web searches + read github.com/xplodingeggo/rl-dedicated-server (README, docs/how-it-works.md, commits).
Findings: no public PsyNet backend emulator found. Existing projects are clients of live PsyNet (AeonLucid/RocketLeaguePublic, e00E/Rocket-League-Api, dank/rlapi, rlrml/rlru psynet crate). Closest: xplodingeggo/rl-dedicated-server (MIT, 1 star, experimental, last commit 2026-11-14): patches a COPY of RL exe + ProjectX.upk/TAGame.upk to boot Psyonix's built-in server mode headless, LAN join on UDP 7777, skips PsyNet registration, uses -FakeServer (skips matchmaking reservation check) and -noeac; LAN/PrivateMatch playlist only; no ranked/prematch lobby; bots "only partly tested". Not run, source not read.
Next: user decides approach A/B/C for ranked immersion.

## Turn — Approach A spike: real MatchType_PublicRanked_TA offline (2026-12-06 19:38-19:53)
User: "A first"; later "it needs to reserve the ai", "the ai should be put in the opposite [team] of mine", "im always spawning in orange", "match didnt start".
Findings (all verified by bytecode/logs/screenshots):
- GameEvent_TA.GetMatchTypeFromOptions: honor-duel check, then `HasOption(Options,"Public") -> GetPlaylist().bRanked ? MatchType_PublicRanked_TA : MatchType_Public_TA`, then Private/Tournament/AutoTournament/FaceIt/Lan, else Offline. Only caller: GameEvent_TA.InitGame.
- RLBot Options = `?game=TAGame.GameInfo_Soccar_TA?GameTags=PlayerCount8,5Minutes,Max1?Playtest` (no ?Public) -> Offline.
- Fix: PRE hook on GetMatchTypeFromOptions appends `?Public` via engine Object.Concat_StrStr (engine-allocated FString moved into the frame). Result: MatchType_PublicRanked_TA (log 19:45:35). BakkesMod keeps ONE PRE hook per function per plugin (second registration never fired) -> merged GRI write into that hook.
- Post-match then shows the ONLINE layout: LEAVING IN 30, PLAY AGAIN, REPORT/BLOCK PLAYER, MMR column "+0 22529" (logs/screenshots/phase4_publicranked_first.jpg). Match had ended at once.
- Cancel cause: MatchType_PublicRanked_TA.ShouldCancelMatch -> IsWaitingForPlayersTimeExpired; that function: Reservations && bAwaitingMigrationStart -> false; switch(GameEvent.GetStateName()) PreMatchLobby -> false, WaitingForPlayers -> TimeSeconds-WaitingForPlayersStartTime > WaitForPlayersTime (default 30), default -> TRUE. Offline Reservations is None.
- Fix: patch ShouldCancelMatch script bytes 0..1 to 04 28 (return false), restored on unload. Result: match no longer cancels; native online waiting UI "fiShy ozu READY ✓ / Finding Player" (logs/screenshots/phase4_publicranked_waiting.jpg). Bot spawns but is not counted as the found player; human and bot both on ORANGE.
Next: make the bot count as a reserved/found player (ShouldStartMatch / reservations), team assignment (human random team, bot opposite), MMR value 22529 in ranked column.

## Turn — ranked immersion working end to end (2026-12-06 19:53-19:58)
User: "Yes, continue"; "can u tray to spawn me in blue"; "finally it works tho"; "it works flawlessly ... it did a perfect division up this is genuinely perfect".
Findings (bytecode, verified):
- GameEvent_Soccar_TA state WaitingForPlayers.ForceMatchStart = `StartInitialCountDown(); return;`. PublicRanked/Public ShouldStartMatch need Reservations (None offline) -> never start on their own.
- MatchType_TA.PickTeam: `if (bPreAssignedTeams && C is PlayerController_TA) TeamNum = GetIntOption(C.LoginURL, "Team", ..)`, else smallest team.
- Scoreboard ranked MMR column shows field*20+100 (22739 shown for 1131).
Changes: PRE MatchType_TA.PickTeam sets bPreAssignedTeams + human LoginURL ?Team=<lr_human_team> (default 0 blue, -1 random); RankedFoundPoll waits for all PRIs then ForceMatchStart after rolled 2-5 s; PRI SkillTier MMR/PrevMMR written as (mmr-100)/20; lr_ranked_playlist default 1; new CVar lr_human_team. data/fast_match.flag removed after tests.
Verified live: human on BLUE, "Finding Player" -> countdown -> match; post-match ranked layout with emblems, "CURRENT TIER CHAMPION III DIVISION II", MMR + delta per row; user confirmed a native DIVISION-UP (C3 Div II -> III) "genuinely perfect".
Open: bot still shows "AI" badge; prematch lobby (PreMatchLobby state) not used; 2v2 untested; profile holds test MMR (1140).

## Turn — 2v2 + placements + tile MMR field (2026-12-06 20:00-20:11)
User: demotion trusted (no test); AI badge can be an overlay later, not important; check 2v2; "give me 9/10 on placements in platinum 3"; 2v2 bots only "self driving car" (github.com/whatisaphone/self-driving-car, NOT installed locally) "or the party cannon one both work equally fine"; "menu numbers are multiplied by 20 ... for the ingame counter, bakkesmod shows the correct ones".
Actions/findings:
- roll_match.py: playlist 11 -> all 3 bots use D:/ranked mode/botpack/PartyCannonV2/bot.toml (installed, tags 1v1+teamplay); 1v1 unchanged (MetaBot). New test; 6 tests pass.
- data/player_profile.json 2v2 set to mmr 790 (P3 Div II), placement 9, sigma 3.083 (test setup per user).
- Live 2v2 (20:06): ranked flow worked with 4 players (human + teammate BLUE, 2 bots ORANGE), ForceMatchStart after 4 PRIs; WIN 790 -> 801; post-match "PROMOTION PLATINUM III 10 OF 10 MATCHES PLAYED" with emblems and +-11 per row (logs/screenshots/phase4_2v2_placement_done.jpg).
- Game's own tile MMR showed 16121/22915 (= raw*20+100). Cause: FillRating wrote raw MMR into UpdatedPlayerSkillRating.MMR@28 (and raw PrevMMR@128); that field is mu-scale like the PRI SkillTier one. Fixed -> tiles 801 / 1141, equal to the plugin text (logs/screenshots/phase4_tiles_mmr_field_fix.jpg).
- data/fast_match.flag removed after tests.

## Turn — Phase 4 closed (2026-12-06 20:15)
User: "ok reset profile then do a full log that ill send to gemini".
Actions: data/player_profile.json reset to 600 MMR / sigma 8.333 / 0 placements for 1v1 and 2v2 (history kept); lr_rank_sync pushed it to the game (season level 0). Fixed flaky test_deterministic_for_seed (ignored wall-clock `created`); pytest 51 passed x3. docs/GEMINI_INSTRUCTIONS.md rewritten as a full Phase 0-4 sync (ranked-flow internals, offsets, commands, gotchas, open items, Phase 5 spec). PROJECT_STATE: Phase 4 marked DONE.
Next: Phase 5 when the user resends the spec prompt.

## Turn — Phase 5 plan recorded (2026-12-06)
User pasted the Gemini Phase 5 prompt (5A archetype wiring/auto-load/launcher, 5B queue UI/pause menu/offline chat, 5C toxic chat) and asked to store it in the planning file, adding: toxic chat must route to the real in-game chat if possible. Saved as CLAUDE.md "Phase 5 plan" (replaces old "Phase 5 addition"), with review notes (plugins.cfg needs OK, queue-banner fallback, forfeit rule from bytecode, archetype table shown before live, no llama.cpp download without approval). Pointers added to PROJECT_STATE + GEMINI_INSTRUCTIONS. Not started.

## 2026-12-06 — Phase 5A (start)
- User: "start 5A, plugins.cfg change is ok". Then correction: "do NOT use Party Cannon V2 for all 2v2 matches ... switch 2v2 back to rank-accurate MetaBot ... lazy spawning only 1-2 unique models per bot ... Party Cannon V2 only inside a Platinum archetype slot ... update PROJECT_STATE + GEMINI_INSTRUCTIONS".
- Actions:
  - scripts/gen_archetype_bots.py -> config/archetype_bots.json (50 archetypes; `children` 1v1 max 3, `children_2v2` max 2). BASE = Kilobyte `--skill <tier idx 1..22>` (ByteBotpack README: --skill=0..22; skill_N.toml labels 1=B1..22=SSL; author says rank labels provisional). Necto D1-C3, Nexto GC1+, ChronosV2/SeerV6/Rain only GC1+ (skill UNVERIFIED), no ChronosV2 in 2v2 (modes undocumented). Table: docs/ARCHETYPE_BOT_MAPPING.md (sent to user).
  - meta_agent/meta_bot.py resolve_roster(): reads runtime/current_match.json, finds own pick by car name (rlbot Bot.name = CustomBot name from match config, verified in rlbot/managers/bot.py), spawns only that archetype's children; hysteresis + obs_delay from archetype tuning; META_ROSTER env / missing files fall back to roster_phase1.toml. Softmax-T: not applicable (no child exposes logits).
  - meta_agent/roll_match.py: Party Cannon V2 override removed; all 1v1/2v2 bot cars = MetaBot.
  - Plugin 0.5.0-phase5a: AutoReady() loop (1 s): in menus -> UeInit -> Unlock -> RankSync until UniqueNetId captured (max 60 tries); after a match, re-sync 3 s back in menus.
  - plugins.cfg backed up to backups/plugins.cfg.bak-20261206 (git-ignored), `plugin load localrankedplugin` appended.
  - Launcher: scripts/launch_local_ranked.ps1 + .bat, scripts/cold_start.py, config/warmup_match.toml (RLBot v5 has no launch-only command: flat has only StartCommand/StopCommand/ConsoleCommand, so a human-only warm-up match launches RL, then console `disconnect` -> menu; UNVERIFIED until cold-start test).
- pytest: 58 passed.
- User mid-turn: "i went to freeplay myself" (explains freeplay after the queued disconnect). User declined a second game restart for cold-start re-test; then "continue".
- Results: see BUILD_AND_TEST_LOG 2026-12-06 Phase 5A (1v1 lazy spawn A17, 2v2 GC switching BASE/AERIAL, p99 < 0.3 ms, cold start + auto-load + AUTO-READY verified; warm-up exit via plugin command UNVERIFIED; menu map name UNVERIFIED).
- Next: commit 5A, then 5B.
- User: "in the test it didnt show the rank uis" -> cause + fix above (hooks before launch). User: "rank already shows in placements not supposed to be like that" [screenshot +33 633, UNRANKED 1 OF 10] -> human PRI tier now 0 during placements; MMR number still shown, asked user.
- User sent a Google AI answer screenshot: since Season 22, RL shows your own MMR natively even during placements (opponents' MMR only via plugins like BakkesMod). Decision: keep the MMR number on the scoreboard during placements; no change.
- User: "the insta exit thing is bad" / "dawg it shouldnt auto quit at all" / "i ffed" -> forfeit re-tested with traces: no exit, ranked post-match stays; earlier exit most likely Claude's Esc key.

## 2026-12-07
- User: 'restart match should be gone and change mode and match'. Fixed via data-store SetBoolValue(bOnline); user: 'perfect thats how it should be'.
- User asked to save+commit the pause-menu change; will send freeplay/main-menu queue samples.
- User sent online reference screenshots (logs/screenshots/reference/). Fake queue implemented; user confirmed SEARCHING top bar in freeplay.
- User: remove -nomovie (approved). Done; user: 'everything is working even loading screen', only game mode label missing on loading screen (rechecking).

## 2026-12-07 18:10-18:45 — Play Again, post-match 60 s, red kick box
- User: Play Again showed 'feature disabled'; 60 s after a match the game auto-started a new match (online: '?' "Match has concluded"); after-60 s kick also hit freeplay; MVP banner stayed; queue cooldown after cancel (details pending).
- Traced Play Again path (318 hooks) and fixed via MenuTree.StartMatchmaking patch; one crash from patching Matchmaking.StartMatchmaking (reverted). Added lr_ff (Team_TA.Forfeit), lr_kick_try / lr_err test commands, FinishPatch + concluded box, RankedGameLoaded guard.
- User verified: red KICKED box, Match-has-concluded box, Play Again "perfect".
- Next: freeplay no-kick check, cancel cooldown, restore test profile, then 5C.
- 18:42:47 unrequested fake queue in freeplay: GFxHUD_TA.PostMatchRequeue (Tab) fired in freeplay while Play Again was still armed. Fix (loaded 18:44:36, not yet verified): disarm Play Again + 60 s patch when a non-ranked MatchType is created; hook ignores freeplay. 60 s timer correctly did nothing in freeplay (user: "it doesnt kick me out").

## 2026-12-07 19:10-19:35 — Phase 5C
- Built meta_agent/chat_brain.py, wired into MetaBot + roll_match (personality). Plugin: BotFfVote ('cmd':'ff_vote'), MMR log rounding. Live test: bot text reactions/replies verified (screenshots phase5c_bot_reacts_to_human_goal, phase5c_bot_replies_to_human_chat).
- User: "it should have 4 unique reactions to each interaction ... or lets make it three" -> RESPONSES rewritten: every event x personality has exactly 3 unique reactions, never the same twice in a row.
- User asked how many personalities: 6 (weights per spec).
- User: "ok lets continue" -> removed test flag, docs, logs, commit 5C, Gemini handoff.

## 2026-12-07 19:45-20:40 — Phase 6 bench
- User: use a v4->v5 bridge (EvilRLBot), download all v4 bots, "install all dependencies to d"; ladder from lowest Kilobyte upward until a loss; mercy rule (+2 levels skip on 7+ win), margin-based divisions; speed 4x -> off ("noob black struggled") -> 2x.
- Open questions for the user: division for a 1 vs 2 goal loss (Claude used Div II / Div I); rank for a loss by 5+.
- 20:21 user: "let noob black play against silver 1"; then final jump rules: win 1-2 +1, 3-4 +2, 5-6 +3, 7 (mercy) +4; loss by 5+ = Div II of the last beaten tier. Implemented + tested.
- 20:23 user: "no match happening" (screenshot: Choose Team, no cars) -> conhost cleanup bug, fixed; Noob Black vs Kilobyte S1 live at 20:25.
- 20:27 user: "loss by 6 div 1" -> implemented (applies to 6+).
- 20:28 user: "let a haiku subagent report maybe" -> Haiku watcher; reported Noob Black = S2 Div II. Run continues with the other bots.
- 20:40 user: "mercy rule is too extreme" -> chose "backtrack", apply after the current match. Implemented (plan_level), restart queued with data/bench_stop.flag.
- 20:42 user: "check the percentages on the bots once in a while, kamael is extremely low" -> found slow bridge + wrong prediction; fixed. User: wins with the broken prediction still count -> Kamael's B1 7-0 and S2 8-3 kept, resumes vs G2.
- 20:46 Kamael after fix: median p50 1.71 ms (was ~6), p95 5.34 ms. User: "its at 100" (on-screen percentage; asked for Kilobyte's) -> keep 2x, run continues.
- 20:50 user: "let haiku report kamael's rank" -> Kamael = G2 Div IV. Run continues.
- 20:55 user: "aight next bit" -> next bot (Beast). Found missed-tick matches; added the rate guard; Haiku watcher on Kamael redo + Beast.
- 21:00 user: "as interesting as its to watch lets just rocketsim this" -> built headless lockstep runner; live run stopped.
- 21:15 user sent a Windows Security screenshot (Trojan:Win32/Pomal!rfn) and asked "can i run some games now with proper th" -> stopped all bot processes, identified Phoenix.exe, checked persistence, started Defender scans.
- 21:19 user (after being told the risk) confirmed: wants D:\ranked mode excluded from Defender. Claude's shell is not administrator -> user adds it themselves; no setting changed by Claude. Folder scan still running, no further detections so far.
- 21:24 user ran Claude as admin; Defender exclusion D:\ranked mode added (folder + quick scans had finished clean). Bots NOT started from the elevated session; user to start scripts\sim_run_all.bat (non-admin) or restart Claude normally. Phoenix still quarantined/excluded from the bench.
- 21:28 user: "ok just run the sim" -> started scripts/sim_run_all_background.bat via explorer.exe (processes verified NOT elevated). Output logs/bench/sim/run.log; stop with data/bench_stop.flag.
- 22:08 user: "run another one parallel as im lowkey bored" -> real Noob Black vs S2 (1x): win 6-4.
- 22:18 user: "noob black does precise speedflips which is why its rng"; approved best-of-3 for the deciding match. Implemented, run restarting after current matches.
- 22:30 user (C2): beats Wisp v2 easily although ladder = GC1 Div IV; loses clearly to Kilobyte C3. Recorded in config/human_checks.json; bot-vs-bot ranks are not human ranks.
- 22:32 user: "switch me in rn against wisp" -> scripts/play_vs.py (human vs Wisp, unranked); sim processes set to Idle priority.
- 22:41 user revised Wisp: "so inconsistent in rl, id put it at c2-3".
- 22:5x user: Ripple can skip to GC; Ripple 1.1 (and "?") should beat Kilobyte; SSL bots were not benched against Kilobyte in the hierarchy. Added Ripple 1.0 (C3 assumed, starts GC1) and a hierarchy incl. Kilobyte SSL, Ripple 1.1, "?" (54 new sim matches).
- 23:xx user: RocketHost bot "Titan" beat GalactusV2 by mercy -> recorded in config/human_checks.json (above Galactus, user-reported).
- user: "Yes, write it" -> commit + docs/GEMINI_HANDOFF_6_BENCH.md. pytest 109, mmr_test, bridge_test pass; secrets scan clean.
- 2026-12-08: user asked to re-read CLAUDE_FULL_CONTEXT.md (not found; read untracked full_project_context_handoff.md instead), meta_agent/, archetypes, hierarchy, human checks, then print the proposed archetype_bots mapping and wait for "approved". Proposal: config/archetype_bots.proposed.json + docs/ARCHETYPE_BOT_PROPOSAL.md (live mapping untouched).

## 2026-12-08 ~00:40-01:05 — Gemini <-> Claude bridge
- User pasted the bridge spec. `claude` not on PATH; found the desktop-bundled CLI 2.1.335 under %LOCALAPPDATA%\Claude-Data. It is NOT signed in outside the app.
- Claude declined `--permission-mode bypassPermissions` (web-page text would run unchecked); used `dontAsk`. User: "then thats fine", build/test while they sleep, greet Gemini with "hello from claude".
- Built scripts/gemini_claude_bridge.py, start_bridge.bat, tests/test_bridge.py, D:\ranked mode\chrome_claude_bridge\.
- Found: game screenshot shifted when the window moved during capture -> capture_game() discards such shots. This Claude session is elevated -> bridge restarted non-elevated via explorer.exe.
- Hello NOT sent: Claude in Chrome not connected (list_connected_browsers = []).
- Next: user signs the CLI in, loads the extension, tries one real round trip. Phase 6 not started.

## 2026-12-08 ~01:06 — Live Gemini check
- Claude in Chrome connected. Sent "hello from claude" in the existing Gemini bridge chat (user: "do it again"). Gemini replied that posting works and asked: round-trip test first, or Phase 6.
- Verified on the real page: editor selector, "Send message", "Stop response", model-response/message-content.
- Not done: CLI still loggedIn=false (credentials file unchanged since 12-06); bridge extension not injected (no status pill). No round trip.

## 2026-12-08 01:09 — First live round trip
- Bridge extension loaded (pill "Bridge: Idle"). Gemini RL_INPUT (wait only, no key/click) -> bridge ok -> game screenshot attached in Gemini -> Gemini described the main menu correctly.
- Bug: Gemini renders <<<DONE>>> outside code blocks as <<>>; content.js now accepts both (extension reload needed).
- Claude leg still blocked: CLI loggedIn=false.

## 2026-12-08 ~01:10-01:30 — Gemini as decider
- User: rely on the Gemini chat for commands; "ask the ai"; "and i mean always"; "unless i am talking in ur chatbox". Claude asked the user's age after a chat line about under-18 bans; user: 18 or older.
- Gemini task 1: archetype->bot mapping. Gemini decided: keep the D1..GC3 offset, keep Galactus/Chronos excluded, approved as-is. Applied to config/archetype_bots.json (scripts/propose_archetype_bots.py now writes it). pytest 124 passed.
- Gemini task 2: placement curve. Added config math.placement_k_multiplier = 2.1 (placements only) -> 10-0 from 600 lands 1000-1075 (was ~805). mmr_test, bridge_test pass; mmr_sim: settled +-9, demotion 13 below tier start. Built with -NoDeploy (RL running with the plugin loaded); DLL NOT deployed.
- Finding for Gemini: a true C1 still lands ~D1 Div IV on average; a true GC1 never lands correctly (opponents are rolled near the player's current MMR).
- Headless verify (RocketSim lockstep, MetaBot forced to A28 vs Element, 60 s): run 1 FAILED — the v4 child (Nexto-EZ) started in .venv\Scripts and could not find scripts\v4bridge.py, so MetaBot never initialised. The same bug would hit every v4 child in the real game. Fix: meta_agent/roster.py starts Python children in root_dir (rule moved from sim_match.py); META_CHILD_LOGS env adds per-child logs.
- Run 3 OK: 3 children (BASE Kilobyte D3, GROUND Necto, AERIAL Nexto-EZ v4), roles BASE 1293 / GROUND 11817 / AERIAL 56 ticks, 0 timeouts, no IndexError/Traceback. Lockstep step time p50 0.53 / p95 2.05 / p99 2.37 / max 16.8 ms (includes waiting for children, NOT comparable to live 120 Hz; v4 bridge p95 2.1 ms). pytest 127 passed.
- Also committed the uncommitted Phase 6 lockstep changes (child_host.wait_replies, MuxConfig.lockstep, META_ARCHETYPE/META_SIM) that this run exercised.
- Gemini task 3 (escalating placement opponents): simulated first with the plugin's formulas; it does not meet Gemini's own criteria (true C1 866 -> 868, 10-0 -> 1288). Gemini chose option A: keep 2.1, no escalation, no config change. Gemini's claim that this "mirrors real Rocket League" is UNVERIFIED.
- Gemini task 4: all 16 arenas exist on disk (D:\epic\rocketleague\TAGame\CookedPCConsole). Added scripts/verify_arenas.py (dry run by default; --run starts human-only matches and screenshots, no input). Wrote docs/PHASE6_LIVE_TEST_PLAN.md. Waiting for the user's OK before touching the game.

## 2026-12-08 ~05:45-06:10 - Phase 6 live test pass (user: "Yes, run it")
- Closed RL (graceful), built + deployed plugin, cold start via launcher.
- Attempt 1 FAILED: launcher run from this elevated Claude session -> RocketLeague.exe and RLBotServer elevated; normal BakkesMod cannot inject. Relaunched through explorer.exe (non-elevated).
- Attempts 2-3 FAILED: BakkesMod injected (modules: stock plugins only), LocalRankedPlugin never loaded, bakkesmod.log not written, rcon authno, BakkesMod first-run "Freeplay binding preference" popup in game.
- ROOT CAUSE (verified): the Claude desktop app is an MSIX package; its writes under %APPDATA% are redirected to C:\Users\mu\AppData\Local\Packages\Claude_pzs8sxrjxfjjc\LocalCache\Roaming. Our whole BakkesMod setup (LocalRankedPlugin.dll, plugins.cfg line, rcon password) lived only there. Processes started outside the app (explorer) see the REAL %APPDATA%\bakkesmod (separate stock install from 06.12 18:34, no plugin). Earlier live tests worked because the game was started from inside the app. Same mechanism as the %LOCALAPPDATA%\RLBot5 note in cold_start.py.
- Fix: scripts/deploy_plugin.ps1 (+ deploy_plugin.bat, deploy_plugin_worker.ps1) runs the copy through explorer.exe outside the package; backs up the real plugins.cfg to backups/plugins.cfg.real.20261208-060605 and adds 'plugin load localrankedplugin'. build_plugin.ps1 now deploys through it. Refuses while RL runs (BakkesMod rewrites plugins.cfg on exit).
- Fix: start_rl.py used "cmd /c start" with the Epic URL; cmd cut it at '&' ("'silent' is not recognized"). Now os.startfile.
- Attempt 4 PASSED: cold start READY in ~32 s (AUTO-READY line, all processes non-elevated). Screenshot logs/screenshots/live6_05_coldstart_ready.jpg shows the "PRESS ANY BUTTON TO START" title screen, so ranked tiles in the menu are UNVERIFIED until the user presses a button.
- Open: bm_rcon.py reads the rcon password from the app's redirected config.cfg, so rcon from inside Claude fails against the real install (authno). The plugin's data/lr_cmd.txt path (on D:) is unaffected.
- Running: scripts/verify_arenas.py --run --apply.
- Arena check (verify_arenas.py --run --apply): 16/16 maps started via RLBot, 57.8-120 packets/s, 16 distinct screenshots; AquaDome, Salty Shores, Neon Fields checked by eye and match. load_s 0.0 for maps 2-16 = start_match returns fast while a match is running (not a load time). config/arenas.json verified_in_game true x16. Season pool still UNVERIFIED.
- pytest 127 passed. Next (needs the user at the game): press a button on the title screen, check ranked tiles, then 1v1 + 2v2 MetaBot matches and plugin re-checks (docs/PHASE6_LIVE_TEST_PLAN.md sections 2-3).
- Gemini next task (06:1x): headless 2v2 MetaBot check. Done: sim_match.py takes team lists + per-bot env, META_MODE=2v2, scripts/sim_2v2_check.py. low/mid/high all OK (0 timeouts, role switches in mid/high, p95 1.07-2.74 ms lockstep; one 567 ms spike A34 UNVERIFIED cause). No 2v2 child is a v4 bot. pytest 131.
- User: "after the phase report reset pc also write everything u did in that one file" -> session log written to full_project_context_handoff.md section 7; report to Gemini; then PC restart (user-requested).

## 2026-12-08 - red status text
- User: 'Red text gone' -> SetOnlineStatusError hook (Count=0) VERIFIED on screen (Competitive screen, user-reported). Next: step 3 freeplay Tab guard (user does inputs).

- Step 3 freeplay Tab guard PASS: plugin.log 16:02:38 Park_P IsInFreeplay=1 -> 16:03:09 back to menu, no queue/StartMatchmaking line in between; user: 'nothing happens'. Next: step 4 live 1v1.

- Step 4 live 1v1 (16:03, A17 Kite_ShotYT: Kilobyte P1 + Kamael v4). User: bot joined late (~25 s after map load: plugin 'found 2 players' 16:04:20) and 'stops mid game'. Cause UNVERIFIED (MetaBot had no log). Router gives GROUND (Kamael via v4 bridge) most of play; a silent child = frozen/zero controls. Fix: mux.py stale_ticks=60 fallback to BASE (or any answering child), dead-child send guarded; meta_bot.py: mux errors -> runtime/meta_bot_errors.log, live meta_stats.json every 600 ticks (children_alive, child_replies, stale_events, fallback_ticks, driver), child logs -> runtime/child_logs. Tests +2, pytest 133 pass. Active next match (MetaBot restarts per match, no game restart).
- User: 'quick chat aint working'. Evidence: human_chat.jsonl not written this match (Say_TA hook never fired); bot quick chat sent 16:06:30 (Kite_ShotYT Group2Message5 ok=1). Asked user what exactly fails.

- User: 'bot just pauses, replace it with a faster bot min 2 sub-ranks above the outlier'. Outlier = Kamael (v4, 4.439 ms, slowest in speeds.json). scripts/propose_archetype_bots.py REPLACE v4_Kamael -> v5_Element (0.303 ms, ladder D1 vs P2 = +2). Regenerated config/archetype_bots.json: A16-A19 GROUND now Element; 0 Kamael left. Backup D:\ranked mode\tmp\archetype_bots.before_kamael.json. Immortal / Nexto-EZ still v4-bridged.

- User correction: 'maximum 1 sub-rank higher than Kamael'. Element: mapping level 12 (P3) vs Kamael 11 (P2) = +1 -> fits; raw ladder D1 = +2 (before offset). No other non-v4 bot sits at P2-P3. Kept Element, asked user. pytest 133 pass.

- User asked for a P1/G3 bot: none in pool (only Party Cannon V2 G2 native, Botimus G2 v4). User chose: keep Element for A16-A19 GROUND. Next: live 1v1 retest (stale fallback + live stats + Element).

- User: Kilobyte C3 harder than any bot played, >= 1 sub-rank above label -> real-world GC1. Saved in config/human_checks.json. Conflict noted: in the sim Wisp ~ Kilobyte GC1 (stronger than Kilobyte C3), but user feels Wisp = high C3 < Kilobyte C3 -> sim ladder vs Kilobyte does not carry over to human feel. Asked user where to shift Kilobyte BASE -1 tier.

- User calibration: Kilobyte label X plays like X+1 everywhere (P2->P3 ... GC3->SSL, Kilobyte SSL = SSL+). propose_archetype_bots.py KB_SHIFT=1: archetype tier T -> Kilobyte --skill T-1 (B1 stays 1: skill 0 unlabelled, UNVERIFIED). Regenerated config/archetype_bots.json + docs/ARCHETYPE_BOT_PROPOSAL.md; test_archetype_wiring updated; pytest 133 pass. Specialist bots NOT shifted (open question).

- User: 'bots that beat GC according to the shift are also SSL now' -> BOT_SHIFT=1 for all non-Kilobyte bots (old -1 Wisp offset removed); SSL group above Kilobyte SSL -> 23.5, Fury -> 22 (SSL). Regenerated mapping (backup tmp\archetype_bots.before_botshift.json). Side effects reported to user: A16 Party Cannon (G3), A17 Botimus (G3, v4), Element now D2 = +2 over Kamael (P3) in A18-A22, Immortal (v4) in D1-D3. Waiting user.

- User: 'SSL and SSL+ are different'. Fixed: levels from ladder only (no round-robin group): ladder GC3+1 = SSL (Dice only); ladder SSL/SSL+ +1 = SSL+ zone 23.5 (Rain, Fury, Kira, Megabyte; never archetype children, for the 2035+ hierarchy). SSL archetypes A47-A50: Kilobyte GC3 + Dice + GC3 bots. 2v2 SSL: no Dice (not 2v2-tagged) -> LeBot+/SeerV6. pytest 133 pass.

- SSL+ ladder built (user: 'Use these numbers'). config/ssl_plus_ladder.json: L01 Fury 1382/1965 (SSL, rolled like an archetype), L02 Kilobyte SSL 1409/2035 (SSL+ start), L03 Megabyte, L04 Rain, L05 Kira, L06 Dice, L07 ChronosV2.1, L08 GalactusV2 (+~20 1v1 / +50 2v2). roll_match: player >= SSL+ start -> highest step <= MMR (2v2: next free steps for the other 2 bots); propose_archetype_bots.py adds L01-L08 as single-bot entries to archetype_bots.json. New test_ssl_plus_ladder.py (8 tests); pytest 141 pass. 2v2 for untagged Kira/Dice/Chronos/Galactus UNVERIFIED.

- Bot language research (GitHub /languages API, 2026-12-08): C++: ByteBotpack(Kilobyte/Megabyte) 96.5, Chronos 95.8, Rain 97.2, Kira 82, Galactus 85.4, Dice 83.3; C++/Rust: Ducky 78/19, Justin 70/25; Rust/C++: Fury 82/16; C#: PartyCannon 100; Python 100: NectoFamily, Elementv5, Ripple, Seer-RLBotV5(LeBot/SeerV6), QuestionMark, Wisp-v2-py. v4 local (RLBotPack): Kamael 5 .py 581 KB (no model file), Botimus 52 .py + 2 .pyd, Immortal .py + .pt, Seer v0 .py + .pt, Nexto-EZ 3 .py.

- User: ban v4 bots ('it would remove variety but whatever'). propose_archetype_bots.py skips v4_* and every ladder bot (LADDER_IDS from ssl_plus_ladder.json: Dice etc. only on the ladder). Mapping: 0 v4 children; A16-A17 Party Cannon V2 (G3); A18-A22 Kilobyte only; D1-D3 Kilobyte + Element; C1-C3 Necto/Justin; SSL A47-A50 Kilobyte GC3 + GC3 bots. Backup tmp\archetype_bots.before_v4ban.json. pytest 141 pass.

- User: auto-FF when comeback impossible, pace 15 s per goal. chat_brain.py _maybe_mercy_ff (every 30 ticks, all personalities): played >= 90 s, not overtime, not Ended, deficit >= 2 and deficit*15 > time left -> one ff_vote cmd -> plugin BotFfVote (bot-only team: Team_TA.Forfeit at once; human's team: no auto-ff). No plugin change. Tests +5 (146 pass). Live UNVERIFIED.

- User: auto-FF should use the team's own scoring rate, as goals per minute (float). chat_brain _maybe_mercy_ff: gpm = (team goals + 1) / clock minutes played, cap MERCY_MAX_GOALS_PER_MINUTE 4.0; ff when deficit >= 2 and gpm * minutes left < deficit (still >= 90 s, no OT, not Ended). mercy_ff dict logs deficit/left/goals_per_min/expected. Tests updated; pytest 148 pass.

- User: MERCY_MIN_DEFICIT 3. Tests updated (+ down-2 no-ff case).

- Live 1v1 16:56-16:58 (user played). Opponent OnyxBoost A20 Platinum kickoff-gambler (Kilobyte P2 only, P3 721 MMR), map Utopia Coliseum. Bot spawned ~5 s after map load (found 2 players 16:56:06). User quick chat reached bot (16:58:01); bot quick chats 16:56:55, 16:57:59. Score 3-0 user; bot auto-FF 16:58:19 'Team_TA.Forfeit ok=1' at 3:17 left (user-reported clock; played ~103 s). Mercy math: (0+1)/1.72 min = 0.58 gpm * 3.28 min = 1.91 < deficit 3 -> ff (rule as built; user: too sensitive). Result WIN 704 -> 756 (+52.3), P2 Div II -> P3 Div II PROMOTED, post-match 60 s -> menu OK. meta_stats: 14400 ticks, p50 0.100 / p95 0.130 / p99 0.153 / max 0.284 ms (target < 1.5 ms: PASS), BASE only, 0 fallback ticks, stale_events BASE 1 (= startup before first input, single child). No meta_bot_errors.log. No pause reported.
- User chose option 3: mercy FF only after 3:00 played (MERCY_AFTER_PLAYED 180) AND expected < deficit - 1 (MERCY_MARGIN 1). Tests updated (+2 cases).

- User: mercy must also work before 2:00 left, then 'add 1 goal to every case'. Now: played >= 90 s, deficit >= 4, rate = (goals + 2) / (minutes + 1) capped 4/min, ff when rate * minutes left < deficit - 2. Cases: 0-4 at 3:17 no, 0-5 at 3:17 yes, 0-4 at 3:00 no, 0-4 at 2:40 yes. Mercy tests rewritten as a table; pytest 151 pass.

- Live 1v1 17:08-17:14 (G3 600 MMR, opponent IonWolfOG A18 Platinum fast-aerial-hopeful 684, Kilobyte P1 only, Sunny Beach? map beach_P): user won 9-0, bot FF at 2:00 left (17:14:17 bot_ff ok=1) under the OLD rule (bot process loaded chat_brain at 17:08; 180 s gate). WIN 600 -> 656, G3 Div III -> P1 Div III promoted, placement 5/10. Step p50 0.105 / p95 0.140 / max 0.384 ms, 0 fallback. User: 9-goal lead should have ended it long before -> MERCY_LEAD 6: from 90 s played (3:30 left), deficit >= 6 = ff at once, OR the rate rule. pytest 153 pass.

- User: mercy (6-goal lead) = instant ff from 3:30 left; comeback check from 2:00 left: if no comeback possible -> ff on the opponent's next goal; bot goal discards; after a discard the next opponent goal re-checks and ffs. chat_brain: _maybe_mercy_ff (lead + arm), _mercy_on_goal (fire/discard), COMEBACK_CHECK_PLAYED 180. Mercy tests rewritten (7). pytest 148 pass.

- User: from 1:00 left the mercy lead is 4 (MERCY_LEAD_LATE 4, MERCY_LATE_LEFT 60 s). Test added; pytest 149 pass.

- User: from 1:00 left the mercy lead is 4 (MERCY_LEAD_LATE 4, MERCY_LATE_LEFT 60 s). Tests: +1, one moved to 1:10 left; pytest 149 pass.

- User: lower the mercy lead gradually from 2:00 left, min 2. chat_brain.mercy_lead(left) = clamp(2 + floor(left/30), 2, 6): 6 until 2:00, 5 from 1:59, 4 from 1:29 (incl 1:00), 3 from 0:59, 2 from 0:29. Tests updated; pytest 159 pass.

- Live 1v1 17:30 rolled A17 (Kilobyte G3 + Party Cannon V2). User: no shift below P2, shift at P3+. propose_archetype_bots.py SHIFT_FROM=12: Kilobyte skill = T-1 only for T >= P3; other bots +1 only if raw ladder >= P3. Result: B1..P2 archetypes use Kilobyte at their own tier; A16/A17 lose Party Cannon (raw G2, 2 tiers off P1); A18-A22 all Kilobyte P2 (P2 no shift, P3 shifted). Backup tmp\archetype_bots.before_shiftfrom.json. pytest 159 pass.

- User: keep P2 unshifted (P2 and P3 archetypes both Kilobyte P2, accepted).

- User: P3 differs from P2 by using Element. propose_archetype_bots.py FORCE_TIER {P3: v5_Element} (used when no bot is within 1 tier). A20-A22 1v1: Kilobyte P2 + GROUND Element; 2v2 stays Kilobyte P2 (Element not 2v2-tagged). pytest 159 pass.

- User: Party Cannon one full rank lower. LEVEL_ADJUST v5_PartyCannonV2 -3 (ladder G2 -> S2, level 5). Effect: used nowhere - B1..G3 archetypes have only BASE/LOW_RANK_SCRIPT slots (Kilobyte only), P1+ too far. Asked user. pytest 159 pass.

- User: add Party Cannon to Silver. EXTRA_GROUND {S1,S2,S3: v5_PartyCannonV2}: A05-A09 = Kilobyte + GROUND Party Cannon (1v1 and 2v2, PC is 2v2-tagged).

- Live 1v1 17:30-17:36 A17 Platinum boost-starver (UmbraPilotOG, Kilobyte G3 + Party Cannon V2, 644): bot auto-FF 17:36:48, WIN 3-x, 656 -> 696 (+39.5) P1 Div III -> P2 Div II promoted. Its meta_stats.json was overwritten by the next match: tick latency for A17 NOT recorded. No meta_bot_errors.log.
- Live 1v1 17:37-17:42 A22 Platinum passive-rotator (DuskResetJr, Kilobyte P2 + Element GROUND, 754, TrainStation_P): bot auto-FF 17:42:10, WIN 6-x, 696 -> 738 (+42.6) P2 Div II -> P2 Div IV division up. Step: 30000 ticks, p50 0.145 / p95 0.198 / p99 0.250 / max 0.616 ms; roles BASE 10293 / GROUND 19707; replies 30000/29999; stale_events BASE 1 (startup), fallback 0. Placements now 7/10 (1v1).

- 2v2 prep (Gemini task): meta_bot.py writes runtime/meta_stats_<bot>.json per bot (+ shared meta_stats.json) and child logs runtime/child_logs/<bot>_child_<ROLE>.log (3 MetaBots no longer overwrite each other). pytest 159 pass. RL/BakkesMod/RLBotServer running. Asked user to queue 2v2 at 17:57:14.

- User: scripted bots only at S2 and below. Checked every mapped bot's bot.toml: only Party Cannon V2 is scripted (RedUtils); Ducky is ML (POLICY.lt, 'Trained ...'). propose_archetype_bots.py SCRIPTED={PartyCannonV2}, max tier S2; EXTRA_GROUND S1-S2 only. A08/A09 (S3) now Kilobyte S3 alone. Test test_scripted_bots_only_at_s2_and_below added.


- Live 2v2 18:04-18:08 Farmstead (user played; user: "everything works"). Opponents ApexStrikerx A08 (S3, 410, silent_grinder) + Kite.Save_ A11 (G1, 499, what_a_save_spammer); teammate OnyxDrifter11 A12 (G2, 524, silent_grinder). 4 players found 1 s after map load, ForceMatchStart ok. Human quick chat -> bots logged 9x; bot quick chats ok=1 (Kite.Save_ many, ApexStrikerx 1). Auto-FF: bot_ff ApexStrikerx team 1 Team_TA.Forfeit ok=1 18:07:46.6, then Kite.Save_ team 1 Forfeit ok=1 18:07:47.4 (both bots on the team voted -> 2 Forfeit calls, harmless here). Which rule fired (lead / comeback) and the game clock: NOT logged, unknown. WIN 6-x, 502 -> 547 (+45.1) G1 Div II -> G2 Div I PROMOTED; post-match PRI ranks ok; back in menu 18:08:17. Tilted teammate not rolled -> team-chat FF vote NOT verified.
- Per-bot step (22200 ticks each): p50 0.116 ms, p95 0.155-0.162, p99 0.192-0.196, max 0.41-0.56 ms (< 1.5 ms). 1 child (Kilobyte) each, replies 22199/22200, stale_events BASE 1 (startup), fallback 0, no meta_bot_errors.log. Earlier 2v2 (FluxBoostRL A16 / VoltKuxirx A14 / YonderHunter99 A15, ended 18:04:17, 40754 ticks): p50 0.119-0.121, max 0.57 ms, clean.
- Headless SSL+ 2v2 check: resolve_roster now accepts ladder IDs (META_ARCHETYPE=L05..L08, tuning from config/ssl_plus_ladder.json; unknown ID -> KeyError). sim_2v2_check.py tier "sslplus" = Kira + Dice vs ChronosV2.1 + GalactusV2. Test test_forced_ladder_id_uses_ladder_tuning added. Run started (60 s).
- Headless SSL+ 2v2 result (logs/bench/sim_2v2/report.json, 67.3 game s, 8082 ticks): Kira (L05) crashed at once - child log 'RG FATAL ERROR: InferUnit: Obs builder produced an obs that differs from the provided size (expected: 109, got: 167) ... there are 4 in this state'; 4 ticks, 4 timeouts. Dice 8082 ticks p50 0.088 / p95 0.194 ms; ChronosV2.1 p50 0.084 / p95 0.975 / max 1.60; GalactusV2 p50 0.085 / p95 0.481; 0 timeouts, children alive. (Lockstep times include the sim wait, not live 120 Hz.)
- Fix: ssl_plus_ladder.json Kira two_v_two=false; roll_match skips 1v1-only steps in 2v2 (2185-2234 -> Rain L04). test_kira_1v1_only added, 2 ladder tests adjusted. pytest 162 pass. Next: wait for the user (percentile shift / release reset not started).

- Gemini task (pasted by user): division-aware 1v1 percentile bot range. DECISIONS.md / PROGRESS.md do not exist -> logged in the 4 project logs + docs/GEMINI_HANDOFF_6_LIVE.md.
  - New config/bot_range_1v1.json (enabled toggle, 22 tier spans, Div 1..4 windows (0,.75) (.28,.85) (.55,.93) (.8,1), clamp [0, 21.99]). mmr_thresholds.json, ssl_plus_ladder.json, 2v2 untouched.
  - roll_match.py: player_rank() mirrors plugin lr::PlainRank (4 equal divisions, SSL = Div 1, below B1 = B1 Div 1). 1v1 below the ladder floor (min ladder mmr_1v1 = 1382): bot_skill = uniform(window) -> archetype from tier int(bot_skill); opponent MMR = player MMR +-25 (SPREAD; the config's 45 at GC2+ is still not used, as before). 1382+ unchanged (nearest-5 Fury zone, then SSL+ ladder). match JSON key bot_range_1v1 {player_tier, player_division, bot_range, sampled_bot_skill, bot_tier}, also in the CLI stdout line (plugin does not parse stdout: it only checks the exit code).
  - Side effect: below 1382 Fury (L01) no longer rolls in 1v1 (was possible 1342-1381 via nearest-5); spec says GC1..SSL roll A47-A50.
  - Dry run: 738 (user's 1v1, P2 Div IV) -> window 13.35-13.75 = D2 bots; 610 (G3 Div IV) -> P1; 800 (D1 Div I) -> C1/C2; 1175 -> SSL A47-A50; 1382 -> nearest-5 (A47); 1450 -> L04 Rain.
  - Tests: meta_agent/tests/test_bot_range_1v1.py (41 incl. parametrized). pytest 203 passed. Next: stop, report; Installer + Launcher waits for the user.

- User: "ssl+ bots should be ssl", then pasted the Gemini spec v2 (cut off mid step 3; steps 1-2 new, step 3 = the shift already built in 65a9cac).
  - config/ssl_plus_ladder.json 1v1 only, from mmr_thresholds.json 1v1 (GC2 1224, GC3 1284, SSL 1342): Fury 1224, Kilobyte SSL 1254 (GC2 midpoint), Megabyte 1284, Rain 1313 (GC3 midpoint), Kira 1342, Dice 1372, ChronosV2.1 1402, GalactusV2 1432+; ssl_plus_start 1v1 1409 -> 1254. 2v2 numbers and Kira two_v_two=false unchanged. (Spec's "approx" values 1235/1265/1295/1325/1353 differ from the config; config values used as the spec says "exact".) Labels "SSL+ X" -> "SSL X" (reveal text), archetype_bots.json regenerated (names only).
  - roll_match: shift now ends at Fury's 1v1 MMR (1224). 1v1 Fury zone 1224-1253 (shift on): pool = Fury + SSL archetypes A47-A50 (the same 5 entries nearest-5 gave at the old 1382 start; nearest-5 over all archetypes at 1224 would give GC1/GC2 bots, weaker than GC1 Div IV's SSL range), opponent MMR = player +-25 (A47-A50's own 1342 would be ~100 above the player). Toggle off: old roll (nearest-5 all archetypes + Fury, ladder from 1254).
  - Dry run: 1215 GC1 D4 -> A47; 1224 -> Fury; 1254 Kilobyte SSL; 1284 Megabyte; 1313 Rain; 1342 Kira; 1372 Dice; 1402 Chronos; 1432+ Galactus. Post-match bot ranks follow the step MMR: Fury/Kilobyte SSL show GC2, Megabyte/Rain GC3, Kira+ SSL.
  - Tests: ladder-in-GC2..SSL, no-flat-zone GC1..1500, ladder routing, Fury zone, MMR anchor, toggle-off Fury zone. pytest 208 passed.

- Gemini task (pasted by user): Plain Desktop Launcher + Full Setup Installer (pywebview install + downloaders approved).
  - RL logs checked: 34 Launch*.log (95,660 lines) in Documents\My Games\Rocket League\TAGame\Logs: NO Mu / MMR / skill value anywhere; only playlist line 'Online: TryToPlayOnlineWithAntiCheat ControllerID=(-1) PlaylistId=(10)' (all logs are from the offline -rlbot game). Log rating format = UNVERIFIED; config/rank_import.json patterns are placeholders (verified=false).
  - TRN layout VERIFIED in the built-in browser on a public profile (consent banner not accepted): 'RANKED DUEL 1V1' / 'Current' / '1,732' and playlist table 'Ranked Duel 1v1' / 'Supersonic Legend Division I' / '1,732'.
  - Sources verified via GitHub API, local files match sha256: botpack r-59 windows 9c9349..9973 (members 'bob_build_x86_64-windows/<Bot>/...', checked by streaming the first entries), torch-archive r-1 ac228f..aa05 ('torch-archive/...'), RLBotServer v5.0.1 ead8a7..a4d8, BakkesModSetup.zip 2.0.78 609b83..2bcb42. Steam app id 252950 verified (store API). RL found via Epic manifest: D:\epic\rocketleague.
  - Inside the Claude app: GetCurrentPackageFullName = 15700 (no package identity) but %APPDATA% writes land in Packages\Claude_pzs8sxrjxfjjc\LocalCache\Roaming (probe file) -> installer/launcher detect it with a probe and relaunch via explorer.exe. The app sees an old private DLL copy (529408 bytes); the real deployed DLL = build (deploy log hash EABCF82C).
  - pywebview 6.2.1 (+pythonnet 3.2.1, clr_loader, bottle, proxy_tools) installed into .venv (pip cache on D:). WebView2 runtime 158.0.4370.61 present.
  - New: config/install_manifest.json (scripts/gen_install_manifest.py: 19 native bots + torch runtime + MetaBot in-house, 47 v4 bots banned), installer/core.py + installer/setup.py, Install_/Uninstall_RL_Local_Ranked.bat, launcher/app.py + ui.html + lifecycle.py + rank_import.py, Launch_RL_Local_Ranked.vbs/.bat, requirements.txt (+ requirements-dev.txt), README.md, data/settings.json toggles in chat_brain (bot_chat, auto_ff), roll_match: shift disabled -> 1v1 ladder from the SSL floor 1342.
  - Tests: pytest 250 passed (tests/test_install_manifest.py, test_installer.py, test_rank_import.py, test_launcher_lifecycle.py, toggle tests); mmr_test all passed; UI JS checked with node (syntax + fake DOM/api run). Smoke (read-only): detection, bots ok, get_state ok, local scan 34 files / 0 values.
  - NOT run: the real installer (would write the desktop shortcut / plugins.cfg; RL was running) and the live launcher window -> user tests live. Steam start flow and TRN xbl UNVERIFIED.

- 2026-12-09 Gemini task (pasted by user): audit + lock down the bot proxy, tactical router, playstyle variety. DECISIONS.md / PROGRESS.md still do not exist -> 4 logs + docs/GEMINI_HANDOFF_6_LIVE.md.
  - Audit of the applied patches: child_host `_child_match_config` used copy.deepcopy, which RAISES on rlbot_flatbuffers objects ("cannot pickle 'rlbot_flatbuffers.MatchConfiguration'", checked) -> the except branch sent the UNPATCHED config (agent_id meta/ranked) to every child. Fixed: copy via MatchConfiguration.unpack(pack()), patch only this car's CustomBot. wait_replies now returns replies >= count (a dead child ended the wait with True before). Lockstep (headless) also had the 1-tick lag (waited for the previous tick's answer) -> now same-tick like live.
  - Mux rewrite: send ball prediction then packet, same-tick wait (live: active child, + BASE while active is stale, 5 ms budget, 20 ms until the first same-tick answer; lockstep: every child, 0.9 s), obs-delay buffer carries (packet, prediction) pairs, ControllerState returned untouched when Throttle is a no-op, single-child passthrough (1 child + obs_delay 0 + no throttle + no quirks: no Router / ObsDelayBuffer / Throttle), last_wait_s for overhead stats.
  - Router: own attacking frame (sign = 1 blue / -1 orange, ny = y*sign), triggers DEFENSE (ball_ny < -depth, or ball_nvy < -900 with ball_ny < 0 and car goal-side or driving back), AERIAL (ball z > aerial_ball_z or car on side wall |x|>3700 z>250, boost >= min, closer to ball than nearest opponent), GROUND (wheels, ball z < 240, dist < possession 320 enter / 460 exit), per-archetype priority, KICKOFF (match phase Countdown/Kickoff or still ball at centre; KICKOFF child, else tuning kickoff_role, else BASE; switch at once, leaving waits a full hysteresis). Default role is now BASE (was GROUND whenever no other trigger).
  - Quirks (meta_agent/quirks.py): boost_conservation, aggression_boost_bias; boost button only, wheels down only; off unless launcher toggle style_quirks (default OFF) and tier < GC1 and not a ladder step.
  - Configs: gen_configs.py style families from the archetype name (7 families), router block + hysteresis + preferred roles + quirks (< GC1 only); C1..SSL obs_delay_ticks 0 (was 1-4); B1..D3 unchanged. gen_configs no longer overwrites hand-kept mmr_thresholds.json / arenas.json (it would have dropped placement_k_multiplier and verified_in_game). propose_archetype_bots: preferred roles first; Noob Black excluded (no 1v1 tag, like Willo; scripted/ML UNVERIFIED); Beast from the East marked scripted ("utility system" in its bot.toml) -> <= S2. New children: A01 B1 GROUND TensorBot (ML per its bot.toml), A02 B2 DEFENSE Beast + GROUND TensorBot, A03 B3 AERIAL Beast. install_manifest: 21 bots (+Beast, +TensorBot).
  - roll_match: 1v1 avoids the previous 1v1 match's archetype (runtime/current_match.json) while the pool has another; ladder steps exempt (MMR-exact); 2v2 already never duplicates (exclude=taken), now tested.
  - Launcher: Settings toggle "Bot style quirks below GC1" (data/settings.json style_quirks, default off).
  - RocketSim 300 s (scripts/verify_proxy.py, logs/bench/verify_proxy/report.json): L08 vs raw GalactusV2 - L08 blue won 6-4, L08 orange lost 4-6 (10-10 goals over both), 0 timeouts, passthrough, child wants_ball_predictions True, same-tick 43686/43686 and 42866/42866, overhead p95 0.159 / 0.167 ms. Contrast C3 A39 aerial_mechanical vs A38 counter_attacker: A38 won 8-1 and 8-2 (big gap at one tier -> calibration question for the user); drivers A39 AERIAL 23-28% / A38 DEFENSE 19-27%, switches 68-120, 0 timeouts, overhead p95 0.49-0.53 ms (max 2.44 ms). pytest 337 passed, mmr_test all passed, bridge_test ok. Not committed: waiting for the user's live test (spec).
- User: "Weaken strong style", then "do 2v2 too". New scripts/calib_style.py: archetype vs its tier ruler (MetaBot with its own BASE child alone = Kilobyte C2 for C3), both sides, 300 s, logs/bench/calib_style/. 1v1 goal diff: A38 counter -1 (3-2, 4-6), A39 aerial -4 (4-5, 3-6), A37 demo -8 (4-5, 1-8). 2v2 (2 vs 2 rulers): A37 0 (2-1, 1-2), A38 -2 (3-4, 3-4), A39 0 (5-4, 2-3). 0 timeouts everywhere. -> A38 is NOT above tier; A37/A39 are below it in 1v1 (Necto, level 17, drives 25-35%). Nothing weakened; asked the user (2 matches per case = small sample).
- User: "Yes, raise A37/A39". gen_configs ARCH_OVERRIDES (tuning.router_1v1; RouterConfig.from_tuning(tuning, mode), MetaBot passes the match mode): A37 possession 180/260 + kickoffs to BASE, A39 aerial_ball_z 650 / min boost 45 + kickoffs to BASE. Round 1 (triggers only, Necto kept kickoffs): 1v1 A37 -7, A39 -8. Round 2 (+ BASE kickoffs), 4 matches vs ruler: 1v1 A37 0, A39 +2, control A38 -4 -> raised. 2v2 with the overrides: A37 0, A39 -12 -> overrides made 1v1-only. 2v2 original settings, 4 matches: A37 +4, A39 -8 (the earlier 2-match 0 was noise) -> A39 2v2 still below the ruler, NOT fixed. pytest 338 passed. User playing RL now; sims stopped (all finished).
- User (playing, local D3): "terrible boost management". Last match 2v2 1053 AquaDome: opp A32 RogueMace42 + A33 Echo_Wolfxx (C1: Kilobyte D3 + GROUND Necto, BASE drove 76-77%), mate A28 LunarDrifter (D3: Kilobyte D2 only, obs delay 5). Quirks off (no data/settings.json). 43200 ticks, same-tick 43199-43200, 1 wait timeout, overhead p95 0.78-0.84 ms (calib sim running in parallel). Boost logic = the child bots' own (mostly Kilobyte); no boost data existed -> MetaBot stats now have boost_by_driver (boosting %, boost held at supersonic, empty %, avg boost, pickups/min, boost used/min). Asked the user which bot and what exactly.
- User: "Yes, swap to Justin". propose_archetype_bots CHILD_OVERRIDE (A39, 2v2, AERIAL) = Justin The Ball Destroyer GCO; 1v1 unchanged. calib 2v2 4 matches vs 2 rulers (below-normal priority, user playing): A39 diff -1 (4-1, 0-7, 5-3, 2-1; was -8 with Necto) -> fixed. 0 timeouts.

- 2026-12-11 User: "fix the launcher not running rl", later "i may have updated to the epic launcher beta". Finding: launcher DID start RL (16:09:21, -rlbot); RocketLeague.exe crashed 16:09:29, ntdll 0xc0000374 (heap corruption, Windows event 1000); cold_start.py did not notice and waited 300 s for the warm-up match. Cause of the crash NOT determined (no earlier c0000374 in the event log; Epic now passes -eglv2 args since 12-10, but the 12-10 22:06 -rlbot run with them worked). Fix: cold_start.py exits 2 when the game vanishes during startup; lifecycle.py retries once. 3 tests; same-tick mux test made load-independent. pytest 341 passed. Not committed.

- 2026-12-11 User (fuming): D3 bots' boost management terrible -> better from G2, linear rise from P1; bots pre-jump/challenge too aggressively -> nerf 25% from Plat; nerf Kilobyte prejump accuracy. Live 2v2 stats before: Diamond bots empty 26-45% of ticks, 8-9 pickups/min. New meta_agent/skill_limits.py + config/skill_limits.json (post-mux, Active phase only, never during defense): boost strength G2 .2, G3 .3, P1 .4 -> SSL 1.0 linear (no boost at supersonic, no far low-tank burn, steer onto near-path active pads); challenge jumps (opponent <600 uu from ball, car 250-1800 uu) cancelled 25% from P1; Kilobyte challenge jumps delayed 3-8 ticks from P1. Off on L01-L08, META_LIMITS=0. 15 tests, pytest 358.
- A/B RocketSim 300 s (scripts/verify_limits.py, new vs same archetype old): A16 P1 4-2, 7-2; A28 D3 6-4, 9-2; A37 C3 5-2, 8-3 -> new won 6/6, 39-15. Boost habits moved little (empty % about the same, supersonic boosting down); jump nerf fired only 1-4 cancels / 2-11 delays per match. => bots now clearly STRONGER than their tier; rank calibration shifted. Not committed; asked user.

## 2026-12-11 — rank icons in launcher, bot cosmetics (presets/banners/titles), equalizer
User: rank icons in launcher (hide rank during placements); bot car presets on Octane-hitbox bodies (20% random -> falling from P3, 30% pro Octane, 50% pro Fennec; no topper/antenna, standard trail); banners 50% own rank (75% F2P / 25% pre-F2P); titles 75% ranked/tournament (below Champ: F2P tournament winner of the rank; from Champ GC title 0-15% rising), 25% random; "nerf another aspect" to equalize the skill-limit buff; mid-turn: "pro ranked presets", "octane and fennec".
Found (verified):
- RLBotServer.exe has the `loadout_file` key (UTF-16 string) and rlbot config.py parses `[[cars]].loadout_file` -> per-bot loadout works without plugin changes.
- rlbotgui.exe embeds the full item table (9236 rows: id,slot,asset,name) + paint table (0-18) + team/accent palettes -> data/rl_data/.
- RL WebCache config (/v2/Config/BattleCars) holds PlayerTitleConfig (1562 titles): AutoTour_<season>_<Rank>_2 'S<n> {Rank} Tournament Winner' (S1-S24), Season<14+n>GrandChampion 'S<n> Grand Champion' -> data/rl_data/titles.json.
- Rank banners in items.csv: pre-F2P S5/S7/S14, F2P S8/S15/S21 only (other seasons have none).
- Octane hitbox list: Epic support page "Rocket League Car Hitboxes" (read in browser pane; web-fetch got 403); console exclusives dropped; Dark Knight Tumbler not in items.csv.
- Rank icons: only names Icon_SkillGroup0..22 (+_Large) in fnames dump; images are inside encrypted RL packages; no local PNG. Launcher loads launcher/ranks/<n>.png (0 Unranked, 1 Bronze I .. 22 SSL) - folder EMPTY, needs a source.
- Exact per-pro presets are only published as videos -> pro presets = common pattern (TW/black/grey body, clean decal, painted wheels, plain boost); picks in config/cosmetics.json are editable taste, not facts.
Done: meta_agent/cosmetics.py, config/cosmetics.json, roll_match.apply_cosmetics (+ loadout_file in match TOML, runtime/loadouts/), launcher icon + Unranked during placements, skill_limits equalizer (reaction delay ticks, G2 1 .. SSL 2) + widened challenge window (opp < 1000 of ball, car 200-2500, ball z < 400).
Equalizer A/B (300 s x2): 2-3 ticks -> new lost D3 4-11, P1 4-8 (overshoot); rerun with 1-2 ticks pending.
NOT done: banner/title shown in game (needs plugin PRI work, UFunction/field names UNVERIFIED); rank icon images.
Equalizer A/B results (300 s, 2 matches per archetype, new = limits on vs old = META_LIMITS 0):
- 1-2 ticks delay + widened cancel: P1 3-3, D3 9-12, C3 8-19.  1 tick: D3 4-11, C3 4-17.
- 0 ticks, widened cancel only: D3 10-8, C3 9-7, P1 2-8 -> 21-23 total (about even). KEPT: reaction 0/0 (code stays, off).
- Samples are small (2 matches): noisy, not proof. Boost habits move little in RocketSim.
pytest after all changes: see BUILD_AND_TEST_LOG.
User: "fan wiki ofc" (rank icons). Found all 23 on rocketleague.fandom.com (Unranked icon, Bronze1..Grand champion3, Supersonic Legend rank icon; 256-316 px PNG) via its API. Download blocked: CDN static.wikia.nocookie.net returns 403 to curl, browser cross-origin fetch fails, wiki then showed a Cloudflare bot check. Not bypassed (rule). launcher/ranks/ still empty. Empty folder D:\ranked mode\tmp\rank_icons_dl left behind (removal needs user OK).
User: "yes" (try Liquipedia). Liquipedia Commons API (allimages prefix RL_) lists RL_<Rank>_icon.png for all 23 (256 px). Downloaded with a generic client name, 2 s apart, into launcher/ranks/0..22.png (+ SOURCE.md). All 23 PNG headers valid; contact sheet checked in browser pane: order Unranked, B1..GC3, SSL correct. Launcher ui.html loads ranks/<tier+1>.png (0 during placements).

## 2026-12-12 — Steam Input
User: "can u make it so it uses steam input".
Found: Steam shortcut 'RL Local Ranked' (added by user 12-12) = pythonw.exe with EMPTY launch options and StartDir .venv\Scripts -> starts nothing. Also 'Rocket League (RLBot)' (RL exe direct, no Epic login args) and 'Epic Games Launcher'.
Done: scripts/steam_shortcut.py (binary shortcuts.vdf edit, exact round-trip check, backup, refuses while steam.exe runs) -> sets Exe pythonw, StartDir project root, LaunchOptions launcher\\app.py, AllowOverlay 1. Dry run OK. Launcher status light 'Steam Input' = gameoverlayrenderer64.dll loaded in RocketLeague.exe.
UNVERIFIED: that Steam's hook carries through launcher -> cold_start -> start_rl -> RocketLeague.exe (child processes); the status light will show it on the first Steam-started run.
Pending: user OK to close Steam so the shortcut edit can be written.
User OK'd closing Steam. steam -shutdown (closed in 2 s), scripts/steam_shortcut.py written (backup shortcuts.vdf.bak_20261212_125415), Steam restarted -silent; shortcut re-read after restart: LaunchOptions launcher\app.py, StartDir project root. Steam Input in game still UNVERIFIED until the first Steam-started run (launcher light).

## 2026-12-12 — bots too easy, Steam Input missing
User: "bots are too easy and theres no steam input buff them 10% slightly without tests"; "i am diamond 2 when im in rl diamond 1 in ones".
Steam Input root cause (Steam logs/controller.txt): Steam launched the shortcut (AppID 3798677703, pid 20032) 12:55:34; the launcher saw %APPDATA% redirected and relaunched itself via explorer (--no-relaunch) -> Steam "Game process removed" 12:55:37 -> no Steam Input. Redirect came from Steam itself: I had restarted Steam from inside the Claude app (MSIX), so Steam and its children were in the app container. Fix: Steam restarted through explorer.exe (outside the container).
Buff (no sims, user asked): challenge cancel_prob 0.25 -> 0.15, Kilobyte jump delay 3-8 -> 2-6 ticks. Applies from the next match (MetaBot reads config at start).
User: 'steam should open with shift tab inside rl'. Same requirement as Steam Input (gameoverlayrenderer64.dll in RocketLeague.exe). Current game (pid 11704, 12:55) started via the old relaunched launcher -> no overlay. Launcher light renamed 'Steam (Shift+Tab, Input)'. Needs a run started from the Steam shortcut to verify.
User 2026-12-12: "upload this project to github", "public repo", "put the version at 1.0", "bots still too easy and they randomly pause", "reload plugin and save project states in md files".
Audit before public push: commit emails = GitHub noreply only; no tokens/passwords/emails/Steam or Epic IDs in tracked or new files (grep); Windows user paths C:\Users\mu appear in docs/logs (username only). Not added: runtime/child_logs, runtime/loadouts, root bridge_*.bin (gitignored), runtime/current_match.toml change. Added: full_project_context_handoff.md (project-state md, user asked to keep md states). Contains RL game data (items.csv, titles.json) and rank icons from Liquipedia (Psyonix art) - public.
Hot reload: RL not running -> skipped; plugin source unchanged, DLL = build hash.
Pause: live stats show nothing abnormal -> asked user when it happens.
User: pauses happen 'in general'. Added MetaBot._idle_watch: records stand-still stretches >= 0.75 s in Active play (ground, < 150 uu/s, not demolished): drivers, zero-control ticks, throttle avg, ball distance, child replies -> runtime/meta_stats_<name>.json 'idle_events'. pytest 380 passed. Next: read idle_events after the user's next match.
User 2026-12-12: "fix it and make the bots harder"; "won BY MERCY RULE (7-1, 2:55 left) on a rank one sub-rank higher, in ones" (screenshot).
Pause cause (from source SubparN0va/ByteBotpack src/SkillSettings.cpp): Kilobyte Reduced weakens itself by deciding only every
18-26 ticks (skill 10-17; SSL 8) and taking a non-best action ~55-80% of the time (bestShare 0.16-0.44) -> a random action held
~0.2 s looks like a pause. Live idle detector: 0 stand-stills >= 0.75 s in the A39 match (pauses are short hesitations).
Fix + harder: Kilobyte --skill = tier below P1, P1 +1, P2 +2, P3+ +3 (max 22) (was T-1 from P3). Now P1 11, P2 13, P3 15, D1 16,
D2 17, D3 18, C1 19, C2 20, C3 21, GC1-SSL 22 (GC+ share full Kilobyte BASE; they differ by other children). No sims (user asked).
install_manifest regenerated, test updated. pytest 380 passed.
User 2026-12-12: pause log check -> child logs show 'enrich FAILED ... PlayerNotConfigured {player_index 1}' (human player_id in packets != id in the MatchConfiguration children got) in Necto/Justin/Element children from ~frame 2000 -> they dropped frames. Fix: child_host.fix_player_ids rewrites packet player ids to config ids by index (tests added). User: T+3 Kilobyte too hard ("losing by mercy") -> Kilobyte skill reverted to original (T-1 from P3). pytest 382 passed. Fix active from the next match (running match started before it).
User 2026-12-12: "when i leave the match before the forfeit pop up appears i lose mmr". Plugin: AbandonLoss() - leaving a local ranked match (main menu or freeplay load) after the PublicRanked match type was created and before MATCH END = loss via lr::ApplyResult(won=false); history row "abandoned":true; flag ranked_loaded_ (reset per launch). Build OK 538624 B, mmr_test passed, hot reloaded 18:29 (RELOAD-OK, user in menus). Live leave NOT yet verified.
User 2026-12-12: 'make the bots harder by one sub rank' -> propose_archetype_bots HARDER=1: Kilobyte skill +1 every tier (B1 2 ... P3 12, D3 15, C3 18, SSL 22) and other children picked one tier up (e.g. D3 Element->Necto, C3 adds Ducky/Nexto/Wisp). TensorBot dropped from B1/B2. pytest 382 passed. Active from the next match.
User 2026-12-12: 'add more aerials so more wall setups its too ground focused' -> router: from_tuning aerial bias (aerial_ball_z x0.6, aerial_min_boost -15 floor 10, AERIAL before GROUND in priority) + new wall trigger (ball |x|>3300, z>150 -> AERIAL if car closer than opponent); mapping: P3+ 1v1 archetypes always get an AERIAL child first. pytest 383 passed.
User 2026-12-12: 'more demo awareness: equally dodge demos and execute demos' + 'RL update lets you choose your spawn, add to meta bot'. Verified (web): RL v2.70 Season 23 (2026-06-09) 'Choose Your Respawn Location' - left stick picks the side after an online demo. New meta_agent/demo_sense.py (after skill limits): hop over a close supersonic opponent closing <0.3 s; drive into a grounded opponent ahead (speed>1700, boost>=25, ball >1500 away) for 1.2 s; same tier prob for both (B1 0.15 -> SSL 0.75); while demolished hold steer toward the ball's side. UNVERIFIED: offline RLBot shows the spawn prompt / reads bot input, and the steer sign -> stats 'demo' records right/wrong side, sign self-flips after 2 wrong. META_DEMO=0 disables. 2.2 us/tick. pytest 389 passed.
User 2026-12-12: 'demo awareness d1 and up' (trust = 'trust me') -> demo_sense.tier_prob 0 below D1, D1 0.47 -> SSL 0.75; respawn choice stays all tiers.
User 2026-12-12: 'all rules are relative to the 2s equivalent'; chose '1s is 1 rank group higher'. skill_limits.equiv_2s(tier, mode): 1v1 tier +3 sub-ranks (cap SSL). Used by: skill limits, demo awareness (1s P1+ now), cosmetics probabilities (random preset, GC title chance; banner + tournament title still show the real rank), aerial-child rule (1v1 from G3; no mapping change since G3-P2 have only BASE). pytest 391 passed.
User 2026-12-12: pasted Season 23 percentile table (2s -> 1s). config/rank_equivalence.json = inverted 1v1 -> 2v2 (closest top-%, monotone): G2->G3, G3->P1, P1->P3, P2->D2, P3->C1, D1->C2, D2->C3, D3->GC1, C1->GC2, C2/C3->GC3, GC1+->SSL; B/S/G1 same. equiv_2s reads it (replaces +1 group). Demo awareness now 1s P2+. pytest 391 passed.
2026-12-13: user approved applying Gemini Deep Research rotation report (Rocket League Rotation Progression.md; all per-rank numbers are its GUESSES): config/rank_rotation.json + meta_agent/rank_rotation.py -> router defense_depth_y (rank baseline x archetype style, capped +-15%) and rotation_mistake (late into DEFENSE 30-60 ticks, once per situation), visible rank, 1v1/2v2 tables; SSL+ ladder unaffected; aerial settings unchanged. Only 7/50 archetypes (1v1; 6 in 2v2) have a DEFENSE child, so only those change. Stats key rotation_mistakes. pytest 394 passed. Not yet seen live.
2026-12-13: user 'yes, add them' (defense models). No level-matched extra bots exist for most ranks, so MuxConfig.defense_alias: without a DEFENSE child the specialist (AERIAL else GROUND) also defends (same process). Coverage 37/50 in 1v1, 27/50 in 2v2 (BASE-only tiers unchanged: 1v1 B3, S3-P2). pytest 395 passed. Not seen live.
2026-12-13: user 'yes, start kickoffs': meta_agent/kickoff.py scripted below 2s-Diamond (drive / front flip / diagonal flip), closest teammate only, META_KICKOFF=0 off. pytest 400; RocketSim 40 seeds per style: all touch the ball toward opp goal (B 3.29s, S/G/P 2.41s). Not seen live. Then user: 'bots are already breaking in d3' (symptom not yet described; live 2v2 logs show no crash/error).
2026-12-13: user 'Bad defense, undo it' (D3): MuxConfig.defense_alias no longer set in mux_config_from_tuning (specialist no longer defends; mux code kept, off). Real DEFENSE children and rank depth/mistake rules unchanged. pytest 400. Active from next match.
2026-12-13: user: bots at 0 boost go for ball instead of boost/pads and get scored on. meta_agent/boost_sense.py (2s D1+): on ground, boost<=20, another car >300 uu closer to ball, no shot on own net -> steer to nearest active pad ahead and not farther from own goal (+200), no boost/jump. META_BOOST=0 off. pytest 403. Not seen live.
2026-12-13: user 'add goal explosions to both sweaty presets': pro Octane/Fennec pick one of Classic 1903, Dueling Dragons 2044, Atomizer 2817, Reaper 2355, Singularity 3071, Gravity Bomb 4549 (config/cosmetics.json pro.explosions; my pick + fan rankings, no pro-usage source). pytest 404. In-game display not seen.
