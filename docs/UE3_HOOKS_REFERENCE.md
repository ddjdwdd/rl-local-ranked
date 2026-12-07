# UE3 hooks reference (Phase 2) — Rocket League 64-bit Epic build, BakkesMod 229

**Status: names + owner classes VERIFIED by BakkesMod itself; parameter/return signatures NOT verified.**

## How things were verified
- Plugin `plugin/LocalRankedPlugin.cpp` (C++20, MSVC, x64) is loaded inside the live `-rlbot` RocketLeague.exe via BakkesMod (`bakkesmod.dll` present in the process).
- `lr_dump_names` walks `GameWrapper::GetFNameByIndex` over the whole FName table: **135,566 names** in this build (`logs/ue3/fnames_all.txt`, 134,278 lines kept).
- Existence test: `GameWrapper::HookEvent("Function <Package>.<Class>.<Func>")` makes BakkesMod print `ERROR: ... not found` for functions that do not exist. 33,394 candidate paths (59 classes x 566 function names taken from the name table, `data/probe.txt`) were registered; **33,295 reported not found, 99 did not** (`logs/ue3/verified_functions.txt`). Inference: no error = function exists. Only class x name combinations from my candidate list were tested, so this list is a lower bound, not the full set.
- Runtime firing: every verified path stays hooked (PRE) and each call is appended to `logs/ue3/hooks.log` (`GameWrapper::HookEvent` gives only the event name; no params).
- Notes: `GetFNameIndexByString` is NOT a reliable existence check (a made-up name returned index 96).

## Classes you listed
| Class | Result |
|---|---|
| `GFxData_Playlist_TA` | exists (FName 82524); verified functions below |
| `GFxData_Matchmaking_TA` | exists (FName 82477); verified functions below |
| `OnlineGameSkill_TA` | exists (FName 89820); verified functions below |
| `GFxData_PlayerSkill_TA` | **not in this build's name table** (0 matches) |
| `SkillRatingChange` | **not in the name table** under that spelling |

## Verified functions (exist; accepted by BakkesMod)

### `TAGame.GFxData_Matchmaking_TA`
`CancelSearch`, `CancelSearchOnError`, `GetAccessiblePlaylists`, `GetAntiCheatErrorForPlaylists`, `GetCompetitivePartyRestrictionError`, `GetEstimatedQueueTimeSeconds`, `HandleGetPlaylistPopulations`, `HandleMatchmakingSaveLoaded`, `HandleRankedConfigChanged`, `InitPlaylists`, `SetMatchmakingViewTab`, `SetPlaylistSelection`, `SetPlaylistSelectionByPlaylistID`, `SetViewingMatchmaking`, `StartMatchmaking`, `UpdateSeasonTimeRemaining`

### `TAGame.GFxData_MenuTreeNode_Playlist_TA`
`GetCurrentPlaylistEndTime`

### `TAGame.GFxData_Party_TA`
`SetSearchingStatus`

### `TAGame.GFxData_Playlist_TA`
`GetOnlineGameSkill`, `HandleMenuTreePlaylistManagerChanged`, `HandleRankedConfig`, `HandleSkillUpdateOnGameJoin`, `SetDefaultPlaylistImage`, `SetPlaylist`, `UpdatePlaylistTimeWindow`, `UpdateSkillData`

### `TAGame.GFxData_SeasonMode_TA`
`CreateSeason`

### `TAGame.GFxData_SeasonReward_TA`
`HandleSkillObjectInjected`

### `TAGame.GFxData_Season_TA`
`SetSeason`, `UpdateSeasonWeeks`

### `TAGame.GFxShell_TA`
`InitPlaylistSkills`, `OnPlaylistsUpdated`, `OnRankedReconnect`, `ShowRankedReconnectModal`

### `TAGame.GameEvent_Soccar_TA`
`EventMatchEnded`, `HandlePlayerSkillUpdated`, `OnMatchEnded`, `ShowSeasonIntroScene`

### `TAGame.GameEvent_Team_TA`
`InitBotSkill`

### `TAGame.GameInfo_Soccar_TA`
`QueueShutdown`

