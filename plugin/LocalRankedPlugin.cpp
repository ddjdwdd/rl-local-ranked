#include <random>
#include <cmath>
#include "LocalRankedPlugin.h"
#include "RLBotBridge.h"
#include <thread>
#include <map>
#include "MMRCalculator.h"
#include <chrono>
#include <filesystem>
#include <sstream>
#include <ctime>
#include <windows.h>

BAKKESMOD_PLUGIN(LocalRankedPlugin, "Local Ranked (Phase 2 discovery)", kPluginVersion, PLUGINTYPE_THREADED)

namespace fs = std::filesystem;

// ---- raw memory helpers (SEH; no destructible locals) ----
static bool RdRaw(uintptr_t a, void* out, size_t n) {
    __try { memcpy(out, (const void*)a, n); return true; } __except (EXCEPTION_EXECUTE_HANDLER) { return false; }
}
static bool WrRaw(uintptr_t a, const void* in, size_t n) {
    __try { memcpy((void*)a, in, n); return true; } __except (EXCEPTION_EXECUTE_HANDLER) { return false; }
}
template <class T> static T Rd(uintptr_t a, T def = T{}) { T v = def; RdRaw(a, &v, sizeof v); return v; }

// UE3 layout facts (verified live): GNames hdr exe+0x2476938 {Data,Num}, GObjects hdr exe+0x2476980 {Data,Num};
// UObject: Outer@0x40 Name@0x48 Class@0x50; UStruct: SuperField@0x80 Children@0x88; UField.Next@0x60;
// UProperty: Offset@0x98 BoolBitMask@0xC8

static std::string Stamp() {
    using namespace std::chrono;
    auto now = system_clock::now();
    auto ms = duration_cast<milliseconds>(now.time_since_epoch()).count() % 1000;
    std::time_t t = system_clock::to_time_t(now);
    std::tm tm{};
    localtime_s(&tm, &t);
    char buf[40];
    std::snprintf(buf, sizeof buf, "%02d:%02d:%02d.%03d", tm.tm_hour, tm.tm_min, tm.tm_sec, (int)ms);
    return buf;
}

static std::vector<std::string> SplitWs(const std::string& s) {
    std::vector<std::string> out; std::istringstream is(s); std::string w;
    while (is >> w) out.push_back(w);
    return out;
}

void LocalRankedPlugin::Log(const std::string& line) {
    std::lock_guard<std::mutex> g(mtx_);
    if (plugin_log_.is_open()) { plugin_log_ << Stamp() << ' ' << line << '\n'; plugin_log_.flush(); }
    cvarManager->log(line);
}

void LocalRankedPlugin::HookLine(const std::string& name, bool post) {
    std::lock_guard<std::mutex> g(mtx_);
    if (hook_log_.is_open()) { hook_log_ << Stamp() << (post ? " POST " : " PRE  ") << name << '\n'; hook_log_.flush(); }
}

void LocalRankedPlugin::HookOne(const std::string& fullName) {
    for (auto& h : hooked_) if (h == fullName) return;
    hooked_.push_back(fullName);
    gameWrapper->HookEvent(fullName, [this](std::string n) { HookLine(n, false); });
    gameWrapper->HookEventPost(fullName, [this](std::string n) { HookLine(n, true); });
}

void LocalRankedPlugin::HookFile(const std::string& path) {
    std::ifstream f(path);
    if (!f) { Log("lr_hook_file: cannot open " + path); return; }
    std::string line; int n = 0;
    while (std::getline(f, line)) {
        while (!line.empty() && (line.back() == '\r' || line.back() == ' ')) line.pop_back();
        if (line.empty() || line[0] == '#') continue;
        HookOne(line); ++n;
    }
    Log("lr_hook_file: registered " + std::to_string(n) + " hooks from " + path);
}

void LocalRankedPlugin::CheckNames(const std::vector<std::string>& names) {
    for (auto& n : names) {
        int idx = -1;
        try { idx = gameWrapper->GetFNameIndexByString(n); } catch (...) { idx = -2; }
        Log("fname " + n + " -> " + std::to_string(idx));
    }
}

void LocalRankedPlugin::DumpNames(const std::vector<std::string>& needles, int maxIndex) {
    fs::path out = fs::path(root_) / "logs" / "ue3" / "fnames_filtered.txt";
    std::ofstream f(out, std::ios::trunc);
    int found = 0, empties = 0, last = 0;
    for (int i = 0; i < maxIndex; ++i) {
        std::string s;
        try { s = gameWrapper->GetFNameByIndex(i); } catch (...) { Log("exception at fname index " + std::to_string(i)); break; }
        last = i;
        if (s.empty()) { if (++empties > 5000) break; continue; }
        empties = 0;
        for (auto& nd : needles) {
            if (s.find(nd) != std::string::npos) { f << i << '\t' << s << '\n'; ++found; break; }
        }
    }
    Log("lr_dump_names: scanned to index " + std::to_string(last) + ", matched " + std::to_string(found) + " -> " + out.string());
}

static bool CallProcessEvent(uintptr_t obj, uintptr_t fn, void* parms);
void LocalRankedPlugin::onLoad() {
    root_ = "D:/ranked mode/rl-local-ranked";
    fs::create_directories(fs::path(root_) / "logs" / "ue3");
    plugin_log_.open(fs::path(root_) / "logs" / "ue3" / "plugin.log", std::ios::app);
    hook_log_.open(fs::path(root_) / "logs" / "ue3" / "hooks.log", std::ios::app);
    Log(std::string("LocalRankedPlugin loaded, version ") + kPluginVersion + ", BakkesMod " + std::to_string(gameWrapper->GetBakkesModVersion()));

    alive_ = true;
    PollCommands();
    gameWrapper->SetTimeout([this](GameWrapper*) { AutoReady(); }, 2.0f);   // Phase 5A: auto lr_ue_init -> lr_unlock -> lr_rank_sync
    gameWrapper->SetTimeout([this](GameWrapper*) { KickIfReloadedInRanked(); }, 1.5f);
    ChatSkipOld(); gameWrapper->SetTimeout([this](GameWrapper*) { ChatPoll(); }, 0.5f);   // 5C bot chat: runtime/bot_chat.jsonl -> real chat box
    // 5B PLAY AGAIN (registered at load: the hook registered inside the match-end callback never fired, seen live 2026-12-07)
    for (std::string f : { std::string("Function TAGame.GFxHUD_TA.PostMatchRequeue"), std::string("Function TAGame.GFxData_MenuTree_TA.StartMatchmaking") }) {
        hooked_.push_back(f); gameWrapper->HookEvent(f, [this, f](std::string) { if (rq_patch_addr_ && rq_pl_ && !q_active_ && !gameWrapper->IsInFreeplay()) { LogT("requeue: PLAY AGAIN (" + f.substr(f.rfind('.') + 1) + ") -> fake queue playlist " + std::to_string(rq_pl_)); QueueStart(rq_pl_); } }); }   // 5B: reload during a local ranked match -> native disconnect popup + main menu
    cvarManager->registerNotifier("lr_ping", [this](std::vector<std::string>) { Log("pong"); }, "Phase 2: log a line", PERMISSION_ALL);
    cvarManager->registerNotifier("lr_hook", [this](std::vector<std::string> a) {
        for (size_t i = 1; i < a.size(); ++i) { std::string n = a[i]; for (size_t j = i + 1; j < a.size(); ++j) n += " " + a[j]; HookOne(n); Log("hooked " + n); break; }
    }, "lr_hook <full UFunction path incl. 'Function '>", PERMISSION_ALL);
    cvarManager->registerNotifier("lr_hook_file", [this](std::vector<std::string> a) {
        HookFile(a.size() > 1 ? a[1] : root_ + "/data/hook_candidates.txt");
    }, "lr_hook_file [path]", PERMISSION_ALL);
    cvarManager->registerNotifier("lr_ue_init", [this](std::vector<std::string>) { UeInit(); }, "init UE3 object access", PERMISSION_ALL);
    cvarManager->registerNotifier("lr_unlock", [this](std::vector<std::string> a) { Unlock(a.size() < 2 || a[1] != "off"); }, "lr_unlock [off]", PERMISSION_ALL);
    cvarManager->registerNotifier("lr_trace", [this](std::vector<std::string> a) { std::string n; for (size_t i = 1; i < a.size(); ++i) n += (i > 1 ? " " : "") + a[i]; Trace(n); Log("trace " + n); }, "lr_trace <Function ...>", PERMISSION_ALL);
    cvarManager->registerNotifier("lr_call", [this](std::vector<std::string> a) { if (a.size() >= 3) CallNode(a[1], a[2], nullptr); }, "lr_call <NodeID> <Function>", PERMISSION_ALL);
    cvarManager->registerNotifier("lr_active", [this](std::vector<std::string> a) { if (a.size() >= 3) ActivePlaylist(a[1], std::stoi(a[2])); }, "lr_active <NodeID> <PlaylistId>", PERMISSION_ALL);
    cvarManager->registerNotifier("lr_init_rows", [this](std::vector<std::string>) { InitRows(); }, "GFxShell_TA.InitPlaylistSkills(shell, DownloadedPlaylistsData, SyncedSkillData)", PERMISSION_ALL);
    cvarManager->registerNotifier("lr_setint", [this](std::vector<std::string> a) { if (a.size() >= 4) SetNodeInt(a[1], a[2], std::stoi(a[3])); }, "lr_setint <NodeID> <IntProp> <value>", PERMISSION_ALL);
    cvarManager->registerNotifier("lr_start_match", [this](std::vector<std::string> a) { LaunchLocalMatch(a.size() > 1 ? std::stoi(a[1]) : 10); }, "lr_start_match [10|11]: roll + start via RLBotBridge", PERMISSION_ALL);
    cvarManager->registerNotifier("lr_hook_play", [this](std::vector<std::string>) { UeInit(); HookPlay(); Log("play hook registered"); }, "hook StartMatchmaking -> local match", PERMISSION_ALL);
    cvarManager->registerNotifier("lr_skill_trace", [this](std::vector<std::string>) { UeInit(); TraceSkill(); }, "log OnlineGameSkill getters", PERMISSION_ALL);
    cvarManager->registerNotifier("lr_update_skill", [this](std::vector<std::string>) { UpdateRowSkill(); }, "run UpdateSkillData on competitive rows", PERMISSION_ALL);
    cvarManager->registerNotifier("lr_cache_skill", [this](std::vector<std::string>) { CacheLocalSkill(); }, "call OnlineGameSkill_X.CacheSkill with the local profile (10 and 11)", PERMISSION_ALL);
    cvarManager->registerCvar("lr_ranked_postgame", "0", "EXPERIMENT: after a local match ends re-create the game event MatchType as MatchType_PublicRanked_TA so the ranked post-game layout is used");
    cvarManager->registerCvar("lr_ranked_playlist", "1", "Ranked immersion: create the match as MatchType_PublicRanked_TA (?Public option, ranked GRI playlist, cancel patch, player-found start)");
    cvarManager->registerCvar("lr_human_team", "0", "Ranked: human team 0=blue 1=orange -1=random; bot takes the other team");
    cvarManager->registerNotifier("lr_set_playlist", [this](std::vector<std::string> a) { UeInit(); ApplyRankedPlaylist(a.size() > 1 ? std::stoi(a[1]) : 10, 99); }, "lr_set_playlist <id>: GRI_X.ReplicatedGamePlaylist + HandleGamePlaylistSet on the live match", PERMISSION_ALL);
    cvarManager->registerCvar("lr_reveal_archetype", "1", "show opponent archetype toast/log after a local ranked match");
    cvarManager->registerNotifier("lr_rank_sync", [this](std::vector<std::string>) { RankSync(); }, "hooks + capture id + cache local rating + refresh rows", PERMISSION_ALL);
    cvarManager->registerNotifier("lr_hook_end", [this](std::vector<std::string>) { UeInit(); HookMatchEnd(); }, "hook natural match end", PERMISSION_ALL);
    cvarManager->registerNotifier("lr_mmr_probe", [this](std::vector<std::string>) { MmrProbe(); }, "call OnlineGameSkill_X.GetMMR / GetConservativeMMR", PERMISSION_ALL);
    cvarManager->registerNotifier("lr_season", [this](std::vector<std::string> a) { if (a.size() >= 3) SetSeasonReward(std::stoi(a[1]), std::stoi(a[2])); }, "lr_season <level> <wins>: PlayerSeasonRewardProgress (header top-left of Competitive)", PERMISSION_ALL);
    cvarManager->registerNotifier("lr_prev", [this](std::vector<std::string> a) { if (a.size() >= 5) { prev_pl_ = std::stoi(a[1]); prev_tier_ = std::stoi(a[2]); prev_div_ = std::stoi(a[3]); prev_mmr_ = std::stod(a[4]); prev_valid_ = true; Log("prev snapshot set (test)"); } }, "lr_prev <pl> <gameTier> <div> <mmr>: previous-rank snapshot used by the next lr_rank_sync", PERMISSION_ALL);
    cvarManager->registerNotifier("lr_spoof", [this](std::vector<std::string> a) { UeInit(); HookSkillSpoof(); spoof_ = a.size() < 2 || a[1] != "off"; Log(std::string("spoof ") + (spoof_ ? "on" : "off")); }, "lr_spoof [off]", PERMISSION_ALL);
    cvarManager->registerNotifier("lr_profile_set", [this](std::vector<std::string> a) {   // lr_profile_set <10|11> <mmr> <placement> (debug)
        if (a.size() < 4) return; LoadLocalProfile(); int pl = std::stoi(a[1]); lr::ModeProfile& m = pl == 10 ? profile_.m1 : profile_.m2;
        m.mmr = std::stod(a[2]); m.placement = std::stoi(a[3]); m.sigma = m.placement >= 10 ? 2.5 : 8.333 - 5.833 * m.placement / 10.0;
        lr::Rank r = lr::PlainRank(pl, m.mmr); m.tier = r.tier; m.division = r.division; if (m.mmr > m.peak) { m.peak = m.mmr; m.peakTier = m.tier; }
        SaveLocalProfile(); Log("profile set pl=" + std::to_string(pl) + " mmr=" + a[2] + " placement=" + a[3] + " -> " + lr::RankString(r)); }, "debug", PERMISSION_ALL);
    cvarManager->registerNotifier("lr_set", [this](std::vector<std::string> a) {   // lr_set <Class> <Prop> <int|0/1>: write an Int/Bool/Float/Byte property on every live instance (5B experiments)
        if (a.size() < 4 || !UeInit()) return;
        uintptr_t cls = FindClass(a[1]); auto ni = name2idx_.find(a[2]); if (!cls || ni == name2idx_.end()) { Log("lr_set: class/prop not found"); return; }
        uintptr_t prop = 0; for (uintptr_t c = cls; c && !prop; c = Rd<uintptr_t>(c + 0x80)) for (uintptr_t q = Rd<uintptr_t>(c + 0x88); q; q = Rd<uintptr_t>(q + 0x60)) if (Rd<uint32_t>(q + 0x48) == ni->second) { prop = q; break; }
        if (!prop) { Log("lr_set: prop not in chain"); return; }
        std::string ty = FName(Rd<uint32_t>(Rd<uintptr_t>(prop + 0x50) + 0x48)); int off = Rd<int>(prop + 0x98); int n = 0;
        for (uintptr_t o : Instances(cls)) { if (FName(Rd<uint32_t>(o + 0x48)).rfind("Default__", 0) == 0) continue;
            if (ty == "BoolProperty") { uint32_t m = Rd<uint32_t>(prop + 0xC8), v = Rd<uint32_t>(o + off); v = std::stoi(a[3]) ? (v | m) : (v & ~m); WrRaw(o + off, &v, 4); }
            else if (ty == "FloatProperty") { float f = std::stof(a[3]); WrRaw(o + off, &f, 4); }
            else if (ty == "ByteProperty") { uint8_t v = (uint8_t)std::stoi(a[3]); WrRaw(o + off, &v, 1); }
            else if (ty == "NameProperty") { auto nn = name2idx_.find(a[3]); if (nn == name2idx_.end()) { Log("lr_set: name not found"); return; } uint64_t v = nn->second; WrRaw(o + off, &v, 8); }
            else { int v = std::stoi(a[3]); WrRaw(o + off, &v, 4); }
            ++n; }
        Log("lr_set: " + a[1] + "." + a[2] + " (" + ty + "@" + std::to_string(off) + ") = " + a[3] + " on " + std::to_string(n) + " instance(s)");
    }, "lr_set <Class> <Prop> <value>", PERMISSION_ALL);
    cvarManager->registerNotifier("lr_dsbool", [this](std::vector<std::string> a) {   // lr_dsbool <Table> <Row> <Column> <0|1>: GFxDataStore_X.SetBoolValue on every live store (pushes the value to Flash)
        if (a.size() < 5 || !UeInit()) return;
        DsBool(a[1], std::stoi(a[2]), a[3], std::stoi(a[4]) != 0);
    }, "lr_dsbool <Table> <Row> <Column> <0|1>", PERMISSION_ALL);
    cvarManager->registerNotifier("lr_dsint", [this](std::vector<std::string> a) { if (a.size() >= 5 && UeInit()) DsInt(a[1], std::stoi(a[2]), a[3], std::stoi(a[4])); }, "lr_dsint <Table> <Row> <Column> <int>", PERMISSION_ALL);
    cvarManager->registerNotifier("lr_dsstr", [this](std::vector<std::string> a) { if (a.size() < 5 || !UeInit()) return; std::string s; for (size_t i = 4; i < a.size(); ++i) s += (i > 4 ? " " : "") + a[i]; DsStr(a[1], std::stoi(a[2]), a[3], s); }, "lr_dsstr <Table> <Row> <Column> <text...>", PERMISSION_ALL);
    cvarManager->registerNotifier("lr_fcall", [this](std::vector<std::string> a) {   // lr_fcall <Class> <Function> [int|str:text]: call on every live instance, first param = int (or FString)
        if (a.size() < 3 || !UeInit()) return; uintptr_t cls = FindClass(a[1]); uintptr_t fn = cls ? FindFunction(cls, a[2]) : 0; if (!fn) { Log("lr_fcall: not found"); return; }
        std::wstring ws; int n = 0; for (uintptr_t o : Instances(cls)) { if (FName(Rd<uint32_t>(o + 0x48)).rfind("Default__", 0) == 0) continue;
            std::vector<uint8_t> p((std::max)(Rd<int>(fn + 0x90), 32), 0);
            if (a.size() > 3 && a[3].rfind("str:", 0) == 0) { std::string s; for (size_t i = 3; i < a.size(); ++i) s += (i > 3 ? " " : "") + a[i]; s = s.substr(4); ws.assign(s.begin(), s.end()); struct { const wchar_t* d; int n, m; } fs{ ws.c_str(), (int)ws.size() + 1, (int)ws.size() + 1 }; memcpy(p.data(), &fs, 16); }
            else if (a.size() > 3) { int v = std::stoi(a[3]); memcpy(p.data(), &v, 4); }
            n += CallProcessEvent(o, fn, p.data()); }
        Log("lr_fcall: " + a[1] + "." + a[2] + " on " + std::to_string(n));
    }, "lr_fcall <Class> <Function> [int|str:text]", PERMISSION_ALL);
    cvarManager->registerNotifier("lr_dsdirty", [this](std::vector<std::string> a) {   // lr_dsdirty <Table> <Row> <Column>: GFxDataStore_X.SetDirty -> Flash re-reads the proxy property
        if (a.size() < 4 || !UeInit()) return; uintptr_t cls = FindClass("GFxDataStore_X"); uintptr_t fn = cls ? FindFunction(cls, "SetDirty") : 0;
        auto t = name2idx_.find(a[1]), c = name2idx_.find(a[3]); if (!fn || t == name2idx_.end() || c == name2idx_.end()) { Log("lr_dsdirty: not found"); return; }
        int n = 0; for (uintptr_t o : Instances(cls)) { if (FName(Rd<uint32_t>(o + 0x48)).rfind("Default__", 0) == 0) continue;
            std::vector<uint8_t> p((std::max)(Rd<int>(fn + 0x90), 24), 0); uint32_t ti = t->second, ci = c->second; int row = std::stoi(a[2]);
            memcpy(p.data(), &ti, 4); memcpy(p.data() + 8, &row, 4); memcpy(p.data() + 12, &ci, 4); n += CallProcessEvent(o, fn, p.data()); }
        Log("lr_dsdirty: " + a[1] + "[" + a[2] + "]." + a[3] + " on " + std::to_string(n));
    }, "lr_dsdirty <Table> <Row> <Column>", PERMISSION_ALL);
    cvarManager->registerNotifier("lr_kick_modal", [this](std::vector<std::string>) { ShowKickModal(); }, "show the reload-kick error modal (test)", PERMISSION_ALL);
    cvarManager->registerNotifier("lr_ff", [this](std::vector<std::string> a) {   // lr_ff [teamIndex=1]: that team forfeits (Team_TA.Forfeit()); test helper for post-match features
        if (!UeInit()) return; int want = a.size() > 1 ? std::stoi(a[1]) : 1; uintptr_t gcls = FindClass("GameEvent_Soccar_TA"); uintptr_t fn = FindFunction(FindClass("Team_TA"), "Forfeit");
        int to = gcls ? PropOffset(gcls, "Teams") : -1; int n = 0; if (!fn || to < 0) { Log("lr_ff: not found"); return; }
        for (uintptr_t ge : Instances(gcls)) { if (FName(Rd<uint32_t>(ge + 0x48)).rfind("Default__", 0) == 0) continue;
            uintptr_t arr = Rd<uintptr_t>(ge + to); int cnt = Rd<int>(ge + to + 8);
            for (int i = 0; i < cnt && arr; ++i) { uintptr_t t = Rd<uintptr_t>(arr + 8 * i); if (!t || Rd<int>(t + 640) != want) continue;   // Team_TA.TeamIndex @640 (used by match_end)
                std::vector<uint8_t> p((std::max)(Rd<int>(fn + 0x90), 16), 0); n += CallProcessEvent(t, fn, p.data()); } }   // Team_TA.Forfeit() = what a passed forfeit vote calls
        Log("lr_ff: team " + std::to_string(want) + " Team_TA.Forfeit calls=" + std::to_string(n));
    }, "lr_ff [teamIndex]", PERMISSION_ALL);
    cvarManager->registerNotifier("lr_kick_try", [this](std::vector<std::string> a) {   // lr_kick_try <ModalClass> <shell|conn> <title> : which modal class shows in the menu (test)
        if (a.size() < 4 || !UeInit()) return; uintptr_t mc = FindClass(a[1]); uintptr_t sc = FindClass("GFxShell_TA"); if (!mc || !sc) { Log("kick_try: class not found"); return; }
        std::string ti; for (size_t i = 3; i < a.size(); ++i) ti += (i > 3 ? " " : "") + a[i]; std::wstring title(ti.begin(), ti.end()), msg = L"hello from claude";
        struct FS { const wchar_t* d; int n, m; }; FS t{ title.c_str(), (int)title.size() + 1, (int)title.size() + 1 }, m{ msg.c_str(), (int)msg.size() + 1, (int)msg.size() + 1 };
        if (!kick_try_hooked_) { kick_try_hooked_ = true; std::string f = "Function TAGame.GFxData_ErrorModals_TA.AlertError"; hooked_.push_back(f);
            gameWrapper->HookEventWithCaller<ActorWrapper>(f, [this](ActorWrapper, void* params, std::string) { if (kick_cls_override_ && params) { memcpy((uint8_t*)params + 40, &kick_cls_override_, 8); Log("kick_try: ErrorModals.AlertError InModalClass overridden"); kick_cls_override_ = 0; } }); }
        uintptr_t fn = FindFunction(sc, a[2] == "shell" ? "AlertError" : "HandleConnectionError"); if (!fn) return; int n = 0;
        if (a[2] != "shell") kick_cls_override_ = mc;
        for (uintptr_t o : Instances(sc)) { if (FName(Rd<uint32_t>(o + 0x48)).rfind("Default__", 0) == 0) continue;
            std::vector<uint8_t> p((std::max)(Rd<int>(fn + 0x90), 64), 0);
            if (a[2] == "shell") { memcpy(p.data(), &m, 16); memcpy(p.data() + 16, &t, 16); memcpy(p.data() + 32, &mc, 8); }
            else { p[0] = 4; memcpy(p.data() + 8, &t, 16); memcpy(p.data() + 24, &m, 16); }
            n += CallProcessEvent(o, fn, p.data()); }
        Log("kick_try: " + a[1] + " via " + a[2] + " '" + ti + "' calls=" + std::to_string(n));
    }, "lr_kick_try <ModalClass> <shell|conn> <title>", PERMISSION_ALL);
    cvarManager->registerNotifier("lr_err", [this](std::vector<std::string> a) { if (a.size() >= 2) ShowGameError(a[1], a.size() > 2 ? a[2] : "GFxModal_X"); }, "lr_err <ErrorType name e.g. MatchHasConcluded> [ModalClass]: game's own error modal (test)", PERMISSION_ALL);
    cvarManager->registerNotifier("lr_concluded_modal", [this](std::vector<std::string> a) { if (a.size() >= 2) concluded_modal_ = a[1]; Log("concluded modal class = " + concluded_modal_); }, "modal class for the post-match 'match has concluded' box", PERMISSION_ALL);
    cvarManager->registerNotifier("lr_chat", [this](std::vector<std::string> a) {   // lr_chat <botName|*> <channel 0=all 1=team> <preset 0|1> <text...>: bot message in the real chat box (5C)
        if (a.size() < 5) return; std::string t; for (size_t i = 4; i < a.size(); ++i) t += (i > 4 ? " " : "") + a[i]; std::wstring w(t.begin(), t.end());
        BotSay(a[1], std::stoi(a[2]), a[3] == "1", w); }, "lr_chat <bot|*> <channel> <preset> <text>", PERMISSION_ALL);
    cvarManager->registerNotifier("lr_qc_dump", [this](std::vector<std::string>) {   // quick chat IDs -> game's own text: Localize("ChatPresets", "Group<g>Message<m>") (GFxData_Chat_TA.UpdateChatGroups)
        if (!UeInit()) return; uintptr_t ctx = FindClass("Object"); std::ofstream f(fs::path(root_) / "runtime" / "quickchat_table.json", std::ios::binary); f << "{"; int n = 0;
        for (int g = 1; g <= 8; ++g) for (int m = 1; m <= 40; ++m) { std::wstring id = L"Group" + std::to_wstring(g) + L"Message" + std::to_wstring(m), t = Loc(L"ChatPresets", id, ctx);
            if (t.empty() || t[0] == L'?') continue; std::string u; for (wchar_t c : t) { if (c == L'"' || c == L'\\') { u += '\\'; u += (char)c; } else if (c < 128) u += (char)c; else { char e[8]; snprintf(e, sizeof e, "\\u%04x", (unsigned)c); u += e; } }
            f << (n++ ? ",\n" : "\n") << "\"" << std::string(id.begin(), id.end()) << "\": \"" << u << "\""; }
        f << "\n}\n"; Log("lr_qc_dump: " + std::to_string(n) + " quick chats -> runtime/quickchat_table.json"); }, "dump quick chat id -> text", PERMISSION_ALL);
    cvarManager->registerNotifier("lr_qstatus", [this](std::vector<std::string> a) { if (a.size() >= 2 && UeInit()) QueueStatus(a[1]); }, "lr_qstatus <MatchmakingMessages key>: SetStatus(Localize(...)) on the live OnlineMatchStatus row", PERMISSION_ALL);
    cvarManager->registerNotifier("lr_unhook_all", [this](std::vector<std::string>) { UnhookAll(); }, "remove all lr hooks", PERMISSION_ALL);
    cvarManager->registerNotifier("lr_probe_file", [this](std::vector<std::string> a) {
        // registers PRE hooks only; BakkesMod logs 'ERROR: <name> not found' for non-existent functions
        std::ifstream f(a.size() > 1 ? a[1] : root_ + "/data/probe.txt"); std::string line; int n = 0;
        while (std::getline(f, line)) {
            while (!line.empty() && (line.back() == '\r' || line.back() == ' ')) line.pop_back();
            if (line.empty()) continue;
            hooked_.push_back(line);
            gameWrapper->HookEvent(line, [this](std::string nm) { HookLine(nm, false); }); ++n;
        }
        Log("lr_probe_file: probed " + std::to_string(n));
    }, "lr_probe_file [path]", PERMISSION_ALL);
    cvarManager->registerNotifier("lr_check_names", [this](std::vector<std::string> a) {
        std::vector<std::string> n(a.begin() + (a.empty() ? 0 : 1), a.end()); CheckNames(n);
    }, "lr_check_names <FName...>", PERMISSION_ALL);
    cvarManager->registerNotifier("lr_dump_names", [this](std::vector<std::string> a) {
        std::vector<std::string> needles(a.begin() + (a.empty() ? 0 : 1), a.end());
        if (needles.empty()) needles = {"Matchmaking", "Playlist", "Skill", "Rating", "Competitive", "Ranked", "MMR", "Division", "Tier"};
        DumpNames(needles, 3000000);
    }, "lr_dump_names [needles...] -> logs/ue3/fnames_filtered.txt", PERMISSION_ALL);
}

