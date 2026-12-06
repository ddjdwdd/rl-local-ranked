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
