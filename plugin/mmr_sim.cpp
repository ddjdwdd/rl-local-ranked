// Phase 6B: MMR model sanity simulation (not a game test). Uses the real MMRCalculator.
// Opponents are rolled like meta_agent/roll_match.py: near the player's CURRENT MMR (+-25). The player's true skill decides
// the win chance via the model's own Expected(true, opp). Seeded -> reproducible.
#include "MMRCalculator.h"
#include <cstdio>
#include <random>

using namespace lr;

static void placement(double trueSkill, int pl, std::mt19937& rng, int runs) {
    double sum = 0, mn = 1e9, mx = -1e9; int sameTier = 0;
    for (int r = 0; r < runs; ++r) {
        ModeProfile p; p.mmr = 600; p.sigma = 8.333; p.placement = 0; Rank s = PlainRank(pl, 600); p.tier = s.tier; p.division = s.division;
        std::uniform_int_distribution<int> sp(-25, 25); std::uniform_real_distribution<double> u(0, 1);
        for (int i = 0; i < 10; ++i) { double opp = p.mmr + sp(rng); bool win = u(rng) < Expected(trueSkill, opp); ApplyResult(p, pl, win, p.mmr, opp); }
        sum += p.mmr; mn = p.mmr < mn ? p.mmr : mn; mx = p.mmr > mx ? p.mmr : mx;
        if (PlainRank(pl, p.mmr).tier == PlainRank(pl, trueSkill).tier) ++sameTier;
    }
    double avg = sum / runs;
    std::printf("placement pl=%d true=%4.0f (%s): avg landing %6.1f (%s) min %6.1f max %6.1f, same tier as true skill %d/%d\n",
                pl, trueSkill, RankString(PlainRank(pl, trueSkill)).c_str(), avg, RankString(PlainRank(pl, avg)).c_str(), mn, mx, sameTier, runs);
}

int main() {
    std::mt19937 rng(20261207);
    std::printf("K(sigma 8.333)=%.2f  K(sigma 2.5)=%.2f  demotion buffer=%.1f\n", KFactor(8.333), KFactor(2.5), DemotionBuffer());
    for (double t : {300.0, 600.0, 800.0, 1000.0, 1200.0}) placement(t, 10, rng, 2000);
    for (double t : {300.0, 600.0, 800.0, 1000.0, 1200.0}) placement(t, 11, rng, 2000);

    // 20 settled matches vs equal opponents, alternating W/L
    ModeProfile p; p.mmr = 900; p.sigma = 2.5; p.placement = 10; { Rank r = PlainRank(10, 900); p.tier = r.tier; p.division = r.division; }
    double maxAbs = 0, minAbs = 1e9;
    for (int i = 0; i < 20; ++i) { Update u = ApplyResult(p, 10, i % 2 == 0, p.mmr, p.mmr); double a = u.delta < 0 ? -u.delta : u.delta; maxAbs = a > maxAbs ? a : maxAbs; minAbs = a < minAbs ? a : minAbs; }
    std::printf("settled equal matches x20: |delta| min %.2f max %.2f, end mmr %.1f (start 900)\n", minAbs, maxAbs, p.mmr);

    // demotion hysteresis: settle just above a tier start, lose equal matches until the tier drops
    for (int pl : {10, 11}) {
        const double* st = StartTable(pl); int tier = 12; double start = st[tier];   // tier 12 = D1
        ModeProfile q; q.mmr = start + 5; q.sigma = 2.5; q.placement = 10; q.tier = tier; q.division = 0;
        double demotedAt = -1; int losses = 0;
        for (; losses < 20; ++losses) { Update u = ApplyResult(q, pl, false, q.mmr, q.mmr); if (u.demoted) { demotedAt = q.mmr; break; } }
        std::printf("demotion pl=%d: %s starts at %.0f, demoted after %d losses at mmr %.1f (%.1f below the tier start)\n",
                    pl, TierName(tier), start, losses + 1, demotedAt, start - demotedAt);
        // promotion is immediate (no hysteresis upward)
        ModeProfile w; w.mmr = start - 3; w.sigma = 2.5; w.placement = 10; { Rank r = PlainRank(pl, w.mmr); w.tier = r.tier; w.division = r.division; }
        Update uw = ApplyResult(w, pl, true, w.mmr, w.mmr);
        std::printf("promotion pl=%d: from %.1f win -> %.1f promoted=%d (%s)\n", pl, uw.prev, uw.next, (int)uw.promoted, RankString(uw.nextRank).c_str());
    }
    return 0;
}
