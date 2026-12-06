#include "LocalRankedPlugin.h"
#include <chrono>
#include <filesystem>
#include <sstream>
#include <ctime>

BAKKESMOD_PLUGIN(LocalRankedPlugin, "Local Ranked (Phase 2 discovery)", kPluginVersion, PLUGINTYPE_THREADED)

namespace fs = std::filesystem;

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

void LocalRankedPlugin::onLoad() {
    root_ = "D:/ranked mode/rl-local-ranked";
    fs::create_directories(fs::path(root_) / "logs" / "ue3");
    plugin_log_.open(fs::path(root_) / "logs" / "ue3" / "plugin.log", std::ios::app);
    hook_log_.open(fs::path(root_) / "logs" / "ue3" / "hooks.log", std::ios::app);
    Log(std::string("LocalRankedPlugin loaded, version ") + kPluginVersion + ", BakkesMod " + std::to_string(gameWrapper->GetBakkesModVersion()));

    alive_ = true;
    PollCommands();
    cvarManager->registerNotifier("lr_ping", [this](std::vector<std::string>) { Log("pong"); }, "Phase 2: log a line", PERMISSION_ALL);
    cvarManager->registerNotifier("lr_hook", [this](std::vector<std::string> a) {
        for (size_t i = 1; i < a.size(); ++i) { std::string n = a[i]; for (size_t j = i + 1; j < a.size(); ++j) n += " " + a[j]; HookOne(n); Log("hooked " + n); break; }
    }, "lr_hook <full UFunction path incl. 'Function '>", PERMISSION_ALL);
    cvarManager->registerNotifier("lr_hook_file", [this](std::vector<std::string> a) {
        HookFile(a.size() > 1 ? a[1] : root_ + "/data/hook_candidates.txt");
    }, "lr_hook_file [path]", PERMISSION_ALL);
    cvarManager->registerNotifier("lr_unhook_all", [this](std::vector<std::string>) { UnhookAll(); }, "remove all lr hooks", PERMISSION_ALL);
    cvarManager->registerNotifier("lr_probe_file", [this](std::vector<std::string> a) {
        // registers PRE hooks only; BakkesMod logs 'ERROR: <name> not found' for non-existent functions
        std::ifstream f(a.size() > 1 ? a[1] : root_ + "/data/probe.txt"); std::string line; int n = 0;
        while (std::getline(f, line)) {
            while (!line.empty() && (line.back() == '' || line.back() == ' ')) line.pop_back();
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
        { std::ifstream f(cf); std::string l; while (std::getline(f, l)) { while (!l.empty() && (l.back()=='' || l.back()==' ')) l.pop_back(); if (!l.empty()) lines.push_back(l); } }
        { std::ofstream t(cf, std::ios::trunc); }
        for (auto& l : lines) { Log("cmd> " + l); cvarManager->executeCommand(l); }
    }
    gameWrapper->SetTimeout([this](GameWrapper*) { PollCommands(); }, 0.5f);
}

void LocalRankedPlugin::UnhookAll() {
    for (auto& h : hooked_) { gameWrapper->UnhookEvent(h); gameWrapper->UnhookEventPost(h); }
    Log("unhooked " + std::to_string(hooked_.size()));
    hooked_.clear();
}

void LocalRankedPlugin::onUnload() {
    alive_ = false;
    UnhookAll();
    Log("LocalRankedPlugin unloaded");
}
