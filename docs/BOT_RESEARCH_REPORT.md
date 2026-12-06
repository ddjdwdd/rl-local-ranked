# Phase 0.5 — Bot Research Report (2026-12-06)

Method: official RLBot GitHub/wiki pages fetched on 2026-12-06. "NS" = not stated on the page read. Nothing below was run locally; no bot has been downloaded or benchmarked yet, so **latency and logit access are UNVERIFIED for every bot**.

## Framework facts (verified from RLBot pages)
- RLBot core latest release **v5.0.1** (page shows "02 Dec"; year not printed). v5.0.0 on 27 Nov. Release notes mention "Steam no EAC launch", `-noeac` arg, a **NoLaunch** option (start RL yourself and have RLBot connect). Source: github.com/RLBot/core/releases, wiki.rlbot.org/v5.
- Wire protocol: TCP, default `127.0.0.1:23234` (env `RLBOT_SERVER_IP/PORT`), FlatBuffers payloads with a **16-bit big-endian length prefix**. Handshake: `ConnectionSettings` -> receive MatchConfiguration/FieldInfo/ControllableTeamInfo -> `InitComplete`. Schema: github.com/RLBot/flatbuffers-schema (`rlbot.fbs`, `interfacepacket.fbs`, `corepacket.fbs`, `gamedata.fbs`). No DLL injection in v5; the closed-source "RLBot/bridge" component talks to the game.
- Botpack: github.com/RLBot/botpack (30 submodules). Pack skill rule: "roughly Grand Champion or lower (at most as strong as Nexto)" (wiki) — README wording differs. Bots are built by Bob in Docker.

## Comparison matrix
| Bot | Role fit | Repo | Runtime / format | Logits exposed? | Modes | License | Skill claim |
|---|---|---|---|---|---|---|---|
| **Byte / Kilobyte / Megabyte (ByteBotpack)** | Base sub-rank | SubparN0va/ByteBotpack | C++ LibTorch, 6 model files (ext NS), CPU default | No (compiled; needs source change) | 1v1/2v2/3v3 | MIT | "estimated Bronze I–SSL", labelled provisional |
| **Nexto / Necto (NectoFamily)** | Ground | VirxEC/nectofamily, upstream Rolv-Arild/Necto | PyTorch `.pt`, PyInstaller exe | NS | 1/2/3 | CC BY-NC-SA 4.0 | Nexto ~GC1 (upstream); Necto ~Diamond; upstream discontinued |
| **Ripple** | Ground/2v2 | Rolv-Arild/Ripple-RLBot | Python + **ONNX Runtime CPU**, 1M and 6M param models | **Likely yes (ONNX graph, can re-export/patch)**; README silent | 2v2 only named | CC BY-NC-SA 4.0 | NS (51–51 vs old port, 2v2) |
| **Seer / LeBot** | Aerial/all-round | Walon1998/Seer-RLBotV5 | NS (PyInstaller specs) | NS | 1/2/3 | LICENSE file, type NS | NS (table garbled) |
| **Chronos** | Aerial candidate | KingJake3113/Chronos | C++ LibTorch `.lt` (bob-gpu template) | No | NS | NS | **NS — README is only the template; "flip-reset" claim unverified** |
| **Ducky** | Aerial candidate | DevQuaxalotl/RLBot-Ducky (submodule URL lists bccessnadev) | C++ LibTorch | No | NS | NS | NS; flip-reset ability NS |
| **Rain (RainStream)** | Per-mode 1/2/3 | Reiud-Ad/RainStream | C++ LibTorch, CPU DLLs, argmax, tick skip 6, action delay 5 | No (argmax compiled) | 1/2/3 | NS | NS |
| **Element v5** | Generic | VirxEC/elementv5 | NCNN-ported (`model.p`), PyInstaller | NS | NS | none | example port |
| **TensorBot v5, Kira** | spare | HappyBavarian07/TensorBot-v5, stepkrav06/Kira | NS / C++ LibTorch | NS / No | NS | NS | NS |
| **GigaLearn-RLBot-Example** | Tooling | Kuenec | C++ bridge, loads `POLICY.lt` | In your own C++ code, yes | NS | none | n/a |
| **Psyonix built-in bots / scripted** | Low rank | built in / RLBot examples | scripted | n/a | all | n/a | Rookie–Pro (documented by Psyonix, not re-verified) |

