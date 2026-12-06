# GEMINI_INSTRUCTIONS (sync mirror; updated after each phase) — last sync: Phase 0 / 0.5, 2026-12-06

Project: rl-local-ranked (OfflinePsyNet). Offline Local Ranked Mode for non-EAC Rocket League. Rule: never guess; mark unverified items.

Architecture: BakkesMod C++ plugin (unlock Competitive UI, intercept StartMatchmaking, roll opponents from 50 archetypes into runtime/current_match.json, launch match through RLBotServer v5, local Glicko-2 MMR, inject SkillRatingChange for native promotion animation) + Python RLBot v5 meta-agent (multi-model router, Airborne Lock, 28-tick hysteresis, softmax T, observation-delay buffer).

Roadmap: 0 env -> 0.5 bot research -> 1 router -> 2 plugin skeleton + UFunction dump -> 3 UI unlock + bridge -> 4 MMR + promotion -> 5 2v2 + launcher -> 6 calibration.

State: Phases 0 and 0.5 done, awaiting approval.
- Found: RL Epic build D:\epic\rocketleague (has EAC files), old RL 2018 Win32 build D:\rl\rl, BakkesMod D:\BakkesMod + SDK in %APPDATA%\bakkesmod, Python 3.15.2, Rust, Git, RX 6900 XT.
- Missing: MSVC/CMake/Ninja, RLBotServer, any bot weights.
- Research: RLBot core v5.0.1; ByteBotpack (Byte/Kilobyte/Megabyte, MIT, C++ LibTorch) best base; Nexto/Ripple ground; Seer/Rain aerial candidates; no verified flip-reset bot; compiled bots expose no logits -> multi-process input multiplexer recommended, with true Softmax-T only for ONNX/TorchScript models.
Full details: docs/BOT_RESEARCH_REPORT.md, docs/PROJECT_STATE.md.