### `TAGame.LocalPlayer_TA`
`UpdateRankedReconnect`

### `ProjectX.MatchmakingMetrics_X`
`SendReservationRetrySuccess`

### `TAGame.MatchmakingViewFilter_Casual_TA`
`GetAccessiblePlaylists`

### `TAGame.MatchmakingViewFilter_DebugMicroEvent_TA`
`GetAccessiblePlaylists`

### `TAGame.MatchmakingViewFilter_MenuTree_TA`
`GetAccessiblePlaylists`

### `TAGame.MatchmakingViewFilter_MicroEvent_TA`
`GetAccessiblePlaylists`

### `TAGame.MatchmakingViewFilter_RankedSports_TA`
`GetAccessiblePlaylists`

### `TAGame.MatchmakingViewFilter_Ranked_TA`
`GetAccessiblePlaylists`

### `TAGame.MatchmakingViewFilter_UnrankedSports_TA`
`GetAccessiblePlaylists`

### `TAGame.MatchmakingViewFilter_Unranked_TA`
`GetAccessiblePlaylists`

### `TAGame.MatchmakingViewFilters_TA`
`GetAccessiblePlaylists`

### `ProjectX.OnlineGamePlaylists_X`
`EventPlaylistsChanged`, `GetAccessiblePlaylists`, `GetLocalizedPlaylistIDCategory`, `GetLocalizedPlaylistIDCategoryForMatchHistory`, `GetOnlineFreeplayPlaylist`, `GetPlaylistByID`, `GetPlaylistByName`, `GetPlaylistFriendlyName`, `GetRankedPlaylistIDs`, `HandlePlaylistsChanged`

### `ProjectX.OnlineGameSettings_X`
`GetPlaylist`

### `TAGame.OnlineGameSkill_TA`
`EventPlayerSkillUpdated`, `HandleActivePlaylistsUpdated`, `HandleSkillsUpdateFailed`, `HandleSkillsUpdated`

### `ProjectX.OnlineGameSkill_X`
`CreateSyncPlayerSkillRPC`, `EventSkillSynced`, `GetConservativeMMR`, `GetHighestSkillTier`, `GetMMR`, `GetPlayerConservativeMMR`, `GetPlayerMMR`, `GetPlayerRating`, `GetPlayerSeasonRewardProgress`, `GetPlaylistSkillCache`, `GetSkillPlaylistID`, `GetUpdatedPlayerRating`, `HandleSkillsUpdateFailed`, `HandleSkillsUpdated`, `HandleSyncedPlayerSkill`, `OnSkillSynced`, `SetPlayerSeasonReward`, `SyncPartyMembersSkills`, `SyncPlayerSkill`

### `ProjectX.OnlinePlayerAuthentication_X`
`EventLoginResult`, `EventOnMMRRefunded`

### `ProjectX.OnlinePlayerStorageQueue_X`
`QueueBatch`, `QueueObject`, `UpdateQueuedObject`

### `TAGame.PRI_TA`
`EventSkillTierChanged`, `GetPlaylist`, `OnSkillTierChanged`

### `ProjectX.RankedConfig_X`
`GetSeasonTimeRemaining`

### `TAGame.RankedReconnectSave_TA`
`SetRankedReconnect`

### `TAGame.SkillDecaySystem_TA`
`GetPlaylistSkillData`, `HandleViewingMatchmaking`, `InitSkillDecaySystem`, `SetPlaylistSkillSaveData`

