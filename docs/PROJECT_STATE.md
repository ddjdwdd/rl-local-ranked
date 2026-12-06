# PROJECT_STATE (updated 2026-12-06)

## Phase checklist
- [x] Task A scaffold (repo, CLAUDE.md, configs)
- [x] Phase 0 env discovery (`scripts/setup_env.ps1` -> `runtime/env_discovery.json`)
- [x] Phase 0.5 bot research (`docs/BOT_RESEARCH_REPORT.md`) — approved 2026-12-06 (Epic RocketLeague.exe, multiplexer architecture)
- [x] Phase 1: router+multiplexer, tests, benchmarks, live -rlbot matches (118 pkts/s, MetaBot step p99 0.37 ms) DONE. Flip resets: user reported seeing Ducky hit one live (human-observed, detector saw none in 300 s, not data-verified)
- [~] Phase 2: plugin builds, injects and loads; 99 UFunction paths verified; live firing logged (docs/UE3_HOOKS_REFERENCE.md). Signatures, scoreboard, natural match end NOT verified.
- [x] Phase 3 (2v2 launch also verified; physical 2v2 mouse click not tested): 1v1 tile unlock + Play -> local MetaBot match VERIFIED by user click (2026-12-06). 2v2 click, native rank rendering not yet verified.
- [~] Phase 4: MMR math + profile (C++, tested) done; native tile rank / scoreboard spoof / match-end promotion NOT done (see UE3_HOOKS_REFERENCE.md Phase 4)
- [ ] Phase 5 .. 6 not started

