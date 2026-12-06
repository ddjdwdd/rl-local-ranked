// Writes the exact framed packets to files so the official Python flatbuffers lib can decode them (verification).
#include "RLBotBridge.h"
#include <fstream>
#include <cstdio>
int main(int argc, char** argv) {
    std::string cfg = argc > 1 ? argv[1] : "D:/ranked mode/rl-local-ranked/runtime/current_match.toml";
    auto w = [](const char* f, const std::vector<uint8_t>& d) { std::ofstream o(f, std::ios::binary); o.write((const char*)d.data(), d.size()); };
    w("bridge_start.bin", rlbridge::Frame(rlbridge::BuildStartCommand(cfg)));
    w("bridge_conn.bin", rlbridge::Frame(rlbridge::BuildConnectionSettings("localranked/plugin")));
    w("bridge_init.bin", rlbridge::Frame(rlbridge::BuildInitComplete()));
    std::puts("ok"); return 0;
}
