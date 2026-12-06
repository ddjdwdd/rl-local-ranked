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
