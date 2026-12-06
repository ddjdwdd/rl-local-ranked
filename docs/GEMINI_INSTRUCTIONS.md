# GEMINI_INSTRUCTIONS (sync mirror) — last sync: Phase 1 complete, 2026-12-06

Project: rl-local-ranked (OfflinePsyNet): offline Local Ranked Mode for non-EAC Rocket League. Rules: never guess, mark unverified; use D: not C:.

Phase status: 0 done, 0.5 approved, **1 done (router + multiplexer built; live -rlbot matches run at ~118 pkts/s, MetaBot step p99 0.37 ms; Kilobyte ladder run; flip resets of Chronos/Ducky NOT verified)**.

Environment: RL = D:\epic\rocketleague\Binaries\Win64\RocketLeague.exe (launched by RLBotServer Epic path with -rlbot args, non-EAC). BakkesMod D:\BakkesMod. Python 3.12 venv .venv. MSVC at D:\VS2022BuildTools, CMake installed. RLBotServer v5.0.1 at D:\ranked mode\RLBot5_data\bin (junction at %LOCALAPPDATA%\RLBot5). Botpack r-59 at D:\ranked mode\botpack.

Architecture (built): meta_agent/ = Router (roles BASE/GROUND/AERIAL/DEFENSE, Airborne Lock, 28-tick hysteresis, boost/zone gating) + ObsDelayBuffer + Throttle (skip/reaction/noise/button drop) + softmax_t + ChildHost (fake RLBotServer socket hosting real bot exes; 16-bit BE length-framed FlatBuffers) + Mux + MetaBot (RLBot v5 bot). 45 pytest tests green.

Benchmarks: every botpack child answers 120 Hz ticks with p99 1.1-4.8 ms round trip; whole mux step with 4 real children p99 0.29 ms, max 0.67 ms.

Open items: (1) next = Phase 2 BakkesMod plugin; (2) verify flip resets of Chronos/Ducky in game; (3) true Softmax-T: Ripple ONNX exposes `logits` [276]; GGLBot .lt need a Python obs/action port; (4) arenas season pool unverified; (5) Phase 2 needs BakkesMod plugin build (MSVC ready).

Phase 2 (2026-12-06): BakkesMod plugin (plugin/, C++20, MSVC/CMake via scripts/build_plugin.ps1) builds, injects into the -rlbot RocketLeague.exe and loads. 99 UFunction paths verified through BakkesMod's own 'not found' error (docs/UE3_HOOKS_REFERENCE.md). Competitive tiles are UNAVAILABLE offline; Phase 3 must override playlist availability. Signatures/scoreboard/natural match end unverified.

Phase 3 (2026-12-06): Competitive 1v1 tile unlocked offline and its Play click launches a live human-vs-MetaBot match via C++ RLBotBridge (FlatBuffers StartCommand over TCP 23234, agent_id must be empty). Engine offsets and the unlock chain are in docs/UE3_HOOKS_REFERENCE.md. 2v2 click and native rank rendering not yet verified. Next: Phase 4 (local MMR + promotion screen).

Phase 4 (partial, 2026-12-06): 2v2 click verified. Local MMR calculator + profile/history written in C++ with tests (assumptions listed in BUILD_AND_TEST_LOG). Native rank on tiles NOT working yet: the game's skill getters return zero offline and writing their return value in a post-hook has no effect. Next: inject via the game's own data path, then EventMatchEnded -> native promotion screen.

Phase 5 spec addition (2026-12-06, not started; do after Phase 4): see the full text in docs/PROJECT_STATE.md and CLAUDE.md section 'Phase 5 addition'.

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

Phase 4 update (2026-12-06): rating injected via OnlineGameSkill_X.CacheSkill (FString must point to our own buffer); natural EventMatchEnded -> Glicko-style update -> profile/history/reveal verified live. Still missing: native promotion/division screen, scoreboard rank spoof, tile screenshot.
