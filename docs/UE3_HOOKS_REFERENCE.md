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
