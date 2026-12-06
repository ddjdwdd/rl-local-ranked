#pragma once
// RLBot v5 bridge: tells a running RLBotServer (TCP 127.0.0.1:23234, FlatBuffers, 16-bit big-endian length prefix)
// to start a match from a match TOML file. Tables are hand-built with the header-only flatbuffers runtime
// following schema interfacepacket.fbs / misc.fbs (RLBot/flatbuffers-schema @70bcb31), no code generation.
#include <cstdint>
#include <string>
#include <vector>

namespace rlbridge {
// InterfacePacket{ message_type = StartCommand(2), message = StartCommand{config_path} }
std::vector<uint8_t> BuildStartCommand(const std::string& configPath);
// InterfacePacket{ message_type = ConnectionSettings(9), message = ConnectionSettings{agent_id, ...} }
std::vector<uint8_t> BuildConnectionSettings(const std::string& agentId);
// InterfacePacket{ message_type = InitComplete(12), message = InitComplete{} } (official client sends it right after StartCommand)
std::vector<uint8_t> BuildInitComplete();
std::vector<uint8_t> Frame(const std::vector<uint8_t>& payload);   // u16 big-endian length + payload
// Connect, announce ourselves, send StartCommand, close. Returns false and fills err on failure.
bool SendStartMatch(const std::string& configPath, std::string* err = nullptr, const char* ip = "127.0.0.1", int port = 23234, unsigned holdMs = 15000);
}