void LocalRankedPlugin::PollCommands() {
    if (!alive_) return;
    fs::path cf = fs::path(root_) / "data" / "lr_cmd.txt";
    std::error_code ec;
    if (fs::exists(cf, ec) && fs::file_size(cf, ec) > 0) {
        std::vector<std::string> lines;
        { std::ifstream f(cf); std::string l; while (std::getline(f, l)) { while (!l.empty() && (l.back()=='\r' || l.back()==' ')) l.pop_back(); if (!l.empty()) lines.push_back(l); } }
        { std::ofstream t(cf, std::ios::trunc); }
        for (auto& l : lines) { Log("cmd> " + l); cvarManager->executeCommand(l); }
    }
    gameWrapper->SetTimeout([this](GameWrapper*) { PollCommands(); }, 0.5f);
}

// Phase 5A readiness loop (every 1 s while loaded): in the menus (not in a game/replay) run lr_ue_init -> lr_unlock ->
// lr_rank_sync, retrying until the local UniqueNetId is captured; after a match, re-sync once 3 s back in the menus.
// A plugin (re)load while a local ranked match is loaded leaves it without its hooks/patches (no MMR, locked tiles later).
// Like a server kick: leave the match with "disconnect" and, 3 menu ticks later, show the red AlertError box (ShowKickModal).
void LocalRankedPlugin::KickIfReloadedInRanked() {
    std::string lm = gameWrapper->GetCurrentMap(); for (auto& ch : lm) ch = (char)tolower((unsigned char)ch);
    if (!alive_ || (!gameWrapper->IsInGame() && (lm.empty() || lm == "music_p" || lm.find("menu") != std::string::npos)) || gameWrapper->IsInFreeplay() || !UeInit()) return;   // RLBot matches can report IsInGame=0
    uintptr_t gc = FindClass("GameEvent_Soccar_TA"); int mo = gc ? PropOffset(gc, "MatchType") : -1; bool ranked = false;
    if (mo >= 0) for (uintptr_t ge : Instances(gc)) { if (FName(Rd<uint32_t>(ge + 0x48)).rfind("Default__", 0) == 0) continue;
        uintptr_t mt = Rd<uintptr_t>(ge + mo); if (mt && FName(Rd<uint32_t>(Rd<uintptr_t>(mt + 0x50) + 0x48)) == "MatchType_PublicRanked_TA") ranked = true; }
    if (!ranked) return;
    kick_modal_pending_ = true;   // shown from AutoReady once back in the menu (ShowKickModal)
    Log("reload_kick: local ranked match loaded at plugin load -> disconnect popup + main menu");
    cvarManager->executeCommand("unreal_command disconnect");
}
// GFxShell_TA.ShowErrorMessage only uses the red error modal (GFxModal_Error_TA) for the game's own IdleKick text (decoded 2026-12-07),
// otherwise the plain "?" GFxModal_X. Build the error modal the same way it does: CreateModal(class) -> SetTitle -> SetBody -> AddCancelButton(OK).
void LocalRankedPlugin::ShowKickModal() {
    // GFxShell_TA.AlertError(Error@0, Title@16, ModalClass@32) on every live shell (verified live 2026-12-07: TEST 1 = red error box in the
    // main menu). The earlier CreateModal_NoShow version stopped after the first shell instance, which did not draw.
    if (!UeInit()) return; uintptr_t sc = FindClass("GFxShell_TA"), mc = FindClass("GFxModal_Error_TA"); uintptr_t fn = sc ? FindFunction(sc, "AlertError") : 0;
    if (!fn || !mc) { Log("kick_modal: AlertError / GFxModal_Error_TA not found"); return; }
    std::wstring title = L"KICKED", msg = L"Plugin reloading. The local ranked match was closed."; int n = 0;
    struct FS { const wchar_t* d; int n, m; }; FS t{ title.c_str(), (int)title.size() + 1, (int)title.size() + 1 }, m{ msg.c_str(), (int)msg.size() + 1, (int)msg.size() + 1 };
    for (uintptr_t o : Instances(sc)) { if (FName(Rd<uint32_t>(o + 0x48)).rfind("Default__", 0) == 0) continue;
        std::vector<uint8_t> p((std::max)(Rd<int>(fn + 0x90), 64), 0); memcpy(p.data(), &m, 16); memcpy(p.data() + 16, &t, 16); memcpy(p.data() + 32, &mc, 8); n += CallProcessEvent(o, fn, p.data()); }
    Log("kick_modal: AlertError(GFxModal_Error_TA) on " + std::to_string(n) + " shell(s)");
}
void LocalRankedPlugin::AutoReady() {
    if (!alive_) return;
    std::string map = gameWrapper->GetCurrentMap();
    if (map != last_map_) { Log("AUTO-READY: map '" + last_map_ + "' -> '" + map + "' IsInGame=" + std::to_string(gameWrapper->IsInGame()) + " IsInFreeplay=" + std::to_string(gameWrapper->IsInFreeplay()) + " IsInOnlineGame=" + std::to_string(gameWrapper->IsInOnlineGame())); last_map_ = map; }
    std::string lm = map; for (auto& ch : lm) ch = (char)tolower((unsigned char)ch);
    bool inGame = gameWrapper->IsInGame() || (lm != "music_p" && lm.find("menu") == std::string::npos);   // a match reported map "music_p" (2026-12-07)   // main menu map verified live 2026-12-06: "music_p"
    if (inGame) { was_in_game_ = true; menu_ticks_ = 0; }
    // Competitive can be opened from freeplay too (Play menu): unlock there as well, not only in the main menu (user: "ranked is locking" after reloads).
    if (inGame && !auto_done_ && gameWrapper->IsInFreeplay() && ++free_ticks_ % 3 == 0 && auto_tries_ < 60) {
        ++auto_tries_; if (UeInit()) { if (!unlock_) Unlock(true); RankSync(); if (have_uid_) { auto_done_ = true; Log("AUTO-READY: unlocked + rank synced in freeplay (try " + std::to_string(auto_tries_) + ")"); } }
    }
    else {
        ++menu_ticks_;
        if (!auto_done_ && menu_ticks_ >= 2 && menu_ticks_ % 3 == 0 && auto_tries_ < 60) {
            ++auto_tries_;
            if (UeInit()) {
                if (!unlock_) Unlock(true);
                RankSync();
                if (have_uid_) { auto_done_ = true; Log("AUTO-READY: unlocked + rank synced (try " + std::to_string(auto_tries_) + ")"); }
                else Log("AUTO-READY: UniqueNetId not captured yet (try " + std::to_string(auto_tries_) + "), retrying");
            }
            if (auto_tries_ == 60 && !auto_done_) Log("AUTO-READY: gave up after 60 tries; run lr_ue_init / lr_unlock / lr_rank_sync manually");
        }
        if (kick_modal_pending_ && menu_ticks_ == 3) { kick_modal_pending_ = false; ShowKickModal(); }
        if (was_in_game_ && menu_ticks_ == 3 && local_match_active_ && !q_active_) { AbandonLoss("main menu"); local_match_active_ = false; Log("AUTO-READY: left the local match -> local_match_active_ = false (freeplay/exhibition stay offline-style)"); }
        if (was_in_game_ && menu_ticks_ == 3 && rq_patch_addr_ && !q_active_) RequeuePatch(false);
        if (was_in_game_ && menu_ticks_ == 3 && fin_patch_addr_) { ++fin_gen_; FinishPatch(false); }
        if (auto_done_ && was_in_game_ && menu_ticks_ == 3) { was_in_game_ = false; RankSync(); Log("AUTO-READY: back in menus after a match -> rank re-synced"); }
    }
    gameWrapper->SetTimeout([this](GameWrapper*) { AutoReady(); }, 1.0f);
}

void LocalRankedPlugin::UnhookAll() {
    for (auto& h : hooked_) { gameWrapper->UnhookEvent(h); gameWrapper->UnhookEventPost(h); }
    Log("unhooked " + std::to_string(hooked_.size()));
    hooked_.clear();
}

void LocalRankedPlugin::onUnload() {
    if (cancel_patch_addr_) { WrRaw(cancel_patch_addr_, cancel_patch_orig_, 2); cancel_patch_addr_ = 0; }
    if (forfeit_patch_addr_) { WrRaw(forfeit_patch_addr_, forfeit_patch_orig_, 2); forfeit_patch_addr_ = 0; }
    if (qcancel_patch_addr_) { WrRaw(qcancel_patch_addr_, qcancel_patch_orig_, 2); qcancel_patch_addr_ = 0; }
    if (rq_patch_addr_) { WrRaw(rq_patch_addr_, rq_patch_orig_, 2); rq_patch_addr_ = 0; }
    if (rq_mm_addr_) { WrRaw(rq_mm_addr_, rq_mm_orig_, 2); rq_mm_addr_ = 0; }
    if (fin_patch_addr_) { WrRaw(fin_patch_addr_, fin_patch_orig_, 2); fin_patch_addr_ = 0; }
    if (pause_patch_addr_) { WrRaw(pause_patch_addr_, pause_patch_orig_, 2); pause_patch_addr_ = 0; }
    if (chat_patch_addr_) { uint8_t z = 0; WrRaw(chat_patch_addr_, &z, 1); chat_patch_addr_ = 0; }
    alive_ = false;
    UnhookAll();
    Log("LocalRankedPlugin unloaded");
}

