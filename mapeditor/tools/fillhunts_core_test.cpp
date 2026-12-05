// Test of "Fill all hunts with monsters (Preencher todas as hunts)" of the map editor: cindersfillhunts.h (patch 0108,
// O865). The jobs of every hunt zone and floor (a zone with no level band, over 512 a side, with creatures already or
// with no area skipped and named; refill takes the last), the seed of each job from the run's seed, the zone's name
// and the floor (another zone leaves it as it was), the pool of a band (its own monsters, else the spawn fill's rule
// round its middle), the fill of a job (only band monsters, only on the zone's walkable tiles, the density reached,
// the same bytes twice) and the summary in English and pt-BR.

#include "cindersfillhunts.h"

#include <cstdio>
#include <set>
#include <string>
#include <vector>

static int fails = 0;
#define CHECK(cond, what)                                                                                              \
    do {                                                                                                               \
        if (!(cond)) {                                                                                                 \
            ++fails;                                                                                                   \
            std::printf("FAIL %s (line %d)\n", std::string(what).c_str(), __LINE__);                                    \
        }                                                                                                              \
    } while (0)

namespace F = cinders_fillhunts;
namespace HZ = cinders_huntzone;
namespace SF = cinders_spawnfill;

static HZ::Zone zone(const std::string &name, int x1, int y1, int x2, int y2, std::vector<int> floors, int lo, int hi)
{
    HZ::Zone z;
    z.name = name;
    z.floors = floors;
    z.boxes.push_back({x1, y1, x2, y2, HZ::ANY_FLOOR});
    z.levelMin = lo;
    z.levelMax = hi;
    return z;
}

// a pool like the monster menu: two monsters every 50 levels from 20 to 1000
static std::vector<SF::Monster> pool()
{
    std::vector<SF::Monster> out;
    for (int lv = 20; lv <= 1000; lv += 50) {
        out.push_back({"Beast " + std::to_string(lv), lv, 1});
        out.push_back({"Shade " + std::to_string(lv + 5), lv + 5, 1});
    }
    return out;
}