## Observed firing (live, this session, offline `-rlbot` instance)
First-seen time is local clock; counts are totals up to now.
| Function | Count | First seen | Triggered by (what I did / user did) |
|---|---|---|---|
| `TAGame.GameEvent_Soccar_TA.OnMatchEnded` | 1 | 11:53:54.646 | same forced end |
| `ProjectX.OnlineGamePlaylists_X.GetPlaylistByID` | 423 | 11:53:54.646 | post-match screen polling (423 calls) |
| `TAGame.GameEvent_Soccar_TA.EventMatchEnded` | 1 | 11:53:54.646 | RLBot stop_match (forced end of a Psyonix match) — NOT a natural full-time end |
| `ProjectX.OnlineGameSkill_X.GetPlayerSeasonRewardProgress` | 3 | 11:53:54.663 | menu navigation (not isolated) |
| `ProjectX.OnlineGameSkill_X.GetHighestSkillTier` | 3 | 11:53:54.663 | menu navigation (not isolated) |
| `ProjectX.RankedConfig_X.GetSeasonTimeRemaining` | 17 | 11:54:46.185 | menu/HUD refresh |
| `ProjectX.OnlineGameSkill_X.GetPlaylistSkillCache` | 3 | 11:54:46.185 | opening the Competitive screen |
| `ProjectX.OnlineGameSkill_X.GetSkillPlaylistID` | 11 | 11:54:46.185 | opening the Competitive screen |
| `ProjectX.OnlineGamePlaylists_X.GetOnlineFreeplayPlaylist` | 2 | 11:54:46.186 | menu navigation (not isolated) |
| `ProjectX.OnlineGamePlaylists_X.GetPlaylistByName` | 5 | 11:54:46.186 | menu navigation (not isolated) |
| `TAGame.GFxData_Matchmaking_TA.SetMatchmakingViewTab` | 1 | 11:54:48.469 | opening Play > Competitive |
| `TAGame.GameEvent_Team_TA.InitBotSkill` | 1 | 11:55:16.833 | menu navigation (not isolated) |
| `ProjectX.OnlineGameSettings_X.GetPlaylist` | 1 | 11:55:16.833 | menu navigation (not isolated) |
| `TAGame.GFxData_Season_TA.SetSeason` | 1 | 11:55:16.896 | menu navigation (not isolated) |
| `TAGame.GFxData_Season_TA.UpdateSeasonWeeks` | 1 | 11:55:16.896 | menu navigation (not isolated) |
| `TAGame.PRI_TA.GetPlaylist` | 1 | 11:55:16.918 | menu navigation (not isolated) |
| `ProjectX.OnlinePlayerAuthentication_X.EventLoginResult` | 1 | 11:56:01.810 | login result event (offline session) |

`TAGame.GameEvent_Soccar_TA.ShowSeasonIntroScene` fired 49707 times (continuous; ignore/unhook for logging).

## Key findings for Phase 3
- In this offline `-rlbot` instance **every Competitive playlist tile is UNAVAILABLE** ("This feature has been temporarily disabled"), 0 players online, season level shows UNRANKED (screenshot supplied by the user). `SetPlaylistSelection`/`StartMatchmaking`/`SetPlaylistSelectionByPlaylistID` did NOT fire because the tiles cannot be clicked. To unlock them Phase 3 must change the availability data these gate on; candidates (existing, unverified as the gate): `GFxData_Matchmaking_TA.GetAccessiblePlaylists`, `OnlineGamePlaylists_X.GetAccessiblePlaylists`, `MatchmakingViewFilter_*_TA.GetAccessiblePlaylists`, `GFxData_Playlist_TA.HandleRankedConfig`, `OnlineGamePlaylists_X.GetRankedPlaylistIDs`.
- Skill/rank data accessors that exist: `OnlineGameSkill_X.GetMMR/GetPlayerMMR/GetPlayerRating/GetUpdatedPlayerRating/GetHighestSkillTier/GetPlayerSeasonRewardProgress`; update path: `OnlineGameSkill_TA.HandleSkillsUpdated`, `EventPlayerSkillUpdated`, `GameEvent_Soccar_TA.HandlePlayerSkillUpdated`.
- Bare names present in the FName table but NOT yet mapped to an owner class (so no verified full path): `EventRankedUp`, `DivisionUp`, `DivisionDown`, `EventSkillTierChanged`, `EventPlaylistSkillChanged`, `HandleSkillSynced`, `CanShowRankInfoForPlaylist`, `CalcDivision`, `GetPlaylistSkillData`, `CompetitiveDivisions`. Next step: widen the class list for these.

