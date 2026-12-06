#pragma once
// Local Glicko-2/TrueSkill-style MMR model (model constants from config/mmr_thresholds.json via MmrTables.h).
// Model assumptions NOT verified against the real game (Phase 6 calibrates): logistic scale 400, K=18*sigma/2.5, 4 equal divisions per tier.
#include <string>
#include <vector>

namespace lr {
struct Rank { int tier = 0; int division = 0; };              // tier 0..21 (B1..SSL), division 0..3
struct ModeProfile {
    double mmr = 600, sigma = 8.333, peak = 600;
    int placement = 0, wins = 0, losses = 0;
    int tier = 0, division = 0;                                // current (hysteresis-aware) rank
    int peakTier = 0;
};
struct Profile { ModeProfile m1, m2; };
struct Update { double prev = 0, next = 0, delta = 0; Rank prevRank, nextRank; bool promoted = false, demoted = false, divisionUp = false, divisionDown = false, placementDone = false; };

const double* StartTable(int playlist);                        // 10 -> 1v1 table, 11 -> 2v2 table
Rank PlainRank(int playlist, double mmr);                       // no hysteresis
double DemotionBuffer();                                        // fixed inside the configured 10..15 band
double Expected(double me, double opp);
double KFactor(double sigma);
Update ApplyResult(ModeProfile& p, int playlist, bool win, double myTeamAvg, double oppTeamAvg);
const char* TierName(int tier);
std::string RankString(Rank r);                                 // e.g. "Diamond II" style short form "D2 Div III"

bool LoadProfile(const std::string& path, Profile& out);       // missing file -> defaults, returns false
bool SaveProfile(const std::string& path, const Profile& p);
bool AppendHistory(const std::string& path, const std::string& jsonLine);
}