## Verified local paths (checked on disk 2026-12-06)
| Item | Path / value |
|---|---|
| RL (Epic, 64-bit, current) | `D:\epic\rocketleague\Binaries\Win64\RocketLeague.exe` (37.4 MB). Folder also has `RocketLeague_EAC.exe` and `EasyAntiCheat\`. **Not yet verified that RocketLeague.exe launches without EAC.** |
| RL 2018 v1.42 (32-bit, Steam-emu, "_Offline Unlocker") | `D:\rl\rl\Rocket League 2018 v 1.42\Rocket League\Binaries\Win32\RocketLeague.exe` — belongs to a separate prior project (`D:\rl\rl`, has its own CLAUDE.md/PLAN.md). |
| Steam RL | not present (`D:\SteamLibrary\steamapps\common` has no RL) |
| BakkesMod exe | `D:\BakkesMod\BakkesMod.exe` (installers in `D:\ranked mode\installers\`) |
| BakkesMod data | `C:\Users\mu\AppData\Roaming\bakkesmod\bakkesmod` (version.txt = 229, injectorversion = 33) |
| BakkesMod SDK | `...\bakkesmod\bakkesmodsdk\include\{bakkesmod,utils}`, `...\bakkesmodsdk\lib\pluginsdk.lib` |
| RLBot v5 | **RLBotServer NOT found.** Found `D:\ranked mode\RLBot\bin\launcher.exe` (2.3 MB, "RLBot5 Launcher") and `D:\ranked mode\installers\rlbot-v5-installer.msi` (1.66 MB); install log exists, install outcome unverified |
| Weights / BotPacks | none on disk |
| Python | 3.15.2 at `C:\Program Files\Python315\python.exe`; also py 3.15-32, 2.7-32. No venvs; no rlbot/torch/onnx/pytest installed |
| Rust | `C:\Users\mu\.cargo\bin\cargo.exe`, rustc present |
| Zig 0.17.1 | `D:\rl\tools\zig-x86_64-windows-0.17.1\zig.exe` |
| Git 2.56.1, Node, winget | present |
| **MSVC / VS / MSBuild / CMake / Ninja** | **NOT FOUND** (blocks Phase 2 plugin build) |
| CPU / GPU | Ryzen 7 5700X; AMD Radeon RX 6900 XT (no CUDA) |
| Disk | C: 37 GB free (of 111), D: 225 GB free |
| Running | Epic Games Launcher (RL not running) |

## Verified UE3 UFunctions
none yet (Phase 2).

## Active blockers / open questions
1. (resolved 2026-12-06) **Epic prerequisite UAC (PQE1223)** blocks any Rocket League launch via the Epic launcher; needs one approval on the PC. Until then no live `-rlbot` match, no flip-reset check, no in-game verification.
2. True Softmax-T only for Ripple (ONNX `logits`); GGLBot `.lt` models need a Python port of the C++ obs/action code.
3. No verified flip-reset bot (Chronos/Ducky to be checked in game).
4. Season 23 competitive map pool unverified.
5. C: has 33.7 GB free; keep installs on D:.

## Commands
- Tests: `.venv\Scripts\python.exe -m pytest -q` (45 pass)
- Child bench: `$env:PYTHONPATH='.'; .venv\Scripts\python.exe scripts\bench_children.py <BotFolder> bot.toml 12`
- Mux bench: `.venv\Scripts\python.exe scripts\bench_mux.py config\roster_phase1.toml 25`
- Live match (after UAC fix): `.venv\Scripts\python.exe scripts\launch_match.py config\matches\test_psyonix_1v1.toml 10`
- Discovery: `powershell -NoProfile -ExecutionPolicy Bypass -File scripts\setup_env.ps1`
- Configs: `python -I scripts\gen_configs.py`

## Phase 1 updates (2026-12-06)
- Installed: Python 3.12.10, CMake 4.4.4, VS Build Tools 2022 (MSVC 14.44.35207, `D:\VS2022BuildTools`), RLBotServer v5.0.1 (`D:\ranked mode\RLBot5_data\bin`, junction from `%LOCALAPPDATA%\RLBot5`), botpack r-59 (`D:\ranked mode\botpack`, junction `RLBot5_data\bots`), torch-archive CPU runtime.
- Venv: `D:\ranked mode\rl-local-ranked\.venv` (Python 3.12). pip cache/TEMP: `D:\ranked mode\cache\pip`, `D:\ranked mode\tmp`.
- Resolved blockers: toolchain (installed), Python (3.12 venv), RLBotServer (installed), bot weights (botpack). C: free 33.7 GB.
- **New blocker:** Epic launcher cannot start Rocket League: prerequisite `EasyAntiCheat_EOS_Setup.exe install` fails (PQE1223, elevation not approved). Needs a UAC click on the PC (or user launches RL once from Epic). Computer-use access request timed out.
- Phase 1 bots in roster: BASE Megabyte (`--no-ui`), GROUND Nexto, AERIAL ChronosV2, DEFENSE Rain. Ducky, KilobyteReduced, Ripple, LeBot, SeerV6 also benchmarked OK. GGLBot accepts `--skill 0..22` (22 levels, likely maps 1:1 to B1..SSL; unverified) and `--no-ui`.
- Bots resolve `../../torch-archive` relative to their exe folder, so children must run with cwd = exe folder.
- Verified map UPK ids come from rlbot lib; S23 competitive pool still unverified.

## Live results 2026-12-06
- Live -rlbot works: RL 64-bit Epic launched by RLBotServer; packet rate 110-118/s with FPS cap 240 (cap 60 gave 62/s).
- MetaBot live: mux.step p50 0.21 / p99 0.37 / max 0.57 ms over 11213 ticks; CPU game ~200% (of 1600), bots ~9-22%.
- Kilobyte ladder (Bronze I..SSL): MetaBot 4-0, 1-1, 2-1, 2-0, 2-1, 2-1, 2-1 (75 s each, one sample, see BUILD_AND_TEST_LOG).
- Launch rules: no BOM / forward slashes in toml; run_command without spaces in path; Nexto needs junction `D:
anked mode	orch-archive`.
- Match configs: config/matches/test_*.toml; scripts: observe_match.py, ladder.py. Screenshots via PowerShell GDI (computer-use cannot see RL).
- Next: Phase 2 BakkesMod plugin + UFunction dump.

## Phase 2 (2026-12-06)
- Build: `powershell -File scriptsuild_plugin.ps1` (CMake is in the WinGet package folder on C:, found via PATH). Plugin DLL deployed to `%APPDATA%akkesmodakkesmod\plugins\LocalRankedPlugin.dll`.
- Load: BakkesMod.exe running, then rcon `plugin load localrankedplugin` (scriptsm_rcon.py). Console control: `powershell -File scripts\lr_cmd.ps1 "lr_ping"` (plugin polls data/lr_cmd.txt).
- Verified: 99 UFunctions (docs/UE3_HOOKS_REFERENCE.md). `GFxData_PlayerSkill_TA` and `SkillRatingChange` are not in this build's name table.
- Blocker for Phase 3: Competitive tiles show UNAVAILABLE offline; need to override the availability/accessible-playlist data.

## Phase 3 (2026-12-06)
- Plugin commands (via data/lr_cmd.txt, `powershell -NoProfile -ExecutionPolicy Bypass -File scripts\lr_cmd.ps1 "<cmd>"`): `lr_ue_init`, `lr_unlock`, `lr_trace <Function ...>`, `lr_start_match 10|11`, `lr_call`, `lr_active`, `lr_init_rows`.
- Setup after each game start: load plugin (`scripts\bm_rcon.py "plugin load localrankedplugin"`), then `lr_ue_init`, `lr_unlock`; then Play > Competitive and click 1v1.
- RLBot bridge: plugin/RLBotBridge.cpp; roller: `python -m meta_agent.roll_match 10|11`; outputs runtime/current_match.{json,toml}.
- Build-specific offsets (GNames/GObjects RVAs) are for RocketLeague.exe 1.0.10897.0; re-verify after updates.
- Known gap: plugin must be loaded/unlocked manually each game start (auto-load via plugins.cfg not done).
