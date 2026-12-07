# Gemini handoff — Phase 5C done (2026-12-07), Phase 5 complete except open items below

Repo: `D:\ranked mode\rl-local-ranked` — 5C commit `aaa619c` (after 5B `0c1086d`, `5851192`, `df00855`).
Rules (user): never guess, mark UNVERIFIED; everything on D:; never touch live PsyNet / never run the real StartMatchmaking; no downloads or llama.cpp/GGUF without asking; Claude does not send keystrokes to the game; Epic ID/login args never printed or saved; only patch functions WITHOUT parameters with `04 0B`; register hooks at plugin load; binary-mode CRLF edits of LocalRankedPlugin.cpp.

## 1. 5C — bot chat (verified live 19:18–19:22, screenshots `logs/screenshots/phase5c_*`)
| Piece | How |
|---|---|
| Delivery into RL's real chat box | RLBot v5 MatchComms `display` does **not** render (tested). Plugin polls `runtime/bot_chat.jsonl` every 0.1 s and calls `HUDBase_TA.Message_TA(PRI@0, Message@8, ChatChannel@24, bPreset@28, TimeStamp@32)` on the local HUD with the bot's PRI → normal chat line, bot name, team colour, `[m:ss]` |
| Quick chats | `msg` = game preset ID `Group<g>Message<m>` + `preset:true` (game localizes it). Table: `config/quickchat_table.json` (76 IDs, dumped with `lr_qc_dump`). Plugin call ok=1; on-screen **UNVERIFIED** (no screenshot of a bot quick chat yet) |
| Team chat | channel 1 of the other team is never shown to the human (like online) |
| Human chat → bots | Say_TA PRE hook → `runtime/human_chat.jsonl`; chat_brain tails it from the end of file (old chat ignored) |
| Brain | `meta_agent/chat_brain.py`, one per MetaBot, `tick(packet)` each packet, < 0.1 ms (tested) |
| Personalities (hidden, rolled in `roll_match.py`) | silent_grinder 25 %, wholesome_gg 20 %, passive_aggressive 20 %, what_a_save_spammer 20 %, tilted_2v2_teammate 10 %, full_toxic_text 5 % |
| Reactions | 21 events (kickoff, goals for/against, own goals, saves, demos both ways, open-net miss, whiff near net, kickoff goal, lead lost, replay of own goal, match end win/loss, replies to compliment/gg/toxic/sorry/other) × **3 unique reactions per personality** (user request), never the same twice in a row |
| Timing | 0.4–1.8 s reaction, 0.25 s spacing inside a burst, 3 messages within 2 s → 3 s cooldown (extra lines dropped) |
| Tilted teammate FF | 2v2 only, team down 2+ after 90 s elapsed → types "ff" (team) + `{"cmd":"ff_vote"}` → plugin `BotFfVote`: bot-only team → `Team_TA.Forfeit()`; human's team → no auto-forfeit. **UNVERIFIED live** |
| Tier 2 (local LLM) | `Tier2Adapter`: daemon thread, HTTP llama.cpp `/completion` on 127.0.0.1, only replays/demos/replies; `config/chat.json` `tier2.enabled=false`. Dataset schema `data/toxic_chat_training.jsonl` (6 examples). Nothing downloaded |

Heuristics (UNVERIFIED vs game stats): open-net miss = human touch within 1500 uu of the goal it attacks, no defender within 1800 uu, no goal in 2.5 s. `demolished_timeout > 0` = demolished (RLBot default is 0.0).

## 2. Other changes in 5C
- MetaBot idles on packets without a ball (was `IndexError` in `mux.views_from_packet` after match end); chat ticks before the mux so end-of-match "gg" is sent.
- Plugin MMR log lines rounded (`std::lround`; game shows 668, logs said 667).
- `scripts/cold_start.py` `start_server_detached()`: RLBotServer `23234` with `CREATE_NO_WINDOW` (no bot console windows), log `logs/rlbotserver.log`.
- Test aid: `data/chat_personality.flag` (one personality name) forces all bots' personality; gitignored, currently removed.

## 3. Tests
pytest 82 passed (24 chat_brain). C++ `mmr_test` all passed, `bridge_test` ok.

## 4. Open items
- Bot quick chat display on screen (one screenshot needed).
- Freeplay Tab must not start a Play Again queue (fix built 18:44) — UNVERIFIED live.
- Tilted 2v2 FF vote live test; 2v2 team-only bot chat live test.
- Queue cooldown after cancel (user report, no details).
- Profile: `data/player_profile.json` currently equals `backups/player_profile.pre5a.json`; any later test match changes it → restore from `backups/*.pre5a.*` before real use.
- Tier 2 recommendation (needs user approval before any download): llama.cpp Vulkan build (RX 6900 XT) + a ~0.5–1.5 B instruct GGUF at Q4 (e.g. Qwen2.5-0.5B/1.5B-Instruct), all on D:, server on 127.0.0.1:8080; replies are short, so latency is acceptable because Tier 2 only runs during replays/demos/replies.

## 5. Next: Phase 6 — Calibration (CLAUDE.md roadmap)