// ===================== UE3 object access =====================
bool LocalRankedPlugin::UeInit() {
    if (ue_ok_) return true;
    exe_ = (uintptr_t)GetModuleHandleA(nullptr);
    gobj_ = Rd<uintptr_t>(exe_ + 0x2476980); nobj_ = Rd<int>(exe_ + 0x2476988);
    ngn_ = Rd<int>(exe_ + 0x2476938 + 8);
    if (!gobj_ || nobj_ < 1000 || ngn_ < 1000) { Log("UeInit: header sanity failed"); return false; }
    // self-check against BakkesMod's own FName table: object[1].Name must match GetFNameByIndex
    for (int i = 0; i < ngn_; ++i) { std::string s; try { s = gameWrapper->GetFNameByIndex(i); } catch (...) { break; } if (!s.empty() && !name2idx_.count(s)) name2idx_[s] = (uint32_t)i; }
    uintptr_t o1 = Rd<uintptr_t>(gobj_ + 8);
    std::string n1 = o1 ? FName(Rd<uint32_t>(o1 + 0x48)) : "";
    Log("UeInit: objs=" + std::to_string(nobj_) + " names=" + std::to_string(ngn_) + " map=" + std::to_string(name2idx_.size()) + " obj[1]=" + n1);
    if (n1.empty()) return false;
    ue_ok_ = true;
    cls_node_ = FindClass("MenuTreeNode_Playlist_TA");
    off_nodeid_ = PropOffset(cls_node_, "NodeID"); off_plid_ = PropOffset(cls_node_, "PlaylistId"); off_pl_ = PropOffset(cls_node_, "Playlist");
    pl10_ = FindObject("GameSettingPlaylist_TA", "RankedSoloDuel"); pl11_ = FindObject("GameSettingPlaylist_TA", "RankedTeamDoubles");
    char b[300]; snprintf(b, sizeof b, "UeInit: node cls=%p NodeID@%d PlaylistId@%d Playlist@%d pl10=%p pl11=%p", (void*)cls_node_, off_nodeid_, off_plid_, off_pl_, (void*)pl10_, (void*)pl11_);
    Log(b);
    return true;
}
std::string LocalRankedPlugin::FName(uint32_t idx) { try { return gameWrapper->GetFNameByIndex((int)idx); } catch (...) { return ""; } }
uintptr_t LocalRankedPlugin::FindClass(const std::string& name) {
    auto ci = name2idx_.find("Class"); auto ni = name2idx_.find(name);
    if (ci == name2idx_.end() || ni == name2idx_.end()) return 0;
    for (int i = 0; i < nobj_; ++i) {
        uintptr_t o = Rd<uintptr_t>(gobj_ + (uintptr_t)i * 8); if (!o) continue;
        if (Rd<uint32_t>(o + 0x48) != ni->second) continue;
        uintptr_t k = Rd<uintptr_t>(o + 0x50);
        if (k && Rd<uint32_t>(k + 0x48) == ci->second) return o;
    }
    return 0;
}
std::vector<uintptr_t> LocalRankedPlugin::Instances(uintptr_t cls) {
    std::vector<uintptr_t> r; gobj_ = Rd<uintptr_t>(exe_ + 0x2476980); nobj_ = Rd<int>(exe_ + 0x2476988);
    for (int i = 0; i < nobj_; ++i) { uintptr_t o = Rd<uintptr_t>(gobj_ + (uintptr_t)i * 8); if (o && Rd<uintptr_t>(o + 0x50) == cls) r.push_back(o); }
    return r;
}
uintptr_t LocalRankedPlugin::FindObject(const std::string& cls, const std::string& name) {
    uintptr_t c = FindClass(cls); auto ni = name2idx_.find(name); if (!c || ni == name2idx_.end()) return 0;
    for (int i = 0; i < nobj_; ++i) { uintptr_t o = Rd<uintptr_t>(gobj_ + (uintptr_t)i * 8); if (o && Rd<uintptr_t>(o + 0x50) == c && Rd<uint32_t>(o + 0x48) == ni->second) return o; }
    return 0;
}
int LocalRankedPlugin::PropOffset(uintptr_t cls, const std::string& prop, uint32_t* bitmask) {
    auto ni = name2idx_.find(prop); if (ni == name2idx_.end()) return -1;
    for (uintptr_t c = cls; c; c = Rd<uintptr_t>(c + 0x80))
        for (uintptr_t p = Rd<uintptr_t>(c + 0x88); p; p = Rd<uintptr_t>(p + 0x60))
            if (Rd<uint32_t>(p + 0x48) == ni->second) { if (bitmask) *bitmask = Rd<uint32_t>(p + 0xC8); return Rd<int>(p + 0x98); }
    return -1;
}
std::string LocalRankedPlugin::NodeId(uintptr_t node) { return off_nodeid_ < 0 ? "" : FName(Rd<uint32_t>(node + off_nodeid_)); }

void LocalRankedPlugin::FixCompetitiveNode(uintptr_t node, const char* via) {
    std::string id = NodeId(node); int want = id == "OnesCompetitive" ? 10 : id == "TwosCompetitive" ? 11 : 0;
    if (!want) return;
    uintptr_t pl = want == 10 ? pl10_ : pl11_;
    int cur = Rd<int>(node + off_plid_); uintptr_t curp = Rd<uintptr_t>(node + off_pl_);
    if (cur != want) WrRaw(node + off_plid_, &want, 4);
    if (curp != pl) WrRaw(node + off_pl_, &pl, 8);
    char b[200]; snprintf(b, sizeof b, "UNLOCK %s node=%p %s PlaylistId %d->%d Playlist %p->%p", via, (void*)node, id.c_str(), cur, want, (void*)curp, (void*)pl);
    Log(b);
}

int LocalRankedPlugin::CompetitiveIdForGfx(uintptr_t gfx) {
    // GFxData_MenuTreeNode_TA.ProxyObject -> MenuTreeNode_Playlist_TA.NodeID
    static int offProxy = -2; if (offProxy == -2) offProxy = PropOffset(FindClass("GFxData_MenuTreeNode_Playlist_TA"), "ProxyObject");
    if (offProxy < 0) return 0;
    uintptr_t proxy = Rd<uintptr_t>(gfx + offProxy); if (!proxy || Rd<uintptr_t>(proxy + 0x50) != cls_node_) return 0;
    std::string id = NodeId(proxy);
    return id == "OnesCompetitive" ? 10 : id == "TwosCompetitive" ? 11 : 0;
}
int LocalRankedPlugin::RowCount() {
    uintptr_t rowCls = FindClass("GFxData_Playlist_TA"); int n = 0;
    for (uintptr_t o : Instances(rowCls)) if (FName(Rd<uint32_t>(o + 0x48)).rfind("Default__", 0) != 0) ++n;
    return n;
}
void LocalRankedPlugin::Unlock(bool on) {
    if (!on) { unlock_ = false; Log("unlock off (hooks stay registered but inactive)"); return; }
    if (!UeInit()) return;
    unlock_ = true;
    if (RowCount() == 0) InitRows();
    if (!ids_hooked_) {
        ids_hooked_ = true;
        std::string f1 = "Function TAGame.MenuTreeNode_Playlist_TA.OnGFxNodeSet";
        gameWrapper->HookEventWithCaller<ActorWrapper>(f1, [this](ActorWrapper caller, void*, std::string) {
            if (!unlock_) return;
            std::string id = NodeId(caller.memory_address); int want = id == "OnesCompetitive" ? 10 : id == "TwosCompetitive" ? 11 : 0;
            if (!want) return;
            if (RowCount() == 0) InitRows();
            int cur = Rd<int>(caller.memory_address + off_plid_);
            if (cur != want) WrRaw(caller.memory_address + off_plid_, &want, 4);
            Log("unlock: " + id + " PlaylistId " + std::to_string(cur) + " -> " + std::to_string(want));
        });
        std::string f2 = "Function TAGame.GFxData_MenuTreeNode_Playlist_TA.SetEnabled";
        gameWrapper->HookEventWithCaller<ActorWrapper>(f2, [this](ActorWrapper caller, void* params, std::string) {
            if (!unlock_ || !params || !CompetitiveIdForGfx(caller.memory_address)) return;
            uint32_t v = Rd<uint32_t>((uintptr_t)params); if (!(v & 1)) { v |= 1; WrRaw((uintptr_t)params, &v, 4); Log("unlock: SetEnabled(false) -> true"); }
        });
        std::string f3 = "Function TAGame.GFxData_MenuTreeNode_TA.SetBanner";
        gameWrapper->HookEventWithCaller<ActorWrapper>(f3, [this](ActorWrapper caller, void* params, std::string) {
            if (!unlock_ || !params || !CompetitiveIdForGfx(caller.memory_address)) return;
            uint8_t t = Rd<uint8_t>((uintptr_t)params); if (t != 0) { uint8_t z = 0; WrRaw((uintptr_t)params, &z, 1); Log("unlock: SetBanner(type " + std::to_string(t) + ") -> 0"); }
        });
        // red "THIS FEATURE HAS BEEN TEMPORARILY DISABLED" on the Competitive screen: UpdateOnlineStatus (every 2 s) ->
        // SetOnlineStatusError(str NewStatusError@0) (signature read from live memory 2026-12-08). Offline: make it empty (Count=0).
        std::string fOse = "Function TAGame.GFxData_OnlineMatch_TA.SetOnlineStatusError";
        gameWrapper->HookEventWithCaller<ActorWrapper>(fOse, [this](ActorWrapper, void* params, std::string) {
            if (!unlock_ || !params) return;
            uintptr_t s = (uintptr_t)params; int n = Rd<int>(s + 8);
            if (n <= 0) return;
            if (!status_err_logged_) { status_err_logged_ = true; const wchar_t* d = Rd<const wchar_t*>(s);
                std::wstring w = d ? std::wstring(d, (std::min)(n, 200)) : L""; Log("unlock: SetOnlineStatusError cleared ('" + std::string(w.begin(), w.end()) + "')"); }
            int z = 0; WrRaw(s + 8, &z, 4);
        });
        std::string f4 = "Function TAGame.MenuTreeNode_Playlist_TA.HandleFirstTimeClicked";
        gameWrapper->HookEventWithCallerPost<ActorWrapper>(f4, [this](ActorWrapper caller, void* params, std::string) {
            if (!unlock_ || !params) return;
            std::string id = NodeId(caller.memory_address);
            if (id != "OnesCompetitive" && id != "TwosCompetitive") return;
            uint32_t v = Rd<uint32_t>((uintptr_t)params); if (v & 1) { v &= ~1u; WrRaw((uintptr_t)params, &v, 4); Log("unlock: HandleFirstTimeClicked(" + id + ") true -> false"); }
        });
        // Play click on an unlocked competitive tile: the game's online privilege check fails offline (bHasRestriction),
        // so its callback never calls the real StartMatchmaking. We leave that untouched (no PsyNet queue request is made)
        // and start the local match ourselves instead.
        std::string f5 = "Function TAGame.MenuTreeNode_Playlist_TA.HandlePrivilegeCheck";
        gameWrapper->HookEventWithCaller<ActorWrapper>(f5, [this](ActorWrapper caller, void*, std::string) {
            if (!unlock_) return;
            std::string id = NodeId(caller.memory_address);
            int pl = id == "OnesCompetitive" ? 10 : id == "TwosCompetitive" ? 11 : 0;
            if (!pl) return;
            DWORD now = GetTickCount();
            if (q_active_ || now - last_play_ < 1000) { Log("PLAY: ignored repeat click on " + id); return; }   /* was 5 s: blocked re-queue right after CANCEL (user "queue cooldown"); one click fires this ~2x within 200 ms */
            last_play_ = now;
            Log("PLAY: " + id + " clicked -> local match playlist " + std::to_string(pl) + " (real StartMatchmaking not called)");
            QueueStart(pl);
        });
        hooked_.push_back(f1); hooked_.push_back(f2); hooked_.push_back(f3); hooked_.push_back(f4); hooked_.push_back(f5);
    }
    Log("unlock on: rows=" + std::to_string(RowCount()));
}

void LocalRankedPlugin::Trace(const std::string& fullName) {
    gameWrapper->HookEventWithCaller<ActorWrapper>(fullName, [this](ActorWrapper caller, void*, std::string n) {
        std::string extra; if (ue_ok_ && cls_node_) { std::string id = NodeId(caller.memory_address); if (!id.empty()) extra = " NodeID=" + id; }
        char b[64]; snprintf(b, sizeof b, " caller=%p", (void*)caller.memory_address); HookLine(n + b + extra, false);
    });
    hooked_.push_back(fullName);
}

// ===================== calling UFunctions (ProcessEvent = vtable slot 67; BakkesMod's detour sits there, so our own hooks see these calls) =====================
using ProcessEventFn = void(__fastcall*)(uintptr_t self, uintptr_t fn, void* parms, void* result);
static bool CallProcessEvent(uintptr_t obj, uintptr_t fn, void* parms) {
    __try {
        uintptr_t vt = *(uintptr_t*)obj; auto pe = (ProcessEventFn)*(uintptr_t*)(vt + 67 * 8);
        pe(obj, fn, parms, nullptr); return true;
    } __except (EXCEPTION_EXECUTE_HANDLER) { return false; }
}
uintptr_t LocalRankedPlugin::FindFunction(uintptr_t cls, const std::string& name) {
    auto ni = name2idx_.find(name); if (ni == name2idx_.end()) return 0;
    for (uintptr_t c = cls; c; c = Rd<uintptr_t>(c + 0x80))
        for (uintptr_t p = Rd<uintptr_t>(c + 0x88); p; p = Rd<uintptr_t>(p + 0x60))
            if (Rd<uint32_t>(p + 0x48) == ni->second) return p;
    return 0;
}
uintptr_t LocalRankedPlugin::LiveNode(const std::string& nodeId) {
    int gfx = PropOffset(cls_node_, "GFxNode"); uintptr_t best = 0;
    for (uintptr_t o : Instances(cls_node_)) {
        if (FName(Rd<uint32_t>(o + 0x48)).rfind("Default__", 0) == 0) continue;
        if (NodeId(o) != nodeId) continue;
        if (gfx >= 0 && Rd<uintptr_t>(o + gfx)) best = o;   // the live one has a GFx node bound
    }
    return best;
}
void LocalRankedPlugin::CallNode(const std::string& nodeId, const std::string& fname, const std::vector<uint8_t>* parms) {
    if (!UeInit()) return;
    uintptr_t node = LiveNode(nodeId); uintptr_t fn = FindFunction(cls_node_, fname);
    if (!node || !fn) { Log("call: node/function not found " + nodeId + " " + fname); return; }
    int frame = Rd<int>(fn + 0x90); std::vector<uint8_t> buf((std::max)(frame, 8), 0);
    if (parms) memcpy(buf.data(), parms->data(), (std::min)(parms->size(), buf.size()));
    bool ok = CallProcessEvent(node, fn, buf.data());
    char b[200]; snprintf(b, sizeof b, "call %s.%s node=%p frame=%d -> %s", nodeId.c_str(), fname.c_str(), (void*)node, frame, ok ? "returned" : "EXCEPTION");
    Log(b);
}
void LocalRankedPlugin::ActivePlaylist(const std::string& nodeId, int playlistId) {
    if (!UeInit()) return;
    auto ni = name2idx_.find(nodeId); if (ni == name2idx_.end()) { Log("active: unknown NodeID"); return; }
    std::vector<uint8_t> b(48, 0);
    uint32_t nameIdx = ni->second, num = 0; memcpy(b.data(), &nameIdx, 4); memcpy(b.data() + 4, &num, 4);   // NodeID FName {index, number}
    memcpy(b.data() + 8, &playlistId, 4);                    // Playlist (id)
    uint32_t comp = 1; memcpy(b.data() + 44, &comp, 4);      // bCompetitive
    CallNode(nodeId, "HandleActivePlaylistUpdated", &b);
}

uintptr_t LocalRankedPlugin::LiveInstance(const std::string& cls) {
    uintptr_t k = FindClass(cls); if (!k) return 0;
    auto ni = name2idx_.find(cls);
    for (uintptr_t o : Instances(k)) if (ni != name2idx_.end() && Rd<uint32_t>(o + 0x48) == ni->second) return o;   // live instance is named like its class
    return 0;
}
void LocalRankedPlugin::InitRows() {
    if (!UeInit()) return;
    uintptr_t shell = LiveInstance("GFxShell_TA"), dl = LiveInstance("DownloadedPlaylistsData_X"), skill = LiveInstance("SyncedSkillData_X");
    uintptr_t fn = FindFunction(FindClass("GFxShell_TA"), "InitPlaylistSkills");
    char b[260]; snprintf(b, sizeof b, "init_rows: shell=%p downloaded=%p skill=%p fn=%p", (void*)shell, (void*)dl, (void*)skill, (void*)fn); Log(b);
    if (!shell || !dl || !fn) return;
    std::vector<uint8_t> parms((std::max)(Rd<int>(fn + 0x90), 24), 0);
    memcpy(parms.data(), &shell, 8); memcpy(parms.data() + 8, &dl, 8); memcpy(parms.data() + 16, &skill, 8);
    bool ok = CallProcessEvent(shell, fn, parms.data());
    uintptr_t rowCls = FindClass("GFxData_Playlist_TA"); int idOff = PropOffset(rowCls, "Id");
    std::string ids; int n = 0;
    for (uintptr_t o : Instances(rowCls)) { if (FName(Rd<uint32_t>(o + 0x48)).rfind("Default__", 0) == 0) continue; ++n; ids += std::to_string(Rd<int>(o + idOff)) + " "; }
    Log(std::string("init_rows: ") + (ok ? "returned" : "EXCEPTION") + ", rows=" + std::to_string(n) + " ids: " + ids);
}

void LocalRankedPlugin::SetNodeInt(const std::string& nodeId, const std::string& prop, int value) {
    if (!UeInit()) return;
    uintptr_t node = LiveNode(nodeId); int off = PropOffset(cls_node_, prop);
    if (!node || off < 0) { Log("setint: not found " + nodeId + "." + prop); return; }
    int old = Rd<int>(node + off); WrRaw(node + off, &value, 4);
    Log("setint " + nodeId + "." + prop + " " + std::to_string(old) + " -> " + std::to_string(value));
}

