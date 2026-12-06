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
