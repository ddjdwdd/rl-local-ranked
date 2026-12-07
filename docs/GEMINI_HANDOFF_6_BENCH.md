# Gemini handoff — Phase 6, bot bench done (2026-12-07 night)

Repo: `D:\ranked mode\rl-local-ranked`. Previous handoff: `GEMINI_HANDOFF_5C.md` (commit `a71c7d2`).
Rules (user): never guess, mark UNVERIFIED; everything on D:; never touch live PsyNet / never run the real StartMatchmaking; no downloads without asking; no keystrokes to the game; Epic ID/login args never printed or saved; only patch parameterless functions with `04 0B`; register hooks at plugin load; binary-mode CRLF edits of LocalRankedPlugin.cpp.

## 1. Result
`docs/BOT_HIERARCHY.md` (regenerate: `python scripts/make_hierarchy.py`). 58 bots ranked, 17 broken / not running in the sim; 408 ladder + 135 head-to-head matches.
Top group (everyone vs everyone, best of 3): Galactus 9-0, Chronos 8-1, Dice 6-3, Kira 6-3, Rain 5-4, Megabyte 4-5, Kilobyte SSL 3-6, Ripple 1.1 2-7, Fury 2-7, "?" 0-9.

**Limits of the ranks (important):**
- Relative to Kilobyte `--skill` labels (its maker calls them estimates), measured in RocketSim, not against humans.
- User (C2) reports: Wisp v2 plays like high C3 (ladder GC1 Div IV); clearly loses to Kilobyte C3; saw RocketHost "Titan" beat Galactus by mercy (`config/human_checks.json`).
- Best of 3 only rechecks LOSSES: one lucky win can inflate (Fury "SSL+" lost 0-3 to Kilobyte SSL in the head-to-head). Prefer head-to-head over the SSL+ label.
- Real-game spot checks (1x): TensorBot, Nexto, Noob Black vs S2, Megabyte vs SSL, Chronos vs Megabyte agreed with the sim in strength (single matches).

## 2. Ladder rules (user's)
Climb Kilobyte B1..SSL. Win by 1-2: +1 level, 3-4: +2, 5-6: +3, lead 7 (mercy, match stops): +4. A loss after a jump backtracks over skipped levels (+1 each). The lowest lost level is played best of 3; middle margin counts; 2 of 3 wins = beaten, climb on. Rank from that margin: -1 = that tier Div II, -2 = that tier Div I, -3/-4 = Div IV of last beaten, -5 = Div II of last beaten, -6/-7 = Div I of last beaten. SSL has no divisions. Beat SSL = "SSL+". (1 vs 2 goal split and -7 are Claude's reading.)

## 3. Tools
| Script | Use |
|---|---|
| `scripts/sim_match.py` | headless 1v1: RocketSim 2.2.1 + real v5 bot processes in LOCKSTEP (no missed ticks); real FieldInfo/MatchConfig captured in `config/sim/`; meshes `D:\ranked mode\rocketsim_meshes` |
| `scripts/sim_run_all.py` (`.bat`) | time all bots, then ladder; refuses admin rights; resumable; `data/bench_stop.flag` |
| `scripts/sim_ladder.py`, `sim_round_robin.py`, `live_log.bat` | ladder, top-group round robin, live console view |
| `scripts/bench_ladder.py`, `spot_check.py`, `play_vs.py` | rules + real-game ladder; replay chosen matches / bot-vs-bot in the game; human vs bot (unranked) |
| `scripts/gen_v4_bots.py`, `v4bridge.py`, `patch_v4_bridge.py` | RLBot v4 bots via EvilRLBot bridge |

Outside the repo: `vendor\EvilRLBot` (@0d239b7, MIT) + `vendor\RLBotPack` (@0033a98), Python 3.11 `python311_pkg`, venv `vendor\EvilRLBot\.venv-v4-311`.

## 4. Bugs found and fixed
- EvilRLBot bridge: v4 ball prediction is 360 slots @60 Hz, v5 sends 720 @120 Hz; v4 bots saw half as far ahead. Patched copy (re-apply with `scripts/patch_v4_bridge.py` after any re-clone).
- `%LOCALAPPDATA%\RLBot5` is a link only as seen from inside the Claude desktop app; a normal session sees an empty folder. `cold_start.py` now uses `D:\ranked mode\RLBot5_data\bin\RLBotServer.exe` (**cold start not re-tested**).
- Never kill `conhost.exe` under RLBotServer (all later bots fail 0xC0000142).
- Real game at >1x can send only 120 packets/s (bots miss ticks); the live harness now falls back to 1x.
- Plugin: Play-click guard 5 s -> 1 s ("queue cooldown after cancel"); tilted-teammate FF uses the game clock; **both not re-verified live**.

## 5. Security event
Defender quarantined `botpack\PhoenixCS\...\Phoenix.exe` (Trojan:Win32/Pomal!rfn) after it ran for up to ~19 s. No persistence found; folder + quick scans clean. False positive or not: UNVERIFIED. Phoenix is excluded from the bench. The user then asked for a Defender exclusion on `D:\ranked mode` (added; **Claude recommended removing it now**: `Remove-MpPreference -ExclusionPath "D:\ranked mode"` as admin) and ran Claude as admin (restart normally).

## 6. Open (rest of Phase 6)
1. Rebuild `config/archetype_bots.json` from measured ranks — **show the user the table before applying**; then check switching, step latency, 2v2.
2. Load every arena in `config/arenas.json` once in game (files all exist; set `verified_in_game` only then).
3. MMR model: ±9 equal match, 12 MMR demotion buffer verified; open question: placements from 600 cannot land above ~D1 however strong the player.
4. Live re-checks: Tab in freeplay must not queue; cancel then Play works on first click; FF vote at game clock; fixed launcher cold start.
5. Release: restore `backups/*.pre5a.*` (600 MMR, 0/10), remove `.flag` files, cold start via launcher, tests, 4 logs, final handoff.
No local LLM (user decision: no small AI model).