// ===================== Play button -> local match =====================
void LocalRankedPlugin::LogT(const std::string& line) {   // thread-safe: file only
    std::lock_guard<std::mutex> g(mtx_);
    if (plugin_log_.is_open()) { plugin_log_ << Stamp() << ' ' << line << '\n'; plugin_log_.flush(); }
}
int LocalRankedPlugin::SelectedCompetitive() {
    uintptr_t rowCls = FindClass("GFxData_Playlist_TA"); uint32_t mask = 0; int selOff = PropOffset(rowCls, "bSelected", &mask), idOff = PropOffset(rowCls, "Id");
    for (uintptr_t o : Instances(rowCls)) {
        if (FName(Rd<uint32_t>(o + 0x48)).rfind("Default__", 0) == 0) continue;
        int id = Rd<int>(o + idOff);
        if ((id == 10 || id == 11) && (Rd<uint32_t>(o + selOff) & mask)) return id;
    }
    return 0;
}
void LocalRankedPlugin::LaunchLocalMatch(int playlist) {
    // Phase 5A fix: a launch must never run before the ranked hooks exist (else the match is plain Offline: no Finding Player,
    // no ranked post-match). Live case 2026-12-06: plugin reloaded in freeplay, hooks registered 0.7 s after StartCommand.
    if ((!ranked_init_hooked_ || !match_end_hooked_ || !have_uid_) && UeInit()) { Log("launch: ranked hooks missing -> RankSync before launch"); RankSync(); }
    std::string root = root_;
    LoadLocalProfile(); int myMmr = (int)(playlist == 10 ? profile_.m1.mmr : profile_.m2.mmr);
    match_end_done_ = false; local_match_active_ = true; local_pl_ = playlist; ranked_loaded_ = false;
    std::thread([this, playlist, root, myMmr]() {
        std::string py = root + "/.venv/Scripts/python.exe";
        std::string cmd = "\"" + py + "\" -m meta_agent.roll_match " + std::to_string(playlist) + " " + std::to_string(myMmr);
        STARTUPINFOA si{}; si.cb = sizeof si; si.dwFlags = STARTF_USESHOWWINDOW; si.wShowWindow = SW_HIDE; PROCESS_INFORMATION pi{};
        std::vector<char> buf(cmd.begin(), cmd.end()); buf.push_back(0);
        if (!CreateProcessA(nullptr, buf.data(), nullptr, nullptr, FALSE, CREATE_NO_WINDOW, nullptr, root.c_str(), &si, &pi)) { LogT("roll: CreateProcess failed"); return; }
        DWORD w = WaitForSingleObject(pi.hProcess, 15000); DWORD code = 1; GetExitCodeProcess(pi.hProcess, &code); CloseHandle(pi.hProcess); CloseHandle(pi.hThread);
        if (w != WAIT_OBJECT_0 || code != 0) { LogT("roll: failed code=" + std::to_string(code)); return; }
        std::string err;
        bool ok = rlbridge::SendStartMatch(root + "/runtime/current_match.toml", &err);
        LogT(std::string("bridge: StartCommand ") + (ok ? "sent" : "FAILED " + err));
        if (ok) { auto cv = cvarManager->getCvar("lr_ranked_playlist"); if (cv && cv.getBoolValue()) gameWrapper->SetTimeout([this, playlist](GameWrapper*) { ApplyRankedPlaylist(playlist, 0); }, 1.0f); }
    }).detach();
}
void LocalRankedPlugin::HookPlay() {
    if (play_hooked_) return; play_hooked_ = true;
    std::string full = "Function TAGame.GFxData_Matchmaking_TA.StartMatchmaking";
    gameWrapper->HookEventWithCaller<ActorWrapper>(full, [this](ActorWrapper, void* params, std::string) {
        int forced = params ? Rd<int>((uintptr_t)params) : -1; int sel = SelectedCompetitive();
        int pl = (forced == 10 || forced == 11) ? forced : sel;
        Log("PLAY: StartMatchmaking forced=" + std::to_string(forced) + " selectedRow=" + std::to_string(sel) + " -> playlist " + std::to_string(pl));
        if (unlock_ && (pl == 10 || pl == 11)) QueueStart(pl);
    });
    hooked_.push_back(full);
}

// ===================== skill getters (tiles + scoreboard) =====================
static std::string NetIdStr(uintptr_t id) {   // UniqueNetId: Uid@0 EpicAccountId(FString)@48 Platform@64
    std::string e; uintptr_t sp = Rd<uintptr_t>(id + 48); int n = Rd<int>(id + 56);
    if (sp && n > 0 && n < 80) { std::vector<wchar_t> w(n + 1, 0); RdRaw(sp, w.data(), n * 2); for (int i = 0; i < n && w[i]; ++i) e += (char)w[i]; }
    char b[160]; snprintf(b, sizeof b, "uid=%llx plat=%d epic=%s%s", (unsigned long long)Rd<uint64_t>(id), (int)Rd<uint8_t>(id + 64), e.substr(0, 4).c_str(), e.empty() ? "" : "..."); return b;
}
void LocalRankedPlugin::TraceSkill() {
    if (skill_traced_) return; skill_traced_ = true;
    struct F { const char* name; int retOff; bool isStruct; } fs[] = {
        {"GetUpdatedPlayerRating", 80, true}, {"GetPlayerRating", 80, true}, {"GetPlayerMMR", 76, false}, {"GetPlayerConservativeMMR", 76, false}, {"GetHighestSkillTier", 72, false}};
    for (auto& f : fs) {
        std::string full = std::string("Function ProjectX.OnlineGameSkill_X.") + f.name; F ff = f;
        gameWrapper->HookEventWithCallerPost<ActorWrapper>(full, [this, ff](ActorWrapper, void* params, std::string) {
            if (!params) return; uintptr_t p = (uintptr_t)params;
            int playlist = std::string(ff.name) == "GetHighestSkillTier" ? -1 : Rd<int>(p + 72);
            char b[300];
            if (ff.isStruct) snprintf(b, sizeof b, "SKILL %s pl=%d %s -> tier=%d div=%d played=%d place=%d mmr=%.1f mu=%.2f sigma=%.2f", ff.name, playlist, NetIdStr(p).c_str(),
                Rd<int>(p + ff.retOff + 8), Rd<int>(p + ff.retOff + 12), Rd<int>(p + ff.retOff + 16), Rd<int>(p + ff.retOff + 20), Rd<float>(p + ff.retOff + 28), Rd<float>(p + ff.retOff), Rd<float>(p + ff.retOff + 4));
            else snprintf(b, sizeof b, "SKILL %s pl=%d %s -> %.2f", ff.name, playlist, NetIdStr(p).c_str(), ff.name == std::string("GetHighestSkillTier") ? (double)Rd<int>(p + ff.retOff) : (double)Rd<float>(p + ff.retOff));
            LogT(b);
        });
        hooked_.push_back(full);
    }
    Log("skill trace on");
}
void LocalRankedPlugin::UpdateRowSkill() {   // run the game's own UpdateSkillData on the two competitive rows
    if (!UeInit()) return;
    uintptr_t rowCls = FindClass("GFxData_Playlist_TA"); uintptr_t fn = FindFunction(rowCls, "UpdateSkillData"); int idOff = PropOffset(rowCls, "Id"); int n = 0; uint32_t flagMask = 0; int flagOff = PropOffset(rowCls, "bPlayerSkillsUpdated", &flagMask);
    for (uintptr_t o : Instances(rowCls)) {
        if (FName(Rd<uint32_t>(o + 0x48)).rfind("Default__", 0) == 0) continue;
        int id = Rd<int>(o + idOff); if (id != 10 && id != 11) continue;
        if (flagOff >= 0) { uint32_t v = Rd<uint32_t>(o + flagOff); v &= ~flagMask; WrRaw(o + flagOff, &v, 4); }   // force UpdateSkillData to re-query (it skips when bPlayerSkillsUpdated is set)
        std::vector<uint8_t> parms((std::max)(Rd<int>(fn + 0x90), 8), 0); CallProcessEvent(o, fn, parms.data()); ++n;
    }
    Log("update_row_skill: called UpdateSkillData on " + std::to_string(n) + " rows");
}

// ===================== local profile + skill spoof =====================
static std::string RawEpic(uintptr_t id) {
    std::string e; uintptr_t sp = Rd<uintptr_t>(id + 48); int n = Rd<int>(id + 56);
    if (sp && n > 0 && n < 80) { std::vector<wchar_t> w(n + 1, 0); RdRaw(sp, w.data(), n * 2); for (int i = 0; i < n && w[i]; ++i) e += (char)w[i]; }
    return e;
}
void LocalRankedPlugin::LoadLocalProfile() { lr::LoadProfile(root_ + "/data/player_profile.json", profile_); }
void LocalRankedPlugin::SaveLocalProfile() { lr::SaveProfile(root_ + "/data/player_profile.json", profile_); }
static int GameTier(const lr::ModeProfile& m) { return m.placement >= 10 ? m.tier + 1 : 0; }   // ASSUMPTION: game tier 0 = unranked, 1 = Bronze I ... 22 = SSL (verified visually below)
void LocalRankedPlugin::FillRating(uintptr_t r, int playlist, bool updated) {
    const lr::ModeProfile& m = playlist == 10 ? profile_.m1 : profile_.m2;
    float sigma = (float)m.sigma, mmr = (float)m.mmr, mu = (mmr - 100.f) / 20.f;    // verified: game shows MMR = mu*20+100 (tile label 361 for mu 13.04, 160 for mu 3.0; GetMMR(mu,sigma) returns mu)
    int tier = GameTier(m), div = m.division, played = m.wins + m.losses, place = (std::min)(m.placement, 10), zero = 0;
    WrRaw(r + 0, &mu, 4); WrRaw(r + 4, &sigma, 4); WrRaw(r + 8, &tier, 4); WrRaw(r + 12, &div, 4); WrRaw(r + 16, &played, 4); WrRaw(r + 20, &place, 4); WrRaw(r + 24, &zero, 4);
float pmPrev = 0; (void)pmPrev;
    WrRaw(r + 28, &mu, 4); WrRaw(r + 32, &playlist, 4);   // MMR field is mu-scale too: game shows field*20+100 (tile showed 22915 for raw 1140.7, 2026-12-06)
    if (updated) {                                                   // previous rating (pre-match snapshot if we have one, else current)
        bool usePrev = prev_valid_ && playlist == prev_pl_; int pt = usePrev ? prev_tier_ : tier, pd = usePrev ? prev_div_ : div; float pm = (float)(((usePrev ? prev_mmr_ : (double)mmr) - 100.0) / 20.0);
        WrRaw(r + 112, &mu, 4); WrRaw(r + 116, &sigma, 4); WrRaw(r + 120, &pt, 4); WrRaw(r + 124, &pd, 4); WrRaw(r + 128, &pm, 4);
    }
}
void LocalRankedPlugin::HookSkillSpoof() {
    if (spoof_hooked_) return; spoof_hooked_ = true;
    local_epic_ = gameWrapper->GetEpicID();
    LoadLocalProfile();
    std::string a = "Function ProjectX.OnlineGameSkill_X.GetUpdatedPlayerRating", b = "Function ProjectX.OnlineGameSkill_X.GetPlayerRating";
    gameWrapper->HookEventWithCallerPost<ActorWrapper>(a, [this](ActorWrapper caller, void* params, std::string) {
        if (!params) return; uintptr_t p = (uintptr_t)params; int pl = Rd<int>(p + 72);
        if (!have_uid_ && Rd<uint8_t>(p + 64) == 11 && RawEpic(p) == local_epic_) { RdRaw(p, local_uid_, 72); have_uid_ = true; skill_obj_ = caller.memory_address; Log("captured local UniqueNetId + skill object"); }
        if (RawEpic(p) == local_epic_ && (pl == 10 || pl == 11)) { char gb[200]; snprintf(gb, sizeof gb, "GETTER GetUpdatedPlayerRating pl=%d native result: tier=%d div=%d played=%d place=%d mmr=%.1f mu=%.2f sigma=%.2f", pl, Rd<int>(p + 88), Rd<int>(p + 92), Rd<int>(p + 96), Rd<int>(p + 100), Rd<float>(p + 108), Rd<float>(p + 80), Rd<float>(p + 84)); LogT(gb); }
        if (!spoof_) return;
        if ((pl == 10 || pl == 11) && RawEpic(p) == local_epic_) FillRating(p + 80, pl, true);
    });
    gameWrapper->HookEventWithCallerPost<ActorWrapper>(b, [this](ActorWrapper, void* params, std::string) {
        if (!spoof_ || !params) return; uintptr_t p = (uintptr_t)params; int pl = Rd<int>(p + 72);
        if ((pl == 10 || pl == 11) && RawEpic(p) == local_epic_) FillRating(p + 80, pl, false);
    });
    hooked_.push_back(a); hooked_.push_back(b);
    Log("spoof hooks registered; local epic id len=" + std::to_string(local_epic_.size()));
}

// Populate the game's own skill cache by calling OnlineGameSkill_X.CacheSkill(UpdatedPlayerSkillRating@0, int Playlist@136) (frame 140) via ProcessEvent.
void LocalRankedPlugin::CacheLocalSkill() {
    if (!UeInit()) return;
    if (!have_uid_ || !skill_obj_) { Log("cache_skill: no captured UniqueNetId yet (run lr_spoof then lr_update_skill first)"); return; }
    LoadLocalProfile();
    uintptr_t cls = Rd<uintptr_t>(skill_obj_ + 0x50); uintptr_t fn = FindFunction(cls, "CacheSkill");
    if (!fn) { Log("cache_skill: CacheSkill not found on " + FName(Rd<uint32_t>(cls + 0x48))); return; }
    int frame = (std::max)(Rd<int>(fn + 0x90), 140);
    for (int pl : {10, 11}) {
        std::vector<uint8_t> parms(frame, 0); uintptr_t b = (uintptr_t)parms.data();
        FillRating(b, pl, true);
        memcpy(parms.data() + 40, local_uid_, 72);
        // the captured FString buffer was freed after the original call: point at our own persistent buffer (the engine deep-copies it into the cache)
        epic_w_.assign(local_epic_.begin(), local_epic_.end()); epic_w_.push_back(0);
        *(uintptr_t*)(parms.data() + 40 + 48) = (uintptr_t)epic_w_.data(); *(int*)(parms.data() + 40 + 56) = (int)epic_w_.size(); *(int*)(parms.data() + 40 + 60) = (int)epic_w_.size();
        *(int*)(parms.data() + 136) = pl;
        bool ok = CallProcessEvent(skill_obj_, fn, parms.data());
        Log("cache_skill: playlist " + std::to_string(pl) + " via " + FName(Rd<uint32_t>(cls + 0x48)) + " ok=" + std::to_string(ok));
    }
}

// ===================== natural match end -> local MMR -> native skill update =====================
static std::map<std::string, std::string> ReadKV(const std::string& path) {
    std::map<std::string, std::string> m; std::ifstream f(path); std::string l;
    while (std::getline(f, l)) { while (!l.empty() && (l.back() == (char)13 || l.back() == ' ')) l.pop_back(); auto e = l.find('='); if (e != std::string::npos) m[l.substr(0, e)] = l.substr(e + 1); }
    return m;
}
static std::vector<std::string> SplitBar(const std::string& s) { std::vector<std::string> r; std::string t; for (char ch : s) { if (ch == '|') { r.push_back(t); t.clear(); } else t += ch; } r.push_back(t); return r; }

void LocalRankedPlugin::RankSync() {
    if (!UeInit()) return;
    HookRankedInit(); HookMatchEnd(); HookSkillSpoof(); spoof_ = false;                               // getter hook captures the local UniqueNetId (no return-value writing needed any more)
    if (!have_uid_) UpdateRowSkill();
    CacheLocalSkill(); UpdateRowSkill();
    LoadLocalProfile();
    int peak = (std::max)(profile_.m1.placement >= 10 ? profile_.m1.peakTier + 1 : 0, profile_.m2.placement >= 10 ? profile_.m2.peakTier + 1 : 0);   // game tier numbering (1 = Bronze I)
    int level = peak > 0 ? (peak - 1) / 3 + 1 : 0;                    // Bronze=1 .. Champion=6, GC=7, SSL=8 (ASSUMED mapping; check the header label on screen)
    SetSeasonReward(level, (std::min)(10, profile_.m1.wins + profile_.m2.wins));
}

void LocalRankedPlugin::HookMatchEnd() {
    if (match_end_hooked_) return; match_end_hooked_ = true;
    std::string a = "Function TAGame.GameEvent_Soccar_TA.EventMatchEnded", b = "Function TAGame.GameEvent_Soccar_TA.OnMatchEnded";
    gameWrapper->HookEventWithCallerPost<ActorWrapper>(a, [this](ActorWrapper, void* params, std::string) { if (params) OnMatchEnd(Rd<uintptr_t>((uintptr_t)params), "EventMatchEnded"); });
    gameWrapper->HookEventWithCallerPost<ActorWrapper>(b, [this](ActorWrapper caller, void*, std::string) { OnMatchEnd(caller.memory_address, "OnMatchEnded"); });
    hooked_.push_back(a); hooked_.push_back(b);
    Log("match-end hooks registered");
}

// User 2026-12-12: leaving a local ranked match before it ends (before any forfeit) = a loss, like an online abandon.
// Runs when the leave is noticed (main menu / freeplay load) with the match entered and no MATCH END applied yet.
// Same MMR math as a normal loss (lr::ApplyResult won=false); history row gets "abandoned":true.
void LocalRankedPlugin::AbandonLoss(const char* where) {
    if (match_end_done_ || !local_match_active_ || !ranked_loaded_) return;
    match_end_done_ = true; ranked_loaded_ = false;
    auto kv = ReadKV(root_ + "/runtime/match_summary.txt");
    if (kv.empty() || !kv.count("playlist") || !kv.count("mate_avg_mmr") || !kv.count("opp_avg_mmr")) { Log("abandon: no runtime/match_summary.txt -> no MMR change"); return; }
    int pl = std::stoi(kv["playlist"]);
    LoadLocalProfile(); lr::ModeProfile& m = pl == 10 ? profile_.m1 : profile_.m2;
    double mate = std::stod(kv["mate_avg_mmr"]), oppAvg = std::stod(kv["opp_avg_mmr"]), teamAvg = mate > 0 ? (m.mmr + mate) / 2.0 : m.mmr;
    lr::Rank before{m.tier, m.division};
    lr::Update u = lr::ApplyResult(m, pl, false, teamAvg, oppAvg);
    SaveLocalProfile();
    lr::Rank after{m.tier, m.division};
    char hb[700]; snprintf(hb, sizeof hb, "{\"ts\":%lld,\"playlist\":%d,\"won\":false,\"abandoned\":true,\"mmr_before\":%.1f,\"mmr_after\":%.1f,\"delta\":%.1f,\"rank_before\":\"%s\",\"rank_after\":\"%s\",\"team_avg\":%.1f,\"opp_avg\":%.1f,\"opp0\":\"%s\"}",
        (long long)time(nullptr), pl, u.prev, u.next, u.delta, lr::RankString(before).c_str(), lr::RankString(after).c_str(), teamAvg, oppAvg, kv.count("opp0") ? kv["opp0"].c_str() : "");
    lr::AppendHistory(root_ + "/data/match_history.jsonl", hb);
    Log(std::string("ABANDON (left to ") + where + "): LOSS mmr " + std::to_string((int)std::lround(u.prev)) + " -> " + std::to_string((int)std::lround(u.next)) + " (" + std::to_string(u.delta) + ") " + lr::RankString(before) + " -> " + lr::RankString(after));
    CacheLocalSkill(); UpdateRowSkill();
}

