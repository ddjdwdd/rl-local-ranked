#include "MMRCalculator.h"
#include <cmath>
#include <cstdio>
static int fails = 0;
#define CHECK(c) do { if (!(c)) { std::printf("FAIL line %d: %s\n", __LINE__, #c); ++fails; } } while (0)
static bool near(double a, double b, double e = 1e-6) { return std::fabs(a - b) < e; }
int main() {
    using namespace lr;
    // tier boundaries (1v1: P1=620, P2=680; 2v2: D1=835)
    CHECK(PlainRank(10, 620).tier == 9 && PlainRank(10, 619.9).tier == 8);
    CHECK(PlainRank(11, 835).tier == 12);
    CHECK(PlainRank(10, 1400).tier == 21);
    CHECK(PlainRank(10, 620).division == 0 && PlainRank(10, 635).division == 1 && PlainRank(10, 679).division == 3);
    // settled equal match = +-9
    ModeProfile s; s.mmr = 1000; s.sigma = 2.5; s.placement = 10; s.tier = PlainRank(10, 1000).tier; s.division = PlainRank(10, 1000).division;
    Update w = ApplyResult(s, 10, true, 1000, 1000); CHECK(near(w.delta, 9.0)); CHECK(near(s.mmr, 1009.0));
    ModeProfile l = s; l.mmr = 1000; Update lo = ApplyResult(l, 10, false, 1000, 1000); CHECK(near(lo.delta, -9.0));
    // placement: first equal match = K(60)*2.1*0.5 = 63, sigma decays to 2.5 after 10
    ModeProfile p; p.mmr = 600; p.tier = PlainRank(10, 600).tier; Update f = ApplyResult(p, 10, true, 600, 600); CHECK(near(f.delta, 62.998, 0.01)); CHECK(p.placement == 1);
    for (int i = 0; i < 9; ++i) ApplyResult(p, 10, i % 2 == 0, p.mmr, p.mmr);
    CHECK(p.placement == 10 && near(p.sigma, 2.5));
    // placement ceiling: 10-0 from 600 vs equal opponents lands in C1..C2 (1000..1075), both playlists
    for (int pl : {10, 11}) {
        ModeProfile z; z.mmr = 600; z.tier = PlainRank(pl, 600).tier;
        for (int i = 0; i < 10; ++i) ApplyResult(z, pl, true, z.mmr, z.mmr);
        CHECK(z.mmr >= 1000 && z.mmr <= 1075);
        ModeProfile s2 = z; Update after = ApplyResult(s2, pl, true, s2.mmr, s2.mmr); CHECK(near(after.delta, 9.0));   // first settled match: +9
    }
    // upset pays more than expected result
    ModeProfile a = s, b = s; a.mmr = b.mmr = 1000; CHECK(ApplyResult(a, 10, true, 1000, 1100).delta > ApplyResult(b, 10, true, 1000, 900).delta);
    // promotion at a threshold
    ModeProfile pr; pr.mmr = 618; pr.sigma = 2.5; pr.placement = 10; pr.tier = 8; pr.division = 3; Update up = ApplyResult(pr, 10, true, 618, 618); CHECK(pr.mmr > 620 && up.promoted && pr.tier == 9);
    // demotion hysteresis: tier start 620, buffer 12 -> still P1 at 612, demoted below 608
    ModeProfile d; d.mmr = 622; d.sigma = 2.5; d.placement = 10; d.tier = 9; d.division = 0;
    d.mmr = 613 + 9; (void)d; ModeProfile h = d; h.mmr = 616; h.tier = 9; h.division = 0;
    Update k = ApplyResult(h, 10, false, 616, 616);                 // 616-9 = 607 < 608 -> demoted
    CHECK(near(h.mmr, 607.0) && k.demoted && h.tier == 8);
    ModeProfile h2 = d; h2.mmr = 618; h2.tier = 9; Update k2 = ApplyResult(h2, 10, false, 618, 618);   // 609 >= 608 -> protected
    CHECK(near(h2.mmr, 609.0) && !k2.demoted && h2.tier == 9);
    // profile round trip
    Profile pf; pf.m1.mmr = 1234.5; pf.m1.placement = 7; pf.m1.wins = 4; pf.m1.losses = 3; pf.m2.mmr = 701.25; pf.m2.tier = 6;
    CHECK(SaveProfile("mmr_test_profile.json", pf)); Profile q; CHECK(LoadProfile("mmr_test_profile.json", q));
    CHECK(near(q.m1.mmr, 1234.5, 1e-3) && q.m1.placement == 7 && q.m1.wins == 4 && q.m1.losses == 3 && near(q.m2.mmr, 701.25, 1e-3) && q.m2.tier == 6);
    CHECK(!LoadProfile("does_not_exist.json", q) && near(q.m1.mmr, 600));
    std::remove("mmr_test_profile.json");
    std::printf(fails ? "mmr_test: %d FAILED\n" : "mmr_test: all passed\n", fails); return fails ? 1 : 0;
}
