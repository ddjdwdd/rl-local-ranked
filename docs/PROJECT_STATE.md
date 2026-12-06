# PROJECT_STATE (updated 2026-12-06)

## Phase checklist
- [x] Task A scaffold (repo, CLAUDE.md, configs)
- [x] Phase 0 env discovery (`scripts/setup_env.ps1` -> `runtime/env_discovery.json`)
- [x] Phase 0.5 bot research (`docs/BOT_RESEARCH_REPORT.md`) — **awaiting user approval**
- [ ] Phase 1 .. 6 not started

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
1. **Which RL is the "non-EAC" instance?** D:\epic build ships EAC files; the 2018 build is an old Win32 build that predates modern Competitive UI and is incompatible with 64-bit BakkesMod/RLBot v5. Needs user decision.
2. No C++ toolchain (VS Build Tools 2022 + CMake) — install needs explicit OK (download).
3. RLBotServer missing; run/inspect the installer or download release v5.0.1 (needs OK).
4. Python 3.15 vs torch/onnxruntime wheels unverified.
5. No verified flip-reset bot.

## Commands
- Discovery: `powershell -NoProfile -ExecutionPolicy Bypass -File scripts\setup_env.ps1`
- Configs: `python -I scripts\gen_configs.py`
