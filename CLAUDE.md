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

## Phase 5 plan (user-approved spec, 2026-12-06) — 5A DONE, 5B IN PROGRESS (see docs/PROJECT_STATE.md last entry)
Source: user's Phase 5 prompt (via Gemini, 2026-12-06) + Claude's review notes. Phase 4 is DONE (see docs/GEMINI_INSTRUCTIONS.md). Work 5A -> 5B -> 5C in order; after EACH sub-phase: git commit + update the 4 logs. Do not stop between sub-phases unless a downloaded binary needs execution approval or a blocking error persists after 5 retries. Everything on D:. Follow Phase 4 gotchas: binary-mode edits of LocalRankedPlugin.cpp, one PRE hook per function per plugin, never guess (mark UNVERIFIED), no live PsyNet, never call real StartMatchmaking.

### 5A — MetaBot archetype wiring, auto-load, one-click launcher
1. MetaBot (1v1) executes the rolled archetype from runtime/current_match.json: archetype's base/ground/aerial/defense models with Airborne Lock, 28-tick hysteresis, obs-delay ring buffer, boost/zone gating, throttling / Softmax-T where logits exist. **Lazy spawning:** only the 1-3 child bots that archetype uses.
   - Map all 50 archetypes in config/archetypes.json to real verified botpack bots. **Show the user the mapping table (editable data) before the live match.**
   - Verify: pytest + live 1v1 (model switches, 120 Hz pacing, CPU load).
   - **CORRECTED (user, 2026-12-06):** 2v2 is NOT Party Cannon V2 globally. All 3 2v2 bots are rank-accurate MetaBots (same 50 archetypes, mmr_2v2), lazy-spawning max 2 children each (`children_2v2` in config/archetype_bots.json). Party Cannon V2 may only sit inside a Platinum archetype slot, never as the global 2v2 bot.
2. Auto-load + auto-unlock: back up %APPDATA%\bakkesmod\bakkesmod\cfg\plugins.cfg, add `plugin load localrankedplugin` (**needs the user's OK — permanent BakkesMod config change**). Plugin readiness sequence: once main menu / UniqueNetId / GObjects are ready, run lr_ue_init -> lr_unlock -> lr_rank_sync automatically; re-sync when returning to the main menu after a match.
3. One-click launcher scripts/launch_local_ranked.ps1 + .bat: start RLBotServer v5.0.1 (RL -rlbot) if not running, start D:\BakkesMod\BakkesMod.exe if not running, wait for auto-unlock. Verify a cold start with a screenshot.
4. Commit `feat(phase5a): metabot archetype wiring, auto-unlock, one-click launcher`.

### 5B — 4-15 s queue UI, countdown, competitive pause menu, offline chat
1. plugin/MatchmakingHook.cpp: resolve UFunctions/widgets from GObjects first, log in docs/UE3_HOOKS_REFERENCE.md. Clicking Competitive must NOT launch instantly: native matchmaking UI ("GFxData_Matchmaking_TA" / top-right searching banner — names UNVERIFIED) shows a rolled 4-15 s "Searching...", cancelable; then native "Joining..." 3-2-1; only then RLBotBridge -> RLBotServer.
   - RISK: the banner/countdown belong to online matchmaking code and may not draw offline. Test first; **fallback = stretch the existing in-match "Finding Player" phase to 4-15 s.**
2. Pause menu + chat (verify names on GameEvent_Soccar_TA, GFxData_StartMenu_TA, GFxData_Chat_TA): remove "Change Team"; enable "Vote to Forfeit"/Concede (timing "3:30 remaining / 90 s elapsed" is user-stated, **read the real rule from bytecode**; must end the match, apply local MMR loss, save profile + history, open ranked post-match); enable human Quick Chat + Text Chat offline and forward every human message to MetaBot (MatchComms or local pipe/file).
3. Verify queue banner + cancel + countdown, pause menu, forfeit MMR loss, human quick chat with screenshots.
4. Commit `feat(phase5b): official 4-15s queue UI, competitive pause menu, offline chat`.

### 5C — Contextual + toxic AI chat (meta_agent/chat_brain.py)
1. **Bot chat must appear in Rocket League's real in-game chat box (user requirement, 2026-12-06)** — quick chats AND custom/toxic text, incl. 2v2 team-only chat. First test RLBot v5 MatchComms (`display` + `team_only`) live and document the result (UNVERIFIED today). If MatchComms does not reach the chat box, route through the game's own chat path from the plugin (find the native chat UFunctions, e.g. on GFxData_Chat_TA / PlayerController, via GObjects + bytecode — names UNVERIFIED) so messages show as normal player chat; overlay only as last resort.
2. Hidden personality per bot (runtime/current_match.json, rolled with the archetype): silent_grinder 25%, wholesome_gg 20%, passive_aggressive 20% ("Okay.", "Wow.", "Nice bump!"), what_a_save_spammer 20%, tilted_2v2_teammate 10% (team-chat flames, triggers/accepts early FF when down), full_toxic_text 5% (custom trash talk during replays).
3. Two tiers, NEVER block the 120 Hz loop:
   - Tier 1 (always on, <0.1 ms): event + tilt state machine — goals, whiffs near net, open-net misses, own goals, saves, demos, kickoff goals, score swings, human quick chats; human-timed bursts (0.4-1.8 s delay, 0.25 s triple-spam spacing, RL 3 s chat cooldown); 2v2 tilted teammate FF votes.
   - Tier 2 (optional, toggle CVar/config): async low-priority thread, only during goal replays, demos or replies to human chat; tiny local GGUF via llama.cpp Vulkan on the RX 6900 XT, all on D:. **Do NOT download or run llama.cpp / a model without asking the user** — wire the adapter, toggle and data/toxic_chat_training.jsonl schema (future LoRA), then ask.
4. Full pytest + C++ tests (mmr_test, bridge_test), live match + bot chat screenshots, 4 logs, commit 5C, report full Phase 5 summary.

### Notes
- Cost: largest phase (~3x Phase 4); user is low on usage — every sub-phase is banked by its commit.
- Later (not Phase 5 scope unless asked): bot "AI" badge overlay, PreMatchLobby state, real bot reservations.
