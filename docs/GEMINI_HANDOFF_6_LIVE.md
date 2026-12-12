# Gemini handoff: Phase 6 live tuning (2026-12-08)

Commit `efcf486` on `master` (no git remote, nothing pushed). Tests: pytest 159 passed. No C++ change after the plugin DLL deployed this session (532480 bytes).

## Live checks done with the user at the PC
| Check | Result | Evidence |
|---|---|---|
| Red "THIS FEATURE HAS BEEN TEMPORARILY DISABLED" text on the Competitive screen | Removed. User confirmed on screen. | New PRE hook on `GFxData_OnlineMatch_TA.SetOnlineStatusError(str NewStatusError)` sets the string Count to 0. Log line: `unlock: SetOnlineStatusError cleared ('This feature has been temporarily disabled. Please try again later. ')` |
| Freeplay Tab does not start a queue | PASS | plugin.log: Park_P freeplay 16:02:38 to 16:03:09, no queue or StartMatchmaking line |
| Cancel and requeue | PASS (user) | CancelSearch flow in plugin.log |
| Human quick chat reaches the bot, bot quick chat shows in game | PASS | `chat: human -> bots` lines, `bot_chat ... ok=1` lines, user screenshot of the chat box |
| 1v1 bot step time at 120 Hz | PASS | 16:56 match: 14400 ticks, p50 0.100 ms, p95 0.130, max 0.284. 17:08 match: 33000 ticks, p50 0.105, p95 0.140, max 0.384. Target is under 1.5 ms. |
| Match end, MMR, promotion, post-match screen | PASS | 704 -> 756 (P2 Div II -> P3 Div II, promoted); 600 -> 656 (G3 Div III -> P1 Div III, promoted) |
| Live 2v2 (18:04, Farmstead, 3 MetaBots) | PASS (user: "everything works") | Per bot 22200 ticks: p50 0.116 ms, p95 0.155-0.162, max 0.41-0.56. Chat both ways. Bot team auto-forfeit (Team_TA.Forfeit ok=1). WIN 502 -> 547, G1 Div II -> G2 Div I promoted, back to menu. Not covered: tilted-teammate FF vote (not rolled); which auto-FF rule fired is not logged. |