## NOT verified (honest list)
- Parameter and return struct layouts of every function (HookEvent gives no params; the typed `HookEventWithCaller` templates only cover Actor/Car/Ball/PRI/Server/PlayerController wrappers).
- Whether each existing function is a script (`ProcessEvent`) call at runtime; only those listed under "Observed firing" are proven to fire.
- Scoreboard function names, natural `EventMatchEnded` at full time, post-match skill screen, matchmaking attempt (impossible offline: tiles disabled).

## Phase 3 additions (2026-12-06) — verified live on RocketLeague.exe 1.0.10897.0 (PE timestamp 0x6ae62eea)
**Engine layout (byte offsets, verified by memory inspection; build-specific, re-verify after any game update):**
- GNames `TArray<FNameEntry*>` header at `exe+0x2476938` {Data@0, Num@8}; entry: Index@+8, UTF-16 name @+0x18 (BakkesMod `GetFNameByIndex` used for strings).
- GObjects `TArray<UObject*>` header at `exe+0x2476980` {Data, Num}.
- UObject: vtbl@0, ObjectInternalInteger@0x38, Outer@0x40, Name FName@0x48 {index,number}, Class@0x50, Archetype@0x58. `ProcessEvent` = vtable slot 67 (BakkesMod's detour sits there).
- UField.Next@0x60; UStruct: SuperField@0x80, Children@0x88, PropertySize@0x90; UFunction script ptr@0x98, script length@0xA0.
- UProperty: ArrayDim@0x70, ElementSize@0x74, PropertyFlags@0x78 (Parm 0x80, Out 0x100, Return 0x400, Optional 0x10), Offset@0x98, type info@0xC8 (bool bit mask / array inner / object class / struct).
- Tools: `scripts/rlmem.py`, `ue3_inst.py`, `ue3_refs.py`, `ue3_dump.py` (full signatures -> `docs/UE3_SIGNATURES_GENERATED.md`, 876 functions in 2.8 s). In-process equivalents are in `plugin/LocalRankedPlugin.cpp` (`UeInit`, `FindClass`, `PropOffset`).

**Verified signatures:** `GFxData_Matchmaking_TA.StartMatchmaking(int ForcedPlaylistID [opt]) -> bool@4` (frame 112); `GameEvent_Soccar_TA.EventMatchEnded(GameEvent_Soccar_TA* GameEvent@0)`; `GFxData_Matchmaking_TA.GetAccessiblePlaylists() -> Array<name>`; `MenuTreeNode_Playlist_TA.HandleActivePlaylistUpdated(struct ActivePlaylistInfo@0)` with `ActivePlaylistInfo` (size 48): NodeID name@0, Playlist int@8, Type byte@12, StartTime qword@16, EndTime qword@24, DisparitySettings struct@32, bCompetitive bool@44; `MenuTreeNode_Playlist_TA.HandleFirstTimeClicked -> bool@0`; `HandlePrivilegeCheck(PrivilegeCheck_X*@0)`; `GFxData_MenuTreeNode_Playlist_TA.SetEnabled(bool@0)`; `GFxData_MenuTreeNode_TA.SetBanner(byte type@0, str title@8, str body@24)`; `GFxShell_TA.InitPlaylistSkills(GFxShell_TA*@0, DownloadedPlaylistsData_X*@8, SyncedSkillData_X*@16)`; `OnlineGamePlaylists_X.GetPlaylistByID(int@0) -> GameSettingPlaylist_X*@8`. Full list: `docs/UE3_SIGNATURES_GENERATED.md`.
**`GFxData_Playlist_TA` rows** (members, offsets from class chain at runtime): Id, KeyName, bRanked, bEnabled, bRestricted, bSelected, TeamSize, SkillTier, SkillDivision, SkillMMR, SkillMatchesPlayed, PrevSkillTier, PrevSkillDivision ... (use for rank rendering in Phase 4).
**Playlist ids:** 10 = `RankedSoloDuel`, 11 = `RankedTeamDoubles`, 13 = RankedStandard, 61 = RankedQuads (GameSettingPlaylist_TA objects exist in memory offline).

**Why the competitive tiles are UNAVAILABLE offline (verified chain):**
1. Server playlist data never arrives -> node `PlaylistId = -1`, no `GFxData_Playlist_TA` rows (`GFxShell_TA.InitPlaylistSkills` was never run with data).
2. `MenuTreeNode_Playlist_TA.UpdateLock` then calls `GFxData_MenuTreeNode_Playlist_TA.SetEnabled(false)` and `SetBanner(Unavailable)`.
3. On click, `OnClicked -> HandleFirstTimeClicked` (always "first time" offline) -> `OnlineGamePrivileges_X.TryToPlayOnlineWithAntiCheat` -> `HandlePrivilegeCheck`; `PrivilegeCheck_X.bHasRestriction = true` offline, so the real `SetPlaylistSelection`/`StartMatchmaking` are never reached (verified: neither fired on repeated clicks).

**Unlock implemented (plugin `lr_unlock`):** run `InitPlaylistSkills` to create the 64 rows; on `OnGFxNodeSet` bind `PlaylistId` 10/11 for `OnesCompetitive`/`TwosCompetitive`; override `SetEnabled`->true and `SetBanner`->type 0 for those two nodes; a `HandleFirstTimeClicked`->false override is registered but was never observed changing a value (no log line), so it is NOT shown to be required; the click path that worked goes through `HandlePrivilegeCheck`. **Play:** the `HandlePrivilegeCheck` hook launches the local match (real `StartMatchmaking` is NOT called; no PsyNet queue request is made). Observed: external TCP connections 6 before / 5 after the click, no new remote address (not a proof of zero traffic, only that no new connection appeared).
**Crash note:** writing `MenuTreeNode_Playlist_TA.Playlist` directly before `UpdateSecondaryTitle` caused an access violation in RocketLeague.exe (fault offset 0x2d2945, a string-copy routine); do not write that field.

## Phase 4 findings (2026-12-06) — PARTIAL
- **2v2 verified:** `TwosCompetitive` OnClicked (triggered through ProcessEvent because the game ignores synthetic mouse events) -> `PLAY` hook -> roller rolled 1 teammate (P3 765) + 2 opponents (D1 813, P3 780) around local 2v2 MMR 835 on Deadeye Canyon -> bridge -> live 2v2 match with 3 MetaBots (15 child processes); screenshot `logs/screenshots/phase4_2v2_live.png` shows teammate DUSKRESETJR (blue) and opponents CINDERSAGE07, GALE.SHOT42. A physical mouse click on the 2v2 tile was NOT tested.
- **Skill data path (verified):** `GFxData_Playlist_TA.UpdateSkillData` calls `OnlineGameSkill_X.GetUpdatedPlayerRating(PlayerID@0 [UniqueNetId, 72 bytes], int Playlist@72) -> UpdatedPlayerSkillRating@80` (132 bytes). Layout: Mu@0 Sigma@4 Tier@8 Division@12 MatchesPlayed@16 PlacementMatchesPlayed@20 WinStreak@24 MMR@28 Playlist@32 PlayerID@40 PrevMu@112 PrevSigma@116 PrevTier@120 PrevDivision@124 PrevMMR@128. `GetPlayerRating` returns the same layout truncated at 112 (`PlayerSkillRating`). `UniqueNetId`: Uid qword@0, EpicAccountId FString@48, Platform byte@64. Offline the getter returns all zeros for the local player (`plat=11`), and the row ends with `bPlayerSkillsUpdated=True`, tier 0.
- **NOT working:** writing the getter's return value in a POST hook (`lr_spoof`) did not change the row (SkillTier/SkillMMR stayed 0) and the tiles still show the native default "600"/UNRANKED. Direct row-field writes would likely not notify Flash. `PlaylistSkillCache_X.Players` arrays are empty (Data null, Max 0), so injecting there needs the engine allocator (not attempted).
- **Not done:** tile rank rendering, scoreboard MMR spoofing, resolving/hooking `EventRankedUp`/`DivisionUp`/`CalcDivision`, natural full-time `EventMatchEnded` -> MMR update -> native promotion screen, archetype reveal toast, end-to-end screenshots.

## Phase 4 update (2026-12-06, later session) — tile rating + natural match end WORK; native promotion screen NOT observed
- **Root cause of the earlier failure (verified from bytecode):** a POST-hook write to a script function's return value cannot reach the caller (the value was already copied). The rating lives in `PlaylistSkillCache_X.Players`; `OnlineGameSkill_X.CacheSkill(Rating@0, Playlist@136)` -> `GetPlaylistSkillCache` -> `PlaylistSkillCache_X.CacheSkill` -> `GetPlayerIndex(GetUniqueNetIDWithoutSplitscreenID(PlayerID))` -> append/replace in `Players`, then fires `EventPlaylistSkillChanged`. Calling `CacheSkill` through ProcessEvent with a synthesized `UpdatedPlayerSkillRating` (PlayerID at +40 = the local UniqueNetId captured from the game's own getter call) fills the cache with the game's own allocator. **Pitfall (verified):** the captured UniqueNetId's `EpicAccountId` FString buffer is freed after the original call; the copy passed to CacheSkill must point at our own persistent wide-string buffer (`epic_w_`), otherwise the stored ID is garbage and `GetPlayerIndex` never matches (entries pile up, rows stay 0).
- `GFxData_Playlist_TA.UpdateSkillData` skips when `bPlayerSkillsUpdated` is set: clear that bool bit before calling it (done in `UpdateRowSkill`).
- **Verified by memory read (`scripts/rows_dump.py`):** rows Id 10/11 now hold SkillTier/Division/MMR/PlacementMatchesPlayed/Prev* from the local profile (e.g. 1v1 mmr 1120 -> tier 18 div 1; tier numbering `tier+1` is still an ASSUMPTION, not visually verified because the Competitive page was not open for a screenshot this session).
- **Natural match end verified live:** `GameEvent_Soccar_TA.OnMatchEnded` / `EventMatchEnded` hooks (latch once; winner = `MatchWinner`@2600 / `GameWinner`@2592 -> `Team_TA.TeamIndex`@640, `Score`@636). With `data/fast_match.flag` (adds `[mutators] max_score = "OneGoal"` to the generated TOML) a 1v1 vs CinderPinch (A37, 1113) ended naturally: log `MATCH END via OnMatchEnded: LOSS mmr 1120 -> 1110 (-9.18) C3 Div II -> C3 Div I DIVISION-DOWN`, `data/player_profile.json` + `data/match_history.jsonl` written, rows updated (SkillDivision 1->0, PrevSkillDivision 1), `GameEvent_Soccar_TA.HandlePlayerSkillUpdated` called (ok=1) and the archetype reveal logged/toasted: `Opponent: CinderPinch [Archetype #37: Champion demo-happy | 1113 MMR] (-9 MMR)` (CVar `lr_reveal_archetype`). Screenshots `logs/screenshots/phase4_match_end_1..4.png` (+ user screenshot of the post-match scoreboard).
- **NOT achieved:** no native Division Down / Promotion / Demotion animation appeared after the match (post-match shows the offline "NEXT MATCH IN" lobby and scoreboard). `HandlePlayerSkillUpdated` alone does not trigger it. `EventRankedUp` / `DivisionUp` / `CalcDivision` owners were not resolved/called this session. Scoreboard rows still show the "AI" badge for bots (no rank emblems / MMR spoof).
- **MMR scale (verified):** `OnlineGameSkill_X.GetMMR(Mu,Sigma)` returns Mu unchanged and `GetConservativeMMR` returns Mu-3*Sigma (probed by calling both). The tile label showed 361 for the Mu I wrote (13.04) and 160 for Mu 3.0, i.e. displayed MMR = Mu*20+100 (two data points + known RL scale). `FillRating` now writes Mu=(MMR-100)/20 (the old (MMR-1000)/20+3*sigma was wrong).
- **Still unexplained:** the tile top-right numbers (22316/14100, later 12100/12100) are not written by the plugin (row PlayerCount = 0, origin unverified); after a plugin reload the user's screenshot still showed the tile as "UNRANKED 0/10 MATCHES, DUEL 200" while row memory held tier 18 / 1110 — the Flash tile only refreshed when the page was re-entered earlier (not confirmed again after the Mu fix). Also fixed: `Prev*` fields now only applied to the playlist just played.
- **Season-reward header (top-left of Competitive, "UNRANKED / n/10 WINS / AT BRONZE RANK TO ADVANCE"):** user confirmed this is Rocket League's own counter and wants the local data to match it. Struct `PlayerSeasonRewardProgress` (80 bytes, ScriptStruct dump `scripts/struct_dump.py`): `PlayerID`@0 (72), `SeasonLevel` int@72, `SeasonLevelWins` int@76. Plugin command `lr_season <level> <wins>` calls `OnlineGameSkill_X.SetPlayerSeasonReward` and `CacheSeasonReward` (both returned ok=1). `RankSync` derives level from the highest placed tier ((game tier-1)/3+1: Bronze 1 ... Champion 6, GC 7, SSL 8 — ASSUMED mapping) and wins from the profile (cap 10). **Header result NOT yet verified on screen** (last screenshot showed the game in a match scene, not the Competitive page).
- **Season-reward header VERIFIED on screen (user screenshot, 2026-12-06):** after `lr_season 6 3` the header read "CHAMPION, 3/10 WINS, MUST BE GRAND CHAMPION RANK TO ADVANCE" (the game's own text, since the local 1v1 rank was C3), while tiles read "DUEL 1110" (Champion emblem) and "DOUBLES 700" (placement badge). So SeasonLevel 6 = Champion and SeasonLevelWins maps 1:1 to the n/10 counter. Levels other than 6 are still an unverified extrapolation (Bronze 1 ... GC 7, SSL 8). Top-right tile numbers (14100 / 22300) are RL's own and untouched.

## Phase 4: post-match ranked screen investigation (2026-12-06)
User supplied reference screenshots of a real ranked post-match screen: scoreboard rows with rank emblem and "[MMR + delta] name", MMR side counters, a "LEAVING IN / PLAY AGAIN / PARTY UP / REPORT/BLOCK PLAYER" menu, a season-reward bar ("1/10 WINS, AT SUPERSONIC LEGEND RANK TO ADVANCE") and a "PROMOTION: GRAND CHAMPION III DIVISION IV" emblem animation. All post-match only (no emblem in-game, no animation in the menu).
- **Native data path (verified in memory):** `PRI_TA.ReplicateSkillTier(UpdatedPlayerSkillRating@0, frame 136)` writes `PRI_TA.SkillTier` (SkillTierData: Tier, MMR, PrevMMR, PlacementMatchesPlayed, bReplicated) -> `OnSkillTierChanged` -> `GFxData_PRI_TA.HandleSkillTierChanged` copies it to the scoreboard row (`SkillTier`@304, `SkillMMR`@308, `PrevSkillMMR`@312, `bMMRWasReplicated`, `bCompletedPlacementMatches`). After the test match the human row read SkillTier 17, SkillMMR 1080.66, PrevSkillMMR 1090, bMMRWasReplicated True. `RankedPostMatch` does this for every PRI (bots from `runtime/match_summary.txt`; opponent deltas mirror the human's).
- **Ranked layout is chosen by the game event's MatchType, not by data:** `GameEvent_TA.GetMatchTypeFromOptions` picks `MatchType_PublicRanked_TA` when `GameSettingPlaylist_X.bRanked`, `MatchType_Public_TA`, `_Private`, `_Offline`, ... (RLBot's `Open <map>?game=...?Playtest` URL carries no playlist). `GFxData_GameEvent_TA.bRankedMatch` (set late) changed nothing; no script references it (read by Flash).
- **Experiment (CVar `lr_ranked_postgame`, default 0):** at `OnMatchEnded` set `GameEvent.MatchTypeClass` = `MatchType_PublicRanked_TA` and call `CreateMatchType` (ok). Observed result: a "VOTE REMATCH" entry appeared in the post-match menu (online-type behaviour), but the layout stayed the offline one ("NEXT MATCH IN", "AI" badge on the bot, no emblems/MMR columns, no PROMOTION overlay). Screenshots `logs/screenshots/phase4_ranked_post_*.png`, `phase4_ranked_type_*.png`.
- **Not achieved / open:** ranked post-game layout (emblems, MMR deltas, PROMOTION overlay). Remaining ideas, unverified: create the match with a ranked playlist/URL option (needs RLBot to launch it; risk of `ShouldStartMatch` waiting for players), `GameEvent_PostGameLobby_TA` state, `GFxData_PRI_TA.bBotPlayer` (cause of the "AI" badge), `GFxHUD_TA.HandleMatchTypeSet`/`HandleGameDataSelected(PlaylistId)`.
- **Ranked playlist experiment (CVar `lr_ranked_playlist`, default 0; command `lr_set_playlist <id>`):** once the match is live, `GRI_X.ReplicatedGamePlaylist`@728 (was 8) was set to 10 and `GRI_X.HandleGamePlaylistSet` called; `GRI_X.IsPlaylistRanked` and `GameEvent_TA.IsPlaylistRanked` then returned true (verified in log). Post-match screen UNCHANGED (offline layout, "AI" badge, no emblems/MMR). Combined with the MatchType swap (`lr_ranked_postgame 1`) the only visible difference was the extra "VOTE REMATCH" menu entry. Screenshots `phase4_ranked_playlist_*.png`, `phase4_ranked_both_*.png`.
- **Conclusion:** data side of the ranked post-match screen is in place and verified; the layout switch (LEAVING IN / PARTY UP / emblems / PROMOTION overlay) was not found. Remaining untested ideas: set the playlist/match type BEFORE the map loads (RLBot's Open URL carries no playlist; risk of ShouldStartMatch waiting for players), `GFxData_PRI_TA.bBotPlayer` ("AI" badge), post-game lobby state, drawing our own overlay.

## Phase 5C (2026-12-07) — bot chat into the real chat box (VERIFIED live, RocketLeague.exe 1.0.10897.0)
- **A. RLBot v5 MatchComms** (`send_match_comm(content, display, team_only)`): does **NOT** reach RL's chat box (live 18:59, `logs/screenshots/phase5c_matchcomms_not_in_chat.webp`). Not used.
- **B. Native path (USED):** `HUDBase_TA.Message_TA(PRI@0, Message FString@8, ChatChannel byte@24, bPreset bool@28, TimeStamp int@32, Recipient@40 optional, NewMsg local@112)` called on the local `PlayerController_TA.myHUD`. It builds the HUD ChatMessage from the bot's PRI (team colour, sanitized PlayerName, channel, `FormatTimeStamp`) and calls `OnChatMessage` = a normal chat line. TimeStamp = `GameEvent_Soccar_TA.SecondsRemaining`.
  - Plugin polls `runtime/bot_chat.jsonl` every 0.1 s (`{"bot","channel":0|1,"preset":bool,"msg"}`); `meta_agent/chat_brain.py` (inside each MetaBot) appends lines. Old lines are skipped when a PublicRanked match type is created.
  - Quick chats: `msg` = preset ID `Group<g>Message<m>` with `bPreset=1`; the game localizes via `Localize("ChatPresets", ID)` (seen in `GFxData_Chat_TA.UpdateChatGroups`). Text with `bPreset=1` shows nothing. ID→text table: `config/quickchat_table.json` (dumped by `lr_qc_dump`, 76 entries).
  - Channel 1 (team) of the other team: the plugin does not call Message_TA (human never sees it), like online.
  - `{"cmd":"ff_vote"}` lines: `BotFfVote` → `Team_TA.Forfeit()` on the bot's team if no human is on it; on the human's team the bot only types "ff" (native vote stays the human's). **UNVERIFIED live.**
  - Verified live 19:18–19:22: bot text reactions + replies to human quick chat/text (`phase5c_bot_reacts_to_human_goal.webp`, `phase5c_bot_replies_to_human_chat.webp`). Bot quick chat ID (`Group3Message9`, bPreset=1): plugin `preset ok=1`; on-screen text **UNVERIFIED** (no screenshot).
- **Human chat → bots:** PRE `PlayerController_TA.Say_TA(Message@0, ChatChannel@16, Recipient@24, bPreset@96)` → `runtime/human_chat.jsonl` (quick chats arrive as IDs, e.g. `Group2Message2`).
- **C. Overlay:** not needed.
