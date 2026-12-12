# rl-local-ranked (OfflinePsyNet) — Master Context & Re-Anchor File

**Last Updated:** 2026-12-08 (Late Phase 6 — Post-58-Bot RocketSim Bench)  
**Repo:** `D:\ranked mode\rl-local-ranked`  
**Purpose:** Drop-in ground-truth context file to restore full project state after context compaction. **Always re-read `meta_agent/` and `docs/` before editing—never guess.**

---

## 1. Non-Negotiable Standing Rules
1. **Never guess; mark anything unverified as `UNVERIFIED`.**
2. **Everything goes on `D:`** (C: is nearly full—repos, venvs, botpacks, caches, temp files).
3. **100% Offline Safety:** Never touch live PsyNet. Never call the real `StartMatchmaking`.
4. **No downloads or executing new binaries without explicit user approval.** Tier 2 local LLM (`llama.cpp` / GGUF) is **permanently dropped** (user decision: no small AI model).
5. **No keystrokes sent to the game** by Claude.
6. **Privacy:** Never print, log, or commit the user's Epic Account ID or login arguments.
7. **Plugin Editing & UE3 Safety:**
   - `plugin/LocalRankedPlugin.cpp` has raw CR characters in legacy char literals → **always edit in binary mode (CRLF-safe)**, never text-mode rewrite.
   - **Only patch parameterless UFunctions with `04 0B`** (patching functions with optional params like `GFxData_Matchmaking_TA.StartMatchmaking` crashes the VM with `appError: Unknown code token 04`).
   - **Register all hooks at plugin load** (hooks registered inside another hook's callback do not fire).
   - BakkesMod allows **one PRE hook per function per plugin** (merge logic into one hook).
   - Writing a return value in a POST hook does not reach the caller (modify inputs in PRE, patch bytecode, or invoke engine functions).
   - Engine-retained `FString`s must be engine-allocated (`Object.Concat_StrStr`), except where deep-copied (`CacheSkill`).
   - Never write the playlist node's `Playlist` field (crashes the game).
   - Never kill `conhost.exe` under `RLBotServer` (breaks all subsequent bots with `0xC0000142`).
8. **4-File Logging Protocol (Every Turn):**
   - `logs/CONVERSATION_LOG.md`
   - `docs/PROJECT_STATE.md`
   - `logs/BUILD_AND_TEST_LOG.md`
   - `docs/GEMINI_INSTRUCTIONS.md` (and phase handoffs)
   - Screenshots in `logs/screenshots/`.

---

## 2. Verified Windows Environment
- **Rocket League (non-EAC target):** `D:\epic\rocketleague\Binaries\Win64\RocketLeague.exe` (build **1.0.10897.0**, launched with `-rlbot`, skipping `RocketLeague_EAC.exe`).
- **BakkesMod:** `D:\BakkesMod\BakkesMod.exe` | SDK & deployed plugin: `%APPDATA%\bakkesmod\bakkesmod\plugins\LocalRankedPlugin.dll`.
  - **CRITICAL (verified 2026-12-08):** the Claude desktop app is an MSIX package. Every `%APPDATA%` write made from inside it goes to `C:\Users\mu\AppData\Local\Packages\Claude_pzs8sxrjxfjjc\LocalCache\Roaming` (a private copy). A game started normally uses the REAL `%APPDATA%\bakkesmod`. Deploy ONLY with `scripts\deploy_plugin.ps1` (runs a worker via `explorer.exe`, outside the package; backs up the real `plugins.cfg` to `backups\plugins.cfg.real.*` and adds `plugin load localrankedplugin`; refuses while RL runs). Start the launcher from Claude via `explorer.exe` too (non-elevated, outside the package).
  - `bm_rcon.py` run from inside Claude reads the app's private `config.cfg` → wrong rcon password for the real install (`authno`). Use the plugin's `data\lr_cmd.txt` command file instead.
- **RLBotServer v5.0.1:** `D:\ranked mode\RLBot5_data\bin\RLBotServer.exe` (note: `%LOCALAPPDATA%\RLBot5` only appears linked inside Claude Desktop; normal sessions see an empty folder → `cold_start.py` must use the `D:\ranked mode\RLBot5_data\bin\` path).
- **Botpacks & Sim:** `D:\ranked mode\botpack`, `vendor\EvilRLBot` (@0d239b7, MIT, patched v4 bridge), `vendor\RLBotPack` (@0033a98), `D:\ranked mode\rocketsim_meshes`.
- **Tooling:** Python 3.12 `.venv` (plus Python 3.11 `.venv-v4-311` for EvilRLBot), MSVC `D:\VS2022BuildTools`, CMake, AMD RX 6900 XT (no CUDA; CPU inference).
- **Build & Test:**
  - Python: `.venv\Scripts\python.exe -m pytest -q` (82+ passing)
  - C++: close Rocket League → `scripts\build_plugin.ps1` (builds, then deploys through `deploy_plugin.ps1`) (`mmr_test.cpp`, `bridge_test.cpp`). pytest is 131 passing as of 2026-12-08.

---

## 3. Project Architecture & Completed Phases (0 – 5C)

### Phase Status Summary
| Phase | Status | Key Deliverables |
|---|---|---|
| 0 & 0.5 | Done | Env discovery, 2025–2026 bot audit, Multi-Process Input Multiplexer chosen |
| 1 | Done | Python `MetaBot` multiplexer + router + throttler (118 pkts/s live, p99 0.37 ms) |
| 2 | Done | BakkesMod C++20 plugin, 2.8s `GObjects`/`GNames` dumper (`docs/UE3_HOOKS_REFERENCE.md`) |
| 3 | Done | Offline Competitive 1v1 (10) & 2v2 (11) tile unlock, `HandlePrivilegeCheck` intercept, hand-built FlatBuffers `RLBotBridge.cpp` (empty `agent_id` required by RLBotServer) |
| 4 | Done | Native `MatchType_PublicRanked_TA` offline flow, `MMRCalculator.cpp` (Season 23 tables), native tile emblems/MMR, ranked post-match scoreboard, Division-Up & Placement Completion screens |
| 5A | Done | `MetaBot` archetype wiring, lazy child spawning, auto-load (`plugins.cfg`) & auto-unlock on startup, one-click launcher |
| 5B | Done | Native 4–15s `SEARCHING` + `JOINING` 3-beep countdown + cancel, real loading screens (`scripts/start_rl.py` without `-nomovie`), online-style pause menu (no Change Team/Restart), 3:30 Forfeit, Play Again queuing, 60s "Match has concluded." box, offline chat → `runtime/human_chat.jsonl` |
| 5C | Done | Bot chat via `HUDBase_TA.Message_TA` (polls `runtime/bot_chat.jsonl` every 0.1s; 76 quick-chat preset IDs in `config/quickchat_table.json`), `meta_agent/chat_brain.py` (6 hidden personalities, 21 events × 3 unique reactions, <0.1 ms/tick, tilted 2v2 FF vote) |
| **6** | **In Progress** | **DONE: 58-bot bench, measured archetype mapping, placement curve, v4-child cwd fix, cold start, 16/16 arenas, headless 2v2. Remaining: live user-input checks (ranked tiles, live 1v1/2v2 latency, plugin re-checks) + release cleanup — see section 7.** |

### Critical UE3 / Plugin Internals (Build 1.0.10897.0)
- **Engine Offsets:** `GNames` `exe+0x2476938`, `GObjects` `exe+0x2476980`, `ProcessEvent` vtable slot 67.
- **MMR Encoding Rule (CRITICAL):** Rocket League displays every MMR field as `value * 20 + 100`. Always write `Mu`, `MMR`, and `PrevMMR` as `(mmr - 100) / 20`. Game tiers: `0` = Unranked, `1` = Bronze I … `22` = SSL (`plugin_tier + 1`).
- **Online-Ranked Offline Flow (`HookRankedInit`):**
  - PRE hook `GameEvent_TA.GetMatchTypeFromOptions`: sets `GRI_TA.ReplicatedGamePlaylist` (@728) = `10` or `11` and appends `?Public` via `Object.Concat_StrStr`.
  - Patch `MatchType_PublicRanked_TA.ShouldCancelMatch` bytes `0..1` to `04 28` (`EX_Return, EX_False`; restored on unload).
  - `RankedFoundPoll` waits for 2 (1v1) or 4 (2v2) PRIs, then calls `GameEvent_Soccar_TA.WaitingForPlayers.ForceMatchStart`.
  - PRE hook `MatchType_TA.PickTeam` sets `bPreAssignedTeams` and appends `?Team=<n>` to human's `LoginURL`.
- **Immersion Hooks (5B/5C):**
  - Pause menu: `GFxDataStore_X.SetBoolValue(GameEvent, 0, bOnline, 1)` on `InitGFx` / `OpenMidgameMenu` (freeplay untouched).
  - Queue UI: `GFxData_OnlineMatchStatus_TA.SetSearching/SetSearchState/SetStatus`, `OnCountdownStarted`, `GFxData_Matchmaking_TA.CancelSearch` patched while queued.
  - Play Again: `GFxData_MenuTree_TA.StartMatchmaking` (parameterless) patched during ranked post-match.
  - Chat: `GFxHUD_TA.CanOpenChatByFilter` NetMode const `00->FF`; PRE hook `PlayerController_TA.Say_TA` → `runtime/human_chat.jsonl`; bot chat injected via `HUDBase_TA.Message_TA(PRI@0, Message@8, ChatChannel@24, bPreset@28, TimeStamp@32)`.

---

## 4. MetaBot Architecture (DO NOT FLATTEN TO STATIC BOTS)

MetaBot is **NOT** "spawn one static bot per match." Its core design makes **one single car** play like a distinct ranked human with real mechanical strengths and exploitable weaknesses by **deterministically switching between multiple real bot models mid-match**:

1. **Multi-Process Input Multiplexer (`meta_agent/bot.py`, `router.py`, `throttler.py`, `roll_match.py`, `chat_brain.py`):**
   - One Python `MetaBot` connects to `RLBotServer` per bot slot and reads its rolled archetype + hidden chat personality from `runtime/current_match.json`.
   - **Lazy Spawning:** Spawns **ONLY** the 1–3 unique child bot processes actually referenced by that car's rolled archetype (critical in 2v2 so 3 MetaBots don't spawn 15 processes).
   - **120 Hz Tick Loop:** Runs `chat_brain.tick(packet)` first (idling cleanly on packets without a ball so post-match `"gg"` never hits an `IndexError`), feeds child bots delayed/modified `GamePacket`s via the **observation-delay ring buffer**, and forwards ONLY the active specialist's `PlayerInput`.
2. **Deterministic Mid-Match Context Switching (`router.py`, team-normalized: attacks `+Y`, defends `-Y`):**
   - **Airborne Lock (`!car.has_wheel_contact`):** NEVER switch models mid-air, mid-flip, or mid-reset—wait until landing.
   - **28-Tick Hysteresis (~233 ms):** Minimum hold window after any model switch to prevent jitter.
   - **Role Slots per Archetype:**
     - `base`: default rotation / midfield / general pacing.
     - `ground`: grounded close low-ball possession (`ball.z < 220`, `dist < 260`, exit `> 380`) — flicks/50s specialist.
     - `aerial`: uncontested wall/aerial setups (`ball.z > aerial_z_min`, `opp_dist > aerial_space_min`, `boost >= min_boost`, `ball_y > -1200`) — aerial/reset specialist.
     - `defense`: defensive third (`ball_y < defense_y_max`) — allows "Glass Cannon" (weaker defense) or "Brick Wall" (stronger defense).
     - `kickoff`: optional override at `(0, 0)`.
3. **Throttling (`throttler.py`):**
   - Compiled bots don't expose logits → tuned down to target rank via observation-delay ring buffer, boost gates, zone/space triggers, and controlled action noise (true Softmax-T only where `.onnx`/`.lt` models expose logits).
4. **2v2 Rule:**
   - **2v2 MUST use rank-accurate MetaBot archetypes** (do NOT hardcode Party Cannon V2 globally—that was a one-off Phase 4 Plat 3 test). Only assign 2v2-capable bots to 2v2 slots.

---

## 5. Phase 6 RocketSim Bench Findings (`docs/BOT_HIERARCHY.md`)
- **Scope:** 58 bots ranked (17 broken/excluded), **408 ladder + 135 head-to-head lockstep RocketSim matches** (`scripts/sim_match.py`, `scripts/make_hierarchy.py`).
- **Top-Group Round-Robin (Bo3, everyone vs everyone — prefer this over inflated `SSL+` labels):**
  1. **Galactus** (9–0)
  2. **Chronos** (8–1)
  3. **Dice** (6–3)
  4. **Kira** (6–3)
  5. **Rain** (5–4)
  6. **Megabyte** (4–5)
  7. **Kilobyte SSL** (3–6)
  8. **Ripple 1.1** (2–7)
  9. **Fury** (2–7 — inflated `SSL+` on ladder, lost 0–3 to Kilobyte SSL in H2H)
  10. **"?"** (0–9)
- **Human Calibration Offset (`config/human_checks.json`):** User (C2) verified Kilobyte's `--skill` labels run **~1 sub-rank hot vs humans** around C2–GC1 (e.g., Wisp v2 plays like high C3 vs humans, ranked GC1 Div IV on Kilobyte ladder). Apply this ~1 sub-rank offset when mapping Diamond–GC slots.
- **EvilRLBot v4 Bridge Fix:** Patched 60 Hz vs 120 Hz ball-prediction halving bug (`scripts/patch_v4_bridge.py`). Patched v4 bots are valid candidates if latency/stability is clean.
- **Security Exclusion:** **`PhoenixCS` (`Phoenix.exe`) is PERMANENTLY EXCLUDED** (Defender quarantined as `Trojan:Win32/Pomal!rfn`).

---

## 6. Exact Remaining Tasks to Finish Phase 6
1. **Rebuild `config/archetype_bots.json` (Show Table & Wait for User "Approved" First):**
   - Re-read `meta_agent/`, `config/archetypes.json`, `docs/BOT_HIERARCHY.md`, and `config/human_checks.json`.
   - Preserve full multi-model archetype variety (only "All-Rounders" use one bot across all slots; specialists mix `base`/`ground`/`aerial`/`defense`).
   - Prefer H2H over inflated `SSL+` labels, apply the ~1 sub-rank human-feel offset, exclude `PhoenixCS`, and flag any v4-bridged or 2v2-restricted bots.
   - **Print the proposed table and pause for user approval** before applying and testing switching, step latency, and 2v2.
2. **Fix Placement MMR Ceiling (`plugin/MMRCalculator.cpp`):**
   - Starting from 600 MMR, adjust placement sigma/K-factor curve so a **10–0 placement run lands around Champ 1 (~1000–1075 MMR)** while keeping settled equal matches at **±9 MMR** and the **12-MMR** demotion buffer. Update `mmr_test.cpp` and `pytest` (verify 10–0, 5–5, 0–10).
3. **Arena Verification (`config/arenas.json`):**
   - Load every arena once in-game; set `verified_in_game: true` only after confirming each loads cleanly.
4. **Live Re-Checks:**
   - Tab in freeplay must not trigger Play Again queue.
   - Cancel queue → immediate Play works on first click (1s guard).
   - Tilted 2v2 teammate FF vote triggers on game clock without auto-forfeiting human's team.
   - Cold start with fixed `cold_start.py` (`D:\ranked mode\RLBot5_data\bin\RLBotServer.exe`).
5. **Final Clean-Slate Release:**
   - Restore `backups/player_profile.pre5a.json` & `backups/match_history.pre5a.jsonl` (600 MMR, 0/10 placements), delete temporary `.flag` files, verify one final cold start via launcher, run all `pytest` + C++ tests, update the 4 logs, write `docs/GEMINI_HANDOFF_FINAL.md`, and commit.
---

## 7. Session log 2026-12-08 (Claude, Gemini-directed) — everything done, in order
**How work is directed now:** the user said to take commands from the Gemini chat ("Reverse Engineering PsyNet", Chrome) and read everything it writes, except when the user talks directly in the Claude chat (the user's word wins). Claude still asks the USER (not Gemini) before: deleting things, downloading/running new programs, security/system settings, sending anything outside, touching the game, or anything against the user's rules.

1. **Gemini↔Claude bridge built** (`scripts/gemini_claude_bridge.py` on 127.0.0.1:8765, `scripts/start_bridge.bat`, Chrome MV3 extension in `D:\ranked mode\chrome_claude_bridge\`, `tests/test_bridge.py` 15 tests). Gemini commands must be inside code blocks. Bridge must run NON-admin (start via explorer.exe from an elevated session). Verified on real Gemini: editor/send/stop selectors, image attach, RL screenshot round trip. Still BLOCKED: spawned `claude -p` CLI is not signed in (`loggedIn:false`). Reload the extension once to pick up the `<<>>` DONE-pattern fix. After a PC restart the bridge must be started again.
2. **Archetype→bot mapping** (`config/archetype_bots.json`, generated by `scripts/propose_archetype_bots.py`, table in `docs/ARCHETYPE_BOT_PROPOSAL.md`): Gemini approved as-is — keep the 1-tier human-feel offset on non-Kilobyte bots for D1..GC3, keep GalactusV2/ChronosV2 excluded. B1–G3 archetypes are Kilobyte-only. No 2v2 child is a v4 bot; 2v2 max 2 children.
3. **Placement curve:** `config/mmr_thresholds.json` `math.placement_k_multiplier = 2.1` (placements only) → `plugin/MmrTables.h kPlacementKMultiplier`, used in `MMRCalculator.cpp`. 10–0 from 600 lands 1000–1075 (C1) in 1v1 and 2v2; settled ±9 and demotion buffer unchanged; mmr_test updated. Gemini's opponent-escalation idea was simulated first and rejected (true C1 866→868, 10–0 → 1288); Gemini chose option A: keep 2.1, no escalation. Known limit: a true C1/GC1 is under-ranked after placements and climbs in settled play.
4. **Real bug fixed:** v4-bridged children (Nexto-EZ, Kamael, Immortal) started in `.venv\Scripts` and could not find `scripts\v4bridge.py` → MetaBot never initialised (would break P1–C1 opponents in the real game). Fix in `meta_agent/roster.py` (Python children start in root_dir), tests `test_roster_cwd.py`. `META_CHILD_LOGS` env writes per-child logs.
5. **Headless 1v1 A28** (lockstep): 3 children, roles BASE 1293 / GROUND 11817 / AERIAL 56, 0 timeouts, step p50 0.53 / p95 2.05 ms (lockstep includes child waits; not live 120 Hz).
6. **Live test pass (user said "Yes, run it"):**
   - Closed RL gracefully, rebuilt plugin (529408 bytes).
   - Cold start failed 3× before two root causes were found and fixed: (a) launcher run from the elevated Claude session → elevated RL → BakkesMod could not inject; (b) the MSIX AppData redirection above (real BakkesMod install had no plugin). New `scripts/deploy_plugin.ps1` / `deploy_plugin.bat` / `deploy_plugin_worker.ps1`; `build_plugin.ps1` deploys through it. Also fixed `scripts/start_rl.py` ("cmd /c start" cut the Epic URL at `&` → "'silent' is not recognized"; now `os.startfile`).
   - **Cold start PASSED:** READY in ~32 s, all processes non-elevated. The game lands on the "PRESS ANY BUTTON TO START" title screen, so menu ranked tiles are UNVERIFIED until a human presses a button.
   - **Arenas PASSED:** `scripts/verify_arenas.py --run --apply` → 16/16 maps load in the real game via RLBot (58–120 packets/s, 16 distinct screenshots `logs/screenshots/arena_*.jpg`, AquaDome / Salty Shores / Neon Fields checked by eye). `config/arenas.json` `verified_in_game: true` ×16. Season 23 competitive pool still UNVERIFIED.
   - Commit `6c5e3a1`.
7. **Headless 2v2 check (Gemini task):** `scripts/sim_match.py` now takes a list of bots per team + per-bot env; `meta_bot.py` honours `META_MODE=2v2` with `META_ARCHETYPE`; new `scripts/sim_2v2_check.py` (4 MetaBots, 60 s, report `logs/bench/sim_2v2/report.json`); tests `meta_agent/tests/test_sim_2v2.py`. Results (all OK, 0 timeouts, ≥9299 ticks per bot): low A12–A15 (Kilobyte only, BASE only) p95 ≈1.5 ms; mid A31–A34 (Kilobyte + Necto/Justin) real role switches (e.g. A33 BASE 3101 / GROUND 7241), p95 1.07–1.83 ms, one 567 ms single spike on A34 (UNVERIFIED cause); high A47–A50 (Kilobyte SSL + Rain/Fury/Megabyte) p95 2.35–2.74 ms. Lockstep numbers, not live 120 Hz. "WSARecv / SocketRelay disconnected" lines in child logs = normal end-of-match close.

### Still open after this session (need the user at the PC unless noted)
- Press a button on the title screen → check ranked tiles show local rank.
- Live 1v1 then 2v2 ranked match (user presses Play) → `runtime/meta_stats.json`: live p50 < 1.5 ms at 120 Hz, children spawned, switches; 2v2 full match no crash.
- Plugin re-checks: freeplay Tab no queue; cancel → Play first click; tilted 2v2 FF vote (`data/chat_personality.flag`); bot quick chat visible on screen.
- Release cleanup: restore `backups/player_profile.pre5a.json` + `match_history.pre5a.jsonl`, delete `data/*.flag`, final cold start, all tests, 4 logs, `docs/GEMINI_HANDOFF_FINAL.md`, commit.
- Security (recommended): remove Defender exclusion on `D:\ranked mode` (admin: `Remove-MpPreference -ExclusionPath "D:\ranked mode"`) and run Claude without administrator.
- Bridge: sign in the CLI (`claude auth login` with the bundled claude.exe) so Gemini→Claude jobs work; restart `scripts\start_bridge.bat` after reboot.