void LocalRankedPlugin::OnMatchEnd(uintptr_t ge, const char* via) {
    if (match_end_done_ || !local_match_active_ || !ge) return;
    auto kv = ReadKV(root_ + "/runtime/match_summary.txt");
    if (kv.empty()) { Log("match_end: no runtime/match_summary.txt"); return; }
    uintptr_t win = Rd<uintptr_t>(ge + 2600);                        // GameEvent_Soccar_TA.MatchWinner (Team_TA*)
    if (!win) win = Rd<uintptr_t>(ge + 2592);                        // GameWinner
    if (!win) {   // forfeit: the game sets neither MatchWinner nor GameWinner (seen live 2026-12-07); the team with Team_TA.bForfeit lost
        uintptr_t gcls = FindClass("GameEvent_Soccar_TA"), tcls = FindClass("Team_TA"); uint32_t fm = 0; int to = gcls ? PropOffset(gcls, "Teams") : -1, fo = tcls ? PropOffset(tcls, "bForfeit", &fm) : -1;
        if (to >= 0 && fo >= 0 && fm) { uintptr_t arr = Rd<uintptr_t>(ge + to); int cnt = Rd<int>(ge + to + 8); uintptr_t lost = 0, other = 0;
            for (int i = 0; i < cnt && arr; ++i) { uintptr_t t = Rd<uintptr_t>(arr + 8 * i); if (!t) continue; if (Rd<uint32_t>(t + fo) & fm) lost = t; else other = t; }
            if (lost && other) { win = other; Log("match_end: forfeit by team " + std::to_string(Rd<int>(lost + 640)) + " -> winner team " + std::to_string(Rd<int>(other + 640))); } }
    }
    if (!win) { Log(std::string("match_end via ") + via + ": winner not set yet"); return; }
    match_end_done_ = true; local_match_active_ = false;
    rq_pl_ = local_pl_; RequeuePatch(true);
    {   // Offline, GameEvent_TA.Finished.OnGameStateTimeLapsed (after FinishTime = 60 s, read live) loads a NEW match. Online the server
        // ends it and you land in the main menu with the 'match has concluded' box: block the offline restart and do that ourselves.
        FinishPatch(true); uintptr_t gc = FindClass("GameEvent_TA"); int fo = gc ? PropOffset(gc, "FinishTime") : -1; int ft = fo >= 0 ? Rd<int>(ge + fo) : 60; if (ft <= 0 || ft > 600) ft = 60;
        int g = ++fin_gen_; Log("post_match: FinishTime " + std::to_string(ft) + " s -> then main menu + MatchHasConcluded");
        gameWrapper->SetTimeout([this, g](GameWrapper*) { if (g != fin_gen_ || !fin_patch_addr_ || !match_end_done_) return;
            std::string lm = gameWrapper->GetCurrentMap(); for (auto& ch : lm) ch = (char)tolower((unsigned char)ch);
            if (lm.find("menu") != std::string::npos || gameWrapper->IsInFreeplay() || !RankedGameLoaded()) {   // left the post-match (e.g. straight to freeplay): no kick
                Log("post_match: FinishTime elapsed but no longer in the ranked post-match -> nothing to do"); if (!q_active_) RequeuePatch(false); FinishPatch(false); return; }
            // GFxShell_TA.HandleConnectionError(MessageType@0, Title@8, Message@24): stores the pending error the main menu shows as the '?' box
            // (same path as a server disconnect; empty Title -> the game's DefaultDisconnectionTitle, per its bytecode)
            uintptr_t sc = FindClass("GFxShell_TA"); uintptr_t fn = sc ? FindFunction(sc, "HandleConnectionError") : 0; std::wstring ti = L"", msg = L"Match has concluded.";
            if (fn) for (uintptr_t o : Instances(sc)) { if (FName(Rd<uint32_t>(o + 0x48)).rfind("Default__", 0) == 0) continue;
                struct FS { const wchar_t* d; int n, m; }; FS t{ ti.c_str(), 0, 0 }, m{ msg.c_str(), (int)msg.size() + 1, (int)msg.size() + 1 };
                std::vector<uint8_t> p((std::max)(Rd<int>(fn + 0x90), 48), 0); p[0] = 4; memcpy(p.data() + 8, &t, 16); memcpy(p.data() + 24, &m, 16); CallProcessEvent(o, fn, p.data()); }
            Log("post_match: FinishTime elapsed -> 'Match has concluded.' + main menu"); cvarManager->executeCommand("unreal_command disconnect"); }, (float)ft); }
   // PLAY AGAIN on the ranked post-match screen -> fake queue (not the real StartMatchmaking)
    int widx = Rd<int>(win + 640), wscore = Rd<int>(win + 636);       // Team_TA.TeamIndex / Score
    int pl = std::stoi(kv["playlist"]); bool won = widx == std::stoi(kv["human_team"]);
    LoadLocalProfile(); lr::ModeProfile& m = pl == 10 ? profile_.m1 : profile_.m2;
    prev_tier_ = GameTier(m); prev_div_ = m.division; prev_mmr_ = m.mmr; prev_valid_ = true; prev_pl_ = pl;
    double mate = std::stod(kv["mate_avg_mmr"]), oppAvg = std::stod(kv["opp_avg_mmr"]), teamAvg = mate > 0 ? (m.mmr + mate) / 2.0 : m.mmr;
    lr::Rank before{m.tier, m.division};
    lr::Update u = lr::ApplyResult(m, pl, won, teamAvg, oppAvg);
    SaveLocalProfile();
    lr::Rank after{m.tier, m.division};
    char hb[900]; snprintf(hb, sizeof hb, "{\"ts\":%lld,\"playlist\":%d,\"won\":%s,\"winner_team\":%d,\"winner_score\":%d,\"mmr_before\":%.1f,\"mmr_after\":%.1f,\"delta\":%.1f,\"rank_before\":\"%s\",\"rank_after\":\"%s\",\"team_avg\":%.1f,\"opp_avg\":%.1f,\"promoted\":%s,\"demoted\":%s,\"division_up\":%s,\"division_down\":%s,\"opp0\":\"%s\"}",
        (long long)time(nullptr), pl, won ? "true" : "false", widx, wscore, u.prev, u.next, u.delta, lr::RankString(before).c_str(), lr::RankString(after).c_str(), teamAvg, oppAvg,
        u.promoted ? "true" : "false", u.demoted ? "true" : "false", u.divisionUp ? "true" : "false", u.divisionDown ? "true" : "false", kv.count("opp0") ? kv["opp0"].c_str() : "");
    lr::AppendHistory(root_ + "/data/match_history.jsonl", hb);
    Log(std::string("MATCH END via ") + via + ": " + (won ? "WIN" : "LOSS") + " mmr " + std::to_string((int)std::lround(u.prev)) + " -> " + std::to_string((int)std::lround(u.next)) + " (" + std::to_string(u.delta) + ") " + lr::RankString(before) + " -> " + lr::RankString(after) + (u.promoted ? " PROMOTED" : "") + (u.demoted ? " DEMOTED" : "") + (u.divisionUp ? " DIVISION-UP" : "") + (u.divisionDown ? " DIVISION-DOWN" : ""));
    // put the new rating into the game's own skill cache, then let the game's own post-match handler fire (EventPlayerSkillUpdated -> promotion UI)
    CacheLocalSkill(); UpdateRowSkill();
    if (have_uid_) {
        uintptr_t fn = FindFunction(Rd<uintptr_t>(ge + 0x50), "HandlePlayerSkillUpdated");
        if (fn) {
            std::vector<uint8_t> parms((std::max)(Rd<int>(fn + 0x90), 216), 0);
            memcpy(parms.data(), local_uid_, 72);
            epic_w_.assign(local_epic_.begin(), local_epic_.end()); epic_w_.push_back(0);
            for (int off : {0, 72 + 40}) { *(uintptr_t*)(parms.data() + off + 48) = (uintptr_t)epic_w_.data(); *(int*)(parms.data() + off + 56) = (int)epic_w_.size(); *(int*)(parms.data() + off + 60) = (int)epic_w_.size(); }
            FillRating((uintptr_t)parms.data() + 72, pl, true); memcpy(parms.data() + 72 + 40, local_uid_, 40 + 0); memcpy(parms.data() + 72 + 40, local_uid_, 72);
            *(uintptr_t*)(parms.data() + 72 + 40 + 48) = (uintptr_t)epic_w_.data(); *(int*)(parms.data() + 72 + 40 + 56) = (int)epic_w_.size(); *(int*)(parms.data() + 72 + 40 + 60) = (int)epic_w_.size();
            bool ok = CallProcessEvent(ge, fn, parms.data());
            Log(std::string("HandlePlayerSkillUpdated called ok=") + std::to_string(ok));
        } else Log("HandlePlayerSkillUpdated not found");
    } else Log("match_end: local UniqueNetId not captured; run lr_rank_sync first");
    RankedPostMatch(pl, u.prev, u.next, u.delta, won, kv);
    auto rcv = cvarManager->getCvar("lr_ranked_postgame");
    if (rcv && rcv.getBoolValue()) {
        uintptr_t gcls = Rd<uintptr_t>(ge + 0x50); int mtcOff = PropOffset(gcls, "MatchTypeClass"); uintptr_t rk = FindClass("MatchType_PublicRanked_TA"); uintptr_t fn = FindFunction(gcls, "CreateMatchType");
        if (mtcOff >= 0 && rk && fn) {
            WrRaw(ge + mtcOff, &rk, 8); std::vector<uint8_t> parms((std::max)(Rd<int>(fn + 0x90), 16), 0);
            bool ok = CallProcessEvent(ge, fn, parms.data()); Log(std::string("ranked_postgame: MatchTypeClass -> MatchType_PublicRanked_TA, CreateMatchType ok=") + std::to_string(ok));
        } else Log("ranked_postgame: MatchTypeClass/CreateMatchType not resolved");
    }
    auto cv = cvarManager->getCvar("lr_reveal_archetype");
    if (cv && cv.getBoolValue()) {
        std::string text;
        for (int i = 0; i < 4; ++i) {
            auto it = kv.find("opp" + std::to_string(i)); if (it == kv.end()) break; auto f = SplitBar(it->second);
            if (f.size() >= 5) text += std::string(text.empty() ? "" : "; ") + "Opponent: " + f[0] + " [Archetype #" + f[1].substr(f[1].size() > 1 ? 1 : 0) + ": " + f[2] + " | " + f[4] + " MMR]";
        }
        char dl[40]; snprintf(dl, sizeof dl, " (%+.0f MMR)", u.delta); text += dl;
        Log("REVEAL " + text); gameWrapper->Toast("Local Ranked", text, "default", 10.0f);
    }
}

void LocalRankedPlugin::MmrProbe() {   // GetMMR(Mu@0,Sigma@4)->float@8 ; GetConservativeMMR same layout (signatures from UE3_SIGNATURES_GENERATED.md)
    if (!UeInit() || !skill_obj_) { Log("mmr_probe: need lr_rank_sync first"); return; }
    uintptr_t cls = Rd<uintptr_t>(skill_obj_ + 0x50);
    const char* names[] = {"GetMMR", "GetConservativeMMR"}; float pairs[][2] = {{13.04f, 2.5f}, {3.f, 6.f}, {15.f, 2.5f}, {0.f, 8.333f}, {25.f, 8.333f}};
    for (const char* n : names) {
        uintptr_t fn = FindFunction(cls, n); if (!fn) { Log(std::string("mmr_probe: no ") + n); continue; }
        for (auto& pr : pairs) {
            std::vector<uint8_t> parms((std::max)(Rd<int>(fn + 0x90), 16), 0); memcpy(parms.data(), &pr[0], 4); memcpy(parms.data() + 4, &pr[1], 4);
            bool ok = CallProcessEvent(skill_obj_, fn, parms.data()); float r = 0; memcpy(&r, parms.data() + 8, 4);
            char b[160]; snprintf(b, sizeof b, "mmr_probe %s(mu=%.3f, sigma=%.3f) -> %.3f ok=%d", n, pr[0], pr[1], r, (int)ok); Log(b);
        }
    }
}

void LocalRankedPlugin::SetSeasonReward(int level, int wins) {   // PlayerSeasonRewardProgress: PlayerID@0 (72) SeasonLevel@72 SeasonLevelWins@76 (verified via ScriptStruct dump)
    if (!UeInit() || !have_uid_ || !skill_obj_) { Log("season: need lr_rank_sync first"); return; }
    uintptr_t cls = Rd<uintptr_t>(skill_obj_ + 0x50);
    for (const char* n : {"SetPlayerSeasonReward", "CacheSeasonReward"}) {
        uintptr_t fn = FindFunction(cls, n); if (!fn) { Log(std::string("season: no ") + n); continue; }
        std::vector<uint8_t> parms((std::max)(Rd<int>(fn + 0x90), 80), 0);
        memcpy(parms.data(), local_uid_, 72);
        epic_w_.assign(local_epic_.begin(), local_epic_.end()); epic_w_.push_back(0);
        *(uintptr_t*)(parms.data() + 48) = (uintptr_t)epic_w_.data(); *(int*)(parms.data() + 56) = (int)epic_w_.size(); *(int*)(parms.data() + 60) = (int)epic_w_.size();
        *(int*)(parms.data() + 72) = level; *(int*)(parms.data() + 76) = wins;
        bool ok = CallProcessEvent(skill_obj_, fn, parms.data());
        Log(std::string("season: ") + n + " level=" + std::to_string(level) + " wins=" + std::to_string(wins) + " ok=" + std::to_string(ok));
    }
}

// Make the post-match screen behave like a ranked match: flag GFxData_GameEvent_TA.bRankedMatch and push a skill rating into every PRI through the game's own
// PRI_TA.ReplicateSkillTier(UpdatedPlayerSkillRating@0) -> OnSkillTierChanged -> GFxData_PRI_TA.HandleSkillTierChanged (SkillTier/SkillMMR/PrevSkillMMR on the scoreboard row).
static std::string PriName(uintptr_t pri, int off) {
    std::string e; uintptr_t sp = Rd<uintptr_t>(pri + off); int n = Rd<int>(pri + off + 8);
    if (sp && n > 0 && n < 80) { std::vector<wchar_t> w(n + 1, 0); RdRaw(sp, w.data(), n * 2); for (int i = 0; i < n && w[i]; ++i) e += (char)w[i]; }
    return e;
}
void LocalRankedPlugin::RankedPostMatch(int playlist, double humanPrev, double humanNew, double delta, bool won, const std::map<std::string, std::string>& kv) {
    // 1) ranked flag on the GFx game-event data
    uintptr_t gcls = FindClass("GFxData_GameEvent_TA"); uint32_t mask = 0; int boff = PropOffset(gcls, "bRankedMatch", &mask); int nflag = 0;
    if (gcls && boff >= 0) for (uintptr_t o : Instances(gcls)) { if (FName(Rd<uint32_t>(o + 0x48)).rfind("Default__", 0) == 0) continue; uint32_t v = Rd<uint32_t>(o + boff); v |= mask; WrRaw(o + boff, &v, 4); ++nflag; }
    Log("ranked_post: bRankedMatch set on " + std::to_string(nflag) + " GFxData_GameEvent_TA");
    // 2) rating for every PRI
    uintptr_t pcls = FindClass("PRI_TA"); int nameOff = PropOffset(pcls, "PlayerName"); int botOff = -1; uint32_t botMask = 0; botOff = PropOffset(pcls, "bBot", &botMask);
    uintptr_t fn = FindFunction(pcls, "ReplicateSkillTier"); if (!pcls || !fn) { Log("ranked_post: PRI_TA/ReplicateSkillTier missing"); return; }
    std::map<std::string, std::pair<double, int>> roster;   // name -> (mmr, sign of delta)
    for (int i = 0; i < 4; ++i) for (const char* k : {"opp", "mate"}) { auto it = kv.find(std::string(k) + std::to_string(i)); if (it == kv.end()) continue; auto f = SplitBar(it->second); if (f.size() >= 5) roster[f[0]] = {std::stod(f[4]), std::string(k) == "opp" ? -1 : 1}; }
    int n = 0;
    for (uintptr_t o : Instances(pcls)) {
        if (FName(Rd<uint32_t>(o + 0x48)).rfind("Default__", 0) == 0) continue;
        std::string nm = PriName(o, nameOff); bool bot = botOff >= 0 && (Rd<uint32_t>(o + botOff) & botMask);
        double mmr, prev; auto it = roster.find(nm);
        if (it != roster.end()) { mmr = it->second.first; prev = mmr - it->second.second * delta * 0.0 - 0.0; double d = it->second.second * delta; prev = mmr - d; }   // opponents move opposite to the human, teammates with the human

        else if (!bot) { mmr = humanNew; prev = humanPrev; }
        else { Log("ranked_post: bot not in roster: " + nm); continue; }
        lr::Rank r = lr::PlainRank(playlist, mmr);
        std::vector<uint8_t> parms((std::max)(Rd<int>(fn + 0x90), 136), 0); uintptr_t b = (uintptr_t)parms.data();
        float mu = (float)((mmr - 100.0) / 20.0), sg = 2.5f, fm = mu, fp = (float)((prev - 100.0) / 20.0), pmu = (float)((prev - 100.0) / 20.0); int tier = r.tier + 1, div = r.division, played = 20, place = 10, pl = playlist; lr::Rank pr = lr::PlainRank(playlist, prev); int ptier = pr.tier + 1, pdiv = pr.division;
        if (!bot) {   // human: real placement state from the profile (tier 0 = unranked until 10/10 placements; user report 2026-12-06)
            const lr::ModeProfile& hm = playlist == 10 ? profile_.m1 : profile_.m2;
            tier = GameTier(hm); div = hm.division; place = (std::min)(hm.placement, 10); played = hm.wins + hm.losses; sg = (float)hm.sigma;
            if (prev_valid_) { ptier = prev_tier_; pdiv = prev_div_; }
        }
        WrRaw(b + 0, &mu, 4); WrRaw(b + 4, &sg, 4); WrRaw(b + 8, &tier, 4); WrRaw(b + 12, &div, 4); WrRaw(b + 16, &played, 4); WrRaw(b + 20, &place, 4); WrRaw(b + 28, &fm, 4); WrRaw(b + 32, &pl, 4);
        WrRaw(b + 112, &pmu, 4); WrRaw(b + 116, &sg, 4); WrRaw(b + 120, &ptier, 4); WrRaw(b + 124, &pdiv, 4); WrRaw(b + 128, &fp, 4);
        bool ok = CallProcessEvent(o, fn, parms.data()); ++n;
        Log("ranked_post: PRI '" + nm + (bot ? "' (bot)" : "' (human)") + " tier=" + std::to_string(tier) + " div=" + std::to_string(div) + " mmr=" + std::to_string((int)std::lround(mmr)) + " prev=" + std::to_string((int)std::lround(prev)) + " ok=" + std::to_string(ok));
    }
    Log("ranked_post: ReplicateSkillTier on " + std::to_string(n) + " PRIs");
}

