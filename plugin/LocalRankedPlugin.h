#pragma once
#include "bakkesmod/plugin/bakkesmodplugin.h"
#include <mutex>
#include <string>
#include <vector>
#include <fstream>
#include <unordered_map>
#include "MMRCalculator.h"
#include <cstdint>

constexpr auto kPluginVersion = "0.5.0-phase5a";

// Phase 2 skeleton: UE3 UFunction discovery. No gameplay changes yet.
class LocalRankedPlugin : public BakkesMod::Plugin::BakkesModPlugin {
public:
    void onLoad() override;
    void onUnload() override;

private:
    void Log(const std::string& line);                       // our own file: logs/ue3/plugin.log
    void HookLine(const std::string& name, bool post);       // append to logs/ue3/hooks.log
    void HookOne(const std::string& fullName);               // pre-hook one UFunction path
    void UnhookAll();
    void PollCommands();   // executes lines of data/lr_cmd.txt as console commands every 0.5 s
    void HookFile(const std::string& path);                  // one function path per line
    void DumpNames(const std::vector<std::string>& needles, int maxIndex);
    void CheckNames(const std::vector<std::string>& names);  // does FName exist in this build?

    // ---- UE3 object access (offsets verified 2026-12-06 on this RL build, see docs/UE3_HOOKS_REFERENCE.md) ----
    bool UeInit();
    std::string FName(uint32_t idx);
    uintptr_t FindClass(const std::string& name);
    std::vector<uintptr_t> Instances(uintptr_t cls);
    uintptr_t FindObject(const std::string& cls, const std::string& name);
    int PropOffset(uintptr_t cls, const std::string& prop, uint32_t* bitmask = nullptr);
    std::string NodeId(uintptr_t node);
    void FixCompetitiveNode(uintptr_t node, const char* via);
    void Unlock(bool on);
    void Trace(const std::string& fullName);
    uintptr_t FindFunction(uintptr_t cls, const std::string& name);
    uintptr_t LiveNode(const std::string& nodeId);
    void CallNode(const std::string& nodeId, const std::string& fname, const std::vector<uint8_t>* parms);
    uintptr_t LiveInstance(const std::string& cls);
    void InitRows();
    void LoadLocalProfile();
    void SaveLocalProfile();
    void FillRating(uintptr_t r, int playlist, bool updated);
    void HookSkillSpoof();
    lr::Profile profile_;
    std::string local_epic_;
    bool spoof_ = false, spoof_hooked_ = false, prev_valid_ = false;
    int prev_tier_ = 0, prev_div_ = 0; double prev_mmr_ = 0;
    void TraceSkill();
    void CacheLocalSkill();
    void HookMatchEnd();
    void OnMatchEnd(uintptr_t gameEvent, const char* via);
    void AbandonLoss(const char* where);
    bool ranked_loaded_ = false;
    void RankSync();
    void MmrProbe();
    void HookRankedInit();
    bool ranked_init_hooked_ = false; int local_pl_ = 10;
    bool AppendFStr(uintptr_t fstrAddr, const wchar_t* sfx, uintptr_t ctxObj); void RankedFoundPoll(); uintptr_t ranked_ge_ = 0; int found_polls_ = 0; uintptr_t cancel_patch_addr_ = 0; uint8_t cancel_patch_orig_[2] = {}; uintptr_t forfeit_patch_addr_ = 0; uint8_t forfeit_patch_orig_[2] = {}; uintptr_t chat_patch_addr_ = 0; uintptr_t pause_patch_addr_ = 0; uint8_t pause_patch_orig_[2] = {};
    void ApplyRankedPlaylist(int playlist, int attempt);
    void RankedPostMatch(int playlist, double humanPrev, double humanNew, double delta, bool won, const std::map<std::string, std::string>& kv);
    void SetSeasonReward(int level, int wins);
    int prev_pl_ = 0;
    bool match_end_hooked_ = false, match_end_done_ = false, local_match_active_ = false;
    std::vector<wchar_t> epic_w_;
    uintptr_t skill_obj_ = 0; uint8_t local_uid_[72] = {}; bool have_uid_ = false;
    void UpdateRowSkill();
    bool skill_traced_ = false;
    void LogT(const std::string& line);
    void DsBool(const std::string& table, int row, const std::string& col, bool v);
    void PushOnlineMenu(const char* why);
    void QueueUi(bool searching, const char* state); void QueueMsg(const std::wstring& txt); void QueueCancelPatch(bool on); void QueueStart(int pl); void QueueJoin(); void QueueEnd(); void QueueCountdown(bool start, int secs);
    int free_ticks_ = 0; void KickIfReloadedInRanked(); void ShowKickModal(); bool kick_modal_pending_ = false; uintptr_t kick_cls_override_ = 0; void ShowGameError(const std::string& err, const std::string& modal); void FinishPatch(bool on); bool BotSay(const std::string& bot, int ch, bool preset, const std::wstring& msg); void BotFfVote(const std::string& bot); void ChatPoll(); unsigned long long chat_off_ = 0; void ChatSkipOld(); bool RankedGameLoaded(); uintptr_t fin_patch_addr_ = 0; uint8_t fin_patch_orig_[2]{}; int fin_gen_ = 0; bool concluded_pending_ = false; std::string concluded_modal_ = "GFxModal_X"; bool kick_try_hooked_ = false; uintptr_t rq_patch_addr_ = 0, rq_mm_addr_ = 0; uint8_t rq_mm_orig_[2]{}; uint8_t rq_patch_orig_[2]{}; bool rq_hooked_ = false; int rq_pl_ = 0; void RequeuePatch(bool on); bool q_active_ = false, qcancel_hooked_ = false; int q_pl_ = 0, q_gen_ = 0; float q_wait_ = 0; unsigned long long q_t0_ = 0; uintptr_t qcancel_patch_addr_ = 0; uint8_t qcancel_patch_orig_[2] = {};
    std::wstring Loc(const std::wstring& sec, const std::wstring& key, uintptr_t ctx);
    void QueueStatus(const std::string& key);
    void DsInt(const std::string& table, int row, const std::string& col, int v);
    void DsStr(const std::string& table, int row, const std::string& col, const std::string& v);
    int SelectedCompetitive();
    void LaunchLocalMatch(int playlist);
    void HookPlay();
    bool play_hooked_ = false;
    unsigned long last_play_ = 0;
    int CompetitiveIdForGfx(uintptr_t gfx);
    int RowCount();
    void SetNodeInt(const std::string& nodeId, const std::string& prop, int value);
    void ActivePlaylist(const std::string& nodeId, int playlistId);
    bool ue_ok_ = false;
    uintptr_t exe_ = 0, gobj_ = 0; int nobj_ = 0, ngn_ = 0;
    std::unordered_map<std::string, uint32_t> name2idx_;
    uintptr_t cls_node_ = 0, pl10_ = 0, pl11_ = 0; int off_nodeid_ = -1, off_plid_ = -1, off_pl_ = -1;
    bool unlock_ = false, ids_hooked_ = false, status_err_logged_ = false;
    std::unordered_map<int, uintptr_t> pl_by_id_;
    void AutoReady(); int auto_tries_ = 0, menu_ticks_ = 0; bool auto_done_ = false, was_in_game_ = false; std::string last_map_ = "?";
    bool alive_ = false;
    std::mutex mtx_;
    std::ofstream plugin_log_, hook_log_;
    std::vector<std::string> hooked_;
    std::string root_;
};
