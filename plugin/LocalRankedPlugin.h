#pragma once
#include "bakkesmod/plugin/bakkesmodplugin.h"
#include <mutex>
#include <string>
#include <vector>
#include <fstream>

constexpr auto kPluginVersion = "0.1.0-phase2";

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

    bool alive_ = false;
    std::mutex mtx_;
    std::ofstream plugin_log_, hook_log_;
    std::vector<std::string> hooked_;
    std::string root_;
};