void LocalRankedPlugin::ApplyRankedPlaylist(int playlist, int attempt) {   // runs on the game thread (SetTimeout / console command)
    if (!UeInit()) return;
    uintptr_t gcls = FindClass("GRI_TA"); uintptr_t gri = 0;
    if (gcls) for (uintptr_t o : Instances(gcls)) if (FName(Rd<uint32_t>(o + 0x48)).rfind("Default__", 0) != 0) { gri = o; break; }
    uintptr_t ecls = FindClass("GameEvent_Soccar_TA"); uintptr_t ge = 0;
    if (ecls) for (uintptr_t o : Instances(ecls)) if (FName(Rd<uint32_t>(o + 0x48)).rfind("Default__", 0) != 0) { ge = o; break; }
    if ((!gri || !ge) && attempt < 8) { gameWrapper->SetTimeout([this, playlist, attempt](GameWrapper*) { ApplyRankedPlaylist(playlist, attempt + 1); }, 4.0f); Log("ranked_playlist: match not live yet (attempt " + std::to_string(attempt) + ")"); return; }
    if (!gri) { Log("ranked_playlist: no GRI_TA instance"); return; }
    int off = PropOffset(gcls, "ReplicatedGamePlaylist"); int before = off >= 0 ? Rd<int>(gri + off) : -1;
    if (off >= 0) WrRaw(gri + off, &playlist, 4);
    auto call0 = [&](uintptr_t obj, const char* name) { uintptr_t fn = FindFunction(Rd<uintptr_t>(obj + 0x50), name); if (!fn) { Log(std::string("ranked_playlist: no ") + name); return; }
        std::vector<uint8_t> p((std::max)(Rd<int>(fn + 0x90), 16), 0); bool ok = CallProcessEvent(obj, fn, p.data()); int r = 0; memcpy(&r, p.data(), 4);
        Log(std::string("ranked_playlist: ") + name + " ok=" + std::to_string(ok) + " first4=" + std::to_string(r)); };
    Log("ranked_playlist: GRI.ReplicatedGamePlaylist " + std::to_string(before) + " -> " + std::to_string(playlist) + " (offset " + std::to_string(off) + ")");
    call0(gri, "HandleGamePlaylistSet"); call0(gri, "IsPlaylistRanked");
    if (ge) call0(ge, "IsPlaylistRanked");
}