Unverified names: **No evidence found of any public "Opti" or "Lucid" bot repo, no repo found for "Seer" flip-reset ability, and no source says Chronos or Ducky perform flip resets.** Searches for "KiloByte" alone found nothing; it exists only as part of ByteBotpack. The 2025 RLBot Championship ML winner "Slater" and 2v2 bot "CanoPy" (Hugging Face FlameF0X/CanoPy) exist but weights/license were not checked.

## Findings that drive architecture
1. **Most strong bots are compiled (PyInstaller exe or C++ LibTorch).** Raw logits are not exposed by any of them (NS/No). Softmax-T in-process is therefore only possible for (a) Ripple (ONNX — logits recoverable by loading the .onnx directly) and (b) bots we rebuild from source (ByteBotpack is MIT; LibTorch `.lt` models are TorchScript and loadable in Python `torch.jit.load`, so logits ARE reachable if the `.lt` files are obtainable and Python torch supports this machine).
2. v5 bots are plain socket clients, so a **proxy is natural**.
3. Flip-reset specialist: **no verified candidate yet.** Needs a follow-up search (RLBot Discord, 2025 tournament ML entries) before roster approval.

## Architecture decision (recommended, not yet benchmarked)
**Hybrid, multiplexer first.**
- **Primary: Multi-Process Input Multiplexer.** One Python "meta-agent" connects to RLBotServer as the single agent. For each specialist it runs a child bot process connected to a **local fake RLBot server (our own FlatBuffers TCP endpoint)** that we feed with delayed/modified `GamePacket`s (observation-delay ring buffer). Forward only the active child's `ControllerState`. Airborne Lock + 28-tick hysteresis live in the proxy. Works with compiled binaries.
- **Softmax-T limitation:** for compiled bots T cannot be applied to logits; approximate with (a) action-noise/epsilon on the controller output, (b) observation delay, (c) tick-skip/reaction delay. For Ripple (ONNX) and any TorchScript `.lt` we can load directly, true Softmax-T is possible in a single-process router.
- Latency budget (1.5 ms/tick @120 Hz) is almost certainly impossible for several children in Python on CPU unless children run async at their own tick rate (most bots use tick skip ~6–8, i.e. 15–20 Hz decisions). **Must be benchmarked in Phase 1.**

## Proposed roster (PENDING APPROVAL; confirmed-existing bots only)
| Slot | Pick | Why / caveat |
|---|---|---|
| BASE_SUBRANK | Byte/Kilobyte/Megabyte (ByteBotpack), MIT, built-in rank selector | Best fit for rank scaling; logits require loading `.lt` ourselves |
| GROUND_FLICK | Nexto (NectoFamily) and/or Ripple | Nexto license is NC; fine for private offline use |
| AERIAL_ALLROUND | Seer-RLBotV5 (LeBot+) or Rain | Skill claims unverified |
| AERIAL_RESET | **None verified** | Candidates Chronos/Ducky, but flip-reset ability not documented |
| DEFENSE_WALL | Rain 2v2 checkpoint or Ripple (2v2) | Defensive behavior unverified |
| LOW_RANK_SCRIPT | Psyonix built-in bots + RLBot scripted example | Needs in-game check |

## Blockers affecting the plan (see PROJECT_STATE.md)
- Python on this PC is **3.15.2**; PyTorch/ONNX Runtime wheel availability for 3.15 is **unverified** (a 3.12/3.13 venv may be needed).
- GPU is **AMD RX 6900 XT** (no CUDA): CPU inference or DirectML only.
