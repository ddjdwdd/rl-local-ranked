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