// PRE hooks on the functions that choose the MatchType: make GRI_X.ReplicatedGamePlaylist the ranked playlist BEFORE GameEvent_TA.GetMatchTypeFromOptions
// reads GetPlaylist().bRanked, so the match is created as MatchType_PublicRanked_TA (verified chain from bytecode: GetMatchTypeFromOptions -> GetPlaylist -> GRI_X.GetPlaylist -> ReplicatedGamePlaylist).
void LocalRankedPlugin::HookRankedInit() {
    if (ranked_init_hooked_) return; ranked_init_hooked_ = true;
    for (const char* f : {"Function TAGame.GameEvent_TA.CreateMatchType"}) {   // GetMatchTypeFromOptions has its own PRE hook below (one PRE hook per function)
        std::string full = f;
        gameWrapper->HookEventWithCaller<ActorWrapper>(full, [this, full](ActorWrapper, void*, std::string) {
            auto cv = cvarManager->getCvar("lr_ranked_playlist"); if (!local_match_active_ || !cv || !cv.getBoolValue()) return;
            uintptr_t gcls = FindClass("GRI_TA"); int off = gcls ? PropOffset(gcls, "ReplicatedGamePlaylist") : -1; int n = 0;
            if (off >= 0) for (uintptr_t o : Instances(gcls)) {   // write EVERY live GRI_TA (a stale one from the previous map can still exist)
                std::string nm = FName(Rd<uint32_t>(o + 0x48)); if (nm.rfind("Default__", 0) == 0) continue;
                uintptr_t outer = Rd<uintptr_t>(o + 0x40); int before = Rd<int>(o + off); WrRaw(o + off, &local_pl_, 4); ++n;
                LogT("ranked_init: " + full + " -> " + nm + " (outer " + (outer ? FName(Rd<uint32_t>(outer + 0x48)) : std::string("-")) + ") ReplicatedGamePlaylist " + std::to_string(before) + " -> " + std::to_string(local_pl_));
            }
            if (!n) LogT("ranked_init: " + full + " fired, no GRI yet");
        });
        hooked_.push_back(full);
    }
    // PRE on GetMatchTypeFromOptions(string Options): the ranked branch is `HasOption(Options, "Public") -> bRanked ? PublicRanked : Public`
    // (verified from bytecode 2026-12-06). RLBot's Open URL has no ?Public, so append it via the engine's own Concat_StrStr (engine-allocated FString).
    gameWrapper->HookEventWithCaller<ActorWrapper>("Function TAGame.GameEvent_TA.GetMatchTypeFromOptions", [this](ActorWrapper caller, void* params, std::string) {
        { auto cv0 = cvarManager->getCvar("lr_ranked_playlist");
          if (local_match_active_ && cv0 && cv0.getBoolValue() && UeInit()) {   // same GRI write as the CreateMatchType hook
            uintptr_t gcls = FindClass("GRI_TA"); int off = gcls ? PropOffset(gcls, "ReplicatedGamePlaylist") : -1;
            if (off >= 0) for (uintptr_t o : Instances(gcls)) { if (FName(Rd<uint32_t>(o + 0x48)).rfind("Default__", 0) == 0) continue;
                int before = Rd<int>(o + off); WrRaw(o + off, &local_pl_, 4);
                LogT("ranked_init: GetMatchTypeFromOptions -> " + FName(Rd<uint32_t>(o + 0x48)) + " ReplicatedGamePlaylist " + std::to_string(before) + " -> " + std::to_string(local_pl_)); } } }
        if (!params) { LogT("public_opt: no params"); return; }
        struct FStr { wchar_t* data; int num; int max; };
        FStr* opt = reinterpret_cast<FStr*>(params);
        std::wstring ws = (opt->data && opt->num > 0) ? std::wstring(opt->data, opt->num - 1) : L"";
        LogT("public_opt: Options='" + std::string(ws.begin(), ws.end()) + "' num=" + std::to_string(opt->num) + " max=" + std::to_string(opt->max));
        auto cv = cvarManager->getCvar("lr_ranked_playlist"); if (!local_match_active_ || !cv || !cv.getBoolValue()) return;
        if (ws.find(L"?Public") != std::wstring::npos || !UeInit()) return;
        uintptr_t objCls = FindClass("Object"); uintptr_t fn = objCls ? FindFunction(objCls, "Concat_StrStr") : 0;
        if (!fn) { LogT("public_opt: Concat_StrStr not found"); return; }
        int oA = -1, oB = -1, oR = -1;
        for (uintptr_t c = Rd<uintptr_t>(fn + 0x88); c; c = Rd<uintptr_t>(c + 0x60)) {
            std::string n = FName(Rd<uint32_t>(c + 0x48)); int o = Rd<int>(c + 0x98);
            if (n == "A") oA = o; else if (n == "B") oB = o; else if (n == "ReturnValue") oR = o; }
        if (oA < 0 || oB < 0 || oR < 0) { LogT("public_opt: Concat_StrStr params not resolved"); return; }
        static wchar_t suffix[] = L"?Public";
        std::vector<uint8_t> buf((std::max)(Rd<int>(fn + 0x90), oR + 16), 0);
        memcpy(buf.data() + oA, opt, sizeof(FStr));
        FStr b{ suffix, (int)(sizeof(suffix) / sizeof(wchar_t)), (int)(sizeof(suffix) / sizeof(wchar_t)) }; memcpy(buf.data() + oB, &b, sizeof(FStr));
        bool ok = CallProcessEvent(caller.memory_address, fn, buf.data());
        FStr r; memcpy(&r, buf.data() + oR, sizeof(FStr));
        if (!ok || !r.data || r.num <= 0) { LogT("public_opt: Concat failed"); return; }
        *opt = r;   // engine-allocated string now owned by the frame; the old buffer is leaked (a few bytes, once per match)
        std::wstring nw(opt->data, opt->num - 1);
        LogT("public_opt: Options now '" + std::string(nw.begin(), nw.end()) + "'");
    });
    // PRE MatchType_TA.PickTeam: `if (bPreAssignedTeams && C is PlayerController_TA) TeamNum = GetIntOption(C.LoginURL, "Team", ..)` (decoded 2026-12-06).
    // Ranked ignores RLBot's team, so set bPreAssignedTeams and give the human's LoginURL ?Team=<lr_human_team>; bots (not PlayerController_TA) take the emptier team.
    gameWrapper->HookEventWithCaller<ActorWrapper>("Function TAGame.MatchType_TA.PickTeam", [this](ActorWrapper caller, void*, std::string) {
        auto cv = cvarManager->getCvar("lr_ranked_playlist"); if (!local_match_active_ || !cv || !cv.getBoolValue() || !UeInit()) return;
        uintptr_t mt = caller.memory_address; if (!mt) return;
        uint32_t bm = 0; int ob = PropOffset(Rd<uintptr_t>(mt + 0x50), "bPreAssignedTeams", &bm);
        if (ob >= 0 && bm) { uint32_t v = Rd<uint32_t>(mt + ob) | bm; WrRaw(mt + ob, &v, 4); }
        int team = 0; if (auto ct = cvarManager->getCvar("lr_human_team")) team = ct.getIntValue();
        if (team < 0) team = (int)(GetTickCount64() & 1);
        uintptr_t pcCls = FindClass("PlayerController_TA"); int ou = pcCls ? PropOffset(pcCls, "LoginURL") : -1; if (ou < 0) return;
        for (uintptr_t pc : Instances(pcCls)) {
            if (FName(Rd<uint32_t>(pc + 0x48)).rfind("Default__", 0) == 0) continue;
            struct FStr { wchar_t* data; int num; int max; }; FStr* s = reinterpret_cast<FStr*>(pc + ou);
            std::wstring cur = (s->data && s->num > 0) ? std::wstring(s->data, s->num - 1) : L"";
            if (cur.find(L"?Team=") != std::wstring::npos) continue;
            std::wstring sfx = L"?Team=" + std::to_wstring(team);
            bool ok = AppendFStr(pc + ou, sfx.c_str(), mt);
            LogT("team: human LoginURL += ?Team=" + std::to_string(team) + " ok=" + std::to_string(ok) + " bPreAssignedTeams set=" + std::to_string(ob >= 0 && bm));
        }
    });
    hooked_.push_back("Function TAGame.MatchType_TA.PickTeam");
    // POST on CreateMatchType: log which MatchType object the live GameEvent actually got (certainty check for the ranked experiment)
    gameWrapper->HookEventWithCallerPost<ActorWrapper>("Function TAGame.GameEvent_TA.CreateMatchType", [this](ActorWrapper caller, void*, std::string) {
        uintptr_t ge = caller.memory_address; if (!ge || !UeInit()) return;
        uintptr_t gcls = Rd<uintptr_t>(ge + 0x50); int omt = PropOffset(gcls, "MatchType"), omc = PropOffset(gcls, "MatchTypeClass");
        uintptr_t mt = omt >= 0 ? Rd<uintptr_t>(ge + omt) : 0, mc = omc >= 0 ? Rd<uintptr_t>(ge + omc) : 0;
        std::string mtc = mt ? FName(Rd<uint32_t>(Rd<uintptr_t>(mt + 0x50) + 0x48)) : "null", mcn = mc ? FName(Rd<uint32_t>(mc + 0x48)) : "null";
        LogT("ranked_init POST CreateMatchType: ge=" + FName(Rd<uint32_t>(ge + 0x48)) + " MatchType obj class=" + mtc + " MatchTypeClass=" + mcn);
        if (mt && mtc == "MatchType_PublicRanked_TA") {   // offline there is no Reservations object; ShouldCancelMatch -> IsWaitingForPlayersTimeExpired cancels at once (probe 2026-12-06)
            int ow = PropOffset(Rd<uintptr_t>(mt + 0x50), "WaitForPlayersTime");
            if (ow >= 0) { int before = Rd<int>(mt + ow), v = 600; WrRaw(mt + ow, &v, 4); LogT("ranked_init: WaitForPlayersTime " + std::to_string(before) + " -> 600"); }
            else LogT("ranked_init: WaitForPlayersTime not found");
        }
        if (mt && mtc == "MatchType_PublicRanked_TA" && !cancel_patch_addr_) {
            // MatchType_PublicRanked_TA.ShouldCancelMatch: `if (IsWaitingForPlayersTimeExpired()) return true; ...`. Expired is `default: return true` for any
            // GameEvent state other than PreMatchLobby/WaitingForPlayers, so an RLBot-started match is cancelled at once (decoded 2026-12-06).
            // Patch the script to `return false` (EX_Return 0x04, EX_False 0x28); original bytes restored in onUnload.
            uintptr_t fn = FindFunction(FindClass("MatchType_PublicRanked_TA"), "ShouldCancelMatch");
            uintptr_t sp = fn ? Rd<uintptr_t>(fn + 0x98) : 0;
            if (sp && Rd<int>(fn + 0xA0) >= 2) { cancel_patch_addr_ = sp; memcpy(cancel_patch_orig_, (void*)sp, 2); uint8_t pb[2] = { 0x04, 0x28 }; WrRaw(sp, pb, 2);
                LogT("ranked_init: patched PublicRanked.ShouldCancelMatch -> return false"); }
            else LogT("ranked_init: ShouldCancelMatch script not found");
        }
        // 5B online-style pause: GameInfo.AllowPausing = `bPauseable || NetMode == Standalone` (script, decoded 2026-12-07) lets an
        // offline match freeze when the menu opens. Online ranked never pauses -> patch it to `return false` while a local ranked match
        // is loaded; restore on any other match type (freeplay/exhibition keep pausing) and in onUnload.
        if (mt && mtc == "MatchType_PublicRanked_TA" && local_match_active_ && !match_end_done_) ranked_loaded_ = true;   // abandon rule: the match was really entered
        if (mt && mtc == "MatchType_PublicRanked_TA" && local_match_active_ && !pause_patch_addr_) {
            uintptr_t fn = FindFunction(FindClass("GameInfo"), "AllowPausing"); uintptr_t sp = fn ? Rd<uintptr_t>(fn + 0x98) : 0;
            if (sp && Rd<int>(fn + 0xA0) >= 2) { pause_patch_addr_ = sp; memcpy(pause_patch_orig_, (void*)sp, 2); uint8_t pb[2] = { 0x04, 0x28 }; WrRaw(sp, pb, 2); LogT("ranked_init: patched GameInfo.AllowPausing -> return false (no pause in ranked)"); }
        } else if (mt && mtc != "MatchType_PublicRanked_TA" && pause_patch_addr_) {
            WrRaw(pause_patch_addr_, pause_patch_orig_, 2); pause_patch_addr_ = 0; LogT("ranked_init: restored GameInfo.AllowPausing (" + mtc + ")");
        }
        // 5B chat: GFxHUD_TA.CanOpenChatByFilter starts with `NetMode != NM_Standalone(0) && !AnyPlayerChatRestricted() && ...` (decoded 2026-12-07:
        // 9b 38 3a <NetMode> 38 3a 24 00 16). Offline = Standalone -> chat never opens. Patch only that ByteConst 0 -> 0xFF while a local ranked match runs.
        if (mt && mtc == "MatchType_PublicRanked_TA" && local_match_active_ && !chat_patch_addr_) {
            uintptr_t fn = FindFunction(FindClass("GFxHUD_TA"), "CanOpenChatByFilter"); uintptr_t sp = fn ? Rd<uintptr_t>(fn + 0x98) : 0; int n = fn ? Rd<int>(fn + 0xA0) : 0;
            for (int i = 0; sp && i + 4 < n && i < 64; ++i) { uint8_t q[4]; RdRaw(sp + i, q, 4); if (q[0] == 0x24 && q[1] == 0x00 && q[2] == 0x16 && q[3] == 0x18) { chat_patch_addr_ = sp + i + 1; uint8_t ff = 0xFF; WrRaw(chat_patch_addr_, &ff, 1); break; } }
            LogT(chat_patch_addr_ ? "ranked_init: patched GFxHUD_TA.CanOpenChatByFilter NetMode check (chat offline)" : "ranked_init: CanOpenChatByFilter pattern NOT found");
        } else if (mt && mtc != "MatchType_PublicRanked_TA" && chat_patch_addr_) { uint8_t z = 0; WrRaw(chat_patch_addr_, &z, 1); chat_patch_addr_ = 0; LogT("ranked_init: restored CanOpenChatByFilter (" + mtc + ")"); }
        if (mt && mtc == "MatchType_PublicRanked_TA") ChatSkipOld();   // a new ranked match never replays old bot chat lines
        if (mt && mtc == "MatchType_Freeplay_TA" && local_match_active_ && !q_active_) { AbandonLoss("freeplay"); local_match_active_ = false; LogT("online_ui: freeplay loaded -> local_match_active_ = false"); }
        if (mt && mtc != "MatchType_PublicRanked_TA" && (rq_patch_addr_ || fin_patch_addr_)) { ++fin_gen_; RequeuePatch(false); FinishPatch(false); rq_pl_ = 0; LogT("post_match: left the ranked post-match for " + mtc + " -> Play Again / 60 s handling disarmed"); }
        if (mt && mtc == "MatchType_PublicRanked_TA" && !forfeit_patch_addr_) {
            // Instant WIN at kickoff (user report 2026-12-06; every ranked match ended ~4 s after ForceMatchStart): Countdown.EndState,
            // WaitingForPlayers.CheckStart and ShouldTeamForfeitFromPlayerLeave call MatchType.CanCheckForForfeit() (virtual, FName 0x11bba);
            // MatchType_Public_TA returns true -> the all-bot team is forfeited. Patch it to `return false`. The forfeit VOTE path
            // (Team_TA.HandleForfeitVoteFinished -> Forfeit) does not use it. Original bytes restored in onUnload.
            uintptr_t fn = FindFunction(FindClass("MatchType_PublicRanked_TA"), "CanCheckForForfeit");
            uintptr_t sp = fn ? Rd<uintptr_t>(fn + 0x98) : 0;
            if (sp && Rd<int>(fn + 0xA0) >= 2) { forfeit_patch_addr_ = sp; memcpy(forfeit_patch_orig_, (void*)sp, 2); uint8_t pb[2] = { 0x04, 0x28 }; WrRaw(sp, pb, 2);
                LogT("ranked_init: patched MatchType_Public_TA.CanCheckForForfeit -> return false"); }
            else LogT("ranked_init: CanCheckForForfeit script not found");
        }
        if (mt && mtc == "MatchType_PublicRanked_TA") { ranked_ge_ = ge; found_polls_ = 0; gameWrapper->SetTimeout([this](GameWrapper*) { RankedFoundPoll(); }, 1.0f); }
    });
    // 5B online pause-menu layout: GFxHUD_TA.InitGFx sets GameEventData.bOnline = (NetMode != Standalone) once per map; the midgame menu
    // (Restart Match / Change Mode / PAUSED vs online layout) reads it. Force it true for local ranked matches right after InitGFx.
    gameWrapper->HookEventWithCallerPost<ActorWrapper>("Function TAGame.GFxHUD_TA.InitGFx", [this](ActorWrapper, void*, std::string) {
        auto cv = cvarManager->getCvar("lr_ranked_playlist"); if (!local_match_active_ || !cv || !cv.getBoolValue() || !UeInit() || gameWrapper->IsInFreeplay() || !RankedGameLoaded()) return;   // never in freeplay (user report 2026-12-07 18:58)
        PushOnlineMenu("InitGFx POST");
    });
    gameWrapper->HookEvent("Function TAGame.GFxHUD_TA.OpenMidgameMenu", [this](std::string) {
        auto cv = cvarManager->getCvar("lr_ranked_playlist"); if (!local_match_active_ || !cv || !cv.getBoolValue() || !UeInit() || gameWrapper->IsInFreeplay() || !RankedGameLoaded()) return;   // never in freeplay (user report 2026-12-07 18:58)
        PushOnlineMenu("OpenMidgameMenu PRE");
    });
    hooked_.push_back("Function TAGame.GFxHUD_TA.InitGFx");
    hooked_.push_back("Function TAGame.GFxHUD_TA.OpenMidgameMenu");
    // 5B: forward every human chat (quick chat + text) during a local ranked match to the bots: runtime/human_chat.jsonl
    // PlayerController_TA.Say_TA(Message FString@0, ChatChannel byte@16, Recipient@24, bPreset bool@96) - fires for both (traced live 2026-12-07).
    gameWrapper->HookEventWithCaller<ActorWrapper>("Function TAGame.PlayerController_TA.Say_TA", [this](ActorWrapper, void* params, std::string) {
        if (!local_match_active_ || !params) return; uintptr_t pp = (uintptr_t)params;
        uintptr_t sp = Rd<uintptr_t>(pp); int n = Rd<int>(pp + 8); std::string msg;
        if (sp && n > 0 && n < 300) { std::vector<wchar_t> w(n + 1, 0); RdRaw(sp, w.data(), n * 2); for (int i = 0; i < n && w[i]; ++i) { wchar_t c = w[i];
            if (c == L'"' || c == L'\\') { msg += '\\'; msg += (char)c; } else if (c < 32) msg += ' '; else if (c < 128) msg += (char)c; else { char u[8]; snprintf(u, sizeof u, "\\u%04x", (unsigned)c); msg += u; } } }
        int ch = Rd<uint8_t>(pp + 16); bool preset = (Rd<uint32_t>(pp + 96) & 1) != 0;
        std::ofstream f(fs::path(root_) / "runtime" / "human_chat.jsonl", std::ios::app);
        f << "{\"ts\":" << (long long)time(nullptr) << ",\"channel\":" << ch << ",\"preset\":" << (preset ? "true" : "false") << ",\"msg\":\"" << msg << "\"}\n";
        LogT("chat: human -> bots (channel " + std::to_string(ch) + (preset ? ", preset" : "") + ")");
    });
    hooked_.push_back("Function TAGame.PlayerController_TA.Say_TA");
    hooked_.push_back("Function TAGame.GameEvent_TA.CreateMatchType");
    Log("ranked-init hooks registered");
}
// 5B: the midgame menu reads the GameEvent data-store table, not the UObject: a raw write of bOnline is not seen by Flash.
// GFxDataStore_X.SetBoolValue(Table, Row, Column, Value) pushes it (verified live 2026-12-07: online layout, no Restart / Change Mode).
void LocalRankedPlugin::DsBool(const std::string& table, int row, const std::string& col, bool v) {
    uintptr_t cls = FindClass("GFxDataStore_X"); uintptr_t fn = cls ? FindFunction(cls, "SetBoolValue") : 0;
    auto t = name2idx_.find(table), c = name2idx_.find(col); if (!fn || t == name2idx_.end() || c == name2idx_.end()) { Log("dsbool: class/fn/name not found"); return; }
    int n = 0; for (uintptr_t o : Instances(cls)) { if (FName(Rd<uint32_t>(o + 0x48)).rfind("Default__", 0) == 0) continue;
        std::vector<uint8_t> p((std::max)(Rd<int>(fn + 0x90), 24), 0); uint32_t ti = t->second, ci = c->second, bv = v ? 1 : 0;
        memcpy(p.data(), &ti, 4); memcpy(p.data() + 8, &row, 4); memcpy(p.data() + 12, &ci, 4); memcpy(p.data() + 20, &bv, 4);
        n += CallProcessEvent(o, fn, p.data()); }
    Log("dsbool: " + table + "[" + std::to_string(row) + "]." + col + " = " + std::to_string(v) + " on " + std::to_string(n) + " store(s)");
}
void LocalRankedPlugin::DsInt(const std::string& table, int row, const std::string& col, int v) {
    uintptr_t cls = FindClass("GFxDataStore_X"); uintptr_t fn = cls ? FindFunction(cls, "SetIntValue") : 0;
    auto t = name2idx_.find(table), c = name2idx_.find(col); if (!fn || t == name2idx_.end() || c == name2idx_.end()) { Log("dsint: class/fn/name not found"); return; }
    for (uintptr_t o : Instances(cls)) { if (FName(Rd<uint32_t>(o + 0x48)).rfind("Default__", 0) == 0) continue;
        std::vector<uint8_t> p((std::max)(Rd<int>(fn + 0x90), 24), 0); uint32_t ti = t->second, ci = c->second;
        memcpy(p.data(), &ti, 4); memcpy(p.data() + 8, &row, 4); memcpy(p.data() + 12, &ci, 4); memcpy(p.data() + 20, &v, 4); CallProcessEvent(o, fn, p.data()); }
    Log("dsint: " + table + "[" + std::to_string(row) + "]." + col + " = " + std::to_string(v));
}
void LocalRankedPlugin::DsStr(const std::string& table, int row, const std::string& col, const std::string& v) {
    uintptr_t cls = FindClass("GFxDataStore_X"); uintptr_t fn = cls ? FindFunction(cls, "SetStringValue") : 0;
    auto t = name2idx_.find(table), c = name2idx_.find(col); if (!fn || t == name2idx_.end() || c == name2idx_.end()) { Log("dsstr: class/fn/name not found"); return; }
    std::wstring ws(v.begin(), v.end());
    for (uintptr_t o : Instances(cls)) { if (FName(Rd<uint32_t>(o + 0x48)).rfind("Default__", 0) == 0) continue;
        std::vector<uint8_t> p((std::max)(Rd<int>(fn + 0x90), 40), 0); uint32_t ti = t->second, ci = c->second; struct { const wchar_t* d; int n, m; } fs{ ws.c_str(), (int)ws.size() + 1, (int)ws.size() + 1 };
        memcpy(p.data(), &ti, 4); memcpy(p.data() + 8, &row, 4); memcpy(p.data() + 12, &ci, 4); memcpy(p.data() + 24, &fs, 16); CallProcessEvent(o, fn, p.data()); }
    Log("dsstr: " + table + "[" + std::to_string(row) + "]." + col + " = " + v);
}
// Object.Localize(Section, Key, Package) -> the game's own localized text (TAGame.INT is packed, so ask the engine).
std::wstring LocalRankedPlugin::Loc(const std::wstring& sec, const std::wstring& key, uintptr_t ctx) {
    uintptr_t fn = FindFunction(FindClass("Object"), "Localize"); if (!fn || !ctx) return L"";
    struct FS { const wchar_t* d; int n, m; }; std::wstring pk = L"TAGame"; std::vector<uint8_t> p((std::max)(Rd<int>(fn + 0x90), 72), 0);
    FS a{ sec.c_str(), (int)sec.size() + 1, (int)sec.size() + 1 }, k{ key.c_str(), (int)key.size() + 1, (int)key.size() + 1 }, g{ pk.c_str(), 7, 7 };
    memcpy(p.data(), &a, 16); memcpy(p.data() + 16, &k, 16); memcpy(p.data() + 32, &g, 16);
    if (!CallProcessEvent(ctx, fn, p.data())) return L""; FS r; memcpy(&r, p.data() + 56, 16);
    return (r.d && r.n > 0 && r.n < 512) ? std::wstring(r.d, r.n - 1) : L"";
}
// 5B queue: the game's own status path. SetStatus -> AddMessage appends SavedSearchStrings (+ change notify) and fires OnSearchMessage;
// the play-menu folder tile builds its "Searching" banner from bSearching + SavedSearchStrings. No OnlineParty / matchmaking calls.
void LocalRankedPlugin::QueueStatus(const std::string& key) {
    uintptr_t cls = FindClass("GFxData_OnlineMatchStatus_TA"); uintptr_t fn = cls ? FindFunction(cls, "SetStatus") : 0; if (!fn) { Log("qstatus: SetStatus not found"); return; }
    for (uintptr_t o : Instances(cls)) { if (FName(Rd<uint32_t>(o + 0x48)).rfind("Default__", 0) == 0) continue;
        std::wstring txt = Loc(L"MatchmakingMessages", std::wstring(key.begin(), key.end()), o); if (txt.empty()) txt = std::wstring(key.begin(), key.end());
        struct { const wchar_t* d; int n, m; } fs{ txt.c_str(), (int)txt.size() + 1, (int)txt.size() + 1 }; std::vector<uint8_t> p((std::max)(Rd<int>(fn + 0x90), 32), 0); memcpy(p.data(), &fs, 16);
        bool ok = CallProcessEvent(o, fn, p.data()); Log("qstatus: SetStatus('" + std::string(txt.begin(), txt.end()) + "') ok=" + std::to_string(ok)); }
}
// ===================== 5B fake queue (official UI, no network) =====================
// Tile click -> SEARCHING (top bar + Play tile banner + Competitive panel) for a rolled 4-15 s -> JOINING (~2.5 s) -> local match.
// The game's own UI functions are called on GFxData_OnlineMatchStatus_TA with its OnlineParty temporarily nulled, so the
// party/PsyNet branch (OnlineGameParty_X.SetMatchmakingSearching / SetSearchState) is skipped. GFxData_Matchmaking_TA.CancelSearch
// (which would reach the real OnlineGameMatchmaking) has its script patched to 'return' while our queue runs; its PRE hook cancels ours.
void LocalRankedPlugin::QueueUi(bool searching, const char* state) {
    uintptr_t cls = FindClass("GFxData_OnlineMatchStatus_TA"); if (!cls) return;
    uintptr_t fSearch = FindFunction(cls, "SetSearching"), fState = FindFunction(cls, "SetSearchState"); int po = PropOffset(cls, "OnlineParty");
    auto st = name2idx_.find(state);
    for (uintptr_t o : Instances(cls)) { if (FName(Rd<uint32_t>(o + 0x48)).rfind("Default__", 0) == 0) continue;
        uintptr_t party = po >= 0 ? Rd<uintptr_t>(o + po) : 0; uintptr_t z = 0; if (po >= 0) WrRaw(o + po, &z, 8);
        if (fSearch) { std::vector<uint8_t> p((std::max)(Rd<int>(fSearch + 0x90), 16), 0); uint32_t bv = searching ? 1 : 0; uint8_t owner = searching ? 1 : 0; memcpy(p.data(), &bv, 4); p[4] = owner; CallProcessEvent(o, fSearch, p.data()); }
        if (fState && st != name2idx_.end()) { std::vector<uint8_t> p((std::max)(Rd<int>(fState + 0x90), 16), 0); uint64_t nv = st->second; memcpy(p.data(), &nv, 8); CallProcessEvent(o, fState, p.data()); }
        if (po >= 0) WrRaw(o + po, &party, 8);
        int ro = PropOffset(cls, "RowIndex"); int row = ro >= 0 ? Rd<int>(o + ro) : 0; DsBool("OnlineMatchStatus", row, "bSearching", searching); }
    uintptr_t mm = FindClass("GFxData_Matchmaking_TA"); uint32_t mask = 0; int mo = mm ? PropOffset(mm, "bSearching", &mask) : -1;
    if (mo >= 0 && mask) for (uintptr_t o : Instances(mm)) { if (FName(Rd<uint32_t>(o + 0x48)).rfind("Default__", 0) == 0) continue; uint32_t v = Rd<uint32_t>(o + mo); v = searching ? (v | mask) : (v & ~mask); WrRaw(o + mo, &v, 4); }
    DsBool("Matchmaking", 0, "bSearching", searching);
    uintptr_t fc = FindClass("MenuTreeNode_PlaylistFolder_TA"); uintptr_t fh = fc ? FindFunction(fc, "HandleOnlineMatchStatusChanged") : 0;
    if (fh) for (uintptr_t o : Instances(fc)) { if (FName(Rd<uint32_t>(o + 0x48)).rfind("Default__", 0) == 0) continue; std::vector<uint8_t> p((std::max)(Rd<int>(fh + 0x90), 64), 0); CallProcessEvent(o, fh, p.data()); }
    LogT(std::string("queue: ui searching=") + (searching ? "1" : "0") + " state=" + state);
}
void LocalRankedPlugin::QueueMsg(const std::wstring& txt) {
    uintptr_t cls = FindClass("GFxData_OnlineMatchStatus_TA"); uintptr_t fn = cls ? FindFunction(cls, "SetStatus") : 0; if (!fn) return;
    for (uintptr_t o : Instances(cls)) { if (FName(Rd<uint32_t>(o + 0x48)).rfind("Default__", 0) == 0) continue;
        struct { const wchar_t* d; int n, m; } fs{ txt.c_str(), (int)txt.size() + 1, (int)txt.size() + 1 }; std::vector<uint8_t> p((std::max)(Rd<int>(fn + 0x90), 32), 0); memcpy(p.data(), &fs, 16); CallProcessEvent(o, fn, p.data()); }
    LogT("queue: msg '" + std::string(txt.begin(), txt.end()) + "'");
}
void LocalRankedPlugin::QueueCancelPatch(bool on) {
    if (on && !qcancel_patch_addr_) { uintptr_t fn = FindFunction(FindClass("GFxData_Matchmaking_TA"), "CancelSearch"); uintptr_t sp = fn ? Rd<uintptr_t>(fn + 0x98) : 0;
        if (sp && Rd<int>(fn + 0xA0) >= 2) { qcancel_patch_addr_ = sp; memcpy(qcancel_patch_orig_, (void*)sp, 2); uint8_t pb[2] = { 0x04, 0x0B }; WrRaw(sp, pb, 2); LogT("queue: CancelSearch script -> return (fake queue)"); } }
    if (!on && qcancel_patch_addr_) { WrRaw(qcancel_patch_addr_, qcancel_patch_orig_, 2); qcancel_patch_addr_ = 0; LogT("queue: CancelSearch restored"); }
    if (!qcancel_hooked_) { qcancel_hooked_ = true; std::string f = "Function TAGame.GFxData_Matchmaking_TA.CancelSearch"; hooked_.push_back(f);
        gameWrapper->HookEvent(f, [this](std::string) { if (q_active_) { LogT("queue: CANCEL SEARCH clicked"); QueueEnd(); } }); }
}
// PLAY AGAIN (traced live 2026-12-07): GFxHUD_TA.PostMatchRequeue -> GFxData_GameEvent_TA.PostMatchRequeue (Flash event; Flash hides the
// 'Tab PLAY AGAIN' banner) -> GFxData_MenuTree_TA.StartMatchmaking -> GFxData_Matchmaking_TA.StartMatchmaking -> AlertError ('feature disabled').
// After a local ranked match: MenuTree.StartMatchmaking script -> return (no parameters, safe; Matchmaking.StartMatchmaking has optional
// parameters and crashed when patched) and its PRE hook (registered at load) starts our fake queue. Restored back in the menus and on unload.
void LocalRankedPlugin::RequeuePatch(bool on) {
    if (!UeInit()) return;
    if (on && !rq_patch_addr_) { uintptr_t fn = FindFunction(FindClass("GFxData_MenuTree_TA"), "StartMatchmaking"); /* no parameters (locals only) -> 04 0B is safe */ uintptr_t sp = fn ? Rd<uintptr_t>(fn + 0x98) : 0;
        if (sp && Rd<int>(fn + 0xA0) >= 2) { rq_patch_addr_ = sp; memcpy(rq_patch_orig_, (void*)sp, 2); uint8_t pb[2] = { 0x04, 0x0B }; WrRaw(sp, pb, 2); LogT("requeue: MenuTree.StartMatchmaking script -> return (Play Again = fake queue, playlist " + std::to_string(rq_pl_) + ")"); }
        else Log("requeue: MenuTree.StartMatchmaking not found"); }
    if (!on && rq_patch_addr_) { WrRaw(rq_patch_addr_, rq_patch_orig_, 2); rq_patch_addr_ = 0; LogT("requeue: MenuTree.StartMatchmaking restored"); }
    // NEVER patch GFxData_Matchmaking_TA.StartMatchmaking to '04 0B': it has optional parameters and the VM reads its first byte as part of
    // the parameter defaults -> appError 'Unknown code token 04' at StartMatchmaking:0001, game CRASH (seen live 2026-12-07 18:34).
}
// ---- 5C bot chat (verified path: HUDBase_TA.Message_TA(PRI@0, Message@8, ChatChannel@24, bPreset@28, TimeStamp@32, Recipient@40 optional)
// builds the HUD ChatMessage from the PRI (team colour, sanitized name) and calls OnChatMessage = the normal chat box line.
// RLBot v5 MatchComm 'display' did NOT reach the chat box (live 2026-12-07 18:59, screenshot phase5c_matchcomms_not_in_chat).
static std::wstring JStrField(const std::string& line, const std::string& key, bool* found = nullptr) {
    std::wstring out; size_t p = line.find("\"" + key + "\""); if (found) *found = false; if (p == std::string::npos) return out;
    p = line.find(':', p); if (p == std::string::npos) return out; p = line.find('"', p); if (p == std::string::npos) return out;
    for (size_t i = p + 1; i < line.size(); ++i) { char c = line[i]; if (c == '"') { if (found) *found = true; return out; }
        if (c == '\\' && i + 1 < line.size()) { char e = line[++i];
            if (e == 'u' && i + 4 < line.size()) { out += (wchar_t)std::stoi(line.substr(i + 1, 4), nullptr, 16); i += 4; }
            else out += (wchar_t)(e == 'n' ? ' ' : e == 't' ? ' ' : e); }
        else out += (wchar_t)(unsigned char)c; }
    return out;
}
static long long JNumField(const std::string& line, const std::string& key, long long def) {
    size_t p = line.find("\"" + key + "\""); if (p == std::string::npos) return def; p = line.find(':', p); if (p == std::string::npos) return def;
    ++p; while (p < line.size() && line[p] == ' ') ++p;
    if (line.compare(p, 4, "true") == 0) return 1; if (line.compare(p, 5, "false") == 0) return 0;
    try { return std::stoll(line.substr(p)); } catch (...) { return def; }
}
void LocalRankedPlugin::ChatSkipOld() {
    std::error_code ec; auto f = fs::path(root_) / "runtime" / "bot_chat.jsonl"; chat_off_ = fs::exists(f, ec) ? (unsigned long long)fs::file_size(f, ec) : 0;
}
void LocalRankedPlugin::ChatPoll() {
    if (!alive_) return;
    std::error_code ec; auto f = fs::path(root_) / "runtime" / "bot_chat.jsonl";
    if (fs::exists(f, ec)) { unsigned long long sz = (unsigned long long)fs::file_size(f, ec);
        if (sz < chat_off_) chat_off_ = 0;
        if (sz > chat_off_) { std::ifstream in(f, std::ios::binary); in.seekg((std::streamoff)chat_off_); std::string chunk((size_t)(sz - chat_off_), '\0'); in.read(&chunk[0], chunk.size());
            size_t last = chunk.rfind('\n'); if (last != std::string::npos) { chat_off_ += last + 1; size_t s = 0;
                while (s <= last) { size_t e = chunk.find('\n', s); std::string line = chunk.substr(s, e - s); s = e + 1; if (line.size() < 5) continue;
                    std::wstring bw = JStrField(line, "bot"); std::string bot(bw.begin(), bw.end());
                    if (JStrField(line, "cmd") == L"ff_vote") { BotFfVote(bot); continue; }
                    BotSay(bot, (int)JNumField(line, "channel", 0), JNumField(line, "preset", 0) != 0, JStrField(line, "msg")); } } } }
    gameWrapper->SetTimeout([this](GameWrapper*) { ChatPoll(); }, 0.1f);
}
bool LocalRankedPlugin::BotSay(const std::string& bot, int ch, bool preset, const std::wstring& msg) {
    if (!UeInit() || msg.empty()) return false;
    uintptr_t pcls = FindClass("PRI_TA"), pcc = FindClass("PlayerController_TA"), hc = FindClass("HUDBase_TA"), gc = FindClass("GameEvent_Soccar_TA");
    uintptr_t fn = hc ? FindFunction(hc, "Message_TA") : 0; int nameOff = PropOffset(pcls, "PlayerName"), teamOff = PropOffset(pcls, "Team");
    int hudOff = pcc ? PropOffset(pcc, "myHUD") : -1, ppriOff = pcc ? PropOffset(pcc, "PlayerReplicationInfo") : -1, secOff = gc ? PropOffset(gc, "SecondsRemaining") : -1;
    uint32_t botMask = 0; int botOff = PropOffset(pcls, "bBot", &botMask);
    if (!fn || nameOff < 0 || hudOff < 0) { Log("bot_chat: Message_TA / offsets not found"); return false; }
    uintptr_t pri = 0;
    for (uintptr_t o : Instances(pcls)) { if (FName(Rd<uint32_t>(o + 0x48)).rfind("Default__", 0) == 0) continue;
        if (bot == "*" ? (botOff >= 0 && (Rd<uint32_t>(o + botOff) & botMask)) : PriName(o, nameOff) == bot) { pri = o; break; } }
    if (!pri) { Log("bot_chat: PRI '" + bot + "' not found"); return false; }
    uintptr_t hud = 0, mypri = 0;
    for (uintptr_t o : Instances(pcc)) { if (FName(Rd<uint32_t>(o + 0x48)).rfind("Default__", 0) == 0) continue; uintptr_t h = Rd<uintptr_t>(o + hudOff); if (h) { hud = h; mypri = ppriOff >= 0 ? Rd<uintptr_t>(o + ppriOff) : 0; break; } }
    if (!hud) { Log("bot_chat: no local HUD"); return false; }
    auto teamIdx = [&](uintptr_t p) { uintptr_t t = (p && teamOff >= 0) ? Rd<uintptr_t>(p + teamOff) : 0; return t ? Rd<int>(t + 640) : -1; };   // Team_TA.TeamIndex @640
    if (ch == 1 && teamIdx(pri) != teamIdx(mypri)) { LogT("bot_chat: team-only line of the other team hidden (" + bot + ")"); return true; }
    int ts = 0; if (secOff >= 0) for (uintptr_t ge : Instances(gc)) { if (FName(Rd<uint32_t>(ge + 0x48)).rfind("Default__", 0) == 0) continue; ts = Rd<int>(ge + secOff); if (ts > 0) break; }
    std::vector<uint8_t> p((std::max)(Rd<int>(fn + 0x90), 256), 0); struct { const wchar_t* d; int n, m; } s{ msg.c_str(), (int)msg.size() + 1, (int)msg.size() + 1 };
    memcpy(p.data(), &pri, 8); memcpy(p.data() + 8, &s, 16); p[24] = (uint8_t)ch; uint32_t b = preset ? 1 : 0; memcpy(p.data() + 28, &b, 4); memcpy(p.data() + 32, &ts, 4);
    bool ok = CallProcessEvent(hud, fn, p.data());
    LogT("bot_chat: " + bot + " ch" + std::to_string(ch) + (preset ? " preset" : "") + " ok=" + std::to_string(ok));
    return ok;
}
// 5C: a tilted bot votes to forfeit (chat_brain 'cmd':'ff_vote', only when its team is down 2+ after 90 s elapsed).
// A team without a human forfeits at once (its bot partner is treated as accepting - simplification); on the human's team the
// bot only types 'ff' (the native vote stays the human's choice; native vote with a bot teammate UNVERIFIED).
void LocalRankedPlugin::BotFfVote(const std::string& bot) {
    if (!UeInit() || !local_match_active_ || !RankedGameLoaded()) { Log("bot_ff: ignored (no local ranked match)"); return; }
    uintptr_t pcls = FindClass("PRI_TA"), tcls = FindClass("Team_TA"); uintptr_t fn = tcls ? FindFunction(tcls, "Forfeit") : 0;
    int nameOff = PropOffset(pcls, "PlayerName"), teamOff = PropOffset(pcls, "Team"); uint32_t bm = 0; int botOff = PropOffset(pcls, "bBot", &bm);
    if (!fn || nameOff < 0 || teamOff < 0 || botOff < 0) { Log("bot_ff: offsets not found"); return; }
    uintptr_t team = 0; for (uintptr_t o : Instances(pcls)) { if (FName(Rd<uint32_t>(o + 0x48)).rfind("Default__", 0) == 0) continue; if (PriName(o, nameOff) == bot) { team = Rd<uintptr_t>(o + teamOff); break; } }
    if (!team) { Log("bot_ff: PRI '" + bot + "' not found"); return; }
    for (uintptr_t o : Instances(pcls)) { if (FName(Rd<uint32_t>(o + 0x48)).rfind("Default__", 0) == 0) continue;
        if (Rd<uintptr_t>(o + teamOff) == team && !(Rd<uint32_t>(o + botOff) & bm)) { LogT("bot_ff: " + bot + " voted ff on the human's team (no auto-forfeit)"); return; } }
    std::vector<uint8_t> p((std::max)(Rd<int>(fn + 0x90), 16), 0); bool ok = CallProcessEvent(team, fn, p.data());
    LogT("bot_ff: " + bot + "'s team " + std::to_string(Rd<int>(team + 640)) + " Team_TA.Forfeit ok=" + std::to_string(ok));
}
bool LocalRankedPlugin::RankedGameLoaded() {   // a live GameEvent_Soccar_TA whose MatchType is MatchType_PublicRanked_TA
    if (!UeInit()) return false; uintptr_t gc = FindClass("GameEvent_Soccar_TA"); int mo = gc ? PropOffset(gc, "MatchType") : -1; if (mo < 0) return false;
    for (uintptr_t ge : Instances(gc)) { if (FName(Rd<uint32_t>(ge + 0x48)).rfind("Default__", 0) == 0) continue;
        uintptr_t mt = Rd<uintptr_t>(ge + mo); if (mt && FName(Rd<uint32_t>(Rd<uintptr_t>(mt + 0x50) + 0x48)) == "MatchType_PublicRanked_TA") return true; }
    return false;
}
void LocalRankedPlugin::FinishPatch(bool on) {   // GameEvent_TA state Finished, function OnGameStateTimeLapsed (bytecode '1b <OnFinished> 16 04 0b') -> return
    if (!UeInit()) return;
    if (on && !fin_patch_addr_) { uintptr_t st = FindFunction(FindClass("GameEvent_TA"), "Finished"); uintptr_t fn = st ? FindFunction(st, "OnGameStateTimeLapsed") : 0; uintptr_t sp = fn ? Rd<uintptr_t>(fn + 0x98) : 0;
        if (sp && Rd<int>(fn + 0xA0) >= 2 && Rd<uint8_t>(sp) == 0x1B) { fin_patch_addr_ = sp; memcpy(fin_patch_orig_, (void*)sp, 2); uint8_t pb[2] = { 0x04, 0x0B }; WrRaw(sp, pb, 2); LogT("post_match: Finished.OnGameStateTimeLapsed -> return (no offline auto-restart)"); }
        else Log("post_match: Finished.OnGameStateTimeLapsed not found / unexpected bytecode"); }
    if (!on && fin_patch_addr_) { WrRaw(fin_patch_addr_, fin_patch_orig_, 2); fin_patch_addr_ = 0; LogT("post_match: Finished.OnGameStateTimeLapsed restored"); }
}
// GFxData_ErrorModals_TA.AlertError(Error ErrorType@0, Callback@8, InModalClass@40): the game's own error box for an ErrorType object
// (e.g. Default__Errors_TA.MatchHasConcluded); title/text come from the game.
void LocalRankedPlugin::ShowGameError(const std::string& err, const std::string& modal) {
    if (!UeInit()) return; uintptr_t ec = FindClass("ErrorType"), dc = FindClass("GFxData_ErrorModals_TA"); uintptr_t fn = dc ? FindFunction(dc, "AlertError") : 0, mc = FindClass(modal), eo = 0;
    if (ec) for (uintptr_t o : Instances(ec)) if (FName(Rd<uint32_t>(o + 0x48)) == err) { eo = o; break; }
    if (!fn || !eo || !mc) { Log("game_error: not found (" + err + ", " + modal + ")"); return; }
    int n = 0; for (uintptr_t o : Instances(dc)) { if (FName(Rd<uint32_t>(o + 0x48)).rfind("Default__", 0) == 0) continue;
        std::vector<uint8_t> p((std::max)(Rd<int>(fn + 0x90), 72), 0); memcpy(p.data(), &eo, 8); memcpy(p.data() + 40, &mc, 8); n += CallProcessEvent(o, fn, p.data()); }
    Log("game_error: " + err + " via " + modal + " on " + std::to_string(n));
}
void LocalRankedPlugin::QueueStart(int pl) {
    if (q_active_ || !UeInit()) return;
    static std::mt19937 rng((unsigned)GetTickCount64()); q_wait_ = std::uniform_real_distribution<float>(4.0f, 15.0f)(rng);
    q_active_ = true; q_pl_ = pl; ++q_gen_; int gen = q_gen_; q_t0_ = GetTickCount64();
    { // ESTIMATED QUEUE TIME: GFxData_Matchmaking_TA.GetEstimatedQueueTimeSeconds returns OnlineGameMatchmaking_X.EstimatedQueueTime (local float; user: show 15 s, verified live)
      uintptr_t mc = FindClass("OnlineGameMatchmaking_X"); int eo = mc ? PropOffset(mc, "EstimatedQueueTime") : -1; float est = 15.0f;
      if (eo >= 0) for (uintptr_t o : Instances(mc)) { if (FName(Rd<uint32_t>(o + 0x48)).rfind("Default__", 0) == 0) continue; WrRaw(o + eo, &est, 4); } }
    QueueCancelPatch(true); QueueUi(true, "Searching");
    std::wstring mode = pl == 11 ? L"Doubles" : L"Duel";
    QueueMsg(L"Searching for Competitive - " + mode + L" in: Europe");
    LogT("queue: start playlist " + std::to_string(pl) + ", rolled search time " + std::to_string(q_wait_) + " s");
    gameWrapper->SetTimeout([this, gen](GameWrapper*) { if (q_active_ && gen == q_gen_) { std::wstring t = Loc(L"MatchmakingMessages", L"FindingBestMatch", FindClass("Object")); QueueMsg(t.empty() ? L"Trying to find best match..." : t); } }, 1.0f);
    gameWrapper->SetTimeout([this, gen](GameWrapper*) { if (q_active_ && gen == q_gen_) QueueJoin(); }, q_wait_);
}
void LocalRankedPlugin::QueueJoin() {
    int gen = q_gen_; std::wstring mode = q_pl_ == 11 ? L"Doubles" : L"Duel";
    QueueUi(true, "Joining");
    QueueMsg(L"Found game server! Connecting to Europe for " + mode + L"...");
    gameWrapper->SetTimeout([this, gen](GameWrapper*) { if (q_active_ && gen == q_gen_) QueueMsg(L"Sending reservation to game server"); }, 1.0f);
    // join countdown (online: 3 beeps after JOINING): the game's own Flash event OnCountdownStarted(SecondsRemaining) + Matchmaking.CountdownSeconds
    gameWrapper->SetTimeout([this, gen](GameWrapper*) { if (!q_active_ || gen != q_gen_) return; QueueCountdown(true, 3); }, 1.5f);
    gameWrapper->SetTimeout([this, gen](GameWrapper*) { if (!q_active_ || gen != q_gen_) return; QueueCountdown(false, 0); int pl = q_pl_; QueueEnd(); LogT("queue: joined -> launching local match"); LaunchLocalMatch(pl); }, 4.5f);
}
void LocalRankedPlugin::QueueCountdown(bool start, int secs) {
    uintptr_t cls = FindClass("GFxData_OnlineMatchStatus_TA"); uintptr_t fn = cls ? FindFunction(cls, start ? "OnCountdownStarted" : "HandleCountdownEnded") : 0;
    if (fn) for (uintptr_t o : Instances(cls)) { if (FName(Rd<uint32_t>(o + 0x48)).rfind("Default__", 0) == 0) continue; std::vector<uint8_t> p((std::max)(Rd<int>(fn + 0x90), 16), 0); memcpy(p.data(), &secs, 4); CallProcessEvent(o, fn, p.data()); }
    uintptr_t mm = FindClass("GFxData_Matchmaking_TA"); int co = mm ? PropOffset(mm, "CountdownSeconds") : -1;
    if (co >= 0) for (uintptr_t o : Instances(mm)) { if (FName(Rd<uint32_t>(o + 0x48)).rfind("Default__", 0) == 0) continue; WrRaw(o + co, &secs, 4); }
    DsInt("Matchmaking", 0, "CountdownSeconds", secs);
    LogT(std::string("queue: countdown ") + (start ? "started " : "ended ") + std::to_string(secs));
}
void LocalRankedPlugin::QueueEnd() {
    if (!q_active_) return; q_active_ = false; ++q_gen_;
    QueueUi(false, "None"); QueueCancelPatch(false);
}
void LocalRankedPlugin::PushOnlineMenu(const char* why) {
    uintptr_t c = FindClass("GFxData_GameEvent_TA"); uint32_t mask = 0; int off = PropOffset(c, "bOnline", &mask), ro = PropOffset(c, "RowIndex");
    if (off < 0 || !mask || ro < 0) { LogT("online_ui: bOnline/RowIndex not found"); return; }
    for (uintptr_t o : Instances(c)) { if (FName(Rd<uint32_t>(o + 0x48)).rfind("Default__", 0) == 0) continue;
        uint32_t v = Rd<uint32_t>(o + off) | mask; WrRaw(o + off, &v, 4); int row = Rd<int>(o + ro); if (row >= 0) DsBool("GameEvent", row, "bOnline", true); }
    LogT(std::string("online_ui: ") + why + " -> GameEvent.bOnline = 1");
}

