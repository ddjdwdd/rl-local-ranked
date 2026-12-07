# Gemini handoff — Phase 5B done (2026-12-07), next: 5C

Repo: `D:\ranked mode\rl-local-ranked` — last commits `0c1086d` (5B post-match) + `5851192` (docs sync).
Rules (user): never guess, mark UNVERIFIED; everything on D:; never touch live PsyNet / never run the real StartMatchmaking; no downloads or llama.cpp/GGUF without asking; Claude does not send keystrokes to the game; Epic ID/login args never printed or saved.

## 1. 5B — what works (all verified live by the user, screenshots in `logs/screenshots/phase5b_*`)
| Feature | How (plugin `plugin/LocalRankedPlugin.cpp`) |
|---|---|
| Online-style pause menu in local ranked (no Restart / Change Mode); freeplay menu untouched | `GFxDataStore_X.SetBoolValue(GameEvent,0,bOnline,1)` on InitGFx / OpenMidgameMenu |
| Queue: tile click → SEARCHING (4–15 s roll, est. 15 s, top bar everywhere) → JOINING status lines → 3-beep countdown → loading screen → match; CANCEL works | `GFxData_OnlineMatchStatus_TA.SetSearching/SetSearchState/SetStatus`, `OnCountdownStarted`, `GFxData_Matchmaking_TA.CancelSearch` patched to return while queued |
| Loading screens | own launcher `scripts/start_rl.py` (RLBotServer hard-codes `-nomovie`), match configs `launcher = "NoLaunch"` |
| Offline Quick Chat + Text Chat; every human message → `runtime/human_chat.jsonl` | `GFxHUD_TA.CanOpenChatByFilter` NetMode const 00→FF; PRE hook `PlayerController_TA.Say_TA` |
| Forfeit (native vote, 3:30 rule) + test helper `lr_ff [team]` = `Team_TA.Forfeit()` | match end falls back to the non-forfeiting team if MatchWinner is unset |
| PLAY AGAIN on ranked post-match → fake queue (banner hides like online, no "feature disabled") | `GFxData_MenuTree_TA.StartMatchmaking` (no params) patched to return during the ranked post-match; its PRE hook starts the fake queue |
| No offline auto-restart after 60 s; instead main menu + "CONNECTION LOST / Match has concluded." `?` box (= online) | `GameEvent_TA.Finished.OnGameStateTimeLapsed` patched to return; own FinishTime (60 s) timer → `GFxShell_TA.HandleConnectionError(4,"",msg)` + disconnect; skipped in freeplay |
| Plugin reload during a ranked match → kicked to menu with red "KICKED – Plugin reloading" box | `GFxShell_TA.AlertError(msg, title, GFxModal_Error_TA)` on every live GFxShell_TA |

## 2. Hard-won gotchas
- **Never patch `GFxData_Matchmaking_TA.StartMatchmaking`** (optional params): the VM reads byte 0 as a default-param token → `appError: Unknown code token 04` → game crash (18:34). Only patch functions without parameters with `04 0B`.
- `GFxData_Matchmaking_TA.SetError("")` opens an EMPTY error box — don't use it to clear text.
- Hooks registered from inside another hook's callback did not fire → register at plugin load.
- `GFxData_ErrorModals_TA` has no live instance (only Default__) → can't show ErrorType objects (e.g. `Errors_TA.MatchHasConcluded`) through it.
- RL's own crash reporter uploads dumps to Psyonix (game behaviour).

## 3. Open / small items
- Play Again disarm when entering freeplay (fix built 18:44, Tab in freeplay must not queue) — **UNVERIFIED** live.
- "Queue cooldown after cancel" (user report) — details not yet given, UNVERIFIED what it is.
- Plugin log lines truncate MMR (667) while the game rounds (668) — cosmetic, make logs round.
- Loading-screen game-mode label, Play-tile banner, centered SEARCHING panel — not checked.
- Chat censoring toggle → future launcher setting (user idea).
- Test profile must be restored to 600 MMR / 0 placements (`backups/player_profile.pre5a.json`, `backups/match_history.pre5a.jsonl`) before real use.

## 4. Next: 5C — contextual + toxic AI chat (spec in CLAUDE.md "5C")
1. **Bot chat must appear in RL's real chat box** (quick chats + custom/toxic text, 2v2 team-only). Order: test RLBot v5 MatchComms (`display`, `team_only`) live first (UNVERIFIED that it reaches the chat box); else push through the game's own chat path from the plugin (human side already found: `PlayerController_TA.Say_TA(Message@0, ChatChannel@16, Recipient@24, bPreset@96)`; bot-side/receive path UNVERIFIED); overlay last resort.
2. `meta_agent/chat_brain.py`: hidden personality per bot rolled into `runtime/current_match.json` — silent_grinder 25 %, wholesome_gg 20 %, passive_aggressive 20 %, what_a_save_spammer 20 %, tilted_2v2_teammate 10 %, full_toxic_text 5 %.
3. Tier 1 (always on, <0.1 ms, never blocks the 120 Hz loop): event + tilt state machine (goals, whiffs, open-net misses, own goals, saves, demos, kickoff goals, score swings, human chat from `runtime/human_chat.jsonl`); human-like timing (0.4–1.8 s delay, 0.25 s spam spacing, 3 s cooldown).
4. Tier 2 (optional toggle): async local LLM only during replays/demos/replies — **wire adapter + toggle + `data/toxic_chat_training.jsonl` schema only; ask before any llama.cpp/model download.**
5. pytest + C++ tests, live screenshots, 4 logs, commit 5C, Phase 5 summary + next Gemini handoff.
