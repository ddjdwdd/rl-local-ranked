#include "RLBotBridge.h"
#include "flatbuffers/flatbuffers.h"
#include <winsock2.h>
#include <ws2tcpip.h>

namespace rlbridge {
using flatbuffers::FlatBufferBuilder; using flatbuffers::Offset;

static std::vector<uint8_t> Packet(uint8_t type, FlatBufferBuilder& fbb, uint32_t inner) {
    auto s = fbb.StartTable();
    fbb.AddElement<uint8_t>(4, type, 0);                    // message_type (field 0)
    fbb.AddOffset(6, Offset<void>(inner));                  // message      (field 1)
    fbb.Finish(Offset<void>(fbb.EndTable(s)));
    return std::vector<uint8_t>(fbb.GetBufferPointer(), fbb.GetBufferPointer() + fbb.GetSize());
}

std::vector<uint8_t> BuildStartCommand(const std::string& configPath) {
    FlatBufferBuilder fbb(256);
    auto path = fbb.CreateString(configPath);
    auto s = fbb.StartTable(); fbb.AddOffset(4, path);      // StartCommand.config_path (field 0)
    return Packet(2, fbb, fbb.EndTable(s));
}

std::vector<uint8_t> BuildConnectionSettings(const std::string& agentId) {
    FlatBufferBuilder fbb(256);
    auto id = fbb.CreateString(agentId);
    auto s = fbb.StartTable();
    fbb.AddOffset(4, id);                                   // agent_id (field 0)
    fbb.AddElement<uint8_t>(6, 0, 0);                       // wants_ball_predictions
    fbb.AddElement<uint8_t>(8, 0, 0);                       // wants_comms
    fbb.AddElement<uint8_t>(10, 0, 0);                      // close_between_matches
    return Packet(9, fbb, fbb.EndTable(s));
}

std::vector<uint8_t> BuildInitComplete() {
    FlatBufferBuilder fbb(64);
    auto s = fbb.StartTable();
    return Packet(12, fbb, fbb.EndTable(s));
}

std::vector<uint8_t> Frame(const std::vector<uint8_t>& p) {
    std::vector<uint8_t> out; out.reserve(p.size() + 2);
    out.push_back((uint8_t)(p.size() >> 8)); out.push_back((uint8_t)(p.size() & 0xFF));
    out.insert(out.end(), p.begin(), p.end()); return out;
}

static bool SendAll(SOCKET s, const std::vector<uint8_t>& d) {
    size_t off = 0;
    while (off < d.size()) { int n = send(s, (const char*)d.data() + off, (int)(d.size() - off), 0); if (n <= 0) return false; off += n; }
    return true;
}

bool SendStartMatch(const std::string& configPath, std::string* err, const char* ip, int port, unsigned holdMs) {
    WSADATA wsa; if (WSAStartup(MAKEWORD(2, 2), &wsa)) { if (err) *err = "WSAStartup failed"; return false; }
    SOCKET s = socket(AF_INET, SOCK_STREAM, IPPROTO_TCP); bool ok = false;
    sockaddr_in a{}; a.sin_family = AF_INET; a.sin_port = htons((u_short)port); inet_pton(AF_INET, ip, &a.sin_addr);
    if (s == INVALID_SOCKET) { if (err) *err = "socket failed"; WSACleanup(); return false; }
    if (connect(s, (sockaddr*)&a, sizeof a) != 0) { if (err) *err = "connect failed (is RLBotServer running on " + std::string(ip) + ":" + std::to_string(port) + "?)"; closesocket(s); WSACleanup(); return false; }
    ok = SendAll(s, Frame(BuildConnectionSettings("")  /* empty agent_id = match-manager connection (what rlbot MatchManager sends) */)) && SendAll(s, Frame(BuildStartCommand(configPath))) && SendAll(s, Frame(BuildInitComplete()));
    if (!ok && err) *err = "send failed";
    // The official client keeps its connection open while the match boots; drain whatever the server sends for a while.
    DWORD timeout = 500; setsockopt(s, SOL_SOCKET, SO_RCVTIMEO, (const char*)&timeout, sizeof timeout);
    DWORD t0 = GetTickCount(); char tmp[4096];
    while (ok && GetTickCount() - t0 < holdMs) { int n = recv(s, tmp, sizeof tmp, 0); if (n == 0) break; }
    shutdown(s, SD_BOTH); closesocket(s); WSACleanup();
    return ok;
}
}  // namespace rlbridge
