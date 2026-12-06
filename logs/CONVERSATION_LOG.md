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