int main()
{
    CHECK(std::string(F::menuLabel().en) == "Fill all hunts with monsters" && std::string(F::menuLabel().pt).find("Preencher") == 0,
          "menu label");

    // ---- the jobs
    const std::vector<HZ::Zone> zones{
        zone("Bog", 100, 100, 159, 139, {7}, 100, 180),
        zone("Crypt", 300, 100, 339, 129, {8, 9}, 400, 480),
        zone("Unbanded", 500, 100, 520, 120, {7}, 0, 0),
        zone("Huge", 1000, 1000, 1600, 1100, {7}, 200, 300),
        zone("Full", 700, 100, 730, 130, {7}, 50, 90),
    };
    {
        F::Options o;
        o.seed = 865;
        std::vector<F::Job> jobs = F::plan(zones, o, [](int i) { return i == 4 ? 12 : 0; });
        CHECK(jobs.size() == 6, "Bog, Crypt twice, and three skipped");
        CHECK(jobs[0].zone == 0 && jobs[0].skip == F::None && jobs[0].x0 == 100 && jobs[0].w == 60 && jobs[0].h == 40 && jobs[0].z == 7,
              "Bog's box and floor");
        CHECK(jobs[1].zone == 1 && jobs[1].z == 8 && jobs[2].zone == 1 && jobs[2].z == 9, "Crypt on each of its floors in order");
        CHECK(jobs[1].seed != jobs[2].seed, "another floor, another seed");
        CHECK(jobs[3].skip == F::NoBand, "no level band");
        CHECK(jobs[4].skip == F::TooLarge, "over 512 a side");
        CHECK(jobs[5].skip == F::HasCreatures, "holds creatures already");
        o.refill = true;
        jobs = F::plan(zones, o, [](int) { return 99; });
        CHECK(jobs.size() == 6 && jobs[5].skip == F::None, "refill takes the full zone");
        // the seed of a job leaves the others alone
        std::vector<HZ::Zone> more = zones;
        more.insert(more.begin(), zone("New", 0, 0, 30, 30, {7}, 10, 20));
        const std::vector<F::Job> again = F::plan(more, o, [](int) { return 0; });
        CHECK(again[1].seed == F::plan(zones, o, [](int) { return 0; })[0].seed, "a zone added before leaves Bog's seed");
        CHECK(F::jobSeed(1, "Bog", 7) != F::jobSeed(2, "Bog", 7) && F::jobSeed(1, "Bog", 7) != F::jobSeed(1, "Bag", 7),
              "the run's seed and the name move it");
        HZ::Zone empty;
        empty.name = "Nowhere";
        empty.levelMin = 10;
        empty.levelMax = 20;
        jobs = F::plan({empty}, o, [](int) { return 0; });
        CHECK(jobs.size() == 1 && jobs[0].skip == F::NoFloor, "no area or floor");
        HZ::Zone backwards = zone("Back", 0, 0, 10, 10, {7}, 300, 200);
        CHECK(F::plan({backwards}, o, [](int) { return 0; })[0].skip == F::NoBand, "a band lowest last is no band");
    }

    // ---- the pool of a band
    {
        const std::vector<SF::Monster> all = pool();
        std::vector<SF::Monster> p = F::bandPool(all, 100, 180);
        CHECK(p.size() == 4 && p[0].level == 120 && p[3].level == 175, "the band's own four, by level");
        for (const SF::Monster &m : p) CHECK(m.level >= 100 && m.level <= 180, "only band monsters: " + m.name);
        std::vector<std::string> notes;
        p = F::bandPool(all, 100, 160, &notes);
        CHECK(p.size() == 3 && p[2].level == 170 && notes.size() == 2, "two in the band: the 3 nearest round 130, named");
        notes.clear();
        p = F::bandPool(all, 2000, 2100, &notes);
        CHECK(p.size() == 3, "none in the band: the 3 nearest by level");
        CHECK(!notes.empty() && notes[0].find("0 pool monsters in 2000-2100") == 0, "named in the notes");
        std::vector<SF::Monster> odd = all;
        odd.push_back({"", 130, 1});
        odd.push_back({"Heavy", 130, 0});
        CHECK(F::bandPool(odd, 100, 180).size() == 4, "no name or weight 0 is left out");
    }

    // ---- the fill of one job
    {
        F::Options o;
        o.seed = 865;
        const std::vector<F::Job> jobs = F::plan(zones, o, [](int) { return 0; });
        const F::Job &j = jobs[0];
        std::vector<uint8_t> walk(static_cast<size_t>(j.w) * j.h, 1), blocked(walk.size(), 0);
        // the west quarter is off the zone (the editor clears it): nothing there
        for (int y = 0; y < j.h; ++y)
            for (int x = 0; x < 15; ++x) walk[static_cast<size_t>(y) * j.w + x] = 0;
        const SF::Result r = F::fillJob(j, walk, blocked, pool(), o);
        CHECK(!r.spawns.empty() && r.creatures > 0, "spawns laid");
        std::set<std::string> names;
        bool onWalk = true;
        for (const SF::Spawn &s : r.spawns)
            for (const SF::Creature &c : s.creatures) {
                names.insert(c.name);
                const int x = s.x + c.dx, y = s.y + c.dy;
                onWalk = onWalk && x >= 15 && x < j.w && y >= 0 && y < j.h;
            }
        CHECK(onWalk, "creatures only on the zone's walkable tiles");
        for (const std::string &n : names) {
            const int lv = std::atoi(n.substr(n.find(' ') + 1).c_str());
            CHECK(lv >= 100 && lv <= 180, "a band monster: " + n);
        }
        CHECK(r.walkable == 45 * 40, "the zone's walkable tiles counted");
        CHECK(r.creatures >= r.target - 2, "the density reached");
        const SF::Result r2 = F::fillJob(j, walk, blocked, pool(), o);
        CHECK(r2.creatures == r.creatures && r2.spawns.size() == r.spawns.size() && r2.spawns[0].x == r.spawns[0].x, "the same twice");
        F::Options denser = o;
        denser.density = 5.0;
        CHECK(F::fillJob(j, walk, blocked, pool(), denser).creatures > r.creatures, "a higher density lays more");
        // a band with no monster of its own: the notes say so
        F::Job high = j;
        high.levelMin = 3000;
        high.levelMax = 3100;
        const SF::Result rh = F::fillJob(high, walk, blocked, pool(), o);
        CHECK(!rh.notes.empty() && rh.notes[0].find("pool monsters in 3000-3100") != std::string::npos, "the fallback named");
    }

    // ---- the summary
    {
        std::vector<F::ZoneLine> lines{{"Bog", F::None, 4, 11, {"Beast 120", "Shade 125"}},
                                       {"Unbanded", F::NoBand, 0, 0, {}},
                                       {"Crypt", F::None, 6, 15, {"A 1", "B 2", "C 3", "D 4", "E 5"}}};
        CHECK(F::summary(lines, false)
                  == "2 zones filled: 10 spawns, 26 creatures; 1 skipped. Bog: 4 spawns, 11 creatures (Beast 120, Shade 125)."
                     " Unbanded: skipped (no level band). Crypt: 6 spawns, 15 creatures (A 1, B 2, C 3, D 4, ...).",
              "summary");
        CHECK(F::summary(lines, true).find("2 zonas preenchidas") == 0 && F::summary(lines, true).find("sem faixa de nível") != std::string::npos,
              "summary pt");
        for (F::Skip s : {F::NoBand, F::TooLarge, F::HasCreatures, F::NoFloor})
            CHECK(std::string(F::skipText(s, false)).size() > 0 && std::string(F::skipText(s, true)).size() > 0, "every skip has a text");
    }

    if (fails) {
        std::printf("%d check(s) failed\n", fails);
        return 1;
    }
    std::printf("fillhunts core: all checks passed\n");
    return 0;
}
