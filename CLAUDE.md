# rl-local-ranked (OfflinePsyNet)

Global rule (user): **never guess, be certain. Certainty above all.** Mark anything unverified as unverified; do not fill gaps with assumptions.

## Goal
100% offline **Local Ranked Mode** for a **non-EAC Rocket League** instance on Windows (`-rlbot` + BakkesMod) reproducing native Competitive 1v1 and 2v2.

- **BakkesMod C++ plugin:** unlock native Competitive 1v1/2v2 menu offline; render local Rank/Division/MMR in Scaleform GFx; intercept `StartMatchmaking` (never touch live PsyNet); roll opponent(s) (+2v2 teammate) from the 50-archetype roster into `runtime/current_match.json`; launch the match in the already-running RL process via `RLBotServer` (RLBot v5, FlatBuffers over TCP); spoof scoreboard names/loadouts/MMRs; on `EventMatchEnded` compute Glicko-2 MMR locally and inject `SkillRatingChange` so the native Division Up / Promotion / Demotion animation plays.
- **RLBot v5 meta-agent (Python):** routes one bot car between several models (base sub-rank, ground/flick, aerial/flip-reset, defense) via deterministic game-state rules, **Airborne Lock** (`!has_wheel_contact` freezes active model until landing), **28-tick switch hysteresis**, **Softmax temperature T**, and an **observation-delay ring buffer** to tune high-rank models down to a target rank.

## Workflow and tool priority
1. **Tier 1 (default):** PowerShell, CLI, Python, MSBuild/CMake, Git, automated pytest.
2. **Tier 2 (surgical):** Windows Computer Use ONLY for visual/in-game verification (competitive tiles, scoreboard, promotion screen). Screenshots go to `logs/screenshots/`.
3. **Self-healing:** fix build/script errors automatically (up to 5 retries) before escalating. Interrupt the user only for: a finished milestone, a destructive choice, or a missing local file/path.
4. User works remotely from a phone: never ask them to create files/folders by hand.

## Mandatory 4-file logging protocol (EVERY turn)
- `logs/CONVERSATION_LOG.md` — append-only: each user message, actions, exact findings/UFunctions/errors, next step. Rotate to `logs/archive/` at 2,000 lines with a summary header.
- `docs/PROJECT_STATE.md` — living ground truth: phase checklist, verified Windows paths, verified UE3 UFunctions, blockers, build/launch commands.
- `logs/BUILD_AND_TEST_LOG.md` — build output, latency benchmarks (target < 1.5 ms/tick at 120 Hz), UE3 dumps.
- `docs/GEMINI_INSTRUCTIONS.md` — sync mirror, updated after every completed phase.

## MMR (2026 Season 23) — source of truth: `config/mmr_thresholds.json`
Glicko-2/TrueSkill style: +/-9 for a settled equal match; 10 placement matches with sigma 8.333 -> 2.5; 10-15 MMR demotion hysteresis; opponent spread +/-25 MMR (+/-45 at GC2+).

## Roadmap
| Phase | Name |
|---|---|
| 0 | Environment discovery |
| 0.5 | Bot research (needs user "approved" before Phase 1) |
| 1 | Python meta-agent router |
| 2 | BakkesMod skeleton + UE3 UFunction dump |
| 3 | Competitive UI unlock + RLBotBridge |
| 4 | Local MMR + native promotion screen |
| 5 | 2v2 + one-click launcher + MetaBot archetype wiring + matchmaking UI countdown + pause-menu flags + toxic AI chat (see section below) |
| 6 | Calibration |

## Rules for config/
- `config/archetypes.json` uses role slots only (`BASE_SUBRANK`, `GROUND_FLICK`, `AERIAL_RESET`, `AERIAL_ALLROUND`, `DEFENSE_WALL`, `LOW_RANK_SCRIPT`). Do not bind real bots until the Phase 0.5 roster is approved. Regenerate via `python -I scripts/gen_configs.py`.
- `config/arenas.json` is flagged `verified_in_game: false`; verify in Phase 2.

## Project facts
- Git: commit at the end of each milestone. Attribution trailer per session reminder.
- Prior unrelated project on this PC: `D:\rl\rl` (reverse engineering of RL v1.42 2018 Win32 build). Read-only reference; do not modify.

## Disk rule (user, 2026-12-06) — C: is nearly full
Use D: for everything: installs, venv, pip cache (`PIP_CACHE_DIR=D:\ranked mode\cache\pip`), TEMP/TMP (`D:\ranked mode\tmp`), RLBot, bots, build output. Use C: only if absolutely unavoidable, and log why in BUILD_AND_TEST_LOG.md.

## Screenshot rule (user, 2026-12-06)
Whenever a live Rocket League window is running and a screenshot would give easy-to-access information (match state, scoreboard, bot names, errors, menus), take one with computer use (`mcp__computer-use__screenshot`) and save it under `logs/screenshots/`. Do it at the start and end of every live test, and whenever data looks suspicious. Check the screenshot before claiming what is in the game.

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
