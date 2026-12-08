#include "MMRCalculator.h"
#include "MmrTables.h"
#include <algorithm>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <fstream>
#include <sstream>

namespace lr {
const double* StartTable(int playlist) { return playlist == 11 ? tables::kStart2v2 : tables::kStart1v1; }
const char* TierName(int t) { return (t >= 0 && t < 22) ? tables::kTierName[t] : "?"; }
double DemotionBuffer() { return 12.0; }                         // within [10,15] (config demotion_hysteresis_mmr)
double Expected(double me, double opp) { return 1.0 / (1.0 + std::pow(10.0, (opp - me) / 400.0)); }
double KFactor(double sigma) { return 2.0 * tables::kSettledEqualDelta * sigma / tables::kSigmaSettled; }   // settled sigma 2.5 -> K=18

Rank PlainRank(int playlist, double mmr) {
    const double* s = StartTable(playlist); Rank r;
    int t = 0; for (int i = 0; i < 22; ++i) if (mmr >= s[i]) t = i;
    r.tier = t;
    if (t < 21) {
        double width = s[t + 1] - s[t]; double q = width / 4.0;
        r.division = (int)std::floor((mmr - s[t]) / q); if (r.division < 0) r.division = 0; if (r.division > 3) r.division = 3;
    } else r.division = 0;                                       // SSL: floor only
    if (mmr < s[0]) { r.tier = 0; r.division = 0; }
    return r;
}

static Rank Hysteresis(int playlist, double mmr, int curTier, int curDiv) {
    const double* s = StartTable(playlist); Rank plain = PlainRank(playlist, mmr);
    if (plain.tier >= curTier) return plain;                     // promotion or same tier: immediate
    // demotion only once MMR falls below (current tier start - buffer)
    if (mmr < s[curTier] - DemotionBuffer()) return plain;
    Rank keep; keep.tier = curTier; keep.division = 0; (void)curDiv; return keep;   // protected: stay in tier, bottom division
}

Update ApplyResult(ModeProfile& p, int playlist, bool win, double myTeamAvg, double oppTeamAvg) {
    Update u; u.prev = p.mmr; u.prevRank.tier = p.tier; u.prevRank.division = p.division;
    double K = KFactor(p.sigma);
    if (p.placement < tables::kPlacementMatches) K *= tables::kPlacementKMultiplier;   // placements move faster; settled +-9 unchanged
    double S = win ? 1.0 : 0.0;
    u.delta = K * (S - Expected(myTeamAvg, oppTeamAvg));
    p.mmr += u.delta; if (p.mmr < 0) p.mmr = 0;
    if (win) ++p.wins; else ++p.losses;
    if (p.placement < tables::kPlacementMatches) {
        ++p.placement;
        p.sigma = tables::kSigmaStart - (tables::kSigmaStart - tables::kSigmaSettled) * (double)p.placement / tables::kPlacementMatches;
        if (p.placement == tables::kPlacementMatches) { p.sigma = tables::kSigmaSettled; u.placementDone = true; }
    }
    Rank nr = (p.placement < tables::kPlacementMatches && !u.placementDone) ? PlainRank(playlist, p.mmr) : Hysteresis(playlist, p.mmr, p.tier, p.division);
    u.nextRank = nr; p.tier = nr.tier; p.division = nr.division;
    u.promoted = nr.tier > u.prevRank.tier; u.demoted = nr.tier < u.prevRank.tier;
    u.divisionUp = !u.promoted && !u.demoted && nr.division > u.prevRank.division;
    u.divisionDown = !u.promoted && !u.demoted && nr.division < u.prevRank.division;
    u.next = p.mmr;
    if (p.mmr > p.peak) { p.peak = p.mmr; p.peakTier = p.tier; }
    return u;
}

std::string RankString(Rank r) {
    static const char* roman[4] = {"I", "II", "III", "IV"};
    return std::string(TierName(r.tier)) + (r.tier < 21 ? std::string(" Div ") + roman[r.division] : std::string(""));
}

// ---- tiny JSON helpers: profile is written in a fixed layout and read back by key search inside its section ----
static std::string Slurp(const std::string& p) { std::ifstream f(p, std::ios::binary); std::stringstream ss; ss << f.rdbuf(); return ss.str(); }
static double Num(const std::string& s, size_t from, size_t to, const char* key, double def) {
    std::string k = std::string("\"") + key + "\":"; size_t i = s.find(k, from);
    if (i == std::string::npos || i >= to) return def; return std::atof(s.c_str() + i + k.size());
}
static void ReadMode(const std::string& s, const char* name, ModeProfile& m) {
    size_t a = s.find(std::string("\"") + name + "\":{"); if (a == std::string::npos) return; size_t b = s.find('}', a); if (b == std::string::npos) return;
    m.mmr = Num(s, a, b, "mmr", m.mmr); m.sigma = Num(s, a, b, "sigma", m.sigma); m.peak = Num(s, a, b, "peak_mmr", m.peak);
    m.placement = (int)Num(s, a, b, "placement", 0); m.wins = (int)Num(s, a, b, "wins", 0); m.losses = (int)Num(s, a, b, "losses", 0);
    m.tier = (int)Num(s, a, b, "tier", m.tier); m.division = (int)Num(s, a, b, "division", 0); m.peakTier = (int)Num(s, a, b, "peak_tier", m.tier);
}
static void WriteMode(std::ostream& o, const char* name, const ModeProfile& m) {
    char b[512]; std::snprintf(b, sizeof b, "\"%s\":{\"mmr\":%.3f,\"sigma\":%.3f,\"placement\":%d,\"wins\":%d,\"losses\":%d,\"peak_mmr\":%.3f,\"peak_tier\":%d,\"tier\":%d,\"division\":%d}",
        name, m.mmr, m.sigma, m.placement, m.wins, m.losses, m.peak, m.peakTier, m.tier, m.division); o << b;
}
bool LoadProfile(const std::string& path, Profile& out) {
    out = Profile(); out.m1.mmr = out.m1.peak = 600; out.m2.mmr = out.m2.peak = 600;
    out.m1.tier = PlainRank(10, 600).tier; out.m1.division = PlainRank(10, 600).division; out.m1.peakTier = out.m1.tier;
    out.m2.tier = PlainRank(11, 600).tier; out.m2.division = PlainRank(11, 600).division; out.m2.peakTier = out.m2.tier;
    std::string s = Slurp(path); if (s.empty()) return false;
    ReadMode(s, "1v1", out.m1); ReadMode(s, "2v2", out.m2); return true;
}
bool SaveProfile(const std::string& path, const Profile& p) {
    std::string tmp = path + ".tmp"; { std::ofstream o(tmp, std::ios::binary | std::ios::trunc); if (!o) return false;
        o << "{\"version\":1,"; WriteMode(o, "1v1", p.m1); o << ","; WriteMode(o, "2v2", p.m2); o << "}\n"; }
    std::remove(path.c_str()); return std::rename(tmp.c_str(), path.c_str()) == 0;
}
bool AppendHistory(const std::string& path, const std::string& line) { std::ofstream o(path, std::ios::binary | std::ios::app); if (!o) return false; o << line << "\n"; return true; }
}  // namespace lr