// Concatenate `sfx` onto the FString at `fstrAddr` using the engine's Object.Concat_StrStr, so the new buffer is engine-allocated (old buffer leaked: a few bytes).
bool LocalRankedPlugin::AppendFStr(uintptr_t fstrAddr, const wchar_t* sfx, uintptr_t ctxObj) {
    struct FStr { wchar_t* data; int num; int max; };
    uintptr_t objCls = FindClass("Object"); uintptr_t fn = objCls ? FindFunction(objCls, "Concat_StrStr") : 0; if (!fn) return false;
    int oA = -1, oB = -1, oR = -1;
    for (uintptr_t c = Rd<uintptr_t>(fn + 0x88); c; c = Rd<uintptr_t>(c + 0x60)) {
        std::string n = FName(Rd<uint32_t>(c + 0x48)); int o = Rd<int>(c + 0x98);
        if (n == "A") oA = o; else if (n == "B") oB = o; else if (n == "ReturnValue") oR = o; }
    if (oA < 0 || oB < 0 || oR < 0) return false;
    std::vector<wchar_t> sb(sfx, sfx + wcslen(sfx) + 1);
    std::vector<uint8_t> buf((std::max)(Rd<int>(fn + 0x90), oR + 16), 0);
    memcpy(buf.data() + oA, (void*)fstrAddr, sizeof(FStr));
    FStr b{ sb.data(), (int)sb.size(), (int)sb.size() }; memcpy(buf.data() + oB, &b, sizeof(FStr));
    if (!CallProcessEvent(ctxObj, fn, buf.data())) return false;
    FStr r; memcpy(&r, buf.data() + oR, sizeof(FStr)); if (!r.data || r.num <= 0) return false;
    return WrRaw(fstrAddr, &r, sizeof(FStr));
}

// "Finding Player": wait until all expected players are in the GameEvent (PRIs), then after a rolled 2-5 s call the WaitingForPlayers state's
// ForceMatchStart (script: StartInitialCountDown(); decoded 2026-12-06), like the server deciding the lobby is full.
void LocalRankedPlugin::RankedFoundPoll() {
    if (!ranked_ge_ || !UeInit() || ++found_polls_ > 60) { LogT("found: gave up / no game event"); return; }
    uintptr_t ge = ranked_ge_; uintptr_t gcls = Rd<uintptr_t>(ge + 0x50);
    int op = PropOffset(gcls, "PRIs"); int n = op >= 0 ? Rd<int>(ge + op + 8) : 0; int want = local_pl_ == 11 ? 4 : 2;
    if (n < want) { gameWrapper->SetTimeout([this](GameWrapper*) { RankedFoundPoll(); }, 1.0f); return; }
    float delay = 2.0f + (float)(GetTickCount64() % 3000) / 1000.0f;
    LogT("found: " + std::to_string(n) + " players in GameEvent, ForceMatchStart in " + std::to_string(delay) + " s");
    gameWrapper->SetTimeout([this, ge](GameWrapper*) {
        if (ge != ranked_ge_) return; uintptr_t fn = 0;
        uintptr_t stCls = FindClass("State");
        if (stCls) for (uintptr_t st : Instances(stCls)) if (FName(Rd<uint32_t>(st + 0x48)) == "WaitingForPlayers" && FName(Rd<uint32_t>(Rd<uintptr_t>(st + 0x40) + 0x48)) == "GameEvent_Soccar_TA") {
            for (uintptr_t c = Rd<uintptr_t>(st + 0x88); c; c = Rd<uintptr_t>(c + 0x60)) if (FName(Rd<uint32_t>(c + 0x48)) == "ForceMatchStart") { fn = c; break; } }
        if (!fn) { LogT("found: WaitingForPlayers.ForceMatchStart not found"); return; }
        std::vector<uint8_t> p((std::max)(Rd<int>(fn + 0x90), 16), 0);
        bool ok = CallProcessEvent(ge, fn, p.data()); LogT("found: ForceMatchStart ok=" + std::to_string(ok));
    }, delay);
}