## Problems found live and what was changed
1. **Bot paused mid-match** (16:03, archetype A17: Kilobyte P1 + Kamael). The cause was not proven because MetaBot kept no log then. The likely cause is that the GROUND child (Kamael, a v4 bot) went silent. Kamael is 4.44 ms per tick, the slowest bot in the pool, and runs as a chain of 4 Python processes through the v4 bridge.
   - `meta_agent/mux.py`: if the active child sends no input for 60 ticks (0.5 s), the car is driven by BASE, or by any child that still answers. A dead child's send error is ignored.
   - `meta_agent/meta_bot.py`: errors go to `runtime/meta_bot_errors.log`. `runtime/meta_stats.json` is written every 600 ticks (children alive, replies, stale events, fallback ticks, current driver). Child output goes to `runtime/child_logs/`.
   - User decision: **all v4 bots are banned from the mapping** (Kamael, Botimus Prime, Immortal, Nexto-EZ). Language check from the GitHub language API: every remaining bot ships as a single native exe (C++, Rust, C#, or packaged Python). The v4 bots are Python behind the v4 bridge.
2. **Bot joined about 20 s after map load** when Kamael was in the roster. With native bots only it joins in about 2 to 5 s.

## Rank calibration decisions (user)
All of these are in `scripts/propose_archetype_bots.py`; it regenerates `config/archetype_bots.json` and `docs/ARCHETYPE_BOT_PROPOSAL.md`.
- The user found that Kilobyte plays one sub-rank above its label (Kilobyte C3 feels like GC1). This is recorded in `config/human_checks.json`.
- **Shift applies only at P3 and higher.** An archetype at tier T uses Kilobyte `--skill T-1`. Other bots get +1 on their ladder rank only if that rank is P3 or higher. B1 to P2 have no shift. The old -1 "human feel" offset (from the Wisp report) is replaced by this.
- P2 archetypes use Kilobyte P2 alone. P3 archetypes use Kilobyte P2 plus Element (forced, so P3 differs from P2). Element is not tagged for 2v2, so P3 in 2v2 is Kilobyte P2 alone.
- Party Cannon V2 is rated one full rank lower (G2 -> S2) and is the GROUND bot in all Silver archetypes (A05 to A09), in 1v1 and 2v2. Bronze and Gold stay Kilobyte only.
- SSL vs SSL+: the ladder and the round robin disagree for Dice and Fury. The user decided that bots on the SSL+ ladder below are kept out of the archetypes. SSL archetypes A47 to A50 are Kilobyte GC3 plus GC3 bots (?, Ripple v1.1, LeBot+, SeerV6).

## SSL+ ladder (new, `config/ssl_plus_ladder.json`)
Above the SSL archetypes, the opponent follows the bot hierarchy, one bot per step. The 2v2 numbers come from the user. The 1v1 numbers were scaled by the GC3 -> SSL gap (1v1 58 vs 2v2 148, about 0.39), and the user approved them.

| Step | Bot | 1v1 | 2v2 |
|---|---|---|---|
| top of SSL (rolled like an archetype) | Fury | 1382 | 1965 |
| SSL+ start | Kilobyte SSL | 1409 | 2035 |
| | Megabyte | 1429 | 2085 |
| | Rain | 1448 | 2135 |
| | Kira | 1468 | 2185 |
| | Dice | 1487 | 2235 |
| | ChronosV2.1 | 1507 | 2285 |
| top | GalactusV2 | 1526+ | 2335+ |

In the SSL+ zone, `meta_agent/roll_match.py` picks the highest step at or below the player's MMR. In 2v2 the other bots take the next free steps. Not yet verified: 2v2 play of Kira, Dice, Chronos and Galactus (none are tagged for 2v2), and any live match at SSL+ MMR.

## Auto-forfeit for bot teams (new, `meta_agent/chat_brain.py`)
The bot sends the existing `ff_vote` command. The plugin forfeits a team with no human at once. On the human's team the bot only types "ff". Never in overtime or after the match ends.
- **Mercy rule (instant forfeit):** from 3:30 left, a lead of 6. From 2:00 left the needed lead drops by 1 goal every 30 s, to a minimum of 2: 6 down to 2:00, 5 from 1:59, 4 from 1:29, 3 from 0:59, 2 from 0:29.
- **Comeback rule:** from 2:00 left. The team's own rate is (goals + 2) / (minutes played + 1) goals per minute, capped at 4. If the team is down 4 or more and rate x minutes left < deficit - 2, it forfeits on the opponent's next goal. A goal by the bot's team cancels that; the next opponent goal checks again.
- Live: an older version fired at 0-3 with 3:17 left, which the user found too early, and on a 9-0 only at 2:00 left. The rules above are the user's corrections. The final version is not yet tested live.

## Other
- Hot reload (game keeps running): `scripts/hot_reload_plugin.ps1`. It runs through explorer.exe, outside the Claude app, so it uses the real BakkesMod config. It has not been used live yet.
- The user's 1v1 profile was set to 600 MMR for testing. Placements are 5/10 after the 17:08 match.

## Next
1. Log the 1v1 that is running now (A17, Kilobyte G3 + Party Cannon, started 17:30; it loaded before the shift and Party Cannon changes).
2. Live 2v2: speed of 4 MetaBots, chat, the tilted-teammate FF vote, the new auto-FF.
3. Release reset: restore `backups/player_profile.pre5a.json` and `backups/match_history.pre5a.jsonl`, delete the `data/*.flag` files, run all tests, update the 4 logs, write `docs/GEMINI_HANDOFF_FINAL.md`, and commit.

## 2v2 verification pass (2026-12-08, after the report above)
- Live 2v2: see the table row above. Both bots on the forfeiting team sent ff, so `Team_TA.Forfeit` was called twice (0.8 s apart). No harm seen in this match.
- Headless SSL+ 2v2 (`scripts/sim_2v2_check.py 60 sslplus`, RocketSim lockstep, 4 cars: Kira + Dice vs ChronosV2.1 + GalactusV2). Report: `logs/bench/sim_2v2/report.json`.

| Bot | Ticks | Timeouts | Child | p50 / p95 ms (lockstep) |
|---|---|---|---|---|
| Kira | 4 | 4 | crashed at once | - |
| Dice | 8082 | 0 | alive | 0.088 / 0.194 |
| ChronosV2.1 | 8082 | 0 | alive | 0.084 / 0.975 |
| GalactusV2 | 8082 | 0 | alive | 0.085 / 0.481 |

  Kira's own error: `InferUnit: Obs builder produced an obs that differs from the provided size (expected: 109, got: 167)` with 4 players. Its model is built for 1v1 only.
- Change: Kira's step in `config/ssl_plus_ladder.json` has `two_v_two: false`. `meta_agent/roll_match.py` skips it in 2v2, so a 2v2 player at 2185-2234 gets the step below (Rain). New test `test_kira_1v1_only`. `resolve_roster` now also accepts ladder IDs in `META_ARCHETYPE`. pytest 162 pass.
- Still not verified: a live match at SSL+ MMR; the tilted-teammate FF vote in live 2v2.

## Waiting for the user
Not started: the division-aware 1v1 percentile shift and the release reset.

## Division-aware 1v1 bot range (2026-12-08)
- Config: `config/bot_range_1v1.json` (`enabled: true`). It holds the 22 tier spans, the Div 1-4 windows (0-0.75, 0.28-0.85, 0.55-0.93, 0.80-1.00) and the clamp [0, 21.99]. `config/mmr_thresholds.json`, `config/ssl_plus_ladder.json` and 2v2 are unchanged.
- `meta_agent/roll_match.py`: the player's tier and division use the same rule as the plugin's `lr::PlainRank` (4 equal divisions; SSL counts as Div I). Below 1382 in 1v1 it samples `bot_skill` in the division window and rolls an archetype of tier `int(bot_skill)`. The opponent's MMR stays at the player's MMR +-25, so MMR payouts do not change. From 1382 the old logic runs (Fury zone, then the SSL+ ladder).
- Logged in `runtime/current_match.json` under `bot_range_1v1`: player_tier, player_division, bot_range, sampled_bot_skill, bot_tier.
- Side effect: Fury no longer rolls in 1v1 below 1382 (before, it could from 1342). The spec says GC1 to SSL rolls A47 to A50.
- The user's 1v1 is 738 (P2 Div IV), so the next 1v1 gets D2 bots (window 13.35-13.75).
- Tests: `meta_agent/tests/test_bot_range_1v1.py`. pytest 203 passed. Not yet played live.

## 1v1 ladder moved into GC2-SSL (2026-12-08, spec v2)
- 1v1 values are taken from `config/mmr_thresholds.json` (GC2 1224, GC3 1284, SSL 1342), not from the spec's rough numbers:

| Bot | 1v1 | 2v2 (unchanged) |
|---|---|---|
| Fury | 1224 (GC2 start) | 1965 |
| Kilobyte SSL | 1254 (GC2 midpoint) | 2035 |
| Megabyte | 1284 (GC3 start) | 2085 |
| Rain | 1313 (GC3 midpoint) | 2135 |
| Kira | 1342 (SSL start) | 1v1 only |
| Dice | 1372 | 2235 |
| ChronosV2.1 | 1402 | 2285 |
| GalactusV2 | 1432+ | 2335+ |

- The 1v1 shift now ends at 1224. From 1254 the ladder picks the highest step at or below the player's MMR, as before.
- Fury zone (1224-1253, shift on): Fury or one of the SSL archetypes A47-A50. These are the same 5 entries the old roll gave at 1382. A plain nearest-MMR roll at 1224 would give GC1/GC2 bots, weaker than what GC1 Div IV now gets. The opponent's MMR here is the player's MMR +-25.
- With `enabled: false` the old 1v1 roll runs (nearest 5 archetypes + Fury, ladder from 1254).
- Labels changed from "SSL+ Kira" to "SSL Kira" (user: "ssl+ bots should be ssl"). The post-match rank of a ladder bot follows its step MMR: Fury and Kilobyte SSL show GC2, Megabyte and Rain GC3, Kira and up SSL.
- pytest 208 passed. Not played live.

## Proxy lock-down (2026-12-09)
The three bugs from the 1545 MMR GalactusV2 loss are fixed and covered by tests. While auditing the applied patch, one more bug turned up: `copy.deepcopy` cannot copy rlbot_flatbuffers objects, so the agent_id patch silently fell back to the unpatched config with `meta/ranked`. It now copies through pack/unpack. Headless lockstep also had a one-tick lag; it now uses the same same-tick exchange as live play.

- **Mux.** Ball prediction is sent before each packet. Each tick waits a bounded time for the same-tick answer: 5 ms, or 20 ms until the first answer arrives. The observation delay delays the prediction together with its packet. Controls pass through untouched when Throttle is a no-op. When there is a single child, no delay, no throttle and no quirks, Router, ObsDelayBuffer and Throttle are skipped entirely. That covers every SSL ladder step and the C1+ single-child archetypes.
- **Router.** Rules run in the bot's own attacking frame. Triggers are DEFENSE, AERIAL (including side walls; the bot must be closer to the ball than the nearest opponent), GROUND (possession, enter 320 uu / exit 460 uu) and KICKOFF. Each archetype has its own priority order, thresholds, hysteresis and kickoff role. Airborne Lock is kept. Leaving a kickoff waits a full hysteresis. The default role is BASE.
- **Playstyle families.** Seven families: aggressive_ballchaser, flick_dribble, aerial_mechanical, counter_attacker, shadow_defender, demo_disruptor and balanced_allrounder.
  - Each family sets the router block, preferred specialist roles (the bots stay the same, level-matched ones) and quirks.
  - C1 through SSL use obs_delay 0. B1 through D3 keep their delays.
  - Quirks (boost_conservation, aggression_boost_bias) only touch the boost button, only with wheels down. They need the launcher toggle `style_quirks` (default off), and they never apply at GC1 and above or on the ladder.
- **Rolls.** 1v1 does not roll the previous match's archetype again while another one is available; ladder steps are exempt. 2v2 never duplicates an archetype.
- **Verification** (RocketSim, 300 s):
  - L08 vs raw GalactusV2: 1–1 in matches and 10–10 in goals. 0 timeouts, full same-tick, MetaBot overhead p95 0.16 ms.
  - C3 A38 counter_attacker beat A39 aerial_mechanical 8–1 and 8–2, with clearly different role mixes and overhead p95 ≤ 0.53 ms.
- **Open questions.** The C3 strength gap needs a calibration decision. G2–P2 archetypes are a single Kilobyte, so they only differ when quirks are on.
